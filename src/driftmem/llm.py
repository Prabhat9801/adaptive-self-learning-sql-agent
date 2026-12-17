"""LLM backends.

`SimulatedLLM` is a noisy *oracle* used for the offline experiments in the paper: it produces SQL by
consulting the hidden benchmark specification and the *current* schema (like a competent LLM that sees an
up-to-date schema prompt), injects plausible mistakes with probability `p_err`, and accounts tokens/latency
from the actual prompt/response strings. It measures the behaviour of the memory/decision layer, NOT the
language understanding of a real model. To run with a real model implement `LLMBackend` (see README).
"""
from __future__ import annotations

import math
import random
import re
from dataclasses import dataclass
from typing import Protocol

from .workload import ERROR_VARIANTS, Query, build_sql

TOKEN_PAT = re.compile(r"\w+|[^\w\s]")
SYSTEM_PROMPT = ("You are a careful SQLite expert. Given the schema and a question, write one correct SQL query. "
                 "Return only SQL. Use only the tables and columns shown.")
ANSWER_PROMPT = "Answer the user's question in one or two sentences using only the SQL result below."

# Illustrative pricing / latency constants (documented in the paper; absolute values are not the claim).
PRICE_IN, PRICE_OUT = 3.0 / 1e6, 15.0 / 1e6
LAT_BASE, LAT_PER_OUT, LAT_PER_IN = 0.5, 0.015, 0.0003


def count_tokens(s: str) -> int:
    """Approximate token count (1.3 tokens per lexical unit); the same estimator is used for every system."""
    return math.ceil(1.3 * len(TOKEN_PAT.findall(s)))


@dataclass
class LLMResult:
    """Result of one LLM call: text, token counts and (modelled or measured) latency and cost."""
    text: str
    in_tokens: int
    out_tokens: int
    measured_latency: float | None = None   # set by real backends (seconds, wall clock)
    cost_usd: float | None = None           # set by real backends (configured prices)

    @property
    def latency(self):
        """Latency in seconds (measured if available, else modelled)."""
        if self.measured_latency is not None:
            return self.measured_latency
        return LAT_BASE + LAT_PER_OUT * self.out_tokens + LAT_PER_IN * self.in_tokens

    @property
    def cost(self):
        """Cost in USD (measured if available, else modelled from token counts)."""
        if self.cost_usd is not None:
            return self.cost_usd
        return PRICE_IN * self.in_tokens + PRICE_OUT * self.out_tokens


class LLMBackend(Protocol):
    """Interface every LLM backend (simulated or real) implements."""
    def generate_sql(self, question: str, schema_doc: str) -> LLMResult: ...
    def generate_answer(self, question: str, rows) -> LLMResult: ...


def format_rows(rows, cap=20):
    """Render result rows as compact text for the answer prompt."""
    if not isinstance(rows, list):
        return str(rows)
    return "; ".join(str(tuple(round(c, 2) if isinstance(c, float) else c for c in r)) for r in rows[:cap])


class SimulatedLLM:
    """Noisy-oracle LLM: returns the gold SQL with probability 1-p_err, otherwise a plausible wrong variant."""
    def __init__(self, state, seed: int, p_err: float = 0.05):
        self.state = state
        self.seed = seed
        self.p_err = p_err
        self._q: Query | None = None
        self._attempt = 0

    def bind(self, q: Query):
        """Harness-only: tell the oracle which benchmark query is being asked (hidden from the agent)."""
        self._q, self._attempt = q, 0

    def generate_sql(self, question: str, schema_doc: str) -> LLMResult:
        """Return gold SQL (or a noisy variant) and model its token usage and latency."""
        q = self._q
        rng = random.Random(hash((self.seed, q.t, self._attempt)) & 0xFFFFFFFF)
        self._attempt += 1
        variant = None
        if rng.random() < self.p_err:
            opts = list(ERROR_VARIANTS[q.skel.intent])
            if opts:
                variant = rng.choice(opts)
        sql = build_sql(q, self.state, variant)
        prompt = f"{SYSTEM_PROMPT}\n{schema_doc}\nQuestion: {question}\nSQL:"
        return LLMResult(sql, count_tokens(prompt), count_tokens(sql))

    def generate_answer(self, question: str, rows) -> LLMResult:
        """Return a modelled answer with modelled token usage."""
        body = format_rows(rows)
        prompt = f"{ANSWER_PROMPT}\nQuestion: {question}\nResult: {body}\nAnswer:"
        answer = template_answer(question, rows) if rows else "No matching rows were found."
        # an LLM verbalises slightly more than a terse template
        return LLMResult(answer, count_tokens(prompt), count_tokens(answer) + 12)


def template_answer(question: str, rows) -> str:
    """Build a short natural-language answer for simple intents without calling the LLM."""
    if not isinstance(rows, list) or not rows:
        return "No matching rows were found."
    if len(rows) == 1 and len(rows[0]) == 1:
        v = rows[0][0]
        v = round(v, 2) if isinstance(v, float) else v
        return f"The answer is {v}."
    return "Results: " + format_rows(rows)
