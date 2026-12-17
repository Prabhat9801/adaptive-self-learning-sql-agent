"""Query preprocessing: entity slotting, intent classification, concept tokens and encoders.

NOTE: This is a deliberately lightweight, lexicon-based stand-in for a neural encoder/NLU stack. It is
tailored to the DriftBench grammar. The contribution of the paper lies in the memory/decision layer,
not in NLU (see the Threats-to-validity section of the paper).
"""
from __future__ import annotations

import re
import zlib
from dataclasses import dataclass

import numpy as np

from .vocab import AGG_CONCEPTS, LEX, SCHEMA_TERMS, STOP, VALUE_LOOKUP

TOKEN_RE = re.compile(r"[A-Za-z_][A-Za-z_]*|\d+(?:\.\d+)?")
DIM = 512


@dataclass
class Parsed:
    """Parsed question: slotted text, slot values, intent, concept tokens and structural signature."""
    raw: str
    slotted: str
    slots: list          # [(kind, value)], kind = 'cat:<col>' | 'num'
    intent: str
    concepts: list
    signature: tuple = ()


def parse(text: str) -> Parsed:
    """Parse a DriftBench question into slots, intent, concepts and structural signature."""
    slots, out = [], []
    for tok in TOKEN_RE.findall(text):
        low = tok.lower()
        if low in VALUE_LOOKUP:
            _, col, canon = VALUE_LOOKUP[low]
            slots.append((f"cat:{col}", canon))
            out.append(f"<cat:{col}>")
        elif tok[0].isdigit():
            slots.append(("num", tok))
            out.append("<num>")
        else:
            out.append(low)
    slotted = " ".join(out)
    intent = classify_intent(slotted)
    concepts = concept_tokens(out, intent)
    return Parsed(text, slotted, slots, intent, concepts, signature_of(out, intent))


def classify_intent(s: str) -> str:
    """Classify the question into an intent (count, sum, avg, topn, ...) from its wording."""
    w = set(s.split())
    if re.search(r"\b(top|list the|which) <num>", s):
        return "topn"
    per = bool(w & {"per", "by", "each", "break"})
    if per and "amount" in w and "order" in w and (w & {"category", "region"}):
        return "join_agg"
    if per and ("many" in w or "number" in w or "count" in w):
        return "group_count"
    if "many" in w or "count" in w or "number" in w:
        return "count"
    for words, intent in (({"total", "combined", "sum"}, "sum"), ({"average", "mean"}, "avg"),
                          ({"highest", "maximum", "largest", "greatest"}, "max"),
                          ({"lowest", "minimum", "smallest"}, "min")):
        if w & words:
            return intent
    return "unknown"


def signature_of(words, intent):
    """Structural query fingerprint: operation type + schema-grounded terms (+ aggregate for aggregation intents)."""
    terms = [w for w in words if w in SCHEMA_TERMS]          # order-preserving (metric vs filter roles)
    if intent in ("sum", "avg", "max", "min", "join_agg"):
        terms += [LEX[w] for w in words if LEX.get(w) in AGG_CONCEPTS]
    return (intent,) + tuple(terms)


def concept_tokens(words, intent):
    """Concept tokens (unigrams and bigrams) of a slotted question."""
    toks = []
    for x in words:
        if x in STOP:
            continue
        toks.append(LEX.get(x, x))
    toks.append(f"I:{intent}")
    return toks


def _h(s: str) -> int:
    return zlib.crc32(s.encode()) % DIM


def _unit(v):
    n = np.linalg.norm(v)
    return v / n if n else v


class ConceptEncoder:
    """Hashed bag of concept uni/bi-grams + seeded per-text noise (simulates a noisy neural encoder)."""

    def __init__(self, sigma: float = 0.30):
        self.sigma = sigma

    def encode(self, p: Parsed) -> np.ndarray:
        """Embed concept tokens as a seeded-noise hashed bag vector."""
        v = np.zeros(DIM)
        toks = p.concepts
        for t in toks:
            v[_h(t)] += 1.0
        for a, b in zip(toks, toks[1:]):
            v[_h(a + "|" + b)] += 0.5
        v = _unit(v)
        if self.sigma > 0:
            noise = np.random.default_rng(zlib.crc32(p.raw.encode())).standard_normal(DIM)
            v = _unit(v + self.sigma * _unit(noise))
        return v


class RawEncoder:
    """Character-trigram hashed encoder over the raw question (literals included)."""

    def encode_text(self, text: str) -> np.ndarray:
        """Embed raw text as hashed character trigrams (GPTCache-style baseline)."""
        s = " " + text.lower() + " "
        v = np.zeros(DIM)
        for i in range(len(s) - 2):
            v[_h(s[i:i + 3])] += 1.0
        return _unit(v)
