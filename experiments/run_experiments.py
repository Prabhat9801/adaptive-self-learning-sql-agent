"""Run the paper's experiments and store results under results/raw/<exp>.json (resumable).

Examples
  python experiments/run_experiments.py --list
  python experiments/run_experiments.py --exp E1 E2            # full runs (n=2000, default seeds)
  python experiments/run_experiments.py --quick                # smoke test -> results/raw_quick
  python experiments/run_experiments.py --exp E1 --n 150 --seeds 0 --raw-dir results/raw_tmp
"""
from __future__ import annotations

import argparse
import json
import os
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import replace

from common import EXP_FILES, RAW, RAW_QUICK, param_key  # noqa: E402  (also puts src/ on sys.path)

DEFAULT_SEEDS = {"E1": range(10), "E2": range(10), "E3": range(5), "E4": range(5), "E5": range(5),
                 "E6": range(5), "E7": range(5)}
DESCRIPTION = {
    "E1": "main comparison under the default drift schedule",
    "E2": "ablations of the proposed system",
    "E3": "schema-poll interval sweep (detection latency)",
    "E4": "similarity-threshold sweeps of the cache baselines (Pareto)",
    "E5": "no-drift control",
    "E6": "encoder-noise sensitivity",
    "E7": "LLM error-rate sensitivity",
}


def build_jobs(exp: str, seeds, n: int, p_err_default: float):
    from driftmem.systems import ablations, main_systems, ours

    jobs = []

    def add(system, param, cfg, seed, p_err=p_err_default, drift=True, series=False):
        jobs.append(dict(exp=exp, system=system, param=param, seed=seed, cfg=cfg, n=n, p_err=p_err,
                         drift=drift, series=series))

    for seed in seeds:
        if exp == "E1":
            for name, cfg in main_systems().items():
                add(name, None, cfg, seed, series=True)
        elif exp == "E2":
            for name, cfg in ablations().items():
                add(name, None, cfg, seed)
        elif exp == "E3":
            for p in [1, 5, 10, 25, 50, 100, 250]:
                add("Ours", {"poll": p}, ours(poll=p), seed)
        elif exp == "E4":
            ms = main_systems()
            for th in [0.70, 0.75, 0.80, 0.85, 0.90, 0.95]:
                add("GPTCache-style", {"raw_threshold": th}, replace(ms["GPTCache-style"], raw_threshold=th), seed)
            for th in [0.6, 0.7, 0.8, 0.9]:
                add("StaticTemplate", {"tmpl_sim_threshold": th},
                    replace(ms["StaticTemplate"], tmpl_sim_threshold=th), seed)
        elif exp == "E5":
            for name, cfg in main_systems().items():
                add(name, None, cfg, seed, drift=False)
        elif exp == "E6":
            ms = main_systems()
            for s in [0.0, 0.15, 0.30, 0.45]:
                add("Ours", {"sigma": s}, ours(sigma=s), seed)
                add("StaticTemplate+FB", {"sigma": s}, replace(ms["StaticTemplate+FB"], sigma=s), seed)
        elif exp == "E7":
            ms = main_systems()
            for pe in [0.0, 0.05, 0.10]:
                add("NoMemory", {"p_err": pe}, ms["NoMemory"], seed, p_err=pe)
                add("StaticTemplate+FB", {"p_err": pe}, ms["StaticTemplate+FB"], seed, p_err=pe)
                add("Ours", {"p_err": pe}, ours(), seed, p_err=pe)
        else:
            raise ValueError(exp)
    return jobs


def job_key(j) -> str:
    return "|".join([j["system"], param_key(j["param"]), str(j["seed"]), str(j["p_err"]), str(j["drift"])])


def run_job(job_and_fb):
    """Worker (top-level so it is picklable under Windows spawn)."""
    job, fb_rate = job_and_fb
    from driftmem.runner import run_system

    t0 = time.time()
    rows, summ, extra = run_system(job["cfg"], job["seed"], n=job["n"], p_err=job["p_err"], fb_rate=fb_rate,
                                   drift=job["drift"])
    res = dict(key=job_key(job), system=job["system"], param=job["param"], seed=job["seed"],
               p_err=job["p_err"], drift=job["drift"], summary=summ, events=extra["events"],
               inv_log=extra["inv_log"], mem_log=extra["mem_log"], mem_size=extra["mem_size"],
               monitor_passes=extra["monitor_passes"], runtime_s=round(time.time() - t0, 2))
    if job["series"]:  # compact per-query series for time-series figures
        res["series"] = {
            "correct": [int(r["correct"]) for r in rows],
            "reused": [int(r["reused"]) for r in rows],
            "llm_calls": [r["llm_calls"] for r in rows],
            "sqlcall": [1 if r["sql_in"] else 0 for r in rows],
            "tokens": [r["sql_in"] + r["sql_out"] + r["resp_in"] + r["resp_out"] for r in rows],
        }
    return res


def _write(path, meta, runs):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps({"meta": meta, "runs": runs}, separators=(",", ":")))
    os.replace(tmp, path)


def run_experiment(exp, seeds, n, p_err, fb_rate, raw_dir, workers, force, quick):
    raw_dir.mkdir(parents=True, exist_ok=True)
    path = raw_dir / f"{EXP_FILES[exp]}.json"
    meta = dict(exp=exp, description=DESCRIPTION[exp], n=n, seeds=list(seeds), p_err=p_err, fb_rate=fb_rate,
                quick=quick, created=time.strftime("%Y-%m-%d %H:%M:%S"))
    runs = []
    if path.exists() and not force:
        old = json.loads(path.read_text())
        om = old["meta"]
        if (om["n"], om["fb_rate"], om["p_err"]) == (n, fb_rate, p_err):
            runs = old["runs"]
            meta["created"] = om.get("created", meta["created"])
        else:
            print(f"[{exp}] existing file has different n/fb_rate/p_err; starting fresh (use --force to silence)")
    done = {r["key"] for r in runs}
    jobs = [j for j in build_jobs(exp, seeds, n, p_err) if job_key(j) not in done]
    print(f"[{exp}] {DESCRIPTION[exp]}: {len(jobs)} jobs to run ({len(done)} already done) -> {path}")
    if not jobs:
        return
    t0 = time.time()
    if workers <= 1:
        results = (run_job((j, fb_rate)) for j in jobs)
        for i, res in enumerate(results, 1):
            runs.append(res)
            _write(path, meta, runs)
            print(f"  [{exp}] {i}/{len(jobs)} {res['system']} {res['param']} seed={res['seed']} "
                  f"EX={res['summary']['ex']:.3f} ({res['runtime_s']}s)", flush=True)
    else:
        with ProcessPoolExecutor(max_workers=workers) as ex:
            futs = [ex.submit(run_job, (j, fb_rate)) for j in jobs]
            for i, f in enumerate(as_completed(futs), 1):
                res = f.result()
                runs.append(res)
                _write(path, meta, runs)
                print(f"  [{exp}] {i}/{len(jobs)} {res['system']} {res['param']} seed={res['seed']} "
                      f"EX={res['summary']['ex']:.3f} ({res['runtime_s']}s)", flush=True)
    print(f"[{exp}] done in {time.time() - t0:.0f}s")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--exp", nargs="+", choices=list(EXP_FILES) + ["all"], default=["all"])
    ap.add_argument("--list", action="store_true", help="list experiments and exit")
    ap.add_argument("--quick", action="store_true", help="smoke test: n=300, 2 seeds, results/raw_quick")
    ap.add_argument("--n", type=int, default=None, help="queries per run (default 2000; 300 with --quick)")
    ap.add_argument("--seeds", type=str, default=None, help="comma-separated seeds overriding the defaults")
    ap.add_argument("--p-err", type=float, default=0.05, help="simulated-LLM error rate (E7 overrides)")
    ap.add_argument("--fb-rate", type=float, default=0.2, help="probability the user rates an answer")
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--raw-dir", type=str, default=None)
    ap.add_argument("--force", action="store_true", help="discard existing results of the selected experiments")
    a = ap.parse_args()
    if a.list:
        for k, v in DESCRIPTION.items():
            print(f"{k}: {v}  (default seeds {list(DEFAULT_SEEDS[k])[0]}..{list(DEFAULT_SEEDS[k])[-1]})")
        return
    from pathlib import Path

    raw_dir = Path(a.raw_dir) if a.raw_dir else (RAW_QUICK if a.quick else RAW)
    n = a.n if a.n else (300 if a.quick else 2000)
    exps = list(EXP_FILES) if "all" in a.exp else a.exp
    for exp in exps:
        if a.seeds:
            seeds = [int(s) for s in a.seeds.split(",")]
        elif a.quick:
            seeds = list(DEFAULT_SEEDS[exp])[:2]
        else:
            seeds = list(DEFAULT_SEEDS[exp])
        run_experiment(exp, seeds, n, a.p_err, a.fb_rate, raw_dir, a.workers, a.force, a.quick)


if __name__ == "__main__":
    main()
