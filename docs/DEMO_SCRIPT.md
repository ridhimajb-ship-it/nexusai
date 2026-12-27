# Two-minute NexusAI demo

Record a local session with a disposable account and [saturn.txt](demo/saturn.txt). Keep the browser focused on the app. Warm the models in a separate test base. Prepare a second TXT file with the sentence "Saturn orbits the Sun once every 29 Earth years." Name it orbit.txt. Keep the recorded Cedar run available in the evaluation selector. Do not record credentials or personal files. If indexing takes longer, show a labeled cut.

| Time | On screen | Suggested narration |
|---|---|---|
| 0:00–0:12 | Open Overview and create a base named Mission handbook. | "When a document assistant gives an answer, I want to inspect what it found, where the evidence came from and whether a different search method would have worked better." |
| 0:12–0:30 | Upload both text files. Wait for Ready and show chunk counts. | "NexusAI validates the files, hashes their bytes and splits the text. A local BGE encoder creates vectors. PostgreSQL holds the original documents and chunks, while Qdrant handles dense search." |
| 0:30–0:52 | Open AI Assistant, select Mission handbook, Local and reranked hybrid. Ask "What are Saturn's rings made of?" Expand the source. | "Here is the original sentence behind the answer. The server verifies the quote and reference before streaming it. A matching quote shows provenance. It still takes a relevance check to decide whether the answer addresses the question." |
| 0:52–1:04 | Ask "Who designed the first diesel engine?" | "These files have no supporting evidence. The expected behavior is an insufficient-context response. This check can still make mistakes, so I evaluate refusals separately." |
| 1:04–1:29 | Open Retrieval Playground, enter the rings question, choose 8 candidates and K = 2. Compare ranks and milliseconds. | "Dense search uses meaning. BM25 rewards matching terms. Reciprocal rank fusion combines ranked lists. The cross-encoder reads the question and each candidate together. Its extra computation is visible here. These scores are ranking signals." |
| 1:29–1:51 | Open RAG Evaluation and select the recorded synthetic reference. Show Recall@3 and open a failed case. | "This is a separate benchmark of 54 questions across three pipelines. Reranking reached 97.7 percent Recall at three on answerable cases. It also refused ten answerable questions. That gap is why I measure retrieval and answer behavior separately." |
| 1:51–2:00 | Show CSV and JSON export buttons and close on the comparison chart. | "The raw trials are exportable for review. The project runs locally, and the repository includes the labels, tests and reproduction steps." |

If a live result differs, describe what actually happened. Do not present the reference run as a benchmark on the uploaded Saturn files.
