"""Baseline that uses the real GPTCache library (zilliztech/GPTCache, pip `gptcache`).

The paper's "GPTCache-style" baseline is our own re-implementation (character-trigram encoder, fixed
threshold). This module instead runs the actual library with its default similar-cache pipeline:

  * embedding: `gptcache.embedding.Onnx` (GPTCache/paraphrase-albert-onnx, 768-d), the library default
  * storage:   `manager_factory("sqlite,faiss")` (SQLite scalar store + FAISS vector index)
  * matching:  `SearchDistanceEvaluation` with `Config(similarity_threshold=...)` (library default 0.8)
  * API:       `gptcache.adapter.api.get` / `put`

What is cached is the generated SQL (the LLM output for "question -> SQL"), exactly what the
GPTCache-style baseline caches. On a hit the cached SQL is executed; if it fails to execute the agent
falls back to the LLM and `put`s the new SQL (vanilla GPTCache has no invalidation, confidence or
feedback). Answers are always phrased by the LLM, as for the other baselines.

Speed: the ONNX model has a fixed input shape (1 x 512), so one embedding costs ~1 s on a laptop CPU.
`EmbeddingStore` therefore computes each distinct question once with the *unchanged* library call
`Onnx().to_embeddings` and memoises it; the cache sees byte-identical vectors.
"""
from __future__ import annotations

import os
import shutil
import tempfile
import time
from pathlib import Path

import numpy as np

from .agent import Agent, AgentConfig, Record

_ONNX = None


def _onnx():
    global _ONNX
    if _ONNX is None:
        from gptcache.embedding import Onnx
        _ONNX = Onnx()
    return _ONNX


def _embed_chunk(texts):
    """Worker: embed a list of texts with the library's own Onnx encoder."""
    import onnxruntime  # noqa: F401  (ensures the dependency is present in the worker)
    enc = _onnx()
    return [(t, enc.to_embeddings(t).astype(np.float32)) for t in texts]


class EmbeddingStore:
    """text -> GPTCache Onnx embedding, memoised on disk (npz)."""

    def __init__(self, path: Path):
        self.path = Path(path)
        self.vecs: dict[str, np.ndarray] = {}
        if self.path.exists():
            d = np.load(self.path, allow_pickle=False)
            for t, v in zip(d["texts"], d["vecs"]):
                self.vecs[str(t)] = v

    def save(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        texts = list(self.vecs)
        np.savez(self.path, texts=np.array(texts), vecs=np.stack([self.vecs[t] for t in texts]))

    def ensure(self, texts, workers: int = 4, log=print):
        missing = sorted({t for t in texts if t not in self.vecs})
        if not missing:
            return
        log(f"[gptcache] embedding {len(missing)} new texts with {workers} workers (~1 s each, single-threaded)")
        t0 = time.time()
        if workers <= 1:
            for t, v in _embed_chunk(missing):
                self.vecs[t] = v
        else:
            from concurrent.futures import ProcessPoolExecutor
            chunks = [missing[i::workers * 4] for i in range(workers * 4)]
            with ProcessPoolExecutor(workers) as ex:
                for i, res in enumerate(ex.map(_embed_chunk, chunks), 1):
                    for t, v in res:
                        self.vecs[t] = v
                    log(f"[gptcache]   chunk {i}/{len(chunks)} done ({time.time() - t0:.0f}s)")
                    self.save()
        self.save()

    def __call__(self, text, **_):
        v = self.vecs.get(text)
        if v is None:  # not precomputed: fall back to the live library call
            v = _onnx().to_embeddings(text).astype(np.float32)
            self.vecs[text] = v
        return v


class GPTCacheAgent(Agent):
    """Agent whose memory is a real GPTCache instance (question -> SQL)."""

    def __init__(self, cfg: AgentConfig, embed_fn, threshold: float = 0.8, dimension: int = 768):
        super().__init__(cfg)
        from gptcache import Cache, Config
        from gptcache.manager import manager_factory
        from gptcache.processor.pre import get_prompt
        from gptcache.similarity_evaluation.distance import SearchDistanceEvaluation

        self.threshold = threshold
        self._dir = tempfile.mkdtemp(prefix="gptcache_")
        self._dm = manager_factory("sqlite,faiss", data_dir=self._dir, vector_params={"dimension": dimension})
        self.cache = Cache()
        self.cache.init(pre_embedding_func=get_prompt, embedding_func=embed_fn, data_manager=self._dm,
                        similarity_evaluation=SearchDistanceEvaluation(),
                        config=Config(similarity_threshold=threshold))

    def close(self):
        try:
            self._dm.close()
        except Exception:
            pass
        shutil.rmtree(self._dir, ignore_errors=True)

    def step(self, t, q, db, llm):
        from gptcache.adapter.api import get, put

        rec = Record(t=t, intent=q.skel.intent)
        t0 = time.perf_counter()
        rows, sql = None, None
        hit = get(q.text, cache_obj=self.cache)
        if hit:
            ok, res = db.run(hit)
            if ok:
                sql, rows = hit, res
                rec.path, rec.reused = "static", True
            else:
                rec.loud += 1
        if rows is None:
            r = llm.generate_sql(q.text, db.schema_doc())
            rec.sql_in, rec.sql_out, rec.llm_calls = r.in_tokens, r.out_tokens, rec.llm_calls + 1
            rec.llm_latency += r.latency
            rec.cost += r.cost
            ok, res = db.run(r.text) if (r.text or "").strip() else (False, None)
            rec.path = "llm"
            if ok:
                sql, rows = r.text, res
                put(q.text, sql, cache_obj=self.cache)
        if rows is not None:
            r2 = llm.generate_answer(q.text, rows)
            rec.resp_in, rec.resp_out = r2.in_tokens, r2.out_tokens
            rec.llm_calls += 1
            rec.llm_latency += r2.latency
            rec.cost += r2.cost
        self.last_entry = None
        rec.overhead_ms = (time.perf_counter() - t0) * 1000.0
        return rec, rows


def default_store_path() -> Path:
    return Path(os.environ.get("GPTCACHE_EMB", Path(__file__).resolve().parents[2] / "results" / "raw" / "gptcache_emb.npz"))
