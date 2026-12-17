# E11 post-mortem: why is the real LLM only ~73% accurate on the Spider databases?

Run analysed: Claude Haiku 5.5 on 4 Spider dev databases (concert_singer, cre_Doc_Template_Mgt, pets_1, poker_player), seeds 0 and 1, n = 60 queries per database and seed (480 queries per system). Offline analysis only: all answers are replayed from `results/real/cache_realdb.jsonl`, no API call. The replay reproduces the stored EX of all 32 paid (database, system, seed) runs exactly (`experiments/analyse_realdb_llm.py`, raw per-query records in `results/real/realdb_llm_analysis.json`).

## Summary (usable as limitations text)

1. In the real-LLM Spider run, 14.2% of the model's SQL answers (68 of 480 NoMemory calls) were cut off at the `max_tokens = 300` limit and returned an empty or truncated query (median visible length 0 characters). Only 1 of these 68 was counted correct. This is a harness problem, not a model or memory problem.
2. NoMemory EX is 73.5% under our strict check, 81.0% under a lenient check (row order, column order, duplicates, rounding ignored) and 85.4% / 94.2% (strict / lenient) on the answers that were not truncated; no drift-related failure of the model was found among the non-truncated answers.
3. Of the 127 wrong NoMemory answers: 67 (53%) truncated output, 36 (28%) correct content in a different column order or with duplicates, 23 (18%) Spider gold-label ambiguity (a column literally named `average`; LEFT JOIN vs JOIN), and 1 genuine model error.
4. Ours' wrong-reuse rate of 9.4% (45 of 480 queries) falls to 5.2% under the lenient check. Of the 25 remaining wrong reuses: 13 reused an entry that was already wrong when it was generated (ambiguity cases), 6 reused an entry stored from a truncated or empty answer, and 6 were stale entries reused within the 10-query polling window after a drift event; 0 were missed by the monitor and 0 came from template generalisation.
5. Under the lenient check the ranking of the four systems is Ours 82.9% > NoMemory 81.0% ≈ FullFlush 80.8% > StaticTemplate+FB 79.4% EX, but with 2 seeds and 4 databases these differences are within noise and must not be presented as a significant improvement.
6. The truncation also exposed an agent weakness: an empty SQL string is accepted as a successful execution (zero rows) and can be stored and reused (41 empty answers in the NoMemory runs, 23 in the Ours runs, 5 wrong reuses); the paid numbers are therefore a lower bound caused by the harness (`max_tokens` too small, empty SQL accepted), not a faithful measure of the method or the model.

## 1. What we re-did

For every (database, seed, system) in `realdb_llm.json` we re-ran the identical agent loop (same workload, same drift schedule, same feedback draws) with the LLM replaced by a cache replay, and recorded for each query: the model's SQL, whether it executed, the rewritten gold SQL, strict correctness (the metric used in the paid run), two lenient correctness levels, which drift kinds touch the query's gold SQL, and for reused answers the query that created the reused memory entry.

Lenient levels (offline side-by-side only; the main metric is unchanged):
* **L1**: set of rows, values sorted inside each row (column order irrelevant), duplicates collapsed, floats rounded to 4 decimals.
* **L2**: L1, or some projection of the model's columns equals the gold result (extra columns). On this run L2 = L1.

(Note, from memory and not verified here: the official Spider execution metric also accepts column permutations of an otherwise equal result, so L1 is closer to the benchmark's own definition than our strict check.)

## 2. NoMemory: where the accuracy goes

| Database | n | truncated calls | strict EX | lenient EX (L1) | strict EX excl. truncated | L1 excl. truncated |
|---|---|---|---|---|---|---|
| concert_singer | 120 | 45 (37.5%) | 50.8 | 51.7 | 80.0 (n=75) | 81.3 |
| cre_Doc_Template_Mgt | 120 | 16 (13.3%) | 78.3 | 78.3 | 90.4 (n=104) | 90.4 |
| pets_1 | 120 | 7 (5.8%) | 65.0 | 94.2 | 69.0 (n=113) | 100.0 |
| poker_player | 120 | 0 | 100.0 | 100.0 | 100.0 | 100.0 |
| **all** | **480** | **68 (14.2%)** | **73.5** | **81.0** | **85.4 (n=412)** | **94.2** |

Classification of the 127 wrong answers (each counted once, in this order):

| Category | Count | Share of wrong | What it is |
|---|---|---|---|
| (d) harness: truncated output | 67 | 52.8% | `max_tokens` = 300 reached; visible SQL is empty (27 of the 48 distinct truncated cache entries) or cut mid-statement (`SEL`, `...GRO`, `...LEF`). All 24 execution errors fall in this class; 41 more are empty strings, which SQLite executes "successfully" with zero rows, and 2 are cut-off queries that still happened to run. |
| (b) shape only | 36 | 28.3% | Same information, different layout. 35 are `pets_1` group-by questions: the model writes `(PetType, AVG(weight))`, the Spider gold writes `(avg(weight), pettype)`. 1 is a DISTINCT difference. Lenient L1 counts all of them as correct. |
| benchmark ambiguity | 23 | 18.1% | 14 are one question ("maximum capacity **and the average** of all stadiums") whose gold SQL selects the stadium column named `average`, not an aggregate; 9 are LEFT JOIN vs JOIN on "each document / each template" (the model keeps groups with zero children, the gold drops them). Both readings are defensible. |
| (a) genuine model error | 1 | 0.8% | a different description column was selected. |
| (c) drift-related model failure | 0 | 0% | no non-truncated answer ignored a renamed identifier, a unit change or a recoded value. |
| (d) schema-prompt problem | 0 found | | all non-truncated failures are explained above; the prompt (CREATE statements + value/unit notes) was sufficient. |

Drift sensitivity of the model (non-truncated answers only): queries whose gold SQL is touched by a harmful drift event 88.1% strict EX (n=185), untouched queries 83.3% (n=227). So drift did not hurt the model; the difference comes from which questions happen to be affected.

Why the truncation hits `concert_singer` hardest (37.5% of calls): the failing prompts are mostly join/group-by questions, and the workload repeats popular questions (Zipf), so one failing question appears many times (the five most frequent wrong questions account for 59 of the 127 wrong answers). Of 364 distinct cached prompts 48 (13.2%) hit the 300-token limit; for them the visible text is 0 characters in 27 cases (median 0, max 196) although 300 output tokens were billed. This points to model reasoning tokens that count against `max_tokens` but are not returned; we cannot confirm that from the cache. For comparison, the earlier synthetic-database real-LLM runs had 3 of 822 cached answers at the limit (0.4%), so those results are not materially affected.

## 3. Wrong reuse of Ours (45 of 480 queries = 9.4%; 22.8% of the 197 reuses)

| Origin of the wrong reuse | Count | Comment |
|---|---|---|
| Shape-only (stored entry was strict-wrong but lenient-correct) | 20 | the `pets_1` column-order cases; wrong only under the strict check |
| Stored entry already wrong when generated: benchmark ambiguity / model reading | 13 | the same "average of all stadiums" and LEFT JOIN questions; memory faithfully reuses the model's answer |
| Stored entry came from a truncated or empty answer | 6 | 5 of them an empty SQL string that was "successfully" executed and stored |
| Entry stale after a harmful drift, reused within 10 queries of the event | 6 | detection latency of the polling monitor (poll interval P = 10) |
| Stale entry missed by the monitor (reused 10 or more queries after the event) | 0 | invalidation itself did not miss any entry |
| Correct when created, wrong later without drift (template/slot generalisation) | 0 | |

Under the lenient check wrong reuse is 25 queries = 5.2%; the other systems: StaticTemplate+FB 14.2% strict / 9.8% lenient, FullFlush 5.8% / 4.0%, NoMemory 0. So FullFlush has the lowest lenient wrong reuse in this run (4.0% vs 5.2% for Ours); with 2 seeds this is not a reliable difference.

## 4. Strict vs lenient, all systems (480 queries each, offline recomputation; main metric unchanged)

| System | strict EX % | lenient EX (L1) % | wrong reuse strict % | wrong reuse L1 % | reuses |
|---|---|---|---|---|---|
| NoMemory | 73.5 | 81.0 | 0.0 | 0.0 | 0 |
| StaticTemplate+FB | 71.9 | 79.4 | 14.2 | 9.8 | 221 |
| FullFlush | 73.5 | 80.8 | 5.8 | 4.0 | 108 |
| Ours | 75.2 | 82.9 | 9.4 | 5.2 | 197 |

These per-query pooled numbers differ slightly from the seed-averaged table in `realdb_llm_summary.md` (which averages per database and seed and gives confidence intervals with 2 seeds).

## 5. What this means and what we could not fix offline

* The low NoMemory accuracy is mostly a measurement/harness effect (truncated answers, strict column order, ambiguous gold labels), not evidence that the model cannot do the task, and not evidence against the memory design.
* The memory design behaves as intended w.r.t. drift in this run: no invalidation misses, only the expected detection-latency cases.
* Agent weakness found: `db.run('')` returns success with zero rows, so an empty model answer is stored as a template. A fix (treat blank SQL as a failure, do not store it) and a re-run of the 48 truncated prompts with a larger `max_tokens` (the cache key does not include `max_tokens`, so the 48 entries must be removed first) would need a few cents to tens of cents of API spend; the remaining project budget is about $0.77 of $5. We did not do this here (the directive forbade API calls and edits to existing files).
* Everything here is from 2 seeds, 4 databases and n = 60; classification of the 23 ambiguity cases was done by reading the model/gold SQL pairs (all distinct pairs were inspected), not by an independent annotator.
