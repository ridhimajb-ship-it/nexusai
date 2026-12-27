import os
from uuid import uuid4

import jwt
import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text

if not os.getenv("NEXUS_TEST_DATABASE") or os.environ["NEXUS_TEST_DATABASE"] != os.getenv("DATABASE_URL"):
    raise RuntimeError("Run scripts/test_backend.ps1 against an isolated test cluster")

from app.main import app
from app.core.db import engine


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture
async def client():
    async with app.router.lifespan_context(app):
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as api:
            yield api


async def account(client):
    data = dict(email=f"{uuid4().hex}@example.com", password=uuid4().hex)
    response = await client.post("/auth/register", json=data)
    assert response.status_code == 201
    return data, {"Authorization": "Bearer " + response.json()["access_token"]}


@pytest.mark.anyio
async def test_auth(client):
    data, headers = await account(client)
    assert (await client.post("/auth/register", json=data)).status_code == 409
    login = await client.post("/auth/login", json=data)
    assert login.status_code == 200
    assert (await client.get("/me", headers={"Authorization": "Bearer "+login.json()["access_token"]})).json()["role"] == "owner"
    assert (await client.get("/me")).status_code in (401,403)
    assert (await client.get("/me", headers={"Authorization": headers["Authorization"]+"x"})).status_code == 401
    data["password"] = uuid4().hex
    assert (await client.post("/auth/login", json=data)).status_code == 401
    data["password"] = "too-short"
    bad = await client.post("/auth/register", json=data)
    assert bad.status_code == 422 and "too-short" not in bad.text


@pytest.mark.anyio
async def test_isolation(client):
    _, a = await account(client)
    _, b = await account(client)
    wid = (await client.get("/me", headers=a)).json()["workspace_id"]
    new = await client.post("/knowledge-bases", headers=a, json={"name":"Private"})
    assert new.status_code == 201
    path = "/knowledge-bases/" + new.json()["id"]
    assert (await client.get(path, headers=a)).status_code == 200
    assert (await client.get(path, headers=b, params={"workspace_id":wid})).status_code == 404
    assert (await client.post("/knowledge-bases", headers=b, json={"name":"X","workspace_id":wid})).status_code == 422
    claims = jwt.decode(b["Authorization"].split()[1], os.environ["JWT_SECRET"], algorithms=["HS256"])
    claims["wid"] = wid
    forged = jwt.encode(claims, os.environ["JWT_SECRET"], algorithm="HS256")
    assert (await client.get(path, headers={"Authorization":"Bearer "+forged})).status_code == 401


@pytest.mark.anyio
async def test_role_change(client):
    _, headers = await account(client)
    me = (await client.get("/me", headers=headers)).json()

    async def downgrade():
        async with engine.begin() as conn:
            await conn.execute(text("""
                UPDATE memberships SET role='viewer' WHERE workspace_id=:workspace_id AND user_id=:user_id
            """), me)

    await downgrade()
    assert (await client.get("/me", headers=headers)).json()["role"] == "viewer"
    assert (await client.post("/knowledge-bases", headers=headers, json={"name":"Denied"})).status_code == 403

from io import BytesIO
from uuid import UUID

from reportlab.pdfgen.canvas import Canvas
from app.services.embeddings.index import COLLECTION, encoder, scope
from app.services.ingestion.extract import extract


def sample_pdf(blank=False):
    buf = BytesIO()
    canvas = Canvas(buf)
    for line in ["Orchids grow in tropical forests.", "Saturn has rings made of ice."]:
        if not blank:
            canvas.drawString(50, 700, line)
        canvas.showPage()
    canvas.save()
    return buf.getvalue()


async def setup_base(client):
    _, h = await account(client)
    result = await client.post("/knowledge-bases", headers=h, json={"name":"Demo"})
    wid = UUID((await client.get("/me", headers=h)).json()["workspace_id"])
    return h, wid, "/knowledge-bases/" + result.json()["id"] + "/documents"


@pytest.mark.anyio
async def test_pipeline(client):
    h, w, url = await setup_base(client)
    other, other_w, other_url = await setup_base(client)
    files = {"file": ("demo.pdf", sample_pdf(), "application/pdf")}
    result = await client.post(url, headers=h, files=files)
    assert result.status_code == 201, result.text
    info = result.json()
    assert info["pages"] == info["chunk_count"] == 2 and info["status"] == "ready"
    doc = UUID(info["id"])
    path = "/documents/" + str(doc)
    assert (await client.get(path, headers=h)).json() == info
    assert (await client.post(url, headers=h, files=files)).status_code == 409
    assert (await client.post(url, headers=other, files=files)).status_code == 404
    assert (await client.get(path, headers=other)).status_code == 404
    assert (await client.post(path+"/reindex", headers=other)).status_code == 404
    assert (await client.delete(path, headers=other)).status_code == 404
    second = await client.post(other_url, headers=other, files=files)
    assert second.status_code == 201
    q = app.state.index.client
    query = encoder().encode("What are Saturn's rings made of?", normalize_embeddings=True).tolist()

    def points(workspace, document):
        return q.query_points(COLLECTION, query=query, query_filter=scope(workspace, document),
                              with_vectors=True, limit=10).points

    found = points(w, doc)
    assert len(found) == 2 and len(found[0].vector) == 384
    assert found[0].payload["page"] == 2 and "ice" in found[0].payload["content"]
    assert not points(other_w, doc)
    assert (await client.post(path+"/reindex", headers=h)).status_code == 200
    refreshed = points(w, doc)
    assert len(refreshed) == 2 and not {p.id for p in found}.intersection(p.id for p in refreshed)
    assert (await client.delete(path, headers=h)).status_code == 200
    assert not points(w, doc)
    assert (await client.get(path, headers=h)).status_code == 404
    async with engine.connect() as db:
        assert not await db.scalar(text("SELECT count(*) FROM chunks WHERE workspace_id=:w AND document_id=:d"),
                                   dict(w=w,d=doc))
    assert len(points(other_w, UUID(second.json()["id"]))) == 2


@pytest.mark.anyio
async def test_txt(client):
    h, w, url = await setup_base(client)
    raw = ("Demo:   rivers flow downstream.\r\n" * 70).encode()
    result = await client.post(url, headers=h, files={"file":("demo.txt", raw, "text/plain")})
    assert result.status_code == 201, result.text
    info = result.json()
    assert info["chunk_count"] >= 3 and info["pages"] == 1
    from qdrant_client import QdrantClient
    from app.core.db import settings
    app.state.index.client.close()
    q = QdrantClient(path=str(settings.qdrant_path))
    app.state.index.client = q
    rows, _ = q.scroll(COLLECTION, scroll_filter=scope(w, UUID(info["id"])), with_vectors=True)
    assert len(rows) == info["chunk_count"]
    assert all(len(p.vector)==384 and "   " not in p.payload["content"] for p in rows)
    assert (await client.delete("/documents/"+info["id"], headers=h)).status_code == 200


@pytest.mark.anyio
async def test_invalid(client):
    h, _, url = await setup_base(client)
    for name, body, code in [
        ("empty.txt",b"",422), ("space.txt",b" \n",422), ("bad.pdf",b"fake",422),
        ("blank.pdf",sample_pdf(True),422), ("x.exe",b"bad",415),
        ("bad.txt",b"\xff",422), ("binary.txt",b"x\x00",422),
        ("../x.txt",b"x",415), ("large.txt", b"a"*(20*1024**2+1),413)]:
        files = {"file":(name,body,"application/octet-stream")}
        assert (await client.post(url, headers=h, files=files)).status_code == code, name
    assert (await client.post(url, files={"file":("demo.txt",b"hello","text/plain")})).status_code in (401,403)


def test_overlap():
    _, parts = extract("demo.txt","text/plain",b"x"*900)
    assert [len(s) for _,s in parts] == [800,220]

@pytest.mark.anyio
async def test_viewer_documents(client):
    h, w, url = await setup_base(client)
    files = {"file": ("demo.txt", b"Viewer permissions demo.", "text/plain")}
    response = await client.post(url, headers=h, files=files)
    path = "/documents/" + response.json()["id"]
    async with engine.begin() as db:
        await db.execute(text("UPDATE memberships SET role='viewer' WHERE workspace_id=:w"), dict(w=w))
    assert (await client.get(path, headers=h)).status_code == 200
    assert (await client.post(url, headers=h, files=files)).status_code == 403
    assert (await client.post(path+"/reindex", headers=h)).status_code == 403
    assert (await client.delete(path, headers=h)).status_code == 403


@pytest.mark.anyio
async def test_recover_missing_model(client):
    from app.core.db import settings
    h, _, url = await setup_base(client)
    original = settings.model_path
    encoder.cache_clear()
    try:
        settings.model_path = original / "missing-model"
        failed = await client.post(url, headers=h, files={"file": ("retry.txt", b"Retry demo.", "text/plain")})
        assert failed.status_code == 503
        path = "/documents/" + failed.json()["detail"]["id"]
        assert (await client.get(path, headers=h)).json()["status"] == "failed"
    finally:
        settings.model_path = original
    retried = await client.post(path+"/reindex", headers=h)
    assert retried.json()["status"] == "ready"
    assert (await client.delete(path, headers=h)).status_code == 200
