# Drift-Aware Adaptive Memory for LLM-Based Text-to-SQL Agents

B.Tech minor project (CSVTU Bhilai, Dept. of Computer Science & Engineering) and research paper. A self-learning SQL agent that reuses validated SQL
templates across queries, **evolves its memory from success/failure/feedback, and invalidates only
the entries that a database schema/data change makes unsafe** (schema-version-aware memory).

> **Important honesty note.** The ten-seed experiments (E1-E7) use a *simulated noisy oracle* LLM;
> real-LLM validation (E8: Claude Haiku 5.5, 4 seeds x 250 queries), real-database studies with a simulated LLM (E9: five Spider dev databases; E10: four BIRD dev databases) and a small real-LLM run on real Spider databases (E11: 2 seeds x 60 queries per database, corrected run; inconclusive on accuracy) are included; total real-LLM spend about $4.6 of a $5 limit. The simulator (`src/driftmem/llm.py`) and the benchmark (DriftBench) is synthetic. The
> experiments therefore measure the behaviour of the **memory/decision layer** (reuse safety, token
> accounting, drift recovery), not real-model language understanding. See the *Limitations* section
> of the paper and "Running with a real LLM" below.

**Authors:** Prabhat Kumar Singh, Vidhirani Netam, Suman Kumar
**Guide:** Dr. J. P. Patra, Associate Professor, Department of Computer Science & Engineering, CSVTU Bhilai

## Folder layout

```
Minor Project/
├── README.md
├── requirements.txt
├── docs/
│   ├── original_idea.txt        # the initial idea (as provided)
│   ├── RESEARCH_PLAN.md         # first literature scan, gap analysis, roadmap
│   ├── LITERATURE.md            # annotated related work + reference verification status
│   ├── NEXT_STEPS.md            # status and remaining work
│   ├── FINAL_VERDICT.md         # honest final summary: where we are better / not better, issues, limitations
│   ├── VENUES.md                # where to submit (arXiv, workshops, regional conferences), policy checks
│   ├── VIVA_QA.md               # 25 viva questions with honest answers + cheat sheet
│   ├── EXPLAINER_HINGLISH.md    # simple Hinglish explanation of the whole project
│   └── progress/                # supervisor progress report (progress_report.tex / .pdf)
├── src/driftmem/                # the implementation (importable package)
│   ├── vocab.py                 # synthetic enterprise schema vocabulary
│   ├── db.py                    # SQLite DB, drift injection, column fingerprints
│   ├── workload.py              # DriftBench: skeletons, paraphrases, gold SQL, workload sampling
│   ├── nlp.py                   # entity slotting, intent, structural fingerprint, encoders
│   ├── llm.py                   # LLM backend protocol + SimulatedLLM (token/latency/cost model)
│   ├── llm_real.py              # Anthropic backend (spend ledger, total $5 cap, response cache)
│   ├── memory.py                # memory entries, SQL templatisation, confidence, invalidation
│   ├── gptcache_real.py         # E12: wrapper around the real gptcache library (optional dependency)
│   ├── realdb.py                # E9/E10: Spider and BIRD databases, workload, drift on real DBs
│   ├── agent.py                 # the agent (all compared systems are configs of one class)
│   ├── systems.py               # named systems + ablations
│   └── runner.py                # experiment harness + metrics
├── tests/                       # pytest unit/integration tests
├── experiments/                 # run_experiments.py, tune.py, run_real_llm.py, run_gptcache.py (E12), run_stress.py (E13), make_figures/tables/diagrams
├── results/                     # raw/, figures, hparams.json, tuning.json, stats.json, summary
├── paper/                       # IEEE-format paper (main.tex, sections/, refs.bib, figures/, tables/)
└── thesis/                      # CSVTU-format minor project report (main.tex, chapters/, frontmatter/)
```

## Experiments at a glance

| ID | What | Database | LLM | Scale |
|---|---|---|---|---|
| E1-E7 | Main comparison, ablations, drift types, poll sweep, thresholds, no-drift control, sensitivity | DriftBench (synthetic) | Simulated | 10 seeds x 2000 queries (sweeps: 5 seeds) |
| E8 | Real-LLM validation | DriftBench | Claude Haiku 5.5 | 4 seeds x 250 queries |
| E9 | Real databases | 5 Spider dev DBs | Simulated | 5 seeds x 800 queries |
| E10 | Real databases | 4 BIRD dev DBs | Simulated | 5 seeds x 800 queries |
| E11 | Real LLM on real databases (corrected run) | 4 Spider dev DBs | Claude Haiku 5.5 | 2 seeds x 60 queries per DB (inconclusive on accuracy) |
| E12 | Real `gptcache` library baseline (contributed by Vidhirani Netam) | DriftBench | Simulated | 10 seeds x 2000 queries, 4 thresholds |
| E13 | Stress scenarios (slow monitor, noisy feedback, popularity shift, combined) + `verify` feedback variant (Vidhirani Netam) | DriftBench | Simulated | 10 seeds x 2000 queries, 5 scenarios |

**Where we are better and where we are not** is spelled out in [`docs/FINAL_VERDICT.md`](docs/FINAL_VERDICT.md): safer and cheaper than similarity caches, drift-unaware templates and flush-everything memories; **not** better than a feedback-only template memory in tokens, and E11 is small. Venue options: [`docs/VENUES.md`](docs/VENUES.md); viva preparation: [`docs/VIVA_QA.md`](docs/VIVA_QA.md). Total real-LLM spend about $4.64 of a $5 budget. `pytest`: 32 passed, 1 skipped (the skipped test needs the optional `gptcache` library, see `requirements-gptcache.txt`).

## Setup

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pytest tests -q   # 32 passed, 1 skipped without gptcache

# Optional: E12 (real GPTCache) and E13 (stress scenarios); no API cost
.\.venv\Scripts\python.exe -m pip install -r requirements-gptcache.txt
.\.venv\Scripts\python.exe -I experiments\run_gptcache.py --embed-only   # step 1: embeddings
.\.venv\Scripts\python.exe -I experiments\run_gptcache.py                # step 2: run + report
.\.venv\Scripts\python.exe -I experiments\run_stress.py
```

## Reproduce everything

```powershell
.\.venv\Scripts\python.exe experiments\tune.py                 # tune thresholds on validation seeds 100-102
.\.venv\Scripts\python.exe experiments\run_experiments.py --help
.\.venv\Scripts\python.exe experiments\make_figures.py
.\.venv\Scripts\python.exe experiments\make_tables.py
cd paper; pdflatex main; bibtex main; pdflatex main; pdflatex main      # paper
cd ..\thesis; pdflatex main; bibtex main; pdflatex main; pdflatex main  # thesis
```

Real Spider databases (E9; no API calls; needs the Spider dev databases in `data/realdb_raw/`, not committed, see `results/realdb/REPORT.md`):

```powershell
.\.venv\Scripts\python.exe -I experiments\run_realdb.py            # ~3 min -> results/realdb/
.\.venv\Scripts\python.exe -I experiments\run_realdb.py --smoke    # 1 DB, 1 seed, 300 queries
```

Real databases, BIRD (E10; simulated LLM, no API calls; needs the BIRD dev databases in `data/bird_raw/`, not committed, see `results/realdb/REPORT_BIRD.md`):

```powershell
.\.venv\Scripts\python.exe -I experiments\run_realdb.py --bench bird --seeds 5 --n 800   # ~35 min
```

Real LLM on real Spider databases (E11; costs money; the script refuses to take the total of all real-LLM runs above USD 5; key only from the environment; estimate first with `--dry-run`):

```powershell
$env:ANTHROPIC_API_KEY = "<your key>"   # never commit or share it
.\.venv\Scripts\python.exe -I experiments\run_realdb_llm.py --dbs concert_singer,pets_1,poker_player,cre_Doc_Template_Mgt --n 60 --seeds 0,1 --cap 0.6 --dry-run
.\.venv\Scripts\python.exe -I experiments\run_realdb_llm.py --dbs concert_singer,pets_1,poker_player,cre_Doc_Template_Mgt --n 60 --seeds 0,1 --cap 0.6
```

Real-LLM validation (optional, costs money; hard-capped in total at USD 5; key only from the environment):

```powershell
$env:ANTHROPIC_API_KEY = "<your key>"      # never commit or paste keys
.\.venv\Scripts\python.exe experiments\run_real_llm.py --n 250 --seeds 0,1,2 --cap 2.0
.\.venv\Scripts\python.exe experiments\make_real_table.py
```

Test seeds are 0-9, validation seeds 100-102 (disjoint). Every result file records seeds, workload
size, LLM error rate and feedback rate.

## Headline results (simulated LLM, 10 seeds x 2000 queries, mean ± 95% CI)

| System | Accuracy | Tokens/query | Wrong reuse/query |
|---|---|---|---|
| NoMemory | 97.2 ± 0.4 % | 501 | 0 |
| GPTCache-style | 70.1 ± 5.6 % | 287 | 28.7 % |
| StaticTemplate | 82.4 ± 4.9 % | 157 | 17.1 % |
| StaticTemplate+FB | 97.3 ± 0.5 % | 158 | 2.2 % |
| FullFlush | 97.6 ± 0.9 % | 184 | 1.7 % |
| **Ours** | **98.7 ± 0.6 %** | **155** | **0.8 %** |
| Ours + response templates | 98.7 ± 0.6 % | 91 | 0.8 % |

Fine-grained invalidation is the decisive component (ablation: 98.7 % -> 80.4 % without it). In the base setting
(E2) confidence tiers, decay and quick validation show no measurable effect, and the gain over the
feedback-only baseline is small (+1.3 pp, 2 % tokens). The stress tests (E13) refine this: **decay** saves ~47
tokens/query under a popularity shift, **confidence tiers** save tokens under noisy feedback but *hurt* accuracy
(about 2 pp) when the drift monitor is slow, and **quick validation** never changes an outcome. Full details:
`results/results_summary.md`, `results/stress/REPORT.md`, `paper/main.pdf`.
What remains before submission is in `docs/NEXT_STEPS.md`.

### Real-LLM validation (E8, `experiments/run_real_llm.py`, `results/real/`)

| System | Accuracy | Tokens/query | Latency (s/query) | Wrong reuse |
|---|---|---|---|---|
| NoMemory | 99.0 ± 1.5 % | 731 | 2.74 | 0 % |
| StaticTemplate+FB | 88.8 ± 9.6 % | 196 | 0.40 | 11.0 % |
| FullFlush | 99.6 ± 0.5 % | 385 | 0.78 | 0.1 % |
| **Ours** | 99.4 ± 0.8 % | **221** (-69.8 %) | **0.45** (-83.4 %) | 0.4 % |

4 seeds x 250 queries (estimated spend about $2.6). Only SQL generation is sent to the model; confidence intervals are still wide for the baselines. The API key is read
from the `ANTHROPIC_API_KEY` environment variable and is never stored in the repository.

### Real Spider databases (E9, `experiments/run_realdb.py`, `results/realdb/`)

5 Spider dev databases x 5 seeds x 800 queries, simulated noisy-oracle LLM (p_err 0.05), 6 injected drift events per database, 177 single-SELECT questions (94 skeletons).

| System | EX | Tokens/query | Wrong reuse |
|---|---|---|---|
| NoMemory | 97.2 ± 0.8 % | 533 | 0 % |
| GPTCache-style | 66.7 ± 4.2 % | 216 | 39.4 % |
| StaticTemplate | 83.7 ± 2.1 % | 195 | 18.0 % |
| StaticTemplate+FB | 95.5 ± 0.9 % | 199 | 4.6 % |
| FullFlush | 96.7 ± 1.7 % | 261 | 3.5 % |
| **Ours** | **97.8 ± 1.1 %** | 203 | 2.0 % |

Consistent with DriftBench: similarity-only cache is unsafe, drift-unaware templates lose ~14 pp EX, Ours matches NoMemory accuracy with ~60 % fewer tokens and uses 19 % fewer tokens than FullFlush. **Does not replicate:** the token advantage over StaticTemplate+FB (Ours uses 2 % *more*; only the +2.3 pp accuracy gain remains). Limitations: simulated LLM, single-SELECT questions only, 5 of 20 dev databases, third-party re-host of the Spider archive. Details: `results/realdb/REPORT.md`.

### Real BIRD databases (E10, `experiments/run_realdb.py --bench bird`, `results/realdb/REPORT_BIRD.md`)

4 BIRD dev databases (superhero, student_club, toxicology, formula_1) x 5 seeds x 800 queries, simulated LLM, 257 usable questions (224 skeletons).

| System | EX | Tokens/query | Wrong reuse |
|---|---|---|---|
| NoMemory | 95.4 ± 1.1 % | 1446 | 0 % |
| GPTCache-style | 66.7 ± 6.4 % | 742 | 52.4 % |
| StaticTemplate | 93.5 ± 3.2 % | 695 | 8.1 % |
| StaticTemplate+FB | 96.6 ± 0.8 % | 702 | 2.8 % |
| FullFlush | 94.9 ± 2.4 % | 857 | 5.4 % |
| **Ours** | **97.1 ± 1.3 %** | 720 | 2.0 % |

Replicates: similarity-only cache unsafe; Ours ~52 % fewer tokens than NoMemory and 17 % fewer than FullFlush. **Does not replicate:** versus StaticTemplate+FB the EX difference is +0.41 pp (CI includes 0) and Ours uses 1.8 % *more* tokens.

### Real LLM on real Spider databases (E11, `experiments/run_realdb_llm.py`, `results/real/realdb_llm_v2_summary.md`)

Claude Haiku 5.5, 4 Spider databases, only 2 seeds x 60 queries per database (budget-limited), so confidence intervals are very wide. Corrected run (`max_tokens` 700; blank or truncated SQL = failed generation).

| System | EX strict / lenient | Tokens/query | Latency (s/query) | Wrong reuse strict / lenient |
|---|---|---|---|---|
| NoMemory | 82.5 / 90.4 % | 954 | 2.20 | 0 / 0 % |
| StaticTemplate+FB | 78.3 / 85.8 % | 493 (-48.3 %) | 0.99 | 14.2 / 10.0 % |
| FullFlush | 81.9 / 89.6 % | 751 (-21.3 %) | 1.50 | 5.4 / 3.5 % |
| **Ours** | 82.3 / 90.2 % | 532 (-44.3 %) | 1.07 (-51.6 %) | 10.0 / 5.8 % |

**Reading:** Ours matches NoMemory accuracy at about 44 % fewer tokens and about half the latency, but all accuracy intervals overlap (inconclusive on accuracy) and Ours has **higher wrong reuse than FullFlush** (a wrong LLM answer is stored and reused).

> **The first (initial) E11 run was affected by a harness problem** (`results/real/REALDB_LLM_ANALYSIS.md`): 14.2 % of NoMemory answers were truncated at `max_tokens=300`, and a bug stored blank SQL as a zero-row success. Both are fixed (tests pass) and the corrected run above replaces it; the old results are kept for the record (`realdb_llm.json`). Total real-LLM spend about $4.6 of the $5 limit.

### E12: the real GPTCache library (`experiments/run_gptcache.py`, `results/gptcache/REPORT.md`)

`gptcache` 0.1.44 with its default pipeline (Onnx embeddings, sqlite+faiss, SearchDistanceEvaluation) caching question -> SQL, same setting as E1. At the library default `similarity_threshold=0.8` (= cosine >= 0.6) it reaches **27.8 % EX with 72.1 % wrong reuse per query**; even at 0.95 it reaches only 67.7 % EX at 199 tokens/query (Ours: 98.7 %, 155). Without drift it is just as bad (76 % wrong reuse): it confuses questions that differ only in literals. Our earlier "GPTCache-style" re-implementation was therefore *more* favourable to GPTCache than the real library. Optional dependencies: `requirements-gptcache.txt`.

### E13: stress scenarios for decay, confidence tiers, quick validation (`experiments/run_stress.py`, `results/stress/REPORT.md`)

Slow monitor (poll 250), 20 % wrong feedback, popularity shift at the midpoint, and all combined. **Decay** pays off under a popularity shift (removing it costs +47 tokens/query, +28 %). **Confidence** saves ~15 tokens/query (~10 %) under noisy feedback but *hurts* with a slow monitor (EX 95.6 % vs 97.7 % for evict-on-thumbs-down): high confidence keeps a silently stale template in the direct tier. **Quick validation** never changes an outcome (EXPLAIN only catches what execution catches; the empty-result check never fires). An exploratory variant, `feedback="verify"` (a thumbs-down forces re-generation before the next reuse), fixes the slow-monitor case (97.8 %, +1 token/query) but loses the noisy-feedback token saving; it was added after seeing these results and is not tuned. Hinglish write-up: `docs/TEST3_TEST4_RESULTS.md`.

## Method in one paragraph

1. **Preprocess & fingerprint** – literals are slotted (`<cat:region>`, `<num>`); intent and a structural
   fingerprint (operation type + schema-grounded terms) are derived; a concept embedding is computed.
2. **Memory search** – candidates must share the slot signature and fingerprint; best cosine wins.
3. **Adaptive decision** – confidence `C = sim × Beta-posterior(successes, failures)`;
   `C ≥ θ_hi` reuse directly, `θ_lo ≤ C < θ_hi` reuse after quick validation (EXPLAIN dry-run + empty-result
   sanity check), otherwise full LLM reasoning.
4. **Drift monitor** – column-level fingerprints (type, magnitude bucket, value-set hash) are polled; entries
   whose table/column dependencies changed are invalidated (not the whole cache).
5. **Learning** – success↑, failure/feedback↓, unused evidence decays (half-life), better SQL replaces old,
   score-based eviction. Simple numeric answers use templates instead of an LLM call.

## Real LLM backend

`src/driftmem/llm_real.py` implements `LLMBackend` for the Anthropic Messages API (default model
`claude-haiku-5-5`). It keeps a spend ledger that refuses calls beyond the `--cap` (shared total maximum 5.0 USD across all real-LLM runs) and
caches responses so all systems see identical model outputs. **Security:** the API key is read only from the
`ANTHROPIC_API_KEY` environment variable; it is never written to files or logs. Never paste keys into chats or commits; revoke any key that was exposed.
