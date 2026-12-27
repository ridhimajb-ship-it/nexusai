"""Isolated Windows microbenchmark using only the bundled Cedar fixture."""
import asyncio
import json
import os
import statistics
import subprocess
import sys
from pathlib import Path
from time import perf_counter
from uuid import UUID

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from app.services.evaluation.benchmark import Corpus, DATA, Options, trial, settings, encoder
from app.services.retrieval.search import reranker


def measure(fn):
    t = perf_counter()
    result = fn()
    return result, round(1000*(perf_counter()-t), 2)


async def profile():
    report = {}
    for name, fn in (("encoder", encoder), ("reranker", reranker)):
        model, report[name] = measure(fn)
        again, report[name+"_repeat"] = measure(fn)
        assert again is model
    opt = Options()
    runs = []
    for _ in range(3):
        corpus, ms = measure(lambda: Corpus(UUID(int=42), opt))
        runs.append(ms)
        corpus.close()
    report["corpus_ms"] = runs
    corpus = Corpus(UUID(int=42), opt)
    try:
        query = lambda: corpus.search(DATA["cases"][0]["question"], "hybrid", opt)
        corpus.index.clear_sparse()
        report["bm25_rebuild"] = measure(query)[1]
        report["bm25_cached"] = measure(query)[1]
        rows = [await trial(corpus, case, "hybrid_rerank", opt) for case in DATA["cases"][:10]]
        for field in ("retrieval_ms","rerank_ms","generation_ms","total_ms"):
            report[field] = statistics.median(row[field] for row in rows)
        report["ranks"] = [[c["filename"] for c in r["chunks"]] for r in rows]
        report["rss_bytes"] = int(subprocess.check_output(["powershell","-NoProfile","-Command",
            f"(Get-Process -Id {os.getpid()}).WorkingSet64"]))
        report["model_bytes"] = sum(p.stat().st_size for d in (settings.model_path,settings.reranker_path)
                                    for p in d.rglob("*") if p.is_file())

    finally:
        corpus.close()
    if "--paired" in sys.argv:
        # Same model instance, alternating order, fresh memory index per measurement.
        from app.services.embeddings.index import Index
        from app.services.ingestion.extract import extract
        from uuid import uuid5
        workspace, base = UUID(int=42), UUID(int=43)
        def ingest(batch):
            index = Index(memory=True)
            try:
                pending = []
                for label, content in DATA["documents"].items():
                    doc = uuid5(base, label)
                    name = label + ".txt"
                    _, parts = extract(name, "text/plain", content.encode())
                    chunks = [dict(id=uuid5(doc,str(i)), page=p, content=c, ordinal=i)
                              for i,(p,c) in enumerate(parts)]
                    if batch:
                        pending.extend(dict(x, document=doc, name=name) for x in chunks)
                    else:
                        index.replace(workspace,doc,base,name,chunks)
                if batch:
                    index.insert(workspace,base,pending)
            finally:
                index.client.close()
        for batch in (False,True):
            ingest(batch)
        report["per_file"], report["batched"] = [], []
        for batch in (False,True,True,False)*3:
            report["batched" if batch else "per_file"].append(measure(lambda: ingest(batch))[1])
    print(json.dumps(report))


if __name__ == "__main__":
    asyncio.run(profile())
