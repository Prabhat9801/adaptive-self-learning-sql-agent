import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from driftmem.llm_real import AnthropicBackend, BudgetExceeded, SpendLedger, extract_sql


def fake(calls):
    def transport(payload):
        calls.append(payload)
        return {"content": [{"type": "text", "text": "```sql\nSELECT COUNT(*) FROM customers;\n```"}],
                "usage": {"input_tokens": 1000, "output_tokens": 20}}
    return transport


def test_extract_sql():
    assert extract_sql("```sql\nSELECT 1;\n```") == "SELECT 1"
    assert extract_sql("SELECT 2; -- x") == "SELECT 2"


def test_cache_and_ledger(tmp_path):
    calls = []
    led = SpendLedger(tmp_path / "spend.json", cap_usd=1.0)
    b = AnthropicBackend("m", led, tmp_path / "c.jsonl", transport=fake(calls))
    r1 = b.generate_sql("q", "schema")
    r2 = b.generate_sql("q", "schema")          # served from cache, no second paid call
    assert len(calls) == 1 and r1.text == r2.text == "SELECT COUNT(*) FROM customers"
    assert r1.in_tokens == 1000 and r1.out_tokens == 20
    assert led.calls == 1 and abs(led.total - (1000 * 3 + 20 * 15) / 1e6) < 1e-9
    b2 = AnthropicBackend("m", SpendLedger(tmp_path / "spend.json", 1.0), tmp_path / "c.jsonl", transport=fake(calls))
    b2.generate_sql("q", "schema")               # cache persists across processes
    assert len(calls) == 1


def test_budget_cap(tmp_path):
    calls = []
    led = SpendLedger(tmp_path / "spend.json", cap_usd=0.01)
    b = AnthropicBackend("m", led, tmp_path / "c.jsonl", transport=fake(calls))
    b.generate_sql("q1", "s")                    # ~$0.0033 spent
    with pytest.raises(BudgetExceeded):
        b.generate_sql("q2", "s")
    assert len(calls) == 1
    json.loads((tmp_path / "spend.json").read_text())


def test_missing_key_is_refused(monkeypatch, tmp_path):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    with pytest.raises(RuntimeError):
        AnthropicBackend("m", SpendLedger(tmp_path / "s.json", 1.0), tmp_path / "c.jsonl")
