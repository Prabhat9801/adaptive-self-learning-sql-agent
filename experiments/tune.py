"""Hyper-parameter tuning of the proposed system on VALIDATION seeds (disjoint from the test seeds 0..9).

Grid: theta_hi x theta_lo x poll. Selection rule: among configurations whose mean EX is within 0.005 of the
best mean EX, choose the one with the lowest mean tokens per query. Writes results/hparams.json (read by
driftmem.systems.ours) and results/tuning.json (full grid).

  python experiments/tune.py                      # full grid, seeds 100..102, n=2000
  python experiments/tune.py --n 150 --seeds 100 --grid-limit 3 --quick   # smoke test (writes results/quick_out)
"""
from __future__ import annotations

import argparse
import itertools
import json
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

import numpy as np

from common import QUICK_OUT, ROOT  # noqa: E402

TH_HI = [0.70, 0.80, 0.90]
TH_LO = [0.45, 0.55, 0.65]
POLL = [5, 10, 25]
EX_TOL = 0.005


def work(args):
    hi, lo, poll, seed, n, p_err, fb_rate = args
    from driftmem.runner import run_system
    from driftmem.systems import ours

    _, s, _ = run_system(ours(theta_hi=hi, theta_lo=lo, poll=poll), seed, n=n, p_err=p_err, fb_rate=fb_rate)
    return dict(theta_hi=hi, theta_lo=lo, poll=poll, seed=seed, ex=s["ex"], tokens_per_q=s["tokens_per_q"],
                wrong_reuse_per_q=s["wrong_reuse_per_q"], drift_window_ex=s["drift_window_ex"],
                hit_rate=s["hit_rate"])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--seeds", type=str, default="100,101,102")
    ap.add_argument("--n", type=int, default=2000)
    ap.add_argument("--p-err", type=float, default=0.05)
    ap.add_argument("--fb-rate", type=float, default=0.2)
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--grid-limit", type=int, default=None, help="only evaluate the first k grid points (smoke test)")
    ap.add_argument("--quick", action="store_true", help="write outputs to results/quick_out instead of results/")
    a = ap.parse_args()
    seeds = [int(s) for s in a.seeds.split(",")]
    assert not set(seeds) & set(range(10)), "tuning seeds must be disjoint from test seeds 0..9"
    grid = [(hi, lo, p) for hi, lo, p in itertools.product(TH_HI, TH_LO, POLL) if lo < hi]
    if a.grid_limit:
        grid = grid[: a.grid_limit]
    jobs = [(hi, lo, p, s, a.n, a.p_err, a.fb_rate) for hi, lo, p in grid for s in seeds]
    print(f"tuning: {len(grid)} configs x {len(seeds)} seeds = {len(jobs)} runs (n={a.n})")
    t0, res = time.time(), []
    with ProcessPoolExecutor(max_workers=a.workers) as ex:
        for i, f in enumerate(as_completed([ex.submit(work, j) for j in jobs]), 1):
            r = f.result()
            res.append(r)
            print(f"  {i}/{len(jobs)} hi={r['theta_hi']} lo={r['theta_lo']} poll={r['poll']} seed={r['seed']} "
                  f"EX={r['ex']:.3f} tok={r['tokens_per_q']:.1f}", flush=True)
    rows = []
    for hi, lo, p in grid:
        sel = [r for r in res if (r["theta_hi"], r["theta_lo"], r["poll"]) == (hi, lo, p)]
        rows.append(dict(theta_hi=hi, theta_lo=lo, poll=p, n_seeds=len(sel),
                         **{k: float(np.mean([r[k] for r in sel])) for k in
                            ("ex", "tokens_per_q", "wrong_reuse_per_q", "drift_window_ex", "hit_rate")}))
    best_ex = max(r["ex"] for r in rows)
    ok = [r for r in rows if r["ex"] >= best_ex - EX_TOL]
    chosen = min(ok, key=lambda r: r["tokens_per_q"])
    out_dir = QUICK_OUT if a.quick else ROOT / "results"
    out_dir.mkdir(parents=True, exist_ok=True)
    selected = {k: chosen[k] for k in ("theta_hi", "theta_lo", "poll")}
    (out_dir / "hparams.json").write_text(json.dumps({"ours": selected}, indent=2))
    (out_dir / "tuning.json").write_text(json.dumps(dict(
        meta=dict(seeds=seeds, n=a.n, p_err=a.p_err, fb_rate=a.fb_rate, ex_tolerance=EX_TOL,
                  rule="lowest tokens_per_q among configs with mean EX >= best mean EX - tolerance",
                  created=time.strftime("%Y-%m-%d %H:%M:%S")),
        grid=rows, per_run=res, best_ex=best_ex, selected=selected), indent=1))
    print(f"selected {selected} (EX={chosen['ex']:.4f}, tokens={chosen['tokens_per_q']:.1f}); "
          f"wrote {out_dir / 'hparams.json'} in {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()
