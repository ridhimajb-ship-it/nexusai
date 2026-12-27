"""Security boundaries and controlled infrastructure faults."""
from uuid import uuid4

import pytest
from pydantic import ValidationError

from test_api import account, client, anyio_backend
from app.core.db import Settings, settings, connection
from app.main import app
from app.services.embeddings.index import encoder
from app.services.retrieval.search import reranker


@pytest.mark.anyio
async def test_admission_limits(client, monkeypatch):
    from app.core.admission import Admission
    from httpx import ASGITransport, AsyncClient
    monkeypatch.setattr(settings, "auth_per_minute", 2)
    # A fresh app wrapper isolates rate counters from all other tests.
    async with AsyncClient(transport=ASGITransport(app=Admission(app.router)),
                           base_url="http://test") as isolated:
        for _ in range(2):
            assert (await isolated.get("/auth/no-route")).status_code == 404
        denied = await isolated.get("/auth/test", headers={"X-Forwarded-For": "192.0.2.12"})
        assert denied.status_code == 429 and int(denied.headers["retry-after"]) > 0
    monkeypatch.setattr(settings, "auth_per_minute", 60)
    assert (await client.post("/auth/login", content=b"x"*65537)).status_code == 413

    async def chunks():
        yield b"x"*40000
        yield b"x"*40000
    response = await client.post("/auth/login", content=chunks(),headers={"content-type":"application/json"})
    assert response.status_code == 413
    assert (await client.post("/knowledge-bases/"+str(uuid4())+"/documents")).status_code == 401


@pytest.mark.anyio
async def test_db_failure_redacted(client):
    async def offline():
        raise ConnectionRefusedError("private endpoint")
    app.dependency_overrides[connection] = offline
    try:
        r = await client.get("/me",headers={"Authorization":"Bearer invalid"})
        assert r.status_code == 503 and "private endpoint" not in r.text
    finally:
        app.dependency_overrides.pop(connection)


@pytest.mark.anyio
async def test_index_failure_retry_and_isolation(client, monkeypatch):
    _, h = await account(client)
    _, other = await account(client)
    name = "Mission's notes"
    base = (await client.post("/knowledge-bases",headers=h,json={"name":name})).json()["id"]
    route = "/knowledge-bases/"+base
    def unavailable(*args, **kwargs):
        raise RuntimeError("private location")
    with monkeypatch.context() as patch:
        patch.setattr(app.state.index,"replace",unavailable)
        r = await client.post(route+"/documents",headers=h,
                              files={"file":("mission.txt", b"Project Orchid has five launches.", "text/plain")})
    assert r.status_code == 503 and "private location" not in r.text
    doc = "/documents/"+r.json()["detail"]["id"]
    assert (await client.get(doc,headers=h)).json()["status"] == "failed"
    assert (await client.post(doc+"/reindex",headers=other)).status_code == 404
    assert (await client.post(doc+"/reindex",headers=h)).json()["status"] == "ready"
    query = {"question":"How many launches does Project Orchid have?"}
    with monkeypatch.context() as patch:
        patch.setattr(app.state.index.client,"query_points",unavailable)
        r = await client.post(route+"/retrieve",headers=h,json=query)
        assert r.status_code == 503 and "private location" not in r.text
    assert (await client.post(route+"/retrieve",headers=h,json=query)).json()["chunks"]
    assert (await client.post(route+"/retrieve",headers=other,json=query)).status_code == 404
    assert (await client.delete(doc, headers=h)).status_code == 200
    assert not (await client.post(route+"/retrieve",headers=h,json=query)).json()["chunks"]


def test_configuration_and_missing_weights(monkeypatch,tmp_path):
    with pytest.raises(ValidationError) as exc:
        Settings(jwt_secret="private-invalid")
    assert "private-invalid" not in str(exc.value)
    for attr, factory in (("model_path",encoder),("reranker_path",reranker)):
        monkeypatch.setattr(settings,attr,tmp_path)
        with pytest.raises(RuntimeError,match="Missing local"):
            factory.__wrapped__()
