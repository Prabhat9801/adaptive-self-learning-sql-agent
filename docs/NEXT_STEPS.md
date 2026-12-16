# Next steps: from this draft to a conference submission and the thesis

## Status (updated 2026-12-16)
**Done**
- Implementation (`src/driftmem`), DriftBench, 7 simulated-LLM experiments (10 seeds x 2000 queries), tuning, figures, tables, 11 passing tests.
- Real-LLM validation (E8): Claude Haiku 5.5, 3 seeds x 250 queries, est. spend USD 1.96 of the USD 2 cap.
- IEEE-format paper (`paper/main.pdf`, 10 pages) and CSVTU-format thesis (`thesis/`).
- References verified against arXiv/ACL pages (see `docs/LITERATURE.md`); code and papers pushed to GitHub.

**Main weakness a reviewer will raise:** main experiments use a *simulated* LLM on a *synthetic* database; the real-LLM run is small (3 seeds, wide CIs).

## Remaining (priority order)
1. Fill placeholders in `thesis/frontmatter/macros.tex` and chapters: roll/enrolment numbers, session, dates, hardware, team contributions, guide feedback (Sec. 3.5); run a plagiarism check and enter the similarity index.
2. Supervisor (Dr. J. P. Patra) review of the novelty statement and limitations.
3. Revoke any API key that was pasted into chat (console.anthropic.com).
4. Real benchmark databases: drift on BIRD/Spider databases with their question sets.
5. More real-LLM seeds (>= 5-10) and larger n for tighter confidence intervals; direct GPTCache run and, if code exists, MEM-SQL.
6. Decay, confidence tiers and quick validation showed no measurable effect: design a workload where they matter or present them as optional.
7. Remaining unconfirmed reference details (DAIL-SQL, Reflexion, FrugalGPT venues; CHESS; GPTCache arXiv id; MERIT venue); fresh literature search right before submission.
8. Choose a venue, check its CFP, anonymise if double-blind, put on arXiv after supervisor agrees.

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
