"""Extra cheap tests: dependency-based invalidation, polling latency, workload determinism."""
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import numpy as np

from driftmem.agent import Agent
from driftmem.db import DriftDB
from driftmem.memory import Memory, extract_deps
from driftmem.realdb import build_skeletons, make_real_workload
from driftmem.systems import ours
from driftmem.workload import make_workload


def _entry(sql, db, i):
    return dict(intent="x", slot_kinds=(), signature=(i,), sql=sql, slots=[], vec=np.zeros(4),
                deps=extract_deps(sql, db.catalog()))


def test_unit_change_invalidates_only_dependent_entries():
    db = DriftDB(5)
    mem = Memory(capacity=10)
    a = mem.add(_entry("SELECT SUM(amount) FROM orders", db, 0))
    b = mem.add(_entry("SELECT AVG(salary) FROM employees", db, 1))
    fp0 = db.fingerprints()
    db.unit_change("orders", "amount", 100.0)
    fp1 = db.fingerprints()
    changed = {k for k, v in fp0.items() if fp1.get(k) != v}
    assert ("orders", "amount") in changed
    assert mem.invalidate(changed) == 1
    assert a.stale and not b.stale


def test_poll_interval_controls_detection_latency():
    db = DriftDB(6)
    agent = Agent(ours(poll=10))
    agent._poll(0, db)                          # baseline fingerprints
    db.unit_change("orders", "amount", 100.0)
    agent._poll(5, db)                          # off the polling grid: nothing is checked
    assert agent.monitor_passes == 1 and not agent.inv_log
    agent._poll(10, db)                         # next poll sees the change
    assert agent.monitor_passes == 2 and agent.inv_log and agent.inv_log[0][0] == 10


def test_workloads_are_deterministic_per_seed():
    a, b = make_workload(3, 50), make_workload(3, 50)
    assert [q.text for q in a] == [q.text for q in b]
    assert [q.text for q in a] != [q.text for q in make_workload(4, 50)]


def test_real_workload_is_deterministic(tmp_path):
    p = tmp_path / "w.sqlite"
    c = sqlite3.connect(p)
    c.execute("CREATE TABLE singer (id INTEGER PRIMARY KEY, name TEXT, country TEXT, salary REAL)")
    c.executemany("INSERT INTO singer VALUES (?,?,?,?)", [(1, "A", "France", 1.0), (2, "B", "Peru", 2.0)])
    c.commit()
    items = [{"query": 'SELECT count(*) FROM singer WHERE country = "France"', "question": "How many singers are from France?"},
             {"query": "SELECT avg(salary) FROM singer", "question": "What is the average salary?"}]
    sk = build_skeletons(c, items, {"singer": ["id", "name", "country", "salary"]})
    w1, w2 = make_real_workload(sk, 1, 40), make_real_workload(sk, 1, 40)
    assert [(q.text, q.sql) for q in w1] == [(q.text, q.sql) for q in w2]
