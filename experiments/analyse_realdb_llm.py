"""Offline analysis of the real-LLM-on-Spider run (E11). NO API calls and no key: every LLM answer is replayed from
results/real/cache_realdb.jsonl (a cache miss raises). Re-executes generated and gold SQL on the drifted DB copies,
classifies failures, splits wrong reuse, and dumps the per-query records to results/real/realdb_llm_analysis.json.
Run:  python -I experiments/analyse_realdb_llm.py
"""
from __future__ import annotations

import json
import random
import re
import sys
import tempfile
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "experiments"))

from driftmem.agent import Agent  # noqa: E402
from driftmem.llm_real import AnthropicBackend, SpendLedger  # noqa: E402
from driftmem.realdb import (RealDB, fill_skeleton, load_spec, make_real_workload, plan_at, real_gold,  # noqa: E402
                             rewrite_sql, same_result_unordered)
from driftmem.runner import same_result  # noqa: E402
from driftmem.systems import main_systems  # noqa: E402
from run_realdb_llm import DATA, RDB_SYSTEM_PROMPT, RealDBLLM, prompt_doc  # noqa: E402

OUT = ROOT / "results" / "real"
BENIGN = {"add_column", "data_growth"}


def _no_net(payload):
    raise RuntimeError("cache miss during replay (analysis must not call the API)")


class ReplayLLM(RealDBLLM):
    """RealDBLLM served from the cache; remembers the SQL it returned for the bound query."""

    def __init__(self, db, backend):
        super().__init__(db, backend)
        self.calls = {}                      # t -> (sql, ok, rows, err)
        self.q = None

    def bind(self, q):
        self.q = q

    def generate_sql(self, question, schema_doc):
        r = super().generate_sql(question, schema_doc)
        ok, res = self.db.run(r.text)
        self.calls[self.q.t] = (r.text, ok, res if ok else None, r.out_tokens)
        return r


def make_factory(holder):
    tmp = Path(tempfile.mkdtemp()) / "ledger.json"

    def factory(db, seed, p_err):
        b = AnthropicBackend("claude-haiku-5-5", SpendLedger(tmp, 0.0), OUT / "cache_realdb.jsonl", transport=_no_net,
                             system_prompt=RDB_SYSTEM_PROMPT)
        llm = ReplayLLM(db, b)
        holder["llm"] = llm
        return llm
    return factory


# --------------------------------------------------------------------------------------------- equality levels
def _cell(x):
    if isinstance(x, float):
        return str(round(x, 4))
    return str(x)


def lenient1(a, b):
    """Row order, column order, duplicates and float noise ignored (set of rows, values sorted inside a row)."""
    if not isinstance(a, list) or not isinstance(b, list):
        return False
    f = lambda rows: {tuple(sorted(_cell(x) for x in r)) for r in rows}
    return f(a) == f(b)


def lenient2(a, b):
    """lenient1 OR the LLM returned extra columns: some projection of the LLM rows equals the gold rows (as sets)."""
    if lenient1(a, b):
        return True
    if not isinstance(a, list) or not isinstance(b, list) or not a or not b:
        return False
    wa, wb = len(a[0]), len(b[0])
    if wa <= wb:
        return False
    gold = {tuple(sorted(_cell(x) for x in r)) for r in b}
    # greedy: try every subset of columns of the right width (widths are small in Spider)
    from itertools import combinations
    for cols in combinations(range(wa), wb):
        if {tuple(sorted(_cell(r[i]) for i in cols)) for r in a} == gold:
            return True
    return False


def shape_class(a, b):
    """Why do result sets a (LLM) and b (gold) differ although lenient equality might hold?"""
    if same_result_unordered(a, b):
        return "same"
    if isinstance(a, list) and isinstance(b, list):
        if len(a) == len(b) and lenient1(a, b):
            return "column-order/rounding"
        if lenient1(a, b):
            return "duplicates (DISTINCT)"
        if lenient2(a, b):
            return "extra columns"
    return "different"


# --------------------------------------------------------------------------------------------------- one run
def affected_kinds(q, db_state, sched_applied):
    """Which harmful drift kinds touch this query's gold SQL (gold rewritten != original)?"""
    raw = q.sql
    rew = rewrite_sql(raw, db_state)
    if raw == rew:
        return set()
    kinds = set()
    for (lt, lc) in db_state.scale:
        if re.search(r"\b" + re.escape(lc) + r"\b", raw, re.I):
            kinds.add("unit_change")
    for (lt, lc) in db_state.recode:
        if re.search(r"\b" + re.escape(lc) + r"\b", raw, re.I):
            kinds.add("value_recode")
    for (lt, lc) in db_state.columns:
        if re.search(r"\b" + re.escape(lc) + r"\b", raw, re.I):
            kinds.add("rename_column")
    for lt in db_state.tables:
        if re.search(r"\b" + re.escape(lt) + r"\b", raw, re.I):
            kinds.add("rename_table")
    return kinds or {"other"}


def main():
    dev = json.load(open(DATA / "dev.json", encoding="utf8"))
    results = json.load(open(OUT / "realdb_llm.json"))
    dbs = sorted({r["db"] for r in results["runs"]})
    seeds = sorted({r["seed"] for r in results["runs"]})
    specs = {d: load_spec(d, DATA, dev) for d in dbs}
    dump = {"nomemory": [], "ours": [], "other": [], "check": []}
    for d in dbs:
        for seed in seeds:
            for system in ("NoMemory", "StaticTemplate+FB", "FullFlush", "Ours"):
                recs, events, agent = _run_with_feedback(specs[d], system, seed)
                ex = sum(r.correct for r, _ in recs) / len(recs)
                stored = next(r["summary"]["ex"] for r in results["runs"]
                              if (r["db"], r["system"], r["seed"]) == (d, system, seed))
                dump["check"].append({"db": d, "seed": seed, "system": system, "replay_ex": ex, "stored_ex": stored})
                items = [dict(it, db=d, seed=seed, events=events) for _, it in recs]
                # entry-origin analysis (Ours)
                if system == "Ours":
                    by_t = {it["t"]: it for it in items}
                    for it in items:
                        if it["reused"] and not it["correct"]:
                            c0 = it["entry_created_t"]
                            origin = by_t.get(c0)
                            it["origin_correct"] = bool(origin and origin["correct"])
                            it["origin_path"] = origin["path"] if origin else None
                            harmful = [e for e in events if e[0] <= it["t"] and e[0] > (c0 if c0 is not None else -1)
                                       and e[1] not in BENIGN]
                            it["harmful_between"] = [e[1] for e in harmful]
                            it["since_last_harmful"] = (it["t"] - harmful[-1][0]) if harmful else None
                for it in items:
                    it["system"] = system
                (dump["ours"] if system == "Ours" else dump["nomemory"] if system == "NoMemory" else dump["other"]).extend(items)
    (OUT / "realdb_llm_analysis.json").write_text(json.dumps(dump))
    print("replay check (replay EX vs stored EX):")
    bad = [c for c in dump["check"] if abs(c["replay_ex"] - c["stored_ex"]) > 1e-9]
    print("  mismatches:", len(bad), "of", len(dump["check"]))
    for c in bad:
        print("  ", c)


def _run_with_feedback(spec, system, seed, n=60):
    """run_one + the feedback draw (needed so memory evolves exactly as in the paid run)."""
    cfg = main_systems()[system]
    db = RealDB(spec.path, spec.value_cols)
    wl = make_real_workload(spec.skels, seed, n)
    by_t = defaultdict(list)
    for t, name, kw in plan_at(spec, n):
        by_t[t].append((name, kw))
    gold = real_gold(spec, seed, n, wl)
    holder = {}
    llm = make_factory(holder)(db, seed, 0.0)
    agent = Agent(cfg, parse_fn=spec.parser)
    fb_rng = random.Random(seed * 31 + 5)
    out, events = [], []
    for t, q in enumerate(wl):
        for name, kw in by_t.get(t, []):
            db.apply(name, kw)
            events.append((t, name))
        gold_ok, gold_rows = gold[t]
        llm.bind(q)
        rec, rows = agent.step(t, q, db, llm)
        has_order = bool(re.search(r"\border\s+by\b", q.sql, re.I))
        strict = bool(gold_ok and (same_result(rows, gold_rows) if has_order else same_result_unordered(rows, gold_rows)))
        # NB: the paid run used lenient_order=True with `not re.search(order by, q.sql)` -> identical to the line above
        rec.correct = strict
        if fb_rng.random() < 0.2:
            agent.feedback(rec.correct)
        ent = agent.last_entry
        item = {"t": t, "question": q.text, "gold_sql": rewrite_sql(q.sql, db.state), "gold_ok": gold_ok,
                "path": rec.path, "reused": rec.reused, "correct": strict, "stale_hit": rec.stale_hit,
                "lenient1": bool(gold_ok and lenient1(rows, gold_rows)),
                "lenient2": bool(gold_ok and lenient2(rows, gold_rows)),
                "affected": sorted(affected_kinds(q, db.state, None)),
                "entry_created_t": (ent.created_t if (rec.reused and ent is not None) else None)}
        if t in llm.calls:
            sql, ok, res, out_tok = llm.calls[t]
            err = ""
            if not ok:
                try:
                    db.conn.execute(sql)
                except Exception as e:   # noqa: BLE001
                    err = str(e)
            item.update({"llm_sql": sql, "llm_exec_ok": ok, "error": err, "llm_out_tokens": out_tok,
                         "shape": shape_class(res, gold_rows) if ok else "exec-error"})
        out.append((rec, item))
    return out, events, agent


if __name__ == "__main__":
    main()
