# E12: real GPTCache library vs our system (DriftBench, simulated LLM)

n=2000 queries, seeds=[0, 1, 2, 3, 4, 5, 6, 7, 8, 9], p_err=0.05, fb_rate=0.2. Mean ± 95% CI over seeds.
GPTCache (real) = `gptcache` 0.1.44 with its default pipeline: Onnx (paraphrase-albert) embeddings, sqlite+faiss store, SearchDistanceEvaluation; the number after @ is `similarity_threshold` (library default 0.8).

GPTCache L2-normalises embeddings, and SearchDistanceEvaluation(max_distance=4) accepts a hit when the squared L2 distance is <= 4(1-s), i.e. cosine similarity >= 2s-1: @0.7 -> cos >= 0.4, @0.8 -> cos >= 0.6, @0.9 -> cos >= 0.8, @0.95 -> cos >= 0.9.

| System | EX % | Tokens/q | SQL-LLM calls/q | Hit % | Wrong reuse/q % | Drift-window EX % |
|---|---|---|---|---|---|---|
| NoMemory | 97.2 ± 0.4 | 501.0 ± 10.3 | 1.00 ± 0.00 | 0.0 ± 0.0 | 0.0 ± 0.0 | 96.9 ± 1.1 |
| GPTCache-style | 70.1 ± 5.6 | 286.8 ± 13.5 | 0.48 ± 0.02 | 52.4 ± 2.2 | 28.7 ± 5.6 | 69.3 ± 6.0 |
| GPTCache (real) @0.7 | 16.3 ± 6.8 | 99.1 ± 17.8 | 0.02 ± 0.00 | 98.4 ± 0.3 | 83.7 ± 6.8 | 18.5 ± 7.0 |
| GPTCache (real) @0.8 | 27.8 ± 6.2 | 109.3 ± 13.0 | 0.04 ± 0.00 | 96.4 ± 0.4 | 72.1 ± 6.2 | 30.0 ± 6.7 |
| GPTCache (real) @0.9 | 52.0 ± 5.7 | 142.3 ± 7.9 | 0.12 ± 0.01 | 88.1 ± 1.0 | 47.7 ± 5.6 | 50.0 ± 6.1 |
| GPTCache (real) @0.95 | 67.7 ± 4.8 | 198.7 ± 9.0 | 0.26 ± 0.02 | 73.9 ± 2.0 | 31.5 ± 4.8 | 63.2 ± 5.8 |
| Ours | 98.7 ± 0.6 | 155.0 ± 8.3 | 0.15 ± 0.00 | 85.1 ± 0.4 | 0.8 ± 0.5 | 97.9 ± 1.3 |
| GPTCache (real) @0.8 [no drift] | 23.9 ± 6.2 | 99.5 ± 13.7 | 0.01 ± 0.00 | 98.8 ± 0.1 | 76.1 ± 6.2 | — |
| Ours [no drift] | 98.8 ± 0.6 | 141.6 ± 8.1 | 0.13 ± 0.00 | 87.1 ± 0.4 | 0.8 ± 0.6 | — |
