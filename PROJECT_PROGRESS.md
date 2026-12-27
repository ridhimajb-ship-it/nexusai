# Progress
| Phase | Scope | Done when | Status |
|---|---|---|---|
| 1 | Architecture, structure, plan | Environment checked, BM25 choice made | Verified environment and selected BM25. Docker and psql absent |
| 2 | FastAPI, Postgres, Alembic, JWT, roles | Auth and isolation tests pass | Passed on PostgreSQL |
| 3 | Ingestion, chunking, embeddings, Qdrant | A file is indexed, deduplicated, deleted | Verified |
| 4 | Three pipelines, citations, streaming | Cited answer and refusal both work | Verified locally and with live Gemini demo |
| 5 | UI, knowledge bases, chat | Upload-to-answer works in browser | Verified in Edge |
| 6 | 54-question evaluation, analytics | A real run is stored and charted | Verified locally |
| 7 | Security, tests, optimisation | Local regression and profiling | Verified locally with documented release gates |
| 8 | Finalisation and publication | Clean install, tests, privacy review | Published and verified, application stays local |

MVP: phases 2-5 with one workspace per user, PDF/TXT first.



## 2026-12-24 verification
- Windows 11 Pro for Workstations. Node 24.21.0, npm 11.19.0, Git 2.47.0.windows.2, uv 0.11.6. No .git directory, Docker or psql on PATH. Use explicit .venv Python 3.11.15 instead of system Python 3.14.5.
- Reviewed 24 original files. Selected FastEmbed BM25 with Qdrant IDF. Clarified identity bootstrap and citation checks before streaming.
- uv pip check passed for 38 packages. Python compileall passed. scripts/test_backend.ps1 migrated a fresh PostgreSQL cluster and ran 3 tests in 2.99 seconds, all passed after switching to async HTTPX. Server stopped.
- At the Phase 2 checkpoint, planned work covered PDF/TXT ingestion, tenant-scoped hashes, chunk provenance, embeddings, Qdrant indexing and deletion. No retrieval measurements yet. Persistent development database and deployment remain unconfigured.

## Phase 3 verification
- Local Git baseline 4193ade. Docker unavailable. Native PostgreSQL on 55438 and embedded Qdrant selected. scripts/local_db.ps1 restart preserved a development probe row. A fresh Python process reloaded BGE offline and retrieved the matching point from a separate on-disk probe collection. Probe data remains local.
- scripts/model.ps1 pins BAAI/bge-small-en-v1.5 revision 5c38ec7c405ec4b44b94cc5a9bb96e735b38267a. Normalized 384-dimensional CPU vectors, cosine distance. Alembic upgraded the development database to 002.
- uv pip check passed for 93 packages. powershell -ExecutionPolicy Bypass -File scripts/test_backend.ps1 passed 9 tests in 36.99 seconds on a fresh database. Includes all 3 Phase 2 tests. ReportLab PDF, TXT, overlap, invalid input, duplicates, viewer and cross-workspace denial, real model failure and recovery, Qdrant reopen, ranking, re-index and deletion passed. Test PostgreSQL stopped.
- Local single-worker setup. No OCR or distributed transaction. See README for setup, recovery and limits. At that checkpoint Phase 4 was pending. No retrieval benchmark or generation scores were measured.

## Phase 4 verification
- Environment: embedded qdrant-client 1.21.0 passed sparse IDF and native RRF smoke tests. google-genai 2.34.0 and sentence-transformers 5.7.0. The cross-encoder/ms-marco-MiniLM-L-6-v2 CPU model uses revision 233902d25c440f23af6f7d6e94d2946bac0bee0a. Alembic 003 adds private conversations and turns.
- Offline command: powershell -ExecutionPolicy Bypass -File scripts/test_backend.ps1. All 9 existing tests and 8 Phase 4 cases passed in the first full run (17 in 27.40 seconds). New tests cover rank arithmetic, comparison, semantic PDF questions, exact TXT codes, duplicate context, metadata, chat, SSE, follow-ups, access checks, deletion, insufficient context, conflicting policies, injection, fabricated citations and mocked 429, 500 and 408 failures.
- Example measurements from that run, milliseconds, four original chunks (two pages plus two TXT files), candidates 4 and top_k 3. First compare: dense 23.677, cumulative hybrid 40.460, additional rerank 123.347. Repeated compare: dense 25.183, cumulative hybrid 25.824, additional rerank 20.712. Separate local PDF chat: retrieval 32.569, rerank 15.635, extractive generation and validation 0.185. Shared work and cold starts make these unsuitable for ranking strategies by speed or quality.
- Live command: powershell -ExecutionPolicy Bypass -File scripts/test_backend.ps1 -LiveDemo. Google Gemini 3.1 Flash-Lite returned an exact ice-particle quote from demo.txt page 1. The second run measured retrieval 306.965 ms, reranking 98.572 ms and generation 5401.860 ms. The first two full demos received 503 on the follow-up. Isolated live rewrite succeeded. Sanitized diagnostics identified an upstream Answer ServerError on the second demo. Added one bounded 502/503 retry.
- Final live demo passed (1 test in 38.55 s). First turn: retrieval 335.516 ms, rerank 119.191 ms, generation 18371.059 ms. Follow-up: rewrite 1997.662 ms, retrieval 100.200 ms, rerank 52.716 ms, generation 807.886 ms. Both responses cited the same matching chunk. Only synthetic demo content was used. No live quota, adversarial or load testing.
- Final offline rerun after retry configuration and semantic paraphrase check: 17 passed in 16.66 s. uv pip check reported 98 compatible packages and alembic current reported 003 (head). Remaining limits include buffered SSE, single-worker index access, heuristic grounding, variable provider latency and retained chat text. No benchmark superiority claim. Stopped before Phase 5.

## Phase 5 verification
- Next.js 16.5.3, React 19.3.1, TypeScript 5.9.3, Tailwind 4.3.5, Geist, shadcn/ui, Radix, Lucide, Sonner and Playwright 1.66.1 on Windows x64, Node 24.21.0 and npm 11.19.0. Locked frontend dependencies. The preset's import plugin rejected ESLint 10, so the project uses the official Next.js plugin directly with TypeScript and React Hooks rules. No forced peer resolution.
- OpenAPI and the FastAPI implementation were inspected before building the client. Added GET /workspace, migration 004 and citation hydration for saved conversations. Older messages retain unknown dates. Controls respect owner or viewer access.
- scripts/test_backend.ps1 passed 18 tests in 28.07 seconds (all 17 prior tests and the workspace test). uv pip check found 98 compatible packages. npm audit reported zero known vulnerabilities. npm run typecheck, npm run lint and npm run build passed.
- scripts/test_backend.ps1 -Browser passed 3 tests in 1.3 minutes. Headless Microsoft Edge used the production web build, FastAPI, PostgreSQL, Qdrant, BGE and MiniLM. The final lifecycle test took 11.7 seconds. Verified registration, logout and login, knowledge base creation, TXT upload, PDF drag-and-drop, re-index, invalid and duplicate input, chat SSE, expanded citation, refusal, restored history, dashboard totals, comparison, themes, mobile navigation, deletion and logout. Checked expected HTTP 422 and 409 responses. No unexpected browser console or API errors in the lifecycle. Separate cases covered a disconnected API and an expired signed JWT.
- Reviewed desktop, dark and mobile screenshots in docs/screenshots. Fixed file sizing, comparison alignment and mobile chat timing visibility. Verified scripts/dev.ps1 on the configured machine with /login 200 and unauthenticated /api/workspace 401. Terminal automation did not forward Ctrl+C, so the smoke-test API was stopped explicitly and both listeners exited. Normal interactive Ctrl+C shutdown remains unverified.
- Limits: single local worker and synchronous indexing, full workspace snapshot, buffered SSE, a single browser engine with desktop and mobile viewports, no live Gemini in browser tests, no production deployment or labeled evaluation. Phase 6 results follow below.

## Phase 6 - 25 December 2026

- Startup checkpoint 3a086b3. Applied additive migrations 005 and 006. Development login and synthetic reference returned HTTP 200. Anonymous /evaluations returned 401.
- [Specification](docs/PHASE_6_SPEC.md), [report](docs/EVALUATION_REPORT.md), [dashboard](docs/screenshots/evaluation.png). Owners can run selected strategies, pause, resume and inspect errors. Workspace members can review trials, timings, sources and export CSV/JSON. Overview includes user query counts and measured timings.
- Cedar v2, 24 synthetic documents, 54 questions, three local strategies, ten candidates, K=3. Recorded 162 trials on the isolated test cluster. Strict results dense 21, hybrid 18, reranked 26. Offline RAGAS 0.4.4 scored 132 answerable trials. No external judge or live Gemini evaluation.
- Backend suite passed 23 tests in 111.20 s including isolation, failure persistence and metric examples. TypeScript, ESLint and production build passed. Four Edge tests passed including expiry, unavailable backend, workspace lifecycle, evaluation reload and exports. Commands from the root follow.

```powershell
powershell -ExecutionPolicy Bypass -File scripts/test_backend.ps1
Push-Location frontend
npm.cmd run typecheck
npm.cmd run lint
npm.cmd run build
Pop-Location
powershell -ExecutionPolicy Bypass -File scripts/test_backend.ps1 -Browser
```

The benchmark is synthetic and local. No production load, semantic judge or independent holdout. Earlier chat messages have no timing history. Work stopped at Phase 6.

The first browser suite passed. A subsequent run exposed a slow cold index and expiry during evaluation under the one-minute test JWT. The harness now runs the signed expiry check separately with a one-minute lifetime and allows ten minutes for other test sessions. This only affects isolated tests. The application JWT configuration is unchanged.
Final browser rerun passed all three regular tests in 2.1 minutes and the separate expiry test in 1.1 minutes.

## Phase 7 - 27 December 2026

[Specification](docs/PHASE_7_SPEC.md) | [Findings and exact commands](docs/SECURITY_REPORT.md) | [Profile](docs/PERFORMANCE_REPORT.md)

- Upgraded PDF and ML dependencies. uv pip check passed for 106 and 94 packages. Both npm audits reported zero. Each Python lock retained the Pillow ImageMath advisory. New ingress budgets, HTTPS proxy settings, connection checks, service errors and local weight guards.
- Backend 27 passed in 66.31 s. TypeScript, ESLint, production build and all four browser tests passed. The full user journey included evaluation and export. Real 162-trial repeats retained Phase 6 recall and strict counts. Offline RAGAS repeated 132 answerable trials. Gemini errors were simulated.
- scripts/profile_local.py --paired measured 976.99 vs 372.76 ms median for 24-file setup. Higher observed cold load and memory are documented. No user-upload speedup claimed.
- Existing startup script rejected occupied ports, restarted successfully and preserved nine PostgreSQL table fingerprints. No live data reset or deployment. No external CI, paid calls, production TLS or public load test. Phase 8 pending.

## Phase 8 - finalisation

- [Repository](https://github.com/ridhimajb-ship-it/nexusai) published as a clean public snapshot using GitHub no-reply metadata. The development history remains local. Historical commit IDs in earlier notes refer to the private development timeline.
- [README](README.md) includes system and retrieval diagrams, real synthetic-workspace screenshots, setup, benchmark interpretation and limits. Placement materials include [61 technical questions and timed explanations](docs/FINAL_INTERVIEW_GUIDE.md), [three resume bullets](docs/RESUME.md) and a [two-minute demo](docs/DEMO_SCRIPT.md).
- Rehearsed the documented Windows installation from a separate checkout. Created a new Python 3.11 environment, installed backend/test.lock, ran uv pip check, npm ci, installed the pinned PostgreSQL package and downloaded both pinned models. scripts/dev.ps1 -Check initialized fresh credentials and storage, verified migration 006 and returned HTTP 200 for both services. Restored the original installation with scripts/dev.ps1 and confirmed unchanged aggregate fingerprints on nine tables.
- scripts/test_backend.ps1 passed 27 tests in 117.06 s. Windows denied one pytest cache rename in the disposable folder. Assertions were unaffected. npm run typecheck, lint and build passed. scripts/test_backend.ps1 -Browser passed three regular tests and the separate signed-expiry test. The full lifecycle used real isolated PostgreSQL, Qdrant, FastAPI, Edge, local models and production Next. Gemini and selected infrastructure failure cases were simulated. No live external generation.
- scripts/verify_benchmark.py validated both the reference and browser JSON. Recall@3 was 96.6%, 89.8%, 97.7% and strict pass counts were 21, 18 and 26 in dense, hybrid and reranked order. No general answer-accuracy claim.
- Audited history, tracked files, local logs, client assets and synthetic screenshots. Stored personal Git metadata stays out of the public tree. Automated pattern checks and OCR have limited coverage. Both npm audits returned zero. Both Python locks retain the Pillow advisory. See [deployment assessment](docs/DEPLOYMENT.md) for mitigation and the local-only hosting decision. No public service, paid resources or billing.
- Public snapshot 511d886 was cloned anonymously and matched the tested Git tree. A signed-out browser session returned HTTP 200, decoded all three embedded README screenshots and rendered both Mermaid diagrams. The original local development repository has no publication remote to prevent accidental publication of private commit metadata. Use a fresh clone of the public repository for future public updates.
- A two-minute silent captioned MP4 was produced locally from 15 synthetic browser captures. It is excluded from the public repository. The public demo script can be used to narrate a live walkthrough. Phase 8 concludes development.
