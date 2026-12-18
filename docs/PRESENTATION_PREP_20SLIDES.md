# Presentation preparation: `Adaptive_SQL_Agent_20slides.pptx`

Total time: **15 to 18 minutes** (about 45 sec per slide) + 5 min questions.
Teen speakers (suggested split, apas me badal sakte ho): **P** = Prabhat, **V** = Vidhi, **S** = Suman.

## Opening line (slide 1, 20 sec)
"Good morning sir/ma'am. Hum hain Prabhat, Vidhirani aur Suman, Dr. J. P. Patra sir ke guidance me. Hamara project hai Adaptive Self-Learning SQL Agent, jo LLM ke tokens aur time bachata hai, aur database badalne par bhi sahi rehta hai."

## Slide-by-slide script

| # | Slide | Kaun | Time | Kya bolna hai (short) |
|---|---|---|---|---|
| 1 | Title | P | 0:20 | Opening line upar. |
| 2 | Content | P | 0:20 | "Pehle problem, phir method, phir results, aur end me limitations aur status." Sirf roadmap, jaldi nikalo. |
| 3 | Objective | P | 0:50 | Main goal: tokens aur latency kam karo, par drift me sahi raho. O1 memory, O2 DriftBench, O3 baselines, O4 ablations, O5 real LLM, O6 real DBs, O7 robustness, O8 paper. |
| 4 | Problem | S | 1:00 | Agent har sawal par LLM bulata hai: kharcha aur time. Memory bachati hai. Par DB badalta hai. **Loud** failure = error aata hai. **Silent** failure = SQL chalti hai par jawab galat (rupees to paise = 100x, West to 'W' = 0 rows). Research question padh do. |
| 5 | Literature | S | 1:00 | GPTCache, MeanCache, Agentic Plan Caching SQL-specific nahi. AgentSM aur MEM-SQL SQL ke liye hain, par static DB. Gap: kisi ne **silent drift** nahi dekha. "Template reuse naya nahi hai, hum ye claim nahi karte. Hamara contribution drift hai." |
| 6 | Methodology | P | 1:15 | 5 stages: (1) memory design: literals ko typed slots banate hain; (2) drift detection: column fingerprints, har P=10 queries; (3) DriftBench: 76 skeletons, 2000 queries, 6 drift events; (4) 7 systems, 10 seeds, CI; (5) validation: real LLM, Spider/BIRD, real GPTCache. Tools: Python, SQLite, CPU only. |
| 7 | Architecture | P | 1:00 | Neeli line = query path: Parser, Decision engine, Executor, Answer. Memory aur Schema monitor drift handle karte hain. Miss par LLM fallback. |
| 8 | Example | P | 1:00 | Pehli baar LLM SQL likhta hai, template store hota hai ("region = {slot}", depends on customers.region). Dusri baar 'North' aaya: same template, LLM call nahi. |
| 9 | Decision flow | P | 1:00 | Confidence C = sim x p_e. **0.70 ya zyada** = direct. **0.55 to 0.70** = validate (EXPLAIN, empty result check). **Kam** = LLM. p_e = (s+2)/(s+f+3), feedback se badhta/ghat ta hai. |
| 10 | Drift detection | V | 1:00 | Har column ka fingerprint: type, magnitude, value-set hash. Compare karke sirf wahi entries stale jo us column par depend karti hain. Example: amount paise me gaya, to sirf "total amount" stale, baaki valid. Benign change par FullFlush saari 50 entries phek deta hai, hum kuch nahi. |
| 11 | Outcome | V | 0:50 | **98.7%** accuracy, **69.1%** kam tokens (155 vs 501), **0.83%** wrong reuse. Real LLM: 69.8% tokens, 83.4% latency kam. Verify karna baaki: real DB par bada study. |
| 12 | Main results | P | 1:15 | Table samjhao: GPTCache-style sasta par 28.7% galat. StaticTemplate silent drift me gir jaata hai (82.4%). FullFlush accurate par 184 tokens. Ours: 98.7%, 155 tokens, 0.83%. **Honest note bolo:** "Ours NoMemory se 1.5 pt upar hai, wo simulation ka artefact hai, real gain nahi." |
| 13 | Ablation | P | 0:50 | Fine-grained invalidation hata do to accuracy 98.7 se **80.4%** par girti hai: sabse zaroori part. Six drift types me Ours 96.6 se 99.2% rehta hai. |
| 14 | Real LLM + DBs | V | 1:15 | Real Claude Haiku: 99.4% EX, latency 0.45s vs 2.74s. Spider 97.8%, BIRD 97.1%. **Jo replicate nahi hua:** feedback-only template memory se token advantage nahi mila (2.0% zyada), aur E11 me accuracy inconclusive (82.3 vs 82.5) aur wrong reuse 10.0% vs 5.4%. |
| 15 | Robustness | V | 1:00 | Real GPTCache library (E12): 96.4% queries cache se, par sirf **27.8% sahi**. E13 stress: decay 28% tokens bachata hai; slow monitor me hamara design kamzor, verify mode se 2.1 pt recover. (E12, E13 Vidhi ne kiye.) |
| 16 | Limitations | S | 1:00 | Benchmark synthetic aur chhota schema. Zyadatar experiments simulated LLM (5% error). Real-LLM runs chhote ($4.6 of $5). Real DBs me sirf single-SELECT. Ye sab khud pehle batao. |
| 17 | Scope | S | 0:50 | Scope: driftmem + evaluation framework. Kaise use karein: typed slots me store, dependent columns monitor, silent drift test, wrong reuse report karo. Out of scope: multi-turn, multi-user. |
| 18 | Status | S | 1:00 | **Done:** driftmem, DriftBench, E1 to E13, thesis (79 pages). **In progress:** paper writing (started), thesis polish, demo aur screenshots. **On hold:** bada real-LLM study (API budget), venue decide nahi, plagiarism check. 32 tests pass. |
| 19 | References | S | 0:15 | "Ye 9 main references hain, poori list thesis me hai." Skip karo, padho mat. |
| 20 | Thank you | P | 0:15 | "Thank you, ab aapke sawal." |

Total ~ 17 min.

## Yaad karne wale 10 numbers
98.7% EX | 155 vs 501 tokens (-69.1%) | 0.83% wrong reuse | 28.7% GPTCache-style wrong reuse | 80.4% (ablation) | 15.7% / 19.3% / 17.0% FullFlush se kam tokens | 99.4% real-LLM EX, -69.8% tokens, -83.4% latency | 82.3 vs 82.5 (E11, inconclusive) | 27.8% real GPTCache correct | $4.6 of $5, 32 tests.

## Jo kabhi nahi bolna
- "Humne MEM-SQL ko beat kiya": hamne direct compare nahi kiya.
- "Template memory hamara idea hai": nahi, MEM-SQL pehle kar chuka hai. Hamara contribution drift study hai.
- "Real databases par bhi hum best hain": E11 inconclusive hai aur wrong reuse zyada hai.
- "Paper submit ho gaya": nahi, paper writing in progress hai.

## Sawal aane par (slide ke hisaab se)
- **Slide 4/5:** Drift kya hai? Silent drift ka example? MEM-SQL se alag kaise? Answers `docs/VIVA_QA.md` Q1 to Q5.
- **Slide 9:** 0.70 aur 0.55 kyun? "Tuning seeds par chune, alag test seeds par check kiye." Slow monitor me ye tiers ~2 pt accuracy khate hain (slide 15).
- **Slide 10:** P=10 kyun? Tokens same rehte hain, monitor overhead 9.3 ms se 2.6 ms ho jaata hai. P badhne par drift window me wrong reuse badhta hai (P=100 par 10.8%).
- **Slide 12:** Ours NoMemory se zyada accurate kaise? Simulation artefact hai, independent simulated errors ki wajah se.
- **Slide 14:** Real LLM kam kyun? Budget $5. Bada study "on hold" hai.
- **Slide 18:** Paper kab? "Writing in progress hai, venue guide ke saath decide karenge."

## Live demo (optional, 2 min, free)
Terminal me `./.venv/Scripts/python.exe -m pytest -q` (32 passed). Paid real-LLM run live mat karna. Backup: screenshots.

## Presentation se pehle checklist
- [ ] PPT ko ek baar PowerPoint me full-screen khol ke dekho (fonts, slide 20 ka ring graphic).
- [ ] Pen drive + email dono me copy rakho (`Adaptive_SQL_Agent_20slides.pptx`).
- [ ] 2 baar team ke saath timing practice karo (stopwatch).
- [ ] pytest screenshot aur demo screenshots rakho.
- [ ] Printed thesis saath rakho, slide 6/7 ki figures (Fig 3.1, 3.2) thesis me dikha sakte ho.
