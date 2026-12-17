# E11: real LLM (claude-haiku-5-5) on real Spider databases
databases=['concert_singer', 'cre_Doc_Template_Mgt', 'pets_1', 'poker_player'], seeds=[0, 1], n=60, est. spend $0.4097

| System | EX strict (%) | EX lenient (%) | Tokens/q | SQL-LLM calls/q | Wrong reuse/q strict (%) | Wrong reuse/q lenient (%) | Latency (s/q) |
|---|---|---|---|---|---|---|---|
| NoMemory | 82.5 ± 10.6 | 90.4 ± 31.8 | 954 ± 74 | 1.00 ± 0.00 | 0.0 ± 0.0 | 0.0 ± 0.0 | 2.20 ± 0.96 |
| StaticTemplate+FB | 78.3 ± 5.3 | 85.8 ± 26.5 | 493 ± 310 | 0.52 ± 0.19 | 14.2 ± 5.3 | 10.0 ± 21.2 | 0.99 ± 1.16 |
| FullFlush | 81.9 ± 7.9 | 89.6 ± 26.5 | 751 ± 160 | 0.77 ± 0.29 | 5.4 ± 5.3 | 3.5 ± 18.5 | 1.50 ± 0.36 |
| Ours | 82.3 ± 2.6 | 90.2 ± 18.5 | 532 ± 96 | 0.56 ± 0.05 | 10.0 ± 10.6 | 5.8 ± 21.2 | 1.07 ± 0.79 |

Tokens saved vs NoMemory: StaticTemplate+FB: 48.3%, FullFlush: 21.3%, Ours: 44.3%
Latency reduction vs NoMemory: StaticTemplate+FB: 54.9%, FullFlush: 31.8%, Ours: 51.6%