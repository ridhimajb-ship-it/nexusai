# Cedar benchmark

Run `e909a547-b66b-45d4-aeed-28f256985813` finished 2026-12-25T08:47:52.539843+00:00. 54 questions, 24 synthetic documents, 10 candidates, top 3. Local extractive answers.

| Metric | vector | hybrid | hybrid_rerank |
|---|---:|---:|---:|
| Context precision | 94.3% | 85.2% | 96.6% |
| Context fact recall | 96.6% | 89.8% | 97.7% |
| Word F1 | 22.6% | 21.8% | 19.7% |
| Quote support | 100.0% | 100.0% | 100.0% |
| Cosine | 0.7821 | 0.7706 | 0.8213 |
| Hit rate@K | 97.7% | 90.9% | 97.7% |
| Precision@K | 38.6% | 36.4% | 39.4% |
| Recall@K | 96.6% | 89.8% | 97.7% |
| MRR@K | 94.3% | 85.6% | 96.6% |
| nDCG@K | 94.3% | 85.9% | 96.9% |
| Reference fact coverage | 89.8% | 87.5% | 75.0% |
| Citation precision | 49.5% | 43.5% | 66.7% |
| Citation recall | 89.8% | 87.5% | 75.0% |
| Citation validity | 100.0% | 100.0% | 100.0% |
| Correct refusals | 30.0% | 30.0% | 90.0% |
| Strict passes | 21 | 18 | 26 |
| Citations | 97 | 108 | 63 |
| Mean retrieval (ms) | 156.01 | 135.67 | 104.21 |
| Mean rerank (ms) | 0.00 | 0.00 | 164.92 |
| Mean generation (ms) | 0.08 | 0.08 | 0.07 |
| Mean total (ms) | 157.20 | 136.91 | 270.28 |
| Median (ms) | 39.66 | 42.17 | 142.14 |
| P95 (ms) | 809.86 | 613.86 | 769.03 |

## Strict passes by category

| Category | vector | hybrid | hybrid_rerank |
|---|---:|---:|---:|
| adversarial | 0/1 | 0/1 | 0/1 |
| conflict | 2/2 | 2/2 | 2/2 |
| exact | 4/8 | 4/8 | 2/8 |
| factual | 1/6 | 0/6 | 3/6 |
| identifier | 1/3 | 1/3 | 2/3 |
| multiple | 3/6 | 3/6 | 4/6 |
| numerical | 2/4 | 1/4 | 3/4 |
| paraphrase | 1/4 | 1/4 | 0/4 |
| semantic | 4/10 | 3/10 | 1/10 |
| unanswerable | 3/10 | 3/10 | 9/10 |

| Strategy | Stage | N | Mean | Median | P95 |
|---|---|---:|---:|---:|---:|
| vector | total_ms | 54 | 157.200 | 39.663 | 809.858 |
| vector | rerank_ms | 54 | 0.000 | 0.000 | 0.000 |
| vector | retrieval_ms | 54 | 156.012 | 38.564 | 808.499 |
| vector | generation_ms | 54 | 0.079 | 0.072 | 0.210 |
| hybrid | total_ms | 54 | 136.908 | 42.169 | 613.855 |
| hybrid | rerank_ms | 54 | 0.000 | 0.000 | 0.000 |
| hybrid | retrieval_ms | 54 | 135.670 | 41.175 | 612.426 |
| hybrid | generation_ms | 54 | 0.082 | 0.071 | 0.171 |
| hybrid_rerank | total_ms | 54 | 270.282 | 142.139 | 769.027 |
| hybrid_rerank | rerank_ms | 54 | 164.925 | 101.363 | 519.228 |
| hybrid_rerank | retrieval_ms | 54 | 104.212 | 40.898 | 208.278 |
| hybrid_rerank | generation_ms | 54 | 0.070 | 0.085 | 0.167 |

 vector {'Extra source': 24, 'False refusal': 2, 'Incomplete retrieval': 2, 'Missing reference fact': 3, 'Unsupported answer': 7}

 hybrid {'Extra source': 28, 'Incomplete retrieval': 5, 'Missing reference fact': 5, 'False refusal': 1, 'Unsupported answer': 7}

 hybrid_rerank {'Extra source': 17, 'False refusal': 10, 'Incomplete retrieval': 1, 'Missing reference fact': 1, 'Unsupported answer': 1}

One local run on synthetic labels. See [methodology](../ARCHITECTURE.md#phase-6-evaluation) and [raw export](../../frontend/public/benchmarks/cedar.json). No independent quality or production latency claim.
