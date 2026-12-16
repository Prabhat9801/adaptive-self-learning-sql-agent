> **Note (superseded in part; some details here were corrected later):** MeanCache authors are Gill et al. (IPDPS 2025), not Zhu et al.; the GPTCache arXiv id below is unconfirmed; AgentSM/MEM-SQL claims were checked in `docs/LITERATURE.md`. this was the first literature scan. The project later narrowed to *safe memory reuse under schema/data drift*; see README.md, docs/LITERATURE.md and docs/NEXT_STEPS.md for the current plan.

# Adaptive Self-Learning SQL Agent: Research Analysis and Roadmap

> Status: literature scan done on 2026-12-16. Numbers marked (!) came from model-extracted summaries, not verbatim text. **Verify them against the PDF before citing.**

---

## 1. Sabse close papers (related work)

| # | Paper | Kya karta hai | Key result | Hamare liye matlab |
|---|---|---|---|---|
| 1 | **AgentSM** (Biswal et al., AWS/Berkeley/Snowflake, arXiv 2601.15709, Jan 2026) | Agent ke **execution trajectories** ko structured markdown mein store karta hai, same-DB similar question pe reuse karta hai. Composite tools bhi banata hai. | Spider 2.0 Lite pe 44.8% EX (Claude 4 Sonnet). Latency ~247s vs 363s baseline. | Closest "agent memory" paper. **Lekin:** uska 25% token reduction claim Table 2 se match nahi karta (input tokens actually zyada hain). Intro aur abstract mein metrics swap hain. Memory static hai, koi confidence ya decay nahi. |
| 2 | **MEM-SQL** (Wang et al., HKU/NUS/HKUST, arXiv 2611.18338, Nov 2026) | 3-layer memory: query **templates with typed slots**, reusable SQL components, schema concepts. On-demand schema linking. HARE benchmark (1,600 requests). | EX 37.1% to 50.0%, 76.6% fewer input tokens, 68.8% lower latency. | **Sabse bada competitor.** Template slots wala idea already exist karta hai. Lekin uski khud ki limitations hain: static memory only, schema drift model nahi kiya, update/retire untested. **Yahi hamara gap hai.** |
| 3 | **Semantic Caching + Intent-Driven Context Optimization** (Singh, arXiv 2601.11687) | Dual-threshold cache: 0.995 pe return, 0.50 pe reference-guided generation, uske neeche fresh generation. NL-to-Python (SQL nahi). | 67% cache utilization, 40-60% token reduction, 94.3% accuracy (production, proprietary data). | Hamare 3-tier decision ka closest cousin. Lekin: single author, no external baseline, proprietary data, Python hai SQL nahi, learning/decay nahi. |
| 4 | **Agentic Plan Caching** (arXiv 2506.14852) | Agent plans ko templates ki tarah cache karta hai. | ~46-50% cost reduction (v1 vs OpenReview versions mein number alag hai). | General agents, SQL-specific nahi. |
| 5 | **MERIT** (arXiv 2606.00547) | RL-trained dual-level long-term memory retrieval for text-to-SQL agents. | Fewer tokens than ablations. | Retrieval ko learn karta hai. Hum rule/stat-based decision karenge (training-free). |
| 6 | **GPTCache** (arXiv 2311.18654) | Query embedding similarity se LLM response cache. | - | Baseline. Static threshold, SQL-aware nahi. |
| 7 | **MeanCache** (Zhu et al., WWW 2025, arXiv 2403.02694) | User-side semantic cache, context chain check. | Precision 0.72 vs GPTCache 0.52. | Baseline. |
| 8 | LPE-SQL, Memo-SQL, SDAM, BIRD-History, MIRA, MaP-SQL, Tk-Boost | Experience/knowledge-base/repair memory for text-to-SQL. | - | MEM-SQL ke related work se mile (!) arXiv IDs verify karne hain. |

### Foundation papers (padhne zaroori)
- **Text-to-SQL core:** DIN-SQL, DAIL-SQL, C3, MAC-SQL, CHESS, RAT-SQL
- **Benchmarks:** Spider, BIRD, Spider 2.0 (arXiv 2411.07763), BEAVER
- **Surveys:** arXiv 2406.08426 (Next-Gen DB Interfaces), 2408.05109, 2407.15186
- **Agent memory:** Reflexion, Voyager, MemGPT, A-MEM, Mem0, ExpeL
- **Cost reduction:** FrugalGPT

---

## 2. Gap analysis: kya missing hai

| Feature | AgentSM | MEM-SQL | Semantic Cache (Singh) | GPTCache | **Hamara idea** |
|---|---|---|---|---|---|
| SQL-specific | Yes | Yes | No (Python) | No | **Yes** |
| Template/pattern reuse | Trajectories | Yes (slots) | Partial | No | Yes (via slots) |
| **Confidence-based routing (3-tier)** | No | Gate only | 2 thresholds | 1 threshold | **Yes** |
| **Confidence update from success/failure** | No | No | No | No | **Yes** |
| **Memory decay / promotion** | No | No | No | No | **Yes** |
| **Schema-change invalidation** | No | No (stated limitation) | No | No | **Yes** |
| **Response template engine (skip LLM for simple results)** | No | No | Partial (charts) | No | **Yes** |
| User feedback loop | No | No | No | No | **Yes** |

### Honest novelty statement
- **Template reuse aur semantic caching ab novelty nahi hain.** MEM-SQL aur GPTCache already karte hain. Isko claim mat karna.
- **Hamari real novelty:** (a) **evolving memory** (confidence update, decay, promotion, schema-version invalidation) jo MEM-SQL khud "future work" bolta hai, aur (b) **cost-aware adaptive decision engine** jo similarity, success history, schema version aur token-saving potential se route decide karta hai, aur (c) **template response engine** jo output-side LLM call bhi bachata hai.
- Jo "hum behtar hain" claim karenge, wo **experiments se prove** karna hoga, claim se nahi.

---

## 3. Research questions (paper ke liye)

- **RQ1:** Adaptive decision engine static-threshold caching (GPTCache-style) se kitna behtar hai, accuracy aur cost dono mein?
- **RQ2:** Confidence update + decay se wrong-reuse rate kitna kam hota hai?
- **RQ3:** Schema-version invalidation drift ke baad stale SQL kitna rokta hai? (MEM-SQL ne ye test nahi kiya.)
- **RQ4:** Template response engine se kitne LLM calls aur tokens bachte hain?
- **RQ5:** Memory ke saath cost aur latency kaise improve hoti hai jab query workload repeat hota hai?

---

## 4. Risks (abhi se pata hona chahiye)

1. **Wrong-reuse:** "sales 2023" vs "sales 2024" ka embedding similar hoga. Fix: parameterized slots + slot-value check.
2. **MEM-SQL se overlap:** Related work mein clearly differentiate karo. Unka HARE benchmark ya similar workload use karke compare karo.
3. **Token saving claim (50-80%):** Abhi hypothesis hai. MEM-SQL ke 76.6% aur Singh ke 40-60% ke range mein hai, to realistic hai, lekin apne results dikhane honge.
4. **Cold start:** Pehle kuch queries mein memory empty hogi. Workload simulation mein warm-up curve dikhao.
5. **Evaluation:** Spider/BIRD single-shot benchmarks hain, repeat nahi. Repeated-query workload khud banana padega (rephrase, parametric change, structural change). HARE ka design follow kar sakte ho.

---

## 5. Implementation plan

### Phase 1: Baseline (Week 1-2)
- Database: SQLite/PostgreSQL + Spider ya BIRD subset
- Vanilla LLM SQL agent (schema, generate, validate, execute, respond)
- Metrics logging: tokens, latency, cost, EX

### Phase 2: Memory layer (Week 3-4)
- Preprocessing + entity extraction
- Embedding (sentence-transformers) + vector store (FAISS/Chroma)
- SQL parameterization (sqlglot se literals ko typed slots banana)
- Store: intent, SQL template, tables/columns, confidence, reuse_count, schema_version, timestamp

### Phase 3: Adaptive Decision Engine (Week 5-6)
- Score = f(semantic sim, intent match, success rate, schema version, feedback)
- Tiers: >95% direct reuse, 70-95% reuse + quick validation (EXPLAIN / dry run), <70% full LLM
- **Thresholds hardcode mat karo:** validation set pe tune karo aur sensitivity analysis dikhao.

### Phase 4: Memory evolution (Week 7)
- Success: confidence up. Failure: confidence down. Unused: decay. Schema hash change: invalidate.
- Better SQL mile to replace karo.

### Phase 5: Response router (Week 8)
- Template responses for COUNT/SUM/AVG/MAX/MIN/TOP-N. LLM sirf complex analytical results ke liye.

### Phase 6: Evaluation (Week 9-11)
- **Baselines:** (1) vanilla agent, (2) GPTCache-style fixed threshold, (3) few-shot retrieval (DAIL-SQL style), (4) MEM-SQL jaisa template memory (agar code mile, nahi to simplified reimplementation)
- **Workload:** Spider/BIRD se banaya repeated workload with rephrases, parametric changes, structural changes + schema-drift scenario
- **Metrics:** EX, tokens/query, latency, cost, hit rate, **wrong-reuse rate**, cold-start curve
- **Ablations:** decision engine off, decay off, schema invalidation off, response templates off
- Multiple LLMs (ek closed, ek open) aur multiple runs/seeds, mean aur std report karo.

### Phase 7: Writing (Week 12+)

---

## 6. Paper structure (conference format)

1. Abstract
2. Introduction (problem, gap, contributions: 3-4 bullets)
3. Related Work (section 1 ki table se)
4. Methodology (architecture diagram, decision engine formula, memory evolution rules)
5. Experimental Setup (datasets, baselines, metrics, LLMs)
6. Results (main table, ablation, cost, cold-start curve, wrong-reuse analysis)
7. Discussion and Limitations (honest, e.g. domain, cold start, multi-query composition)
8. Conclusion and Future Work

**Thesis:** Same content, lekin zyada detail: full literature review, system design, implementation chapters, detailed experiments, appendices.

---

## 7. Conference targets

Abhi koi deadline verify nahi kiya (!), **official CFP pe check karo**. Suggested type:
- **Tier-1 (stretch):** VLDB, SIGMOD, EMNLP / ACL (industry/demo tracks)
- **Realistic for a minor project:** IEEE/Springer student-friendly conferences (ICCCNT, ICACCI, ICDM workshops), ACL/EMNLP/NeurIPS workshops (NL2SQL, LLM agents)
- **Alternative:** arXiv preprint pehle, phir conference

Tip: workshop paper (4-6 pages) ek achha pehla target hai. Full paper results strong hone par.

---

## 8. Immediate next steps (is hafte)

1. MEM-SQL aur AgentSM ke **full PDF khud padho** (summary se kaam mat chalao) aur related-work ke arXiv IDs verify karo.
2. Ye decide karo: kaunsa DB aur dataset (Spider subset ya BIRD ya custom).
3. Kaunsa LLM (API cost vs open-source, e.g. Qwen/Llama locally).
4. Baseline agent banao aur 100 queries pe metrics measure karo.
5. Guide/mentor ke saath novelty statement discuss karo.
