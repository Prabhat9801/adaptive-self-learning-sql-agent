# Viva Q&A (simple Hinglish, honest answers)

> Numbers sirf `results/` aur `docs/FINAL_VERDICT.md` se. Examiner ko hamesha sach batao, limitation khud pehle bol do. Isse bharosa badhta hai.

## Cheat sheet (pehle ye yaad kar lo)

### 5 key papers
| Paper | Ek line |
|---|---|
| **MEM-SQL** (Wang et al., 2026) | Closest. Typed-slot SQL template memory. Khud kehta hai: "evaluated with static memory", HARE schema drift model nahi karta, add/update/retire open hai |
| **AgentSM** (Biswal et al., 2026) | Agent ki reasoning trajectories ki memory. Static, schema change ka zikr nahi. Iske token numbers paper ke andar hi consistent nahi, isliye hum quote nahi karte |
| **GPTCache / MeanCache** | Embedding similarity cache. SQL ke liye unsafe: chhota change (value, aggregate) embedding mein nahi dikhta |
| **Agentic Plan Caching** (NeurIPS 2025) | Agents ke plans cache karta hai; SQL ya drift nahi |
| **Spider / BIRD** | Standard text-to-SQL benchmarks (static databases). Isliye humne DriftBench banaya |

### 10 key numbers
| # | Number | Kya hai |
|---|---|---|
| 1 | **98.7 ± 0.6%** | Ours ki accuracy (synthetic, simulated LLM, 10 seeds x 2000 queries) |
| 2 | **155 vs 501** tokens/query (**-69.1%**) | Ours vs NoMemory (E1) |
| 3 | **0.83%** | Ours ka wrong reuse (synthetic) |
| 4 | **28.7 / 39.4 / 52.4%** | GPTCache-style wrong reuse: synthetic / Spider / BIRD |
| 5 | **98.7 -> 80.4%** | Fine invalidation hatane par accuracy (ablation, E2) |
| 6 | **15.7 / 19.3 / ~17%** | FullFlush se kam tokens: synthetic / Spider / BIRD |
| 7 | **-69.8% tokens, -83.4% latency** | Real LLM (Claude Haiku 5.5), synthetic DB, 4 seeds x 250 (E8). Ours EX 99.4 ± 0.8% |
| 8 | **82.3 vs 82.5%, -44.3% tokens** | E11 (real LLM, real Spider, 2 seeds): Ours vs NoMemory EX strict, aur tokens |
| 9 | **10.0 vs 5.4%** | E11 wrong reuse strict: Ours vs FullFlush (hum yahan behtar nahi) |
| 10 | **$4.64 of $5**, **26 tests** | Real-LLM total kharch, aur tests pass |

---

## Questions aur answers

**1. Aapki novelty kya hai?**
LLM text-to-SQL agent ki memory ko database badalne (drift) ke saath safe banana. Column fingerprints se pata lagate hain kya badla, aur sirf wahi entries hatate hain jo us column par depend karti hain. Saath mein DriftBench benchmark.

**2. MEM-SQL se aap kaise alag ho?**
MEM-SQL bhi typed-slot SQL templates ki memory rakhta hai. Par uska conclusion khud kehta hai ki wo static memory par evaluate hua hai, HARE schema drift model nahi karta, aur memory add/update/retire ka asar open hai. Hum wahi gap study karte hain. Hum MEM-SQL se "behtar" claim nahi karte, kyunki seedha comparison nahi kiya.

**3. Memory ka naya idea nahi hai, phir contribution kya?**
Sahi, template memory naya nahi hai. Contribution hai: drift ka controlled study, DriftBench, fingerprint-based dependency invalidation, aur ye finding ki similarity-only cache aur drift-unaware memory SQL ke liye unsafe hain.

**4. Drift kya hota hai? Types batao.**
Database ka badalna. Benign (naya column, data growth): kuch nahi bigadta. Loud (column ya table rename): SQL fail hoti hai, error dikhta hai. Silent (unit change x100, value recode): SQL chalti hai par jawab galat. Silent sabse khatarnak hai.

**5. Silent drift ka example do.**
`amount` pehle rupaye mein tha, ab paise mein. Purani `SELECT SUM(amount)` chalti hai, error nahi aata, par jawab 100 guna galat. Ya `region = 'West'` ab `'W'` hai: SQL chalti hai par 0 rows aati hain.

**6. Aapki memory mein kya store hota hai?**
SQL template (slots ke saath, jaise `WHERE region = :p0`), sawaal ka structural signature, kaun se (table, column) par depend karta hai, confidence score (Beta posterior), aur feedback/usage metadata. Capacity 50 entries. LLM ke weights nahi badalte.

**7. Aapka system step by step kaise kaam karta hai?**
Parse aur slot extract, signature banao, memory mein match dhundo, confidence nikalo. Zyada confidence: seedha reuse. Beech ka: EXPLAIN aur empty-result check ke baad reuse. Kam: LLM bulao. Har 10 queries par column fingerprints check; badle column par depend karne wali entries hatao aur regenerate karo.

**8. Simulated LLM par kyun test kiya? Ye asli nahi hai.**
Control aur repeatability ke liye: drift events jab chahein laga sakte hain, 10 seeds free mein chalte hain. Hum maante hain ki ye memory layer naapta hai, model ki language understanding nahi. Isliye real LLM par bhi validate kiya (E8: 4 seeds, E11: Spider par 2 seeds) aur Spider/BIRD real databases par bhi (E9, E10).

**9. Kaun se metrics use kiye?**
Execution accuracy (result gold ke barabar), tokens per query, latency, wrong-reuse rate (memory se galat jawab), aur confidence intervals (95%, seeds par) aur paired bootstrap. Wrong-reuse sabse zaroori safety metric hai.

**10. Ablation se kya mila?**
Fine invalidation hatane par accuracy 98.7% se 80.4%: sabse zaroori component. Fingerprint gate hatane par 93.3%. Base setting me decay, confidence tiers aur quick validation ka fark nahi dikha; stress tests (E13) me decay popularity shift par ~47 tokens/query bachata hai, confidence tiers noisy feedback me tokens bachate hain par slow monitor me accuracy ~2pp ghatate hain, aur quick validation kabhi kuch nahi badalta. Ye hum honestly bolte hain (Q26-Q30).

**11. Aap kin systems se behtar ho?**
GPTCache-style (wrong reuse 29-52% vs hamara 1-2%; asli GPTCache library par bhi: 31-84% wrong reuse, Q26), drift-unaware templates (14-18pp accuracy loss), aur FullFlush (15-19% kam tokens). NoMemory ke muqable 44-70% kam tokens.

**12. Kahan behtar nahi ho?**
StaticTemplate+Feedback se tokens mein nahi (Spider +2%, BIRD +1.8% zyada). Accuracy ka fayda chhota hai (+0.4 se +2.3pp), BIRD par statistically zero ke barabar. E11 mein FullFlush ka wrong reuse kam hai (5.4% vs hamara 10.0%).

**13. "Ours NoMemory se zyada accurate" kyun dikha?**
Simulator ka artifact hai: simulated LLM ki galtiyan independent hain aur memory ki entries unhe sudhar leti hain. Isse "hum NoMemory se zyada accurate hain" claim nahi karte.

**14. E11 (real LLM, real DB) ka result kya hai?**
Ours ki accuracy NoMemory ke barabar (82.3% vs 82.5% strict), ~44% kam tokens aur ~52% kam latency. Par sirf 2 seeds hain, confidence intervals overlap karte hain: accuracy par inconclusive. Wrong reuse FullFlush se zyada hai.

**15. E11 pehle kyun kharab dikha?**
Harness ki galti: NoMemory ke 14% jawab `max_tokens=300` par kat gaye aur khaali SQL ko success maan liya gaya (memory mein store ho gaya). Offline analysis mein pakda, `max_tokens=700` kiya, khaali/kata SQL ko failure banaya, aur dobara chalaya. Purana run record ke liye rakha hai.

**16. Wrong reuse itna zyada kyun hai (10%) real LLM mein?**
Zyada tar kyunki LLM ki galat SQL memory mein store hokar dohrati hai. Synthetic simulated mein ye 0.83% tha. Ye hamari limitation hai; future mein generated SQL ko store karne se pehle verify karna hoga.

**17. Real databases par kya kiya?**
Spider (5 dev DBs) aur BIRD (4 dev DBs) par drift events laga ke, gold SQL ko drifted schema par rewrite karke execution se verify kiya (Spider mein 627 checks, 0 mismatch). LLM simulated tha. Sirf single-SELECT questions (BIRD ke 606 mein se 257).

**18. Hyperparameters kaise chune?**
Synthetic data par validation seeds (100-102) par tune kiye, test seeds 0-9 alag. Spider/BIRD par wahi use kiye; ye limitation hai.

**19. Budget kitna laga?**
Real-LLM kul $4.64 of $5 (synthetic real run ~$2.6, Spider runs ~$2.0). Spend ledger aur hard cap ke saath.

**20. Reproducibility kaise?**
Fixed seeds, saari commands README aur thesis appendix mein, results files `results/` mein, 32 automated tests passed (+1 skipped, optional gptcache library). Response cache se real-LLM runs repeat ho sakte hain.

**21. Ethics aur security?**
Synthetic data, public benchmarks (Spider, BIRD), koi personal data nahi. API key sirf environment variable se, kisi file ya repo mein nahi; chat mein jo keys aayi unhe revoke karna hai.

**22. Aapki sabse badi limitation?**
Main evaluation simulated LLM par hai aur real-LLM run chhote hain. MEM-SQL-like aur AgentSM-like baselines hamare simplified re-implementations hain; asli MEM-SQL/AgentSM code se comparison nahi hua (GPTCache ka asli library se hua, E12). Slow drift monitor par design fragile hai (E13). Drift events synthetic hain, real production logs nahi.

**23. Agar zyada budget hota to kya karte?**
BIRD par real LLM ke saath zyada seeds aur queries, complex SQL (joins, nested), asli MEM-SQL se comparison, real schema-migration logs se drift, aur memory mein store karne se pehle generated SQL ka verification.

**24. Industry mein ye kahan kaam aayega?**
Jin companies mein LLM se SQL banta hai aur database/schemas badalte rehte hain (enterprise analytics, BI chatbots). Memory token aur latency bachaati hai, aur invalidation galat jawab rokta hai.

**25. Paper mein sahi claim kya hai?**
"Hum badalte databases par LLM text-to-SQL memory ko safe rakhne ka design aur uska pehla controlled study dete hain." State-of-the-art, "MEM-SQL se behtar", ya "feedback-only memory se kam tokens" claim nahi karte.

**26. Asli GPTCache library se kyun compare kiya (E12)?**
Reviewer pooch sakta tha ki "GPTCache-style" baseline aapka apna banaya hai. Isliye `gptcache` 0.1.44 (Onnx embeddings, sqlite+faiss, SearchDistanceEvaluation) install karke question to SQL cache ki tarah chalaya. Default threshold 0.8 par EX 27.8%, wrong reuse 72.1%; 0.95 par bhi EX 67.7%, wrong reuse 31.5%, 199 tokens. Hamara: 98.7%, 0.8%, 155 tokens. Bina drift ke bhi 76% wrong reuse: wo literals me fark nahi samajhta. Caveat: GPTCache ka asli kaam pure-jawab caching hai, default embeddings use hue, synthetic DB aur simulated LLM.

**27. Stress tests (E13) me kya dikha?**
Paanch scenarios: base, slow monitor (poll 250), 20% galat feedback, popularity shift, combined. 10 seeds paired. Hum ne har component ko ek-ek karke hataya.

**28. To kaun sa component kaam ka hai?**
Fine invalidation sabse zaroori (98.7 se 80.4%). Decay: popularity shift me +47 tokens/query bina decay ke. Confidence tiers: noisy feedback me ~15 tokens bachate hain. Quick validation: kisi scenario me fark zero (EXPLAIN wahi pakadta hai jo execution bhi pakdegi; empty-result check kabhi fire nahi hua, kyunki unit change me result 100 guna bada hota hai, khaali nahi).

**29. Hamara design kahan fragile hai?**
Slow monitor par: silent drift ke baad template ka confidence itna high rehta hai ki thumbs-down ke baad bhi wo direct tier me reuse hota hai. Confidence tiers hatane par EX +2.07pp [1.21, 2.92], wrong reuse -2.07pp. Is setting me StaticTemplate+FB hamare core se +1.71pp behtar hai. Combined stress me bhi +2.04pp. Isliye monitor tez hona zaroori hai.

**30. "verify" feedback mode kya hai?**
Thumbs-down milte hi entry suspect; agle matching sawaal par LLM se SQL dobara banta hai: same aaya to confidence bacha, alag aaya to template replace. Slow monitor me EX 95.6 se 97.8%, base me +0.30pp [0.05, 0.54], combined +1.93pp, tokens lagbhag same (noisy feedback me +13). Lekin ye results dekhne ke baad joda gaya aur tune nahi hua: headline method nahi, exploratory variant; naye seeds par test chahiye.

## Mat bolna
- "Hum sabse best hain."
- "NoMemory se zyada accurate hain."
- E11 se koi accuracy conclusion.
- "Asli MEM-SQL se behtar" (seedha muqabla nahi hua).
- "Har component ka fayda saabit hai" (quick validation ka nahi).
- "verify" variant ko main result batana (post-hoc).
