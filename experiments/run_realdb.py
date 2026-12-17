"""E9: drift experiment on real Spider dev databases (simulated noisy-oracle LLM, no API calls).

Usage:  ./.venv/Scripts/python.exe -I experiments/run_realdb.py [--seeds 5] [--n 800] [--smoke]
Needs data/realdb_raw/ex/spider_data (see results/realdb/REPORT.md for how it was obtained).
Writes results/realdb/raw.json and results/realdb/REPORT_TABLES.md.

E10 (same pipeline on BIRD dev databases, simulated LLM, no API calls):
    ./.venv/Scripts/python.exe -I experiments/run_realdb.py --bench bird [--seeds 5] [--n 800]
Needs data/bird_raw/ex/dev_20240627 (dev.json + dev_databases/, extracted from the official dev.zip,
see results/realdb/REPORT_BIRD.md). Writes results/realdb/raw_bird.json and REPORT_TABLES_bird.md.
"""
from __future__ import annotations

import argparse
import json
import math
import random
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from driftmem.realdb import load_bird_dev, load_spec, run_real_system  # noqa: E402
from driftmem.systems import main_systems  # noqa: E402

DATA = ROOT / "data" / "realdb_raw" / "ex" / "spider_data"
OUT = ROOT / "results" / "realdb"
BIRD_DATA = ROOT / "data" / "bird_raw" / "ex" / "dev_20240627"
BIRD_DBS = ["superhero", "student_club", "toxicology", "formula_1"]
DBS = ["concert_singer", "cre_Doc_Template_Mgt", "pets_1", "poker_player", "world_1"]
SYSTEMS = ["NoMemory", "GPTCache-style", "StaticTemplate", "StaticTemplate+FB", "FullFlush", "Ours"]
METRICS = ["ex", "tokens_per_q", "wrong_reuse_rate", "wrong_reuse_per_q", "hit_rate", "drift_window_ex",
           "drift_window_wrong_reuse", "latency_s", "llm_calls_per_q", "invalidations", "false_invalidations",
           "overhead_ms"]
T975 = {1: 12.706, 2: 4.303, 3: 3.182, 4: 2.776, 5: 2.571, 9: 2.262}


def mean_ci(xs):
    xs = [x for x in xs if x == x]
    n = len(xs)
    if n == 0:
        return float("nan"), float("nan")
    m = sum(xs) / n
    if n < 2:
        return m, float("nan")
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1))
    return m, T975.get(n - 1, 1.96) * sd / math.sqrt(n)


def bootstrap_diff(a, b, iters=10000, seed=0):
    """Paired bootstrap of mean(a-b) over matched units; returns (mean, lo, hi)."""
    d = [x - y for x, y in zip(a, b)]
    rng = random.Random(seed)
    ms = sorted(sum(rng.choice(d) for _ in d) / len(d) for _ in range(iters))
    return sum(d) / len(d), ms[int(0.025 * iters)], ms[int(0.975 * iters)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, default=5)
    ap.add_argument("--n", type=int, default=800)
    ap.add_argument("--p-err", type=float, default=0.05)
    ap.add_argument("--smoke", action="store_true", help="1 database, 1 seed, 300 queries")
    ap.add_argument("--bench", choices=["spider", "bird"], default="spider")
    a = ap.parse_args()
    bird = a.bench == "bird"
    data = BIRD_DATA if bird else DATA
    dev = load_bird_dev(data / "dev.json") if bird else json.load(open(data / "dev.json", encoding="utf8"))
    all_dbs = BIRD_DBS if bird else DBS
    dbs = all_dbs[:1] if a.smoke else all_dbs
    seeds = range(1 if a.smoke else a.seeds)
    n = 300 if a.smoke else a.n
    systems = {k: v for k, v in main_systems().items() if k in SYSTEMS}
    specs = {}
    for db in dbs:
        sp = load_spec(db, data, dev, db_subdir="dev_databases" if bird else "database")
        specs[db] = sp
        print(db, sp.info["skeletons"], "skeletons", flush=True)
    results, t0 = [], time.time()
    for db in dbs:
        for seed in seeds:
            for name, cfg in systems.items():
                _, summ, extra = run_real_system(cfg, specs[db], seed, n, a.p_err)
                results.append({"db": db, "seed": seed, "system": name, **{k: summ.get(k) for k in METRICS},
                                "path_direct": summ.get("share_direct"), "path_validate": summ.get("share_validate"),
                                "path_static": summ.get("share_static"), "path_llm": summ.get("share_llm")})
            print(f"{db} seed {seed} done ({time.time() - t0:.0f}s)", flush=True)
    OUT.mkdir(parents=True, exist_ok=True)
    suffix = ("_bird" if bird else "") + ("_smoke" if a.smoke else "")
    meta = {"bench": a.bench, "n": n, "seeds": list(seeds), "p_err": a.p_err, "dbs": {d: specs[d].info for d in dbs}}
    (OUT / f"raw{suffix}.json").write_text(json.dumps({"meta": meta, "results": results}, indent=1, default=str))
    write_report(results, meta, suffix)


def write_report(results, meta, suffix=""):
    seeds, dbs = meta["seeds"], list(meta["dbs"])
    # unit = (db, seed); average systems' metrics per seed over dbs for the pooled mean +- CI over seeds
    def pooled(sys_, metric):
        per_seed = []
        for s in seeds:
            vals = [r[metric] for r in results if r["system"] == sys_ and r["seed"] == s and r[metric] is not None]
            per_seed.append(sum(vals) / len(vals) if vals else float("nan"))
        return mean_ci(per_seed)

    def units(sys_, metric):
        return [r[metric] for r in sorted((r for r in results if r["system"] == sys_), key=lambda r: (r["db"], r["seed"]))]

    bench = "BIRD" if meta.get("bench") == "bird" else "Spider"
    L = [f"# {'E10' if bench == 'BIRD' else 'E9'}: Drift experiment on real {bench} databases (simulated noisy-oracle LLM)", "",
         f"Generated by `experiments/run_realdb.py`. {len(dbs)} {bench} dev databases x {len(seeds)} seeds x {meta['n']} queries, "
         f"oracle error rate p_err={meta['p_err']}. Values are mean +- 95% CI over seeds (each seed = mean over the {len(dbs)} databases).", ""]
    L += ["## Pooled results", "", "| System | EX (%) | Tokens/q | Wrong-reuse (% of reused) | Hit rate (%) | Drift-window EX (%) | Drift-window wrong reuse (%) | Latency (s/q, modelled) |",
          "|---|---|---|---|---|---|---|---|"]
    for sname in SYSTEMS:
        row = [sname]
        for m, sc, fmt in (("ex", 100, "{:.1f} ± {:.1f}"), ("tokens_per_q", 1, "{:.0f} ± {:.0f}"),
                           ("wrong_reuse_rate", 100, "{:.1f} ± {:.1f}"), ("hit_rate", 100, "{:.1f} ± {:.1f}"),
                           ("drift_window_ex", 100, "{:.1f} ± {:.1f}"), ("drift_window_wrong_reuse", 100, "{:.1f} ± {:.1f}"),
                           ("latency_s", 1, "{:.2f} ± {:.2f}")):
            mu, ci = pooled(sname, m)
            row.append(fmt.format(mu * sc, ci * sc))
        L.append("| " + " | ".join(row) + " |")
    L += ["", "## Per database (mean over seeds)", "", "| Database | System | EX (%) | Tokens/q | Wrong-reuse (%) | Hit rate (%) |", "|---|---|---|---|---|---|"]
    for db in dbs:
        for sname in SYSTEMS:
            rs = [r for r in results if r["db"] == db and r["system"] == sname]
            f = lambda m, sc=1.0: sum(r[m] for r in rs) / len(rs) * sc
            L.append(f"| {db} | {sname} | {f('ex', 100):.1f} | {f('tokens_per_q'):.0f} | {f('wrong_reuse_rate', 100):.1f} | {f('hit_rate', 100):.1f} |")
    L += ["", "## Paired comparison of Ours against the baselines (units = database x seed)", "",
          "| Baseline | dEX (pp) [95% bootstrap CI] | Token change (%) [95% CI] | dWrong-reuse (pp) [95% CI] |", "|---|---|---|---|"]
    ours = {"ex": units("Ours", "ex"), "tok": units("Ours", "tokens_per_q"), "wr": units("Ours", "wrong_reuse_rate")}
    for b in SYSTEMS[:-1]:
        bx, bt, bw = units(b, "ex"), units(b, "tokens_per_q"), units(b, "wrong_reuse_rate")
        d1 = bootstrap_diff([x * 100 for x in ours["ex"]], [x * 100 for x in bx])
        rel = [(o - t_) / t_ * 100 for o, t_ in zip(ours["tok"], bt)]
        d2 = bootstrap_diff(rel, [0.0] * len(rel))
        d3 = bootstrap_diff([x * 100 for x in ours["wr"]], [x * 100 for x in bw])
        L.append(f"| {b} | {d1[0]:+.2f} [{d1[1]:+.2f}, {d1[2]:+.2f}] | {d2[0]:+.1f} [{d2[1]:+.1f}, {d2[2]:+.1f}] | {d3[0]:+.2f} [{d3[1]:+.2f}, {d3[2]:+.2f}] |")
    L += ["", "## Workload / benchmark statistics per database", "",
          "| Database | Tables | Skeletons | With paraphrases | Dev questions | Kept | Dropped: unsupported SQL | Dropped: literal not in question | Dropped: empty gold |", "|---|---|---|---|---|---|---|---|---|"]
    for db in dbs:
        i = meta["dbs"][db]
        L.append(f"| {db} | {i['tables']} | {i['skeletons']} | {i['paraphrased_skeletons']} | {i.get('dev_questions')} | {i.get('kept_questions')} | "
                 f"{i.get('unsupported_sql', 0)} | {i.get('literal_not_in_question', 0)} | {i.get('gold_empty', 0)} |")
    L += ["", "## Drift events (chosen automatically from workload usage)", ""]
    for db in dbs:
        L.append(f"- **{db}**: {meta['dbs'][db]['drift_targets']}")
    (OUT / f"REPORT_TABLES{suffix}.md").write_text("\n".join(L), encoding="utf-8")
    print("\n".join(L[:20]))


if __name__ == "__main__":
    main()
