# Base Paper, Hamara Contribution aur Supporting Papers

**Project:** Drift-Aware Adaptive Memory for LLM-Based Text-to-SQL Agents
(Original idea: Adaptive Self-Learning SQL Agent; dekho [original_idea.txt](original_idea.txt))

Is document mein teen cheezein hain: hamara base paper kaunsa hai, hum uske upar kya naya kar rahe hain, aur baaki reference papers mein kya hota hai. Saari entries [../paper/refs.bib](../paper/refs.bib) se hain. Detailed notes aur verification status [LITERATURE.md](LITERATURE.md) mein hain.

---

## 1. Problem (short mein)

Aaj ke LLM-based SQL agents har sawaal ko shuru se solve karte hain: schema padhna, LLM se SQL banwana, validate aur execute karna, phir jawab ke liye dobara LLM call. Yeh tab bhi hota hai jab lagbhag wahi sawaal pehle pucha ja chuka ho. Isse token cost badhti hai, response slow hota hai, aur system pichhli queries se kuch nahi seekhta.

Memory se SQL reuse karna iska solution hai, lekin isme ek naya khatra hai: agar database ka **schema ya data badal jaye** (drift), to purani memory se **galat SQL reuse** ho sakta hai. Yeh galti kabhi error deti hai (loud), aur kabhi chupchap galat answer de deti hai (silent).

---

## 2. Base Paper: MEM-SQL

**MEM-SQL: Memory-Empowered Text-to-SQL**
Wang, Pei, Hou, Liu, Chen, Li, Luo, Du. arXiv 2611.18338, Nov 2026.

**Isme kya hota hai:**
- Teen memory layers: (1) typed slots wale poore query templates, (2) reusable SQL components, (3) schema concepts
- Schema linking sirf zaroorat padne par (on-demand)
- Apna HARE benchmark: 1,600 requests, 823 verified queries, 4 datasets
- Results: execution accuracy 37.1% se 50.0%, **76.6% kam input tokens**, **68.8% kam latency**

**Isko base paper kyun liya:**
- Yeh hamare idea ke sabse kareeb hai (memory se SQL template reuse karke cost kam karna)
- Iski kami paper khud maanta hai. Conclusion mein likha hai ki yeh "static memory" ke saath evaluate hua hai, memory add/update/retire karne ka asar "open" hai, aur HARE "schema drift model nahi karta"
- Hamara paper theek yahi gap bharta hai

**One-line framing:** MEM-SQL ne dikhaya ki memory reuse se cost kam hoti hai. Hum dikhate hain ki jab database badle, tab bhi woh reuse **safe** kaise rahe.

---

## 3. Hamara Idea aur Contribution

**Hum kya claim NAHI karte:** template reuse ya semantic caching naya hai. Yeh MEM-SQL aur GPTCache pehle se karte hain.

**Hamara claim:** database badalne par memory reuse ki **safety**.

**Contributions:**
1. **Problem formulation:** text-to-SQL agents ke liye "drift ke dauraan safe memory reuse" ko define kiya, aur loud staleness (error aata hai) ko silent staleness (galat answer, koi error nahi) se alag kiya.
2. **DriftMem (method):**
   - **Schema-version-aware evolving memory:** har memory entry ko pata hai ki woh kin tables/columns par depend karti hai
   - **Fingerprint-based, dependency-level invalidation:** schema ya data badalne par sirf wahi entries hatti hain jo affected hain. Poori memory flush nahi hoti
   - **Confidence with decay and feedback:** success par confidence badhta hai, failure par ghatta hai, aur unused entry dheere-dheere decay hoti hai
   - **Three-tier decision engine:** high confidence par seedha reuse, medium par reuse + quick validation, low par full LLM reasoning
   - **Template response engine:** simple results (COUNT, SUM, TOP-N) ka jawab bina LLM ke
3. **DriftBench (benchmark):** repeated-query workload generator jisme benign, loud aur silent drift hota hai. Real SQLite databases par chalta hai, correctness execution se check hoti hai.
4. **Evaluation:** no memory, GPTCache-style cache, static template memory (feedback ke saath aur bina), aur flush-on-change se comparison. Saath mein ablations, poll-interval sweep aur no-drift control.

**Limitation (honestly batana hai):** main experiments (E1–E7) simulated LLM par chale hain. Ek chhota real-LLM test (E8: Claude Haiku 5.5, 4 seeds × 250 queries) bhi hai. Isliye results memory/decision layer ka behaviour dikhate hain, real model ki language understanding nahi.

---

## 4. Supporting Papers

### 4.1 Sabse close competitors (memory / caching)

| Paper | Isme kya hota hai | Hamare kaam se relation |
|---|---|---|
| **AgentSM** (Biswal et al., arXiv 2601.15709, 2026) | Agent ke poore reasoning path (exploration, execution, validation) ko memory mein store karta hai aur same database ke sabse similar sawaal ka path dobara use karta hai. Spider 2.0 Lite par 44.8% EX. | Doosra sabse close paper. Memory static hai, schema change handle nahi karta. Iske efficiency numbers bina caveat quote mat karna (abstract aur tables mein mismatch hai). |
| **Semantic Caching + Intent-Driven Context Optimization** (Singh, arXiv 2601.11687, 2026) | Dual-threshold cache: 0.995 similarity par seedha jawab, 0.50 par reference-guided generation, uske neeche fresh generation. 67% cache use, 40–60% token bachat. | Hamare three-tier decision ka sabse close idea. Lekin NL-to-Python hai (SQL nahi), data proprietary hai, aur na drift handle karta hai na confidence update karta hai. |
| **MERIT** (Wang et al., arXiv 2606.00547, 2026) | Text-to-SQL agents ke liye dual-level long-term memory, jiska retrieval RL se train hota hai. | MERIT seekhta hai ki memory se kya nikalna hai. Hum decide karte hain ki memory ab bhi valid hai ya nahi. Hamara method training-free hai. |
| **Agentic Plan Caching** (Zhang et al., NeurIPS 2025) | General LLM agents ke plans ko templates ki tarah cache karke cost ~46–50% kam karta hai. | Motivation ke liye: plan/template reuse se cost bachti hai. SQL-specific nahi hai, drift nahi. |
| **GPTCache** (Bang, NLP-OSS @ EMNLP 2023) | Open-source semantic cache: query embedding similar ho to purana LLM jawab return karta hai. | Hamara **baseline** ("GPTCache-style"). Threshold fixed hai aur SQL-aware nahi hai. |
| **MeanCache** (Gill et al., IPDPS 2025) | User-side semantic cache jo conversation context bhi check karta hai. GPTCache se better precision. | Semantic cache family ka doosra example. Drift handle nahi karta. |

### 4.2 Text-to-SQL benchmarks

| Paper | Isme kya hota hai | Hamare kaam se relation |
|---|---|---|
| **Spider** (Yu et al., EMNLP 2018) | Cross-domain text-to-SQL ka standard benchmark. | Background. Single-shot hai, repeated queries ya drift nahi. |
| **BIRD** (Li et al., NeurIPS 2023) | Bade, real-world databases wala benchmark, jisme dirty data aur efficiency bhi check hoti hai. | Background aur future integration. |
| **Spider 2.0** (Lei et al., ICLR 2025) | Enterprise-level, agentic text-to-SQL workflows. | Real enterprise setting dikhane ke liye. Yahi wajah hai ki humne DriftBench banaya. |

### 4.3 LLM-based Text-to-SQL methods (jo har query scratch se solve karte hain)

| Paper | Isme kya hota hai | Hamare kaam se relation |
|---|---|---|
| **DIN-SQL** (Pourreza & Rafiei, NeurIPS 2023) | Query ko chhote steps mein todkar (decomposition) LLM se SQL banwata hai, saath mein self-correction. | Har query par multiple LLM calls. Yahi cost problem hum kam karte hain. |
| **DAIL-SQL** (Gao et al., 2023) | LLM prompting ke liye examples ka selection aur organization; text-to-SQL ka benchmark evaluation. | Example retrieval ka idea, lekin har query ke liye full LLM generation. |
| **CHESS** (Talaei et al., 2024) | Schema filtering, candidate generation aur revision ka multi-agent pipeline. | Accurate hai lekin mehenga. Hamari memory aise pipeline ke upar lag sakti hai. |
| **Survey: Next-Generation Database Interfaces** (Hong et al., IEEE TKDE 2025) | LLM-based text-to-SQL ka complete survey. | Field ka overview dene ke liye. |

### 4.4 Agents aur cost reduction

| Paper | Isme kya hota hai | Hamare kaam se relation |
|---|---|---|
| **Reflexion** (Shinn et al., 2023) | Agent apni galtiyon par verbal reflection likhkar memory mein rakhta hai aur agli baar better karta hai. | "Bina retraining ke seekhna" ka foundation. Hamara feedback-based confidence update isi line ka hai. |
| **FrugalGPT** (Chen, Zaharia, Zou, 2023) | Sasta model pehle try karo aur zaroorat ho to mehenge par jao (LLM cascade/routing) taaki cost kam ho. | Cost-aware routing ka idea. Hamara decision engine bhi route chunta hai: reuse, validate ya full LLM. |

---

## 5. Comparison Summary

| Feature | MEM-SQL | AgentSM | Singh | GPTCache | **Hamara (DriftMem)** |
|---|---|---|---|---|---|
| SQL-specific | Haan | Haan | Nahi (Python) | Nahi | **Haan** |
| Template / pattern reuse | Haan (slots) | Trajectories | Partial | Nahi (sirf response cache) | **Haan (slots)** |
| Confidence-based routing | Sirf gate | Nahi | 2 thresholds | 1 threshold | **3-tier** |
| Success/failure se confidence update | Nahi | Nahi | Nahi | Nahi | **Haan** |
| Memory decay / promotion | Nahi | Nahi | Nahi | Nahi | **Haan** |
| Schema-change invalidation | Nahi (khud limitation maana) | Nahi | Nahi | Nahi | **Haan (dependency-level)** |
| Response template engine (simple results bina LLM) | Nahi | Nahi | Partial (charts) | Nahi | **Haan** |
| User feedback loop | Nahi | Nahi | Nahi | Nahi | **Haan** |

---

## 6. Submission se pehle

- In entries ka venue abhi confirm nahi hai (refs.bib mein `verify` field laga hai): **DAIL-SQL** (VLDB 2024?), **Reflexion** (NeurIPS 2023?), **FrugalGPT** (TMLR?)
- Kai papers sirf abstract/summary se padhe gaye hain. Status [LITERATURE.md](LITERATURE.md) mein hai. Inhe PDF se check kar lena.
- Yeh field tezi se badal raha hai, isliye submission se theek pehle ek baar naya literature search kar lena.
