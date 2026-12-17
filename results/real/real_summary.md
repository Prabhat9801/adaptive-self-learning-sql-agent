# Real-LLM results (claude-haiku-5-5, n=250, seeds=[0, 1, 2, 3], est. spend $2.6249)

| System | EX (%) | Tokens/q | SQL-LLM calls/q | Wrong reuse/q (%) | Latency (s/q) |
|---|---|---|---|---|---|
| NoMemory | 99.0 ± 1.5 | 731 ± 21 | 1.00 ± 0.00 | 0.0 ± 0.0 | 2.74 ± 0.45 |
| StaticTemplate+FB | 88.8 ± 9.6 | 196 ± 25 | 0.28 ± 0.03 | 11.0 ± 9.3 | 0.40 ± 0.08 |
| FullFlush | 99.6 ± 0.5 | 385 ± 44 | 0.54 ± 0.07 | 0.1 ± 0.3 | 0.78 ± 0.18 |
| Ours | 99.4 ± 0.8 | 221 ± 38 | 0.31 ± 0.05 | 0.4 ± 0.5 | 0.45 ± 0.12 |

Tokens saved vs NoMemory: StaticTemplate+FB: 73.2%, FullFlush: 47.4%, Ours: 69.8%
Latency reduction vs NoMemory: StaticTemplate+FB: 85.4%, FullFlush: 71.5%, Ours: 83.4%