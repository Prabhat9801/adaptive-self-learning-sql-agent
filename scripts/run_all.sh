#!/usr/bin/env bash
# Reproduce the project's results from a clean checkout.
#   scripts/run_all.sh                 # tests + quick smoke runs (minutes, no data download needed)
#   scripts/run_all.sh --full          # E1-E7 at paper scale (resumable; skips finished work), figures, tables
#   scripts/run_all.sh --realdb        # E9/E10 simulated-LLM experiments on Spider/BIRD (needs data/, see README)
#   scripts/run_all.sh --paper         # rebuild paper.pdf and thesis.pdf (needs pdflatex + bibtex)
#   scripts/run_all.sh --real-llm --yes   # PAID real-LLM runs (E8, E11); needs ANTHROPIC_API_KEY and an explicit --yes
set -euo pipefail
cd "$(dirname "$0")/.."
PY="${PYTHON:-./.venv/Scripts/python.exe}"; [ -x "$PY" ] || PY="./.venv/bin/python"; [ -x "$PY" ] || PY="python"
FULL=0; REALDB=0; PAPER=0; REAL=0; YES=0
for a in "$@"; do case "$a" in
  --full) FULL=1;; --realdb) REALDB=1;; --paper) PAPER=1;; --real-llm) REAL=1;; --yes) YES=1;;
  -h|--help) sed -n 2,8p "$0"; exit 0;;
  *) echo "unknown option $a" >&2; exit 2;; esac; done

if [ "$REAL" = 1 ]; then
  if [ -z "${ANTHROPIC_API_KEY:-}" ]; then echo "REFUSED: set ANTHROPIC_API_KEY in your shell first (never put it in a file)." >&2; exit 2; fi
  if [ "$YES" != 1 ]; then echo "REFUSED: real-LLM runs cost money; pass --yes to confirm (caps: E8 \$2.0, E11 \$0.6; global ceiling \$5)." >&2; exit 2; fi
fi

echo "== tests"; "$PY" -m pytest -q

if [ "$FULL" = 1 ]; then
  echo "== tuning on validation seeds 100-102 (writes results/hparams.json; ~long)"; "$PY" experiments/tune.py
  echo "== E1-E7 (n=2000, default seeds; resumable)"; "$PY" experiments/run_experiments.py --exp all
  echo "== figures and tables"; "$PY" experiments/make_figures.py; "$PY" experiments/make_tables.py
else
  echo "== quick smoke run of E1-E7 (-> results/raw_quick)"; "$PY" experiments/run_experiments.py --quick
fi

if [ "$REALDB" = 1 ]; then
  echo "== E9 Spider (simulated LLM)"; "$PY" -I experiments/run_realdb.py
  echo "== E10 BIRD (simulated LLM)"; "$PY" -I experiments/run_realdb.py --bench bird --seeds 5 --n 800
fi

if [ "$PAPER" = 1 ]; then
  echo "== paper"; (cd paper && pdflatex -interaction=nonstopmode main.tex && bibtex main && pdflatex -interaction=nonstopmode main.tex && pdflatex -interaction=nonstopmode main.tex)
  echo "== thesis"; (cd thesis && pdflatex -interaction=nonstopmode main.tex && bibtex main && pdflatex -interaction=nonstopmode main.tex && pdflatex -interaction=nonstopmode main.tex)
fi

if [ "$REAL" = 1 ]; then
  echo "== E8 real LLM on DriftBench (cap \$2.0)"; "$PY" experiments/run_real_llm.py --n 250 --seeds 0,1,2 --cap 2.0
  "$PY" experiments/make_real_table.py
  echo "== E11 real LLM on Spider (cap \$0.6)"
  "$PY" -I experiments/run_realdb_llm.py --dbs concert_singer,pets_1,poker_player,cre_Doc_Template_Mgt --n 60 --seeds 0,1 --cap 0.6
fi
echo "done"
