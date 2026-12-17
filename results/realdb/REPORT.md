# E9 — Drift experiment on real Spider databases

**Status:** done, no Anthropic API calls (simulated noisy-oracle LLM, same `p_err = 0.05` as E1). Full tables: `REPORT_TABLES.md`; raw per-run numbers: `raw.json`; log: `run_log.txt`. Code: `src/driftmem/realdb.py`, `experiments/run_realdb.py`, `tests/test_realdb.py` (18 tests pass in total; E1–E8 outputs unchanged — `Ours`, seed 0, E1 reproduces exactly: EX 0.9675, 172.919 tokens/q).

## What was done

| Item | Real (from Spider) | Simulated / constructed by us |
|---|---|---|
| Databases | 5 SQLite databases of the Spider **dev** split: `concert_singer`, `cre_Doc_Template_Mgt`, `pets_1`, `poker_player`, `world_1` (schemas and data unchanged) | drift is applied to in-memory copies |
| Questions + gold SQL | 331 dev questions on these databases; 177 kept → 94 distinct SQL skeletons (see below) | — |
| Paraphrases | other Spider dev questions with the same gold SQL (83 of 94 skeletons have ≥2 phrasings) | — |
| Value variants | literal values drawn from the **real columns** of the database | the new value is substituted into question and SQL |
| Stream | — | Zipf(1.0) popularity over skeletons, 35 % original literals / 65 % resampled; 800 queries; seeds 0–4 |
| LLM | — | noisy oracle: gold SQL rewritten to the *current* schema; with p = 0.05 a plausible mistake (swapped aggregate, flipped comparison, dropped LIMIT) |
| Drift | — | 6 events per database (offsets off the poll grid): add_column, **unit change ×100** (silent), **column rename**, **value recode** (silent), add_column, **table rename**; targets are chosen automatically from workload usage |
| Gold after drift | gold SQL is **rewritten** to the drifted schema and executed (identifiers renamed, `col → (col/100.0)` for unit change, literals mapped for recode); verified: 627 query×event checks, 0 mismatches with the original answers (45 checks skipped where the recoded column itself is selected — its values legitimately change) | — |
| Question parser | — | lightweight stand-in as in E1–E7: value lookup from the DB (entity linking), numbers, small synonym map, schema vocabulary for the structural signature. Hyper-parameters of the agent are the **synthetic-tuned** ones (`results/hparams.json`), not re-tuned |

Systems: NoMemory, GPTCache-style, StaticTemplate, StaticTemplate+FB, FullFlush, Ours (same configurations as E1; only the parser/DB/LLM are swapped). Metrics as before (EX = result equality with the gold answer on the *current* DB, tokens/q, wrong-reuse = % of reused answers that are wrong, hit rate, drift-window = 50 queries after each non-benign event).

## Results (5 DBs × 5 seeds × 800 queries; mean ± 95 % CI over seeds, each seed = mean over the 5 DBs)

| System | EX (%) | Tokens/q | Wrong-reuse (% of reused) | Hit rate (%) | Drift-window EX (%) | Drift-window wrong reuse (%) |
|---|---|---|---|---|---|---|
| NoMemory | 97.2 ± 0.8 | 533 ± 9 | 0.0 | 0.0 | 97.4 ± 1.0 | 0.0 |
| GPTCache-style | 66.7 ± 4.2 | 216 ± 12 | 39.4 ± 5.0 | 86.3 ± 1.0 | 65.2 ± 4.4 | 34.2 ± 4.3 |
| StaticTemplate | 83.7 ± 2.1 | 195 ± 16 | 18.0 ± 2.4 | 87.8 ± 2.8 | 79.4 ± 3.7 | 20.1 ± 3.4 |
| StaticTemplate+FB | 95.5 ± 0.9 | 199 ± 15 | 4.6 ± 1.0 | 86.4 ± 2.6 | 92.2 ± 2.0 | 7.3 ± 1.8 |
| FullFlush | 96.7 ± 1.7 | 261 ± 12 | 3.5 ± 2.0 | 72.2 ± 2.1 | 97.0 ± 1.5 | 2.0 ± 1.0 |
| **Ours** | **97.8 ± 1.1** | **203 ± 15** | **2.0 ± 1.5** | 85.4 ± 2.5 | **97.4 ± 0.9** | **2.0 ± 1.0** |

Paired bootstrap (unit = database × seed, 25 units; Ours minus baseline):

| Baseline | ΔEX (pp) [95 % CI] | Tokens (%) [95 % CI] | ΔWrong-reuse (pp) [95 % CI] |
|---|---|---|---|
| NoMemory | +0.63 [−0.37, +1.46] | **−59.9** [−62.4, −57.4] | +1.98 [+0.97, +3.31] |
| GPTCache-style | **+31.1** [+27.3, +34.7] | +5.7 [−5.5, +18.9] | −37.4 [−43.3, −31.7] |
| StaticTemplate | **+14.1** [+10.7, +17.9] | +4.3 [+3.0, +6.0] | −16.0 [−19.9, −12.2] |
| StaticTemplate+FB | **+2.33** [+1.17, +3.27] | **+2.0** [+1.1, +2.9] | −2.63 [−3.77, −1.20] |
| FullFlush | +1.18 [−0.01, +2.38] | **−19.3** [−22.8, −16.0] | −1.51 [−3.20, +0.05] |

Per-database numbers are in `REPORT_TABLES.md`. Ours has the highest EX on 3 of 5 databases (`concert_singer`, `poker_player`, `world_1`); on `cre_Doc_Template_Mgt` and `pets_1` it is 0.3–0.6 pp below the best system (NoMemory / FullFlush), within noise.

## Diagnostic: where Ours' remaining wrong reuse comes from
Quick check on 3 DBs × 3 seeds (`concert_singer`, `cre_Doc_Template_Mgt`, `pets_1`; not part of the main table; script was a throw-away, numbers copied here):

| p_err | System | EX (%) | Wrong-reuse (%) |
|---|---|---|---|
| 0.00 | **Ours** | 99.8 | 0.22 |
| 0.00 | FullFlush | 99.8 | 0.30 |
| 0.00 | StaticTemplate+FB | 97.1 | 3.32 |
| 0.05 | Ours | 97.7 | 2.24 |
| 0.05 | FullFlush | 97.4 | 2.61 |
| 0.05 | StaticTemplate+FB | 96.4 | 3.59 |

With a perfect LLM Ours reuses almost nothing wrong (0.22 %); the 2 % at p_err = 0.05 is mostly **inherited LLM mistakes** stored in memory (the same effect as in E7 on the synthetic benchmark), not stale entries. A part of the remainder in the drift windows is the polling delay (P = 10), also as in E4.

## How this compares with the synthetic results (E1–E7)
* **Consistent:** similarity-only cache (GPTCache-style) is unsafe (39 % wrong reuse vs 29 % synthetic); templates without drift handling lose ~14 pp EX; flush-everything costs ~19 % more tokens than Ours at equal accuracy (15.7 % synthetic); Ours matches NoMemory accuracy (+0.6 pp, CI includes 0) with ~60 % fewer tokens (69 % synthetic; the real schemas are longer, so the prompt per LLM call is bigger).
* **Weaker / different:** (i) Ours' wrong-reuse (2.0 %) is higher than on DriftBench (0.83 %) — the real questions are messier, hyper-parameters were not re-tuned, and the parser is cruder. (ii) Against **StaticTemplate+FB** Ours gains +2.3 pp EX **but uses 2.0 % more tokens** (synthetic: 2.1 % fewer); i.e. the claim "fewer tokens than a feedback-only memory" does **not** replicate here, only "higher accuracy at equal token cost". (iii) Against FullFlush the EX gain is not significant (CI just includes 0); the clear advantage is tokens (−19 %).

## Limitations (must be stated with these numbers)
1. **LLM is simulated** (oracle + injected mistakes); no real model, so this measures the memory layer, not language understanding. The question stream is partly constructed (paraphrases only where Spider dev has several questions for one SQL; value variants are synthetic substitutions).
2. **Subset:** only dev questions whose gold SQL is a single SELECT without sub-queries/set operations/LIKE/HAVING/BETWEEN/IN/CASE/NULL tests, whose literals occur verbatim in the question, and whose gold answer is non-empty (177 of 331 questions kept; drop reasons per database in `REPORT_TABLES.md`). Complex Spider/BIRD queries are **not** covered. 5 of 20 dev databases used (those where all six drift events apply with ≥ 12 skeletons: also `wta_1` qualified but was dropped because the 100 MB database made the 150 runs impractical on this machine; `singer` had only 11 skeletons; `orchestra`, `tvshow` use identifiers our rewriter does not handle).
3. **Drift is synthetic** (we choose the events), applied to real databases; targets are chosen automatically from workload usage and are therefore sometimes semantically odd (e.g. ×100 on `Version_Number`). The monitor can only see changes its fingerprints cover: value recodes in columns with ≤ 12 distinct text values, magnitude changes of numeric columns, renames. Benign drift here = add_column only (no data growth).
4. Parser, synonym map and signature are hand-written stand-ins; agent hyper-parameters come from the synthetic tuning; 5 seeds × 5 databases (units are not independent across seeds on the same database).
5. BIRD was not used (Spider only); gold-SQL rewriting is regex-based and was validated only as described above.

## Reproduce
```
# data (not committed, ~200 MB zip; SHA-256 00636695dabed6b5f4b8328a16b13e069a2f16591d5efcce57660669c85b121b)
#   Spider databases re-hosted at huggingface.co/datasets/HAL-9001/spider-databases (spider_data.zip, CC-BY-SA-4.0)
#   extracted to data/realdb_raw/ex/spider_data  (database/<db>/<db>.sqlite, dev.json)
./.venv/Scripts/python.exe -I experiments/run_realdb.py            # ~3 min, writes results/realdb/raw.json + REPORT_TABLES.md
./.venv/Scripts/python.exe -I experiments/run_realdb.py --smoke    # 1 DB, 1 seed, 300 queries
./.venv/Scripts/python.exe -m pytest -q tests/test_realdb.py
```
Provenance note: the database archive is a third-party re-host of the official Spider release (checksum as published by the re-host; not independently compared with the Yale Google-Drive copy). Questions/SQL were read from the archive's `dev.json`.
