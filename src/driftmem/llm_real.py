"""Real LLM backend (Anthropic Messages API) with a hard spend cap and an on-disk response cache.

Design notes
* The API key is read ONLY from the ANTHROPIC_API_KEY environment variable; it is never written to disk or logs.
* Every paid call is added to a persistent spend ledger; once the cap is reached `BudgetExceeded` is raised.
  Spend is estimated from the API's reported token usage with *configured* prices (default is conservative
  and probably above the real price), so the cap errs on the safe side.
* Responses are cached by (model, prompt) in a JSONL file. Systems that issue the same prompt (same question,
  same schema state) share one paid call; the cached call's tokens and measured latency are replayed.
  This also makes the comparison paired. The `temperature` parameter is not sent (deprecated for the current models), so outputs are not guaranteed deterministic.
* Only SQL generation is sent to the model. Answer verbalisation is not called (generate_answer returns an
  empty zero-token result), so real-LLM numbers cover SQL generation only.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import time
import urllib.error
import urllib.request
from pathlib import Path

from .llm import LLMResult

API_URL = "https://api.anthropic.com/v1/messages"

SYSTEM_PROMPT = (
    "You are a careful SQLite expert. Given the database schema and a question, write exactly one correct SQLite "
    "query. Return only the SQL, no explanation and no markdown. Use only the tables and columns shown. "
    "Output conventions: a single aggregate question returns one value; for 'top N' questions return the id column "
    "and the ranked metric, ordered by the metric descending and then id ascending, with LIMIT N; for questions "
    "grouped by a column return the group column and the aggregate, ordered by the group column; numeric "
    "results must be expressed in the base unit described in the schema notes."
)


class BudgetExceeded(RuntimeError):
    """Raised when a call would exceed the configured spend cap."""
    pass


class SpendLedger:
    """Persistent spend counter; refuses calls that would exceed the cap."""
    def __init__(self, path: Path, cap_usd: float):
        self.path, self.cap = Path(path), cap_usd
        self.total = 0.0
        self.calls = 0
        if self.path.exists():
            d = json.loads(self.path.read_text())
            self.total, self.calls = d.get("usd", 0.0), d.get("calls", 0)

    def check(self, reserve: float = 0.007):  # ~ worst-case cost of one more call
        """Raise BudgetExceeded if one more call could exceed the cap."""
        if self.total + reserve > self.cap:
            raise BudgetExceeded(f"spend cap reached: ${self.total:.3f} of ${self.cap:.2f}")

    def add(self, usd: float):
        """Record the cost of a finished call."""
        self.total += usd
        self.calls += 1
        self.path.write_text(json.dumps({"usd": round(self.total, 6), "calls": self.calls, "cap_usd": self.cap}))


def extract_sql(text: str) -> str:
    """Extract the SQL statement from a model reply (handles code fences and prose)."""
    t = text.strip()
    m = re.search(r"```(?:sql)?\s*(.*?)```", t, flags=re.S | re.I)
    if m:
        t = m.group(1).strip()
    t = t.split(";")[0].strip()
    return t


class AnthropicBackend:
    """Implements driftmem.llm.LLMBackend against the Anthropic Messages API."""

    def __init__(self, model: str, ledger: SpendLedger, cache_path: Path, price_in_per_m: float = 3.0,
                 price_out_per_m: float = 15.0, max_tokens: int = 300, transport=None, system_prompt: str | None = None,
                 legacy_cache_ok: bool = False):
        key = os.environ.get("ANTHROPIC_API_KEY")
        if transport is None and not key:
            raise RuntimeError("ANTHROPIC_API_KEY is not set")
        self._key = key
        self.model, self.ledger, self.cache_path = model, ledger, Path(cache_path)
        self.p_in, self.p_out, self.max_tokens = price_in_per_m / 1e6, price_out_per_m / 1e6, max_tokens
        self._transport = transport or self._http
        self.system_prompt = system_prompt or SYSTEM_PROMPT
        self.legacy_cache_ok = legacy_cache_ok   # also accept records keyed without max_tokens (pre-seeded v2 caches)
        self.cache: dict[str, dict] = {}
        if self.cache_path.exists():
            for line in self.cache_path.read_text().splitlines():
                if line.strip():
                    r = json.loads(line)
                    self.cache[r["k"]] = r
        self.hits = self.misses = 0

    # harness compatibility (the simulator needs the hidden query; a real model must not)
    def bind(self, q):
        """No-op hook: the simulated oracle needs the hidden query, a real model must not see it."""
        return None

    def _http(self, payload: dict) -> dict:
        req = urllib.request.Request(
            API_URL, data=json.dumps(payload).encode(),
            headers={"x-api-key": self._key, "anthropic-version": "2023-06-01", "content-type": "application/json"})
        delay = 2.0
        for attempt in range(5):
            try:
                return json.load(urllib.request.urlopen(req, timeout=60))
            except urllib.error.HTTPError as e:
                if e.code in (429, 500, 529) and attempt < 4:
                    time.sleep(delay)
                    delay *= 2
                    continue
                body = e.read().decode()[:200]
                raise RuntimeError(f"Anthropic API error {e.code}: {body}") from None
        raise RuntimeError("unreachable")

    def generate_sql(self, question: str, schema_doc: str) -> LLMResult:
        """Call the Anthropic Messages API for SQL generation (cached, budget-checked)."""
        user = f"{schema_doc}\n\nQuestion: {question}\nSQL:"
        base = f"{self.model}\n{self.system_prompt}\n{user}"
        k_legacy = hashlib.sha256(base.encode()).hexdigest()
        # the key includes max_tokens unless it is the historical default (300), so old caches keep working
        k = k_legacy if self.max_tokens == 300 else hashlib.sha256(f"{base}\nmax_tokens={self.max_tokens}".encode()).hexdigest()
        rec = self.cache.get(k)
        if rec is None and self.legacy_cache_ok:
            rec = self.cache.get(k_legacy)
        if rec is None:
            self.ledger.check()
            t0 = time.perf_counter()
            resp = self._transport({"model": self.model, "max_tokens": self.max_tokens,
                                    "system": self.system_prompt, "messages": [{"role": "user", "content": user}]})
            lat = time.perf_counter() - t0
            text = "".join(b.get("text", "") for b in resp.get("content", []) if b.get("type") == "text")
            u = resp.get("usage", {})
            rec = {"k": k, "text": text, "in": int(u.get("input_tokens", 0)), "out": int(u.get("output_tokens", 0)),
                   "lat": lat, "stop": resp.get("stop_reason"), "max_tokens": self.max_tokens}
            self.ledger.add(rec["in"] * self.p_in + rec["out"] * self.p_out)
            self.cache[k] = rec
            with self.cache_path.open("a") as f:
                f.write(json.dumps(rec) + "\n")
            self.misses += 1
        else:
            self.hits += 1
        # an answer cut off at max_tokens is incomplete: return blank SQL so the agent treats it as a failure
        sql = "" if rec.get("stop") == "max_tokens" else extract_sql(rec["text"])
        return LLMResult(sql, rec["in"], rec["out"], measured_latency=rec["lat"],
                         cost_usd=rec["in"] * self.p_in + rec["out"] * self.p_out)

    def generate_answer(self, question: str, rows) -> LLMResult:
        """Answer verbalisation is not sent to the API; returns a zero-token empty result."""
        return LLMResult("", 0, 0, measured_latency=0.0, cost_usd=0.0)


TOTAL_BUDGET_USD = 5.0   # hard ceiling across ALL real-LLM runs of this project (every results/real/spend*.json ledger)


def spent_elsewhere(real_dir: Path, own_ledger: Path) -> float:
    """Sum of the estimated spend recorded in every OTHER ledger file (spend*.json) in `real_dir`."""
    own = Path(own_ledger).resolve()
    tot = 0.0
    for p in Path(real_dir).glob("spend*.json"):
        if p.resolve() != own:
            tot += json.loads(p.read_text()).get("usd", 0.0)
    return tot


def effective_cap(requested: float, real_dir: Path, own_ledger: Path, total: float = TOTAL_BUDGET_USD) -> float:
    """Cap for this ledger so that all ledgers together never exceed `total` USD."""
    return max(0.0, min(requested, total - spent_elsewhere(real_dir, own_ledger)))
