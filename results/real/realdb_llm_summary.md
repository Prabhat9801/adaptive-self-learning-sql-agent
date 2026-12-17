# E11: real LLM (claude-haiku-5-5) on real Spider databases
databases=['concert_singer', 'cre_Doc_Template_Mgt', 'pets_1', 'poker_player'], seeds=[0, 1], n=60, est. spend $1.6061

| System | EX (%) | Tokens/q | SQL-LLM calls/q | Wrong reuse/q (%) | Latency (s/q) |
|---|---|---|---|---|---|
| NoMemory | 73.5 ± 23.8 | 939 ± 62 | 1.00 ± 0.00 | 0.0 ± 0.0 | 3.10 ± 3.39 |
| StaticTemplate+FB | 71.9 ± 18.5 | 515 ± 508 | 0.54 ± 0.34 | 14.2 ± 5.3 | 1.03 ± 1.59 |
| FullFlush | 73.5 ± 23.8 | 742 ± 71 | 0.77 ± 0.21 | 5.8 ± 5.3 | 1.48 ± 0.62 |
| Ours | 75.2 ± 29.1 | 565 ± 408 | 0.59 ± 0.29 | 9.4 ± 7.9 | 1.14 ± 1.35 |

Tokens saved vs NoMemory: StaticTemplate+FB: 45.2%, FullFlush: 21.0%, Ours: 39.8%
Latency reduction vs NoMemory: StaticTemplate+FB: 66.7%, FullFlush: 52.2%, Ours: 63.4%