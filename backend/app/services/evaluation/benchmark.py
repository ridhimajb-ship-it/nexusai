"""Local, deterministic demo labels. Ranking and answering use the production services."""
from datetime import datetime, timezone
from importlib.metadata import version
import hashlib
import json
import re
from pathlib import Path
from time import perf_counter
from uuid import UUID, uuid5

from fastapi import HTTPException
from pydantic import BaseModel, Field, model_validator
from sqlalchemy.ext.asyncio import AsyncConnection
from starlette.concurrency import run_in_threadpool

from app.core.db import settings
from app.services.embeddings.index import Index, encoder
from app.services.evaluation.metrics import ranked, mean, latency, supported_fraction, word_f1, context_scores
from app.services.evaluation.runs import Runs
from app.services.identity import Principal
from app.services.ingestion.extract import extract
from app.services.llm.dialogue import grounded, REFUSAL
from app.services.llm.provider import Extractive
from app.services.retrieval.search import Query, Strategy, rank, elapsed

DATA = json.loads(Path(__file__).with_name("cedar.json").read_text(encoding="utf-8"))
DIGEST = hashlib.sha256(json.dumps(DATA, sort_keys=True).encode()).hexdigest()
STRATEGIES = ("vector", "hybrid", "hybrid_rerank")
BATCH = 6


class Options(BaseModel, extra="forbid"):
    strategies: list[Strategy] = Field(default_factory=lambda: list(STRATEGIES), min_length=1, max_length=3)
    top_k: int = Field(3, ge=1, le=10)
    candidates: int = Field(10, ge=1, le=24)

    @model_validator(mode="after")
    def validate_pool(self):
        if len(set(self.strategies)) != len(self.strategies):
            raise ValueError("Duplicate strategies")
        if self.top_k > self.candidates:
            raise ValueError("top_k exceeds candidate pool")
        return self


def config(options: Options) -> dict:
    def revision(path: Path):
        file = path / "revision.txt"
        return file.read_text(encoding="utf-8-sig").strip() if file.exists() else "unknown"

    return dict(**options.model_dump(), dataset=DATA["name"], sha256=DIGEST,
                questions=len(DATA["cases"]), documents=len(DATA["documents"]),
                embedding_revision=revision(settings.model_path),
                reranker_revision=revision(settings.reranker_path),
                packages={name: version(name) for name in ("sentence-transformers","torch","qdrant-client")},
                provider="local", embedding="BAAI/bge-small-en-v1.5",
                reranker="cross-encoder/ms-marco-MiniLM-L-6-v2", rrf_k=60,
                chunk_size=settings.chunk_size, chunk_overlap=settings.chunk_overlap,
                protocol=3)


class Corpus:
    """One private in-memory Qdrant index. Never use the user's live collection."""
    def __init__(self, workspace: UUID, options: Options):
        self.workspace = workspace
        self.profile = options.model_dump()
        self.base = uuid5(workspace, DIGEST)
        self.index = Index(memory=True)
        self.rows = {}
        try:
            pending = []
            for label, content in DATA["documents"].items():
                filename = label + ".txt"
                doc = uuid5(self.base, label)
                _, parts = extract(filename, "text/plain", content.encode())
                chunks = []
                for i, (page, passage) in enumerate(parts):
                    key = uuid5(doc, str(i))
                    point = dict(page=page, ordinal=i, content=passage)
                    self.rows[str(key)] = dict(**point, chunk_id=str(key),
                                               document_id=str(doc), filename=filename)
                    chunks.append(dict(**point, id=key))
                pending.extend(dict(c, document=doc, name=filename) for c in chunks)
            self.index.insert(workspace, self.base, pending)
            for strategy in options.strategies:
                self.search("Warm up retrieval", strategy, options)
        except Exception:
            self.close()
            raise

    def close(self) -> None:
        self.index.clear_sparse()
        self.index.client.close()

    def search(self, question: str, strategy: str, options: Options) -> dict:
        query = Query(question=question, strategy=strategy, candidates=options.candidates, top_k=options.top_k)
        # rank adds branch scores in place. Do not leak scores into another trial.
        rows = {i: row.copy() for i, row in self.rows.items()}
        return rank(self.index, str(self.workspace), str(self.base), rows, query, False, perf_counter())


def score(case: dict, chunks: list[dict], answer: str, citations: list[dict], k: int) -> dict:
    gold = set(case["sources"])
    ids = {c["chunk_id"]: c for c in chunks}
    sources = [c["filename"].removesuffix(".txt") for c in chunks]
    cited = [c["filename"].removesuffix(".txt") for c in citations]
    valid = sum(c["chunk_id"] in ids and c["quote"] in ids[c["chunk_id"]]["content"]
                and c["filename"] == ids[c["chunk_id"]]["filename"]
                and c["page"] == ids[c["chunk_id"]]["page"]
                and f'[{c["reference"]}]' in answer for c in citations)
    facts = [bool(re.search(r"(?<!\w)" + re.escape(f) + r"(?!\w)", answer, re.I))
             for f in case["facts"]]
    refused = answer == REFUSAL
    correct = (all(facts) and set(cited) == gold and valid == len(cited)) if gold else refused
    passages = [c["content"] for c in chunks]
    quotes = [c["quote"] for c in citations]
    context = context_scores(sources, gold, case["facts"], passages)
    return dict(**ranked(sources, gold, k), **context,
                faithfulness_proxy=supported_fraction(quotes, passages),
                answer_f1=word_f1(" ".join(quotes), case["reference"]) if gold else None, refused=refused, passed=correct,
                fact_coverage=mean(facts), refusal_correct=None if gold else int(refused),
                citation_recall=len(gold.intersection(cited))/len(gold) if gold else None,
                cited_count=len(cited), valid_count=valid,
                relevant_count=sum(s in gold for s in cited))


def diagnose(case: dict, metrics: dict, citations: list) -> list[str]:
    if metrics["passed"]:
        return []
    if not case["sources"]:
        return ["Unsupported answer"]
    issues = []
    if metrics["recall"] < 1:
        issues.append("Incomplete retrieval")
    if metrics["refused"]:
        issues.append("False refusal")
    elif metrics["fact_coverage"] < 1:
        issues.append("Missing reference fact")
    if metrics["relevant_count"] < len(citations):
        issues.append("Extra source")
    if metrics["valid_count"] != len(citations):
        issues.append("Invalid citation")
    return issues or ["Source mismatch"]


async def trial(corpus: Corpus, case: dict, strategy: str, options: Options) -> dict:
    started_at = datetime.now(timezone.utc).isoformat()
    start = perf_counter()
    found = await run_in_threadpool(corpus.search, case["question"], strategy, options)
    lines, citations, generation = await grounded(case["question"], found["chunks"], Extractive())
    total = elapsed(start)
    answer = "\n".join(lines)
    metrics = score(case, found["chunks"], answer, citations, options.top_k)
    metrics["relevance_cosine"] = None
    if citations:
        def relevance():
            q, a = encoder().encode([case["question"], " ".join(c["quote"] for c in citations)],
                                    normalize_embeddings=True, show_progress_bar=False)
            return float(q @ a)
        metrics["relevance_cosine"] = await run_in_threadpool(relevance)
    return dict(started_at=started_at, finished_at=datetime.now(timezone.utc).isoformat(),
                reference=case["reference"], support=case["support"], generation_tokens=None,
                failure_reasons=diagnose(case, metrics, citations), case_id=case["id"], category=case["category"], question=case["question"],
                sources=case["sources"], facts=case["facts"], strategy=strategy,
                answer=answer, citations=citations, metrics=metrics, total_ms=total,
                generation_ms=generation, **found)


def summarize(rows: list[dict]) -> dict:
    summary = {}
    for strategy in dict.fromkeys(r["strategy"] for r in rows):
        group = [row for row in rows if row["strategy"] == strategy]
        metrics = [row["metrics"] for row in group]
        count = sum(m["cited_count"] for m in metrics)
        scores = {key: mean([m[key] for m in metrics]) for key in (
            "hit", "recall", "rr", "ndcg", "precision", "citation_recall", "passed",
            "refusal_correct", "fact_coverage", "context_precision", "context_recall",
            "relevance_cosine", "faithfulness_proxy", "answer_f1")}
        stages = {key: latency([row[key] for row in group]) for key in
                  ("retrieval_ms","rerank_ms","generation_ms","total_ms")}
        scores.update({key: value["mean"] for key, value in stages.items()})
        scores.update(latency=stages, p50_ms=stages["total_ms"]["median"],
                      p95_ms=stages["total_ms"]["p95"],
                      answered=sum(not m["refused"] for m in metrics),
                      citation_precision=sum(m["relevant_count"] for m in metrics)/count if count else None,
                      validity=sum(m["valid_count"] for m in metrics)/count if count else None,
                      citations=count, passed_count=sum(m["passed"] for m in metrics),
                      questions=len(group), answerable=sum(bool(r["sources"]) for r in group))
        summary[strategy] = scores
    return summary


async def advance(db: AsyncConnection, user: Principal, run_id: UUID, state) -> dict:
    repo = Runs(db, user)
    current = await repo.read(run_id, lock=True)
    if current["finished_at"]:
        return current
    cfg = current["config"]
    options = Options(top_k=cfg["top_k"], candidates=cfg["candidates"], strategies=cfg["strategies"])
    if cfg != json.loads(json.dumps(config(options))):
        raise HTTPException(409, "Benchmark configuration changed. Start a new run.")
    old = current["results"]
    completed = {(r["case_id"], r["strategy"]) for r in old}
    results = []
    strategies = options.strategies
    failed_case = failed_strategy = None
    async with state.eval_lock:
        try:
            if (state.corpus is None or state.corpus.workspace != user.workspace_id
                    or state.corpus.profile != options.model_dump()):
                if state.corpus:
                    state.corpus.close()
                    state.corpus = None
                state.corpus = await run_in_threadpool(Corpus, user.workspace_id, options)
            for n, case in enumerate(DATA["cases"]):
                offset = n % len(strategies)
                for strategy in strategies[offset:] + strategies[:offset]:
                    if (case["id"], strategy) not in completed:
                        failed_case, failed_strategy = case["id"], strategy
                        results.append(await trial(state.corpus, case, strategy, options))
                if len(results) >= BATCH * len(strategies):
                    break
        except Exception as exc:
            await repo.save(run_id, results, None)
            await repo.record_failure(run_id, failed_case, failed_strategy, type(exc).__name__)
            await db.commit()
            raise HTTPException(503, "Evaluation interrupted. Inspect the run and resume.") from exc
    all_rows = old + results
    done = len(all_rows) == len(DATA["cases"]) * len(strategies)
    await repo.save(run_id, results, summarize(all_rows) if done else None)
    return await repo.read(run_id)
