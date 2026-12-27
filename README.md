# NexusAI

**A document assistant that lets you inspect why a passage was retrieved, where an answer came from and when the system should have declined to answer.**

A policy question might describe a refund in everyday language or name a form like `RF-110`. Those queries reward different search methods. NexusAI lets you ask both against a private document collection, inspect the evidence, then compare three retrieval strategies on the same labeled questions.

[Windows setup](#run-locally-on-windows) · [Benchmark](#what-the-benchmark-shows) · [Demo script](docs/DEMO_SCRIPT.md) · [Architecture](docs/ARCHITECTURE.md) · [Deployment assessment](docs/DEPLOYMENT.md)

![Retrieval Playground comparing three rankings for the same Saturn question](docs/screenshots/playground.png)

## What you can do

- **Build a knowledge base.** Upload PDF and UTF-8 TXT files. Inspect processing state, detect duplicates, re-index or delete a document.
- **Ask follow-ups.** Open the cited passage, source file and PDF page behind an answer. The local provider extracts evidence on CPU. Optional Gemini integration is disabled by default.
- **Debug retrieval.** Adjust candidate count and final K. Inspect dense similarity, BM25, fusion and cross-encoder scores and timings.
- **Reproduce an experiment.** Run all or selected pipelines on the separate Cedar dataset. Pause, resume, filter failures and export CSV or JSON.

![Assistant with an expanded supporting passage from a synthetic document](docs/screenshots/assistant.png)

[Library](docs/screenshots/documents.png) · [Overview](docs/screenshots/overview.png) · [Dark theme](docs/screenshots/playground-dark.png) · [Mobile chat](docs/screenshots/mobile-chat.png) · [Settings](docs/screenshots/settings.png)

## What the benchmark shows

**97.7% is Recall@3 on answerable synthetic questions.** It measures the share of labeled sources found in three results. Answer quality is a separate question.

The recorded Cedar v2 run used 24 synthetic documents, 44 answerable questions, 10 unsupported questions, 10 candidates and K = 3. The same 54 questions went through each strategy for 162 trials. Timings include local extraction and validation.

| Strategy | Precision@3 | Recall@3 | MRR@3 | nDCG@3 | Correct refusals | Strict passes | Median total |
|---|---:|---:|---:|---:|---:|---:|---:|
| Dense | 38.6% | 96.6% | .943 | .943 | 3/10 | 21/54 | 39.66 ms |
| Dense + BM25 + RRF | 36.4% | 89.8% | .856 | .859 | 3/10 | 18/54 | 42.17 ms |
| Hybrid + MiniLM | 39.4% | 97.7% | .966 | .969 | 9/10 | 26/54 | 142.14 ms |

**The trade-off.** Reranking improved correct refusals but rejected 10 answerable questions, versus two for dense. It passed 17 answerable cases, versus 18 for dense. A strict pass requires all expected phrases and exactly the labeled sources with valid citations, or a refusal on an unsupported query. All 268 emitted references were traceable, yet only 66.7% of reranked citations pointed to gold sources.

This authored regression set has no independent holdout. Each file fits one chunk. Hardware, corpus and workload affect latency. These measurements do not predict real-world answer accuracy. [Methodology and failures](docs/EVALUATION_REPORT.md) · [Raw results](frontend/public/benchmarks/cedar.json) · [Offline RAGAS](docs/benchmarks/ragas.json)

![Evaluation page with the recorded reference run and question review](docs/screenshots/evaluation.png)

## System architecture

```mermaid
flowchart LR
  U[Browser] -->|HttpOnly cookie| N[Next.js route handler]
  N -->|Bearer JWT| A[FastAPI]
  A -->|Membership and scoped records| P[(PostgreSQL)]
  A -->|Dense vectors| Q[(Embedded Qdrant)]
  A -->|CPU inference| M[BGE and MiniLM]
  A -->|Optional| G[Gemini]
  A -->|Validated SSE| N
```

| Layer | Implementation |
|---|---|
| Interface | Next.js, TypeScript, Tailwind CSS, Lucide, Markdown |
| API and data | Python 3.11, FastAPI, SQLAlchemy async, Alembic, PostgreSQL |
| Retrieval | Sentence Transformers, Qdrant, BM25, Reciprocal Rank Fusion, cross-encoder |
| Verification | pytest, Playwright with Edge, offline RAGAS in a separate environment |

### Ingestion and retrieval

The owner uploads a document. The API validates and cleans text, preserves PDF page numbers, hashes the original bytes for deduplication and splits each page recursively. Defaults are 800 characters with 120 overlap. It encodes chunks with `BAAI/bge-small-en-v1.5` and indexes 384-dimensional normalized vectors. Only ready documents are eligible for retrieval.

```mermaid
flowchart TD
  A[Question and recent history] --> B[Standalone query]
  B --> C[Scope to workspace and base]
  C --> D[Dense cosine search]
  C --> S[BM25 sparse search]
  D -->|Dense only| K[Deduplicated top K]
  D --> F[Reciprocal Rank Fusion]
  S --> F
  F -->|Hybrid| K
  F -->|Reranked hybrid| R[MiniLM cross-encoder]
  R --> K
  K --> E[Evidence checks]
  E -->|Insufficient| X[Refuse]
  E -->|Supported| Y[Extract answer and validate citations]
```

1. **Dense** uses semantic similarity for paraphrases.
2. **Hybrid** adds lexical matching for terms and identifiers. Each branch contributes `1 / (60 + rank)` per result, using one-based ranks.
3. **Reranked hybrid** scores query-passage pairs with `cross-encoder/ms-marco-MiniLM-L-6-v2` before final selection. Scores are ranking signals, never factual confidence.

[Search implementation](backend/app/services/retrieval/search.py) · [Citation validation](backend/app/services/llm/dialogue.py) · [Evaluation runner](backend/app/services/evaluation/benchmark.py)

### Performance

Batching fresh synthetic points reduced median setup time for 24 files from **976.99 to 372.76 ms** in six paired samples per method. This result is specific to benchmark indexing. The updated process also showed a higher working set, about 792 MiB versus 655 MiB, and cold encoder loading took about 34 seconds in one run. [Profile and trade-offs](docs/PERFORMANCE_REPORT.md)

## Run locally on Windows

Use Windows x64, PowerShell, Git, [uv](https://docs.astral.sh/uv/), Node.js 24 with npm 11 and Microsoft Edge for browser tests. Start in a fresh folder. Downloads require internet. Local inference requires no API key, Docker or paid service.

```powershell
git clone https://github.com/ridhimajb-ship-it/nexusai.git
Set-Location nexusai
uv venv --python 3.11 --no-project .venv
uv pip install -r backend/test.lock
uv pip check
npm.cmd ci --prefix frontend
npm.cmd install --prefix .venv/pg --ignore-scripts --no-audit --no-fund @embedded-postgres/windows-x64@17.0.0-beta.14
powershell -ExecutionPolicy Bypass -File scripts/model.ps1
powershell -ExecutionPolicy Bypass -File scripts/reranker.ps1
powershell -ExecutionPolicy Bypass -File scripts/dev.ps1
```

Open [127.0.0.1:3000](http://127.0.0.1:3000). Register with a 12–256 character password. Create a knowledge base, upload the [demo text](docs/demo/saturn.txt) and ask *What are Saturn's rings made of?* Allow time for model loading on the first request.

**Everyday startup** from the project root uses one command.

```powershell
powershell -ExecutionPolicy Bypass -File scripts/dev.ps1
```

The launcher starts PostgreSQL on 55438, verifies migrations, opens embedded Qdrant, starts FastAPI on 8000 and Next.js on 3000. Ctrl+C stops the API and UI. PostgreSQL stays running. To stop that database separately, use `powershell -ExecutionPolicy Bypass -File scripts/local_db.ps1 stop`. With web services stopped, append `-Check` to the launcher for a startup and shutdown check. Inspect `.local/dev.log` for diagnostics.

### Configuration

On a fresh local installation **let the launcher create the root .env** with generated credentials. A pre-existing .env prevents fresh local database initialization. Never commit .env, .local or .venv. Use [.env.example](.env.example) as a reference for an external database and launch with `-ExternalDatabase`.

| Variable | Purpose |
|---|---|
| DATABASE_URL, JWT_SECRET | Async PostgreSQL URL and private signing secret. Use a unique random secret of at least 32 bytes. |
| JWT_EXPIRE_MINUTES | 30 by default |
| MODEL_PATH, RERANKER_PATH, QDRANT_PATH | Default to .local/bge, .local/reranker and .local/qdrant |
| MAX_UPLOAD_MB, CHUNK_SIZE, CHUNK_OVERLAP | 20, 800 and 120 |
| AUTH_PER_MINUTE, API_PER_MINUTE | Shared worker budgets of 60 and 600 |
| GEMINI_ENABLED, GEMINI_API_KEY, GEMINI_MODEL, GEMINI_TIMEOUT | Optional backend-only provider. Off by default. Enabling it can send passages, questions and history to Google. Review privacy and billing before use. |
| NEXUS_BACKEND, NEXUS_PUBLIC_ORIGIN | Next server process only. Local launcher sets the API address. Public hosting requires an exact HTTPS origin. |

## Verify the project

The local regression suite covers **27 backend tests and four browser tests** including expiry, service unavailability, upload, chat, citations, retrieval comparison, evaluation exports and deletion. It uses isolated PostgreSQL and Qdrant, local models and synthetic documents. Gemini failures and selected storage faults are simulated.

```powershell
powershell -ExecutionPolicy Bypass -File scripts/test_backend.ps1
npm.cmd run typecheck --prefix frontend
npm.cmd run lint --prefix frontend
npm.cmd run build --prefix frontend
powershell -ExecutionPolicy Bypass -File scripts/test_backend.ps1 -Browser
.\.venv\Scripts\python.exe scripts/verify_benchmark.py frontend/public/benchmarks/cedar.json
```

Keep 55439, 18000, 13000 and 13001 free for tests. Browser tests refresh demo screenshots. Test clusters stay under ignored .venv. For a new measurement, choose **RAG Evaluation**, all strategies, 10 candidates and K = 3, then run and export JSON. The verifier checks saved results against labels. The dashboard runs inference.

## Security and limits

This is a local portfolio application. The public repository contains code and synthetic examples. There is no hosted user service. Argon2 hashes, signed sessions, current membership checks and workspace filters protect access. Document text is untrusted. Injection filtering and citation checks can miss misleading content.

- **Pillow** remains flagged for [CVE-2026-137940](https://github.com/advisories/GHSA-rr9w-vmjp-9cg9). NexusAI does not use the affected ImageMath operations. Keep image processing disabled and retest a patched release when available.
- Indexing is synchronous. Embedded Qdrant requires one worker. An interrupted write may require re-indexing. Scanned PDFs need OCR outside this app.
- Before serving public traffic, isolate PDF parsing, enforce edge quotas and timeouts, configure TLS and least-privilege storage, and test backup restoration. Future evaluation should use held-out multi-page documents.

[Security report](docs/SECURITY_REPORT.md) · [Deployment options](docs/DEPLOYMENT.md) · [Technical interview guide](docs/FINAL_INTERVIEW_GUIDE.md) · [Project history](PROJECT_PROGRESS.md)
