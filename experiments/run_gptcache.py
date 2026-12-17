"""E12: the real GPTCache library as a baseline (replaces the "GPTCache-style" re-implementation caveat).

Same setting as E1 (DriftBench, simulated LLM, p_err=0.05, fb_rate=0.2, n=2000, seeds 0-9). Systems:
  NoMemory, GPTCache-style (ours), GPTCache (real library) at similarity thresholds 0.7/0.8/0.9/0.95
  (0.8 = library default), Ours. GPTCache@0.8 and Ours are also run without drift, to separate wrong reuse
  caused by similarity confusion from wrong reuse caused by drift.

Usage:
  python experiments/run_gptcache.py --embed-only        # step 1: compute the GPTCache embeddings (~1 s each)
  python experiments/run_gptcache.py                      # step 2: run + write results/gptcache/REPORT.md
  python experiments/run_gptcache.py --seeds 0 1 --n 300  # quick check
"""
from __future__ import annotations

import argparse
import json
import time
from concurrent.futures import ProcessPoolExecutor

from common import ROOT, mean_ci

from driftmem.agent import AgentConfig
from driftmem.gptcache_real import EmbeddingStore, GPTCacheAgent, default_store_path
from driftmem.runner import run_system
from driftmem.systems import main_systems
from driftmem.workload import make_workload

OUT = ROOT / "results" / "gptcache"
THRESHOLDS = [0.7, 0.8, 0.9, 0.95]
P_ERR, FB_RATE = 0.05, 0.2

_STORE = None


def _store():
    global _STORE
    if _STORE is None:
        _STORE = EmbeddingStore(default_store_path())
    return _STORE


def jobs(seeds, n):
    ms = main_systems()
    out = []
    for s in seeds:
        out.append(("NoMemory", None, True, s))
        out.append(("GPTCache-style", None, True, s))
        for th in THRESHOLDS:
            out.append(("GPTCache (real)", th, True, s))
        out.append(("Ours", None, True, s))
        out.append(("GPTCache (real)", 0.8, False, s))
        out.append(("Ours", None, False, s))
    return out


def run_job(job_n):
    (system, th, drift, seed), n = job_n
    ms = main_systems()
    if system == "GPTCache (real)":
        cfg = AgentConfig(name=f"GPTCache (real) @{th}", cache="none")
        factory = lambda c: GPTCacheAgent(c, _store(), threshold=th)
    else:
        cfg, factory = ms[system], None
    t0 = time.time()
    _, summ, _ = run_system(cfg, seed, n, P_ERR, FB_RATE, drift=drift, agent_factory=factory)
    return {"system": system, "threshold": th, "drift": drift, "seed": seed, "n": n,
            "summary": summ, "wall_s": time.time() - t0}


def label(r):
    nm = r["system"] + (f" @{r['threshold']}" if r["threshold"] is not None else "")
    return nm + ("" if r["drift"] else " [no drift]")


def report(runs, seeds, n):
    groups = {}
    for r in runs:
        groups.setdefault(label(r), []).append(r)
    cols = [("EX %", "ex", 100), ("Tokens/q", "tokens_per_q", 1), ("SQL-LLM calls/q", "sql_llm_call_rate", 1),
            ("Hit %", "hit_rate", 100), ("Wrong reuse/q %", "wrong_reuse_per_q", 100),
            ("Drift-window EX %", "drift_window_ex", 100)]
    lines = [f"# E12: real GPTCache library vs our system (DriftBench, simulated LLM)", "",
             f"n={n} queries, seeds={list(seeds)}, p_err={P_ERR}, fb_rate={FB_RATE}. Mean ± 95% CI over seeds.",
             "GPTCache (real) = `gptcache` {} with its default pipeline: Onnx (paraphrase-albert) embeddings, "
             "sqlite+faiss store, SearchDistanceEvaluation; the number after @ is `similarity_threshold` "
             "(library default 0.8).".format(_gptcache_version()), "",
             "GPTCache L2-normalises embeddings, and SearchDistanceEvaluation(max_distance=4) accepts a hit when the "
             "squared L2 distance is <= 4(1-s), i.e. cosine similarity >= 2s-1: "
             "@0.7 -> cos >= 0.4, @0.8 -> cos >= 0.6, @0.9 -> cos >= 0.8, @0.95 -> cos >= 0.9.", "",
             "| System | " + " | ".join(c[0] for c in cols) + " |", "|---|" + "---|" * len(cols)]
    for k, rs in groups.items():
        cells = []
        for _, key, sc in cols:
            m, ci = mean_ci([r["summary"].get(key, float("nan")) * sc for r in rs])
            cells.append("—" if m != m else (f"{m:.1f} ± {ci:.1f}" if sc == 100 or key == "tokens_per_q" else f"{m:.2f} ± {ci:.2f}"))
        lines.append(f"| {k} | " + " | ".join(cells) + " |")
    return "\n".join(lines) + "\n"


def _gptcache_version():
    try:
        import gptcache
        return gptcache.__version__
    except Exception:
        return "?"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, nargs="+", default=list(range(10)))
    ap.add_argument("--n", type=int, default=2000)
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--embed-only", action="store_true")
    ap.add_argument("--report-only", action="store_true", help="rebuild REPORT.md from raw.json")
    a = ap.parse_args()
    if a.report_only:
        d = json.loads((OUT / "raw.json").read_text())
        (OUT / "REPORT.md").write_text(report(d["runs"], d["meta"]["seeds"], d["meta"]["n"]), encoding="utf-8")
        return

    texts = {q.text for s in a.seeds for q in make_workload(s, a.n)}
    store = EmbeddingStore(default_store_path())
    store.ensure(texts, workers=a.workers)
    if a.embed_only:
        return
    js = jobs(a.seeds, a.n)
    runs = []
    t0 = time.time()
    with ProcessPoolExecutor(a.workers) as ex:
        for i, r in enumerate(ex.map(run_job, [(j, a.n) for j in js]), 1):
            runs.append(r)
            print(f"[{i}/{len(js)}] {label(r)} seed={r['seed']} EX={r['summary']['ex']:.3f} "
                  f"wrong/q={r['summary']['wrong_reuse_per_q']:.3f} ({r['wall_s']:.0f}s, total {time.time() - t0:.0f}s)",
                  flush=True)
    OUT.mkdir(parents=True, exist_ok=True)
    tag = "" if (a.n == 2000 and a.seeds == list(range(10))) else "_quick"
    (OUT / f"raw{tag}.json").write_text(json.dumps({"meta": {"seeds": a.seeds, "n": a.n}, "runs": runs}))
    (OUT / f"REPORT{tag}.md").write_text(report(runs, a.seeds, a.n), encoding="utf-8")
    print(report(runs, a.seeds, a.n))


if __name__ == "__main__":
    main()
