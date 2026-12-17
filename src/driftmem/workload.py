"""DriftBench: a repeated-query text-to-SQL workload with schema/data drift.

A *skeleton* is the structural shape of a question (intent, table, metric, filter column, ...).
A *query* instantiates a skeleton with fresh literal values and one of several paraphrases.
Gold SQL is always generated against the *current* physical schema, so correctness is checked by
executing both the system's SQL and the gold SQL on the drifted database.
"""
from __future__ import annotations

import random
from dataclasses import dataclass

from .db import SchemaState
from .vocab import CAT, COL_NL, METRICS, NUM, TOPN_VALUES

AGG_WORDS = {
    "sum": ["total", "combined"],
    "avg": ["average", "mean"],
    "max": ["highest", "maximum"],
    "min": ["lowest", "minimum"],
}
SQL_AGG = {"sum": "SUM", "avg": "AVG", "max": "MAX", "min": "MIN"}
SWAP = {"sum": "avg", "avg": "sum", "max": "min", "min": "max"}
SIMPLE_INTENTS = {"count", "sum", "avg", "max", "min", "topn"}


@dataclass(frozen=True)
class Skeleton:
    """A question skeleton: intent, slots and SQL builder."""
    intent: str                 # count|sum|avg|max|min|topn|group_count|join_agg
    table: str
    metric: str | None = None   # aggregation / ranking column
    fcol: str | None = None     # filter column (categorical or numeric)
    group: str | None = None    # group_count: grouping col; join_agg: 'category'|'region'
    agg: str | None = None      # join_agg: sum|avg


@dataclass
class Query:
    """One workload query: skeleton, rendered text and slot values."""
    t: int
    skel: Skeleton
    value: object               # filter literal (str for categorical, int for numeric) or None
    n: int | None               # LIMIT for topn
    text: str
    para: int


# ------------------------------------------------------------------ skeletons
def all_skeletons():
    """All 76 question skeletons of DriftBench."""
    sk = []
    for table in ["customers", "products", "orders", "employees"]:
        cats = [c for (t, c) in CAT if t == table]
        nums = [c for (t, c) in NUM if t == table]
        filters = [None] + cats + nums
        for f in filters:
            sk.append(Skeleton("count", table, fcol=f))
        for m in METRICS.get(table, []):
            for intent in ("sum", "avg", "max", "min"):
                for f in filters:
                    if f != m:
                        sk.append(Skeleton(intent, table, metric=m, fcol=f))
            sk.append(Skeleton("topn", table, metric=m))
        for g in cats:
            sk.append(Skeleton("group_count", table, group=g))
    for agg in ("sum", "avg"):
        for g in ("category", "region"):
            for f in (None, "status"):
                sk.append(Skeleton("join_agg", "orders", metric="amount", fcol=f, group=g, agg=agg))
    return sk


# ----------------------------------------------------------------- rendering
COUNT_T = ["How many {tbl} {flt}?", "Count the {tbl} {flt}.", "What is the number of {tbl} {flt}?",
           "Give me the count of {tbl} {flt}."]
AGG_T = ["What is the {aggw} {metric} of {tbl} {flt}?", "Find the {aggw} {metric} across {tbl} {flt}.",
         "Tell me the {aggw} {metric} for {tbl} {flt}.", "Give me the {aggw} {metric} among {tbl} {flt}."]
TOPN_T = ["Show the top {n} {tbl} by {metric}.", "List the {n} {tbl} with the highest {metric}.",
          "Which {n} {tbl} have the largest {metric}?"]
GROUP_T = ["How many {tbl} are there per {g}?", "Break down the number of {tbl} by {g}.",
           "Count the {tbl} for each {g}."]
JOIN_T = ["What is the {aggw} order amount per {gdim}{flt}?", "Break down the {aggw} order amount by {gdim}{flt}.",
          "Show the {aggw} order amount for each {gdim}{flt}."]
CAT_F = ["with {col} {v}", "whose {col} is {v}", "where the {col} equals {v}"]
NUM_F = ["with {col} above {v}", "whose {col} is greater than {v}", "where the {col} exceeds {v}"]
GDIM = {"category": "product category", "region": "customer region"}


def _flt(skel, value, rng, para, prefix=""):
    if skel.fcol is None:
        return ""
    col = COL_NL[skel.fcol]
    pool = CAT_F if any(skel.fcol == c for (_, c) in CAT) else NUM_F
    return prefix + pool[para % len(pool)].format(col=col, v=value)


def render(skel: Skeleton, value, n, para: int, rng: random.Random) -> str:
    """Render a skeleton with concrete slot values into question text."""
    tbl = skel.table
    if skel.intent == "count":
        return COUNT_T[para % 4].format(tbl=tbl, flt=_flt(skel, value, rng, para)).replace(" ?", "?").replace(" .", ".")
    if skel.intent in AGG_WORDS:
        aggw = rng.choice(AGG_WORDS[skel.intent])
        s = AGG_T[para % 4].format(aggw=aggw, metric=COL_NL[skel.metric], tbl=tbl, flt=_flt(skel, value, rng, para))
        return s.replace(" ?", "?").replace(" .", ".")
    if skel.intent == "topn":
        return TOPN_T[para % 3].format(n=n, tbl=tbl, metric=COL_NL[skel.metric])
    if skel.intent == "group_count":
        return GROUP_T[para % 3].format(tbl=tbl, g=COL_NL[skel.group])
    if skel.intent == "join_agg":
        aggw = rng.choice(AGG_WORDS[skel.agg])
        flt = _flt(skel, value, rng, para, prefix=" for orders ") if skel.fcol else ""
        return JOIN_T[para % 3].format(aggw=aggw, gdim=GDIM[skel.group], flt=flt)
    raise ValueError(skel.intent)


# --------------------------------------------------------------------- gold SQL
def _cond(state: SchemaState, table, col, value):
    if any(col == c for (_, c) in CAT):
        return f"{state.col(table, col)} = '{state.literal(table, col, value)}'"
    return f"{state.expr(table, col)} > {value}"


def build_sql(q: Query, state: SchemaState, variant: str | None = None) -> str:
    """SQL for query q against the current physical schema. `variant` injects a plausible LLM mistake."""
    s = q.skel
    T = state.table(s.table)
    intent = s.intent
    metric = s.metric
    flt = s.fcol
    op_flip = False
    if variant == "agg_swap" and intent in SWAP:
        intent = SWAP[intent]
    if variant == "no_filter":
        flt = None
    if variant == "wrong_metric" and metric is not None:
        alts = [m for m in METRICS.get(s.table, []) if m != metric]
        if alts:
            metric = alts[0]
    if variant == "wrong_op":
        op_flip = True

    def cond(table, col, value):
        """Build one SQL filter condition for the current schema state."""
        c = _cond(state, table, col, value)
        return c.replace(" > ", " < ") if op_flip and " > " in c else c

    if intent == "count":
        where = f" WHERE {cond(s.table, flt, q.value)}" if flt else ""
        return f"SELECT COUNT(*) FROM {T}{where}"
    if intent in SQL_AGG:
        where = f" WHERE {cond(s.table, flt, q.value)}" if flt else ""
        return f"SELECT {SQL_AGG[intent]}({state.expr(s.table, metric)}) FROM {T}{where}"
    if intent == "topn":
        e = state.expr(s.table, metric)
        return f"SELECT id, {e} FROM {T} ORDER BY {e} DESC, id ASC LIMIT {q.n}"
    if intent == "group_count":
        g = state.col(s.table, s.group)
        return f"SELECT {g}, COUNT(*) FROM {T} GROUP BY {g} ORDER BY {g}"
    if intent == "join_agg":
        o = state.table("orders")
        amt = f"{o}.{state.col('orders', 'amount')}"
        sc = state.scale.get(("orders", "amount"), 1.0)
        amt = amt if sc == 1.0 else f"{amt}/{sc}"
        agg = SQL_AGG[s.agg]
        if variant == "agg_swap":
            agg = SQL_AGG[SWAP[s.agg]]
        if s.group == "category":
            p = state.table("products")
            g = f"{p}.{state.col('products', 'category')}"
            join = f"JOIN {p} ON {o}.product_id = {p}.id"
        else:
            c = state.table("customers")
            g = f"{c}.{state.col('customers', 'region')}"
            join = f"JOIN {c} ON {o}.customer_id = {c}.id"
        where = ""
        if flt:
            where = f" WHERE {o}.{state.col('orders', 'status')} = '{q.value}'"
        return f"SELECT {g}, {agg}({amt}) FROM {o} {join}{where} GROUP BY {g} ORDER BY {g}"
    raise ValueError(intent)


ERROR_VARIANTS = {
    "count": ["no_filter", "wrong_op"],
    "sum": ["agg_swap", "no_filter", "wrong_metric", "wrong_op"],
    "avg": ["agg_swap", "no_filter", "wrong_metric", "wrong_op"],
    "max": ["agg_swap", "no_filter", "wrong_metric", "wrong_op"],
    "min": ["agg_swap", "no_filter", "wrong_metric", "wrong_op"],
    "topn": [],
    "group_count": [],
    "join_agg": ["agg_swap"],
}


# ----------------------------------------------------------------- workload
def make_workload(seed: int, n: int, zipf: float = 1.0, shift_at=None):
    """Sample n queries. Skeleton popularity ~ Zipf; literals and paraphrases are random.

    `shift_at` (fraction of n, optional): from that point on, the popularity ranking is re-drawn, i.e. what
    users ask about changes (popularity shift). Without it the output is unchanged.
    """
    rng = random.Random(seed * 7919 + 13)
    skels = all_skeletons()
    rng.shuffle(skels)
    weights = [1.0 / (i + 1) ** zipf for i in range(len(skels))]
    skels2 = None
    if shift_at is not None:
        skels2 = list(skels)
        random.Random(seed * 104729 + 7).shuffle(skels2)
    out = []
    for t in range(n):
        pool = skels2 if skels2 is not None and t >= int(shift_at * n) else skels
        sk = rng.choices(pool, weights)[0]
        value = None
        if sk.fcol is not None:
            if any(sk.fcol == c for (_, c) in CAT):
                value = rng.choice([v for (tt, c), vs in CAT.items() if c == sk.fcol for v in vs])
            else:
                value = rng.choice([v for (tt, c), vs in NUM.items() if c == sk.fcol for v in vs])
        nn = rng.choice(TOPN_VALUES) if sk.intent == "topn" else None
        para = rng.randrange(4)
        text = render(sk, value, nn, para, rng)
        out.append(Query(t, sk, value, nn, text, para))
    return out
