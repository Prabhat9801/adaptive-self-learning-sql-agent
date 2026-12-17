"""Real-LLM evaluation (Anthropic API) on DriftBench with a hard spend cap.

Usage (key from the environment only; never pass it on the command line):
    setx ANTHROPIC_API_KEY "sk-ant-api03-..."      # once, then restart the terminal
    python experiments/run_real_llm.py --model claude-haiku-5-5 --n 300 --seeds 0,1,2 --cap 2.0
    python experiments/run_real_llm.py --smoke      # 10 queries, ~$0.02, to check the setup

More seeds later (keeps the earlier ledger/results untouched; ~0.65 USD per seed of 250 queries at the conservative cap prices):
    python experiments/run_real_llm.py --seeds 3,4 --n 250 --cap 1.4 --ledger results/real/spend_more.json --out results/real/real_llm_more.json
The cap is clipped to 5 USD minus the spend recorded in every other results/real/spend*.json, so all runs together stay <= 5 USD.
python experiments/make_real_table.py then merges results/real/real_llm*.json (seeds de-duplicated).

Only SQL generation is sent to the model. Identical prompts are cached and shared between systems (same question
and schema state), so each (seed, query) pair is paid for at most once across systems.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from driftmem.llm_real import AnthropicBackend, BudgetExceeded, SpendLedger, effective_cap  # noqa: E402
from driftmem.runner import run_system  # noqa: E402
from driftmem.systems import main_systems  # noqa: E402

OUT = ROOT / "results" / "real"
SYSTEMS = ["NoMemory", "StaticTemplate+FB", "FullFlush", "Ours"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="claude-haiku-5-5")
    ap.add_argument("--n", type=int, default=300)
    ap.add_argument("--seeds", default="0,1,2")
    ap.add_argument("--cap", type=float, default=2.0, help="hard spend cap in USD (estimated, conservative prices)")
    ap.add_argument("--price-in", type=float, default=3.0, help="USD per 1M input tokens used for the cap")
    ap.add_argument("--price-out", type=float, default=15.0, help="USD per 1M output tokens used for the cap")
    ap.add_argument("--smoke", action="store_true")
    ap.add_argument("--ledger", default=None, help="spend ledger path (default results/real/spend.json)")
    ap.add_argument("--out", default=None, help="results file (default results/real/real_llm.json)")
    a = ap.parse_args()
    if a.cap > 2.0:
        sys.exit("refusing: cap above 2 USD per invocation")
    n, seeds = (10, [0]) if a.smoke else (a.n, [int(x) for x in a.seeds.split(",")])
    OUT.mkdir(parents=True, exist_ok=True)
    ledger_path = Path(a.ledger) if a.ledger else OUT / "spend.json"
    # the whole project stays within 5 USD: clip the cap by what the OTHER ledgers already spent
    cap = effective_cap(a.cap, OUT, ledger_path) if (a.ledger and not a.smoke) else a.cap
    ledger = SpendLedger(ledger_path, cap)
    backend_holder = {}

    def factory(db):
        b = AnthropicBackend(a.model, ledger, OUT / "cache.jsonl", a.price_in, a.price_out)
        backend_holder["b"] = b
        return b

    res_path = OUT / "smoke.json" if a.smoke else (Path(a.out) if a.out else OUT / "real_llm.json")
    results = json.loads(res_path.read_text()) if res_path.exists() else {"runs": []}
    done = {(r["system"], r["seed"]) for r in results["runs"]}
    systems = main_systems()
    stopped = False
    for seed in seeds:
        for name in SYSTEMS:
            if (name, seed) in done:
                continue
            t0 = time.time()
            try:
                _, summ, extra = run_system(systems[name], seed, n=n, fb_rate=0.2, llm_factory=factory)
            except BudgetExceeded as e:
                print("STOP:", e)
                stopped = True
                break
            b = backend_holder["b"]
            results["runs"].append({"system": name, "seed": seed, "n": n, "model": a.model, "summary": summ,
                                    "events": extra["events"], "mem_log": extra["mem_log"],
                                    "cache_hits": b.hits, "paid_calls": b.misses})
            res_path.write_text(json.dumps(results))
            print(f"seed={seed} {name:18s} EX={summ['ex']:.3f} tok={summ['tokens_per_q']:.0f} "
                  f"sqlcalls/q={summ['sql_llm_call_rate']:.2f} wrong_reuse/q={summ['wrong_reuse_per_q']:.3f} "
                  f"lat={summ['latency_s']:.2f}s  spent=${ledger.total:.3f}  ({time.time() - t0:.0f}s)")
        if stopped:
            break
    results["meta"] = {"model": a.model, "n": n, "seeds": seeds, "spend_usd_est": round(ledger.total, 4),
                       "cap_usd": cap, "price_in_per_m": a.price_in, "price_out_per_m": a.price_out,
                       "stopped_by_cap": stopped}
    res_path.write_text(json.dumps(results))
    print("total estimated spend: $%.3f of $%.2f" % (ledger.total, cap))


if __name__ == "__main__":
    main()
