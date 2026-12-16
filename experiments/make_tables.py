"""Create LaTeX (booktabs) tables, paired-bootstrap statistics and a Markdown summary from results/raw/*.json.

  python experiments/make_tables.py             # -> paper/tables/*.tex, results/stats.json, results/results_summary.md
  python experiments/make_tables.py --quick     # reads results/raw_quick, writes results/quick_out/...
"""
from __future__ import annotations

import argparse
import json

import numpy as np

from common import EVENT_LABEL, MAIN_ORDER, group, load_exp, mean_ci, metric, resolve_dirs

N_BOOT = 10_000


def tex(s: str) -> str:
    return (str(s).replace("\\", r"\textbackslash{}").replace("&", r"\&").replace("%", r"\%")
            .replace("_", r"\_").replace("#", r"\#"))


def cell(runs, name, scale=1.0, digits=1, ci=True):
    m, h = mean_ci(metric(runs, name) * scale)
    if np.isnan(m):
        return "--", m
    s = f"{m:.{digits}f}"
    if ci and h > 0:
        s += f" $\\pm$ {h:.{digits}f}"
    return s, m


# column spec: (header, metric, scale, digits, better: 'max'|'min'|None)
MAIN_COLS = [
    ("EX (\\%)", "ex", 100, 1, "max"),
    ("Tokens/q", "tokens_per_q", 1, 1, "min"),
    ("SQL-LLM calls/q", "sql_llm_call_rate", 1, 2, "min"),
    ("Hit rate (\\%)", "hit_rate", 100, 1, None),
    ("Wrong reuse/q (\\%)", "wrong_reuse_per_q", 100, 2, "min"),
    ("Drift-window EX (\\%)", "drift_window_ex", 100, 1, "max"),
    ("Latency (s)", "latency_s", 1, 2, "min"),
]
DEGENERATE = {"wrong_reuse_per_q", "hit_rate"}  # trivial for NoMemory: do not bold it


def table(groups, order, cols, caption, label, rowlabel="System", fmt_row=None):
    """groups: name -> runs. Bold best per column."""
    best = {}
    for _, metric_name, scale, digits, better in cols:
        if better is None:
            continue
        vals = {n: np.nanmean(metric(groups[n], metric_name)) * scale for n in order if n in groups
                and not (metric_name in DEGENERATE and n == "NoMemory")}
        vals = {n: v for n, v in vals.items() if not np.isnan(v)}
        if vals:
            tgt = (max if better == "max" else min)(vals.values())
            best[metric_name] = {n for n, v in vals.items() if round(v, digits) == round(tgt, digits)}
    lines = [r"\begin{table*}[t]" if len(cols) > 5 else r"\begin{table}[t]", r"\centering", r"\small",
             f"\\caption{{{caption}}}", f"\\label{{{label}}}",
             r"\begin{tabular}{l" + "r" * len(cols) + "}", r"\toprule",
             rowlabel + " & " + " & ".join(c[0] for c in cols) + r" \\", r"\midrule"]
    for n in order:
        if n not in groups:
            continue
        cells = []
        for _, metric_name, scale, digits, better in cols:
            s, _ = cell(groups[n], metric_name, scale, digits)
            if n in best.get(metric_name, ()):
                s = f"\\textbf{{{s}}}"
            cells.append(s)
        lines.append((fmt_row(n) if fmt_row else tex(n)) + " & " + " & ".join(cells) + r" \\")
    lines += [r"\bottomrule", r"\end{tabular}", r"\end{table*}" if len(cols) > 5 else r"\end{table}"]
    return "\n".join(lines) + "\n"


def write(tab_dir, name, text):
    tab_dir.mkdir(parents=True, exist_ok=True)
    p = tab_dir / name
    width = r"\textwidth" if r"\begin{table*}" in text else r"\columnwidth"
    text = text.replace(r"\begin{tabular}", r"\resizebox{" + width + r"}{!}{%" + "\n" + r"\begin{tabular}")
    text = text.replace(r"\end{tabular}", r"\end{tabular}}")   # fit IEEE column width
    p.write_text(text, encoding="utf-8")
    print("wrote", p)


def seeds_note(meta, runs):
    ns = sorted({r["seed"] for r in runs})
    return f"mean $\\pm$ 95\\% CI over {len(ns)} seeds, {meta['n']} queries each"


def paired_bootstrap(e1, out_stats):
    """Paired bootstrap over seeds: Ours vs every other system on EX, wrong-reuse/q and tokens/q."""
    g = group(e1, lambda r: r["system"])
    if "Ours" not in g:
        return None
    rng = np.random.RandomState(0)
    stats = {}
    ours = {r["seed"]: r for r in g["Ours"]}
    for b in MAIN_ORDER:
        if b in ("Ours", "Ours+RT") or b not in g:
            continue
        base = {r["seed"]: r for r in g[b]}
        seeds = sorted(set(ours) & set(base))
        if len(seeds) < 2:
            continue
        S = len(seeds)
        idx = rng.randint(0, S, size=(N_BOOT, S))
        entry = {"n_seeds": S}
        for m in ("ex", "wrong_reuse_per_q", "tokens_per_q"):
            o = np.array([ours[s]["summary"][m] for s in seeds])
            x = np.array([base[s]["summary"][m] for s in seeds])
            d = o - x  # ours - baseline (for tokens: negative = savings)
            bs = d[idx].mean(axis=1)
            entry[m] = {"diff_mean": float(d.mean()), "lo": float(np.percentile(bs, 2.5)),
                        "hi": float(np.percentile(bs, 97.5)), "ours_mean": float(o.mean()), "base_mean": float(x.mean())}
            if m == "tokens_per_q":
                pct = (x - o)[idx].sum(axis=1) / x[idx].sum(axis=1) * 100  # % tokens saved, ratio of means
                entry["tokens_saved_pct"] = {"mean": float((x - o).sum() / x.sum() * 100),
                                             "lo": float(np.percentile(pct, 2.5)), "hi": float(np.percentile(pct, 97.5))}
        stats[b] = entry
    out_stats.parent.mkdir(parents=True, exist_ok=True)
    out_stats.write_text(json.dumps({"n_boot": N_BOOT, "seed": 0, "comparison": "Ours minus baseline, paired by seed",
                                     "results": stats}, indent=1))
    print("wrote", out_stats)
    return stats


def stats_table(stats):
    lines = [r"\begin{table}[t]", r"\centering", r"\small",
             r"\caption{Paired bootstrap (10{,}000 resamples over seeds) of the difference between our system and each "
             r"baseline: 95\% confidence intervals. $\Delta$EX and $\Delta$wrong-reuse are in percentage points "
             r"(ours $-$ baseline); tokens saved is relative to the baseline.}",
             r"\label{tab:stats}", r"\begin{tabular}{lccc}", r"\toprule",
             r"Baseline & $\Delta$EX (pp) & $\Delta$Wrong reuse/q (pp) & Tokens saved (\%) \\", r"\midrule"]
    for b, e in stats.items():
        f = lambda d, sc=100: f"{d['diff_mean'] * sc:+.2f} [{d['lo'] * sc:+.2f}, {d['hi'] * sc:+.2f}]"
        ts = e["tokens_saved_pct"]
        lines.append(f"{tex(b)} & {f(e['ex'])} & {f(e['wrong_reuse_per_q'])} & "
                     f"{ts['mean']:.1f} [{ts['lo']:.1f}, {ts['hi']:.1f}] \\\\")
    lines += [r"\bottomrule", r"\end{tabular}", r"\end{table}"]
    return "\n".join(lines) + "\n"


def drift_type_table(e1, meta):
    g = group(e1, lambda r: r["system"])
    events = [nm for _, nm in e1[0]["events"]]
    cols = [(EVENT_LABEL.get(nm, nm), f"win_ex_{nm}", 100, 1, "max") for nm in events]
    cap = (f"Execution accuracy (\\%) in the 50 queries following each drift event ({seeds_note(meta, e1)}). "
           "Add column and data growth are benign; unit change and value recode are silent; renames raise errors.")
    return table(g, [n for n in MAIN_ORDER if n in g], cols, cap, "tab:drift")


def sens_table(runs, key, key_label, caption, label, meta):
    g = group(runs, lambda r: (r["system"], r["param"][key]))
    cols = [("EX (\\%)", "ex", 100, 1, "max"), ("Tokens/q", "tokens_per_q", 1, 1, "min"),
            ("Wrong reuse/q (\\%)", "wrong_reuse_per_q", 100, 2, "min"), ("Hit rate (\\%)", "hit_rate", 100, 1, None)]
    order = sorted(g, key=lambda k: (k[0], k[1]))
    fm = lambda k: f"{tex(k[0])} & {k[1]:g}"
    lines = [r"\begin{table}[t]", r"\centering", r"\small", f"\\caption{{{caption} ({seeds_note(meta, runs)}).}}",
             f"\\label{{{label}}}", r"\begin{tabular}{ll" + "r" * len(cols) + "}", r"\toprule",
             "System & " + key_label + " & " + " & ".join(c[0] for c in cols) + r" \\", r"\midrule"]
    prev = None
    for k in order:
        if prev is not None and k[0] != prev:
            lines.append(r"\midrule")
        prev = k[0]
        cells = [cell(g[k], m, sc, dg)[0] for _, m, sc, dg, _ in cols]
        lines.append(f"{tex(k[0])} & {k[1]:g} & " + " & ".join(cells) + r" \\")
    lines += [r"\bottomrule", r"\end{tabular}", r"\end{table}"]
    return "\n".join(lines) + "\n"


def poll_table(e3, meta):
    g = group(e3, lambda r: r["param"]["poll"])
    cols = [("EX (\\%)", "ex", 100, 1, "max"), ("Tokens/q", "tokens_per_q", 1, 1, "min"),
            ("Drift-window wrong reuse (\\%)", "drift_window_wrong_reuse", 100, 2, "min"),
            ("Monitor passes", "monitor_passes", 1, 0, None), ("Overhead (ms/q)", "overhead_ms", 1, 2, "min")]
    lines = [r"\begin{table}[t]", r"\centering", r"\small",
             f"\\caption{{Effect of the schema-poll interval ({seeds_note(meta, e3)}).}}", r"\label{tab:poll}",
             r"\begin{tabular}{r" + "r" * len(cols) + "}", r"\toprule",
             "Poll interval & " + " & ".join(c[0] for c in cols) + r" \\", r"\midrule"]
    for p in sorted(g):
        lines.append(f"{p} & " + " & ".join(cell(g[p], m, sc, dg)[0] for _, m, sc, dg, _ in cols) + r" \\")
    lines += [r"\bottomrule", r"\end{tabular}", r"\end{table}"]
    return "\n".join(lines) + "\n"


def summary_md(out_dir, metas, e1, stats, e2, e5):
    L = ["# Results summary (auto-generated by experiments/make_tables.py)", ""]
    if e1:
        meta = metas["E1"]
        L += [f"## E1 main comparison (n={meta['n']} queries, seeds={meta['seeds']}, p_err={meta['p_err']}, "
              f"fb_rate={meta['fb_rate']})", "",
              "| System | EX % | Tokens/q | SQL-LLM calls/q | Hit % | Wrong reuse/q % | Drift-window EX % | Latency s |",
              "|---|---|---|---|---|---|---|---|"]
        g = group(e1, lambda r: r["system"])
        pm = lambda runs, m, sc=1, d=2: (lambda a: f"{a[0] * sc:.{d}f} ± {a[1] * sc:.{d}f}")(mean_ci(metric(runs, m)))
        for n in MAIN_ORDER:
            if n in g:
                L.append(f"| {n} | {pm(g[n], 'ex', 100, 1)} | {pm(g[n], 'tokens_per_q', 1, 1)} | "
                         f"{pm(g[n], 'sql_llm_call_rate')} | {pm(g[n], 'hit_rate', 100, 1)} | "
                         f"{pm(g[n], 'wrong_reuse_per_q', 100)} | {pm(g[n], 'drift_window_ex', 100, 1)} | "
                         f"{pm(g[n], 'latency_s')} |")
        L.append("")
    if stats:
        L += ["## Paired bootstrap, Ours vs baselines (95% CI)", ""]
        for b, e in stats.items():
            ts = e["tokens_saved_pct"]
            L.append(f"- vs **{b}**: ΔEX {e['ex']['diff_mean'] * 100:+.2f} pp [{e['ex']['lo'] * 100:+.2f}, "
                     f"{e['ex']['hi'] * 100:+.2f}]; Δwrong-reuse/q {e['wrong_reuse_per_q']['diff_mean'] * 100:+.2f} pp "
                     f"[{e['wrong_reuse_per_q']['lo'] * 100:+.2f}, {e['wrong_reuse_per_q']['hi'] * 100:+.2f}]; "
                     f"tokens saved {ts['mean']:.1f}% [{ts['lo']:.1f}, {ts['hi']:.1f}]")
        L.append("")
    if e2:
        g = group(e2, lambda r: r["system"])
        L += ["## E2 ablations", "", "| Variant | EX % | Tokens/q | Wrong reuse/q % |", "|---|---|---|---|"]
        for n, rs in g.items():
            a, b, c = mean_ci(metric(rs, "ex") * 100), mean_ci(metric(rs, "tokens_per_q")), mean_ci(
                metric(rs, "wrong_reuse_per_q") * 100)
            L.append(f"| {n} | {a[0]:.1f} ± {a[1]:.1f} | {b[0]:.1f} ± {b[1]:.1f} | {c[0]:.2f} ± {c[1]:.2f} |")
        L.append("")
    if e5:
        g = group(e5, lambda r: r["system"])
        L += ["## E5 no-drift control", "", "| System | EX % | Tokens/q | Hit % |", "|---|---|---|---|"]
        for n in MAIN_ORDER:
            if n in g:
                a, b, c = mean_ci(metric(g[n], "ex") * 100), mean_ci(metric(g[n], "tokens_per_q")), mean_ci(
                    metric(g[n], "hit_rate") * 100)
                L.append(f"| {n} | {a[0]:.1f} ± {a[1]:.1f} | {b[0]:.1f} ± {b[1]:.1f} | {c[0]:.1f} ± {c[1]:.1f} |")
        L.append("")
    p = out_dir / "results_summary.md"
    out_dir.mkdir(parents=True, exist_ok=True)
    p.write_text("\n".join(L), encoding="utf-8")
    print("wrote", p)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--quick", action="store_true")
    ap.add_argument("--raw-dir")
    ap.add_argument("--fig-dir")
    ap.add_argument("--tab-dir")
    a = ap.parse_args()
    raw, _, tab, out = resolve_dirs(a)
    metas, data = {}, {}
    for e in ("E1", "E2", "E3", "E4", "E5", "E6", "E7"):
        metas[e], data[e] = load_exp(raw, e)
        if not data[e]:
            print(f"{e}: no results in {raw} (skipping its tables)")

    if data["E1"]:
        g = group(data["E1"], lambda r: r["system"])
        cap = (f"Main comparison under schema drift ({seeds_note(metas['E1'], data['E1'])}). Bold: best per column "
               "(NoMemory excluded for hit rate / wrong reuse).")
        write(tab, "main.tex", table(g, MAIN_ORDER, MAIN_COLS, cap, "tab:main"))
        write(tab, "drift_types.tex", drift_type_table(data["E1"], metas["E1"]))
    if data["E2"]:
        g = group(data["E2"], lambda r: r["system"])
        cols = [c for c in MAIN_COLS if c[1] in ("ex", "tokens_per_q", "sql_llm_call_rate", "wrong_reuse_per_q",
                                                 "drift_window_ex")]
        write(tab, "ablation.tex", table(g, list(g), cols,
                                         f"Ablation of the proposed system ({seeds_note(metas['E2'], data['E2'])}).",
                                         "tab:ablation", rowlabel="Variant"))
    if data["E3"]:
        write(tab, "poll.tex", poll_table(data["E3"], metas["E3"]))
    if data["E4"]:
        write(tab, "thresholds.tex", sens_table(
            data["E4"] and [dict(r, param={"th": list(r["param"].values())[0]}) for r in data["E4"]], "th",
            "Threshold", "Similarity-threshold sweeps of the cache baselines", "tab:thresholds", metas["E4"]))
    if data["E5"]:
        g = group(data["E5"], lambda r: r["system"])
        cols = [("EX (\\%)", "ex", 100, 1, "max"), ("Tokens/q", "tokens_per_q", 1, 1, "min"),
                ("SQL-LLM calls/q", "sql_llm_call_rate", 1, 2, "min"), ("Hit rate (\\%)", "hit_rate", 100, 1, None)]
        write(tab, "nodrift.tex", table(g, MAIN_ORDER, cols,
                                        f"No-drift control ({seeds_note(metas['E5'], data['E5'])}).", "tab:nodrift"))
    if data["E6"]:
        write(tab, "sens_noise.tex", sens_table(data["E6"], "sigma", "$\\sigma$",
                                                "Sensitivity to simulated encoder noise", "tab:noise", metas["E6"]))
    if data["E7"]:
        write(tab, "sens_perr.tex", sens_table(data["E7"], "p_err", "LLM error rate",
                                               "Sensitivity to the simulated LLM error rate", "tab:perr", metas["E7"]))
    stats = paired_bootstrap(data["E1"], out / "stats.json") if data["E1"] else None
    if stats:
        write(tab, "stats.tex", stats_table(stats))
    summary_md(out, metas, data["E1"], stats, data["E2"], data["E5"])


if __name__ == "__main__":
    main()
