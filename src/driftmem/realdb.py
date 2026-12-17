"""E9: drift experiment on REAL Spider databases (dev split) with a simulated noisy-oracle LLM.

What is real: the SQLite databases (schemas, data) and the questions / gold SQL come from the Spider dev set.
What is simulated: (i) the LLM (gold SQL rewritten to the current schema + injected mistakes, no API calls),
(ii) the drift events (applied by us to copies of the databases), (iii) the question stream (Zipf popularity,
paraphrases = other Spider dev questions with the same gold SQL, value variants drawn from the real columns).
The question parser (value lookup + synonym map + schema vocabulary) is a lightweight stand-in, as in E1-E7.
"""
from __future__ import annotations

import json
import random
import re
import sqlite3
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass, field
from pathlib import Path

from .agent import Agent
from .db import DriftDB, SchemaState
from .llm import (ANSWER_PROMPT, SYSTEM_PROMPT, LLMResult, count_tokens, format_rows, template_answer)
from .memory import NUM_LIT, STR_LIT
from .nlp import Parsed
from .runner import same_result, summarize

# ---------------------------------------------------------------------------------------------- SQL utils
BAD = re.compile(r"\b(intersect|union|except|like|having|between|exists|case|is\s+null|is\s+not\s+null)\b|\bin\s*\(", re.I)
IDENT_OK = re.compile(r"^[A-Za-z_]\w*$")


def norm_sql(sql: str) -> str:
    """Normalise SQL (case, whitespace, quoting) for comparison."""
    s = sql.strip().rstrip(";").strip()
    s = re.sub(r'"([^"]*)"', lambda m: "'" + m.group(1).replace("'", "''") + "'", s)
    return re.sub(r"\s+", " ", s)


def literal_spans(sql: str):
    """[(start, end, kind, text)] for string literals (with quotes) and numeric literals after =,<,> or LIMIT."""
    spans = [(m.start(), m.end(), "cat", m.group(1)) for m in STR_LIT.finditer(sql)]
    for m in NUM_LIT.finditer(sql):
        g = 1 if m.group(1) is not None else 2
        st, en = m.start(g), m.end(g)
        if any(a <= st < b for a, b, _, _ in spans):
            continue
        spans.append((st, en, "num", m.group(g)))
    spans.sort()
    return spans


def skeleton_key(sql: str, spans) -> str:
    """Key identifying a SQL skeleton after literal parameterisation."""
    out = sql
    for st, en, _, _ in reversed(spans):
        out = out[:st] + "?" + out[en:]
    return out


def fill_skeleton(key: str, kinds, values) -> str:
    """Fill a skeleton's placeholders with concrete literals."""
    parts = key.split("?")
    out = parts[0]
    for kind, v, rest in zip(kinds, values, parts[1:]):
        out += ("'" + v.replace("'", "''") + "'" if kind == "cat" else v) + rest
    return out


def rewrite_sql(sql: str, state: SchemaState) -> str:
    """Rewrite a gold SQL written against the ORIGINAL schema so it is valid (and means the same thing) on the drifted DB."""
    for (lt, lc), mapping in state.recode.items():
        pat = re.compile(r"((?:\b\w+\.)?\b" + re.escape(lc) + r"\b\s*(?:=|!=|<>)\s*)'((?:[^']|'')*)'", re.I)
        sql = pat.sub(lambda m: m.group(1) + "'" + str(mapping.get(m.group(2), m.group(2))).replace("'", "''") + "'", sql)
    parts = re.split(r"('(?:[^']|'')*')", sql)
    for i in range(0, len(parts), 2):
        seg = parts[i]
        for (lt, lc), s in state.scale.items():
            pc = state.col(lt, lc)
            seg = re.sub(r"((?:\b\w+\.)?)\b" + re.escape(lc) + r"\b",
                         lambda m, pc=pc, s=s: f"({m.group(1)}{pc}/{s})", seg, flags=re.I)
        for (lt, lc), pc in state.columns.items():
            if (lt, lc) in state.scale:
                continue
            seg = re.sub(r"\b" + re.escape(lc) + r"\b", pc, seg, flags=re.I)
        for lt, pt in state.tables.items():
            seg = re.sub(r"\b" + re.escape(lt) + r"\b", pt, seg, flags=re.I)
        parts[i] = seg
    return "".join(parts)


_AGG_SWAP = [("MAX(", "MIN("), ("MIN(", "MAX("), ("AVG(", "SUM("), ("SUM(", "AVG(")]


def mutate_sql(sql: str, rng: random.Random) -> str:
    """Plausible LLM mistakes: swapped aggregate, flipped comparison, dropped LIMIT."""
    opts = []
    for a, b in _AGG_SWAP:
        if a in sql.upper():
            opts.append(lambda s, a=a, b=b: re.sub(re.escape(a), b, s, count=1, flags=re.I))
    if re.search(r"\s>\s", sql):
        opts.append(lambda s: re.sub(r"\s>\s", " < ", s, count=1))
    elif re.search(r"\s<\s", sql):
        opts.append(lambda s: re.sub(r"\s<\s", " > ", s, count=1))
    if re.search(r"\s=\s'", sql):
        opts.append(lambda s: re.sub(r"\s=\s'", " != '", s, count=1))
    if re.search(r"\sLIMIT\s+\d+", sql, re.I):
        opts.append(lambda s: re.sub(r"\sLIMIT\s+\d+", "", s, count=1, flags=re.I))
    return rng.choice(opts)(sql) if opts else sql


# ------------------------------------------------------------------------------------------------- the DB
def _affinity(t: str) -> str:
    t = (t or "").upper()
    if "INT" in t:
        return "INTEGER"
    if any(k in t for k in ("REAL", "FLOA", "DOUB", "NUM", "DEC")):
        return "REAL"
    return "TEXT"


class RealDB(DriftDB):
    """An in-memory copy of a Spider SQLite database with the same drift API as DriftDB."""

    def __init__(self, path, value_cols=()):
        self.seed, self.rng = 0, random.Random(0)
        self.conn = sqlite3.connect(":memory:")
        src = sqlite3.connect(f"file:{Path(path).as_posix()}?mode=ro", uri=True)
        src.text_factory = lambda b: b.decode("utf-8", "replace")
        src.backup(self.conn)
        src.close()
        self.conn.text_factory = lambda b: b.decode("utf-8", "replace")
        self.state = SchemaState()
        self.events = []
        self.value_cols = list(value_cols)      # (logical table, logical col) whose values are shown in the prompt

    def catalog(self):
        """Table/column catalogue of the current schema."""
        out = {}
        for (t,) in self.conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"):
            out[t] = [(r[1], _affinity(r[2]), bool(r[5])) for r in self.conn.execute(f"PRAGMA table_info({t})")]
        return out

    def schema_doc(self) -> str:
        """Schema document (CREATE statements) used in LLM prompts."""
        lines = [f"TABLE {t} (" + ", ".join(f"{c} {ty}" for c, ty, _ in cols) + ")" for t, cols in self.catalog().items()]
        for lt, lc in self.value_cols:
            pt, pc = self.state.table(lt), self.state.col(lt, lc)
            vals = [r[0] for r in self.conn.execute(f"SELECT DISTINCT {pc} FROM {pt} WHERE {pc} IS NOT NULL LIMIT 12")]
            lines.append(f"-- {pt}.{pc} values: " + ", ".join(f"'{v}'" for v in vals))
        for (lt, lc), s in self.state.scale.items():
            lines.append(f"-- NOTE: {self.state.table(lt)}.{self.state.col(lt, lc)} is stored in 1/{int(s)} units; divide by {s} for the base unit")
        for (lt, lc), rec in self.state.recode.items():
            lines.append("-- NOTE: coded values: " + ", ".join(f"{k}->{v}" for k, v in rec.items()))
        return "\n".join(lines)


# --------------------------------------------------------------------------------- skeletons / workload
@dataclass
class Slot:
    """One literal slot of a real-database skeleton."""
    kind: str              # cat | num
    table: str | None      # logical table / column the literal is compared with (None for LIMIT)
    col: str | None
    pool: list = field(default_factory=list)   # candidate replacement values (text)


@dataclass
class Phrasing:
    """One natural-language phrasing of a skeleton with its slot values."""
    question: str
    lits: list             # original literal texts, in SQL order
    spans: list            # (start, end) of each literal inside the question


@dataclass
class RSkel:
    """A real-database question skeleton (gold SQL template plus phrasings)."""
    id: int
    key: str
    kinds: list
    slots: list
    phrasings: list
    intent: str = "other"


@dataclass
class RSkelRef:
    """Reference to a skeleton inside a workload."""
    intent: str
    id: int


@dataclass
class RQuery:
    """One workload query on a real database."""
    t: int
    text: str
    sql: str               # gold SQL against the ORIGINAL (logical) schema
    skel: RSkelRef


def _alias_map(sql):
    amap = {}
    for tab, al in re.findall(r"\b(?:from|join)\s+(\w+)(?:\s+as\s+(\w+))?", sql, re.I):
        amap[tab.lower()] = tab
        if al:
            amap[al.lower()] = tab
    return amap


def _resolve(sql, start, catalog_cols, kind):
    """Which (table, column) is the literal at `start` compared with? (None, None) for LIMIT / unresolved."""
    before = sql[:start]
    if kind == "num" and re.search(r"limit\s*$", before, re.I):
        return None, None
    m = re.search(r"(?:(\w+)\.)?(\w+)\s*(?:=|!=|<>|<=|>=|<|>)\s*$", before)
    if not m:
        return None, None
    qual, col = m.group(1), m.group(2)
    amap = _alias_map(sql)
    tabs = [amap[qual.lower()]] if qual and qual.lower() in amap else list(dict.fromkeys(amap.values()))
    for t in tabs:
        for c in catalog_cols.get(t.lower(), []):
            if c.lower() == col.lower():
                return t, c
    return None, None


def _find_lit(question: str, text: str):
    m = re.search(r"(?<![\w.])" + re.escape(text) + r"(?![\w])", question, re.I)
    return (m.start(), m.end()) if m else None


def _intent_of(question):
    w = set(re.findall(r"[a-z]+", question.lower()))
    for words, name in ((COUNT_W, "count"), (AVG_W, "avg"), (SUM_W, "sum"), (MAX_W, "max"), (MIN_W, "min")):
        if w & words:
            return name
    return "list"


def build_skeletons(conn, dev_items, catalog_cols, max_pool=300, stats=None):
    """Turn Spider dev (question, gold SQL) pairs for ONE database into templatable skeletons."""
    stats = stats if stats is not None else Counter()
    groups: dict[str, RSkel] = {}
    for it in dev_items:
        sql = norm_sql(it["query"])
        stats["dev_questions"] += 1
        if sql.lower().count("select") != 1 or BAD.search(sql):
            stats["unsupported_sql"] += 1
            continue
        spans = literal_spans(sql)
        try:
            rows = conn.execute(sql).fetchmany(200)
        except sqlite3.Error:
            stats["gold_error"] += 1
            continue
        if not rows or (len(rows) == 1 and all(c in (None, 0) for c in rows[0])):
            stats["gold_empty"] += 1
            continue
        lits = [s[3] for s in spans]
        q_spans = []
        for lit in lits:
            sp = _find_lit(it["question"], lit)
            if sp is None:
                break
            q_spans.append(sp)
        else:
            if any(a[1] > b[0] and a[0] < b[1] for i, a in enumerate(q_spans) for b in q_spans[i + 1:]):
                stats["literal_overlap"] += 1
                continue
            key = skeleton_key(sql, spans)
            kinds = [s[2] for s in spans]
            sk = groups.get(key)
            if sk is None:
                slots = []
                for st, en, kind, text in spans:
                    t, c = _resolve(sql, st, catalog_cols, kind)
                    slots.append(Slot(kind, t, c))
                sk = groups[key] = RSkel(len(groups), key, kinds, slots, [], _intent_of(it["question"]))
            sk.phrasings.append(Phrasing(it["question"], lits, q_spans))
            stats["kept_questions"] += 1
            continue
        stats["literal_not_in_question"] += 1
    # value pools from the real columns
    for sk in groups.values():
        for slot, i in zip(sk.slots, range(len(sk.slots))):
            orig = [p.lits[i] for p in sk.phrasings]
            pool = []
            if slot.kind == "num" and slot.col is None:
                pool = ["1", "2", "3", "4", "5"]
            elif slot.table and slot.col:
                if slot.kind == "cat":
                    q = f"SELECT DISTINCT {slot.col} FROM {slot.table} WHERE {slot.col} IS NOT NULL LIMIT {max_pool}"
                    pool = [str(r[0]) for r in conn.execute(q) if isinstance(r[0], str) and "'" not in r[0]]
                else:
                    q = f"SELECT DISTINCT {slot.col} FROM {slot.table} WHERE {slot.col} IS NOT NULL ORDER BY {slot.col} LIMIT 400"
                    vals = [r[0] for r in conn.execute(q) if isinstance(r[0], (int, float))]
                    step = max(1, len(vals) // 40)
                    pool = [str(int(v)) if float(v).is_integer() else repr(v) for v in vals[::step]]
            slot.pool = list(dict.fromkeys(orig + pool))
    return list(groups.values())


def compose(sk: RSkel, ph: Phrasing, values):
    """Question text and gold SQL for a skeleton + phrasing + literal values."""
    sql = fill_skeleton(sk.key, sk.kinds, values)
    if list(values) == list(ph.lits):
        return ph.question, sql
    q = ph.question
    for (st, en), v in sorted(zip(ph.spans, values), key=lambda x: -x[0][0]):
        q = q[:st] + v + q[en:]
    return q, sql


def make_real_workload(skels, seed, n, p_orig=0.35):
    """Build a Zipf-popularity workload from a database spec's skeletons."""
    rng = random.Random(seed * 7919 + 13)
    order = list(skels)
    rng.shuffle(order)
    weights = [1.0 / (r + 1) for r in range(len(order))]    # Zipf(1.0) popularity
    out = []
    for t in range(n):
        sk = rng.choices(order, weights)[0]
        ph = rng.choice(sk.phrasings)
        if not sk.slots or rng.random() < p_orig:
            vals = list(ph.lits)
        else:
            vals = [rng.choice(s.pool) for s in sk.slots]
        q, sql = compose(sk, ph, vals)
        out.append(RQuery(t, q, sql, RSkelRef(sk.intent, sk.id)))
    return out


# ------------------------------------------------------------------------------------- the question parser
COUNT_W = {"count", "number", "many", "total_count"}
AVG_W = {"average", "mean", "avg"}
SUM_W = {"sum", "total", "combined"}
MAX_W = {"maximum", "highest", "largest", "greatest", "most", "oldest", "longest", "biggest", "max", "latest", "heaviest"}
MIN_W = {"minimum", "lowest", "smallest", "least", "youngest", "shortest", "fewest", "min", "earliest"}
SYN = {}
for _ws, _c in ((COUNT_W, "count"), (AVG_W, "avg"), (SUM_W, "sum"), (MAX_W, "max"), (MIN_W, "min")):
    for _w in _ws:
        SYN[_w] = _c
STOPW = set("the a an of in and is are what which who whom how do does for to with that have has show list give me find return tell "
            "display all whose their there be as on from at it its this these those can you please i we us name names".split())
AGG_CONCEPTS = {"count", "avg", "sum", "max", "min"}


def _norm_word(w: str) -> str:
    w = w.lower()
    return w[:-1] if len(w) > 3 and w.endswith("s") and not w.endswith("ss") else w


def _toks(text):
    return re.findall(r"[A-Za-z0-9_]+(?:\.\d+)?", text)


def schema_vocab(catalog_cols):
    """Collect schema identifiers used to ground question parsing."""
    terms = set()
    for t, cols in catalog_cols.items():
        for name in [t, *cols]:
            for w in re.split(r"[_\W]+", name):
                if len(w) > 1:
                    terms.add(_norm_word(w))
    return terms - STOPW - set(SYN)


class RealParser:
    """Slot extraction by database-value lookup (+ numbers), intent, concept tokens and structural signature."""

    def __init__(self, lookup: dict, vocab: set):
        self.lookup, self.vocab = lookup, vocab

    def __call__(self, text: str) -> Parsed:
        toks = _toks(text)
        low = [t.lower() for t in toks]
        slots, out, i = [], [], 0
        while i < len(toks):
            hit = None
            for n in range(min(5, len(toks) - i), 0, -1):
                key = " ".join(low[i:i + n])
                if key in self.lookup:
                    hit = (n, self.lookup[key])
                    break
            if hit:
                n, (col, canon) = hit
                slots.append((f"cat:{col}", canon))
                out.append(f"<cat:{col}>")
                i += n
            elif re.fullmatch(r"\d+(?:\.\d+)?", toks[i]):
                slots.append(("num", toks[i]))
                out.append("<num>")
                i += 1
            else:
                out.append(low[i])
                i += 1
        concepts = [SYN.get(w, _norm_word(w)) if not w.startswith("<") else w for w in out if w not in STOPW]
        aggs = [SYN[w] for w in out if w in SYN]
        intent = aggs[0] if aggs else "list"
        if {"each", "per", "group"} & set(out):
            intent += "+grp"
        if {"sorted", "order", "descending", "ascending"} & set(out):
            intent += "+ord"
        terms = [_norm_word(w) for w in out if not w.startswith("<") and _norm_word(w) in self.vocab]
        concepts.append(f"I:{intent}")
        return Parsed(text, " ".join(out), slots, intent, concepts, (intent,) + tuple(terms) + tuple(aggs))


def build_lookup(skels, conn, catalog_cols):
    """Build value lookup tables for categorical literals of a real database."""
    lookup = {}
    for sk in skels:
        for slot in sk.slots:
            if slot.kind != "cat" or not slot.col:
                continue
            for v in slot.pool:
                key = " ".join(w.lower() for w in _toks(v))
                if len(key) >= 2 and key not in STOPW and key not in lookup:
                    lookup[key] = (slot.col, v)
    return lookup


# ----------------------------------------------------------------------------- drift planning and gold
def _tokens(s):
    return set(re.findall(r"[a-z_][a-z0-9_]*", s.lower()))


def plan_drift(conn_db: RealDB, skels, n):
    """Choose targets by workload usage and return a drift schedule (same shape as db.default_drift_schedule)."""
    cat = conn_db.catalog()
    names = defaultdict(list)
    for t, cols in cat.items():
        for c, ty, pk in cols:
            names[c.lower()].append(t)
    tabs_l = {t.lower() for t in cat}
    use_c, use_t = Counter(), Counter()
    for sk in skels:
        tk = _tokens(sk.key)
        for t in cat:
            if t.lower() in tk:
                use_t[t] += 1
        for c in names:
            if c in tk:
                use_c[c] += 1
    ok = lambda c, ty, pk: (IDENT_OK.match(c) and len(names[c.lower()]) == 1 and c.lower() not in tabs_l
                            and not pk and c.lower() != "id" and not c.lower().endswith("id"))
    cols = [(t, c, ty) for t, cc in cat.items() for c, ty, pk in cc if ok(c, ty, pk) and use_c[c.lower()] >= 1]
    chosen = {}
    # unit change: numeric, most used, not year-like
    cand = sorted([x for x in cols if x[2] in ("INTEGER", "REAL") and "year" not in x[1].lower()],
                  key=lambda x: -use_c[x[1].lower()])
    if cand:
        chosen["unit"] = cand[0]
    # value recode: low-cardinality text column that is filtered on by string literals
    lit_cols = {(s.table.lower(), s.col.lower()) for sk in skels for s in sk.slots if s.kind == "cat" and s.col and s.table}
    rec = []
    for t, c, ty in cols:
        if ty != "TEXT" or (t.lower(), c.lower()) not in lit_cols or any(x[:2] == (t, c) for x in chosen.values()):
            continue
        vals = [r[0] for r in conn_db.conn.execute(f"SELECT DISTINCT {c} FROM {t}")]
        if 2 <= len(vals) <= 12 and all(isinstance(v, str) and "'" not in v for v in vals):
            rec.append((use_c[c.lower()], t, c, ty, vals))
    if rec:
        rec.sort(key=lambda x: -x[0])
        _, t, c, ty, vals = rec[0]
        chosen["recode"] = (t, c, ty)
        chosen["recode_map"] = {v: f"V{i:02d}" for i, v in enumerate(sorted(vals))}
    taken = {(x[0], x[1]) for k, x in chosen.items() if k in ("unit", "recode")}
    cand = sorted([x for x in cols if (x[0], x[1]) not in taken], key=lambda x: -use_c[x[1].lower()])
    if cand:
        chosen["rename"] = cand[0]
    tcand = sorted([t for t in cat if IDENT_OK.match(t) and use_t[t] >= 1], key=lambda t: -use_t[t])
    if tcand:
        chosen["table"] = tcand[0]
    f = lambda x, off=0: int(x * n) + off
    sched = []
    first = tcand[0] if tcand else next(iter(cat))
    sched.append((f(0.15, 3), "add_column", {"lt": first, "name": "notes"}))
    if "unit" in chosen:
        t, c, _ = chosen["unit"]
        sched.append((f(0.25, 7), "unit_change", {"lt": t, "lc": c, "factor": 100.0}))
    if "rename" in chosen:
        t, c, _ = chosen["rename"]
        sched.append((f(0.40, 13), "rename_column", {"lt": t, "lc": c, "new": f"new_{c}"}))
    if "recode" in chosen:
        t, c, _ = chosen["recode"]
        sched.append((f(0.55, 4), "value_recode", {"lt": t, "lc": c, "mapping": chosen["recode_map"]}))
    sched.append((f(0.65, 11), "add_column", {"lt": first, "name": "flag"}))
    if "table" in chosen:
        sched.append((f(0.80, 17), "rename_table", {"lt": chosen["table"], "new": f"{chosen['table']}_v2"}))
    sched.sort(key=lambda x: x[0])
    return sched, chosen


def drop_unrewritable(path, skels, sched):
    """Keep only skeletons whose gold SQL still executes after every drift stage (rewriter limitations)."""
    db = RealDB(path)
    alive = {sk.id: sk for sk in skels}

    def check():
        """Drop skeletons whose rewritten gold SQL no longer executes on the current schema."""
        for sk in list(alive.values()):
            ph = sk.phrasings[0]
            ok, rows = db.run(rewrite_sql(fill_skeleton(sk.key, sk.kinds, ph.lits), db.state))
            if not ok:
                del alive[sk.id]
    check()
    for _, name, kw in sched:
        db.apply(name, kw)
        check()
    return [sk for sk in skels if sk.id in alive], len(skels) - len(alive)


# ------------------------------------------------------------------------------------ oracle LLM + run
class RealOracleLLM:
    """Noisy oracle: rewrites the gold SQL to the CURRENT schema, with probability p_err injects a mistake."""

    def __init__(self, db: RealDB, seed: int, p_err: float):
        self.db, self.seed, self.p_err = db, seed, p_err
        self._q, self._attempt = None, 0

    def bind(self, q):
        """Set the query the oracle answers next (resets the retry counter)."""
        self._q, self._attempt = q, 0

    def generate_sql(self, question, schema_doc):
        """Rewrite the gold SQL to the current schema, inject a mistake with probability p_err, and model token usage."""
        q = self._q
        rng = random.Random(hash((self.seed, q.t, self._attempt)) & 0xFFFFFFFF)
        self._attempt += 1
        sql = rewrite_sql(q.sql, self.db.state)
        if rng.random() < self.p_err:
            sql = mutate_sql(sql, rng)
        prompt = f"{SYSTEM_PROMPT}\n{schema_doc}\nQuestion: {question}\nSQL:"
        return LLMResult(sql, count_tokens(prompt), count_tokens(sql))

    def generate_answer(self, question, rows):
        """Template answer with modelled token usage."""
        body = format_rows(rows)
        prompt = f"{ANSWER_PROMPT}\nQuestion: {question}\nResult: {body}\nAnswer:"
        answer = template_answer(question, rows) if rows else "No matching rows were found."
        return LLMResult(answer, count_tokens(prompt), count_tokens(answer) + 12)


@dataclass
class DBSpec:
    """Specification of a benchmark database: path, skeletons and drift plan."""
    db_id: str
    path: str
    skels: list
    sched: list
    parser: RealParser
    value_cols: list
    info: dict = field(default_factory=dict)


def load_bird_dev(path) -> list:
    """BIRD dev.json -> Spider-style items (db_id, question, query). The 'evidence' hint is NOT appended to the question
    (so a literal only counts as extractable if it is written in the question itself). Backtick-quoted identifiers are
    unquoted when they are plain identifiers; items with other quoted identifiers are kept as is (and later rejected)."""
    items = []
    for it in json.load(open(path, encoding="utf8")):
        sql = it["SQL"]
        names = re.findall(r"`([^`]*)`", sql)
        if all(IDENT_OK.match(x) for x in names):
            sql = sql.replace("`", "")
        items.append({"db_id": it["db_id"], "question": it["question"], "query": sql,
                      "difficulty": it.get("difficulty"), "question_id": it.get("question_id")})
    return items


def load_spec(db_id, root: Path, dev, n_ref=800, db_subdir="database") -> DBSpec | None:
    """Load a database spec (Spider or BIRD) from the local data directory."""
    path = Path(root) / db_subdir / db_id / f"{db_id}.sqlite"
    db = RealDB(path)
    cat = db.catalog()
    if not all(IDENT_OK.match(t) and all(IDENT_OK.match(c) for c, _, _ in cols) for t, cols in cat.items()):
        return None
    cols = {t.lower(): [c for c, _, _ in cc] for t, cc in cat.items()}
    stats = Counter()
    skels = build_skeletons(db.conn, [d for d in dev if d["db_id"] == db_id], cols, stats=stats)
    canon_t = {t.lower(): t for t in cat}
    canon_c = {(t.lower(), c.lower()): c for t, cc in cat.items() for c, _, _ in cc}
    for i, sk in enumerate(skels):
        sk.id = i
        for sl in sk.slots:           # use the catalog's spelling of table / column names
            if sl.table and sl.col:
                sl.col = canon_c.get((sl.table.lower(), sl.col.lower()), sl.col)
                sl.table = canon_t.get(sl.table.lower(), sl.table)
    sched, chosen = plan_drift(db, skels, n_ref)
    skels, dropped = drop_unrewritable(path, skels, sched)
    parser = RealParser(build_lookup(skels, db.conn, cols), schema_vocab(cols))
    vcols = sorted({(s.table, s.col) for sk in skels for s in sk.slots if s.kind == "cat" and s.col and s.table})
    info = {"tables": len(cat), "skeletons": len(skels), "dropped_by_rewriter": dropped, **dict(stats),
            "paraphrased_skeletons": sum(len(sk.phrasings) > 1 for sk in skels),
            "drift_targets": {k: (v if not isinstance(v, dict) else "map") for k, v in chosen.items()}}
    return DBSpec(db_id, str(path), skels, sched, parser, vcols, info)


_GOLD: dict = {}


def real_gold(spec: DBSpec, seed, n, wl):
    """Gold answer rows for a query on the current (possibly drifted) schema."""
    key = (spec.db_id, seed, n)
    if key in _GOLD:
        return _GOLD[key]
    db = RealDB(spec.path, spec.value_cols)
    by_t = defaultdict(list)
    for t, name, kw in plan_at(spec, n):
        by_t[t].append((name, kw))
    out = []
    for t, q in enumerate(wl):
        for name, kw in by_t.get(t, []):
            db.apply(name, kw)
        out.append(db.run(rewrite_sql(q.sql, db.state)))
    _GOLD[key] = out
    return out


def plan_at(spec: DBSpec, n):
    """Rescale the reference schedule (planned for n_ref) to n queries."""
    return spec.sched if n == 800 else [(int(t * n / 800.0), nm, kw) for t, nm, kw in spec.sched]


def same_result_unordered(a, b) -> bool:
    """Result equality ignoring row order (used when the gold SQL has no ORDER BY)."""
    if not isinstance(a, list) or not isinstance(b, list) or len(a) != len(b):
        return False
    key = lambda r: tuple(round(x, 6) if isinstance(x, float) else x for x in r)
    try:
        return same_result(sorted(a, key=lambda r: repr(key(r))), sorted(b, key=lambda r: repr(key(r))))
    except TypeError:
        return False


def lenient_equal(a, b) -> bool:
    """Row order, column order, duplicates and float rounding ignored (set of rows, values sorted inside a row)."""
    if not isinstance(a, list) or not isinstance(b, list):
        return False
    cell = lambda x: str(round(x, 4)) if isinstance(x, float) else str(x)
    f = lambda rows: {tuple(sorted(cell(x) for x in r)) for r in rows}
    return f(a) == f(b)


def run_real_system(cfg, spec: DBSpec, seed: int, n: int = 800, p_err: float = 0.05, fb_rate: float = 0.2,
                    llm_factory=None, lenient_order: bool = False, report_lenient: bool = False):
    """llm_factory(db, seed, p_err) -> backend replaces the simulated oracle (used by the real-LLM runner).
    lenient_order: compare row sets unordered when the gold SQL has no ORDER BY (real LLMs pick their own order)."""
    db = RealDB(spec.path, spec.value_cols)
    wl = make_real_workload(spec.skels, seed, n)
    sched = plan_at(spec, n)
    by_t = defaultdict(list)
    for t, name, kw in sched:
        by_t[t].append((name, kw))
    gold = real_gold(spec, seed, n, wl)
    llm = llm_factory(db, seed, p_err) if llm_factory else RealOracleLLM(db, seed, p_err)
    agent = Agent(cfg, parse_fn=spec.parser)
    fb_rng = random.Random(seed * 31 + 5)
    recs, events, len_ok = [], [], []
    for t, q in enumerate(wl):
        for name, kw in by_t.get(t, []):
            db.apply(name, kw)
            events.append((t, name))
        gold_ok, gold_rows = gold[t]
        llm.bind(q)
        rec, rows = agent.step(t, q, db, llm)
        if lenient_order and not re.search(r"\border\s+by\b", q.sql, re.I):
            rec.correct = bool(gold_ok and same_result_unordered(rows, gold_rows))
        else:
            rec.correct = bool(gold_ok and same_result(rows, gold_rows))
        len_ok.append(bool(gold_ok and lenient_equal(rows, gold_rows)))
        if fb_rng.random() < fb_rate:
            agent.feedback(rec.correct)
        recs.append(rec)
    rows_out = [asdict(r) for r in recs]
    summ = summarize(rows_out, events, agent, cfg.poll)
    if report_lenient:   # extra (non-default) columns: lenient EX and lenient wrong-reuse per query
        summ["ex_lenient"] = sum(len_ok) / max(len(len_ok), 1)
        summ["wrong_reuse_lenient_per_q"] = sum(1 for r, ok in zip(rows_out, len_ok) if r["reused"] and not ok) / max(len(rows_out), 1)
    return rows_out, summ, {"mem_log": dict(agent.mem.log), "events": events}
