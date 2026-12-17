"""E11: REAL LLM (Anthropic API) on the REAL Spider databases (E9 workload and drift events) with a hard spend cap.

Usage (key from the environment only; never pass it on the command line):
    $env:ANTHROPIC_API_KEY = "<your key>"                      # PowerShell, current session only
    python -I experiments/run_realdb_llm.py --dry-run          # estimate cost, no API call, no key needed
    python -I experiments/run_realdb_llm.py --smoke            # mock transport, no key, no cost: checks the plumbing
    python -I experiments/run_realdb_llm.py --seeds 0,1,2 --n 150 --cap 2.5

v2 (this version): max_tokens 700 (the first run truncated 14% of NoMemory answers at 300), blank/truncated SQL counts as a
failed generation (never stored), own cache results/real/cache_realdb_v2.jsonl (pre-seeded with the NON-truncated answers
of the first run, results/real/cache_realdb.jsonl), outputs results/real/realdb_llm_v2*.{json,md} with strict AND lenient EX.

Safety: own ledger results/real/spend_realdb_v2.json; --cap is clipped to 5 USD minus what every other ledger in
results/real/ (spend*.json) has already spent, so the whole project never exceeds 5 USD. Responses are cached
(results/real/cache_realdb_v2.jsonl) and shared between systems: the same (question, schema state) is paid once.
The run is resumable: finished (database, seed, system) triples in results/real/realdb_llm_v2.json are skipped.
Only SQL generation is sent to the model. Correctness = execution result equality with the gold SQL rewritten to
the current schema (row order is ignored when the gold SQL has no ORDER BY).
"""
from __future__ import annotations

import argparse
import json
import math
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "experiments"))

from driftmem.llm import LLMResult, count_tokens  # noqa: E402
from driftmem.llm_real import (AnthropicBackend, BudgetExceeded, SpendLedger, TOTAL_BUDGET_USD,  # noqa: E402
                               effective_cap)
from driftmem.realdb import RealDB, load_spec, make_real_workload, plan_at, run_real_system  # noqa: E402
from driftmem.systems import main_systems  # noqa: E402

DATA = ROOT / "data" / "realdb_raw" / "ex" / "spider_data"
OUT = ROOT / "results" / "real"
DBS = ["concert_singer", "cre_Doc_Template_Mgt", "pets_1", "poker_player", "world_1"]
SYSTEMS = ["NoMemory", "StaticTemplate+FB", "FullFlush", "Ours"]      # NoMemory first: it pays, the others replay
MAX_TOKENS = 700
OLD_CACHE_MAX_TOKENS = 300      # max_tokens of the first run (an answer with out_tokens >= this was truncated)
IN_FACTOR, OUT_TOK, MARGIN = 1.45, 85, 1.15    # calibrated on the DriftBench real run (real input tokens = 1.43x count_tokens)

RDB_SYSTEM_PROMPT = (
    "You are a careful SQLite expert. Given the database schema (CREATE statements and notes) and a question, write "
    "exactly one correct SQLite SELECT query. Return only the SQL, no explanation and no markdown. Use only the tables "
    "and columns shown. Return exactly the columns the question asks for, in the order mentioned, and no extra columns. "
    "Do not add ORDER BY or LIMIT unless the question asks for an ordering or for the top/first N rows. Do not use "
    "DISTINCT unless the question asks for distinct, different or unique values. When a note lists coded values, use the "
    "coded values exactly as shown in the notes. If a note says a column is stored in 1/k units, divide by k to express "
    "it in its base unit.")


def prompt_doc(db: RealDB) -> str:
    """Schema prompt: the database's CREATE statements (current physical schema) + the drift/value notes."""
    creates = [r[0].strip() for r in db.conn.execute(
        "SELECT sql FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' AND sql IS NOT NULL")]
    notes = [ln for ln in db.schema_doc().splitlines() if ln.startswith("--")]
    return "\n".join(creates + notes)


class RealDBLLM:
    """Adapts AnthropicBackend to the agent's backend interface for a RealDB (ignores the simulator's schema doc)."""

    def __init__(self, db: RealDB, backend: AnthropicBackend):
        self.db, self.backend = db, backend

    def bind(self, q):
        return None

    def generate_sql(self, question, schema_doc):
        return self.backend.generate_sql(question, prompt_doc(self.db))

    def generate_answer(self, question, rows):
        return LLMResult("", 0, 0, measured_latency=0.0, cost_usd=0.0)


def preseed_v2_cache(old_path: Path, new_path: Path) -> int:
    """Copy the NON-truncated records of the first run's cache into the v2 cache (their keys are the legacy keys,
    found through AnthropicBackend(legacy_cache_ok=True)). Truncated/empty answers are NOT copied: they are re-asked."""
    have = set()
    if new_path.exists():
        have = {json.loads(l)["k"] for l in new_path.read_text().splitlines() if l.strip()}
    n = 0
    if not old_path.exists():
        return 0
    with new_path.open("a") as f:
        for line in old_path.read_text().splitlines():
            if not line.strip():
                continue
            r = json.loads(line)
            if r["k"] in have or not r.get("text", "").strip() or r.get("out", 0) >= OLD_CACHE_MAX_TOKENS \
                    or r.get("stop") == "max_tokens":
                continue
            f.write(json.dumps(r) + "\n")
            have.add(r["k"])
            n += 1
    return n


def mock_transport_factory():
    """Smoke-test transport: no network. Answers with a count over the first table of the prompt."""
    def transport(payload):
        user = payload["messages"][0]["content"]
        import re
        m = re.search(r"CREATE TABLE\s+[`\"\[]?(\w+)", user, re.I)
        sql = f"SELECT count(*) FROM {m.group(1) if m else 'sqlite_master'}"
        return {"content": [{"type": "text", "text": sql}], "usage": {"input_tokens": 700, "output_tokens": 20}}
    return transport


def estimate(specs, seeds, n, cached_keys, model, price_in, price_out):
    """Distinct prompts (= paid calls, because every system's LLM call coincides with a NoMemory call) and cost."""
    import hashlib
    keys, cost = set(), 0.0
    for db_id, spec in specs.items():
        for seed in seeds:
            db = RealDB(spec.path, spec.value_cols)
            wl = make_real_workload(spec.skels, seed, n)
            by_t = {}
            for t, name, kw in plan_at(spec, n):
                by_t.setdefault(t, []).append((name, kw))
            doc = prompt_doc(db)
            for t, q in enumerate(wl):
                for name, kw in by_t.get(t, []):
                    db.apply(name, kw)
                    doc = prompt_doc(db)
                user = f"{doc}\n\nQuestion: {q.text}\nSQL:"
                base = f"{model}\n{RDB_SYSTEM_PROMPT}\n{user}"
                k_legacy = hashlib.sha256(base.encode()).hexdigest()
                k = hashlib.sha256(f"{base}\nmax_tokens={MAX_TOKENS}".encode()).hexdigest()
                if k in keys or k in cached_keys or k_legacy in cached_keys:
                    continue
                keys.add(k)
                tin = IN_FACTOR * count_tokens(RDB_SYSTEM_PROMPT + "\n" + user)
                cost += tin * price_in / 1e6 + OUT_TOK * price_out / 1e6
    return len(keys), cost * MARGIN


def mean_ci(xs):
    n = len(xs)
    m = sum(xs) / n
    if n < 2:
        return m, float("nan")
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1))
    t = {1: 12.706, 2: 4.303, 3: 3.182, 4: 2.776, 5: 2.571, 6: 2.447, 7: 2.365, 8: 2.306, 9: 2.262}.get(n - 1, 1.96)
    return m, t * sd / math.sqrt(n)


def write_summary(results, path):
    runs = results["runs"]
    seeds = sorted({r["seed"] for r in runs})
    dbs = sorted({r["db"] for r in runs})
    L = [f"# E11: real LLM ({results['meta'].get('model')}) on real Spider databases",
         f"databases={dbs}, seeds={seeds}, n={results['meta'].get('n')}, est. spend ${results['meta'].get('spend_usd_est')}", "",
         "| System | EX strict (%) | EX lenient (%) | Tokens/q | SQL-LLM calls/q | Wrong reuse/q strict (%) | Wrong reuse/q lenient (%) | Latency (s/q) |",
         "|---|---|---|---|---|---|---|---|"]
    stats = {}
    for s in SYSTEMS:
        cells = []
        for key, f, dec in (("ex", 100, 1), ("ex_lenient", 100, 1), ("tokens_per_q", 1, 0), ("sql_llm_call_rate", 1, 2),
                            ("wrong_reuse_per_q", 100, 1), ("wrong_reuse_lenient_per_q", 100, 1), ("latency_s", 1, 2)):
            per_seed = []
            for sd in seeds:
                v = [r["summary"][key] * f for r in runs if r["system"] == s and r["seed"] == sd and key in r["summary"]]
                if v:
                    per_seed.append(sum(v) / len(v))
            if not per_seed:
                cells.append("n/a")
                continue
            m, ci = mean_ci(per_seed)
            stats[(s, key)] = m
            cells.append(f"{m:.{dec}f}" + ("" if ci != ci else f" ± {ci:.{dec}f}"))
        L.append(f"| {s} | " + " | ".join(cells) + " |")
    if ("NoMemory", "tokens_per_q") in stats:
        nm, nl = stats[("NoMemory", "tokens_per_q")], stats.get(("NoMemory", "latency_s"))
        L += ["", "Tokens saved vs NoMemory: " + ", ".join(
            f"{s}: {100 * (1 - stats[(s, 'tokens_per_q')] / nm):.1f}%" for s in SYSTEMS[1:] if (s, "tokens_per_q") in stats)]
        if nl:
            L.append("Latency reduction vs NoMemory: " + ", ".join(
                f"{s}: {100 * (1 - stats[(s, 'latency_s')] / nl):.1f}%" for s in SYSTEMS[1:] if (s, "latency_s") in stats))
    Path(path).write_text("\n".join(L), encoding="utf-8")
    return "\n".join(L)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="claude-haiku-5-5")
    ap.add_argument("--dbs", default=",".join(DBS), help="comma-separated Spider dev databases")
    ap.add_argument("--n", type=int, default=150, help="queries per database and seed")
    ap.add_argument("--seeds", default="0,1,2")
    ap.add_argument("--cap", type=float, default=2.5, help=f"spend cap in USD (hard maximum {TOTAL_BUDGET_USD} for all runs together)")
    ap.add_argument("--price-in", type=float, default=3.0)
    ap.add_argument("--price-out", type=float, default=15.0)
    ap.add_argument("--ledger", default=str(OUT / "spend_realdb_v2.json"))
    ap.add_argument("--dry-run", action="store_true", help="estimate the cost; no API call, no key needed")
    ap.add_argument("--smoke", action="store_true", help="mock transport, 1 database, 1 seed, 40 queries; no key, no cost")
    ap.add_argument("--resume", action="store_true", help="(default behaviour) skip finished (db, seed, system) runs")
    a = ap.parse_args(argv)
    OUT.mkdir(parents=True, exist_ok=True)
    if a.cap > TOTAL_BUDGET_USD:
        sys.exit(f"refusing: cap above the {TOTAL_BUDGET_USD} USD hard maximum")
    dbs = a.dbs.split(",")[:1] if a.smoke else a.dbs.split(",")
    seeds = [0] if a.smoke else [int(x) for x in a.seeds.split(",")]
    n = 40 if a.smoke else a.n
    dev = json.load(open(DATA / "dev.json", encoding="utf8"))
    specs = {d: load_spec(d, DATA, dev) for d in dbs}
    specs = {d: s for d, s in specs.items() if s is not None}
    suffix = "_smoke" if a.smoke else ""
    ledger_path = Path(a.ledger) if not a.smoke else OUT / "spend_realdb_smoke.json.tmp"
    cache_path = OUT / f"cache_realdb_v2{suffix}.jsonl"
    if not a.smoke:
        seeded = preseed_v2_cache(OUT / "cache_realdb.jsonl", cache_path)
        if seeded:
            print(f"pre-seeded {seeded} non-truncated answers of the first run into {cache_path.name}")
    others = sum(json.loads(p.read_text()).get("usd", 0.0) for p in OUT.glob("spend*.json")
                 if p.resolve() != Path(ledger_path).resolve())
    cap = effective_cap(a.cap, OUT, ledger_path)
    cached = set()
    for cp in (cache_path, OUT / "cache_realdb.jsonl"):       # dry-run: old non-truncated answers count as free
        if cp.exists():
            for l in cp.read_text().splitlines():
                if l.strip():
                    r = json.loads(l)
                    if cp.name == "cache_realdb.jsonl" and (not r.get("text", "").strip() or r.get("out", 0) >= OLD_CACHE_MAX_TOKENS):
                        continue
                    cached.add(r["k"])

    if a.dry_run:
        print(f"already spent in other ledgers: ${others:.3f}; effective cap for this run: ${cap:.3f}")
        cnt, cost = estimate(specs, seeds, a.n, cached, a.model, a.price_in, a.price_out)
        print(f"FOR YOUR ARGUMENTS (dbs={list(specs)}, seeds={seeds}, n={a.n}): {cnt} prompts need a paid call, est. ${cost:.3f} "
              f"({'fits' if cost <= cap else 'EXCEEDS'} the effective cap ${cap:.3f}). New prompts caused by changed memory dynamics are not included.")
        print(f"{'n':>5} {'seeds':>5} {'paid prompts':>13} {'est. cost $':>12}")
        best = None
        for nn in (40, 60, 80, 100, 150, 200, 250):
            for ns in (1, 2, 3, 4, 5):
                cnt, cost = estimate(specs, list(range(ns)), nn, cached, a.model, a.price_in, a.price_out)
                flag = ""
                if cost <= cap:
                    flag = "  fits"
                    if ns >= 3 and (best is None or nn * ns > best[0] * best[1]):
                        best = (nn, ns, cost)
                print(f"{nn:5d} {ns:5d} {cnt:13d} {cost:12.3f}{flag}")
        if best:
            print(f"\nrecommended: --n {best[0]} --seeds {','.join(map(str, range(best[1])))}  (est. ${best[2]:.2f} of ${cap:.2f})")
        else:
            print("\nno (n, seeds>=3) combination fits the cap; lower --n or --dbs")
        return

    ledger = SpendLedger(ledger_path, cap)
    if a.smoke and ledger_path.exists():
        ledger_path.unlink()
        ledger = SpendLedger(ledger_path, cap)
    holder = {}

    def factory(db, seed, p_err):
        b = AnthropicBackend(a.model, ledger, cache_path, a.price_in, a.price_out,
                             max_tokens=MAX_TOKENS, transport=mock_transport_factory() if a.smoke else None,
                             system_prompt=RDB_SYSTEM_PROMPT, legacy_cache_ok=True)
        holder["b"] = b
        return RealDBLLM(db, b)

    res_path = OUT / f"realdb_llm_v2{suffix}.json"
    results = json.loads(res_path.read_text()) if res_path.exists() else {"runs": []}
    done = {(r["db"], r["system"], r["seed"]) for r in results["runs"]}
    systems = main_systems()
    stopped = False
    for seed in seeds:
        for db_id, spec in specs.items():
            for name in SYSTEMS:
                if (db_id, name, seed) in done:
                    continue
                t0 = time.time()
                try:
                    _, summ, extra = run_real_system(systems[name], spec, seed, n, 0.0, fb_rate=0.2,
                                                     llm_factory=factory, lenient_order=True, report_lenient=True)
                except BudgetExceeded as e:
                    print("STOP:", e)
                    stopped = True
                    break
                b = holder["b"]
                results["runs"].append({"db": db_id, "system": name, "seed": seed, "n": n, "model": a.model,
                                        "summary": summ, "events": extra["events"], "mem_log": extra["mem_log"],
                                        "cache_hits": b.hits, "paid_calls": b.misses})
                res_path.write_text(json.dumps(results))
                print(f"seed={seed} {db_id:20s} {name:18s} EX={summ['ex']:.3f} tok={summ['tokens_per_q']:.0f} "
                      f"wrong_reuse/q={summ['wrong_reuse_per_q']:.3f} lat={summ['latency_s']:.2f}s "
                      f"spent=${ledger.total:.3f} ({time.time() - t0:.0f}s)", flush=True)
            if stopped:
                break
        if stopped:
            break
    results["meta"] = {"model": a.model, "n": n, "seeds": seeds, "dbs": list(specs), "spend_usd_est": round(ledger.total, 4),
                       "cap_usd": cap, "price_in_per_m": a.price_in, "price_out_per_m": a.price_out, "stopped_by_cap": stopped, "max_tokens": MAX_TOKENS}
    res_path.write_text(json.dumps(results))
    print(write_summary(results, OUT / f"realdb_llm_v2_summary{suffix}.md"))
    print("total estimated spend of this ledger: $%.3f (cap $%.2f; other ledgers $%.3f)" % (ledger.total, cap, others))


if __name__ == "__main__":
    main()
