# Drift-Aware Adaptive Memory for LLM-Based Text-to-SQL Agents

College minor project and research paper. A self-learning SQL agent that reuses validated SQL
templates across queries, **evolves its memory from success/failure/feedback, and invalidates only
the entries that a database schema/data change makes unsafe** (schema-version-aware memory).

> **Important honesty note.** The ten-seed experiments (E1-E7) use a *simulated noisy oracle* LLM;
> a small real-LLM validation (E8: Claude Haiku 5.5, 3 seeds x 250 queries, est. spend $1.96) is included. The simulator (`src/driftmem/llm.py`) and the benchmark (DriftBench) is synthetic. The
> experiments therefore measure the behaviour of the **memory/decision layer** (reuse safety, token
> accounting, drift recovery), not real-model language understanding. See the *Limitations* section
> of the paper and "Running with a real LLM" below.

## Folder layout

```
Minor Project/
├── README.md
├── requirements.txt
├── docs/
│   ├── original_idea.txt        # the initial idea (as provided)
│   ├── RESEARCH_PLAN.md         # first literature scan, gap analysis, roadmap
│   └── LITERATURE.md            # annotated related work + "verify before submission" checklist
├── src/driftmem/                # the implementation (importable package)
│   ├── vocab.py                 # synthetic enterprise schema vocabulary
│   ├── db.py                    # SQLite DB, drift injection, column fingerprints
│   ├── workload.py              # DriftBench: skeletons, paraphrases, gold SQL, workload sampling
│   ├── nlp.py                   # entity slotting, intent, structural fingerprint, encoders
│   ├── llm.py                   # LLM backend protocol + SimulatedLLM (token/latency/cost model)
│   ├── memory.py                # memory entries, SQL templatisation, confidence, invalidation
│   ├── agent.py                 # the agent (all compared systems are configs of one class)
│   ├── systems.py               # named systems + ablations
│   └── runner.py                # experiment harness + metrics
├── tests/                       # pytest unit/integration tests
├── experiments/                 # run_experiments.py, tune.py, make_figures.py, make_tables.py
├── results/                     # raw/, figures, hparams.json, tuning.json, stats.json, summary
└── paper/                       # LaTeX source (main.tex, sections/, refs.bib, figures/, tables/)
```

## Setup

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pytest tests -q
```

## Reproduce everything

```powershell
.\.venv\Scripts\python.exe experiments\tune.py                 # tune thresholds on validation seeds 100-102
.\.venv\Scripts\python.exe experiments\run_experiments.py --help
.\.venv\Scripts\python.exe experiments\make_figures.py
.\.venv\Scripts\python.exe experiments\make_tables.py
cd paper; pdflatex main; bibtex main; pdflatex main; pdflatex main
```

Test seeds are 0-9, validation seeds 100-102 (disjoint). Every result file records seeds, workload
size, LLM error rate and feedback rate.

## Headline results (simulated LLM, 10 seeds x 2000 queries, mean � 95% CI)

| System | Accuracy | Tokens/query | Wrong reuse/query |
|---|---|---|---|
| NoMemory | 97.2 � 0.4 % | 501 | 0 |
| GPTCache-style | 70.1 � 5.6 % | 287 | 28.7 % |
| StaticTemplate | 82.4 � 4.9 % | 157 | 17.1 % |
| StaticTemplate+FB | 97.3 � 0.5 % | 158 | 2.2 % |
| FullFlush | 97.6 � 0.9 % | 184 | 1.7 % |
| **Ours** | **98.7 � 0.6 %** | **155** | **0.8 %** |
| Ours + response templates | 98.7 � 0.6 % | 91 | 0.8 % |

Fine-grained invalidation is the decisive component (ablation: 98.7 % -> 80.4 % without it). Confidence tiers,
decay and quick validation showed **no measurable effect** on this benchmark, and the gain over the
feedback-only baseline is small (+1.3 pp, 2 % tokens). Full details: `results/results_summary.md`, `paper/main.pdf`.
What remains before submission is in `docs/NEXT_STEPS.md`.

### Real-LLM validation (E8, `experiments/run_real_llm.py`, `results/real/`)

| System | Accuracy | Tokens/query | Latency (s/query) | Wrong reuse |
|---|---|---|---|---|
| NoMemory | 99.5 � 0.6 % | 728 | 2.67 | 0 % |
| StaticTemplate+FB | 88.1 � 17.8 % | 202 | 0.41 | 11.6 % |
| FullFlush | 99.6 � 1.0 % | 385 | 0.77 | 0.1 % |
| **Ours** | 99.2 � 1.0 % | **230** | **0.46** | 0.5 % |

Only SQL generation is sent to the model; 3 seeds only, so confidence intervals are wide. The API key is read
from the `ANTHROPIC_API_KEY` environment variable and is never stored in the repository.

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

## Running with a real LLM

Implement `driftmem.llm.LLMBackend` (`generate_sql`, `generate_answer`, both returning `LLMResult`), pass it
in place of `SimulatedLLM` in `runner.run_system`, and use a real benchmark database. The real-LLM path is
**not implemented or tested in this repository** (future work).
