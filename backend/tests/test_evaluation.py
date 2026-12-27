import pytest
from uuid import uuid4
from sqlalchemy import text
from test_api import account, anyio_backend, client
from app.core.db import engine
from app.services.evaluation.benchmark import DATA, STRATEGIES, summarize


def test_labels():
    assert len(DATA["cases"]) >= 50
    assert len({q["id"] for q in DATA["cases"]}) == len(DATA["cases"])
    for case in DATA["cases"]:
        assert bool(case["sources"]) == bool(case["facts"])
        assert case["reference"]
        assert [x["id"] for x in case["support"]] == case["sources"]
        assert all(p["passage"] == DATA["documents"][p["id"]] for p in case["support"])
        gold = " ".join(DATA["documents"][s] for s in case["sources"])
        assert all(f.lower() in gold.lower() for f in case["facts"])


@pytest.mark.anyio
async def test_run(client):
    _, owner = await account(client)
    _, other = await account(client)
    path = "/evaluations"
    assert (await client.get(path)).status_code in (401,403)
    assert (await client.post(path, headers=owner, json=dict(candidates=1,top_k=5))).status_code == 422
    created = await client.post(path, headers=owner, json={})
    assert created.status_code == 201
    url = path + "/" + created.json()["id"]
    assert (await client.get(path, headers=other)).json() == []
    assert (await client.get(url, headers=other)).status_code == 404
    assert (await client.post(url+"/resume", headers=other)).status_code == 404
    assert (await client.get(path+"/"+str(uuid4()),headers=owner)).status_code == 404
    first = await client.post(url+"/resume",headers=owner)
    assert first.status_code == 200, first.text
    partial = first.json()
    assert partial["results"] and partial["summary"] is None
    assert (await client.get(url,headers=owner)).json() == partial
    for _ in range(len(DATA["cases"])):
        result = (await client.post(url+"/resume", headers=owner)).json()
        if result["finished_at"]:
            break
    rows = result["results"]
    assert len(rows) == len(STRATEGIES)*len(DATA["cases"])
    assert len({(r["case_id"],r["strategy"]) for r in rows}) == len(rows)
    assert all(r["total_ms"]>0 and r["chunks"] for r in rows)
    assert all(r["metrics"]["valid_count"] == len(r["citations"]) for r in rows)
    assert result["summary"] == summarize(rows)
    assert (await client.post(url+"/resume",headers=owner)).json() == result
    import os
    if os.environ.get("NEXUS_RECORD_SYNTHETIC") == "1":
        from app.core.db import settings
        import json
        (settings.root / ".local" / "cedar-v2.json").write_text(json.dumps(result, indent=2)+"\n", encoding="utf-8")
    workspace = (await client.get("/workspace",headers=owner)).json()
    assert not workspace["bases"] and not workspace["conversations"]
    async with engine.begin() as db:
        await db.execute(text("UPDATE memberships SET role='viewer' WHERE user_id=:user_id AND workspace_id=:workspace_id"),workspace["account"])
    assert (await client.post(path, headers=owner,json={})).status_code == 403
    assert (await client.post(url+"/resume",headers=owner)).status_code == 403

@pytest.mark.anyio
async def test_subset_and_persisted_error(client, monkeypatch):
    from app.services.evaluation import benchmark
    _, h = await account(client)
    start = await client.post("/evaluations", headers=h, json={"strategies":["vector"]})
    url = "/evaluations/"+start.json()["id"]
    def broken(*args):
        raise OSError("private details")
    with monkeypatch.context() as patch:
        patch.setattr(benchmark,"Corpus",broken)
        from app.main import app
        assert app.state.corpus is None
        assert (await client.post(url+"/resume", headers=h)).status_code == 503
    read = (await client.get(url,headers=h)).json()
    assert read["failures"][0]["error_type"]=="OSError" and "private details" not in str(read)
    resumed = (await client.post(url+"/resume", headers=h)).json()
    assert len(resumed["results"]) == benchmark.BATCH
    assert {r["strategy"] for r in resumed["results"]} == {"vector"}
    assert resumed["failures"] == read["failures"]
