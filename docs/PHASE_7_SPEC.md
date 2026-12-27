# Phase 7 - Security, Testing and Performance Optimisation for NexusAI

Save this specification in docs/PHASE_7_SPEC.md.

Read AGENTS.md, PROJECT_PROGRESS.md, ARCHITECTURE.md and the completed Phase 6 evaluation report before proceeding.

The objective is to make the existing application reliable, secure and deployment-ready. Do not introduce unnecessary features, dependencies or architectural changes.

### 1. Security audit

Review and strengthen:

- JWT authentication and expiration.
- HTTP-only session cookies and appropriate production cookie settings.
- Password hashing using Argon2.
- Role-based access control.
- Workspace and knowledge base isolation.
- Protection against unauthorised document and conversation access.
- SQL injection prevention.
- Cross-site scripting prevention.
- CSRF protection.
- CORS configuration.
- File type, size and content validation.
- API rate limiting.
- Secure environment variable management.
- API key protection.
- Prompt injection mitigation through uploaded documents.
- Evaluation result access permissions.

Verify that no credentials, personal documents or sensitive information are present in Git history, logs, screenshots or frontend bundles.

Do not claim complete protection against prompt injection or hallucinations.

### 2. Performance optimisation

Profile the existing application before making changes.

Investigate:

- Embedding model loading time.
- Reranking model loading time.
- Repeated model initialisation.
- Document ingestion latency.
- Database query efficiency.
- Retrieval latency.
- BM25 index rebuilding.
- LLM response latency.
- Memory consumption.
- Frontend loading performance.

Implement practical optimisations where measurements justify them.

Consider model reuse, batching, database indexing and appropriate caching.

Ensure caching cannot cause cross-workspace data leakage or return deleted document content.

Measure performance before and after changes using identical experimental conditions.

Do not fabricate improvements or sacrifice retrieval quality for speed.

### 3. Reliability

Improve or verify handling of:

- PostgreSQL connection failures.
- Qdrant failures.
- Missing embedding or reranking models.
- Gemini API timeouts.
- Gemini rate limits and transient server errors.
- Interrupted document indexing.
- Failed evaluation experiments.
- Invalid environment configurations.
- Expired user sessions.
- Port conflicts.
- Application startup and shutdown.

Use bounded retries, meaningful error messages and structured logging where appropriate.

Preserve the existing Windows startup script and verify that the application can restart without losing data.

### 4. Comprehensive testing

Rerun all existing backend, frontend and evaluation tests.

Add targeted tests for any security or reliability issues identified during the audit.

Verify the complete user journey using real infrastructure:

Register -> Login -> Create knowledge base -> Upload document -> Ask question -> Inspect citations -> Compare retrieval strategies -> Run evaluation -> Export results -> Delete document -> Logout.

Test cross-workspace access attempts, malformed requests, invalid files, expired sessions and service failures.

Run:

- Backend test suite.
- Python dependency compatibility checks.
- Dependency security audits.
- TypeScript checks.
- ESLint.
- Production frontend build.
- Playwright end-to-end tests.
- Browser console and network checks.

Distinguish mocked tests from real integration tests.

### 5. Deployment readiness

Review the application for deployment requirements.

Identify:

- Backend memory requirements.
- Model storage requirements.
- Persistent database requirements.
- Qdrant hosting options.
- Environment variable configuration.
- Production authentication settings.
- Free-tier hosting limitations.

Do not deploy publicly yet. Do not enable billing or use paid services.

Do not replace the existing local infrastructure unnecessarily.

### 6. Documentation

Create docs/SECURITY_REPORT.md and docs/PERFORMANCE_REPORT.md containing:

- Issues identified.
- Severity and impact.
- Fixes implemented.
- Actual before-and-after measurements.
- Tests executed.
- Remaining limitations.
- Deployment recommendations.

Update README.md, PROJECT_PROGRESS.md, ARCHITECTURE.md and INTERVIEW_GUIDE.md.

Add project-specific interview questions covering security, scalability, caching, performance optimisation, debugging and system design.

### 7. Completion requirements

- Preserve all verified Phase 1-6 functionality.
- Preserve my existing account, uploaded documents and conversations.
- Resolve all reproducible critical and high-severity issues.
- Verify that the application launches successfully.
- Ensure all required regression tests pass.
- Create a Git checkpoint.
- Report actual results and unresolved limitations.

Prioritise reliability over feature count. Avoid unnecessary refactoring.

Stop after Phase 7. Do not begin Phase 8 until instructed.
