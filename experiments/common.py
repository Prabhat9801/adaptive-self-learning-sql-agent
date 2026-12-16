"""Shared helpers for the experiment scripts (paths, result loading, statistics)."""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

RAW = ROOT / "results" / "raw"
RAW_QUICK = ROOT / "results" / "raw_quick"
QUICK_OUT = ROOT / "results" / "quick_out"
FIG_DIR = ROOT / "paper" / "figures"
TAB_DIR = ROOT / "paper" / "tables"

# experiment id -> result file stem
EXP_FILES = {
    "E1": "E1_main",
    "E2": "E2_ablation",
    "E3": "E3_poll",
    "E4": "E4_threshold",
    "E5": "E5_nodrift",
    "E6": "E6_noise",
    "E7": "E7_perr",
}

MAIN_ORDER = ["NoMemory", "GPTCache-style", "StaticTemplate", "StaticTemplate+FB", "FullFlush", "Ours", "Ours+RT"]
EVENT_LABEL = {
    "add_column": "add column",
    "unit_change": "unit change",
    "rename_column": "rename column",
    "value_recode": "value recode",
    "data_growth": "data growth",
    "rename_table": "rename table",
}

_T95 = [12.706, 4.303, 3.182, 2.776, 2.571, 2.447, 2.365, 2.306, 2.262, 2.228, 2.201, 2.179, 2.160, 2.145,
        2.131, 2.120, 2.110, 2.101, 2.093, 2.086, 2.080, 2.074, 2.069, 2.064, 2.060, 2.056, 2.052, 2.048,
        2.045, 2.042]


def tcrit(n: int) -> float:
    """Two-sided 95% Student-t critical value for n samples (df = n-1)."""
    df = n - 1
    if df < 1:
        return float("nan")
    return _T95[df - 1] if df <= 30 else 1.96


def mean_ci(x):
    x = np.asarray(x, dtype=float)
    x = x[~np.isnan(x)]
    if len(x) == 0:
        return float("nan"), float("nan")
    if len(x) == 1:
        return float(x[0]), 0.0
    return float(x.mean()), float(tcrit(len(x)) * x.std(ddof=1) / math.sqrt(len(x)))


def load_exp(raw_dir: Path, exp: str):
    """Returns (meta, runs) for experiment id like 'E1', or (None, []) when the file is missing."""
    p = Path(raw_dir) / f"{EXP_FILES[exp]}.json"
    if not p.exists():
        return None, []
    d = json.loads(p.read_text())
    return d["meta"], d["runs"]


def param_key(param) -> str:
    return json.dumps(param, sort_keys=True)


def group(runs, keyfn):
    """Group runs by keyfn(run); each group sorted by seed. Preserves first-seen key order."""
    out = {}
    for r in runs:
        out.setdefault(keyfn(r), []).append(r)
    for k in out:
        out[k].sort(key=lambda r: r["seed"])
    return out


def metric(runs, name):
    return np.array([r["summary"].get(name, float("nan")) for r in runs], dtype=float)


def resolve_dirs(args):
    """Return (raw_dir, fig_dir, tab_dir, out_dir) honoring --quick and explicit overrides."""
    raw = Path(args.raw_dir) if getattr(args, "raw_dir", None) else (RAW_QUICK if args.quick else RAW)
    base = QUICK_OUT if args.quick else None
    fig = Path(args.fig_dir) if getattr(args, "fig_dir", None) else (base / "figures" if base else FIG_DIR)
    tab = Path(args.tab_dir) if getattr(args, "tab_dir", None) else (base / "tables" if base else TAB_DIR)
    out = base if base else ROOT / "results"
    return raw, fig, tab, out
