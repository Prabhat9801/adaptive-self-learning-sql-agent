# Venues: kahan submit kar sakte hain

> Searched on 2026-12-17 (web search, official pages where found). **Koi deadline yahan "confirmed open" nahi hai.** Jo bhi date likhi hai wo search result se aayi hai aur kai already nikal chuki hain. Submit karne se pehle har venue ka **official CFP page** zaroor dekho. Jo cheez verify nahi hui, uspar **UNVERIFIED** likha hai.

## Hamare paper ka profile (venue chunne ke liye)
- Topic: LLM text-to-SQL agents ki memory + database schema drift (invalidation), DriftBench benchmark.
- Strength: naya problem framing, benchmark, honest multi-benchmark evaluation (synthetic, Spider, BIRD).
- Weakness (reviewer ko dikhegi): main experiments simulated LLM par, real-LLM run chhota (E11: 2 seeds), asli MEM-SQL/AgentSM code se comparison nahi. Isliye **workshop / short-paper / regional conference** realistic hain, top main track nahi. Dekho `docs/FINAL_VERDICT.md`.
- Format: 12-page IEEE draft abhi (`paper/main.pdf`); workshop ke liye 4-8 page version banani padegi.

## 1. arXiv (preprint)
| | |
|---|---|
| Categories | cs.DB (primary dhoondho), cs.CL ya cs.AI cross-list. Final choice authors ka |
| Kyun fit | Timestamp, citation, workshop/conference reviewers ko link de sakte ho. Free |
| Risk / dhyaan | Search results ke mutabiq: **pehli baar kisi category mein submit karne par endorsement chahiye** (institutional email ab auto-endorse ke liye kaafi nahi, 2026 policy), aur **2 submissions per calendar month** ki limit report hui hai. Ye details sources mein thodi alag-alag thi, to **arXiv ka current endorsement help page check karo** aur pehle se endorser (Dr. Patra ya kisi published author) dhoondh lo |
| Sources | [arXiv endorsement help](https://info.arxiv.org/help/endorsement.html), [arXiv blog Dec 2025](https://blog.arxiv.org/arxiv/2025/12/10/updated-endorsement-policy-for-arxiv-mathematics) |

## 2. Workshops (research-grade, short papers)
| Venue | Kyun fit | Format / deadline (jo mila) | Risk |
|---|---|---|---|
| **Workshop on Reliable NL2SQL for Enterprise AI (ReNL2SQL), Cross-AI Symposium** | Seedha NL2SQL, reliability, failure analysis, cost-efficient query generation. Hamare drift + safe reuse ka topic fit hai | Listing ke mutabiq submission deadline **26 Oct 2026 (nikal chuka)**; page "2027" path dikhata hai, dates inconsistent. **Check CFP.** [CFP listing](https://www.aclweb.org/portal/node/14623), [announcement](https://groups.google.com/g/multimodal-ai/c/eyr0eEXLuzY) | Is cycle ka deadline gaya; agle cycle ya extended deadline ka dekho. Details UNVERIFIED |
| **DEEM (Data Management for End-to-End Machine Learning), SIGMOD workshop** | Data management + ML systems; LLM agent memory/maintenance fit ho sakta hai | Pichli editions: regular **8 pages**, short **4 pages**, ACM format (DEEM'25 ke baare mein search result). **2027 CFP nahi mila.** Official site: deem-workshop.org (check CFP) | Topic thoda dur ho sakta hai (ML pipelines pe focus); acceptance risk medium |
| **TRL (Table Representation Learning), NeurIPS workshop** | Structured/tabular data aur LLM; text-to-SQL kabhi kabhi aata hai | Pichli editions: short **4 pages**, regular **8 pages** (NeurIPS format); **2026/2027 call nahi mili**. Site: [table-representation-learning.github.io](https://table-representation-learning.github.io) | Focus table representation par hai, hamara memory/drift angle shayad door lage; check CFP |
| **DASHSys 2026 (VLDB 2026 workshop, data-centric agents)** | LLM agents + systems | Search mein sirf announcement mila, **deadline/page limit nahi mila**. [info](https://uk.linkedin.com/in/kz4225) | Event Sept 2026 ka tha, ab cycle band; agli edition ka dekho. UNVERIFIED |
| **ACL 2026 SURGeLLM** (structured understanding/retrieval/generation, Text-to-SQL) | Text-to-SQL explicitly topic | Direct submission deadline **5 March 2026 (nikal chuka)**. [CFP](https://www.aclweb.org/portal/node/14387) | Agle saal ki edition ka wait; UNVERIFIED |
| **NLDB 2026** (conference, NL interfaces) | NL interfaces to databases topic | Author notification 20 March 2026 (nikal chuka). [CFP](https://www.ntnu.edu/nldb2026/call-for-papers) | 2027 edition mila nahi |

Note: "LLM+DB" naam ka koi specific workshop search mein verify nahi hua. VLDB 2027 ki workshop call page hai ([vldb.org/2027/call-for-workshops.html](https://vldb.org/2027/call-for-workshops.html)) par wo workshop *organisers* ke liye call hai; accepted workshop list baad mein aayegi.

## 3. Indian / IEEE / Springer student ya regional conferences
Search results mein **2027 ke liye kuch hi mila, zyada tar deadlines nikal chuki hain**:
| Venue | Details | Risk |
|---|---|---|
| **ICCIDS 2027** (Chennai, 6-8 Jan 2027) | Deadline **18 Nov 2026 (nikal chuka)**; IEEE Madras Section sponsored likha hai par publication ki detail official site par; Springer LNNS confirm nahi. [CFP](https://easychair.org/cfp/iccids2027) | Deadline gaya |
| **ICICC-2027** (Delhi, 5-6 Feb 2027) | Dates mili, deadline aur publisher snippet mein nahi | UNVERIFIED, check site |
| Springer LNNS / CCIS wale 2026 events (ComSIA, DoSCI, ICCAIML'26 etc.) | 2026 ki editions thi | Agli edition ka wait. Predatory/low-quality conferences se bachna: indexing (Scopus/DBLP) aur organisers ki reputation verify karo |

Tip: Dr. Patra se pucho ki CSVTU/department kis IEEE/Springer conference ko recognise karta hai.

## 4. Recommended shortlist (3)
1. **arXiv preprint** (supervisor ki approval ke baad). Pehle endorsement ka intezaam karo.
2. **Ek NL2SQL / data+LLM workshop ka agla cycle** (ReNL2SQL jaisa; ya SIGMOD/VLDB/EMNLP/ACL ke workshops jo 2027 mein announce hon). 4-8 page version. Short/non-archival track ho to baad mein extended version full venue ko bhej sakte ho.
3. **Ek verified-open IEEE/Springer student ya regional conference** (jiska deadline abhi khula ho, aur indexing verify ho). Dr. Patra ki salah se.

## 5. Timeline (suggested, dates tentative)
| Kab | Kya |
|---|---|
| Dec 2026 (ab) | Dr. Patra ko paper + `docs/progress/progress_report.pdf` dikhao, venue discuss karo |
| Dec 2026 - Jan 2027 | Feedback fix, placeholders bharo (email, etc.), arXiv endorser dhoondho, workshop CFPs track karo |
| Jan 2027 | arXiv par daalo (agar venue policy allow kare, neeche dekho) |
| Jan - Mar 2027 | Workshop/conference ke template mein convert, page limit ke hisaab se cut |
| Mar 2027 ke baad | Zyada seeds / real-LLM runs (naya API budget) agar full venue target karna ho |

## 6. Double-submission aur preprint policy (zaroor check karo)
- Har venue ki **preprint/arXiv policy alag** hoti hai. Kuch double-blind venues arXiv ke saath chal jaate hain, kuch anonymity ka dhyaan maangte hain. Submit karne se pehle CFP mein "preprint", "dual submission", "non-archival" padho.
- Ek hi paper **do jagah ek saath review ke liye** mat bhejo. Non-archival workshop ke baad extended version full venue ko bhej sakte ho, agar dono ki policy allow kare.
- Thesis ya project report ka text paper se overlap karega; venue ki "previously published" definition mein thesis aam taur par count nahi hoti, par **venue ki policy se confirm karo**.
- Paper mein hamesha: simulated LLM aur chhote real-LLM run ki limitation aur sahi claim (`docs/FINAL_VERDICT.md` section 6) rakho.
