"""Adaptive memory repository: entries, SQL templatisation, confidence, decay, invalidation, eviction."""
from __future__ import annotations

import re
from dataclasses import dataclass, field

import numpy as np

STR_LIT = re.compile(r"'([^']*)'")
NUM_LIT = re.compile(r"(?:[<>]=?|=)\s*(\d+(?:\.\d+)?)|LIMIT\s+(\d+)")


@dataclass
class SlotSpec:
    """Describes one slot of a template: kind, whether the physical literal equals the question value, and value bindings."""
    kind: str                       # 'cat' | 'num'
    identity: bool = True           # physical literal == question value (generalises to unseen values)
    bindings: dict = field(default_factory=dict)   # value -> physical literal (non-identity slots)


@dataclass
class Entry:
    """One memory entry: SQL template, structural signature, dependencies and Beta-posterior evidence (s, f)."""
    id: int
    intent: str
    slot_kinds: tuple
    signature: tuple
    sql: str                        # SQL (template with :p{i} placeholders in template mode)
    slots: list
    vec: np.ndarray
    deps: frozenset
    s: float = 1.0                  # (decayed) success evidence
    f: float = 0.0                  # (decayed) failure evidence
    created_t: int = 0
    last_t: int = 0
    reuse: int = 0
    stale: bool = False
    nz: float = 1.0                 # fraction of recent results that were non-empty/non-zero
    suspect: bool = False           # feedback="verify": a thumbs-down forces re-generation before the next reuse

    def decay_to(self, t, half_life):
        """Apply half-life decay to the success/failure evidence up to time ``t``."""
        if half_life and t > self.last_t:
            k = 0.5 ** ((t - self.last_t) / half_life)
            self.s *= k
            self.f *= k

    def posterior(self, a0, b0):
        """Posterior mean success probability under a Beta(a0, b0) prior."""
        return (self.s + a0) / (self.s + self.f + a0 + b0)


def base_kind(k: str) -> str:
    """Base kind of a slot kind string (the part before ':')."""
    return k.split(":")[0]


# ------------------------------------------------------------ templatisation
def instantiate(sql_tpl: str, slots: list, values: list):
    """Fill placeholders with values; returns None if a non-identity slot has no known binding."""
    out = sql_tpl
    for i, (spec, (kind, val)) in enumerate(zip(slots, values)):
        if spec.kind == "cat":
            lit = val if spec.identity else spec.bindings.get(val)
            if lit is None:
                return None
            rep = f"'{lit}'"
        else:
            rep = str(val)
        out = out.replace(f":p{i}", rep)
    return out


def parameterize(sql: str, values: list):
    """Replace literals in `sql` by placeholders aligned with the question's slot values.

    Returns (template, [SlotSpec]) or None when the literals cannot be aligned or the round-trip check fails.
    """
    spans = []
    for m in STR_LIT.finditer(sql):
        spans.append((m.start(), m.end(), "cat", m.group(1)))
    for m in NUM_LIT.finditer(sql):
        g = 1 if m.group(1) is not None else 2
        spans.append((m.start(g), m.end(g), "num", m.group(g)))
    spans.sort()
    if [s[2] for s in spans] != [base_kind(k) for k, _ in values]:
        return None
    specs, tpl = [], sql
    for (st, en, kind, lit), (qk, qv) in zip(spans, values):
        if kind == "num":
            if lit != str(qv):
                return None
            specs.append(SlotSpec("num"))
        else:
            ident = lit == qv
            specs.append(SlotSpec("cat", ident, {} if ident else {qv: lit}))
    # string spans include their quotes, so a placeholder replaces the whole quoted literal
    for i in range(len(spans) - 1, -1, -1):
        st, en, _, _ = spans[i]
        tpl = tpl[:st] + f":p{i}" + tpl[en:]
    if instantiate(tpl, specs, values) != sql:
        return None
    return tpl, specs


IDENT = re.compile(r"[A-Za-z_]\w*")


def extract_deps(sql: str, catalog: dict) -> frozenset:
    """Return the (table, column) pairs a SQL statement depends on; (table, '*') marks table-level use."""
    body = STR_LIT.sub("", sql).lower()
    toks = set(IDENT.findall(body))
    deps = set()
    for t, cols in catalog.items():
        if t.lower() in toks:
            deps.add((t, "*"))
            for c, _, _ in cols:
                if c.lower() in toks:
                    deps.add((t, c))
    return frozenset(deps)


def is_empty_result(rows) -> bool:
    """True if a result is empty or a single all-null/zero row (used by quick validation)."""
    if not isinstance(rows, list) or not rows:
        return True
    if len(rows) == 1:
        return all(c is None or c == 0 for c in rows[0])
    return False


class Memory:
    """Bounded store of entries with candidate lookup, eviction, invalidation and flush."""
    def __init__(self, capacity: int = 50):
        self.capacity = capacity
        self.entries: list[Entry] = []
        self._next = 0
        self.log = {"stored": 0, "replaced": 0, "evicted": 0, "invalidated": 0, "flushed": 0}

    def candidates(self, slot_kinds, signature=None):
        """Entries with the same slot kinds (and structural signature if given)."""
        return [e for e in self.entries
                if e.slot_kinds == slot_kinds and (signature is None or e.signature == signature)]

    def best(self, vec, cands):
        """Most similar candidate to ``vec`` by dot product; returns ``(entry, similarity)``."""
        best, bs = None, -1.0
        for e in cands:
            s = float(np.dot(vec, e.vec))
            if s > bs:
                best, bs = e, s
        return best, bs

    def add(self, entry_kwargs) -> Entry:
        """Add a new entry built from keyword arguments and return it."""
        e = Entry(id=self._next, **entry_kwargs)
        self._next += 1
        self.entries.append(e)
        self.log["stored"] += 1
        return e

    def remove(self, e):
        """Remove an entry if present."""
        if e in self.entries:
            self.entries.remove(e)

    def evict_if_needed(self, t, mode, half_life, a0, b0):
        """Evict entries (LRU or score-based) until the capacity is respected."""
        while len(self.entries) > self.capacity:
            if mode == "lru":
                victim = min(self.entries, key=lambda e: e.last_t)
            else:
                def score(e):
                    """Eviction score: posterior x recency x reuse bonus (lowest is evicted first)."""
                    k = 0.5 ** ((t - e.last_t) / half_life) if half_life else 1.0
                    return e.posterior(a0, b0) * (0.25 + 0.75 * k) * (1 + 0.1 * min(e.reuse, 20))
                victim = min(self.entries, key=score)
            self.entries.remove(victim)
            self.log["evicted"] += 1

    def invalidate(self, changed: set) -> int:
        """Mark entries whose dependencies intersect ``changed`` as stale; return how many."""
        n = 0
        for e in self.entries:
            if not e.stale and e.deps & changed:
                e.stale = True
                n += 1
        self.log["invalidated"] += n
        return n

    def flush(self) -> int:
        """Delete all entries; return how many were removed."""
        n = len(self.entries)
        self.entries.clear()
        self.log["flushed"] += n
        return n
