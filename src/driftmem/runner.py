"""Experiment harness: runs one (system, seed) pair over a drifting workload and aggregates metrics."""
from __future__ import annotations

import math
import random
from dataclasses import asdict

from .agent import Agent, AgentConfig
from .db import BENIGN, DriftDB, default_drift_schedule
from .llm import SimulatedLLM
from .workload import make_workload


def same_result(a, b) -> bool:
    """True if two result sets are equal as multisets of rows (float-tolerant)."""
    if not isinstance(a, list) or not isinstance(b, list) or len(a) != len(b):
        return False
    for ra, rb in zip(a, b):
        if len(ra) != len(rb):
            return False
        for x, y in zip(ra, rb):
            if isinstance(x, (int, float)) and isinstance(y, (int, float)):
                if not math.isclose(x, y, rel_tol=1e-6, abs_tol=1e-6):
                    return False
            elif x != y:
                return False
    return True


_GOLD_CACHE: dict = {}


def _sched(n, drift, schedule):
    return (schedule if schedule is not None else default_drift_schedule(n)) if drift else []


def gold_answers(seed: int, n: int, drift: bool = True, schedule=None, workload_kw=None):
    """Gold (ok, rows) per query index for one seed; identical for every system, so computed once."""
    from .workload import build_sql

    workload_kw = workload_kw or {}
    key = (seed, n, drift, repr(schedule), repr(sorted(workload_kw.items())))
    if key in _GOLD_CACHE:
        return _GOLD_CACHE[key]
    db = DriftDB(seed)
    by_t = {}
    for t, name, kw in _sched(n, drift, schedule):
        by_t.setdefault(t, []).append((name, kw))
    out = []
    for t, q in enumerate(make_workload(seed, n, **workload_kw)):
        for name, kw in by_t.get(t, []):
            db.apply(name, kw)
        out.append(db.run(build_sql(q, db.state)))
    _GOLD_CACHE[key] = out
    return out


def run_system(cfg: AgentConfig, seed: int, n: int = 2000, p_err: float = 0.05, fb_rate: float = 0.2,
               drift: bool = True, schedule=None, llm_factory=None, agent_factory=None,
               workload_kw=None, fb_noise: float = 0.0):
    """Returns (records as list[dict], summary dict, extra dict).

    `llm_factory(db)` may supply a real backend; `agent_factory(cfg)` a different agent class (e.g. the
    real-GPTCache baseline); `workload_kw` is passed to `make_workload` (e.g. a popularity shift);
    `fb_noise` is the probability that a piece of user feedback is wrong (thumbs flipped).
    """
    db = DriftDB(seed)
    wl = make_workload(seed, n, **(workload_kw or {}))
    by_t = {}
    for t, name, kw in _sched(n, drift, schedule):
        by_t.setdefault(t, []).append((name, kw))
    gold = gold_answers(seed, n, drift, schedule, workload_kw)
    llm = llm_factory(db) if llm_factory else SimulatedLLM(db.state, seed, p_err)
    agent = agent_factory(cfg) if agent_factory else Agent(cfg)
    fb_rng = random.Random(seed * 31 + 5)
    noise_rng = random.Random(seed * 53 + 11)
    recs, event_times = [], []
    for t, q in enumerate(wl):
        for name, kw in by_t.get(t, []):
            db.apply(name, kw)
            event_times.append((t, name))
        gold_ok, gold_rows = gold[t]
        llm.bind(q)
        rec, rows = agent.step(t, q, db, llm)
        rec.correct = bool(gold_ok and same_result(rows, gold_rows))
        give = fb_rng.random() < fb_rate  # always draw so streams stay aligned across systems
        flip = noise_rng.random() < fb_noise
        if give:
            agent.feedback(rec.correct != flip)
        recs.append(rec)
    if hasattr(agent, "close"):
        agent.close()
    rows_out = [asdict(r) for r in recs]
    extra = {
        "events": event_times,
        "inv_log": agent.inv_log,
        "monitor_passes": agent.monitor_passes,
        "mem_log": dict(agent.mem.log),
        "mem_size": len(agent.mem.entries),
    }
    return rows_out, summarize(rows_out, event_times, agent, cfg.poll), extra


def _mean(xs):
    xs = list(xs)
    return sum(xs) / len(xs) if xs else float("nan")


def summarize(rows, events, agent=None, poll=10, window=50):
    """Aggregate per-query records into the summary metrics (EX, tokens, wrong reuse, latency...)."""
    n = len(rows)
    tok = lambda r: r["sql_in"] + r["sql_out"] + r["resp_in"] + r["resp_out"]
    reused = [r for r in rows if r["reused"]]
    s = {
        "n": n,
        "ex": _mean(r["correct"] for r in rows),
        "tokens_per_q": _mean(tok(r) for r in rows),
        "llm_calls_per_q": _mean(r["llm_calls"] for r in rows),
        "sql_llm_call_rate": _mean(1 if r["sql_in"] else 0 for r in rows),
        "cost_per_q": _mean(r["cost"] for r in rows),
        "latency_s": _mean(r["llm_latency"] + r["overhead_ms"] / 1000.0 for r in rows),
        "overhead_ms": _mean(r["overhead_ms"] for r in rows),
        "hit_rate": len(reused) / n,
        "wrong_reuse_rate": _mean(not r["correct"] for r in reused) if reused else 0.0,
        "wrong_reuse_per_q": sum(1 for r in reused if not r["correct"]) / n,
        "loud_per_q": _mean(r["loud"] for r in rows),
        "sanity_per_q": _mean(r["sanity"] for r in rows),
    }
    for p in ("direct", "validate", "static", "llm"):
        s[f"share_{p}"] = _mean(r["path"] == p for r in rows)
    s["resp_template_share"] = _mean(r["resp_route"] == "template" for r in rows)
    # drift windows: accuracy and wrong-reuse in the `window` queries after each non-benign event
    harmful = [(t, nm) for t, nm in events if nm not in BENIGN]
    w_ex, w_wr = [], []
    for t, _ in harmful:
        seg = rows[t:t + window]
        w_ex.append(_mean(r["correct"] for r in seg))
        w_wr.append(sum(1 for r in seg if r["reused"] and not r["correct"]) / max(len(seg), 1))
    s["drift_window_ex"] = _mean(w_ex) if w_ex else float("nan")
    s["drift_window_wrong_reuse"] = _mean(w_wr) if w_wr else float("nan")
    # per-event window accuracy
    for t, nm in events:
        seg = rows[t:t + window]
        s[f"win_ex_{nm}"] = _mean(r["correct"] for r in seg)
        s[f"win_wr_{nm}"] = sum(1 for r in seg if r["reused"] and not r["correct"]) / max(len(seg), 1)
    # false invalidations: entries invalidated in poll windows that contained only benign events
    if agent is not None:
        fi = 0
        for tt, k in agent.inv_log:
            ev = [nm for t, nm in events if tt - poll < t <= tt]
            if ev and all(nm in BENIGN for nm in ev) or not ev:
                fi += k
        s["false_invalidations"] = fi
        s["invalidations"] = sum(k for _, k in agent.inv_log)
        s["monitor_passes"] = agent.monitor_passes
    return s
