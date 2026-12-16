import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from driftmem import nlp
from driftmem.db import DriftDB, default_drift_schedule
from driftmem.memory import instantiate, parameterize
from driftmem.runner import run_system, same_result
from driftmem.systems import main_systems, ours
from driftmem.workload import Query, all_skeletons, build_sql, make_workload, render
from driftmem.vocab import CAT, NUM


def _all_queries():
    rng = random.Random(0)
    for sk in all_skeletons():
        for para in range(4):
            value = None
            if sk.fcol:
                if any(sk.fcol == c for (_, c) in CAT):
                    value = [v for (t, c), vs in CAT.items() if c == sk.fcol for v in vs][0]
                else:
                    value = [v for (t, c), vs in NUM.items() if c == sk.fcol for v in vs][0]
            n = 5 if sk.intent == "topn" else None
            yield Query(0, sk, value, n, render(sk, value, n, para, rng), para)


def test_intent_and_slots_roundtrip():
    for q in _all_queries():
        p = nlp.parse(q.text)
        assert p.intent == q.skel.intent, (q.text, p.intent)
        exp = int(q.skel.fcol is not None) + int(q.n is not None)
        assert len(p.slots) == exp, (q.text, p.slots)


def test_gold_sql_executes_on_fresh_db():
    db = DriftDB(1)
    for q in _all_queries():
        ok, rows = db.run(build_sql(q, db.state))
        assert ok, (q.text, rows)


def test_parameterize_roundtrip_and_reuse():
    db = DriftDB(1)
    for q in _all_queries():
        sql = build_sql(q, db.state)
        p = nlp.parse(q.text)
        pz = parameterize(sql, p.slots)
        assert pz is not None, (q.text, sql)
        tpl, slots = pz
        assert instantiate(tpl, slots, p.slots) == sql


def test_drift_changes_results_silently():
    db = DriftDB(2)
    sk = [s for s in all_skeletons() if s.intent == "sum" and s.table == "orders" and s.metric == "amount" and s.fcol is None][0]
    q = Query(0, sk, None, None, "x", 0)
    old_sql = build_sql(q, db.state)
    ok, before = db.run(old_sql)
    db.unit_change("orders", "amount", 100.0)
    ok, stale = db.run(old_sql)
    assert ok                                  # silent: no error ...
    ok, gold = db.run(build_sql(q, db.state))
    assert not same_result(stale, gold)        # ... but the answer is wrong
    assert same_result(before, gold)           # new gold keeps base units


def test_rename_is_loud_and_fingerprints_detect_changes():
    db = DriftDB(3)
    fp0 = db.fingerprints()
    db.rename_column("employees", "salary", "monthly_salary")
    fp1 = db.fingerprints()
    ok, _ = db.run("SELECT AVG(salary) FROM employees")
    assert not ok
    assert fp0[("employees", "salary")] != fp1.get(("employees", "salary"))
    # benign changes must not alter existing fingerprints
    db.add_column("orders", "notes")
    db.data_growth(1500)
    fp2 = db.fingerprints()
    assert all(fp2[k] == v for k, v in fp1.items())


def test_end_to_end_smoke_and_determinism():
    cfg = ours()
    a = run_system(cfg, seed=0, n=300)[1]
    b = run_system(cfg, seed=0, n=300)[1]
    assert a["ex"] == b["ex"] and a["tokens_per_q"] == b["tokens_per_q"]
    nm = run_system(main_systems()["NoMemory"], seed=0, n=300)[1]
    assert a["tokens_per_q"] < nm["tokens_per_q"]


def test_signature_stable_across_paraphrases_and_distinct_across_skeletons():
    sigs = {}
    for q in _all_queries():
        s = nlp.parse(q.text).signature
        sigs.setdefault(q.skel, set()).add(s)
    assert all(len(v) == 1 for v in sigs.values()), [k for k, v in sigs.items() if len(v) > 1][:3]
    # distinct skeletons may share a signature only if they differ in the literal slot kind alone
    from collections import defaultdict
    by_sig = defaultdict(list)
    for sk, v in sigs.items():
        by_sig[next(iter(v))].append(sk)
    for sig, sks in by_sig.items():
        assert len(sks) == 1, (sig, sks[:3])
