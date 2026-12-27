# Interview notes
## How does isolation work?
Registration creates user, workspace and owner membership in one transaction. A unique email constraint handles simultaneous registrations. Login checks an Argon2 hash. The API verifies signed JWT claims and loads the role from PostgreSQL on each request. This costs a database read but a demotion takes effect with the same token. A shared row lock keeps membership stable during the transaction.

A knowledge base lookup matches both workspace and object ID. A foreign ID gets the same 404 as an unknown ID. The integration suite exercises this using two independent accounts and also tests a correctly signed token with mismatched membership. This is application-level isolation. Database row-level security is not implemented.

## Phase 3 interview walkthrough
An owner uploads a file to a base checked against current membership. SHA-256 over original bytes and a unique workspace, base and hash constraint prevent concurrent duplicates within that base. Two workspaces can independently index identical bytes. The composite foreign key prevents attaching a document to a different tenant.

PostgreSQL holds original bytes so re-indexing can repeat extraction. pypdf preserves 1-based page boundaries. TXT uses page 1. Recursive splitting tries paragraphs, lines, sentences, words and finally characters. The 120-character overlap target reduces boundary loss but increases vector count. It is not a token guarantee. Qdrant stores normalized 384-dimensional BGE vectors, chunk text, page, ordinal and source identifiers. Matching chunk UUIDs link the two stores.

Why keep status? A PostgreSQL commit cannot atomically commit Qdrant writes. Publish processing first, replace filtered points, then commit SQL chunks and ready status together. A failure can leave partial points. Retry rebuilds from source. Phase 4 checks ready status and active chunk IDs against SQL. A production version should use durable jobs and versioned index swaps.

Evidence from scripts/test_backend.ps1 (9 passed in 36.99 seconds) includes a two-page PDF where a question about Saturn ranked page 2 above the orchid page. Re-indexing replaced point IDs. Deletion removed the document and chunks while the other tenant retained both points. This is a functional check only. It does not estimate corpus-wide accuracy.

## Phase 4 interview questions

**Why use hybrid retrieval?** BGE maps similar meanings to nearby vectors. BM25 rewards distinctive identifiers such as ZX-407B. A demo can establish both branches work. A quality claim requires labeled queries and a held-out comparison.

**How do you combine the results?** Each branch votes by rank. Rank 1 in one and rank 2 in another earns 1/61 + 1/62. Missing results contribute zero. A passage at rank 1 in only one branch earns 1/61. Adding raw cosine and BM25 would make the answer depend on their unrelated scales.

**Why two models?** A bi-encoder lets us store document vectors once. A cross-encoder processes each question and passage together. Its extra computation is bounded by candidates. Both models are cached in one worker. MiniLM logits can be negative and are not factual confidence.

**What prevents invented citations?** Gemini selects exact text and chunk IDs. The server resolves those IDs only against the current filtered evidence, checks the quote and builds its own numbered references. The design sacrifices free-form synthesis for traceability. A real quote can still be irrelevant or misleading. The local mode returned both 15-day and 30-day policies in the contradiction test without choosing one. A malicious document with an instruction to ignore previous instructions was excluded. This is a narrow attack fixture.

**How was it verified?** Run scripts/test_backend.ps1 after the README setup. The normal suite uses real PostgreSQL, embedded Qdrant, BGE and MiniLM. Google errors are simulated. The opt-in -LiveDemo uploads synthetic text and uses the real Gemini endpoint. Use PROJECT_PROGRESS.md to distinguish the measurements. Timing samples are not population estimates or evidence that hybrid retrieval wins.

## Phase 5 interview walkthrough

**What did the frontend need from the API?** The individual resource routes could not populate an overview. I added a scoped workspace read model with document metadata, the user's conversation summaries and a provider availability flag. Counts derive from returned data. Older turns without recorded timestamps are labeled Earlier.

**Where does the token live?** The browser receives a session cookie from the Next.js server. JavaScript cannot read the HttpOnly token. The route handler checks write origins and passes a bearer token upstream. FastAPI independently validates membership. A viewer sees read-only controls and the API enforces that role. Expiry forces a new login. Clearing a cookie does not invalidate a token stolen elsewhere.

**Why is there a delay before the first word?** The application validates source references before exposing an answer. It streams the verified result via SSE. Upload progress likewise ends when transfer finishes, then a distinct indexing state remains until processing completes.

**How would you demonstrate it?** Upload two synthetic documents, ask a question, expand the original passage, reopen the conversation and compare all three rankings. Explain why RRF uses positions and why a negative reranker logit is possible. Show an unsupported question and a duplicate upload. The screenshot corpus verifies behavior only. It cannot establish quality gains.

**How was integration tested?** Playwright drives the production Next.js build in headless Edge against a real isolated database and local models. It observes API statuses, SSE content type, page errors and unexpected browser console errors during the main workflow. A second server deliberately points to an unavailable API. A separate account waits for actual JWT expiry. No browser authentication shortcuts or Gemini calls are required.

## Phase 6 interview walkthrough

**How did I avoid circular grading?** Cedar v2 has 24 short synthetic documents. I specified 54 questions, reference answers, exact passages, source IDs and key phrases separately from the rankings. The search index sees only documents. Each file fits one chunk. A multi-chunk extension needs passage-level judgments to avoid giving credit for the wrong section. These are authored labels without independent human review.

### Worked ranking example

Take gold {A,B}, K=3, results [X,A,B]. Binary gains are [0,1,1]. A duplicate consumes a slot and earns no additional credit. Average defined question scores equally across the 44 answerable cases. Exclude empty gold sets.

- Precision@K = unique relevant hits / K = 2/3. Missing slots still count. Recall@K = hits / gold size = 2/2. Hit rate averages the indicator of any hit, here 1. A one-source question can have perfect recall with precision only 1/3.
- MRR@K averages 1 / first relevant rank, here 1/2. Misses score zero. DCG sums gain at rank i divided by log2(i+1). nDCG divides by ideal DCG. Here (0.631+0.500)/(1+0.631) = 0.693. Unlike first-hit metrics it rewards placing both sources early.
- Custom context precision averages precision at each credited rank, here (1/2 + 2/3)/2 = 0.583. No hits gives zero. Context recall checks the fraction of expected phrases anywhere in the retrieved text. Two phrases found out of three gives 0.667 even if one appears in an unrelated document.
- Offline RAGAS ID precision and recall divide the set intersection by the retrieved and reference set sizes respectively, here 2/3 and 2/2. Unlike fixed K precision, [A,A,X] would give 1/2 versus 1/3. RAGAS string similarity uses 1 minus normalized Levenshtein distance on the full response versus reference. One substitution in "cat" versus "bat" gives 2/3.

### Answer and citation checks

- Reference coverage checks case-insensitive whole phrases in the answer. One of two gives 50%. Word F1 measures a lexical correctness proxy. Twice the multiset overlap divided by total word counts gives 4/5 for quotes "refund within days" versus reference "refund days". Extra prose lowers it and even a negation can preserve high overlap.
- Quote support is a faithfulness proxy. Two of three quotes copied from any retrieved text gives 2/3. Average over cited answers. Relevancy proxy is the dot product of normalized BGE question and joined quote vectors. For (1,0) and (0.6,0.8) it is 0.6. Refusals have no quote score. A topical answer may contradict the source. Neither check establishes semantic entailment.
- Citation validity = verified citations / emitted citations. Check retrieved chunk ID, filename, page, exact quote and answer marker. Citation precision = citations to gold sources / emitted citations. Pool counts across trials including unsupported questions. If A and X both validate, validity is 2/2 and precision 1/2. Citation recall averages distinct cited gold / gold size, here 1/2. Missing denominators are undefined.
- Appropriate refusal rate = exact refusal responses / unsupported cases, e.g. 9/10. False refusals count refusals on answerable inputs. Strict pass requires all expected phrases, exactly the gold cited set and valid citations, or refusal when unsupported. Citing A and X fails even with complete phrases. Strict rate = passes / trials, e.g. 26/54. Error tags overlap.
- Stage samples [1,2,3,10] ms give n=4, mean 16/4=4 ms, median (2+3)/2=2.5 ms and nearest-rank p95 at ceil(0.95*4)=4, or 10 ms. Overview uses PostgreSQL continuous interpolation, giving 8.95 ms instead. Total measures wall time separately. Skipped stages contribute zero. Generative token usage would sum input and output, e.g. 100+20=120 tokens per call. Extractive runs have no provider usage record and store null.

**Which strategy would I choose?** Reranking raised correct refusals from 3 to 9 but raised false refusals from 2 to 10 versus dense. It passed 17 answerable cases versus 18 for dense. Consider the cost of refusing versus providing unrelated evidence, inspect the gate on a development split, then evaluate once on unseen labels. See the [report](EVALUATION_REPORT.md).

## Phase 7 interview questions

**Why verify membership after JWT validation?** A signed token may outlive a role change. Check expiration and claims, then load current membership before any tenant action. Derive the workspace from that verified identity. Logout clears the browser cookie but cannot revoke a stolen bearer immediately.

**How do CSRF and XSS differ here?** A cookie travels automatically on matching requests. The proxy verifies Origin on writes and uses Strict cookies. HttpOnly reduces token exposure to script. Same-origin malicious script could still make requests. Restrict Markdown, browser resource loading and raw HTML independently.

**How do you prevent stale BM25 results?** Scope the single cached index by workspace, base and ready chunk IDs. Clear it on writes. Test retrieval after deletion and against another workspace. A query-text-only answer cache could leak private evidence.

**How did you isolate a performance improvement?** I compared old and batched ingestion with the same loaded models, switched execution order, measured six samples per arm and compared medians. I checked both filename rankings and full benchmark metrics. Cold load and RSS varied separately.

**How would you debug a stuck upload?** Inspect status, storage connectivity, local safetensors and Qdrant ownership. Re-index by document ID after recovery. Only ready documents participate in retrieval. A durable job ledger and idempotent reconciliation could close the crash window between stores.

**Why not add more API workers immediately?** Each worker duplicates weights, owns a separate limiter and cannot share a local Qdrant directory safely. Measure concurrency first. Separate vector serving and coordinated indexing before horizontal scaling.

**What does a failed audit mean?** Check the installed version, affected feature, reachable inputs and available fix. The remaining Pillow alert affects ImageMath operations absent from this text pipeline. Keep it visible, retest upstream fixes and revisit if adding image processing.

**How do you investigate startup failures?** Check port ownership, environment validation, PostgreSQL readiness, migration head, exclusive Qdrant access, API health and Next readiness in order. Inspect sanitized service messages and avoid dumping environment variables.
