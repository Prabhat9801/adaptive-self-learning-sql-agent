"""Tests for the real-database (Spider) experiment machinery, on a tiny self-made SQLite file (no downloads)."""
import random
import sqlite3

import pytest

from driftmem.agent import Agent, AgentConfig
from driftmem.memory import parameterize
from driftmem.realdb import (Phrasing, RealDB, RealParser, RSkel, Slot, build_skeletons, compose, fill_skeleton,
                             literal_spans, mutate_sql, norm_sql, rewrite_sql, skeleton_key)
from driftmem.runner import same_result


@pytest.fixture()
def dbpath(tmp_path):
    p = tmp_path / "t.sqlite"
    c = sqlite3.connect(p)
    c.execute("CREATE TABLE singer (id INTEGER PRIMARY KEY, name TEXT, country TEXT, salary REAL, age INTEGER)")
    rows = [(1, "Ann", "France", 10.0, 30), (2, "Bob", "France", 20.0, 40), (3, "Cy", "Peru", 30.0, 50), (4, "Di", "Peru", 50.0, 20)]
    c.executemany("INSERT INTO singer VALUES (?,?,?,?,?)", rows)
    c.commit()
    c.close()
    return p


QUERIES = ["SELECT count(*) FROM singer WHERE country = 'France'",
           "SELECT avg(salary) FROM singer",
           "SELECT name FROM singer WHERE salary > 15 ORDER BY salary",
           "SELECT max(age) FROM singer WHERE country = 'Peru'"]


def test_rewriter_preserves_logical_answers_under_drift(dbpath):
    db0, db = RealDB(dbpath), RealDB(dbpath)
    orig = [db0.run(q) for q in QUERIES]
    db.unit_change("singer", "salary", 100.0)
    db.rename_column("singer", "age", "years")
    db.value_recode("singer", "country", {"France": "V00", "Peru": "V01"})
    db.rename_table("singer", "artist")
    for q, (ok0, r0) in zip(QUERIES, orig):
        ok, r = db.run(rewrite_sql(q, db.state))
        assert ok and same_result(r, r0), (q, rewrite_sql(q, db.state), r, r0)
    # a stale (un-rewritten) query must NOT silently agree: it fails loudly or returns something else
    ok, r = db.run(QUERIES[1])
    assert not ok


def test_silent_unit_change_makes_stale_sql_wrong_but_executable(dbpath):
    db = RealDB(dbpath)
    ok0, r0 = db.run(QUERIES[1])
    db.unit_change("singer", "salary", 100.0)
    ok, r = db.run(QUERIES[1])
    assert ok and not same_result(r, r0)


def test_fingerprints_detect_drift_types(dbpath):
    db = RealDB(dbpath)
    f0 = db.fingerprints()
    db.unit_change("singer", "salary", 100.0)
    f1 = db.fingerprints()
    assert f1[("singer", "salary")] != f0[("singer", "salary")]
    db.value_recode("singer", "country", {"France": "V00", "Peru": "V01"})
    assert db.fingerprints()[("singer", "country")] != f1[("singer", "country")]
    db.add_column("singer", "notes")
    f3 = db.fingerprints()
    assert all(f3.get(k) == v for k, v in db.fingerprints().items() if k in f3)  # stable when nothing changes


def test_skeleton_roundtrip_and_parameterize():
    sql = norm_sql('SELECT count(*) FROM singer WHERE country = "France" AND age > 30')
    spans = literal_spans(sql)
    key = skeleton_key(sql, spans)
    assert fill_skeleton(key, [s[2] for s in spans], [s[3] for s in spans]) == sql
    parser = RealParser({"france": ("country", "France"), "peru": ("country", "Peru")}, {"singer", "country", "age"})
    p = parser("How many singers from France are older than 30?")
    assert [k for k, _ in p.slots] == ["cat:country", "num"]
    pz = parameterize(sql, p.slots)
    assert pz is not None and ":p0" in pz[0] and ":p1" in pz[0]


def test_build_skeletons_and_compose(dbpath):
    conn = sqlite3.connect(dbpath)
    items = [{"query": 'SELECT count(*) FROM singer WHERE country = "France"', "question": "How many singers are from France?"},
             {"query": 'SELECT count(*) FROM singer WHERE country = "Peru"', "question": "Count the singers whose country is Peru."},
             {"query": "SELECT avg(salary) FROM singer", "question": "What is the average salary?"},
             {"query": "SELECT name FROM singer UNION SELECT name FROM singer", "question": "bad"}]
    sk = build_skeletons(conn, items, {"singer": ["id", "name", "country", "salary", "age"]})
    assert len(sk) == 2                       # the two country questions share one skeleton (paraphrases)
    s = next(x for x in sk if x.slots)
    assert len(s.phrasings) == 2 and set(s.slots[0].pool) >= {"France", "Peru"}
    q, sql = compose(s, s.phrasings[0], ["Peru"])
    assert "Peru" in q and "'Peru'" in sql


def test_mutation_changes_sql():
    rng = random.Random(1)
    assert mutate_sql("SELECT max(age) FROM singer", rng) != "SELECT max(age) FROM singer"
    assert mutate_sql("SELECT name FROM singer", rng) == "SELECT name FROM singer"   # nothing to mutate


def test_agent_runs_on_real_db_with_custom_parser(dbpath):
    from driftmem.llm import LLMResult, count_tokens
    from driftmem.realdb import RQuery, RSkelRef

    class Oracle:
        def __init__(self, db): self.db = db
        def bind(self, q): self.q = q
        def generate_sql(self, question, schema_doc):
            s = rewrite_sql(self.q.sql, self.db.state)
            return LLMResult(s, count_tokens(schema_doc + question), count_tokens(s))
        def generate_answer(self, question, rows): return LLMResult("ok", 5, 2)

    db = RealDB(dbpath)
    parser = RealParser({"france": ("country", "France"), "peru": ("country", "Peru")}, {"singer", "country"})
    cfg = AgentConfig(name="t", cache="template", fingerprint_gate=True, use_confidence=True, theta_hi=0.5, theta_lo=0.3,
                      sigma=0.0, monitor="fine", poll=1)
    agent, llm = Agent(cfg, parse_fn=parser), Oracle(db)
    qs = [("How many singers are from France?", QUERIES[0]), ("How many singers are from Peru?", QUERIES[0].replace("France", "Peru"))] * 2
    paths = []
    for t, (text, sql) in enumerate(qs):
        q = RQuery(t, text, sql, RSkelRef("count", 0))
        llm.bind(q)
        rec, rows = agent.step(t, q, db, llm)
        paths.append(rec.path)
    assert paths[0] == "llm" and "llm" not in paths[2:]      # templates generalise across the literal value
