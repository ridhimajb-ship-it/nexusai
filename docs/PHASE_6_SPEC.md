# Phase 6: RAG Evaluation, Benchmarking and Analytics

### 1. Benchmark dataset

Create at least 50 labeled questions with reference answers and independently identified supporting passages.

Include semantic questions, exact keyword queries, technical identifiers, numerical questions, paraphrased questions, multi-passage questions, contradictory evidence and unanswerable questions.

Use synthetic or appropriately licensed documents. Keep benchmark data separate from my personal uploaded documents.

### 2. Comparative retrieval evaluation

Compare all three existing retrieval strategies:

- Dense vector retrieval.
- Hybrid retrieval with BM25 and RRF.
- Hybrid retrieval with cross-encoder reranking.

Measure:

- Precision@K.
- Recall@K.
- Hit Rate@K.
- Mean Reciprocal Rank (MRR).
- NDCG@K.
- Retrieval latency.
- Reranking latency.

Use identical datasets and controlled configurations for fair comparisons.

### 3. Generation evaluation

Integrate RAGAS if dependency compatibility permits.

Evaluate:

- Faithfulness.
- Answer relevancy.
- Context precision.
- Context recall.
- Answer correctness.
- Citation validity.
- Appropriate refusal rate.
- Generation latency.
- Token consumption where available.

Distinguish deterministic metrics, heuristic checks and LLM-as-a-judge metrics.

Do not label custom heuristic metrics as RAGAS metrics.

Prioritise local evaluation. Estimate API usage and ask for permission before running Gemini-based evaluations. Do not enable billing or use paid services.

### 4. Experimentation framework

Support configurable retrieval strategies, candidate counts and top-k values.

Persist experiment configurations, dataset versions, model versions, per-question results, aggregate metrics, timestamps and failed evaluations.

Report mean, median and p95 latency with sample counts.

### 5. Evaluation dashboard

Add a RAG Evaluation page to the existing sidebar.

Include:

- Comparative performance charts.
- Retrieval metric tables.
- Latency comparisons.
- Experiment history.
- Individual question results.
- Retrieved evidence inspection.
- Failure analysis.
- CSV and JSON exports.

Enhance the overview dashboard with actual available query and latency statistics.

Maintain the existing professional dark and light themes.

### 6. Failure analysis

Identify where each retrieval strategy performs well or poorly.

Do not assume hybrid retrieval or reranking always improves performance. Explain actual accuracy and latency trade-offs.

### 7. Testing

- Run a real benchmark across all three retrieval pipelines.
- Unit-test metric calculations using known expected values.
- Test experiment persistence and workspace isolation.
- Verify report exports.
- Test the evaluation dashboard using Playwright.
- Rerun all existing backend and frontend regression tests.
- Run TypeScript checking, linting and production builds.
- Preserve my existing account, documents and conversations.

### 8. Documentation

Create docs/EVALUATION_REPORT.md containing actual measured results, methodology, dataset composition, experimental settings, failure analysis, limitations and reproduction instructions.

Update INTERVIEW_GUIDE.md with detailed explanations, formulas and worked examples for every evaluation metric.

Update README.md, ARCHITECTURE.md and PROJECT_PROGRESS.md.

Create a Git checkpoint after successful verification.

Never fabricate metrics or claim unverified functionality. Clearly report skipped evaluations and limitations.

Stop after Phase 6. Do not begin Phase 7 until instructed.
