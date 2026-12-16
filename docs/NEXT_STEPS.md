# Next steps: from this draft to a conference submission and the thesis

## Status (2026-12-16)
- Implementation, benchmark (DriftBench), 7 experiments, figures, tables and a compiled 9-page IEEE-format paper exist (`paper/main.pdf`).
- Everything is evaluated with a **simulated LLM** on a **synthetic database**. This is the main weakness a reviewer will raise.

## Must do before submitting (priority order)
1. **Real LLM run.** Implement `LLMBackend` for one hosted or local model (e.g. via an OpenAI-compatible endpoint), keep `SimulatedLLM` as the control, and re-run E1 with at least 300-500 queries per seed. Report real token counts from the API instead of the estimator.
2. **Real benchmark databases.** Build drift on a BIRD or Spider database (rename/recode/rescale real columns) so the study is not single-schema/synthetic. Use the BIRD question set for queries.
3. **Verify literature.** Work through the checklist at the end of `docs/LITERATURE.md` (author lists, venues, AgentSM/MEM-SQL claims). Do a fresh search just before submitting.
4. **Direct baselines.** Run GPTCache itself (not only the re-implementation) and, if code exists, MEM-SQL.
5. **Strengthen or drop weak components.** Decay, confidence tiers and quick validation showed no measurable effect. Either design a workload where they matter (non-stationary popularity, undetected drift, poll interval large) or present them as optional.
6. **Supervisor review** of the novelty statement and of the honesty/limitations section.
7. Fill in author names, affiliation, and an anonymised version if the venue is double-blind.

## Conference targets (deadlines NOT verified - check official CFPs)
- Realistic: workshops at EMNLP/ACL/NeurIPS/VLDB on LLM agents, NL2SQL, data management for LLMs; IEEE/Springer student-friendly applied-AI conferences.
- Stretch: VLDB / SIGMOD (industry or short papers), EMNLP industry track.
- Put the paper on arXiv after the supervisor agrees.

## Thesis outline (reuse the paper as chapters 4-6)
1. Introduction (motivation, problem, contributions)
2. Background (text-to-SQL, LLM agents, caching/memory)
3. Literature review (expand `docs/LITERATURE.md`)
4. System design (memory, fingerprints, decision engine, response router)
5. DriftBench and experimental methodology
6. Results and analysis (all experiments + real-LLM study)
7. Discussion, limitations, threats to validity
8. Conclusion and future work
Appendices: hyper-parameters, full tables, code structure, reproduction steps.

## Reproduce
See README.md. Test seeds 0-9, validation seeds 100-102. Raw results: `results/raw/`.
