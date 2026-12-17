"""Blank / truncated LLM SQL must be a failed generation (never stored, never a zero-row success)."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from driftmem.llm_real import AnthropicBackend, SpendLedger  # noqa: E402
from driftmem.llm import LLMResult  # noqa: E402
from driftmem.agent import Agent  # noqa: E402
from driftmem.db import DriftDB  # noqa: E402
from driftmem.systems import ours  # noqa: E402
from driftmem.workload import make_workload  # noqa: E402


class BlankLLM:
    def bind(self, q): return None
    def generate_sql(self, question, schema_doc): return LLMResult("   ", 100, 0)
    def generate_answer(self, question, rows): return LLMResult("", 0, 0)


def test_agent_never_stores_blank_sql():
    db = DriftDB(0)
    q = make_workload(0, 5)[0]
    ag = Agent(ours())
    rec, rows = ag.step(0, q, db, BlankLLM())
    assert rows is None and len(ag.mem.entries) == 0 and rec.llm_calls == 1


def _tp(stop, text):
    def t(payload):
        return {"content": [{"type": "text", "text": text}], "usage": {"input_tokens": 10, "output_tokens": payload["max_tokens"]},
                "stop_reason": stop}
    return t


def test_truncated_answer_returns_blank_sql_and_key_includes_max_tokens(tmp_path):
    led = SpendLedger(tmp_path / "s.json", 1.0)
    b = AnthropicBackend("m", led, tmp_path / "c.jsonl", max_tokens=700, transport=_tp("max_tokens", "SELECT a FROM"))
    assert b.generate_sql("q", "schema").text == ""
    b2 = AnthropicBackend("m", led, tmp_path / "c.jsonl", max_tokens=700, transport=_tp("end_turn", "SELECT 1"))
    assert b2.generate_sql("q", "schema").text == ""          # cached truncated record is replayed (same key)
    b3 = AnthropicBackend("m", led, tmp_path / "c.jsonl", max_tokens=300, transport=_tp("end_turn", "SELECT 1"))
    assert b3.generate_sql("q", "schema").text == "SELECT 1"  # other max_tokens => other cache key


def test_legacy_cache_record_accepted_only_when_enabled(tmp_path):
    led = SpendLedger(tmp_path / "s.json", 1.0)
    b = AnthropicBackend("m", led, tmp_path / "old.jsonl", max_tokens=300, transport=_tp("end_turn", "SELECT 2"))
    b.generate_sql("q", "schema")
    (tmp_path / "v2.jsonl").write_text((tmp_path / "old.jsonl").read_text())
    boom = lambda p: (_ for _ in ()).throw(AssertionError("paid call"))
    ok = AnthropicBackend("m", led, tmp_path / "v2.jsonl", max_tokens=700, transport=boom, legacy_cache_ok=True)
    assert ok.generate_sql("q", "schema").text == "SELECT 2"
    no = AnthropicBackend("m", led, tmp_path / "v2.jsonl", max_tokens=700, transport=_tp("end_turn", "SELECT 3"))
    assert no.generate_sql("q", "schema").text == "SELECT 3"
