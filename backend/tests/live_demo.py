import os
import pytest
from test_api import client, anyio_backend, setup_base

QUESTION = "What are Saturn's rings made of?"


@pytest.mark.anyio
@pytest.mark.skipif(os.getenv("NEXUS_LIVE_DEMO") != "1", reason="opt-in free demo only")
async def test_live(client):
    h, _, url = await setup_base(client)
    files = {"file": ("demo.txt", b"Saturn's rings are made of ice particles.", "text/plain")}
    assert (await client.post(url, headers=h, files=files)).status_code == 201
    path = url.removesuffix("/documents") + "/chat"
    result = await client.post(path, headers=h, json=dict(question=QUESTION,provider="gemini"))
    print("LIVE", result.status_code, result.text[:900])
    assert result.status_code == 200 and result.json()["citations"]
    data = dict(question="What material are they made of?",provider="gemini",
                conversation_id=result.json()["conversation_id"])
    follow = await client.post(path, headers=h, json=data)
    print("FOLLOW", follow.status_code, follow.text[:900])
    assert follow.status_code == 200 and follow.json()["citations"]
