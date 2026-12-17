"""SQLite database with injectable schema/data drift and column-level fingerprints."""
from __future__ import annotations

import hashlib
import math
import random
import sqlite3
from dataclasses import dataclass, field

from .vocab import CAT


@dataclass
class SchemaState:
    """Maps logical (benchmark) names to the *current* physical names/semantics."""

    tables: dict = field(default_factory=dict)    # logical table -> physical table
    columns: dict = field(default_factory=dict)   # (logical table, logical col) -> physical col
    scale: dict = field(default_factory=dict)     # (lt, lc) -> divisor to convert physical -> logical unit
    recode: dict = field(default_factory=dict)    # (lt, lc) -> {logical value: physical value}

    def table(self, lt):
        """Physical name of the logical table ``t`` under the current drift state."""
        return self.tables.get(lt, lt)

    def col(self, lt, lc):
        """Physical name of the logical column ``c`` of table ``t`` under the current drift state."""
        return self.columns.get((lt, lc), lc)

    def expr(self, lt, lc):
        """Column expression expressed in logical units."""
        pc = self.col(lt, lc)
        s = self.scale.get((lt, lc), 1.0)
        return pc if s == 1.0 else f"{pc}/{s}"

    def literal(self, lt, lc, value):
        """Map a logical categorical value to the literal stored in the database after any value recode."""
        return self.recode.get((lt, lc), {}).get(value, value)


DDL = {
    "customers": "CREATE TABLE customers (id INTEGER PRIMARY KEY, name TEXT, region TEXT, segment TEXT, signup_year INTEGER)",
    "products": "CREATE TABLE products (id INTEGER PRIMARY KEY, name TEXT, category TEXT, price REAL)",
    "orders": "CREATE TABLE orders (id INTEGER PRIMARY KEY, customer_id INTEGER, product_id INTEGER, quantity INTEGER, amount REAL, order_year INTEGER, status TEXT)",
    "employees": "CREATE TABLE employees (id INTEGER PRIMARY KEY, name TEXT, department TEXT, salary REAL, hire_year INTEGER)",
}


class DriftDB:
    """SQLite database with injectable schema/data drift (renames, unit change, value recode, new column, growth)."""
    def __init__(self, seed: int, n_orders: int = 4000):
        self.seed = seed
        self.rng = random.Random(seed)
        self.conn = sqlite3.connect(":memory:")
        self.state = SchemaState()
        self.events: list[tuple[str, dict]] = []
        self._build(n_orders)

    # ------------------------------------------------------------------ build
    def _build(self, n_orders):
        c = self.conn
        for ddl in DDL.values():
            c.execute(ddl)
        r = self.rng
        regions, segs = CAT[("customers", "region")], CAT[("customers", "segment")]
        cats = CAT[("products", "category")]
        stats = CAT[("orders", "status")]
        deps = CAT[("employees", "department")]
        c.executemany("INSERT INTO customers VALUES (?,?,?,?,?)",
                      [(i, f"cust{i}", r.choice(regions), r.choice(segs), r.randint(2014, 2024)) for i in range(1, 301)])
        prices = {}
        rows = []
        for i in range(1, 81):
            prices[i] = round(r.uniform(5, 500), 2)
            rows.append((i, f"prod{i}", r.choice(cats), prices[i]))
        c.executemany("INSERT INTO products VALUES (?,?,?,?)", rows)
        c.executemany("INSERT INTO employees VALUES (?,?,?,?,?)",
                      [(i, f"emp{i}", r.choice(deps), float(r.randint(30000, 150000)), r.randint(2005, 2024))
                       for i in range(1, 121)])
        self._prices = prices
        self._next_order = 1
        self._add_orders(n_orders)
        c.commit()

    def _add_orders(self, n):
        r = self.rng
        stats = CAT[("orders", "status")]
        scale = self.state.scale.get(("orders", "amount"), 1.0)
        tbl = self.state.table("orders")
        acol = self.state.col("orders", "amount")
        rows = []
        for _ in range(n):
            pid = r.randint(1, 80)
            q = r.randint(1, 10)
            amt = round(self._prices[pid] * q * r.uniform(0.7, 1.1), 2) * scale
            rows.append((self._next_order, r.randint(1, 300), pid, q, amt, r.randint(2019, 2024), r.choice(stats)))
            self._next_order += 1
        # explicit column list so added/renamed columns do not break the insert
        cols = ["id", "customer_id", "product_id", "quantity", acol, "order_year", "status"]
        self.conn.executemany(f"INSERT INTO {tbl} ({','.join(cols)}) VALUES (?,?,?,?,?,?,?)", rows)
        self.conn.commit()

    # ------------------------------------------------------------- execution
    def run(self, sql: str, limit: int = 200):
        """Execute ``sql``; returns ``(True, rows)`` or ``(False, error message)``."""
        try:
            cur = self.conn.execute(sql)
            return True, cur.fetchmany(limit)
        except sqlite3.Error as e:
            return False, str(e)

    def explain(self, sql: str) -> bool:
        """True if ``sql`` compiles against the current schema (EXPLAIN QUERY PLAN succeeds)."""
        try:
            self.conn.execute("EXPLAIN QUERY PLAN " + sql).fetchall()
            return True
        except sqlite3.Error:
            return False

    # ----------------------------------------------------------------- drift
    def rename_column(self, lt, lc, new):
        """Rename a column (loud drift: old SQL fails)."""
        pt, pc = self.state.table(lt), self.state.col(lt, lc)
        self.conn.execute(f"ALTER TABLE {pt} RENAME COLUMN {pc} TO {new}")
        self.state.columns[(lt, lc)] = new
        self.events.append(("rename_column", {"table": lt, "col": lc, "new": new}))

    def rename_table(self, lt, new):
        """Rename a table (loud drift: old SQL fails)."""
        pt = self.state.table(lt)
        self.conn.execute(f"ALTER TABLE {pt} RENAME TO {new}")
        self.state.tables[lt] = new
        self.events.append(("rename_table", {"table": lt, "new": new}))

    def unit_change(self, lt, lc, factor=100.0):
        """Rescale a numeric column (silent drift: old SQL still runs but returns different values)."""
        pt, pc = self.state.table(lt), self.state.col(lt, lc)
        self.conn.execute(f"UPDATE {pt} SET {pc} = {pc} * {factor}")
        self.conn.commit()
        self.state.scale[(lt, lc)] = self.state.scale.get((lt, lc), 1.0) * factor
        self.events.append(("unit_change", {"table": lt, "col": lc}))

    def value_recode(self, lt, lc, mapping):
        """Recode a categorical column to one-letter codes (silent drift: filters match no rows)."""
        pt, pc = self.state.table(lt), self.state.col(lt, lc)
        case = " ".join(f"WHEN '{k}' THEN '{v}'" for k, v in mapping.items())
        self.conn.execute(f"UPDATE {pt} SET {pc} = CASE {pc} {case} ELSE {pc} END")
        self.conn.commit()
        self.state.recode[(lt, lc)] = dict(mapping)
        self.events.append(("value_recode", {"table": lt, "col": lc}))

    def add_column(self, lt, name):
        """Add a new column (benign drift)."""
        pt = self.state.table(lt)
        self.conn.execute(f"ALTER TABLE {pt} ADD COLUMN {name} TEXT")
        self.events.append(("add_column", {"table": lt, "col": name}))

    def data_growth(self, n):
        """Insert more rows (benign drift: data grows, schema unchanged)."""
        self._add_orders(n)
        self.events.append(("data_growth", {"n": n}))

    def apply(self, name, kwargs):
        """Apply one drift event object to the database."""
        getattr(self, name)(**kwargs)

    # ------------------------------------------------------------- catalogue
    def catalog(self):
        """physical table -> [(column, declared type, is_pk)]"""
        out = {}
        tabs = [r[0] for r in self.conn.execute("SELECT name FROM sqlite_master WHERE type='table'")]
        for t in tabs:
            out[t] = [(r[1], (r[2] or "").upper(), bool(r[5])) for r in self.conn.execute(f"PRAGMA table_info({t})")]
        return out

    def fingerprints(self):
        """Column-level fingerprints: type + magnitude bucket (numeric) / value-set hash (low-cardinality text)."""
        fp = {}
        for t, cols in self.catalog().items():
            fp[(t, "*")] = "table"
            num_cols = [c for c, ty, pk in cols if ty in ("INTEGER", "REAL") and not pk]
            avgs = {}
            if num_cols:
                q = ", ".join(f"AVG(ABS({c}))" for c in num_cols)
                row = self.conn.execute(f"SELECT {q} FROM {t}").fetchone()
                avgs = dict(zip(num_cols, row))
            for c, ty, pk in cols:
                if pk:
                    fp[(t, c)] = f"{ty}:pk"
                elif ty in ("INTEGER", "REAL"):
                    a = avgs.get(c)
                    b = "null" if a is None else str(math.floor(2 * math.log10(a + 1e-9)))
                    fp[(t, c)] = f"{ty}:{b}"
                else:
                    vals = [r[0] for r in self.conn.execute(f"SELECT DISTINCT {c} FROM {t} LIMIT 14")]
                    if len(vals) <= 12:
                        h = hashlib.md5("|".join(sorted(map(str, vals))).encode()).hexdigest()[:8]
                        fp[(t, c)] = f"{ty}:set:{h}"
                    else:
                        fp[(t, c)] = f"{ty}:hi"
        return fp

    def schema_doc(self) -> str:
        """Schema description placed in the LLM prompt (DDL + sample values + semantic notes)."""
        lines = []
        for t, cols in self.catalog().items():
            lines.append(f"TABLE {t} (" + ", ".join(f"{c} {ty}" for c, ty, _ in cols) + ")")
        for (lt, lc), vals in CAT.items():
            pt, pc = self.state.table(lt), self.state.col(lt, lc)
            rec = self.state.recode.get((lt, lc), {})
            shown = ", ".join(f"'{rec.get(v, v)}'" for v in vals)
            lines.append(f"-- {pt}.{pc} values: {shown}")
        for (lt, lc), s in self.state.scale.items():
            lines.append(f"-- NOTE: {self.state.table(lt)}.{self.state.col(lt, lc)} is stored in 1/{int(s)} units; divide by {s} for the base unit")
        for (lt, lc), rec in self.state.recode.items():
            lines.append("-- NOTE: coded values: " + ", ".join(f"{k}->{v}" for k, v in rec.items()))
        lines.append("-- Joins: orders.customer_id = customers.id ; orders.product_id = products.id")
        return "\n".join(lines)


def default_drift_schedule(n: int):
    """(query index, method name, kwargs). Mix of benign, loud and silent drift."""
    f = lambda x, off=0: int(x * n) + off   # offsets keep events off the polling grid
    return [
        (f(0.15, 3), "add_column", {"lt": "orders", "name": "notes"}),                                  # benign
        (f(0.25, 7), "unit_change", {"lt": "orders", "lc": "amount", "factor": 100.0}),                  # silent
        (f(0.40, 13), "rename_column", {"lt": "employees", "lc": "salary", "new": "monthly_salary"}),     # loud
        (f(0.55, 4), "value_recode", {"lt": "customers", "lc": "region",
                                   "mapping": {"North": "N", "South": "S", "East": "E", "West": "W", "Central": "C"}}),  # silent
        (f(0.65, 11), "data_growth", {"n": 1500}),                                                         # benign
        (f(0.80, 17), "rename_table", {"lt": "products", "new": "catalog_items"}),                        # loud
    ]


BENIGN = {"add_column", "data_growth"}
