# CLAUDE.md: handover for any agent working on this repository

Read this first. It tells you what the project is, what is finished, what is still open, how the user wants you to work, and what happened before you arrived (decisions, mistakes, fixes). Last updated: 2026-12-21.

## 1. What this project is

**Title:** *Adaptive Self-Learning SQL Agent: Reducing Token Consumption and Latency through Drift-Aware Continuous Learning* (package name `driftmem`).

A B.Tech **minor project + research paper + thesis + viewing presentation**, Dept. of CSE, University Teaching Department, **CSVTU Bhilai (C.G.)**, session 2026-27, semester VII.

- **Team:** Prabhat Kumar Singh (the user you are mostly talking to), Vidhirani Netam ("Vidhi"), Suman Kumar.
- **Guide:** Dr. J. P. Patra, Associate Professor (his full first name is unknown; never invent it). HOD: Dr. Dipti Verma Arora. Director: Dr. Pankaj Kumar Mishra.
- Branch is written as "Computer Science & Engineering (Artificial Intelligence)" / "B.Tech (Honors) CSE (AI)". The user has not explicitly confirmed this wording.

**The idea in one paragraph.** A text-to-SQL agent normally calls an LLM for every question (tokens + latency). Caching past SQL saves cost, but databases change ("drift"), so a cache blind to drift returns stale SQL, and the dangerous case is *silent* drift (SQL still runs, answer is wrong: e.g. `amount` rescaled x100, `'West'` recoded to `'W'`). `driftmem` is a memory layer between the question and the LLM: typed-slot SQL templates, per-column fingerprints polled every P=10 queries, dependency-based (fine-grained) invalidation, Beta-posterior confidence with decay and user feedback, and a three-tier decision (direct reuse / reuse with quick validation / LLM). We also built **DriftBench**, a synthetic benchmark with benign, loud and silent drift.

**The honest claim (do not inflate it):** *a safe, drift-aware memory design plus the first controlled study of it.* We do **not** claim to fix silent drift for the LLM, to beat MEM-SQL/AgentSM (no head-to-head with their real code), to be "state of the art", or to be more accurate than NoMemory. Our claim is: accuracy about equal to NoMemory, 44-70% fewer tokens, and far less wrong reuse than similarity caches or drift-unaware templates.

## 2. How the user works (important)

- The user writes **Hinglish** (Hindi in Latin script + English). Reply in simple Hinglish, short and direct, with small examples. They want fast work and plain explanations.
- **"av kuch modify mat karna" / "bas batao"** = explain what you understood, change NOTHING until they say go ahead ("do", "karo", "A and do all").
- **Standing instruction:** after finishing a requested change, **commit and push to `main` without asking** ("push kar dena, puchne ki jarurat nahi"). Commit trailer: `Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>` (or whatever attribution the current session asks for).
- **Budget:** real-LLM spend is about USD 4.64 of a hard USD 5 cap. **Do not run any more paid real-LLM experiments.** `llm_real.py` has a spend ledger and refuses beyond the cap.
- **API keys:** only ever read from the environment variable `ANTHROPIC_API_KEY`. Never write a key to any file, log, commit or chat. An old key was pasted in chat earlier; the user was told to revoke it.
- Never invent facts the user has not supplied: publication venue, plagiarism percentage, exact laptop CPU/RAM, real timeline dates, the guide's first name. They are deliberately left open (see section 8).
- The user's email and personal details must not be sent to external services.

## 3. Repository map

```
README.md                 setup, experiment table, headline results (kept in sync with results/)
CLAUDE.md                 this file
src/driftmem/             the implementation
  db.py                   SQLite DB, drift injection, column fingerprints (type + log10 magnitude bucket, or value-set hash)
  workload.py             DriftBench: 76 skeletons, paraphrases, gold SQL, workload sampling
  nlp.py vocab.py         slotting, intent, structural fingerprint, synthetic vocabulary
  memory.py               entries, SQL templatisation, Beta confidence p=(s+2)/(s+f+3), decay, invalidation, eviction
  agent.py                the agent; ALL compared systems are configs of this one class
  systems.py              the 7 systems (NoMemory, GPTCache-style, StaticTemplate, StaticTemplate+FB, FullFlush, Ours, Ours+RT) + ablations
  llm.py                  SimulatedLLM (noisy oracle, token/latency/cost model), count_tokens (1.3 tok/word)
  llm_real.py             Anthropic backend (Claude Haiku 5.5), spend ledger, USD 5 cap, response cache
  realdb.py               Spider/BIRD databases + injected drift (E9/E10/E11)
  gptcache_real.py        wrapper around the real `gptcache` library (E12)
  runner.py               experiment harness and metrics
tests/                    pytest: 32 pass, 1 skipped (gptcache optional)
experiments/              run_*.py (E1-E13), tune.py, make_figures/tables/diagrams.py
results/                  hparams.json, tuning.json, stats.json, results_summary.md, figures, real/, realdb/, gptcache/, stress/ (raw/ is gitignored)
paper/                    IEEE conference paper (main.tex, sections/, tables/, figures/, refs.bib); main.pdf is 12 pages
thesis/                   CSVTU-format report (main.tex, chapters/ch1-5.tex, appendices.tex, frontmatter/); main.pdf is 77 pages
docs/                     see below
scripts/                  run_all.sh/.ps1 (reproduce), build_ppt.py, fix_suman_deck.py, make_15_slides.py, patch_15.py, make_20_slides.py
*.pptx                    presentation decks (section 6)
data/                     Spider and BIRD raw databases: gitignored, NOT in a fresh clone (see README / results/realdb/REPORT*.md to re-obtain)
MInor_Thesis_format/      university .docx templates: gitignored, not in a clone
```

**docs/**: `VIVA_QA.md` (30 honest viva answers + cheat sheet; note its cheat sheet row says "26 tests", the correct number is **32**), `FINAL_VERDICT.md` (where we are better / not better), `NEXT_STEPS.md`, `LITERATURE.md`, `REFERENCE_PAPERS.md`, `VENUES.md` (submission options), `RESEARCH_PLAN.md`, `EXPLAINER_HINGLISH.md`, `PRESENTATION_GUIDE.md`, `VIDHI_REVIEW.md`, `MEMSQL_VS_OURS_EXAMPLE.md`, `TEST3_TEST4_RESULTS.md`, `progress/progress_report.tex/.pdf` (supervisor progress report, 8 pages).

## 4. Environment and commands (Windows, PowerShell/Git Bash)

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt     # numpy, matplotlib, pytest<8.4
.\.venv\Scripts\python.exe -m pytest tests -q                      # 32 passed, 1 skipped
```
- The project venv is Python 3.10 (`./.venv/Scripts/python.exe`). `PYTHONPATH=src` for ad-hoc imports of `driftmem`. For slide work `python-pptx`, `defusedxml`, `lxml`, and `pymupdf` (`import pymupdf`) are installed in the venv.
- `scripts/run_all.sh` reproduces everything (`--full`, `--realdb`, `--paper`, `--real-llm --yes` = paid, avoid).
- E12 needs `requirements-gptcache.txt` (`run_gptcache.py --embed-only`, then without the flag). E13 is `run_stress.py`. Free of API cost.
- LaTeX: MiKTeX at `/c/Program Files/MiKTeX/miktex/bin/x64`. Build with `pdflatex --disable-installer -interaction=nonstopmode main.tex`, then `bibtex main`, then pdflatex twice (thesis needs 3 passes). Run it in the background or with a long timeout; thesis compile takes 1-3 minutes. Check the log for `undefined` references.
- No LibreOffice on this machine. Slides are rendered through **PowerPoint COM** (attach with `[Runtime.InteropServices.Marshal]::GetActiveObject("PowerPoint.Application")`, `Presentations.Open(path,$true,$false,$false)`, `$pr.Export(dir,"PNG",1600,900)`, `$pr.Close()`). **Never kill PowerPoint/WPS processes** (the user has decks open; a kill attempt was blocked).
- **Locked files:** a `.pptx` or `main.pdf` open in PowerPoint/WPS/the IDE cannot be overwritten. Save to a new filename or ask the user to close it. Ignore/avoid committing `~$*.pptx` lock files.

## 5. Experiments and the numbers (all verified against `results/` and the thesis)

| ID | What | DB | LLM | Scale |
|---|---|---|---|---|
| E1-E7 | main comparison, ablation, drift types, poll sweep, thresholds, no-drift control, sensitivity | DriftBench | simulated | 10 seeds x 2000 queries |
| E8 | real LLM validation | DriftBench | Claude Haiku 5.5 | 4 seeds x 250 |
| E9 / E10 | real databases | 5 Spider dev / 4 BIRD dev DBs | simulated | 5 seeds x 800 |
| E11 | real LLM on real DBs (corrected run) | 4 Spider DBs | Claude Haiku 5.5 | 2 seeds x 60 per DB; accuracy **inconclusive** |
| E12 | real `gptcache` library (contributed by Vidhirani) | DriftBench | simulated | 10 x 2000, 4 thresholds |
| E13 | stress: slow monitor, 20% noisy feedback, popularity shift, combined + `verify` variant (Vidhirani) | DriftBench | simulated | 10 x 2000, 5 scenarios |

Test seeds 0-9, validation (tuning) seeds 100-102, disjoint. Tuned values in `results/hparams.json`: theta_hi=0.70, theta_lo=0.55, poll P=10, decay half-life 400, prior (a0,b0)=(2,1), failure/feedback penalty 2, memory capacity 50.

**Key numbers (use exactly these):**
- E1: Ours EX **98.7 ± 0.6%**, **155 vs 501 tokens/query (-69.1%)**, wrong reuse **0.83%**. Ours+RT 91.3 tokens, 0.43 s. GPTCache-style wrong reuse 28.7%. vs FullFlush: +1.04 pp, 15.7% fewer tokens.
- Ablation (E2): without fine-grained invalidation EX **80.4%**; without structural gate 93.3%; without feedback 97.9%. Poll interval: wrong reuse 1.4% (every query) to 10.8% (every 100+).
- E8 (real Claude): EX 99.4 ± 0.8%, **-69.8% tokens, -83.4% latency**.
- E9 Spider: EX 97.8%, 19.3% fewer tokens than FullFlush; E10 BIRD: EX 97.1%, about 17%; similarity-cache wrong reuse 39% (Spider), 52% (BIRD).
- E11: EX 82.3 vs 82.5 (NoMemory), **-44.3% tokens, -51.6% latency**, wrong reuse 10.0% vs FullFlush 5.4% (we are worse here). First E11 run was a harness bug (max_tokens=300 truncated 14% of NoMemory answers and blank SQL counted as success); fixed with max_tokens=700 and rerun.
- E12 real GPTCache: EX 27.8%, wrong reuse 72.1% at default threshold (16-68% across thresholds); even without drift 76.1% wrong reuse.
- E13: decay saves ~47 tokens/query (~28%) under popularity shift; confidence tiers save ~15 tokens under noisy feedback but cost ~2 pp accuracy under a slow monitor (design is fragile there); quick validation never changed an outcome; `verify` variant +2.1 pp in slow-monitor case but was added post hoc, so exploratory only.
- Real-LLM spend about USD 4.64 of 5.

**Known weaknesses to state honestly:** main evaluation uses a simulated LLM; real-LLM runs are small; MEM-SQL-like/AgentSM-like baselines are our simplified re-implementations; drift events are synthetic; single-table SELECT only; the fingerprint detector only sees value magnitude/value-set changes (misses date-format, timezone, business-logic drift and unit changes under ~3x); the detector says *that* something changed, not *what*. The correct SQL after silent drift depends on the LLM being told the new unit/encoding, which in our simulator comes from a schema note (`-- NOTE: ... stored in 1/100 units`) and in production would have to come from a data catalog.

**Never say:** "we are best / state of the art", "more accurate than NoMemory", "better than MEM-SQL", any accuracy conclusion from E11, that every component is proven useful (quick validation is not), that `verify` is a main result, or that the paper is finished/submitted.

## 6. Deliverables and their state

**Thesis** (`thesis/main.pdf`, 77 pages, 0 undefined refs, user has already taken it out; treat as final). Built to the CSVTU format: cover, certificates, declaration, acknowledgement (per-student blocks), abstract (1 page), lists, 5 chapters with chapter-divider pages (centered "CHAPTER - I" + name), References and Appendices dividers, 2pt page border on all pages (eso-pic), black header rule. **Publications chapter was removed** (nothing published yet). Supervisor line is "Dr. J. P. Patra" with "(Associate Professor)" on the next line. Chapter-5 objective table says the research paper is "In progress: writing has started; venue not yet decided." Still open inside the thesis: plagiarism %, exact laptop CPU/RAM (Ch.3 says "personal laptop, CPU only"), timeline dates are approximate. Do not edit the thesis unless asked.

**Research paper** (`paper/main.pdf`, 12 pages IEEE conference format): all 8 sections, 15 tables, 6 figures, 16 references, 0 undefined citations, no pending boxes, numbers match thesis and README. The `[corresponding author email]` placeholder was removed on 2026-12-21 (the email is unknown; add a real one only when the user supplies it). Status everywhere else: "writing started and in progress; not yet submitted".

**Progress report** (`docs/progress/progress_report.pdf`, 8 pages): consistent with thesis; paper row says writing in progress.

**Presentations** (all python-pptx generated or patched; scripts in `scripts/`):
- `Adaptive_SQL_Agent_20slides.pptx`: **the main final deck** (20 slides, built by `scripts/make_20_slides.py` from Suman's deck). Order: Title, Content, Objective, Problem, Literature, Methodology, Architecture, Example template, Decision flow, Drift detection (fingerprints), Expected outcome, Main results, Ablation, Real LLM/DBs, Robustness, Limitations, Scope of Project, Project Status (Done / In progress / On hold), References (9), Thank you. Only slide titles are red; the rest is black/grey (the user disliked too much red/blue).
- `Adaptive_SQL_Agent_Final.pptx` (Suman's original, fixed, 23 slides), `Adaptive_SQL_Agent_15slides.pptx` and `_15slides_v2.pptx` (15-slide cut, black theme, 9 references), `Minor_Project_Presentation.pptx` (13 slides in the college template `Minor_project_ppt_Format.pptx`, with Hinglish speaker notes, `scripts/build_ppt.py`).
- All decks say the paper is "writing in progress / just started". Slide 18 of the 20-slide deck: Done = driftmem, DriftBench, 7 systems, E1-E13, thesis, slides; In progress = paper writing, thesis polish, demo + screenshots; On hold = large real-LLM study (budget), submission venue, plagiarism check.
- `docs/PRESENTATION_GUIDE.md` and `docs/VIVA_QA.md` are the speaking aids.

## 7. History (what happened, in order)

- **Before 2026-12-16:** the user supplied the idea (adaptive self-learning SQL agent), asked for a literature search (AgentSM, MEM-SQL, GPTCache, MeanCache, Agentic Plan Caching, MERIT, etc.; all references verified against arXiv/ACL pages, 16 papers read), a novelty/gap analysis (gap: drift-aware, SQL-specific memory with controlled evaluation), implementation, experiments, paper and thesis.
- **12-16:** first commit: implementation, DriftBench, E1-E7, paper draft.
- **12-16 to 12-17:** real-LLM runs on Claude Haiku 5.5 (E8, E11), Spider/BIRD (E9, E10), E11 harness bug found and corrected, Vidhirani's E12 (real GPTCache) and E13 (stress + `verify`), reference verification, progress report, honest FINAL_VERDICT, viva Q&A, Hinglish explainer, Vidhi's review notes, contribution split. Pushing to GitHub became a standing instruction.
- **12-18:** thesis reformatted to the CSVTU format (many rounds: certificates alignment, acknowledgement blocks, page borders, chapter divider pages, cover enlargement, flowchart box overflow, full-width tables), HOD/Director names added, timeline approximated. Built the 13-slide college-template deck and presentation guide. Analysed and fixed Suman's deck (title slide, overflowing boxes, table wording, legend alignment, thank-you slide copied from the template), then made the 15-slide variants (red only on titles, black not blue, "Mentor" word removed, 9 references).
- **12-18/19:** built the 20-slide deck to show everything (architecture, example, fingerprints, limitations, project status, scope). Paper-status wording unified to "started and in progress" across progress report, guide and decks. Long Hinglish Q&A with the user covering every slide and term (fingerprint/magnitude bucket, confidence formula, EX, tokens/501, response templates, 95% CI and paired bootstrap, seeds, simulated LLM).
- **12-19/20:** thesis edits (Publications removed, supervisor designation in brackets, chapter heading moved up, ch5 line changed), 20-slide deck re-saved, paper checked (complete draft; only the author-email placeholder remains). This `CLAUDE.md` was written on 2026-12-21.

Mistakes already made and corrected (do not repeat): wrong example "5 successes gives p=0.7" (correct: 0.875); the dev-set "100 seeds" confusion (test seeds are 0-9, 100-102 are validation seeds); claiming the fingerprint detector "knows the unit" (it only detects a magnitude/value-set change); viva cheat sheet still says 26 tests.

## 8. What is left and what to do next (action list)

**A. Needs the user (ask, never invent):**
1. Corresponding-author email for the paper title page.
2. Target venue and its template/page limit (options in `docs/VENUES.md`; thesis text says venue "to be decided" was removed with Publications).
3. Guide (Dr. J. P. Patra) review of the paper; apply his comments.
4. Confirm the branch wording ("Computer Science & Engineering (Artificial Intelligence)"); the paper still says "B.Tech. (Computer Science & Engineering)".
5. Plagiarism-check percentage (after the institute check); exact laptop CPU/RAM; real timeline dates; the guide's full first name.
6. Revoke the old API key that was pasted in chat; take viva screenshots (pytest "32 passed, 1 skipped", a demo run); Suman must actually complete the tasks written in his contribution line.
7. New API budget, only if they want the larger real-LLM study (E11 accuracy is inconclusive with 2 seeds).

**B. An agent can do now:**
1. Re-verify uncertain reference details (DAIL-SQL, Reflexion, FrugalGPT venues, CHESS, GPTCache arXiv id, MERIT venue); see `docs/NEXT_STEPS.md`.
2. Fresh literature search right before submission (the area moves fast); add any new close work (e.g. newer MEM-SQL/AgentSM follow-ups) to related work honestly.
3. Once a venue is chosen: reformat `paper/` to its template, page limit and anonymity rules (double-blind => remove author names; arXiv needs endorsement on a first submission).
4. Generate `docs/PRESENTATION_SCRIPT.md` (exact slide text + what to say) from `Adaptive_SQL_Agent_20slides.pptx`.
5. Fix `docs/VIVA_QA.md` cheat sheet ("26 tests" -> 32).
6. Optional code ideas (future work, not needed for the minor project): verify generated SQL before storing it (would reduce the 10% wrong reuse in E11), finer fingerprints (distribution/format/timezone), unit inference from sample values, multi-table/nested SQL, a real MEM-SQL/AgentSM comparison.

**C. Do NOT do:** paid real-LLM runs without explicit new budget; editing the finished thesis unless asked; inflating claims (section 5); committing keys or `~$*.pptx` lock files.

## 9. Playbook for future research work (new experiments, results, updates)

**Data flow to remember.** `src/driftmem` + `experiments/run_*.py` write result files under `results/` (`results/raw/` is gitignored, so a fresh clone has NO raw E1-E7 data; rerun `scripts/run_all.sh --full`, it is resumable and skips finished work, or rely on the committed `paper/tables/*.tex`, `results/stats.json`, `results/results_summary.md`). `experiments/make_tables.py` writes `paper/tables/*.tex` (+ `results/stats.json`, `results/results_summary.md`); `experiments/make_figures.py` writes `paper/figures/F1..F6.pdf`; `experiments/make_diagrams.py` makes the architecture/flow diagrams. The **thesis reuses the paper's tables** with `\input{../paper/tables/...}` (and `paper/figures`), so regenerating a table updates both documents after a LaTeX rebuild. Decks and the progress report contain **hand-typed numbers**, they do not update automatically.

**A. Add or change an experiment**
1. Add a config in `src/driftmem/systems.py` (a new system or ablation is just an `AgentConfig`; the agent is one class in `agent.py`, so behaviour changes go there with a flag defaulting to the old behaviour so old results stay reproducible).
2. For E1-E7 style runs add the job in `experiments/run_experiments.py` (`build_jobs`, `DEFAULT_SEEDS`, `DESCRIPTION`) and its file stem in `experiments/common.py` `EXP_FILES`. Real-DB, real-LLM, GPTCache and stress runs have their own scripts (`run_realdb.py`, `run_realdb_llm.py`, `run_real_llm.py`, `run_gptcache.py`, `run_stress.py`); copy the nearest one for a new E14.
3. Use test seeds 0-9 for reported results; tune only on validation seeds 100-102. Record seeds, n, LLM error rate and feedback rate in the output (existing scripts do).
4. Add or extend a pytest in `tests/` and run `python -m pytest tests -q` (currently 32 pass, 1 skipped). Update that count everywhere if it changes.
5. Run with the simulated LLM first (free). Any real-LLM run needs fresh budget from the user, `--dry-run` first, `--cap`, key from `ANTHROPIC_API_KEY` only.
6. Sanity-check the result against what it should mean before believing it. This project already had a harness bug (E11) that looked like a bad result; investigate surprising numbers offline before rerunning. Do not tune on test seeds. Report negative or inconclusive findings honestly (E11 accuracy, quick validation, confidence tiers under a slow monitor).

**B. Propagate a new or changed result (checklist, in this order)**
1. `results/` files and `results/results_summary.md` (+ a `results/<exp>/REPORT.md` for big experiments).
2. `python experiments/make_tables.py` and `make_figures.py`; for a new table create the `.tex` (booktabs tabular only, no float/caption; the float is added by `\inputtable`/`\input` in the document).
3. **Paper:** `paper/sections/{experiments,results,discussion,conclusion}.tex`, the abstract and intro claims in `paper/main.tex` / `introduction.tex`. Rebuild (section 4). Check every number in the abstract against the tables.
4. **Thesis:** `thesis/chapters/ch3.tex` (method/experiment setup), `ch4.tex` (results), `ch5.tex` (summary, objective table, limitations), abstract in `thesis/frontmatter/abstract.tex`. The abstract must stay on exactly one page, the thesis should stay within the page budget the user cares about, and the thesis is currently considered final: only change it when the user asks.
5. `README.md` (experiment table, headline results), `docs/FINAL_VERDICT.md` (better / not better), `docs/VIVA_QA.md` (add Q&A for the new result), `docs/progress/progress_report.tex` (rebuild the PDF).
6. **Decks:** edit `scripts/make_20_slides.py` (source of truth for the 20-slide deck; it starts from `Adaptive_SQL_Agent_Final.pptx`) or patch the `.pptx` with python-pptx, then render via PowerPoint COM and look at each slide. Keep red only on slide titles, black/grey elsewhere, and 9 references on the reference slide.
7. Update the numbers block in section 5 of this file, the status in section 6, and append a dated entry to `docs/PROJECT_LOG.md`.
8. Run the tests, rebuild PDFs, grep for stale numbers (e.g. `grep -rn "98.7\|155\|44.3" paper thesis README.md docs`), commit, push.

**C. Paper-specific tasks**
- Venue chosen: reformat the paper (`paper/main.tex` uses IEEEtran conference class; helpers `\inputtable`, `\figfile`, `\pending`, `\todo` exist so the document compiles even when a table is missing). Keep refs in `paper/refs.bib` (16 entries, all verified against sources; verify any new one on arXiv/ACL/publisher pages before citing, and never cite something you have not seen).
- New related work: add to `paper/sections/related_work.tex`, `docs/LITERATURE.md` (mark each paper V = read, S = summary only, ? = unread) and the thesis Ch.2. Keep the comparison table of related work accurate and modest.
- Anything the paper claims must be traceable to a file in `results/`.

**D. Thesis rebuild pitfalls.** 3 pdflatex passes plus bibtex; the layout is tuned (page border via eso-pic, chapter dividers via `\BackDivider`/chapter macro, title spacing for the first chapter page, one-page abstract). After text changes check: chapter ends for orphan lines, tables full width, no overfull boxes in the log, page count.

**E. Where things can silently diverge:** the viva cheat-sheet test count, deck numbers, README tables, the progress report, and the "paper status" wording (everywhere: "writing started and in progress, not yet submitted"). Update the status wording everywhere at once when it changes (progress report, PRESENTATION_GUIDE, `scripts/build_ppt.py`, `scripts/make_20_slides.py`, the other decks, thesis Ch.5 objective table).

## 10. Working conventions

- Keep numbers consistent across README, `results/`, paper, thesis, progress report and decks. If you change one, check the others. All claims must come from `results/` and `docs/FINAL_VERDICT.md`.
- Prefer small, targeted edits; rebuild PDFs/decks after edits and check the render before you say it is done. For slides, render via PowerPoint COM and look at the images; for LaTeX read the log.
- Commit with a descriptive message, push to `main`, and report in Hinglish: what changed, file paths, what is still open.
