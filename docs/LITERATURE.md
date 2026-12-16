# Literature notes

Status legend: **V** = read in the source (abstract/HTML, at least partly); **S** = known only via a model-extracted summary or search snippet; **?** = not read, cited from background knowledge. Everything marked S or ? must be checked against the PDF before submission.

## Closest work (memory / caching for text-to-SQL and agents)

| Paper | What it does | Relation to ours | Status |
|---|---|---|---|
| **AgentSM** (Biswal, Lei, Qin, Li, Narayanaswamy, Kraska; arXiv 2601.15709, Jan 2026) | Stores agent execution trajectories as structured markdown (phases: exploration / execution / validation), retrieves the trajectory of the most similar question within the same database (MiniLM + FAISS), merges frequent tool sequences into composite tools. Spider 2.0 Lite; reports 44.8% EX with Claude 4 Sonnet. | Reuses *reasoning paths* of an agent; memory is static and evaluated on a fixed database. No confidence, decay or schema-change handling in the parts read. Closest "agent memory" baseline. | V (abstract + method), rest S |
| **MEM-SQL** (Wang et al.; arXiv 2611.18338, Nov 2026) | Three memory layers: whole-query templates with typed slots, reusable SQL components, schema concepts; on-demand schema linking; HARE benchmark (1,600 requests from 823 verified queries over four datasets). Reports mean EX 37.1% -> 50.0%, 76.6% fewer input tokens, 68.8% lower latency; multi-query requests drop from 56.7% to 29.7%. | Slot-template reuse is *not* our novelty. According to a summary (S), its memory is static, schema drift is not modelled and adding/retiring memory is untested; this is the gap our work targets. | abstract V; limitations S |
| **Semantic Caching + Intent-Driven Context Optimization** (Singh; arXiv 2601.11687) | Dual-threshold semantic cache (0.995 return, 0.50 reference-guided generation) for NL-to-Python analytics; intent-driven prompt assembly. Reports 67% cache utilisation, 40-60% token reduction, 94.3% accuracy on proprietary production data (10k+ queries). | Closest to our tiered decision; differs in domain (Python), no external baseline, no drift, no evolving confidence. | abstract V; numbers beyond abstract S |
| **MERIT** (arXiv 2606.00547; "Learning to Retrieve: Dual-Level Long-Term Memory for Text-to-SQL Agents") | RL-trained retrieval of long-term memory at multiple horizons for interactive text-to-SQL agents. | Learns *what to retrieve*; ours decides *whether reuse is still valid*. Training-free. | S (search snippet) |
| **Agentic Plan Caching** (arXiv 2506.14852) | Caches structured plan templates of LLM agents; reports ~46.6% (arXiv v1) to 50.3% (OpenReview) cost reduction. | General agents, not SQL; no drift. | S |
| **GPTCache** (Bang, NLP-OSS @ EMNLP 2023) | Embedding-similarity semantic cache for LLM responses. | Baseline family ("GPTCache-style"); static threshold, not SQL-aware. | ? |
| **MeanCache** (arXiv 2403.02694) | User-side semantic cache with context-chain checking; reports higher precision than GPTCache on its own benchmark. | Baseline family. | S |
| Other text-to-SQL memory work cited in MEM-SQL's related work: LPE-SQL, Memo-SQL, SDAM, BIRD-History, MIRA, MaP-SQL, Tk-Boost, A-MEM | experience/knowledge-base/repair memories | Not read; arXiv IDs came from a summary | S |

## Foundations

| Paper | Use in our paper | Status |
|---|---|---|
| Spider (Yu et al., EMNLP 2018) | benchmark background | ? |
| BIRD (Li et al., NeurIPS 2023, arXiv 2305.03111) | benchmark background / future integration | ? |
| Spider 2.0 (Lei et al., arXiv 2411.07763) | enterprise, agentic setting | S (snippet) |
| DIN-SQL (Pourreza & Rafiei, NeurIPS 2023, arXiv 2304.11015) | text-to-SQL pipelines | ? |
| DAIL-SQL (Gao et al., VLDB 2024, arXiv 2308.15363) | demonstration retrieval | ? |
| CHESS (Talaei et al., arXiv 2405.16755) | schema filtering and revision | ? |
| Survey "Next-Generation Database Interfaces" (arXiv 2406.08426) | overview | S |
| Reflexion (Shinn et al., arXiv 2303.11366) | agent memory of reflections | ? |
| FrugalGPT (Chen et al., arXiv 2305.05176) | cost reduction by routing | ? |

## To verify before submission (checklist)

1. **AgentSM**: the abstract claims -25% token usage and -35% trajectory length, the introduction (contribution 4) swaps these (25% shorter trajectories, 35% better accuracy), and Table 2 (as read) shows *higher* input tokens (300K vs 200K) than SpiderAgent/CodingAgent baselines. Re-read Table 2 and the ablation (Table 3 in the summary: 52.0% EX on a 75-question sample) in the PDF before quoting any efficiency claim. Do not cite its 25%/35% figures without resolving this.
2. **MEM-SQL**: confirm the limitations (static memory, no schema drift, add/update/retire untested) in the full text; confirm backbone and benchmark numbers (model names in the paper were reported by the summary as e.g. "Gemini4-Argon", "GPT6-Luna" and could not be checked). Confirm the full author list (Wang, Pei, Hou, Liu, Chen, Li, Luo, Du per the page read).
3. **Singh 2601.11687**: the reference list obtained was a summary and contained suspicious placeholder-looking arXiv IDs; do not copy its references. Confirm the 23.1% / 44.2% / 67.3% cache-return / guided / total split (summary-sourced).
4. **MERIT 2606.00547**: author list, final title, and whether "MERIT" is the method name; abstract not read in full.
5. **Agentic Plan Caching 2506.14852**: author list; reconcile 46.62% (arXiv v1) vs 50.31% cost reduction (OpenReview).
6. **MeanCache 2403.02694**: author list (one source said "Zhu et al.", background knowledge says Gill et al.) and venue; the arXiv title also changed between versions ("Privacy-Aware Semantic Cache for LLMs").
7. **GPTCache**: page numbers and the arXiv identifier (a summary suggested 2311.18654 but this was not confirmed).
8. **Spider 2.0**: author list and venue (ICLR 2025?).
9. **BIRD, DIN-SQL, DAIL-SQL, CHESS, Reflexion, FrugalGPT, survey 2406.08426**: confirm author lists/venues in `paper/refs.bib` (entries use `others` where unsure).
10. Re-run a literature search just before submission: this area moves quickly (several of the closest papers appeared within the last 12 months).
