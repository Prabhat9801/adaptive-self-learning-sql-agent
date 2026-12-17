"""Adaptive self-learning SQL agent with a drift-aware memory.

One class implements every system compared in the paper; systems differ only in `AgentConfig` flags
(see systems.py). Pipeline per query:
  preprocess -> parse/intent -> encode -> memory search -> adaptive decision (direct | validate | LLM)
  -> execute -> response router (template | LLM) -> learning update (confidence, decay, invalidation).
"""
from __future__ import annotations

import time
from dataclasses import dataclass

from . import nlp
from .llm import template_answer
from .memory import Memory, extract_deps, instantiate, is_empty_result, parameterize
from .workload import SIMPLE_INTENTS


@dataclass
class AgentConfig:
    """Hyper-parameters that define one system (cache type, monitor, thresholds, feedback, capacity...)."""
    name: str = "agent"
    cache: str = "none"              # none | raw | template
    raw_threshold: float = 0.85      # raw: embedding-similarity threshold
    raw_merge: float = 0.97
    tmpl_sim_threshold: float = 0.80  # template without confidence: similarity threshold
    merge_sim: float = 0.85
    fingerprint_gate: bool = False   # candidates must share the structural query fingerprint
    use_confidence: bool = False
    theta_hi: float = 0.80           # C >= theta_hi  -> reuse directly
    theta_lo: float = 0.55           # theta_lo <= C < theta_hi -> reuse + quick validation
    prior_a: float = 2.0
    prior_b: float = 1.0
    validate_tier: bool = True
    monitor: str = "none"            # none | flush | fine
    poll: int = 10
    decay: bool = False
    half_life: float = 400.0
    feedback: str = "none"           # none | evict | confidence | verify (confidence + re-generate after a thumbs-down)
    fail_penalty: float = 2.0
    fb_penalty: float = 2.0
    resp_templates: bool = False
    capacity: int = 50
    eviction: str = "lru"            # lru | score
    sigma: float = 0.30              # simulated encoder noise


@dataclass
class Record:
    """Per-query outcome record: execution path, correctness, tokens, latency and reuse flags."""
    t: int
    intent: str
    path: str = "llm"                # llm | direct | validate | static
    reused: bool = False
    correct: bool = False
    loud: int = 0                    # reused SQL raised an execution error
    sanity: int = 0                  # quick validation rejected a reused result
    stale_hit: bool = False
    sql_in: int = 0
    sql_out: int = 0
    resp_in: int = 0
    resp_out: int = 0
    llm_calls: int = 0
    llm_latency: float = 0.0
    cost: float = 0.0
    overhead_ms: float = 0.0
    resp_route: str = "llm"
    param_fail: bool = False


class Agent:
    """Query-answering agent: parses a question, consults the memory, calls the LLM when needed and learns from the outcome."""
    def __init__(self, cfg: AgentConfig, parse_fn=None):
        self.cfg = cfg
        self.parse = parse_fn or nlp.parse   # pluggable question parser (default: DriftBench grammar)
        self.mem = Memory(cfg.capacity)
        self.enc = nlp.ConceptEncoder(cfg.sigma)
        self.raw = nlp.RawEncoder()
        self.prev_fp = None
        self.inv_log: list[tuple[int, int]] = []
        self.monitor_passes = 0
        self.last_entry = None

    # ------------------------------------------------------------- monitoring
    def _poll(self, t, db):
        c = self.cfg
        if c.monitor == "none" or t % c.poll:
            return
        fp = db.fingerprints()
        self.monitor_passes += 1
        if self.prev_fp is not None:
            if c.monitor == "flush":
                if fp != self.prev_fp:
                    self.inv_log.append((t, self.mem.flush()))
            else:
                changed = {k for k, v in self.prev_fp.items() if fp.get(k) != v}
                if changed:
                    self.inv_log.append((t, self.mem.invalidate(changed)))
        self.prev_fp = fp

    # ---------------------------------------------------------- learning hooks
    def _reward(self, e, t, rows):
        e.s += 1.0
        e.reuse += 1
        e.last_t = t
        e.nz = 0.8 * e.nz + 0.2 * (0.0 if is_empty_result(rows) else 1.0)

    def _penalize(self, e, t, amount=None):
        e.f += self.cfg.fail_penalty if amount is None else amount
        e.last_t = t

    def feedback(self, correct: bool):
        """Explicit user feedback on the last answer (thumbs up/down)."""
        e, c = self.last_entry, self.cfg
        if e is None or c.feedback == "none":
            return
        if c.feedback == "evict":
            if not correct:
                self.mem.remove(e)
        else:
            if correct:
                e.s += 1.0
            else:
                e.f += c.fb_penalty
                if c.feedback == "verify":
                    e.suspect = True

    # ----------------------------------------------------------------- storing
    def _store(self, t, parsed, vec, sql, rows, db, cand, sim):
        c = self.cfg
        if c.cache == "raw":
            tpl, slots, kinds, merge_thr = sql, [], (), c.raw_merge
        else:
            pz = parameterize(sql, parsed.slots)
            if pz is None:
                return None, True
            tpl, slots = pz
            kinds, merge_thr = tuple(k for k, _ in parsed.slots), c.merge_sim
        nz = 0.0 if is_empty_result(rows) else 1.0
        if cand is not None and sim >= merge_thr and cand.slot_kinds == kinds:
            same = cand.sql == tpl and not cand.stale
            cand.suspect = False   # re-generated: the LLM either confirmed or replaced this template
            if same:
                cand.s += 1.0
                cand.nz = 0.8 * cand.nz + 0.2 * nz
            else:
                cand.sql, cand.slots = tpl, slots
                cand.s, cand.f, cand.stale = 1.0, 0.0, False
                cand.created_t, cand.nz = t, nz
                cand.deps = extract_deps(sql, db.catalog())
                cand.vec = vec
                self.mem.log["replaced"] += 1
            cand.last_t = t
            return cand, False
        e = self.mem.add(dict(intent=parsed.intent, slot_kinds=kinds, signature=parsed.signature, sql=tpl, slots=slots, vec=vec,
                              deps=extract_deps(sql, db.catalog()), s=1.0, f=0.0, created_t=t, last_t=t, nz=nz))
        self.mem.evict_if_needed(t, c.eviction, c.half_life if c.decay else 0.0, c.prior_a, c.prior_b)
        return e, False

    # -------------------------------------------------------------------- step
    def step(self, t, q, db, llm):
        """Answer one query at time ``t``; returns ``(record, rows)`` and updates memory and statistics."""
        c = self.cfg
        rec = Record(t=t, intent=q.skel.intent)
        t0 = time.perf_counter()
        self._poll(t, db)
        parsed = self.parse(q.text)
        cand, sim, tier, reuse_sql, vec = None, 0.0, None, None, None
        hl = c.half_life if c.decay else 0.0

        if c.cache == "raw":
            vec = self.raw.encode_text(q.text)
            cand, sim = self.mem.best(vec, self.mem.entries)
            if cand is not None and sim >= c.raw_threshold:
                tier, reuse_sql = "static", cand.sql
        elif c.cache == "template":
            vec = self.enc.encode(parsed)
            kinds = tuple(k for k, _ in parsed.slots)
            cand, sim = self.mem.best(vec, self.mem.candidates(kinds, parsed.signature if c.fingerprint_gate else None))
            if cand is not None:
                if cand.stale:
                    rec.stale_hit = True
                elif cand.suspect:
                    pass   # doubted by the user: re-generate with the LLM instead of reusing
                else:
                    cand.decay_to(t, hl)
                    inst = instantiate(cand.sql, cand.slots, parsed.slots)
                    if inst is not None:
                        if c.use_confidence:
                            conf = sim * cand.posterior(c.prior_a, c.prior_b)
                            tier = "direct" if conf >= c.theta_hi else ("validate" if conf >= c.theta_lo else None)
                        elif sim >= c.tmpl_sim_threshold:
                            tier = "static"
                        reuse_sql = inst if tier else None

        rows, sql, used = None, None, None
        if reuse_sql is not None:
            ok_path = True
            check = tier == "validate" and c.validate_tier
            if check and not db.explain(reuse_sql):
                rec.loud, ok_path = rec.loud + 1, False
                self._penalize(cand, t)
            if ok_path:
                ok, res = db.run(reuse_sql)
                if not ok:
                    rec.loud, ok_path = rec.loud + 1, False
                    self._penalize(cand, t)
                elif check and cand.nz >= 0.8 and is_empty_result(res):
                    rec.sanity, ok_path = 1, False
                    self._penalize(cand, t, 0.5)
                else:
                    sql, rows, used = reuse_sql, res, cand
                    rec.path, rec.reused = tier, True
                    self._reward(cand, t, res)

        if rows is None:  # full LLM reasoning
            r = llm.generate_sql(q.text, db.schema_doc())
            rec.sql_in, rec.sql_out, rec.llm_calls = r.in_tokens, r.out_tokens, rec.llm_calls + 1
            rec.llm_latency += r.latency
            rec.cost += r.cost
            # blank / whitespace-only SQL (e.g. a truncated real-LLM answer) is a FAILED generation:
            # never executed as a zero-row success, never stored in memory
            ok, res = db.run(r.text) if (r.text or "").strip() else (False, None)
            rec.path = "llm"
            if ok:
                sql, rows = r.text, res
                if c.cache != "none":
                    used, rec.param_fail = self._store(t, parsed, vec, sql, rows, db, cand, sim)
            else:
                rows = None

        # response router
        if rows is not None and c.resp_templates and parsed.intent in SIMPLE_INTENTS:
            rec.resp_route = "template"
            _ = template_answer(q.text, rows)
        elif rows is not None:
            r2 = llm.generate_answer(q.text, rows)
            rec.resp_in, rec.resp_out = r2.in_tokens, r2.out_tokens
            rec.llm_calls += 1
            rec.llm_latency += r2.latency
            rec.cost += r2.cost
        self.last_entry = used
        rec.overhead_ms = (time.perf_counter() - t0) * 1000.0
        return rec, rows
