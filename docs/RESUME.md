# NexusAI | AI/ML engineering portfolio

- Built a multi-workspace document question-answering application with FastAPI, Next.js, PostgreSQL and Qdrant, supporting PDF/TXT ingestion, local BGE embeddings, cited answers and role-based access.
- Evaluated dense, BM25 hybrid and MiniLM-reranked retrieval across 162 trials on 54 synthetic questions, measuring 97.7% Recall@3 for reranked retrieval on 44 answerable cases and 9/10 correct refusals on unsupported cases.
- Reduced median setup time for a 24-document synthetic benchmark by 61.8% (977 to 373 ms) through batched embedding and indexing, and verified the application with 27 backend tests and four Playwright browser tests.
