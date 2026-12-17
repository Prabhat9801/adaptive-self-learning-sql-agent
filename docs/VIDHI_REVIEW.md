# Review of Vidhirani's E12/E13 contribution (commits a6e129c, 1784904)

Scope: `gptcache_real.py`, `run_gptcache.py`, `run_stress.py`, `tests/test_gptcache_stress.py`, edits to `agent.py/memory.py/runner.py/workload.py`, her three docs, `results/gptcache`, `results/stress`.

## Findings
1. **Real-GPTCache baseline is fair and honestly described.** Key = full question text embedded with the library's own Onnx encoder (literals included, so "Finance avg salary" and "HR min salary" look nearly identical). Stored value = generated SQL. On hit the cached SQL is run as-is; on execution error it falls back to the LLM and `put`s the result. No invalidation or feedback (vanilla GPTCache). Same cost accounting as the other baselines. The embedding memoisation uses the unchanged library call, so vectors are identical. Threshold note (s ≡ cosine ≥ 2s−1) is correct.
2. **Caveat (should be stated whenever E12 is cited):** DriftBench, simulated LLM, GPTCache default settings; it was designed for chat-style prompt caching, not parameterised SQL. High wrong-reuse is mostly literal confusion (76% even with no drift), not drift. E12 was not run on Spider/BIRD.
3. **`feedback="verify"`:** logic is sound. A thumbs-down sets `Entry.suspect`; the next lookup skips reuse and regenerates; `_store` clears the flag. It uses the same feedback signal as `confidence` mode, so no hidden advantage. Defaults (`suspect=False`, `feedback` other values) leave E1–E11 unchanged; the base row of E13 (Ours 98.7 / 155.0 / 0.8) equals E1. Minor: if the regeneration fails to execute, the flag stays set (safe direction: more LLM calls).
4. **Docs vs results:** all E12 and E13 numbers in `TEST3_TEST4_RESULTS.md` match `results/*/REPORT.md` (spot-checked every table row cited). MEM-SQL description (three memory layers, HARE 1,600 requests/823 queries, static-memory and no-drift statements) matches `docs/LITERATURE.md` (layers verified from the abstract; the "static memory / no schema drift" statements are from the conclusion, partly via a summary).
5. **Tests:** 32 passed, 1 skipped (gptcache not installed in the venv; run `pip install -r requirements-gptcache.txt` to un-skip, not needed for the paper).
6. No secrets or personal paths in her files.

## Fixed
- `REFERENCE_PAPERS.md`: E8 was "3 seeds × 250" → "4 seeds × 250".

## For Vidhi to double-check
- Nuance for the paper: "quick validation never fires/catches anything" holds on DriftBench only (silent drift keeps queries non-empty and valid).
- Under slow monitoring, confidence tiers *hurt* (−2 pp EX); this is a real limitation of our design and should be reported, not hidden.
