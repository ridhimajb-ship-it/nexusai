from collections import Counter, defaultdict
from functools import lru_cache
import re
from time import perf_counter
from typing import TYPE_CHECKING, Literal
from uuid import UUID

from fastapi import HTTPException
from pydantic import BaseModel, Field, model_validator
from qdrant_client import QdrantClient, models as m

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection
from starlette.concurrency import run_in_threadpool
if TYPE_CHECKING:
    from sentence_transformers import CrossEncoder

from app.core.db import settings
from app.services import bases
from app.services.embeddings.index import COLLECTION, Index, encoder
from app.services.identity import Principal

Strategy = Literal["vector", "hybrid", "hybrid_rerank"]


class Query(BaseModel, extra="forbid", str_strip_whitespace=True):
    question: str = Field(min_length=1, max_length=1000)
    strategy: Strategy = "hybrid_rerank"
    candidates: int = Field(20, ge=1, le=80)
    top_k: int = Field(5, ge=1, le=15)
    document_id: UUID | None = None
    page: int | None = Field(None, ge=1)

    @model_validator(mode="after")
    def limits(self):
        if self.candidates < self.top_k:
            raise ValueError("top_k exceeds candidates")
        return self


def elapsed(start: float) -> float:
    return round((perf_counter() - start) * 1000, 3)


def tokens(value: str) -> list[str]:
    return re.findall(r"\w+(?:[-.]\w+)*", value.casefold())


def rrf(*lists: list[str], k: int = 60) -> dict[str, float]:
    scores = defaultdict(float)
    for ranking in lists:
        for rank, key in enumerate(dict.fromkeys(ranking), 1):
            scores[key] += 1 / (k + rank)
    return dict(scores)


@lru_cache(maxsize=1)
def reranker() -> "CrossEncoder":
    from sentence_transformers import CrossEncoder

    if not (settings.reranker_path / "model.safetensors").is_file():
        raise RuntimeError("Missing local reranker weights")
    return CrossEncoder(str(settings.reranker_path), device="cpu", local_files_only=True)


def rerank(question: str, chunks: list[dict]) -> list[dict]:
    if not chunks:
        return []
    from torch.nn import Identity

    logits = reranker().predict([(question, c["content"]) for c in chunks],
                                activation_fn=Identity(), show_progress_bar=False)
    return sorted([dict(c, rerank=float(v)) for c, v in zip(chunks, logits, strict=True)],
                  key=lambda c: -c["rerank"])


def unique(chunks: list[dict]) -> list[dict]:
    seen = set()
    result = []
    for c in chunks:
        key = " ".join(c["content"].casefold().split())
        if key not in seen:
            result.append(c)
            seen.add(key)
    return result


class Sparse:
    """BM25 term weights with Qdrant IDF, isolated per base and chunk snapshot."""
    def __init__(self, workspace: str, base: str, rows: dict):
        self.client = QdrantClient(":memory:")
        self.client.create_collection("bm25", vectors_config={}, sparse_vectors_config={
            "terms": m.SparseVectorParams(modifier=m.Modifier.IDF)})
        counts = {i: Counter(tokens(r["content"])) for i, r in rows.items()}
        avg = sum(c.total() for c in counts.values()) / len(rows) or 1
        self.vocab = {}
        points = []
        for key, counts_i in counts.items():
            norm = 1.2 * (0.25 + 0.75 * counts_i.total() / avg)
            weights = {self.vocab.setdefault(t, len(self.vocab)): 2.2 * n / (n + norm)
                       for t, n in counts_i.items()}
            points.append(m.PointStruct(id=key, vector={"terms": m.SparseVector(
                indices=list(weights), values=list(weights.values()))},
                payload={"workspace_id": workspace, "base_id": base}))
        self.client.upsert("bm25", points)

    def search(self, query: Query, where: m.Filter) -> list:
        terms = sorted({self.vocab[t] for t in tokens(query.question) if t in self.vocab})
        if not terms:
            return []
        vector = m.SparseVector(indices=terms, values=[1.] * len(terms))
        return self.client.query_points("bm25", query=vector, using="terms",
                                        query_filter=where, limit=query.candidates).points


def rank(index: Index, workspace: str, base: str, rows: dict, query: Query,
         compare: bool, start: float) -> dict:
    allowed = [i for i, r in rows.items()
               if (not query.document_id or str(query.document_id) == r["document_id"])
               and (not query.page or query.page == r["page"])]
    where = m.Filter(must=[
        m.FieldCondition(key="workspace_id", match=m.MatchValue(value=workspace)),
        m.FieldCondition(key="base_id", match=m.MatchValue(value=base)),
        m.HasIdCondition(has_id=allowed)])
    dense, sparse = [], []
    if allowed:
        vector = encoder().encode(query.question, normalize_embeddings=True).tolist()
        dense = index.client.query_points(COLLECTION, query=vector, query_filter=where,
                                          limit=query.candidates, with_payload=False).points
    dense_ms = elapsed(start)
    rankings = {"vector": [p.id for p in dense]}
    if compare or query.strategy != "vector":
        if allowed:
            key = (workspace, base, frozenset(rows))
            if index.sparse_key != key:
                index.clear_sparse()
                index.sparse = Sparse(workspace, base, rows)
                index.sparse_key = key
            sparse = index.sparse.search(query, where)
        fusion = rrf(rankings["vector"], [p.id for p in sparse])
        rankings["hybrid"] = sorted(fusion, key=fusion.get, reverse=True)
        for i, value in fusion.items():
            rows[i]["rrf"] = value
    for name, points in (("dense", dense), ("bm25", sparse)):
        for position, point in enumerate(points, 1):
            rows[point.id][name] = point.score
            rows[point.id][name + "_rank"] = position
    retrieval_ms = elapsed(start)
    results = {}
    for strategy, ids in rankings.items():
        candidates = unique([rows[i] for i in ids])[:query.candidates]
        chunks = candidates
        if strategy == "hybrid" and (compare or query.strategy == "hybrid_rerank"):
            before = perf_counter()
            ordered = rerank(query.question, candidates)
            results["hybrid_rerank"] = dict(chunks=ordered[:query.top_k],
                retrieval_ms=retrieval_ms, rerank_ms=elapsed(before))
        results[strategy] = dict(chunks=chunks[:query.top_k],
            retrieval_ms=dense_ms if strategy == "vector" else retrieval_ms, rerank_ms=0)
    return results if compare else results[query.strategy]


async def retrieve(db: AsyncConnection, user: Principal, base: UUID, query: Query,
                   state, compare: bool = False) -> dict:
    await bases.read(base, user, db)
    start = perf_counter()
    async with state.writer:
        data = await db.execute(text("""
            SELECT c.id::text AS chunk_id, c.document_id::text AS document_id,
                   c.content,c.page,c.ordinal,d.filename
            FROM chunks c JOIN documents d ON d.workspace_id=c.workspace_id AND d.id=c.document_id
            WHERE c.workspace_id=:w AND d.base_id=:b AND d.status='ready'
            ORDER BY c.id
        """), dict(w=user.workspace_id, b=base))
        rows = {row["chunk_id"]: dict(row) for row in data.mappings()}
        try:
            return await run_in_threadpool(rank, state.index, str(user.workspace_id),
                                           str(base), rows, query, compare, start)
        except (OSError, ValueError, RuntimeError) as exc:
            raise HTTPException(503, "Local retrieval unavailable. Check model files.") from exc
