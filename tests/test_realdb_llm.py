"""Mock-transport tests for the real-LLM-on-real-databases runner (no network, no key, no downloads)."""
import json
import sqlite3
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "experiments"))

from driftmem.llm_real import AnthropicBackend, BudgetExceeded, SpendLedger, effective_cap, spent_elsewhere
from driftmem.realdb import RealDB
import run_realdb_llm as R


@pytest.fixture()
def db(tmp_path):
    p = tmp_path / "t.sqlite"
    c = sqlite3.connect(p)
    c.execute("CREATE TABLE singer (id INTEGER PRIMARY KEY, name TEXT, country TEXT, salary REAL)")
    c.executemany("INSERT INTO singer VALUES (?,?,?,?)", [(1, "A", "France", 10.0), (2, "B", "Peru", 20.0)])
    c.commit()
    c.close()
    return RealDB(p, value_cols=[("singer", "country")])


def test_prompt_uses_create_statements_and_drift_notes(db):
    doc = R.prompt_doc(db)
    assert "CREATE TABLE singer" in doc and "country values" in doc
    db.unit_change("singer", "salary", 100.0)
    db.rename_column("singer", "name", "full_name")
    doc2 = R.prompt_doc(db)
    assert "full_name" in doc2 and "stored in 1/100 units" in doc2


def test_adapter_sends_real_prompt_and_caches(db, tmp_path):
    calls = []

    def transport(payload):
        calls.append(payload)
        return {"content": [{"type": "text", "text": "SELECT count(*) FROM singer;"}],
                "usage": {"input_tokens": 500, "output_tokens": 15}}
    led = SpendLedger(tmp_path / "spend_x.json", 1.0)
    b = AnthropicBackend("m", led, tmp_path / "c.jsonl", transport=transport, system_prompt=R.RDB_SYSTEM_PROMPT)
    llm = R.RealDBLLM(db, b)
    r = llm.generate_sql("How many singers?", "ignored simulator schema doc")
    llm.generate_sql("How many singers?", "another ignored doc")
    assert len(calls) == 1 and r.text == "SELECT count(*) FROM singer"
    assert calls[0]["system"] == R.RDB_SYSTEM_PROMPT and "CREATE TABLE singer" in calls[0]["messages"][0]["content"]
    assert "ignored" not in calls[0]["messages"][0]["content"]
    assert llm.generate_answer("q", []).out_tokens == 0


def test_cap_and_global_budget(tmp_path):
    (tmp_path / "spend.json").write_text(json.dumps({"usd": 1.957}))
    own = tmp_path / "spend_realdb.json"
    assert abs(spent_elsewhere(tmp_path, own) - 1.957) < 1e-9
    assert abs(effective_cap(2.5, tmp_path, own) - 2.5) < 1e-9          # 5 - 1.957 = 3.043 > 2.5
    assert abs(effective_cap(4.0, tmp_path, own) - 3.043) < 1e-9        # clipped by the project-wide 5 USD ceiling
    (tmp_path / "spend_more.json").write_text(json.dumps({"usd": 3.05}))
    assert effective_cap(2.5, tmp_path, own) == 0.0
    led = SpendLedger(own, effective_cap(2.5, tmp_path, own))
    with pytest.raises(BudgetExceeded):
        led.check()


def test_mock_transport_plumbing(db, tmp_path):
    t = R.mock_transport_factory()
    out = t({"messages": [{"role": "user", "content": "CREATE TABLE singer (id)\n\nQuestion: q"}]})
    assert out["content"][0]["text"] == "SELECT count(*) FROM singer"


def test_cap_above_hard_maximum_is_refused():
    with pytest.raises(SystemExit):
        R.main(["--cap", "6", "--dry-run"])
