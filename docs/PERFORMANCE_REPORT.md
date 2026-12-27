# Phase 7 performance report

27 December 2026, Windows, CPU inference. [Raw profile samples](benchmarks/profile7.json) and [quality baseline](EVALUATION_REPORT.md).

## Before and after

The same profile used the same 24 Cedar documents, fixed workspace UUID, local model revisions, embedded in-memory Qdrant, four OMP and MKL threads, candidate count 10, K=3, three corpus setups, and ten reranked questions. Measurements use perf_counter. The original code was 3c43680. After includes dependency changes and batched fixture indexing. Background activity and OS caches varied. These descriptive runs cannot isolate the effect of every change.

| Measurement | Before | After |
|---|---:|---:|
| First encoder access including imports, ms | 30481.80 | 33982.49 |
| First reranker access after encoder, ms | 196.39 | 314.75 |
| Repeated access to either cached model, ms at 0.01 resolution | 0.00 | 0.00 |
| Median corpus construction with warm-up, n=3, ms | 1413.65 | 931.20 |
| Hybrid request rebuilding BM25, n=1, ms | 185.26 | 64.08 |
| Hybrid request with warm BM25, n=1, ms | 40.44 | 35.69 |
| Median retrieval, n=10, ms | 44.368 | 27.066 |
| Median reranking, n=10, ms | 131.918 | 96.750 |
| Median local generation, n=10, ms | 0.101 | 0.079 |
| Median total, n=10, ms | 178.084 | 124.847 |
| Python working set after queries, bytes | 687239168 | 830640128 |

Cold startup and working set regressed in this comparison. Repeated access returned identical model objects. Another fresh process reached encoder readiness in 20.42 s. Preserve lazy loading so startup checks and login remain usable without loading torch. Working set is a snapshot, not peak process memory. Median total includes scheduling and validation. Local generation is extractive and excludes Gemini latency and token counts.

## Isolating the change

The original benchmark called replace on an empty index for every file. This repeated deletion checks, encoding and upserts. The new benchmark batches fresh points across documents, up to 32 chunks per call. Document metadata stays attached to each point. Ordinary uploads retain per-document replacement. The change affects setup time, outside the evaluation trial timer.

On the updated dependencies, the paired test warms both methods, then alternates order in one process using a fresh in-memory index for every measurement. Extraction, splitting, embedding, Qdrant creation, writes and closing are included. No network or SQL. Six samples per method.

| Path for 24 synthetic files | Median ms |
|---|---:|
| Per-file replacement | 976.99 |
| Batched insertion | 372.76 |

This is about 62% less time for this fixture. It does not predict a speedup on a single PDF. The first ten ordered filename lists matched before and after. Both the new backend export and independent browser export reproduced Recall@3 of 96.6%, 89.8%, 97.7%, nDCG@3 of 94.3%, 85.9%, 96.9% and strict counts of 21, 18, 26 for dense, hybrid and reranked respectively. The 162-trial backend repeat had mean total latencies 53.13, 50.21 and 169.24 ms. Offline RAGAS repeated the ID and string measurements on 132 answerable trials. No production accuracy claim.

## Other measurements and decisions

- BM25 retains only one workspace/base/chunk-ID set per local index. Mutations invalidate it. Only ready SQL chunks are eligible. Guarded by the writer lock, this avoids returning stale cached answers. Evaluation uses its own workspace-specific memory index. No user answer cache added.
- Overview executes five bounded-in-count SQL requests. A warm overview median across five reads was 5.45 ms before the development restart and 4.47 ms after. Both sampled the updated service code. These are tiny local snapshots. Chunk counts can use the unique workspace/document/ordinal index. Overview still reads all documents and user turn aggregates. Retrieval loads ready chunk rows. Measure representative query plans before adding indexes or pagination.
- Edge recorded 421.3 ms for a redirected login navigation on the production build. One observation includes browser and redirect costs. No comparable prior navigation sample, bundle speedup or Core Web Vitals claim. No frontend caching of personalized data was added.

## Reproduction and sizing

```powershell
$env:OMP_NUM_THREADS='4'
$env:MKL_NUM_THREADS='4'
$env:HF_HUB_OFFLINE='1'
.\.venv\Scripts\python.exe scripts/profile_local.py --paired
```

Use the same command without --paired for the short profile. For historical comparison use the original locked dependencies and the short profiler against 3c43680 in a separate working copy. Timings are machine dependent.

Models occupy 226,226,875 bytes locally. Allow additional disk for Python, torch, Node, vector files, source bytes, indexes, logs and backups. Start capacity testing with at least 4 GiB RAM for a single API worker plus separate database and frontend capacity. This is an estimate. A 512 MiB process budget is below the observed model-loaded working set. Cold-start limits, ephemeral disks and idle suspension are relevant constraints on free tiers. No hosting provider was provisioned.

Keep one API worker with exclusive access to a persistent embedded Qdrant directory and a durable PostgreSQL database. PostgreSQL holds original bytes, canonical chunks and history. Back up both stores and exercise restore/re-index. For multiple workers consider a private Qdrant server with authentication and TLS, coordinated writes, shared quotas and job ownership. The current implementation targets embedded Qdrant. Changing to server mode requires adaptation and fresh isolation tests. Avoid duplicating models per worker until concurrency and peak memory have been measured.
