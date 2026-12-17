# Humara Project Simple Hinglish Mein (Examples ke saath)

> Ye file viva aur professor ko samjhaane ke liye hai. Har cheez simple language mein, example ke saath.

---

## 1. Poora project ek paragraph mein

LLM (jaise ChatGPT/Claude) se SQL likhwana **mehenga aur slow** hai, kyunki har sawaal ke liye LLM ko poora schema aur instructions dene padte hain (tokens = paisa + time). Idea ye hai ki agent **purane sahi jawab yaad rakhe** aur same type ka sawaal aaye to LLM ko bulaye bina jawab de. Isse tokens aur time bachte hain.

Lekin ek problem hai: **database badalta rehta hai** (isko *drift* kehte hain). Agar yaad rakhi hui SQL purani ho gayi, to agent **galat jawab** dega, aur kabhi kabhi error bhi nahi aayega (*silent* galti). **Hamara kaam:** aisi memory banana jo database badalne par khud pehchan le ki kaun si yaad purani ho gayi, aur sirf wahi hataye.

---

## 2. Basic words (pehle ye samajh lo)

| Word | Matlab | Example |
|---|---|---|
| **Text-to-SQL** | Insaani sawaal ko SQL query mein badalna | "Sales department ki average salary?" -> `SELECT AVG(salary) FROM employees WHERE dept='Sales'` |
| **LLM** | Bada AI model (Claude, GPT) | Claude Haiku 5.5 |
| **Token** | LLM ka "kharcha" ki unit (lagbhag ek shabd ka tukda) | 500 tokens = 500 units ka paisa aur time |
| **Cache / Memory** | Purane jawab yaad rakhna | Pehle wala SQL store karke dobara use karna |
| **Execution Accuracy (EX)** | SQL chalane par result sahi aaya ya nahi | Agent ka result = sahi result -> sahi |
| **Wrong reuse** | Memory se aaya jawab **galat** nikla | Purana SQL reuse hua aur ab galat answer diya |
| **Schema** | Database ka structure (tables aur columns ke naam) | `employees(id, name, salary)` |
| **Template** | SQL jisme value ki jagah khali slot hai | `... WHERE region = :p0` |

---

## 3. Drift kya hai? (sabse zaroori)

**Drift = database ka badal jaana.** Real companies mein ye rozana hota hai.

| Drift type | Kya hota hai | Example | Kitna khatarnak |
|---|---|---|---|
| **Benign (bekaar)** | Kuch nahi bigadta | Naya column add hua, data badh gaya | Safe |
| **Loud (shor wala)** | SQL **fail** ho jaata hai, error dikhta hai | Column `salary` ka naam `monthly_salary` ho gaya. Purani SQL error degi | Medium (pata chal jaata hai) |
| **Silent (chupchap)** | SQL **chalti hai par jawab galat** | `amount` pehle rupaye mein tha, ab paise mein hai (x100). Purani SQL `SUM(amount)` chalegi, par 100 guna galat jawab dega | **Sabse khatarnak** |
| **Silent: value recode** | Values ke naam badal gaye | `region = 'West'` ab `'W'` hai. Purani SQL chalegi par 0 rows aayengi | Khatarnak |

**Example kahani:** Agent ne "total sales kitni hai?" ka SQL yaad kar liya: `SELECT SUM(amount) FROM orders`. Kal company ne `amount` ko paise mein badal diya. Agent bina soche purana SQL reuse karega, aur jawab 100 guna galat aayega, par koi error nahi dikhega. **Hamari memory is case ko pakadti hai.**

---

## 4. Synthetic database, real database, real LLM (teen alag cheezein)

Experiment mein teen cheezein alag ho sakti hain. Table se samjho:

| Cheez | Option 1 (sasta, control mein) | Option 2 (asli, mehenga) |
|---|---|---|
| **Database** | **Synthetic:** hamari banayi nakli DB (customers, orders, products, employees). Hum jab chahein drift laga sakte hain | **Real:** Spider aur BIRD ke asli benchmark databases |
| **LLM** | **Simulated:** ek nakli LLM jo 95% sahi SQL deta hai aur 5% galti karta hai. Free hai, aur seeds ke saath repeat ho sakta hai | **Real:** asli Claude Haiku 5.5, API se. Paisa lagta hai |

Humne ye combinations chalaye:

| Experiment | Database | LLM | Kyun |
|---|---|---|---|
| E1–E7 | Synthetic (DriftBench) | Simulated | Poora control, 10 seeds x 2000 queries, ablations |
| E8 | Synthetic | **Real** Claude | Check ki simulated nateeje real LLM par bhi chalte hain |
| E9 | **Real Spider** | Simulated | Check ki real schemas par bhi kaam karta hai |
| E10 | **Real BIRD** | Simulated | Doosra real benchmark |
| E11 | **Real Spider** | **Real** Claude | Sabse asli test, par chhota (sirf 2 seeds) |

**Kyun synthetic?** Real databases mein drift jab chahein tab nahi hota. Hum jaan-boojh ke rename, unit change, recode laga kar dekhte hain ki system sambhalta hai ya nahi. **DriftBench** hamara apna benchmark hai (ye bhi contribution hai).

**Seeds kya hote hain?** Random numbers ka starting point. 10 seeds = experiment 10 baar alag randomness ke saath. Isse result bharosemand banta hai aur "confidence interval" nikalta hai.

---

## 5. Hum kaun si memory use karte hain?

**Ye "model training" nahi hai.** LLM ke weights nahi badalte. Ye ek **bahari (external) memory** hai jo agent ke saath chalti hai (Python mein). Isko "non-parametric memory" kehte hain.

**Memory mein ek entry mein kya hota hai:**

| Field | Matlab | Example |
|---|---|---|
| Template | SQL jisme value ka slot hai | `SELECT AVG(salary) FROM employees WHERE dept = :p0` |
| Slot types | Slot kis type ka hai | `:p0` = department naam (text) |
| Signature | Sawaal ka structure (kaunsa aggregate, kaunsa column) | `AVG + salary + dept filter` |
| Dependencies | Kaun se columns par ye SQL depend karti hai | `employees.salary`, `employees.dept` |
| Confidence | Kitna bharosa hai (successes aur failures se) | 0.82 |
| Metadata | Kab bana, kitni baar use hua, feedback | ... |

**Memory ki limit:** 50 entries (zyada hone par kam kaam ki hatayi jaati hai).

Ye memory **"procedural / query memory"** hai: ye yaad rakhti hai "kaise sawaal ka SQL kaise banta hai", conversation yaad nahi rakhti.

---

## 6. Hamara system step-by-step (ek example ke saath)

**Sawaal:** "Sales department ki average salary kya hai?"

1. **Parse:** "Sales" ko value pehchan kar slot banaya: `dept = :p0`, aur `:p0 = 'Sales'`.
2. **Signature banao:** structure = `AVG, salary, filter on dept`.
3. **Memory mein dhundo:** koi template jiska signature match kare. Mila: `SELECT AVG(salary) FROM employees WHERE dept = :p0`.
4. **Confidence nikalo:** similarity x (successes+2)/(successes+failures+3). Maan lo 0.85.
5. **3 raaste:**
   - Confidence >= 0.70 -> **seedha reuse.** LLM ko nahi bulaya. Tokens = 0.
   - 0.55 se 0.70 -> **pehle jaldi check** (EXPLAIN chalao, empty result to nahi), phir reuse.
   - Kam -> **LLM ko bulao**, naya SQL banwao, aur memory mein save karo.
6. **Jawab do.** User feedback (sahi/galat) aaya to confidence badhao ya entry hata do.
7. **Har 10 queries par database check:** har column ka "fingerprint" nikalo (type, values ka size, values ka hash). Agar `salary` ka fingerprint badla (jaise x100), to **sirf wahi entries** hatao jo `salary` par depend karti hain. Baaki rahengi.

**Sabse important hissa (step 7):** isi se hum purane systems se alag hain.

---

## 7. Dusre papers kya karte hain (workflow ke saath)

| Paper | Kya karta hai | Example workflow | Kamzori |
|---|---|---|---|
| **GPTCache / MeanCache** | Sawaal ka embedding (number vector) banao. Agar naya sawaal purane jaisa lage, purana jawab de do | "Sales ki avg salary" aur "HR ki avg salary" bahut similar lagte hain -> **Sales wala SQL HR ke liye bhi de diya** (galat) | SQL mein ek chhota change (value, aggregate, column) bahut matter karta hai, par embedding mein nahi dikhta. **Hamare test: 29% se 52% galat jawab** |
| **Agentic Plan Caching** | LLM agent ke "plans" (step list) cache karo | Pehle ek task ka plan bana, doosre similar task mein reuse | SQL ya database change ka koi zikr nahi |
| **AgentSM** | Agent ki poori reasoning trajectory (soch ke steps) yaad rakho | Pehle wala sawaal solve karte waqt jo steps liye the, wo naye sawaal mein reuse | Schema change handle nahi karta. Iske token numbers paper ke andar hi aapas mein match nahi karte |
| **MEM-SQL** (sabse close) | Verified SQL templates typed slots ke saath store karo, aur retrieve karke use karo | Hamare jaisa hi: `WHERE region = :p0` | Khud kehta hai ki "static memory par evaluate hua, schema drift model nahi karta, memory update/retire karna open question hai" |
| **Singh (semantic cache)** | Natural language se Python code ka cache | NL -> Python analytics | Python hai SQL nahi, drift nahi |
| **MERIT** | Text-to-SQL agents ke liye long-term memory | Do level ki memory | Invalidation ki baat nahi |
| **FrugalGPT** | Sasta model pehle try karo, mehenga model sirf zaroorat par | Easy sawaal -> small model; hard -> big model | Memory nahi, model routing |
| **DIN-SQL / DAIL-SQL / CHESS** | Behtar prompting se SQL banate hain | Sawaal ko steps mein todo, examples do | Ye SQL **generator** hain, memory layer nahi. Hamari memory inke upar bhi lag sakti hai |
| **Spider / BIRD / Spider 2.0** | Benchmarks (test ke liye databases aur sawaal) | - | Static databases, isliye hum ne DriftBench banaya |

---

## 8. Hum behtar kaise hain (aur kaise nahi)

**Hamara base:** MEM-SQL jaisi typed-slot template memory + **drift-handling** (fingerprints, dependency invalidation, confidence, feedback).

**Hum kahan behtar hain (numbers ke saath):**

| Comparison | Kya dikha |
|---|---|
| vs **GPTCache-style** | Wo 29–52% galat jawab deta hai, hum 1–2% |
| vs **StaticTemplate** (bina drift handling) | Wo 14pp accuracy kho deta hai, hum NoMemory jitni accuracy rakhte hain |
| vs **FullFlush** (har change par poori memory delete) | Hum 15–19% kam tokens use karte hain, kyunki sirf zaroori entries hatate hain |
| vs **NoMemory** (har baar LLM) | ~60–70% kam tokens aur ~83% kam latency (real LLM mein) |

**Hum kahan behtar NAHI hain (honestly bolna hai):**

| Baat | Sach |
|---|---|
| vs **StaticTemplate + Feedback** | Tokens mein koi fayda nahi (real databases par thode zyada tokens). Accuracy mein thoda fayda (+1 se +2pp) |
| vs **MEM-SQL asli paper** | Seedha muqabla nahi kiya, sirf hamara simplified version compare kiya |
| Real LLM par real databases (E11) | Chhota test, results inconclusive (confidence interval bahut bade). Real LLM khud ~73% hi accurate tha |

**Paper mein sahi claim:**
> "Hum schema drift ko handle karne wali memory ka design aur pehla controlled study dete hain. Drift-unaware memories fail hoti hain, hamara design accuracy bachata hai aur LLM ka kharcha bahut kam karta hai. Feedback-only memory ke upar fayda zyada tar safety aur accuracy mein hai, tokens mein nahi."

Ye **"hum sabse best hain" nahi hai**, aur ye theek hai. Examiners ko overclaim se zyada **honest, specific claim** pasand aata hai.

---

## 9. Research paper mein "behtar" kya dikhayenge?

1. **Naya problem:** memory ke saath drift ka controlled study (pehle kisi ne nahi kiya, closest paper khud ise open question kehta hai).
2. **Naya benchmark:** DriftBench (benign, loud, silent drift).
3. **Naya method:** fingerprint-based, dependency-driven fine invalidation.
4. **Ablation:** dikhaya ki fine invalidation hi sabse zaroori hissa hai (hatane par accuracy 98.7% se 80.4%).
5. **Teen jagah test:** synthetic, real Spider, real BIRD, aur real LLM.
6. **Honest limitations:** simulated LLM, chhota real run, simplified baselines.

---

## 10. Metrics (kya naapte hain)

| Metric | Matlab |
|---|---|
| EX (Execution Accuracy) | Result sahi hai ya nahi |
| Tokens/query | LLM ka kharcha |
| Latency | Kitna time laga |
| Wrong-reuse rate | Memory se galat jawab kitni baar gaya (sabse important) |
| Confidence interval (95% CI) | Result kitna bharosemand hai (chhota = achha) |
| Paired bootstrap | Do systems ka fark statistically real hai ya nahi |

---

## 11. Viva ke liye 5 sawaal aur jawab

1. **Sawaal:** Novelty kya hai?
   **Jawab:** Memory ko database drift ke saath safe banana. Fingerprint se pata lagana ki kaun sa column badla, aur sirf us par depend karne wali entries hatana.
2. **Sawaal:** MEM-SQL se alag kaise?
   **Jawab:** MEM-SQL static memory par test hua hai aur khud kehta hai ki schema drift model nahi karta. Hum wahi gap bharte hain.
3. **Sawaal:** Simulated LLM par kyun?
   **Jawab:** Control aur repeatability ke liye. Real LLM par chhota validation kiya (4 seeds) aur real databases par bhi test kiya. Dono mein same pattern dikha, par ye limitation paper mein likhi hai.
4. **Sawaal:** Silent drift kya hai?
   **Jawab:** Jab SQL chalti hai par jawab galat hota hai, jaise unit x100 badalna. Ye error nahi deta, isliye sabse khatarnak hai.
5. **Sawaal:** Weakness kya hai?
   **Jawab:** Feedback-only memory ke upar token advantage chhota ya nahi hai. Real LLM par real databases ka test chhota hai. BIRD aur complex SQL par aur kaam baaki hai.

---

## 12. Files kahan hain

| Kya | Kahan |
|---|---|
| Code | `src/driftmem/` |
| Experiments | `experiments/` |
| Results | `results/` |
| Paper draft | `paper/` |
| Thesis | `thesis/main.pdf` |
| Progress document | `docs/progress/` |
| Papers ki list | `docs/LITERATURE.md` |
