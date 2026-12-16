# Real-LLM results (claude-haiku-5-5, n=250, seeds=[0, 1, 2], est. spend $1.9572)

| System | EX (%) | Tokens/q | SQL-LLM calls/q | Wrong reuse/q (%) | Latency (s/q) |
|---|---|---|---|---|---|
| NoMemory | 99.5 ± 0.6 | 728 ± 34 | 1.00 ± 0.00 | 0.0 ± 0.0 | 2.67 ± 0.77 |
| StaticTemplate+FB | 88.1 ± 17.8 | 202 ± 32 | 0.29 ± 0.04 | 11.6 ± 17.5 | 0.41 ± 0.14 |
| FullFlush | 99.6 ± 1.0 | 385 ± 85 | 0.54 ± 0.12 | 0.1 ± 0.6 | 0.77 ± 0.34 |
| Ours | 99.2 ± 1.0 | 230 ± 51 | 0.32 ± 0.08 | 0.5 ± 0.6 | 0.46 ± 0.22 |

Tokens saved vs NoMemory: StaticTemplate+FB: 72.3%, FullFlush: 47.1%, Ours: 68.5%
Latency reduction vs NoMemory: StaticTemplate+FB: 84.7%, FullFlush: 71.2%, Ours: 82.6%