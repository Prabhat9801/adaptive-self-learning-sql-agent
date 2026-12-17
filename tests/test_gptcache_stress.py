"""Tests for the real-GPTCache baseline (E12) and the stress-scenario hooks (E13)."""
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from driftmem.agent import AgentConfig  # noqa: E402
from driftmem.runner import run_system  # noqa: E402
from driftmem.systems import ours  # noqa: E402
from driftmem.workload import make_workload  # noqa: E402


def test_popularity_shift_keeps_default_and_changes_second_half():
    a, b = make_workload(3, 400), make_workload(3, 400)
    assert [q.text for q in a] == [q.text for q in b]
    s = make_workload(3, 400, shift_at=0.5)
    assert [q.text for q in s[:200]] == [q.text for q in a[:200]]
    first = {q.skel for q in a[200:]}
    shifted = {q.skel for q in s[200:]}
    assert first != shifted


def test_feedback_noise_zero_is_identical_to_default():
    _, s1, _ = run_system(ours(), 0, 300)
    _, s2, _ = run_system(ours(), 0, 300, fb_noise=0.0)
    assert all(s1[k] == s2[k] for k in s1 if k not in ("overhead_ms", "latency_s"))  # timing is wall-clock


def _fake_embed(dim=16):
    def f(text, **_):
        v = np.zeros(dim, dtype=np.float32)
        for w in text.lower().split():
            v[sum(map(ord, w)) % dim] += 1.0
        return v / (np.linalg.norm(v) or 1.0)
    return f


def test_real_gptcache_agent_hits_and_reuses():
    pytest.importorskip("gptcache")
    pytest.importorskip("faiss")
    from driftmem.gptcache_real import GPTCacheAgent

    rows, summ, _ = run_system(AgentConfig(name="gc", cache="none"), 0, 200, drift=False,
                               agent_factory=lambda c: GPTCacheAgent(c, _fake_embed(), threshold=0.8, dimension=16))
    assert summ["hit_rate"] > 0.1                      # repeated questions are served from the cache
    assert any(r["reused"] and r["sql_in"] == 0 for r in rows)  # a hit makes no SQL-LLM call
