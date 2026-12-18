# Presentation guide (13 slides, `Minor_Project_Presentation.pptx`)

Speaker notes in Hinglish are inside every slide (View > Notes in PowerPoint).

Time: about 8-10 minutes for slides 1-12, then questions.

## Live demo (if asked "project dikhao")
1. `cd` to the project, then `.\.venv\Scripts\python.exe -m pytest tests -q` -> shows "32 passed, 1 skipped".
2. `PYTHONPATH=src` run: `.\.venv\Scripts\python.exe experiments\run_experiments.py --quick` (small smoke test).
3. Open `thesis/main.pdf` Chapter 4 tables and `paper/` figures for results.
4. Show GitHub repo page (code, README, results).
Do not run paid real-LLM runs live.

## Things to say honestly
- Most real-database experiments use a simulated LLM; real-LLM runs are small.
- Quick validation never fired; confidence tiers cost ~2 points under a slow monitor.
- Paper writing has started and is in progress; not yet submitted.
