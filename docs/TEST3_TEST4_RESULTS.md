# Test 3 aur Test 4 ke Results (E12, E13)

Branch: `vidhi`. Dono experiments DriftBench (synthetic DB) par **simulated LLM** ke saath chale hain. Setting E1 jaisi hai: 10 seeds × 2000 queries, p_err = 0.05, feedback rate = 20%. Inme koi API kharcha nahi laga.

Raw results aur poori tables yahan hain:
- [results/gptcache/REPORT.md](../results/gptcache/REPORT.md)
- [results/stress/REPORT.md](../results/stress/REPORT.md)

---

## Test 3 (E12): asli GPTCache library se muqabla

### Pehle kya kami thi
Paper mein "GPTCache-style" baseline hamara khud ka banaya hua version tha. Reviewer keh sakta tha ki "asli GPTCache se compare kyun nahi kiya?"

### Ab kya kiya
Asli library `gptcache` (v0.1.44) install karke usi ki default setup chalayi:
- Uska Onnx embedding model (paraphrase-albert)
- sqlite + faiss storage
- `SearchDistanceEvaluation`
- `get()` / `put()` API

Cache mein "sawaal → SQL" store hota hai. Hit milne par purana SQL chalta hai. Asli GPTCache mein invalidation, confidence ya feedback nahi hota, isliye wahi rakha gaya. Code: [src/driftmem/gptcache_real.py](../src/driftmem/gptcache_real.py), script: [experiments/run_gptcache.py](../experiments/run_gptcache.py).

**Threshold ka matlab:** GPTCache vectors ko normalize karta hai. Uska `similarity_threshold = s` asal mein **cosine ≥ 2s−1** ke barabar hai. Yaani default 0.8 ka matlab hai **cosine ≥ 0.6**, jo bahut dheeli shart hai. Isliye 4 thresholds try kiye: 0.7, 0.8 (default), 0.9 aur 0.95.

### Results

| System | Sahi jawab (EX %) | Galat reuse / query % | Tokens / query | Hit % |
|---|---|---|---|---|
| NoMemory (har baar LLM) | 97.2 ± 0.4 | 0.0 | 501 | 0 |
| GPTCache-style (hamara purana re-implementation) | 70.1 ± 5.6 | 28.7 | 287 | 52 |
| **GPTCache asli @0.7** | 16.3 ± 6.8 | 83.7 | 99 | 98 |
| **GPTCache asli @0.8 (default)** | **27.8 ± 6.2** | **72.1** | 109 | 96 |
| **GPTCache asli @0.9** | 52.0 ± 5.7 | 47.7 | 142 | 88 |
| **GPTCache asli @0.95** | 67.7 ± 4.8 | 31.5 | 199 | 74 |
| **Hamara (Ours)** | **98.7 ± 0.6** | **0.8** | 155 | 85 |
| GPTCache asli @0.8, **bina drift** | 23.9 ± 6.2 | 76.1 | 100 | 99 |
| Ours, bina drift | 98.8 ± 0.6 | 0.8 | 142 | 87 |

### Simple bhasha mein
1. **Asli GPTCache hamare purane re-implementation se bhi kaafi kharab nikla.** Default setting par sirf 28% jawab sahi aaye. Yaani paper ke "GPTCache-style" numbers GPTCache ke saath anyay nahi the. Ulta, asli GPTCache unse bhi kharab hai.
2. **Iski wajah drift nahi, balki literal values ki confusion hai.** Bina drift ke bhi GPTCache 76% galat reuse karta hai. Uska model "Finance ki average salary" aur "HR ki lowest salary" ko almost same maanta hai aur purana SQL de deta hai. Template + slots (`:p0`, `:p1`) isi problem ko solve karte hain.
3. **Threshold kitna bhi kadak karo, GPTCache hamari accuracy tak nahi pahunchta.** Sabse kadak (0.95) par bhi 68% sahi aaye aur tokens hamse zyada lage (199 vs 155).
4. **GPTCache ke kam tokens (99–142) dhokha hain.** Woh isliye kam hain kyunki woh lagbhag har sawaal par galat SQL reuse kar deta hai.

### Dhyan rakhne wali baatein (honestly)
- GPTCache ka asli kaam **pure jawab** cache karna hai (jaise chatbot ke repeated sawaal). Hum use "sawaal → SQL" cache ki tarah use kar rahe hain. Yeh uska fair use hai, lekin uska design isi ke liye nahi bana.
- GPTCache ka embedding model general-purpose hai. Hamara encoder DriftBench ke sawaalon ke hisaab se bana hai, jo hamare favour mein jaata hai.
- Speed ke liye har unique sawaal (kul 1,491) ka embedding ek baar library ke apne `Onnx().to_embeddings()` se nikaal kar save kiya gaya. Cache ko bilkul wahi vectors milte hain, isliye result par koi asar nahi.
- Simulated LLM aur synthetic DB par hai. Spider/BIRD par E12 nahi chala, kyunki `data/` folder local mein nahi hai.

---

## Test 4 (E13): decay, confidence tiers aur quick validation kab kaam aate hain

### Pehle kya kami thi
E2 (ablation) mein in teeno ka koi asar nahi dikha tha. Wajah yeh thi ki E1 setting mein monitor har 10 queries par check karta hai aur feedback hamesha sahi hota hai, to baaki safety layers ki zaroorat hi nahi padti.

### Ab kya kiya
Mushkil situations banayi, ek-ek karke. Code: [experiments/run_stress.py](../experiments/run_stress.py).

| Scenario | Kya badla |
|---|---|
| base | E1 jaisa (reference) |
| slow-monitor | Monitor har 10 ki jagah **har 250 queries** par check karta hai |
| noisy-fb | **20% feedback galat** hai (👍 ki jagah 👎 ya ulta) |
| pop-shift | Beech mein (query 1000 se) **log alag tarah ke sawaal poochne lagte hain** |
| combined | Teeno ek saath |

### Results: har component ko hatane par kya hua (Ours ke muqable, 10 seeds paired)

| Component hataya | base | slow-monitor | noisy-fb | pop-shift | Fayda saabit hua? |
|---|---|---|---|---|---|
| **Decay** | +6 tokens | +6 tokens | +4 tokens | **+47 tokens (+28%)** | ✅ **Haan.** Jab sawaal badalte hain, to decay purani unused entries ko hataakar nayi jagah banata hai |
| **Confidence tiers** (👎 par entry hata do) | +5 tokens | **EX +2.1 pp behtar** ❌ | **+15 tokens (+10%)** | −5 tokens | 🟡 **Mixed.** Galat feedback ke saamne tokens bachata hai, lekin slow monitor mein nuksaan karta hai |
| **Quick validation** | 0 | 0 | 0 | 0 | ❌ **Nahi.** Har scenario mein bilkul zero fark |

(Tokens = per-query tokens ka fark. Sabke 95% CI table mein hain: [results/stress/REPORT.md](../results/stress/REPORT.md).)

### 1. Decay: ab iska fayda dikh gaya ✅
Popularity shift mein decay hatane par **47 tokens/query zyada** lage (168 se 215, +28%), aur accuracy same rahi. Bina decay ke purane, ab bekaar templates memory mein jagah ghere rehte hain aur naye sawaalon ke templates evict hote rehte hain.

### 2. Confidence tiers: do dhaari talwaar 🟡
- ✅ **Galat feedback (noisy-fb) mein:** confidence hatane par **15 tokens/query zyada** lage, accuracy same rahi. Ek galat 👎 se achha template delete nahi hota, sirf thoda bharosa kam hota hai.
- ❌ **Slow monitor mein:** confidence ke saath accuracy **2.1 pp kam** (95.6% vs 97.7%) aayi. Diagnosis ([analysis neeche](#diagnosis-slow-monitor-mein-confidence-kyun-haara)): silent drift ke baad purane template ka bharosa itna zyada tha ki 👎 milne par bhi woh seedha reuse hota raha.

### 3. Quick validation: is design mein bekaar ❌
Quick-validation tier 4.5–7.5% sawaalon par chalta hai, lekin kabhi kuch nahi pakadta:
- **EXPLAIN check** sirf wahi errors pakadta hai jo SQL chalane par bhi pakde jaate (rename jaise).
- **"Khaali result" sanity check** ek baar bhi trigger nahi hua. Unit change mein result khaali nahi, balki 100 guna bada hota hai.

**Sujhaav:** paper mein quick validation ko "optional, abhi koi fayda nahi dikha" likho, ya future work mein **result-magnitude check** (jaise "jawab achanak 100 guna bada ho gaya") ki tarah redesign karo.

### Diagnosis: slow monitor mein confidence kyun haara
Seed 0 par: unit change query 507 par hua, monitor ne use query 750 par pakda. Beech ke time mein:
- **Ours:** 103 galat reuse, zyada tar "direct" tier mein
- **Evict wala (− confidence tiers):** sirf 21 galat reuse

Pehle 20+ baar sahi chalne se template ka bharosa itna badh gaya tha ki do-teen 👎 se bhi woh "direct reuse" tier se neeche nahi aaya.

### Naya variant: "Ours + verify" (exploratory)
Is kamzori ko theek karne ke liye ek chhota badlav try kiya. **👎 milte hi entry "suspect" ho jaati hai, aur agle matching sawaal par LLM se dobara SQL banta hai:**
- SQL **same** aaya → 👎 galat tha, purana bharosa bacha rehta hai
- SQL **alag** aaya → template replace ho jaata hai

Code: [agent.py](../src/driftmem/agent.py) mein `feedback="verify"`. Default system nahi badla.

| Scenario | Ours | − confidence tiers (evict) | **Ours + verify** |
|---|---|---|---|
| base: EX % / tokens | 98.7 / 155 | 98.8 / 160 | **99.0 / 155** |
| slow-monitor: EX % / tokens | 95.6 / 155 | 97.7 / 160 | **97.8 / 156** |
| noisy-fb: EX % / tokens | 98.6 / **156** | 98.5 / 172 | 98.6 / 170 |
| pop-shift: EX % / tokens | 98.6 / 168 | 98.9 / 163 | 98.8 / 168 |
| combined: EX % / tokens | 95.5 / 168 | 97.5 / 174 | 97.4 / 181 |

**Matlab:**
- ✅ Slow monitor mein verify ne poora nuksaan theek kar diya: EX 95.6% se 97.8%, sirf +1 token/query.
- ✅ Base setting mein bhi chhota sa sudhaar: +0.3 pp EX, aur yeh statistically significant hai.
- ❌ Lekin galat feedback (noisy-fb) mein verify har galat 👎 par ek LLM call karta hai, isliye confidence wala token-fayda (+13 tokens) chala jaata hai.
- **Koi ek setting sab jagah best nahi hai.** Agar monitor tez hai aur feedback noisy hai, to plain confidence behtar hai. Agar monitor slow ho sakta hai, to verify behtar hai.

**Zaroori:** "Ours + verify" ko results dekhne ke **baad** joda gaya, aur iske parameters tune nahi kiye gaye. Paper mein ise main method nahi, balki "exploratory variant / future work" ki tarah likhna chahiye. Pakka claim karne ke liye naye seeds par dobara test hona chahiye.

---

## Paper / thesis ke liye kya badalna chahiye

| Pehle likha tha | Ab kya likh sakte hain |
|---|---|
| "Baselines hamare simplified re-implementations hain" | GPTCache ab **asli library** se bhi test hua. Hamara re-implementation asli se zyada *generous* tha |
| "Decay ka koi measurable effect nahi" | Decay popularity shift mein **28% tokens bachata hai** |
| "Confidence tiers ka koi effect nahi" | Confidence galat feedback ke saamne **~10% tokens bachata hai**, lekin slow monitor mein nuksaan karta hai |
| "Quick validation ka koi effect nahi" | Ab bhi koi effect nahi, aur wajah bhi pata hai (redundant design). Optional ya future work |

Paper aur thesis ki `.tex` files abhi update **nahi** ki gayi hain. Team ke saath decide karke update karni hongi.

---

## Dobara chalane ka tareeka

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt -r requirements-gptcache.txt
.\.venv\Scripts\python.exe experiments\run_gptcache.py --embed-only   # ~20 min, ek hi baar
.\.venv\Scripts\python.exe experiments\run_gptcache.py                # E12, ~35 min
.\.venv\Scripts\python.exe experiments\run_stress.py                  # E13, ~25 min
.\.venv\Scripts\python.exe -m pytest tests -q
```
