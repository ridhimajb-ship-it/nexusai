# NexusAI interview field guide

Use the scripts as prompts. Open the linked source before an interview and demonstrate a failure as well as a successful answer. Only claim work you understand and actually performed.

## 30 seconds

"I built NexusAI to answer questions over private documents and show the evidence behind each answer. It compares semantic search, keyword-based hybrid retrieval and cross-encoder reranking. I evaluated all three on 54 synthetic questions. Reranking reached 97.7% Recall@3 on answerable cases, but it also refused ten questions that had evidence. That taught me to evaluate retrieval, answer behavior and latency separately."

## Two minutes

"Suppose an employee asks about a refund policy. One question describes an exception in plain English. Another names the exact form RF-110. I wanted to see which retrieval strategy worked for each and let the user check the source.

The browser talks to a Next.js route handler. The handler keeps the token in an HttpOnly cookie and forwards it to FastAPI. The API checks current membership before accessing PostgreSQL or the vector index. Owners upload text PDFs or TXT files. The backend splits text by page and embeds it locally with BGE. Dense vectors live in embedded Qdrant.

The playground compares dense search with a hybrid branch that adds BM25, and a third branch that reranks fused candidates with MiniLM. Reciprocal rank fusion uses positions because the scores have different scales. The local provider extracts passages. I can open a citation and compare it to the original text. The system can also decline to answer.

I used an isolated corpus of 24 synthetic files, 44 answerable questions and 10 unsupported ones. Each strategy ran on the same labels. Reranking found more gold evidence than dense search and correctly refused nine unsupported questions. It also rejected ten answerable questions and took longer. That pushed me to inspect evidence gating separately.

I profiled setup and reduced the median time to index those 24 files from about 977 milliseconds to 373 by batching. The project runs locally. Before hosting it, I would isolate file parsing, test recovery and measure peak memory under concurrent load."

## Five-minute technical walkthrough

### 0:00–1:00 | Problem and system boundary

Show the [architecture](ARCHITECTURE.md). Explain how a private knowledge base differs from asking a model a question without context. Trace one request from the Next route handler to FastAPI. Explain why browser JavaScript cannot read the session cookie, why unsafe methods require an Origin check, and why the API still checks membership. Show where PostgreSQL stores documents and where Qdrant stores vectors. Mention the private development database and why a second embedded writer is unsafe.

### 1:00–2:00 | Follow a document

Open [documents.py](../backend/app/services/ingestion/documents.py) and [extract.py](../backend/app/services/ingestion/extract.py). Trace validation, SHA-256 duplicate detection, page extraction, text normalization, recursive splitting and indexing. Explain why overlap helps boundary queries and increases repeated evidence. Show how a chunk ID maps back to a document. Point out the window between the SQL status commit and vector replacement. Explain that ready-only filtering and owner retry reduce the impact of failure. A durable recovery mechanism is still needed.

### 2:00–3:00 | Compare ranking methods

Use the [playground screenshot](screenshots/playground.png). For a passage ranked second by dense and first by sparse, write 1/62 + 1/61 = 0.03252. Compare this to a passage first in just one list, 1/61 = 0.01639. Show how a top-ranked single-branch result can be displaced, even when it was correct. Explain why joint cross-encoding is useful on a small candidate set. Show the measured reranker cost. Emphasize that neither rank nor logit certifies factual correctness.

### 3:00–4:00 | Validate evidence and inspect an error

Open a source card, then [dialogue.py](../backend/app/services/llm/dialogue.py). Walk through the injection pattern check, eligibility thresholds, extractive provider and validation against the chosen text. Explain why the SSE stream begins after validation. Show one failed Cedar case in RAG Evaluation. Classify the error as missing retrieval, evidence rejection or an extra source. Explain why all 268 citations could validate while strict passes remained low.

### 4:00–5:00 | Evaluation, performance and release decision

Use the [measured report](EVALUATION_REPORT.md). With two labeled files and a top three containing only one, recall is 1/2 and precision is 1/3. Show how the reranked pipeline passed 26/54 overall, of which nine were correct refusals. Contrast 17 answerable passes with dense's 18. Explain the [paired setup experiment](PERFORMANCE_REPORT.md), its narrow scope and the increased memory snapshot. Close with the [deployment decision](DEPLOYMENT.md). The next engineering priority would be independent multi-page labels, then calibrated thresholds and recovery testing.

## Questions and answers

File references below are relative to the repository root. The [metric walkthrough](INTERVIEW_GUIDE.md) gives additional calculations.

### Architecture and ownership

**1. Why build a retrieval playground?**

An answer alone hides whether the failure came from search, the evidence gate or generation. Comparing the same query and filters exposes where rank and latency change.

**2. What belongs to the Next route handler?**

frontend/app/api/[...path]/route.ts checks the route, method origin and session, forwards a bearer token to the configured backend and passes approved JSON or SSE back.

**3. What does FastAPI own?**

backend/app/main.py declares routes and dependencies. Service modules implement identity, ingestion, retrieval, dialogue and evaluation. The database and model credentials stay on the server.

**4. Why use PostgreSQL alongside Qdrant?**

PostgreSQL owns identities, original bytes, status, chunk text and history. Qdrant searches vectors. A vector hit must resolve to an active scoped SQL chunk.

**5. How is the API initialized?**

lifespan in backend/app/main.py opens the embedded index, creates separate writer and evaluation locks and closes index clients and the SQL engine on shutdown.

**6. Why keep the API asynchronous?**

Database and optional remote-provider calls involve waiting. CPU-heavy work is offloaded with run_in_threadpool. Threads keep the event loop responsive but do not create unlimited CPU capacity.

**7. What does a role change do to an existing session?**

identity.current checks the database membership on every request. Removing membership denies access. A changed role affects subsequent authorization without waiting for a new JWT.

### Document ingestion

**8. What happens before extraction?**

documents.upload requires an owner and a base in that workspace. It bounds the read. extract checks name, extension, media type and content before indexing.

**9. Does issuing the same upload twice avoid all work?**

No. Extraction precedes insertion. The unique workspace, base and SHA-256 constraint rejects a repeated byte sequence with 409. This prevents a second indexed copy.

**10. What does text cleaning preserve?**

extract normalizes Unicode to NFC, normalizes line endings, collapses redundant whitespace and keeps page numbers. It cannot recover text in scanned images.

**11. Why use character-based recursive splitting?**

It attempts paragraph and sentence boundaries before smaller separators and works without a model-specific tokenizer. Dense token sequences can still be truncated by the encoder.

**12. What are the default limits?**

20 MiB per file, 300 PDF pages, a million extracted characters and 3,000 chunks. The default chunk size is 800 characters with 120 overlap.

**13. How do you recover a failed indexing operation?**

documents.process marks processing before writes. On a handled failure it records failed. The owner can retry from stored bytes or delete. Check actual status after a transport error before retrying.

**14. How does replacement affect existing answers?**

Re-indexing creates new chunk IDs. dialogue.history resolves stored IDs against the current ready set and masks unavailable evidence. Historical turns can still exist in SQL.

**15. Why can a crash create inconsistent state?**

The vector store and SQL transaction commit independently. The writer lock controls concurrency in one process but cannot roll back an external vector write after a crash.

### Retrieval internals

**16. Why BGE small?**

BAAI/bge-small-en-v1.5 produces 384-dimensional English vectors on CPU. Its footprint suits a Windows demo. Other languages and domains require separate validation.

**17. Where is dense normalization performed?**

Index.insert in backend/app/services/embeddings/index.py normalizes passage embeddings. search.rank normalizes query embeddings and searches a cosine collection.

**18. Why BM25 instead of a simple term count?**

Saturation prevents repeated tokens from dominating. Length normalization adjusts for passage size. Inverse document frequency gives more influence to rarer terms.

**19. What parameters are actually used?**

Sparse.__init__ in backend/app/services/retrieval/search.py implements k1 = 1.2 and b = 0.75. Qdrant's IDF modifier supplies the inverse frequency component.

**20. How are technical identifiers treated?**

tokens case-folds text and keeps internal hyphens and periods in word sequences. RF-110 remains a single token. More complex identifiers may still split.

**21. Why build sparse data per base?**

Using unrelated collections would alter document frequencies. The snapshot includes the selected workspace, base and ready chunk set.

**22. How does RRF work in code?**

search.rrf removes duplicate IDs within each branch, then sums 1/(60 + rank) over one-based ranks. Missing branches contribute zero.

**23. What does the constant 60 do?**

It reduces the difference between adjacent ranks compared with a small constant. Agreement between lists can outweigh a single very high placement. This project did not establish an optimal constant.

**24. Why not add cosine and BM25 scores?**

Their ranges and distributions differ by query. An uncalibrated weighted sum can let one branch dominate. RRF discards magnitude and retains order.

**25. How is duplicate context removed?**

search.unique case-folds and collapses whitespace, retaining the first occurrence. It can collapse identical text from different files and does not catch paraphrases.

**26. What changes with reranking?**

search.rerank scores question and passage together with cross-encoder/ms-marco-MiniLM-L-6-v2. An identity activation returns logits for descending sort.

**27. How do candidate count and K differ?**

Candidates bound the initial search and rescoring work. K limits returned context. K cannot exceed the candidate count. A lost candidate cannot be recovered by reranking.

**28. Where is tenant isolation enforced during search?**

retrieve verifies the base, selects ready chunks within the workspace and passes scoped identifiers into rank. Qdrant filters restrict candidates before results are returned.

### Answer generation and security

**29. Is the default answer a generated summary?**

No. Extractive.answer selects up to three eligible passages. The optional Gemini path selects structured quotes under a constrained prompt. This benchmark used extraction.

**30. How does conversational context work?**

dialogue.chat reads recent authorized turns and asks the selected provider to rewrite the query. The local path uses a heuristic. Rewriting can drift, so standalone and original questions are stored.

**31. How does evidence gating work?**

eligible rejects suspicious instruction patterns. Reranked passages require a nonnegative logit. Other paths require term overlap plus a dense threshold or full term coverage.

**32. What makes a valid citation?**

The evidence must map to an eligible chunk and its quote must occur in that chunk. The evaluator also checks metadata and the corresponding reference marker.

**33. Can a valid citation support a wrong answer?**

Yes. A passage can be copied accurately from a different subscription plan. Citation precision against labeled sources catches some of these errors.

**34. Why send SSE after validation?**

dialogue.events sends citations, text and a final timing event after validation. This avoids exposing unchecked model fragments. The user waits longer for the first text.

**35. How do you constrain document prompt injection?**

Treat the passage as untrusted data, exclude known instruction patterns, constrain provider output and validate quotes. Paraphrased attacks and misleading content remain possible.

**36. How are passwords and tokens handled?**

identity.py uses Argon2 and performs a dummy verification for unknown accounts. HS256 tokens require subject, workspace, issued-at and expiry claims. Keep the signing secret private.

**37. Why do you still need CSRF controls with HttpOnly?**

A browser can send cookies automatically. Origin checks and SameSite Strict reduce cross-site requests. HttpOnly limits direct script access to cookies.

**38. How is Markdown handled?**

frontend/components/query.tsx skips raw HTML and limits allowed Markdown elements. The frontend also restricts external image loading. These controls do not prevent every script injection risk.

**39. What if Gemini times out or rate limits?**

Gemini.generate in backend/app/services/llm/provider.py bounds time and retries selected 502/503 responses. It maps timeout to 504 and rate limiting to 429. Automated tests simulate these errors.

**40. How is service capacity protected?**

Admission checks declared and streamed body sizes, limits concurrent uploads and uses worker-wide rolling request budgets. An edge proxy with per-client controls is still needed for public traffic.

**41. What remains unresolved in the dependency audit?**

Pillow 13.0.0 is flagged for an ImageMath integer arithmetic issue. The text pipeline avoids this operation. Recheck fixes and test both Python locks before release.

### Experiments and interpretation

**42. How were labels separated from the index?**

Corpus indexes only the 24 synthetic documents in a private memory index. The cases hold questions, facts, references and supporting passages outside the indexed text.

**43. How did you keep comparisons fair?**

Use the same queries, documents, models, candidate limits, K and provider. Warm the strategies and rotate order. Retain raw rows, timestamps, revisions and the dataset digest.

**44. What does 97.7% mean?**

It is mean Recall@3 over 44 answerable synthetic questions for reranked hybrid search. It does not measure how often the final answer was correct.

**45. How do hit rate and recall differ?**

Any relevant result earns a hit. With two relevant sources and one retrieved, hit is 1 and recall is 0.5. No-answer cases have undefined retrieval metrics here.

**46. How do MRR and nDCG differ?**

MRR credits the first relevant rank. nDCG credits every distinct relevant source with logarithmic position discount and normalizes against the ideal ordering.

**47. Why is precision relatively low with high recall?**

Many cases have one gold file. Retrieving it with two distractors gives perfect recall and 1/3 precision. The denominator is fixed at K.

**48. Which strategy would you ship?**

The fixture alone cannot decide. Dense had 18 answerable strict passes versus 17 reranked. Reranking had nine correct refusals versus three dense. Choose based on error costs and held-out data.

**49. What was measured using RAGAS?**

scripts/ragas_local.py ran ID precision, ID recall and string similarity on 132 answerable trials. The project's quote-support, word F1 and cosine checks are separate proxies.

**50. How do you resume a benchmark?**

benchmark.advance locks a run, checks its configuration and skips completed question-strategy pairs. Batches cover up to six questions. A caught failure records its type for review.

**51. What are the strongest evaluation limitations?**

The corpus is synthetic, each document fits one chunk and some items informed development. There is no independent human evaluation or semantic judge. Test distribution shift and longer documents next.

### Reliability, performance and ownership

**52. How did you measure the indexing change?**

scripts/profile_local.py --paired warms both methods and alternates order with fresh in-memory indexes. Six samples per arm gave median 976.99 ms per-file versus 372.76 ms batched for 24 files.

**53. Why does that improvement have limited scope?**

Index.insert batches fresh benchmark points. User uploads still replace one document at a time. Evaluation timing excludes setup, so this cannot establish faster user answers.

**54. What did you learn from cold starts?**

Model imports and loading dominate initial access. Cached model factories reuse the loaded objects. The after-run working set was about 792 MiB and is not an upper bound.

**55. How would you debug a slow comparison?**

Separate dense, sparse build, reranking and answer timings. Inspect first versus repeated queries, SQL row counts, model cache state, candidate size and CPU contention before making changes.

**56. How do you prevent cross-workspace cache reuse?**

Key the single sparse snapshot by workspace, base and ready chunk IDs, invalidate on writes and use a separate evaluation index. Avoid caching answers by query alone.

**57. Why stay with one worker?**

Embedded Qdrant expects exclusive access. More workers also duplicate model memory and request counters. Server-mode vector storage, shared quotas and coordinated writes would precede horizontal scaling.

**58. How did you test service failures?**

Real isolated PostgreSQL and Qdrant covered the happy path. Injected errors covered DB and vector failure responses. Playwright used an unavailable backend target and a real expiring token.

**59. How would you investigate a failed Windows launch?**

Check port ownership, .env validation, PostgreSQL readiness, migration revision, Qdrant access and both HTTP probes in that order. Never dump credentials during diagnosis.

**60. Why is there no public demo service?**

Persistent state, model memory, parser isolation and a production trust boundary require more than a free frontend host. A local demonstration and reproducible evidence fit the constraints.

**61. How did AI assistance affect the work?**

Claude produced the initial architecture and skeleton. Codex assisted with implementation, test execution, diagnosis, profiling and documentation. I directed the requirements and acceptance criteria. I distinguish measured output from recommendations and would demonstrate the relevant code rather than claim unaided authorship.
