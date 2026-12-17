# Final Verdict: Kya hum behtar hain? (sab experiments ke baad)

> Ye file sab experiments (E1 se E13) ke baad ka **honest** summary hai. Isme jo numbers hain wo `results/` ki files se liye gaye hain. Kuch bhi chhupaya nahi gaya.

---

## 1. Seedha verdict

**Haan, par ek khaas cheez mein. Har cheez mein nahi.**

- Hum **database drift ko handle karne mein** purane/simple approaches se saaf behtar hain: galat jawab bahut kam dete hain aur tokens bhi bachate hain. Ye teeno jagah dikha: synthetic database, real Spider, real BIRD.
- Hum **"feedback wali simple template memory" (StaticTemplate+FB) se tokens mein behtar NAHI hain.** Uske upar fayda sirf thodi accuracy aur safety ka hai, aur BIRD par wo bhi statistically pakka nahi.
- **Real LLM par real databases (E11) ka test chhota hai aur inconclusive hai.** Is par hum accuracy ka koi claim nahi karte.
- Hum asli **MEM-SQL ya AgentSM ke code se seedha muqabla nahi** kar paaye. Sirf apne simplified baselines se kiya.

Sahi claim: **"Hum dynamic (badalte) databases par memory ko safe rakhne ka ek design aur uska pehla controlled study dete hain."** "Hum sabse best hain" **nahi** kehna.

---

## 2. Kahan hum behtar hain

| # | Kis se compare | Kya dikha (numbers) | Experiment | Dhyaan rakho |
|---|---|---|---|---|
| 1 | **GPTCache-style** (sirf similarity cache) | Wrong reuse: 28.7% (synthetic), 39.4% (Spider), 52.4% (BIRD). Hamara: 0.83%, 2.0%, 2.0% | E1, E9, E10 | Ye hamara apna GPTCache-jaisa re-implementation hai (asli library ka E12 neeche row 8 me) |
| 2 | **StaticTemplate** (drift ko ignore karne wala) | Accuracy me ~14 se 16pp ki giravat: synthetic +16.3pp, Spider +14.1pp hamare favour me. BIRD me fark chhota (93.5% vs 97.1%) | E1, E9, E10 | Hamara apna simplified baseline |
| 3 | **FullFlush** (har change par poori memory delete) | Kam tokens: 15.7% (synthetic), 19.3% (Spider), ~16–17% (BIRD: 720 vs 857). Accuracy barabar ya thodi behtar | E1, E9, E10 | Spider/BIRD me accuracy ka fark CI ke andar (Spider: +1.18pp [-0.01, +2.38]) |
| 4 | **NoMemory** (har baar LLM) | Tokens: −69.1% (synthetic sim), **−69.8%** (synthetic real LLM, 4 seeds), −59.9% (Spider sim), −51.7% (BIRD sim), −44.3% (real LLM Spider). Latency: **−83.4%** (real LLM synthetic) | E1, E8, E9, E10, E11 | Accuracy NoMemory ke barabar rehti hai (E11 me bhi) |
| 5 | **Ablation** (humare hi hisse hataye) | **Fine-grained invalidation** hatane par accuracy 98.7% se **80.4%** ho jaati hai. Fingerprint gate hatane par 93.3% | E2 | Sabse zaroori component yahi hai |
| 6 | **No-drift control** | Jab database badla hi nahi, tab bhi hamari safety machinery ka koi nuksaan nahi (98.3% vs 98.0%) | E5 | Chhota fark, noise ke andar |
| 7 | **Real LLM, synthetic DB** (4 seeds × 250) | Ours 99.4 ± 0.8% EX, 221 tokens, 0.45 s; StaticTemplate+FB 88.8 ± 9.6% (wrong reuse 11.0%) | E8 | Chhota run, par ab confidence interval pehle se chhote hain |
| 8 | **Asli GPTCache library (E12)**, `gptcache` 0.1.44, 10 seeds × 2000, simulated LLM | @0.8 (default): EX 27.8%, wrong reuse 72.1%; @0.95: wrong reuse 31.5% (EX 67.7%, 199 tokens). Hamara: EX 98.7%, wrong reuse 0.8%, 155 tokens. Bina drift bhi GPTCache@0.8: 76.1% wrong reuse | E12 | Asli library hamare GPTCache-style baseline (70.1%, 28.7%) se bhi kharab. Dhyan: GPTCache ka asli kaam pure-jawab caching hai, default embeddings/thresholds use hue, synthetic DB + simulated LLM; kuch tokens kam dikhte hain kyunki wo galat SQL reuse karta hai |

---

## 3. Kahan hum behtar NAHI hain

| # | Baat | Numbers | Matlab |
|---|---|---|---|
| 1 | **StaticTemplate + Feedback se tokens mein** | Spider: hum **+2.0%** zyada tokens use karte hain. BIRD: **+1.8%** zyada. Sirf synthetic me 2.1% kam the | Token-saving ka claim is baseline ke upar sirf synthetic data me tikta hai |
| 2 | **StaticTemplate + Feedback se accuracy mein** | Fayda chhota: synthetic +1.33pp, Spider +2.33pp [1.17, 3.27], BIRD +0.41pp **[−0.29, 1.00] (zero shamil, yaani pakka nahi)** | Fayda mainly safety aur accuracy me hai, aur BIRD par statistically significant nahi |
| 3 | **FullFlush se wrong reuse (real LLM, E11)** | Ours 10.0% vs FullFlush **5.4%** (strict); lenient 5.8% vs 3.5% | Real LLM par FullFlush zyada safe nikla, kyunki hamari memory LLM ki galat SQL ko store karke dohraati hai |
| 4 | **E11 accuracy** | EX strict: Ours 82.3, NoMemory 82.5, FullFlush 81.9, StaticTemplate+FB 78.3. Sab CI ke andar (sirf 2 seeds) | **Inconclusive**: koi accuracy claim nahi |
| 5 | **Ours > NoMemory by 1.5pp (simulation)** | Ye sirf simulation ka artifact hai (LLM ki galtiyan independent hain, memory ki galtiyan sudhar leti hain) | Isse "hum NoMemory se zyada accurate hain" mat bolna |
| 6 | **Components ka faida mixed hai (E13 stress tests ke baad)** | Base setting (E2) me decay, confidence tiers, quick validation ka fark nahi dikha. E13 me: **decay** popularity shift me ~47 tokens/query bachata hai (+28% bina decay). **Confidence tiers** noisy feedback me ~15 tokens bachate hain, lekin slow monitor (poll 250) me **nuksaan** karte hain: hatane par EX +2.07pp [1.21, 2.92] behtar, wrong reuse −2.07pp. **Quick validation** kisi bhi scenario me ek baar bhi outcome nahi badalta (zero effect) | Quick validation ka faida prove nahi hua. Confidence tiers ek do-dhaari talwaar hain. Decay ka faida sirf popularity shift me dikha |
| 7 | **Core slow monitor / combined stress me fragile** | Slow monitor me StaticTemplate+FB hamare core se behtar (+1.71pp EX). Combined stress me bhi confidence tiers hatane par +2.04pp | Hamari accuracy advantage tez drift monitor par tikti hai |
| 8 | **"Ours + verify" variant (E13)** | 👎 par entry suspect, agli baar LLM se regenerate. Slow monitor me EX 95.6% → 97.8% (+2.12pp), combined +1.93pp, base +0.30pp [0.05, 0.54], ~koi token cost nahi (noisy-fb me +13 tokens) | Ye results dekhne ke **baad** joda gaya aur tune nahi hua: headline method nahi, exploratory variant. Naye seeds par dobara test chahiye |
| 9 | **Direct muqabla** | Asli MEM-SQL aur AgentSM ke code se comparison nahi hua. **GPTCache ka asli library se hua (E12)** | MEM-SQL-like aur AgentSM-like baselines hamare simplified versions hain |

---

## 4. Kya issues aaye aur kaise nipte

| Issue | Kya hua | Fix |
|---|---|---|
| Near-miss templates | Perfect LLM ke saath bhi ~4% galat reuse (SUM vs AVG, region vs segment) | Structural signature gate joda |
| Poll interval ka asar nahi dikha | Saare drift events 25 ke multiple par the | Event offsets badle, tuning dobara |
| API `temperature` error | Naye model me ye parameter deprecated hai | Payload se hataya |
| Pehli API key 401 | Key invalid thi | Doosri key chali |
| **E11 harness problem** | NoMemory ke 14% jawab `max_tokens=300` par kat gaye; khaali SQL "success" maana gaya aur memory me store hua (5 wrong reuses) | Analysis me pakda, `max_tokens=700`, khaali/kata SQL = failure, naya cache, **dobara chalaya** (corrected E11). NoMemory ki strict accuracy 73.5% se 82.5% hui |
| Network errors | Kuch agents beech me ruk gaye | Dobara chalaya, kuch result nahi khoya |
| Hyper-parameters | Sirf synthetic data par tune hue | Real DBs par wahi use kiye. Limitation me likha |
| Reference galtiyan | Kuch details yaad se likhi thin | Web se verify karke `refs.bib` dobara likha |

---

## 5. Limitations (sab ek jagah)

1. **Main experiments simulated LLM par hain** (E1–E7, E9, E10, E12, E13). Real LLM sirf E8 (synthetic DB, 4 seeds) aur E11 (Spider, 2 seeds × 60 queries) me hua.
2. **Real LLM runs chhote hain.** E11 me confidence intervals bahut bade hain.
3. **Spider aur BIRD subsets hain:** sirf single-SELECT questions. BIRD me 11 me se sirf 4 databases chale (aur 606 me se 257 questions). Complex, nested ya multi-table SQL nahi.
4. **Parser hand-written** hai aur synonym map bhi. Naye domains par kaam badhana padega.
5. **Spider ka source ek third-party re-host hai** (checksum README se match hota hai, par Yale ki official copy se compare nahi hua).
6. **Drift events synthetic hain**, kisi real company ke drift logs se nahi liye gaye. Kuch automatic targets ajeeb hain (jaise `member.zip` par unit change).
7. **Baselines hamare simplified re-implementations** hain.
8. **Hyper-parameters** sirf synthetic data par tune hue.
9. **Budget:** $5 me se **$4.64** kharch hua (synthetic real run ~$2.6, Spider real-LLM ~$2.0). Isse zyada seeds ya databases ke liye naya budget chahiye.
10. **Real user feedback nahi**: feedback simulated hai.

---

## 6. Paper me kya claim karein, kya nahi

**Defensible claims (karo):**
- Memory-based text-to-SQL agents ke liye **schema drift ek real aur kam-studied problem** hai (closest paper MEM-SQL khud ise open kehta hai).
- Drift-unaware memories fail hoti hain: similarity cache 29–52% galat, drift-unaware templates ~14–16pp accuracy kho dete hain.
- **Fingerprint-based, dependency-driven invalidation** accuracy bachata hai aur FullFlush se ~16–19% kam tokens lagta hai.
- NoMemory ke muqable ~45–70% kam tokens aur (real LLM par synthetic DB me) ~83% kam latency.
- DriftBench ek reusable benchmark hai.

**Mat karo:**
- "Hum state-of-the-art/sabse best hain."
- "Hum feedback-only memory se kam tokens use karte hain" (real DBs par sach nahi).
- "Hum NoMemory se zyada accurate hain" (simulation artifact).
- E11 se koi accuracy conclusion.
- "Har component ka fayda saabit hai" (quick validation ka nahi, confidence tiers ka slow monitor me ulta).
- "Ours + verify" ko headline result bolna (post-hoc, untuned).
- "MEM-SQL/AgentSM se behtar" (seedha muqabla nahi hua).

---

## 7. Aage ka kaam

1. API budget badha ke E11 ko zyada seeds aur databases par chalana, phir BIRD par real LLM.
2. Complex SQL (join, nested) aur zyada databases.
3. Asli MEM-SQL (jab code mile) ke saath seedha muqabla. Quick validation ko result-magnitude check ke saath redesign karna; verify variant ko naye seeds par test karna.
4. Real drift logs ya real user feedback se test.
5. Hyper-parameters real data par tune karna.
6. Dr. Patra se review, venue chunna, paper ko uske template me badalna, plagiarism check.
7. **API keys revoke karna** (chat me expose ho chuki hain).

---

## 8. Ek line me

> Humne ek **honest, well-tested** drift-aware memory design aur benchmark banaya. Ye drift par safe hai aur FullFlush se sasta, par feedback-only simple memory ke upar tokens me fayda nahi, slow drift monitor par fragile hai (E13), aur real-LLM ka test abhi chhota hai. Asli GPTCache library se muqabla (E12, Vidhirani Netam) hamare favour me hai.
