# Ek Example se Samjho: MEM-SQL vs Hamara System (DriftMem)

> **Naye ho?** Agar "template", "slot", `:p0` jaise shabd samajh nahi aa rahe, to pehle **Section 1.5** padho. Wahan sab kuch "fill in the blanks" wale example se samjhaya hai.

Is document mein ek hi database aur kuch sawaalon ko pehle **MEM-SQL** ke workflow se chalaya gaya hai, phir **hamare system** se. Har step par dono ka kaam side-by-side dikhaya gaya hai.

**Note:**
- MEM-SQL ka workflow uske paper ke abstract aur conclusion ke basis par **simplified** roop mein likha hai (3 memory layers, typed-slot templates, static memory, schema drift model nahi kiya).
- Hamare system ka har step asli code se liya gaya hai: [agent.py](../src/driftmem/agent.py) aur [memory.py](../src/driftmem/memory.py).

---

## 1. Setup: hamara example database

Ek online shop ka database:

| Table | Columns |
|---|---|
| `orders` | `order_id`, `city`, `year`, `amount` (rupees mein) |
| `customers` | `customer_id`, `name`, `city` |

Users jo sawaal puchenge (time ke order mein):

| # | User ka sawaal | Kya ho raha hai |
|---|---|---|
| Q1 | "2023 mein Delhi ke orders ka total amount kitna hai?" | Pehli baar pucha gaya |
| Q2 | "Mumbai ka 2024 ka total order amount batao" | Wahi sawaal, sirf values alag (paraphrase + nayi values) |
| — | **Database badla (drift 1):** `amount` ab rupees ki jagah **paise** mein store hota hai (×100) | **Silent drift**: SQL chalega, error nahi aayega, lekin jawab 100 guna galat hoga |
| Q3 | "Delhi ka 2024 ka total order amount?" | Drift ke baad wahi type ka sawaal |
| Q4 | "Delhi mein kitne customers hain?" | Alag sawaal, jo `customers` table use karta hai (drift se affected nahi) |
| — | **Database badla (drift 2):** column `city` ka naam badalkar `city_name` | **Loud drift**: purana SQL chalate hi error aayega |
| Q5 | "Pune ke 2024 orders ka total?" | Rename ke baad |

---

## 1.5 Pehle kuch basic shabd samjho (template, slot, `:p0`, `:p1`)

Aage ki tables mein kuch technical shabd aate hain. Pehle unhe ek simple example se samajh lo.

### Template kya hota hai? Ek "khaali jagah wala form"

School mein "fill in the blanks" wale sawaal yaad karo:

> "_____ ki rajdhani _____ hai."

Is line ka **dhaancha (structure)** fix hai, sirf khaali jagah badalti hai:
- "**India** ki rajdhani **Delhi** hai."
- "**France** ki rajdhani **Paris** hai."

**Template bhi bilkul yahi hai:** ek SQL query jisme badalne wali cheezon ki jagah khaali chhod di gayi ho.

### Step 1: user ne sawaal pucha, LLM ne SQL banaya

Sawaal: "2023 mein **Delhi** ke orders ka total amount kitna hai?"

LLM ne yeh SQL banaya:
```sql
SELECT SUM(amount) FROM orders WHERE city = 'Delhi' AND year = 2023
```

### Step 2: SQL ke andar "badalne wali" aur "fix" cheezein pehchano

| SQL ka hissa | Fix hai ya badlega? | Kyun |
|---|---|---|
| `SELECT SUM(amount) FROM orders WHERE city = ... AND year = ...` | **Fix** | Total nikalne ka tareeka har baar same hai |
| `'Delhi'` | **Badlega** | Agli baar user Mumbai, Pune kuch bhi pooch sakta hai |
| `2023` | **Badlega** | Agli baar 2024, 2022 kuch bhi ho sakta hai |

### Step 3: badalne wali cheezon ki jagah "khaali dabba" (slot) rakh do

Har khaali dabbe ka ek number hota hai, taaki pata rahe kaunsi value kahan jayegi:
- `:p0` = **pehla** khaali dabba (yahan city aayegi)
- `:p1` = **doosra** khaali dabba (yahan year aayega)

`p` ka matlab "placeholder" (jagah rakhne wala), aur `0`, `1` bas ginti hai. Computer mein ginti 0 se shuru hoti hai, isliye pehla `:p0` hai, `:p1` nahi.

To memory mein yeh **template** save hota hai:
```sql
SELECT SUM(amount) FROM orders WHERE city = :p0 AND year = :p1
```

| Dabba | Kya aayega | Iska "type" |
|---|---|---|
| `:p0` | City ka naam (Delhi, Mumbai, ...) | Text (category) |
| `:p1` | Saal (2023, 2024, ...) | Number |

Type yaad rakhne ka fayda: number wale dabbe mein galti se city ka naam nahi bhara jayega. Isi ko **"typed slots"** kehte hain.

### Step 4: naya sawaal aaya, to dabbe bhar do (LLM ki zaroorat nahi)

Naya sawaal: "**Mumbai** ka **2024** ka total order amount batao"

1. Sawaal se values nikali: city = **Mumbai**, year = **2024**
2. Memory mein matching template mila
3. Dabbe bhare: `:p0` → `'Mumbai'`, `:p1` → `2024`
4. Taiyaar SQL:
```sql
SELECT SUM(amount) FROM orders WHERE city = 'Mumbai' AND year = 2024
```

**LLM ko bulaya hi nahi.** Paisa (tokens) aur time dono bache. Memory ka poora fayda yahi hai.

### Template se pehle aur baad mein: ek nazar mein

| | Bina memory (har baar LLM) | Template memory ke saath |
|---|---|---|
| Delhi 2023 | LLM call | LLM call (pehli baar), template save |
| Mumbai 2024 | LLM call | Dabbe bhare, **LLM nahi** |
| Pune 2022 | LLM call | Dabbe bhare, **LLM nahi** |
| Delhi 2024 | LLM call | Dabbe bhare, **LLM nahi** |
| **Kul LLM calls** | **4** | **1** |

### Baaki shabd jo aage aayenge

| Shabd | Simple matlab | Example |
|---|---|---|
| **Memory entry** | Memory mein save ek template, saath mein uski jaankari | Upar wala SUM template |
| **Drift** | Database mein badlav, jisse purana SQL galat ho sakta hai | Column ka naam badalna, unit badalna |
| **Loud drift** | Aisa badlav jisme purana SQL chalate hi **error** aata hai | `city` ka naam `city_name` ho gaya |
| **Silent drift** | Aisa badlav jisme SQL chal jata hai, **error nahi aata, par jawab galat** hota hai | `amount` rupees se paise ho gaya (jawab 100 guna) |
| **Dependency** | Template database ke kin columns par tika hai | SUM template: `orders.amount`, `orders.city`, `orders.year` |
| **Fingerprint (column ka)** | Column ki ek chhoti "pehchaan": numbers kis range mein hain, ya kaun-kaun si values hain. Pehchaan badli = column badla | `amount` ka average ~500 se ~50,000 ho gaya |
| **Stale** | Purana ho chuka, ab bharosa nahi. Reuse mat karo | Unit badalne ke baad SUM template |
| **Invalidation** | Stale entries ko "use mat karo" mark karna | — |
| **Confidence (bharosa)** | Yeh template kitni baar sahi chala vs kitni baar fail hua, uska score | 9 baar sahi, 1 baar galat → zyada bharosa |
| **Poll** | Har kuch queries ke baad database ko check karna | Har 10 queries par |
| **EX (execution accuracy)** | Kitne % jawab sahi aaye | 98.7% |
| **Tokens** | LLM ke paise ka hisaab. Jitne zyada tokens, utna zyada kharcha | 155 tokens/query |

---

## 2. Step-by-step: dono system kaise kaam karte hain

### Q1: "2023 mein Delhi ke orders ka total amount kitna hai?" (pehli baar)

| Step | MEM-SQL | Hamara System (DriftMem) |
|---|---|---|
| Memory search | Memory khaali hai, kuch nahi mila | Memory khaali hai, kuch nahi mila |
| SQL kaise bana | LLM ne banaya: `SELECT SUM(amount) FROM orders WHERE city='Delhi' AND year=2023` | Same: LLM ne banaya |
| Jawab | LLM se jawab likhwaya | LLM se jawab likhwaya. Response templates ON ho to SUM jaise simple result ka jawab template se, bina LLM ke |
| Memory mein kya save hua | Template `SELECT SUM(amount) FROM orders WHERE city = :p0 AND year = :p1` (yaani "kisi city ka kisi saal ka total"; dekho Section 1.5). Saath mein SQL ke tukde (components) aur schema concepts | **Wahi template** + 3 extra cheezein: (a) **Dependency:** yeh SQL `orders.amount`, `orders.city`, `orders.year` par tika hai; (b) **Bharosa counter:** sahi=1, galat=0; (c) **Sawaal ka type:** "SUM wala sawaal, city aur year filter ke saath" |

**Fark:** dono template save karte hain. Hamara system saath mein yeh bhi likh leta hai ki yeh SQL **database ke kin hisson par tika hai** aur **kitna bharosemand hai**. Aage yahi kaam aata hai.

---

### Q2: "Mumbai ka 2024 ka total order amount batao" (same pattern, nayi values)

| Step | MEM-SQL | Hamara System |
|---|---|---|
| Memory search | Q1 ka template mila | Q1 ka template mila. Pehle check kiya ki **sawaal ka type same hai** ("SUM wala, city + year filter")? Haan. (Code mein ise "fingerprint gate" kehte hain) |
| Reuse ka decision | Sawaal milta-julta hai, to reuse | **Confidence = sawaal kitna milta hai × template par kitna bharosa.** Bharosa = (sahi+2)/(sahi+galat+3) = 3/4 = 0.75. Confidence 0.70 ya zyada ho to seedha reuse; 0.55–0.70 ke beech ho to reuse se pehle quick check; 0.55 se kam ho to LLM se naya SQL |
| SQL | Dabbe bhare: `:p0` → `'Mumbai'`, `:p1` → `2024` | Same |
| LLM call (SQL ke liye) | **Nahi** | **Nahi** |
| Result | Sahi | Sahi. Success counter badha (success=2), to agli baar bharosa aur zyada |

**Fark:** yahan dono barabar hain. Dono ne LLM call bachayi. **Template reuse hamari novelty nahi hai**, yeh MEM-SQL bhi karta hai.

---

### Drift 1: `amount` ab paise mein hai (rupees × 100), silent drift

| | MEM-SQL | Hamara System |
|---|---|---|
| Database change pata chala? | **Nahi.** Memory static hai, database ko monitor nahi karta | **Haan.** Har 10 queries par system har column ka chhota sa "fingerprint" leta hai (numeric column ke liye uska average kis range mein hai, text column ke liye unique values ka hash). `orders.amount` ka average 100 guna badha, to fingerprint badal gaya |
| Memory par asar | Kuch nahi. Purana template "theek" maana jata hai | Sirf wahi entries **stale (invalid)** mark hoti hain jo `orders.amount` par depend karti hain. Baaki memory (jaise `customers` wale templates) safe rehti hai |

### Q3: "Delhi ka 2024 ka total order amount?" (drift ke baad)

| Step | MEM-SQL | Hamara System |
|---|---|---|
| Memory search | Template mila, reuse kiya | Template mila, lekin woh **stale** hai, isliye reuse nahi |
| SQL | Purana SQL bina badlav ke chala | LLM ko current schema doc ke saath dobara bulaya, aur naya SQL bana (jo nayi unit dhyan mein rakhe) |
| Error aaya? | **Nahi.** SQL chal gaya | — |
| Jawab | **Galat (100 guna zyada).** User ko pata bhi nahi chalega | **Sahi** |
| Memory | Galat template wahi pada rahega aur aage bhi galat jawab dega | Naya SQL purani entry ki jagah save hua. Counters reset (success=1, failure=0) |

**Yeh sabse bada fark hai.** Silent drift mein error nahi aata, isliye "error aaye to LLM se dobara" wali strategy kaam nahi karti. Hamara system database ko khud dekhta hai.

---

### Q4: "Delhi mein kitne customers hain?" (drift se affected nahi)

| Step | MEM-SQL | Hamara System | "Sab memory delete karo" wala approach (FullFlush baseline) |
|---|---|---|---|
| Template mila? | Haan | Haan. `customers` table nahi badli, isliye entry valid hai | **Nahi.** Drift dikhte hi poori memory delete kar di thi |
| LLM call | Nahi | Nahi | **Haan**, dobara seekhna pada |
| Jawab | Sahi | Sahi | Sahi, lekin zyada cost |

**Fark:** hamara system sirf affected entries hatata hai (**dependency-level invalidation**). Isliye safety bhi milti hai aur bachat bhi bani rehti hai. Sab kuch delete karna safe to hai lekin mehenga hai.

---

### Drift 2: column `city` ka naam `city_name` ho gaya (loud drift)

### Q5: "Pune ke 2024 orders ka total?"

| Step | MEM-SQL | Hamara System |
|---|---|---|
| Change pata chala? | Nahi | Haan. Agle poll par `orders.city` column fingerprint se gayab mila, to us par depend karne wali entries stale ho gayi |
| SQL | Purana `WHERE city='Pune'` chalaya → **error: no such column** | Stale entry reuse nahi hui. LLM ne naye schema se `WHERE city_name='Pune'` banaya |
| Aage kya | Error ke baad shayad LLM se dobara banaye (paper mein clear nahi). Kam se kam ek bekaar try aur extra time laga | Seedha sahi |
| Agar poll se pehle hi query aa jaye? | — | Purana SQL fail hoga. Hamara system **failure counter badhata hai** (bharosa ghatta hai), phir LLM se banata hai. Agli baar wahi template seedha reuse nahi hoga |

**Fark:** loud drift mein dono aakhir mein sahi ho sakte hain, lekin hamara system aksar galat try se pehle hi bach jata hai, aur fail hone par us template se **seekhta** hai.

---

## 3. Ek aur safety layer: quick validation

Jab confidence beech mein ho (0.55–0.70), to hamara system reuse se pehle do check karta hai:
1. **`EXPLAIN` check:** SQL database mein chal sakta hai ya nahi (rename jaise errors yahan pakde jaate hain)
2. **Sanity check:** agar yeh template pehle hamesha kuch result deta tha aur ab achanak **khaali/zero** result de raha hai (jaise `'Delhi'` ko `'DL'` kar diya gaya ho), to result reject karke LLM se dobara

MEM-SQL mein aisi confidence-based checking ka zikr nahi hai.

---

## 4. Poora comparison ek table mein

| Feature | MEM-SQL | Hamara System (DriftMem) |
|---|---|---|
| Template reuse (typed slots) | Haan | Haan |
| Memory layers | 3 (templates, SQL components, schema concepts) | 1 (whole-query templates), saath mein dependency aur confidence info |
| Reuse ka decision | Similarity par | **Similarity × bharosa (confidence)**, 3 tiers: direct / quick-check / LLM |
| Success/failure se seekhna | Nahi (static memory) | **Haan.** Success par bharosa badhta hai, failure ya user ke 👎 par ghatta hai |
| Purani unused memory | Rehti hai | **Decay** hoti hai (half-life ke saath purana evidence kam hota jata hai) |
| Database change detect karna | **Nahi** (paper khud maanta hai) | **Haan**, column-level fingerprints har 10 queries par |
| Change ke baad memory | Wahi purani, galat | Sirf affected entries invalid |
| Silent drift (unit/value change) | **Galat jawab, bina error ke** | Pakda jata hai |
| Loud drift (rename) | Error, phir shayad recovery | Pehle hi invalid, ya fail hone se seekhta hai |
| Simple jawab bina LLM ke | Nahi | Haan, optional response templates (COUNT/SUM/TOP-N) |
| LLM retraining | Nahi chahiye | Nahi chahiye |

---

## 5. Hamare experiments mein yeh fark kitna dikha

MEM-SQL ka code hamare paas nahi hai. Isliye humne uske jaisa ek baseline banaya: **StaticTemplate**, yaani template memory jisme na drift detection hai na seekhna. Results simulated LLM par hain (E1: 10 seeds × 2000 queries; [results_summary.md](../results/results_summary.md)):

| System | Sahi jawab (EX %) | Galat reuse (% queries) | Tokens/query |
|---|---|---|---|
| NoMemory (har baar LLM) | 97.2 | 0.00 | 501 |
| GPTCache-style (purana jawab cache) | 70.1 | 28.66 | 287 |
| **StaticTemplate (MEM-SQL jaisa)** | **82.4** | **17.12** | 157 |
| FullFlush (change par sab delete) | 97.6 | 1.71 | 184 |
| **Hamara (DriftMem)** | **98.7** | **0.83** | **155** |
| Hamara + response templates | 98.7 | 0.83 | 91 |

**Simple bhasha mein:**
- MEM-SQL jaisa static memory **lagbhag utne hi tokens bachata hai jitna hamara system**, lekin database badalne par **har 6 mein se 1 jawab galat** reuse se aata hai (17.12%)
- Hamara system utni hi bachat rakhta hai aur galat reuse ko **0.83%** tak le aata hai
- Sab memory delete karne se (FullFlush) safety milti hai, lekin 16% zyada tokens lagte hain

**Kaunsa hissa sabse zaroori nikla (ablation):**
- **Dependency-level invalidation** hatane par galat reuse 0.83% se **19.16%** ho gaya. Yahi hamara core contribution hai
- **Fingerprint gate** hatane par 6.37%
- **Feedback** hatane par 1.62%
- **Decay, confidence tiers aur quick validation** ka is workload mein koi khaas asar nahi dikha. Viva mein yeh honestly batana hai

---

## 6. MEM-SQL kahan hamse aage hai (honestly)

| Point | Detail |
|---|---|
| Richer memory | MEM-SQL SQL ke **tukde (components)** aur **schema concepts** bhi yaad rakhta hai, isliye naye combination wale sawaal bhi bana sakta hai. Hamara system sirf poore query templates rakhta hai |
| Real benchmark | MEM-SQL 4 real datasets (HARE, 1,600 requests) par test hua. Hamara DriftBench synthetic hai |
| Real LLM | MEM-SQL ke saare results real LLM par hain. Hamare zyadatar results simulated LLM par hain, real LLM test chhota hai (Claude Haiku, 3 seeds × 250 queries) |

**Isliye hamara claim chhota aur saaf hai:** hum MEM-SQL se "behtar Text-to-SQL" nahi hain. Hum yeh dikhate hain ki **database badalne par memory reuse ko safe kaise rakha jaye**, aur yeh kaam MEM-SQL ne khud "open problem" bataya hai. Dono ko saath bhi joda ja sakta hai: MEM-SQL ki memory + hamara drift detection aur invalidation.

---

## 7. Ek line mein

> **MEM-SQL:** "Yeh sawaal pehle dekha hai, purana SQL chala do."
> **Hamara system:** "Yeh sawaal pehle dekha hai. Kya database tab se badla hai? Kya yeh SQL ab tak bharosemand raha hai? Agar haan, to chala do, warna dobara bana lo."
