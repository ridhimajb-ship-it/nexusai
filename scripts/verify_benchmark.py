"""Validate a Cedar JSON export against the checked-in labels and print a Markdown report."""
import json
import sys
from collections import Counter
from pathlib import Path

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / "backend"))
from app.services.evaluation.benchmark import DATA, DIGEST, score, summarize


def validate(report: dict) -> None:
    cfg = report["config"]
    strategies = cfg["strategies"]
    assert cfg["sha256"] == DIGEST and report["finished_at"]
    rows = report["results"]
    labels = {case["id"]: case for case in DATA["cases"]}
    actual = Counter((r["case_id"], r["strategy"]) for r in rows)
    assert actual == Counter((key, strategy) for key in labels for strategy in strategies)
    for row in rows:
        case = labels[row["case_id"]]
        assert all(row[k] == case[k] for k in ("question","category","sources","facts","reference","support"))
        assert 0 < len(row["chunks"]) <= cfg["top_k"]
        assert row["total_ms"] > 0
        for passage in row["chunks"]:
            assert passage["content"] in DATA["documents"][passage["filename"].removesuffix(".txt")]
        cosine = row["metrics"]["relevance_cosine"]
        assert (-1.001 <= cosine <= 1.001) if row["citations"] else cosine is None
        assert {k:v for k,v in row["metrics"].items() if k!="relevance_cosine"} == score(case, row["chunks"], row["answer"],
                                       row["citations"], cfg["top_k"])
    assert report["summary"] == summarize(rows)


def table(report: dict) -> None:
    cfg = report["config"]
    strategies = cfg["strategies"]
    print("# Cedar benchmark\n")
    print(f'Run `{report["id"]}` finished {report["finished_at"]}. '
          f'{cfg["questions"]} questions, {cfg["documents"]} synthetic documents, '
          f'{cfg["candidates"]} candidates, top {cfg["top_k"]}. Local extractive answers.\n')
    print("| Metric |"," | ".join(strategies),"|")
    print("|---|"+"---:|"*len(strategies))
    for key, label in [
        ("context_precision","Context precision"),("context_recall","Context fact recall"),
        ("answer_f1","Word F1"),("faithfulness_proxy","Quote support"),("relevance_cosine","Cosine"),
        ("hit","Hit rate@K"), ("precision","Precision@K"), ("recall","Recall@K"),
        ("rr","MRR@K"), ("ndcg","nDCG@K"), ("fact_coverage","Reference fact coverage"),
        ("citation_precision","Citation precision"), ("citation_recall","Citation recall"),
        ("validity","Citation validity"), ("refusal_correct","Correct refusals"),
        ("passed_count","Strict passes"), ("citations","Citations"),
        ("retrieval_ms","Mean retrieval (ms)"), ("rerank_ms","Mean rerank (ms)"),
        ("generation_ms","Mean generation (ms)"), ("total_ms","Mean total (ms)"),
        ("p50_ms","Median (ms)"), ("p95_ms","P95 (ms)")]:
        values = [report["summary"][s][key] for s in strategies]
        def fmt(v):
            if v is None:
                return "N/A"
            if key=="relevance_cosine": return f"{v:.4f}"
            if key in ("passed_count","citations"):
                return str(v)
            return f"{v:.2f}" if key.endswith("_ms") else f"{v:.1%}"
        print("|", label, "|", " | ".join(map(fmt, values)), "|")
    print("\n## Strict passes by category\n")
    print("| Category |"," | ".join(strategies),"|")
    print("|---|"+"---:|"*len(strategies))
    for category in sorted({case["category"] for case in DATA["cases"]}):
        values = []
        for strategy in strategies:
            trials = [r for r in report["results"] if r["category"]==category and r["strategy"]==strategy]
            values.append(f'{sum(r["metrics"]["passed"] for r in trials)}/{len(trials)}')
        print("|",category,"|"," | ".join(values),"|")
    print("\n| Strategy | Stage | N | Mean | Median | P95 |\n|---|---|---:|---:|---:|---:|")
    for strategy in strategies:
        for stage,v in report["summary"][strategy]["latency"].items():
            print(f'| {strategy} | {stage} | {v["n"]} | {v["mean"]:.3f} | {v["median"]:.3f} | {v["p95"]:.3f} |')
    for strategy in strategies:
        print("\n",strategy,dict(Counter(x for r in report["results"] if r["strategy"]==strategy for x in r["failure_reasons"])))
    print("\nOne local run on synthetic labels. See [methodology](../ARCHITECTURE.md#phase-6-evaluation) "
          "and [raw export](../../frontend/public/benchmarks/cedar.json). No independent quality or production latency claim.")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without -O to enable integrity checks")
    payload = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    validate(payload)
    table(payload)
