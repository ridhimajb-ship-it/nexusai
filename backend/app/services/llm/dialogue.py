import json
import re
from time import perf_counter
from typing import Literal
from uuid import UUID, uuid4

from fastapi import HTTPException
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection

from app.services import bases
from app.services.identity import Principal
from app.services.llm.provider import Answer, Extractive, Gemini, Provider
from app.services.retrieval.search import Query, elapsed, retrieve, tokens

REFUSAL = "Insufficient context in the selected documents."
INJECTION = re.compile(
    r"ignore.{0,60}instructions?|system prompt|disregard.{0,50}(rules|previous)|"
    r"reveal.{0,50}(secret|key|password)|developer message", re.I | re.S)
STOP = set("what when who where how which why does did are the was were from have for its "
           "that this them those with and they their about can has into tell please".split())


class Chat(Query):
    conversation_id: UUID | None = None
    provider: Literal["local", "gemini"] = "local"


def eligible(question: str, chunk: dict) -> bool:
    if INJECTION.search(chunk["content"]):
        return False
    if "rerank" in chunk:
        return chunk["rerank"] >= 0
    terms = {t for t in tokens(question) if len(t) > 2} - STOP
    matches = terms.intersection(tokens(chunk["content"]))
    return bool(matches) and (chunk.get("dense", 0) >= 0.55 or terms == matches)


def validate(answer: Answer, chunks: list[dict]) -> tuple[list[str], list[dict]]:
    by_id = {c["chunk_id"]: c for c in chunks}
    citations, lines = [], []
    for item in answer.evidence:
        c = by_id.get(item.chunk_id)
        quote = item.quote.strip()
        if not c or not quote or quote not in c["content"] or re.search(r"\[\d+\]", quote):
            return [REFUSAL], []
        if any(x["quote"] == quote for x in citations):
            continue
        citations.append(dict(chunk_id=item.chunk_id, document_id=c["document_id"],
            filename=c["filename"], page=c["page"], passage=c["content"], quote=quote,
            reference=len(citations)+1))
        lines.append(f'{quote} [{len(citations)}]')
    if lines and answer.conflict:
        lines.insert(0, "The retrieved sources disagree.")
    elif len(lines) > 1:
        lines.insert(0, "Relevant passages from the selected sources:")
    return lines or [REFUSAL], citations


async def history(db: AsyncConnection, user: Principal, base: UUID, conversation: UUID,
                  limit: int = 50) -> list[dict]:
    args = dict(w=user.workspace_id, b=base, u=user.user_id, c=conversation, n=limit)
    if not await db.scalar(text("""
        SELECT 1 FROM conversations WHERE workspace_id=:w AND base_id=:b AND user_id=:u AND id=:c
    """), args):
        raise HTTPException(404, "Conversation unavailable")
    data = (await db.execute(text("""
        SELECT question,standalone,response FROM turns
        WHERE workspace_id=:w AND conversation_id=:c ORDER BY seq DESC LIMIT :n
    """), args)).mappings().all()
    ids = [UUID(i) for row in data for i in row["response"]["ids"]]
    chunks = {}
    if ids:
        rows = await db.execute(text("""
            SELECT c.id,c.content,c.document_id,c.page,d.filename FROM chunks c
            JOIN documents d ON d.workspace_id=c.workspace_id AND d.id=c.document_id
            WHERE c.workspace_id=:w AND d.base_id=:b AND d.status='ready' AND c.id=ANY(:ids)
        """), dict(**args, ids=ids))
        chunks = {str(row["id"]): row for row in rows.mappings()}
    turns = []
    for row in reversed(data):
        response = row["response"]
        active = all(i in chunks for i in response["ids"])
        citations = []
        if active:
            for n, key in enumerate(response["ids"]):
                c = chunks[key]
                citations.append(dict(chunk_id=key, document_id=str(c["document_id"]),
                    filename=c["filename"], page=c["page"], passage=c["content"],
                    quote=response.get("quotes", [])[n] if response.get("quotes") else c["content"],
                    reference=n + 1))
        turns.append(dict(question=row["question"], standalone=row["standalone"],
                          answer=response["answer"] if active else "[Source unavailable]",
                          citations=citations))
    return turns


async def grounded(question: str, chunks: list[dict], provider: Provider) -> tuple[list[str], list[dict], float]:
    evidence = [c for c in chunks if eligible(question, c)]
    start = perf_counter()
    if evidence:
        selection = await provider.answer(question, evidence)
        lines, citations = validate(selection, evidence)
    else:
        lines, citations = [REFUSAL], []
    generation_ms = elapsed(start) if evidence else 0
    return lines, citations, generation_ms


async def chat(db: AsyncConnection, user: Principal, base: UUID, body: Chat, state) -> dict:
    await bases.read(base, user, db)
    prior = await history(db, user, base, body.conversation_id, 6) if body.conversation_id else []
    prior = [{k:v for k,v in turn.items() if k != "citations"} for turn in prior]
    provider = Gemini() if body.provider == "gemini" else Extractive()
    start = perf_counter()
    chat_started = start
    question = await provider.rewrite(body.question, prior)
    rewrite_ms = elapsed(start)
    result = await retrieve(db, user, base, body.model_copy(update={"question":question}), state)
    lines, citations, generation_ms = await grounded(question, result["chunks"], provider)
    chat_ms = elapsed(chat_started)
    conversation = body.conversation_id or uuid4()
    args = dict(w=user.workspace_id, b=base, u=user.user_id, c=conversation)
    if not body.conversation_id:
        await db.execute(text("""
            INSERT INTO conversations(workspace_id,base_id,user_id,id) VALUES (:w,:b,:u,:c)
        """), args)
    answer = "\n".join(lines)
    await db.execute(text("""
        INSERT INTO turns(workspace_id,conversation_id,question,standalone,response)
        VALUES (:w,:c,:q,:s,CAST(:r AS jsonb))
    """), dict(**args, q=body.question, s=question, r=json.dumps(
        dict(elapsed_ms=chat_ms, answer=answer, quotes=[c["quote"] for c in citations], ids=[c["chunk_id"] for c in citations]))))
    await db.commit()
    return dict(conversation_id=str(conversation), question=question, answer=answer,
                citations=citations, provider=body.provider, rewrite_ms=rewrite_ms,
                generation_ms=generation_ms, retrieval_ms=result["retrieval_ms"],
                rerank_ms=result["rerank_ms"])


async def events(result: dict):
    yield "event: citations\ndata: " + json.dumps(result["citations"]) + "\n\n"
    for line in result["answer"].splitlines():
        yield "event: text\ndata: " + json.dumps(line) + "\n\n"
    yield "event: done\ndata: " + json.dumps({k:v for k,v in result.items()
                                             if k not in ("citations", "answer")}) + "\n\n"
