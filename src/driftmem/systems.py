"""Named system configurations compared in the paper."""
from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path

from .agent import AgentConfig

HPARAMS_PATH = Path(__file__).resolve().parents[2] / "results" / "hparams.json"


def load_hparams() -> dict:
    """Load tuned hyper-parameters from results/hparams.json (defaults if missing)."""
    if HPARAMS_PATH.exists():
        return json.loads(HPARAMS_PATH.read_text())
    return {}


def ours(**over) -> AgentConfig:
    """Configuration of the proposed system, with optional overrides."""
    base = AgentConfig(
        name="Ours", cache="template", fingerprint_gate=True, use_confidence=True, validate_tier=True,
        monitor="fine", decay=True, feedback="confidence", resp_templates=False, eviction="score",
    )
    base = replace(base, **load_hparams().get("ours", {}))
    return replace(base, **over)


def main_systems() -> dict:
    """The seven systems compared in the main experiment."""
    static = AgentConfig(name="StaticTemplate", cache="template", fingerprint_gate=True)
    return {
        "NoMemory": AgentConfig(name="NoMemory", cache="none"),
        "GPTCache-style": AgentConfig(name="GPTCache-style", cache="raw", raw_threshold=0.85),
        "StaticTemplate": static,
        "StaticTemplate+FB": replace(static, name="StaticTemplate+FB", feedback="evict"),
        "FullFlush": replace(static, name="FullFlush", monitor="flush"),
        "Ours": ours(),
        "Ours+RT": ours(name="Ours+RT", resp_templates=True),
    }


def ablations() -> dict:
    """The proposed system and its single-component ablations."""
    o = ours()
    return {
        "Ours (core)": o,
        "- fine invalidation": replace(o, name="- fine invalidation", monitor="none"),
        "- confidence tiers": replace(o, name="- confidence tiers", use_confidence=False, feedback="evict",
                                     decay=False, eviction="lru"),
        "- decay": replace(o, name="- decay", decay=False),
        "- feedback": replace(o, name="- feedback", feedback="none"),
        "- fingerprint gate": replace(o, name="- fingerprint gate", fingerprint_gate=False),
        "- quick validation": replace(o, name="- quick validation", validate_tier=False),
        "+ response templates": replace(o, name="+ response templates", resp_templates=True),
    }
