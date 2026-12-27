"""Evaluate completed Cedar exports offline. Use backend/ragas.lock."""
import asyncio
import json
import os
import sys
from importlib.metadata import version
from pathlib import Path
from statistics import fmean

os.environ.update(RAGAS_DO_NOT_TRACK="true", HF_HUB_OFFLINE="1")
for name in list(os.environ):
    if name.endswith("API_KEY"):
        del os.environ[name]

from ragas.dataset_schema import SingleTurnSample
from ragas.metrics import IDBasedContextPrecision, IDBasedContextRecall
from ragas.metrics.collections import NonLLMStringSimilarity


async def evaluate(report):
    precision, recall = IDBasedContextPrecision(), IDBasedContextRecall()
    similarity = NonLLMStringSimilarity()
    rows, summary = [], {}
    for strategy in report["config"]["strategies"]:
        group = []
        for r in report["results"]:
            if r["strategy"] != strategy or not r["sources"]:
                continue
            sample = SingleTurnSample(reference_context_ids=r["sources"], retrieved_context_ids=[
                c["filename"].removesuffix(".txt") for c in r["chunks"]])
            sim = await similarity.ascore(reference=r["reference"], response=r["answer"])
            group.append(dict(case_id=r["case_id"], strategy=strategy,
                              id_precision=await precision.single_turn_ascore(sample),
                              id_recall=await recall.single_turn_ascore(sample),
                              string_similarity=float(sim.value)))
        rows.extend(group)
        summary[strategy] = dict(n=len(group), **{k: fmean(x[k] for x in group)
            for k in ("id_precision", "id_recall", "string_similarity")})
    print(summary)
    return dict(ragas=version("ragas"), run=report["id"], summary=summary, results=rows)


if __name__ == "__main__":
    result = asyncio.run(evaluate(json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))))
    Path(sys.argv[2]).write_text(json.dumps(result, indent=2)+"\n", encoding="utf-8")
