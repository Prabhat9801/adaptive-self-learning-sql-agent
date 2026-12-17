# E10: drift experiment on real BIRD dev databases (simulated noisy-oracle LLM, no API calls)

Same pipeline as E9 (`src/driftmem/realdb.py`, `experiments/run_realdb.py --bench bird`), applied to BIRD dev databases.
Full tables: `REPORT_TABLES_bird.md`, raw numbers: `raw_bird.json`. Run time ~35 min, 5 seeds x 800 queries x 4 databases x 6 systems.

## Source and setup
- Data: the official BIRD dev archive `dev.zip` (https://bird-bench.oss-cn-beijing.aliyuncs.com/dev.zip, 346 MB), extracted to `data/bird_raw/ex/dev_20240627/` (gitignored). Not compared with any other copy.
- Databases (4 of 11): superhero, student_club, toxicology, formula_1. Chosen because they are small or medium and have plain identifiers. california_schools and thrombosis_prediction were rejected (column names with spaces/punctuation), financial failed to load (reserved word), debit_card_specializing kept only 6 skeletons, and card_games, codebase_community and european_football_2 are 260-600 MB (too slow).
- Questions: BIRD `question` + gold `SQL` (backticks removed when plain identifiers). The `evidence` hint is NOT appended, so a literal is usable only if it is written in the question itself. Single-SELECT queries without INTERSECT/UNION/EXCEPT/LIKE/HAVING/BETWEEN/EXISTS/CASE/IS NULL/IN(...) are kept.
- Kept questions: 257 of 606 dev questions of these 4 databases (superhero 76/129, student_club 87/158, toxicology 35/145, formula_1 59/174), grouped into 224 skeletons. Many BIRD questions are dropped because the gold SQL is nested or uses LIKE (162), or because a literal is not in the question text (186).
- Drift events chosen automatically from workload usage; the same event types as E9 where the database allows (unit change, column rename, value recode, table rename, 2 add_column). toxicology has no suitable unit/recode target (rename + table rename + add_column only). Some automatic choices are semantically odd (unit x100 on `member.zip`, `circuits.lat`).
- Gold SQL is rewritten for the drifted schema and checked by execution (skeletons that do not survive are dropped: 0 dropped).
- LLM: simulated noisy oracle, p_err = 0.05. Same systems and hyper-parameters as E1-E9 (tuned on the synthetic benchmark). Mean +- 95% CI over 5 seeds; each seed = mean over the 4 databases; paired bootstrap over (database, seed) units.

## Results (pooled)

| System | EX (%) | Tokens/q | Wrong reuse (% of reused) |
|---|---|---|---|
| NoMemory | 95.4 +- 1.1 | 1446 | 0.0 |
| GPTCache-style | 66.7 +- 6.4 | 742 | 52.4 |
| StaticTemplate | 93.5 +- 3.2 | 695 | 8.1 |
| StaticTemplate+FB | 96.6 +- 0.8 | 702 | 2.8 |
| FullFlush | 94.9 +- 2.4 | 857 | 5.4 |
| **Ours** | **97.1 +- 1.3** | **720** | **2.0 +- 1.8** |

Ours minus baseline (paired bootstrap, 95% CI): NoMemory +1.67 pp EX [0.89, 2.38], tokens -51.7% [-56.4, -47.0]; StaticTemplate +3.54 pp [1.84, 6.06]; StaticTemplate+FB +0.41 pp [-0.29, 1.00], tokens +1.8% [+0.8, +2.8]; FullFlush +2.16 pp [0.84, 3.63], tokens -17.0% [-19.2, -14.9]; GPTCache-style +30.3 pp.

## What replicates and what does not
- Replicates: the GPTCache-style cache is unsafe (52% wrong reuse, -29 pp EX); Ours keeps accuracy at the NoMemory level (higher in the simulator, see the caveat below) with about 52% fewer tokens and about 17% fewer tokens than FullFlush.
- Weaker than E1-E7: against drift-unaware StaticTemplate the EX gain is smaller (+3.5 pp, versus about +16 pp in E1) because BIRD questions are long and the 5% oracle errors dominate; StaticTemplate+FB is statistically indistinguishable from Ours in EX (+0.41 pp, CI includes 0) and Ours uses about 1.8% MORE tokens. As in E9 the claim "fewer tokens than a feedback-only template memory" does not replicate; only "equal accuracy at equal cost, and safer than no-feedback" does.
- Ours' accuracy above NoMemory is again a simulator artefact (independent LLM errors are not stored in memory for NoMemory).

## Limitations
Simulated LLM; 4 of 11 BIRD dev databases; only 257 questions (42%) usable; no evidence hint; automatic and sometimes semantically odd drift targets (toxicology has fewer drift events); hand-written parser; hyper-parameters tuned on the synthetic benchmark; absolute BIRD accuracy is NOT comparable to published BIRD numbers (we measure the memory layer under a simulated oracle).

## Reproduce
`./.venv/Scripts/python.exe -I experiments/run_realdb.py --bench bird --seeds 5 --n 800` (needs `data/bird_raw/ex/dev_20240627/` with `dev.json` and `dev_databases/`).
