"""Summarise the real-LLM runs (results/real/real_llm*.json, merged; seeds de-duplicated) into a LaTeX table and a Markdown note."""
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
T975 = {1: 12.706, 2: 4.303, 3: 3.182, 4: 2.776, 5: 2.571, 6: 2.447, 7: 2.365, 8: 2.306, 9: 2.262}   # t critical, df = n-1


def mean_ci(xs):
    n = len(xs)
    m = sum(xs) / n
    if n < 2:
        return m, float("nan")
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1))
    return m, T975.get(n - 1, 1.96) * sd / math.sqrt(n)


files = sorted(p for p in (ROOT / "results" / "real").glob("real_llm*.json") if "smoke" not in p.name)
d = {"runs": []}
metas, seen = [], set()
for f in files:                       # real_llm.json first (seeds 0-2), then any extra-seed files
    part = json.loads(f.read_text())
    metas.append(part["meta"])
    for r in part["runs"]:
        if (r["system"], r["seed"]) not in seen:
            seen.add((r["system"], r["seed"]))
            d["runs"].append(r)
meta = dict(metas[0])
meta["seeds"] = sorted({r["seed"] for r in d["runs"]})
meta["spend_usd_est"] = round(sum(m["spend_usd_est"] for m in metas), 4)
by = {}
for r in d["runs"]:
    by.setdefault(r["system"], []).append(r["summary"])
order = ["NoMemory", "StaticTemplate+FB", "FullFlush", "Ours"]
cols = [("EX (\\%)", "ex", 100, 1), ("Tokens/q", "tokens_per_q", 1, 0), ("SQL-LLM calls/q", "sql_llm_call_rate", 1, 2),
        ("Wrong reuse/q (\\%)", "wrong_reuse_per_q", 100, 1), ("Latency (s/q)", "latency_s", 1, 2)]
lines = [r"\begin{table}[t]", r"\centering", r"\small",
         r"\caption{Real-LLM evaluation (" + meta["model"] + f", {meta['n']} queries $\\times$ {len(meta['seeds'])} seeds; mean $\\pm$ 95\\% CI). "
         r"Only SQL generation is sent to the model; latency is wall-clock time per call (cached calls replay the original latency).}",
         r"\label{tab:real}", r"\resizebox{\columnwidth}{!}{%", r"\begin{tabular}{l" + "r" * len(cols) + "}", r"\toprule",
         "System & " + " & ".join(c[0] for c in cols) + r" \\", r"\midrule"]
md = [f"# Real-LLM results ({meta['model']}, n={meta['n']}, seeds={meta['seeds']}, est. spend ${meta['spend_usd_est']})", "",
      "| System | " + " | ".join(c[0].replace("\\%", "%") for c in cols) + " |", "|---|" + "---|" * len(cols)]
stats = {}
for s in order:
    row, mrow = [], []
    for _, k, f, dec in cols:
        m, ci = mean_ci([x[k] * f for x in by[s]])
        stats[(s, k)] = m
        cell = f"{m:.{dec}f}" + ("" if math.isnan(ci) else f" $\\pm$ {ci:.{dec}f}")
        row.append(cell)
        mrow.append(cell.replace("$\\pm$", "±"))
    lines.append(s + " & " + " & ".join(row) + r" \\")
    md.append(f"| {s} | " + " | ".join(mrow) + " |")
lines += [r"\bottomrule", r"\end{tabular}}", r"\end{table}"]
(ROOT / "paper" / "tables" / "real_llm.tex").write_text("\n".join(lines), encoding="utf-8")
nm = stats[("NoMemory", "tokens_per_q")]
md += ["", "Tokens saved vs NoMemory: " + ", ".join(
    f"{s}: {100 * (1 - stats[(s, 'tokens_per_q')] / nm):.1f}%" for s in order[1:]),
    "Latency reduction vs NoMemory: " + ", ".join(
    f"{s}: {100 * (1 - stats[(s, 'latency_s')] / stats[('NoMemory', 'latency_s')]):.1f}%" for s in order[1:])]
(ROOT / "results" / "real" / "real_summary.md").write_text("\n".join(md), encoding="utf-8")
print("\n".join(md))
