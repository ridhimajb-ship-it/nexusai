# NexusAI architecture (final local implementation)

## System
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

## RAG pipeline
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
Pipelines: `vector` = dense only; `hybrid` = dense + BM25 + RRF; `hybrid_rerank` = hybrid + cross-encoder.

## Database
```mermaid
erDiagram
  USER ||--o{ MEMBERSHIP : has
  WORKSPACE ||--o{ MEMBERSHIP : has
  WORKSPACE ||--o{ KNOWLEDGE_BASE : owns
  KNOWLEDGE_BASE ||--o{ DOCUMENT : contains
  DOCUMENT ||--o{ CHUNK : splits
  WORKSPACE ||--o{ CONVERSATION : owns
  CONVERSATION ||--o{ TURN : contains
  WORKSPACE ||--o{ EVAL_RUN : owns
  EVAL_RUN ||--o{ EVAL_RESULT : records
  EVAL_RUN ||--o{ EVAL_FAILURE : logs
```

## Decisions
| Area | Choice | Why / trade-off |
|---|---|---|
| Tenancy | `workspace_id` on rows and Qdrant payloads, filter set server-side | Isolation covered by API tests |
| BM25 (selected) | BM25 term weighting and embedded Qdrant IDF | Scoped statistics and on-demand rebuilds from SQL |
| Embeddings | `BAAI/bge-small-en-v1.5` (384-d) | Runs on CPU; English only |
| Reranker | `cross-encoder/ms-marco-MiniLM-L-6-v2` | Small; adds latency |
| Jobs | Phase 3 synchronous indexing with thread offload and processing, ready, failed states | No queue; retry interrupted writes by ID |
| LangChain | Recursive text splitting | Retrieval logic stays visible and testable |
| RAGAS | Optional isolated offline scoring | Keeps its dependencies out of the API image |

## Risks
- Hosting: torch plus two models is likely too heavy for a small free instance. See [deployment review](DEPLOYMENT.md).
- Gemini is optional for chat. Local benchmarking makes no Gemini calls.
- Prompt injection can be reduced, not eliminated.

Register and locate identities globally by unique normalized email. Verify signed user and workspace IDs against current membership on every request. Use composite tenant keys for child references. Apply server filters to both retrieval branches before fusion. Only release citations that resolve to retrieved tenant chunks. Keep provider calls disabled until configured and approved.
One API worker uses PostgreSQL and embedded Qdrant. Turns store questions and responses together, including evidence IDs and quotes in response JSON.

## Phase 4 execution
Embedded qdrant-client 1.21.0 passed a sparse IDF and native Fusion.RRF probe. Reproduce with `.\.venv\Scripts\python.exe scripts/probe_qdrant.py`. Persistent BGE dense vectors keep the Phase 3 schema. The sparse branch uses a separate in-memory Qdrant collection for one (workspace, base, set of ready chunk UUIDs) snapshot. Replacement, deletion and snapshot changes invalidate it. This avoids global IDF and a dense re-index migration. It costs a rebuild when switching bases and a SQL scan per query.

The tokenizer case-folds Unicode words and retains internal hyphens and periods. Each term gets a unique vocabulary index. With k1=1.2 and b=0.75, the document weight is 2.2 tf / (tf + 1.2 (0.25 + 0.75 length / average_length)). Query terms are unique with unit weights. Qdrant supplies corpus IDF. No stemming. Metadata filters use SQL-authorized chunk IDs and workspace and base predicates before each Qdrant search.

For each UUID add 1/(60 + rank) once per branch, ranks starting at 1. Application fusion exposes dense cosine, BM25, both ranks and RRF. Collapse identical case-folded, whitespace-normalized passages and bound the combined pool before MiniLM scores question-passage pairs. The raw logit orders reranked results. All scores are ranking signals. Cached CPU models load from local files. Compare timings share work. Retrieval includes SQL, queue time, embedding and search. Rerank covers the cross-encoder pass. Chat times rewriting and generation separately.

## Grounding and trust
The local provider prepends the previous question for heuristic follow-ups. The optional Google Gen AI SDK requests a standalone question using up to six turns and selects extractive evidence from JSON passages. Conversation access checks workspace, base and user. Local and Gemini responses pass through the same citation builder. It checks membership in the eligible result set and exact quote inclusion before numbering references. Unknown references, empty results and unmatched quotes lead to refusal. Filtering rejects common instruction patterns. The reranked evidence gate uses logit >= 0. Other modes require lexical overlap and either cosine >= 0.55 or all significant query terms. These heuristics are uncalibrated. They cannot guarantee entailment, detect every attack, or adjudicate conflicts. Local answers show alternative passages side by side. Gemini may flag disagreement. No tool execution is exposed.

PostgreSQL holds conversations and ordered turns. History masks answers with missing or superseded chunks. SSE sends validated lines after buffering. The provider has up to two SDK attempts for 502/503 within each operation and separate timeout, quota and unavailable responses. The API does not generate a fallback answer on provider failure.

## Phase 5 web application
Next.js App Router, TypeScript, Tailwind 4, local Geist fonts, a shadcn/ui button adapted for Radix Slot, Radix Dialog, Lucide, Sonner and next-themes provide the shell. The playground uses aligned passage columns to keep scores with their source text. No chart dependency or trend estimates are needed for this view.

```mermaid
flowchart LR
  B[Browser] -->|Same origin cookie| N[Next.js route handler]
  N -->|Bearer token| A[FastAPI]
  A -->|Current membership| P[(PostgreSQL)]
  A --> Q[Qdrant and CPU models]
  A -->|Optional| G[Gemini]
  A -->|Validated SSE| N
```

The root page redirects anonymous visitors. Next.js /api routes allow specific paths, check Origin on writes and forward the JWT to FastAPI. The token lives in an HttpOnly SameSite Strict session cookie with Secure enabled over HTTPS. FastAPI remains responsible for signature, expiry, current role and resource scope. Logout clears the browser cookie. It does not revoke an independently copied JWT. Protected 401 responses clear the cookie and redirect to sign-in. Only the theme is persisted by the UI. Keep secrets in the project root .env, outside frontend. Use HTTPS and review reverse proxy host and protocol handling before a public deployment.

GET /workspace scopes base and document metadata to the current membership and conversation summaries to the individual user. The overview derives counts from this snapshot. Only ready documents contribute chunks. Recent activity includes uploads and the latest message per conversation. It is not an immutable audit trail. Migration 004 timestamps new turns without assigning fictitious dates to old ones. The endpoint loads the workspace in one response. Large deployments will need pagination and dedicated aggregates.

The history endpoint resolves citation IDs against current ready chunks and restores file, page and passage details. New turns retain the selected quotes. Legacy turns use their full passages. Missing sources mask the answer and citations. The browser restricts Markdown elements, disables raw HTML and external media and renders original passages as plain text. The typed client reads SSE across arbitrary network chunk boundaries. It displays a wait state during validation and receives citations, text and timing metadata only after the backend has buffered its response.

## Phase 6 evaluation

The bundled corpus is intentionally separate from user knowledge bases. FastAPI exposes authenticated GET and POST /evaluations, GET /evaluations/{run_id} and POST /evaluations/{run_id}/resume. Migration 005 adds workspace-scoped eval_runs and eval_results. Only owners can create or advance a run. A row lock and a composite primary key prevent duplicate strategy trials. A batch of six complete questions commits together. An interruption loses at most the current uncommitted batch. A run can resume with matching fixture SHA-256, configuration and protocol. Pausing or leaving the page stops further batches. A completed run is immutable through the API.

The server holds a single workspace-specific in-memory Qdrant demo index behind an evaluation lock. The normal text splitter, local BGE encoder, filtered dense search, BM25, RRF, MiniLM cross-encoder, evidence gate, extractive provider and citation validator run unchanged. Questions and labels are separate from the indexed documents. The full corpus is indexed before the timer starts. An unscored warm-up loads the required models. Each strategy gets a fresh copy of the row metadata and performs its own retrieval. Execution order rotates across questions. Total wall time includes worker scheduling, ranking, evidence filtering, local extraction and validation. It excludes HTTP, SQL, indexing and metric calculation. Component times can differ from total. Median averages the two central samples for even counts. P95 uses nearest rank. Repeated runs may differ with hardware, contention and ties.

### Metric definitions
- Relevance uses labeled source documents. Each relevant document earns credit at its first appearance in the top K. Repeated chunks still consume slots. Hit rate is any match. Recall divides hits by gold document count, precision by K. MRR averages reciprocal first relevant rank with zero for a miss. Binary nDCG uses logarithmic discount and the ideal ordering at K.
- Macro retrieval metrics, citation recall and fact coverage exclude ten no-answer questions. Coverage checks case-insensitive bounded reference phrases. Citation precision divides labeled references by all emitted references, including those on unsupported answers. Validity checks chunk ID, document, page, quote and reference marker. A valid quote can still be irrelevant. Missing denominators produce null.
- Correct refusal rate uses only unsupported questions. A strict pass requires all labeled phrases, precisely the gold source set and valid citations, or a refusal for unsupported input. This check can miss extraneous claims or reject good paraphrases. It does not establish entailment, general factual accuracy or hallucination rate.
- This is a small, authored engineering benchmark with a single local provider. It excludes Gemini, production throughput and independent human judgments. No claim about broader strategy superiority follows from it.

Protocol 2 persists the chosen strategy list, model revisions, library versions, SHA-256, chunk settings and trial timestamps. Migration 006 adds eval_failures. A caught trial error saves completed rows and the error type with case, strategy and timestamp before returning 503. Resume skips completed pairs. Local extraction records null generation tokens. Offline RAGAS runs against exports in a separate Python environment. See the [report](EVALUATION_REPORT.md).

The workspace API counts saved turns scoped to user and workspace. Chat records server elapsed milliseconds through validation in response JSON. SQL averages and percentile_cont exclude older missing timings. No retroactive estimates.

## Phase 7 boundaries

FastAPI ASGI admission checks declared and streamed sizes and holds separate rolling auth and API counters in one process. A two-upload cap bounds parallel parsing. The Next proxy pins a configured HTTPS public origin, enforces strict HttpOnly cookies and forwards Retry-After. The database pool verifies idle connections and bounds connection and checkout waits. Common storage errors return a generic 503. See [security review](SECURITY_REPORT.md).

Evaluation protocol 3 batches fresh synthetic points across files. The public reference stays at protocol 2 as historical evidence. Completed runs remain readable. An unfinished run with a different configuration or protocol needs a fresh run. Query caches, user ingestion, source scoping and label definitions remain unchanged. See [performance](PERFORMANCE_REPORT.md).
