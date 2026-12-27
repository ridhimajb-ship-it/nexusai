import pytest
from test_api import client, anyio_backend, setup_base


@pytest.mark.anyio
async def test_workspace(client):
    h, _, url = await setup_base(client)
    other, _, _ = await setup_base(client)
    assert (await client.get("/workspace")).status_code in (401, 403)
    result = await client.post(url, headers=h, files={"file": (
        "guide.txt", b"Saturn has rings made of ice.", "text/plain")})
    assert result.status_code == 201
    base = url.removesuffix("/documents")
    chat = (await client.post(base+"/chat", headers=h, json={
        "question": "What are Saturn's rings made of?"})).json()
    summary = (await client.get("/workspace", headers=h)).json()
    assert summary["chat"]["queries"] == summary["chat"]["timed"] == 1
    assert summary["chat"]["mean_ms"] > 0
    assert summary["documents"][0]["chunk_count"] == 1
    assert len(summary["bases"]) == 1 and summary["gemini_model"] is None
    assert summary["conversations"][0]["updated_at"]
    assert summary["conversations"][0]["id"] == chat["conversation_id"]
    history = base+"/conversations/"+chat["conversation_id"]
    turn = (await client.get(history,headers=h)).json()[0]
    assert turn["citations"] == chat["citations"] and turn["citations"]
    second = (await client.get("/workspace",headers=other)).json()
    assert second["chat"]["queries"] == 0 and second["chat"]["mean_ms"] is None
    assert not second["documents"] and not second["conversations"]
    assert second["bases"] != summary["bases"]
    await client.delete("/documents/"+result.json()["id"],headers=h)
    assert not (await client.get(history,headers=h)).json()[0]["citations"]
