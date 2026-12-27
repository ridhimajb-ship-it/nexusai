# Cedar v2 evaluation report

On 25 December 2026 the isolated Windows backend suite recorded 162 local trials. [Full measurements and category counts](benchmarks/cedar.md) include mean, median, nearest-rank p95 and sample counts by stage. [Raw JSON](../frontend/public/benchmarks/cedar.json) contains the run UUID, timestamps, dataset digest, model revisions, package versions, questions, labels, passages, predictions and scores.

## Results

| Strategy | P@3 | Recall@3 | Hit@3 | MRR@3 | nDCG@3 | Strict | Refuse correctly | Total mean / median / p95 ms (54 each) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Dense |38.6%|96.6%|97.7%|.943|.943|21/54|3/10|157.20 / 39.66 / 809.86|
| BM25 + dense RRF |36.4%|89.8%|90.9%|.856|.859|18/54|3/10|136.91 / 42.17 / 613.86|
| RRF + MiniLM |39.4%|97.7%|97.7%|.966|.969|26/54|9/10|270.28 / 142.14 / 769.03|

## Protocol

[Labels](../backend/app/services/evaluation/cedar.json) cover 24 synthetic single-passage files. Of 54 questions, 10 are semantic, 8 exact, 3 identifier, 4 numerical, 4 paraphrase, 6 multi-source, 2 conflict, 6 factual, 1 adversarial and 10 unsupported. Reference text and supporting passages were authored separately from retrieval output. Only documents entered the isolated in-memory Qdrant index. The original subset was used during development, so this is a regression fixture with no independent holdout.

Use BAAI/bge-small-en-v1.5 on CPU, BM25, reciprocal rank fusion with constant 60 and cross-encoder/ms-marco-MiniLM-L-6-v2. Split size 800, overlap 120. Fetch 10 per branch, rerank at most 10, return three. Warm the selected strategies and rotate execution order across questions. Use the local extraction and citation gate for all. Exclude indexing, HTTP, database and metric calculation. Total includes scheduling and validation. Each stage has 54 observations per strategy including zero when skipped. One pass per question on shared hardware gives noisy tails. Hybrid's lower mean despite a higher median than dense warrants repeated idle runs.

## Failure analysis

Dense passed 4/10 semantic cases versus 3 hybrid and 1 reranked. Hybrid missed some gold evidence on five questions versus two dense and one reranked. Hybrid also cited extra sources on 28 trials versus 24 dense and 17 reranked. Reranking passed 4/6 multi-source questions versus 3/6 for both others. All passed both conflicts but failed the adversarial item. Small categories cannot support general conclusions.

Reranking added 101.36 ms median reranker time. Its six extra correct refusals over dense explain the overall gain despite one fewer answerable pass. Ten false refusals and 75% phrase coverage suggest inspecting the evidence gate separately from ranking. All 268 citations validated, yet only 49.5%, 43.5% and 66.7% respectively pointed to gold sources. Source traceability alone is insufficient.

## Offline scoring and limits

[Metric definitions and worked examples](INTERVIEW_GUIDE.md#phase-6-interview-walkthrough) distinguish deterministic retrieval, citation and refusal checks from custom proxies. Quote support was 100% across cited responses by construction. BGE cosine was .7821/.7706/.8213 and word F1 22.6/21.8/19.7 percent in table order. Lexical checks penalize paraphrase and verbose quotes.

[RAGAS 0.4.4 offline results](benchmarks/ragas.json) cover 44 answerable cases per strategy. ID precision and recall agree with P@3 and Recall@3 here. Full response normalized Levenshtein similarity was .1885/.1742/.2106. The two ID APIs emit deprecation warnings and are pinned in a separate environment. These scores do not measure truth. Semantic faithfulness, answer relevancy and correctness via an LLM judge were skipped. Three judges across 162 rows would mean up to 486 metric evaluations before retries and multi-call steps, plus 162 generations if replacing extraction. Actual requests and tokens depend on implementation. No Gemini calls, billing or paid services. Token counts are unavailable for extraction.

## Reproduce

Follow [Windows setup](../README.md), run scripts/dev.ps1 and choose RAG Evaluation as an owner. Select all three strategies, candidates 10 and K 3. Run and export JSON. Substitute its path below to score a new run. From the repository root with uv installed:

```powershell
.\.venv\Scripts\python.exe scripts/verify_benchmark.py frontend/public/benchmarks/cedar.json
uv venv --python 3.11 --no-project .local/ragas
uv pip install --python .local/ragas/Scripts/python.exe -r backend/ragas.lock
.\.local\ragas\Scripts\python.exe scripts/ragas_local.py frontend/public/benchmarks/cedar.json .local/ragas-results.json
```

The verifier checks labels, passage membership, strategy coverage, deterministic scores, cosine presence/range and aggregates. It does not independently re-embed answers or verify timing. Compare outputs by dataset hash and configuration. Timing and tied ranks may vary.

## Repeatability check

The first successful Playwright export passed the verifier with the same Recall@3 and strict counts. Its mean totals were 34.20, 34.97 and 116.08 ms respectively, well below the reference run. These are separate measurements of the same protocol. The browser export is temporary and overwritten on each successful run. Use the linked reference JSON for the tables above.
