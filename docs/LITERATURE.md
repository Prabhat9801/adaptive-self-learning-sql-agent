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

## Verification status (checked 2026-12-16 against arXiv / ACL Anthology pages)

**Confirmed**
- **MEM-SQL**: full author list (8 authors); conclusion states it is "evaluated with static memory", that "how adding, updating and retiring memory affects performance in dynamic settings remains open", and that "HARE does not model schema drift". Headline numbers confirmed (EX 37.1 -> 50.0, -76.6% input tokens, -68.8% latency). This directly supports our novelty claim.
- **AgentSM**: abstract says -25% tokens / -35% trajectory length; the intro swaps them; Table 2 shows *higher* input tokens than two baselines. No schema-change discussion. **Do not quote its efficiency numbers without this caveat.**
- **Singh 2601.11687**: NL->Python (not SQL), cs.SE; abstract: 67% cache utilisation, 40-60% token reduction, 94.3% accuracy.
- **MeanCache**: Gill et al., IPDPS 2025 (earlier title "Privacy-Aware Semantic Cache for LLMs"). **Agentic Plan Caching**: Zhang et al., NeurIPS 2025 (v1: 46.62%, v2: 50.31% cost, 27.28% latency). **GPTCache**: NLP-OSS 2023, pp. 212-218. **Spider 2.0**: ICLR 2025 Oral. **Survey 2406.08426**: IEEE TKDE 2025. **MERIT**: authors confirmed (Wang, Kuang, Yu, Yao, He), no invalidation discussion found.

**Still unconfirmed (marked `verify` in refs.bib)**: DAIL-SQL venue (VLDB 2024?), Reflexion venue (NeurIPS 2023?), FrugalGPT venue (TMLR?), CHESS (arXiv only), GPTCache arXiv id, MERIT venue.

**Always**: re-run a literature search just before submission; this area moves fast.

## Re-verification (checked 2026-12-17, web search)

The six items listed above as "still unconfirmed" were re-checked. Results:

| Item | Result | Source |
|---|---|---|
| **DAIL-SQL** venue | **Confirmed:** PVLDB 17(5): 1132-1145, 2024, DOI 10.14778/3641204.3641221 (Gao, Wang, Li, Sun, Qian, Ding, Zhou) | [PVLDB page](https://vldb.org/pvldb/volumes/17/paper/Text-to-SQL%20Empowered%20by%20Large%20Language%20Models%3A%20A%20Benchmark%20Evaluation), [PDF](https://www.vldb.org/pvldb/vol17/p1132-gao.pdf) |
| **Reflexion** venue | **Confirmed:** NeurIPS 2023 (Advances in Neural Information Processing Systems 36, main track). The proceedings page lists authors Shinn, Cassano, Gopinath, Narasimhan, Yao; arXiv (and our bib) also lists Edward Berman. **Open point: check the author list against the proceedings PDF before final bib** | [NeurIPS proceedings](https://proceedings.neurips.cc/paper_files/paper/2023/hash/1b44b878bb782e6954cd888628510e90-Abstract.html) |
| **FrugalGPT** venue | **Confirmed:** Transactions on Machine Learning Research (TMLR), published 12/2024, OpenReview id cSimKw5p6R | [TMLR PDF](https://lchen001.github.io/papers/2024_FrugalGPT_TMLR.pdf), [mlanthology](https://mlanthology.org/tmlr/2024/chen2024tmlr-frugalgpt) |
| **CHESS** | **No main-conference venue found.** arXiv 2405.16755 (cs.LG, v3 Nov 2024); an ICML 2025 *workshop* poster (Multi-Agent Systems in the Era of Foundation Models) exists. Note: the arXiv v3 abstract says ~83% fewer LLM calls, the workshop abstract says ~93% fewer calls and 70% lower cost; **do not quote the call-reduction figure** | [arXiv](https://arxiv.org/abs/2405.16755), [ICML 2025 workshop page](https://icml.cc/virtual/2025/49375) |
| **GPTCache** arXiv id | **No arXiv paper found.** The paper is the ACL Anthology NLP-OSS 2023 entry 2023.nlposs-1.24 (pp. 212-218). The earlier guess "2311.18654" is unsupported; do not use it. (Unrelated: arXiv 2411.05276 "GPT Semantic Cache" is a different paper) | [ACL Anthology](https://aclanthology.org/2023.nlposs-1.24.pdf) |
| **MERIT** venue | **arXiv-only (preprint).** arXiv 2606.00547, cs.CL, 2 Jun 2026, UIC + Snowflake AI Research; no venue found. **Caution:** a *different* paper also named MERIT exists (ACL Anthology 2026.realm-1.70, training-free dual-polarity memory for text-to-SQL repair); cite by arXiv id to avoid confusion | [arXiv](https://arxiv.org/pdf/2606.00547) |

Status after this check: DAIL-SQL, Reflexion (venue), FrugalGPT confirmed; CHESS and MERIT confirmed as arXiv-only (CHESS workshop version aside); GPTCache has no arXiv id (ACL Anthology only). Not re-checked today: BIRD/Spider/DIN-SQL entries (still "?" in the table above).

### Suggested refs.bib updates (NOT applied; `paper/refs.bib` was not edited)
- `gao2024dailsql`: change to `@article` in PVLDB: journal `Proceedings of the VLDB Endowment`, volume 17, number 5, pages 1132--1145, year 2024, doi `10.14778/3641204.3641221`; remove the `verify` field.
- `shinn2023reflexion`: change to `@inproceedings` at NeurIPS 2023 (booktitle `Advances in Neural Information Processing Systems (NeurIPS)`, vol. 36); decide on the author list (with or without Edward Berman) after checking the proceedings PDF; remove `verify`.
- `chen2023frugalgpt`: change to `@article` in `Transactions on Machine Learning Research`, year 2024 (12/2024); remove `verify`.
- `talaei2024chess`: keep arXiv; optionally add note "ICML 2025 workshop version"; keep the call-reduction claim out of the text.
- `bang2023gptcache`: no change (ACL Anthology only; do not add an arXiv id).
- `merit2026`: keep arXiv; remove `verify` for venue (confirmed preprint-only as of 2026-12-17).
