"""Create the paper figures (PDF) from results/raw/*.json.

  python experiments/make_figures.py            # -> paper/figures/F1..F6.pdf
  python experiments/make_figures.py --quick    # reads results/raw_quick, writes results/quick_out/figures
"""
from __future__ import annotations

import argparse

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

from common import EVENT_LABEL, MAIN_ORDER, group, load_exp, mean_ci, metric, param_key, resolve_dirs  # noqa: E402

# Okabe-Ito colour-blind-safe palette
C = {"black": "#000000", "orange": "#E69F00", "sky": "#56B4E9", "green": "#009E73", "yellow": "#F0E442",
     "blue": "#0072B2", "verm": "#D55E00", "purple": "#CC79A7", "grey": "#7f7f7f"}
SYS_STYLE = {
    "NoMemory": (C["grey"], "-", "o"),
    "GPTCache-style": (C["orange"], "-", "s"),
    "StaticTemplate": (C["sky"], "-", "^"),
    "StaticTemplate+FB": (C["green"], "--", "v"),
    "FullFlush": (C["purple"], "-.", "D"),
    "Ours": (C["verm"], "-", "*"),
    "Ours+RT": (C["blue"], "-", "P"),
}
PLOT_SYSTEMS = ["NoMemory", "GPTCache-style", "StaticTemplate", "StaticTemplate+FB", "FullFlush", "Ours"]

plt.rcParams.update({
    "font.family": "serif", "font.size": 8, "axes.labelsize": 8, "axes.titlesize": 8, "legend.fontsize": 6.5,
    "xtick.labelsize": 7, "ytick.labelsize": 7, "axes.grid": True, "grid.alpha": 0.3, "grid.linewidth": 0.4,
    "lines.linewidth": 1.1, "figure.dpi": 150, "savefig.bbox": "tight", "pdf.fonttype": 42,
})
SINGLE, DOUBLE = 3.4, 7.0


def _stack(runs, key):
    return np.array([r["series"][key] for r in runs], dtype=float)


def _save(fig, fig_dir, name):
    fig_dir.mkdir(parents=True, exist_ok=True)
    p = fig_dir / f"{name}.pdf"
    fig.savefig(p)
    prev = fig_dir.parents[1] / "results" / "figures"   # PNG previews for README / slides
    prev.mkdir(parents=True, exist_ok=True)
    fig.savefig(prev / f"{name}.png", dpi=150)
    plt.close(fig)
    print("wrote", p)


def f1_rolling_accuracy(runs, fig_dir, window=50):
    g = group(runs, lambda r: r["system"])
    fig, ax = plt.subplots(figsize=(DOUBLE, 2.7))
    n = None
    for name in PLOT_SYSTEMS:
        if name not in g or "series" not in g[name][0]:
            continue
        acc = _stack(g[name], "correct").mean(axis=0)
        n = len(acc)
        roll = np.convolve(acc, np.ones(window) / window, mode="valid")
        col, ls, _ = SYS_STYLE[name]
        ax.plot(np.arange(window - 1, n), roll, color=col, ls=ls, label=name, lw=1.4 if name == "Ours" else 1.0)
    if n is None:
        plt.close(fig)
        return print("F1 skipped: no series data")
    for t, ev in runs[0]["events"]:
        ax.axvline(t, color="k", ls=":", lw=0.7)
        ax.text(t + n * 0.004, ax.get_ylim()[0] + 0.01, EVENT_LABEL.get(ev, ev), rotation=90, va="bottom",
                ha="left", fontsize=6, color="k")
    ax.set_xlabel("query index")
    ax.set_ylabel(f"execution accuracy ({window}-query window)")
    ax.legend(ncol=6, loc="upper center", bbox_to_anchor=(0.5, 1.2), frameon=False)
    _save(fig, fig_dir, "F1_rolling_accuracy")


def f2_cumulative_calls(runs, fig_dir):
    g = group(runs, lambda r: r["system"])
    fig, ax = plt.subplots(figsize=(SINGLE, 2.5))
    ok = False
    for name in PLOT_SYSTEMS:
        if name in g and "series" in g[name][0]:
            cum = np.cumsum(_stack(g[name], "sqlcall").mean(axis=0))
            col, ls, _ = SYS_STYLE[name]
            ax.plot(np.arange(len(cum)), cum, color=col, ls=ls, label=name, lw=1.4 if name == "Ours" else 1.0)
            ok = True
    if not ok:
        plt.close(fig)
        return print("F2 skipped: no series data")
    for t, _ in runs[0]["events"]:
        ax.axvline(t, color="k", ls=":", lw=0.5)
    ax.set_xlabel("query index")
    ax.set_ylabel("cumulative SQL-generation LLM calls")
    ax.legend(loc="upper left", frameon=False)
    _save(fig, fig_dir, "F2_cumulative_llm_calls")


def f3_pareto(e1, e4, fig_dir):
    fig, ax = plt.subplots(figsize=(SINGLE, 2.7))
    drew = False
    if e4:
        for sysname, key, mk in (("GPTCache-style", "raw_threshold", "s"), ("StaticTemplate", "tmpl_sim_threshold", "^")):
            g = group([r for r in e4 if r["system"] == sysname], lambda r: r["param"][key])
            if not g:
                continue
            pts = sorted((th, np.nanmean(metric(rs, "tokens_per_q")), np.nanmean(metric(rs, "ex")) * 100)
                         for th, rs in g.items())
            col = SYS_STYLE[sysname][0]
            ax.plot([p[1] for p in pts], [p[2] for p in pts], color=col, ls="-", marker=mk, ms=3, lw=0.8,
                    alpha=0.7, label=f"{sysname} (threshold sweep)")
            for th, x, y in pts:
                ax.annotate(f"{th:g}", (x, y), fontsize=5, xytext=(2, 2), textcoords="offset points", color=col)
            drew = True
    if e1:
        g = group(e1, lambda r: r["system"])
        for name in MAIN_ORDER:
            if name in g:
                col, _, mk = SYS_STYLE[name]
                x, y = np.nanmean(metric(g[name], "tokens_per_q")), np.nanmean(metric(g[name], "ex")) * 100
                big = name.startswith("Ours")
                ax.scatter([x], [y], color=col, marker=mk, s=45 if big else 22, zorder=5, edgecolor="k",
                           linewidth=0.4, label=name)
                drew = True
    if not drew:
        plt.close(fig)
        return print("F3 skipped: need E1 and/or E4")
    ax.set_xlabel("tokens per query (lower is better)")
    ax.set_ylabel("execution accuracy (%)")
    ax.legend(frameon=False, loc="lower right", fontsize=5.5)
    _save(fig, fig_dir, "F3_pareto_tokens_vs_accuracy")


def f4_poll(runs, fig_dir):
    if not runs:
        return print("F4 skipped: no E3 data")
    g = group(runs, lambda r: r["param"]["poll"])
    polls = sorted(g)
    wr = [mean_ci(metric(g[p], "drift_window_wrong_reuse") * 100) for p in polls]
    tk = [mean_ci(metric(g[p], "tokens_per_q")) for p in polls]
    fig, ax = plt.subplots(figsize=(SINGLE, 2.5))
    ax.errorbar(polls, [w[0] for w in wr], yerr=[w[1] for w in wr], color=C["verm"], marker="o", ms=3, capsize=2,
                label="wrong reuse in drift windows")
    ax.set_xscale("log")
    ax.set_xlabel("schema-poll interval (queries)")
    ax.set_ylabel("wrong-reuse rate in 50-query\nwindows after drift (%)", color=C["verm"])
    ax2 = ax.twinx()
    ax2.errorbar(polls, [t[0] for t in tk], yerr=[t[1] for t in tk], color=C["blue"], marker="s", ms=3, capsize=2,
                 ls="--", label="tokens per query")
    ax2.set_ylabel("tokens per query", color=C["blue"])
    ax2.grid(False)
    h1, l1 = ax.get_legend_handles_labels()
    h2, l2 = ax2.get_legend_handles_labels()
    ax.legend(h1 + h2, l1 + l2, frameon=False, loc="upper left")
    _save(fig, fig_dir, "F4_poll_interval")


def f5_ablation(runs, fig_dir):
    if not runs:
        return print("F5 skipped: no E2 data")
    g = group(runs, lambda r: r["system"])
    names = list(g)
    ex = [mean_ci(metric(g[k], "ex") * 100) for k in names]
    tk = [mean_ci(metric(g[k], "tokens_per_q")) for k in names]
    fig, axs = plt.subplots(1, 2, figsize=(DOUBLE, 2.6), sharey=True)
    y = np.arange(len(names))[::-1]
    cols = [C["verm"] if "core" in k else C["sky"] for k in names]
    axs[0].barh(y, [e[0] for e in ex], xerr=[e[1] for e in ex], color=cols, capsize=2, height=0.65)
    axs[0].set_xlabel("execution accuracy (%)")
    lo = min(e[0] - e[1] for e in ex)
    axs[0].set_xlim(max(0, lo - 3), 100)
    axs[1].barh(y, [t[0] for t in tk], xerr=[t[1] for t in tk], color=cols, capsize=2, height=0.65)
    axs[1].set_xlabel("tokens per query")
    axs[0].set_yticks(y)
    axs[0].set_yticklabels(names)
    _save(fig, fig_dir, "F5_ablation")


def f6_paths(runs, fig_dir):
    if not runs:
        return print("F6 skipped: no E1 data")
    g = group(runs, lambda r: r["system"])
    names = [n for n in MAIN_ORDER if n in g]
    parts = [("share_direct", "direct reuse", C["green"]), ("share_validate", "reuse + validation", C["sky"]),
             ("share_static", "static reuse", C["yellow"]), ("share_llm", "full LLM", C["grey"])]
    fig, ax = plt.subplots(figsize=(SINGLE, 2.5))
    y = np.arange(len(names))[::-1]
    left = np.zeros(len(names))
    for key, lab, col in parts:
        v = np.array([np.nanmean(metric(g[n], key)) * 100 for n in names])
        if v.sum() == 0:
            continue
        ax.barh(y, v, left=left, color=col, label=lab, height=0.65, edgecolor="k", linewidth=0.3)
        left += v
    ax.set_yticks(y)
    ax.set_yticklabels(names)
    ax.set_xlabel("share of queries (%)")
    ax.set_xlim(0, 100)
    ax.legend(ncol=2, frameon=False, loc="upper center", bbox_to_anchor=(0.4, 1.28), fontsize=6)
    _save(fig, fig_dir, "F6_execution_paths")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--quick", action="store_true")
    ap.add_argument("--raw-dir")
    ap.add_argument("--fig-dir")
    ap.add_argument("--tab-dir")
    a = ap.parse_args()
    raw, fig_dir, _, _ = resolve_dirs(a)
    _, e1 = load_exp(raw, "E1")
    _, e2 = load_exp(raw, "E2")
    _, e3 = load_exp(raw, "E3")
    _, e4 = load_exp(raw, "E4")
    if e1:
        f1_rolling_accuracy(e1, fig_dir)
        f2_cumulative_calls(e1, fig_dir)
        f6_paths(e1, fig_dir)
    else:
        print("F1/F2/F6 skipped: E1 results missing in", raw)
    f3_pareto(e1, e4, fig_dir)
    f4_poll(e3, fig_dir)
    f5_ablation(e2, fig_dir)


if __name__ == "__main__":
    main()
