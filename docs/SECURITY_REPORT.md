# Phase 7 security and reliability review

27 December 2026 | Windows development instance | Base commit 3c43680

## Findings and decisions

Severity below reflects deployment impact in this project. This is a defensive code review and local regression run. It cannot certify a public deployment.

| Finding | Severity | Before | Implemented and verified |
|---|---|---|---|
| PDF and model dependency advisories | High priority | pip-audit reported 12 records across three backend packages, including repeated IDs | Updated pypdf 6.21.4 to 7.4.2 and transformers 4.57.6 to 5.27.1, refreshed transitive lock. One Pillow finding remains. Real PDFs and both local models passed. |
| Ingress resource consumption | High on a public endpoint | File cap after multipart parsing, no API request budget | ASGI rejects declared oversize and counts actual bytes during reads. 64 KiB request budget plus configured file allowance on upload. File cap still checked. Two concurrent uploads per worker. Missing bearer scheme rejected early. Oversized fixed and streamed JSON tested. |
| Expensive authentication and inference | High on a public endpoint | Unbounded request frequency | Separate rolling 60 s budgets per worker, 60 auth and 600 other requests by default. Tested 429 and Retry-After with a reduced test budget. Ignores spoofable forwarding headers. A busy caller can consume this shared budget. |
| Production TLS termination | Medium | Cookie Secure depended on local request scheme | Configure NEXUS_PUBLIC_ORIGIN in the Next server process as the exact HTTPS origin without trailing slash. Enforce host and unsafe-method Origin, force Secure. Production proxy rejects non-loopback names with no origin configured. Local HTTP development remains supported. External TLS termination untested. |
| Storage outages and sensitive errors | Medium | Stale connections and raw exceptions possible | Pool pre-ping, 5 s connect timeout and 10 s pool wait. Sanitized 503 for database driver, pool, OS and timeout errors. Log exception class only in that handler. Dev Uvicorn access log disabled. No automatic replay of writes. |
| Model and vector failures | Medium | Missing local files detected inside ML stack | Require local safetensors weights. Missing-model tests, injected write/read failures and successful owner retry tested. Failed/processing documents are excluded by ready status. |
| Browser data exposure | Medium | Markdown allowlist and same-origin proxy already present | Restricted form submissions to self and images to self/data. Retained blocked HTML, object and frame restrictions, no-store responses and server-only bearer forwarding. Tested foreign Origin rejection, unknown path denial, HttpOnly and Strict cookie flags and real expiry. |

### Existing controls reviewed

- HS256 decoding pins the algorithm and requires sub, wid, exp and iat. The SQL membership lookup checks current role per request. Argon2 hashes run off the event loop, including dummy verification on unknown accounts. JWT lifetime defaults to 30 minutes. Logout clears the cookie. A copied bearer remains usable until expiration or membership removal. Use a random, unique secret of at least 32 bytes. No password or token belongs in frontend environment variables.
- SQL values are bound parameters. IDs are UUIDs. Membership, base, document and evaluation queries include tenant scope. Conversation history requires the user and base, and rechecks citations against ready chunks. Only owners mutate documents or advance evaluations. Workspace readers can see saved results. The public reference contains synthetic trials only.
- Next forwards only allowlisted routes to a server-configured backend, rejects redirects and requires exact Origin on mutations. FastAPI uses bearer auth with no permissive cross-origin middleware. Keep it private. Markdown skips HTML and excludes remote media. The current CSP is partial and lacks a nonce-based script policy.
- PDF/TXT suffix, filename, MIME, magic/content, UTF-8, encryption, page, text and chunk limits are checked. A file is never executed. Authentication and full owner authorization still happen after framework form parsing. Use an upstream body cap, slow request timeouts and isolated parser workers before accepting untrusted Internet uploads.
- Injection patterns, evidence filtering, untrusted JSON instructions, extractive quotes and citation checks reduce risk. Documents can still manipulate answers and valid quotes can be irrelevant. The Phase 6 adversarial case remains a warning. No complete prompt-injection or hallucination protection is claimed.
- Gemini has bounded timeouts, two attempts on 502/503 and controlled 429/504/503 errors. Provider errors were simulated. No live Gemini requests. Interrupted evaluation batches record failure class and resume missing rows. Crashes between PostgreSQL and Qdrant operations still require owner re-index or delete. No distributed commit, process-kill recovery or automatic repair was tested.

## Exposure and dependency checks

The local check compared configured sensitive values and common token/key patterns against 154 historical blobs including reachable reflog history, commit messages, 109 tracked files, 26 project/test logs and 26 client JS/public JSON files. No matches. No suspicious document/storage paths in that history scan. Windows offline OCR reviewed 18 historical PNGs and 10 working screenshots. Two email flags were identical login images matching the form placeholder. Browser fixtures use synthetic identities. Pattern matching and OCR can miss data. This excludes unrelated machine logs, private browser state, remote forks and purged Git objects. Protect .env, .local and .venv including local test credentials, logs and test clusters. Revoke any key previously pasted into chat.

npm audit reported zero for frontend and the embedded PostgreSQL wrapper. This does not audit the native database engine. uv pip check passed 106 API/test and 94 isolated RAGAS packages. Both Python locks retain Pillow 13.0.0 CVE-2026-137940 with no listed fix in the advisory feed. The affected ImageMath integer operations are unused here. Monitor and update both locks before public release. No confirmed exploitable critical/high issue remained in the tested local workflows. This assessment does not extend to arbitrary file processing, hosted infrastructure or a penetration test.

## Verification and release gates

27 backend tests and four Edge tests passed. The primary journey used actual isolated PostgreSQL, embedded Qdrant, CPU models, Next and FastAPI from registration through upload, citations, comparison, evaluation, JSON export, deletion and logout. The second evaluation checked CSV and JSON, saved history and mobile overflow. The unavailable service used a disconnected target. The expiry suite used a real short-lived JWT. Console and network assertions allow expected validation and duplicate errors. Missing weights, invalid configuration, cross-workspace denial, malformed files and role changes were exercised. DB unavailability, Qdrant exceptions, interrupted benchmark and Gemini errors used injected faults. Live service outage, TLS and cloud failover remain unverified.

The existing supervisor rejected occupied ports. Restarted the development app with scripts/dev.ps1. Startup verified Alembic, PostgreSQL and Qdrant. Root, login and OpenAPI returned 200 and anonymous /workspace returned 401. Read-only aggregate fingerprints of users, memberships, knowledge bases, documents, chunks, conversations, turns, evaluation runs and evaluation results matched across the app restart. PostgreSQL stayed running. No live reset, deletion or public deployment.

Before public hosting, require TLS with canonical host enforcement at the edge, per-user/IP distributed quotas, account registration controls, request limits and parser isolation. Restrict logs, encrypt and back up durable stores, exercise restoration and pin a supported database distribution. Rotate secrets outside Git. See [performance and sizing](PERFORMANCE_REPORT.md). Review criteria include [OWASP CSRF guidance](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html) and [file upload guidance](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html).

### Repeat checks from repository root

```powershell
uv pip check
uv pip check --python .local/ragas/Scripts/python.exe
uvx pip-audit --disable-pip --no-deps -r backend/test.lock
uvx pip-audit --disable-pip --no-deps -r backend/ragas.lock
npm.cmd audit --prefix frontend
npm.cmd audit --prefix .venv/pg
powershell -ExecutionPolicy Bypass -File scripts/test_backend.ps1
npm.cmd run typecheck --prefix frontend
npm.cmd run lint --prefix frontend
npm.cmd run build --prefix frontend
powershell -ExecutionPolicy Bypass -File scripts/test_backend.ps1 -Browser
```

The advisory checks contact package services with package metadata. pip-audit returns nonzero while the advisory remains. The optional RAGAS environment setup is in the evaluation report.
