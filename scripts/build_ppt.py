import copy, pymupdf
from pptx import Presentation
from pptx.util import Emu, Pt, Inches
from pptx.dml.color import RGBColor

import os; os.makedirs(".pptimg",exist_ok=True)
FIG="thesis/figures/"
for n in ("arch","decision_flow","F3_pareto_tokens_vs_accuracy","F5_ablation","F1_rolling_accuracy"):
    pymupdf.open(FIG+n+".pdf")[0].get_pixmap(dpi=170).save(f".pptimg/{n}.png")

prs=Presentation("Minor_project_ppt_Format.pptx")
S=prs.slides
RED=RGBColor(0xC0,0x00,0x00)

def set_runs(para,text,size=None):
    r=para.runs
    r[0].text=text
    for x in r[1:]: x._r.getparent().remove(x._r)
    if size: r[0].font.size=Pt(size)

def body(slide,items,size=18,width=None,left=None,top=None,height=None):
    ph=[s for s in slide.placeholders if s.placeholder_format.type in (7,2) or s.name.startswith("Content")][0]
    if width: ph.width=Emu(width)
    if left is not None: ph.left=Emu(left)
    if top is not None: ph.top=Emu(top)
    if height: ph.height=Emu(height)
    tf=ph.text_frame; tf.word_wrap=True
    for extra in tf.paragraphs[1:]:
        extra._p.getparent().remove(extra._p)
    first=True
    for it in items:
        txt,lvl=(it if isinstance(it,tuple) else (it,0))
        para=tf.paragraphs[0] if first else tf.add_paragraph()
        first=False
        para.level=lvl
        para.text=""
        r=para.add_run(); r.text=txt; r.font.size=Pt(size-2*lvl)
        para.space_after=Pt(6)
    for extra in tf.paragraphs[len(items):]:
        extra._p.getparent().remove(extra._p)
    return ph

def pic(slide,name,l,t,w=None,h=None):
    return slide.shapes.add_picture(f".pptimg/{name}.png",Emu(l),Emu(t),Emu(w) if w else None,Emu(h) if h else None)

def table(slide,rows,l,t,w,colw,size=14,rowh=380000):
    gs=slide.shapes.add_table(len(rows),len(rows[0]),Emu(l),Emu(t),Emu(w),Emu(rowh*len(rows)))
    tb=gs.table
    for j,cw in enumerate(colw): tb.columns[j].width=Emu(int(w*cw))
    for i,row in enumerate(rows):
        tb.rows[i].height=Emu(rowh)
        for j,v in enumerate(row):
            c=tb.cell(i,j); c.text=str(v)
            for p in c.text_frame.paragraphs:
                for r in p.runs:
                    r.font.size=Pt(size); r.font.bold=(i==0)
            c.margin_top=c.margin_bottom=Emu(30000)
    return gs

def notes(slide,text): slide.notes_slide.notes_text_frame.text=text

# ---- Slide 1: title
s=S[0]
for sh in s.shapes:
    if sh.has_text_frame and sh.name.startswith("Subtitle") and "Minor Project Presentation" in sh.text_frame.text:
        set_runs(sh.text_frame.paragraphs[2],"Adaptive Self-Learning SQL Agent: Reducing Token Consumption and Latency through Drift-Aware Continuous Learning",26)
        sh.text_frame.paragraphs[2].runs[0].font.italic=False
        sh.text_frame.word_wrap=True
people=[("Prabhat Kumar Singh","Roll No. 300012723042"),("Vidhirani Netam","Roll No. 300012723071"),("Suman Kumar","Roll No. 300012723065")]
k=0
for sh in s.shapes:
    if sh.has_text_frame and sh.left<500000 and sh.name.startswith("Subtitle"):
        ps=sh.text_frame.paragraphs
        if ps[0].text.startswith("Presented"):
            nm,ro=people[0]; set_runs(ps[1],nm); set_runs(ps[2],ro); set_runs(ps[3],"CSE (AI), Sem VII")
        else:
            k+=1; nm,ro=people[k]; set_runs(ps[0],nm); set_runs(ps[1],ro); set_runs(ps[2],"CSE (AI), Sem VII")
        for p in ps[0:] :
            for r in p.runs: r.font.italic=False
    if sh.name=="TextBox 3":
        set_runs(sh.text_frame.paragraphs[0],"Dr. J. P. Patra",28); set_runs(sh.text_frame.paragraphs[1],"Associate Professor, Dept. of CSE, UTD",22)
        for p in sh.text_frame.paragraphs:
            for r in p.runs: r.font.italic=False
notes(s,"Namaste. Hum Prabhat, Vidhirani aur Suman hain, guide Dr. J. P. Patra. Hamara project hai Adaptive Self-Learning SQL Agent: ek aisa text-to-SQL agent jo database ke badalne (drift) par bhi apni memory sahi rakhta hai aur LLM ka token aur time bachata hai.")

# ---- Slide 2: contents
body(S[1],["Research Objective","Problem Statement","Literature Survey","Research Methodology","Expected Outcome / Outcome","Results and Discussion","Scope of Project","Progress So Far","References"],20)
notes(S[1],"Presentation ka flow: objective, problem, literature, methodology, results, scope, progress aur references.")

# ---- Slide 3: objective
body(S[2],["Reduce LLM token consumption and latency of a text-to-SQL agent by reusing earlier work (memory)",
 "Keep the memory correct when the database changes: renamed columns, unit changes, recoded values",
 "Learn continuously from success and user feedback, without retraining the LLM",
 "Compare against no memory, GPTCache-style caching, static templates and full flushing, with honest statistics"],20)
notes(S[2],"Hamare 4 objectives: (1) token aur latency kam karna, (2) memory ko drift ke baad bhi sahi rakhna, (3) feedback se seekhna bina retraining ke, (4) baselines se fair comparison.")

# ---- Slide 4: problem
body(S[3],["An LLM SQL agent pays full cost for every question, even when it is structurally the same as an earlier one",
 "Caches and memories assume a static database",
 ("Loud drift: a renamed column raises an error, so the agent recovers at the price of a wasted attempt",1),
 ("Silent drift: a unit change or recoded value runs fine but returns a wrong answer",1),
 "Flushing everything on any change is safe but throws away most of the savings",
 "Question: can column-level drift detection keep savings and avoid wrong answers?"],19)
notes(S[3],"Problem: memory static database maanti hai. Silent drift sabse khatarnak hai: query chalti hai par answer galat deti hai. Poora flush karna safe hai lekin saving khatam kar deta hai.")

# ---- Slide 5: literature
body(S[4],["Spider and BIRD: standard text-to-SQL benchmarks; LLM prompting pipelines are costly per query",
 "Semantic caches (GPTCache, MeanCache) and agentic plan caching reuse answers by similarity, but have no notion of schema drift",
 "MEM-SQL (base paper) and AgentSM: memory and trajectories for SQL agents, assume a stable schema",
 "Research gap: nobody tracks which columns a stored answer depends on, so none can invalidate only the affected entries",
 "Our contribution: dependency-aware, confidence-gated memory with drift detection"],19)
notes(S[4],"Literature mein caching aur memory ke kaam hain par kisi ne column-level dependency ke saath drift handle nahi kiya. Yahi hamara gap aur contribution hai. Thesis ke Table 2.1 mein poori comparison hai.")

# ---- Slide 6: methodology (flowchart)
ph=body(S[5],["Typed-slot SQL templates keyed by a structural signature",
 "Beta-posterior confidence: direct reuse / validate / LLM",
 "Column fingerprints polled every P queries; only dependent entries are invalidated",
 "Feedback updates confidence; half-life decay forgets"],15,width=4300000,height=2500000)
pic(S[5],"decision_flow",5300000,1000000,h=5150000)
pic(S[5],"arch",838200,3650000,w=3900000)
notes(S[5],"Methodology: sawal aata hai -> parse karke slots nikalte hain -> memory mein template dhoondte hain -> confidence C se teen raaste: direct, validate ya LLM. Har P queries par column fingerprint compare karte hain, jis entry ka column badla sirf wahi stale hoti hai. Figure right mein per-query flow hai, neeche architecture.")

# ---- Slide 7: expected/outcome
body(S[6],["Expected: fewer tokens and lower latency at equal accuracy, and fewer wrong answers after drift",
 "Achieved (synthetic DriftBench, 10 seeds): 98.7% execution accuracy, 69% fewer tokens, 0.83% wrong reuse",
 "Real LLM (Claude Haiku 5.5): 69.8% fewer tokens, 83.4% lower latency, 99.4% accuracy",
 "Real Spider/BIRD databases: ~60% / ~52% fewer tokens against no memory",
 "Honest findings: confidence tiers cost ~2 points under a slow monitor; quick validation never fired"],19)
notes(S[6],"Expected outcome aur actual outcome saath mein. Main numbers: 98.7% accuracy, 69% kam tokens. Real LLM par 69.8% token aur 83.4% latency ki bachat. Hum negative findings bhi report karte hain.")

# ---- Slide 8: results with table + figure
rows=[["System","EX %","Tokens/q","Wrong reuse %"],
["No memory","~99","~500","0"],
["GPTCache-style cache","68","~200","high"],
["Static template","~97","~190","~3"],
["Full flush","98.6","~184","0.5"],
["Ours (driftmem)","98.7","155","0.83"]]
rows[1]=["No memory","98.9","501","0.0"]  # kept conservative; replaced below if mismatched
S[7].shapes[0].text_frame.paragraphs[0].runs[0].text=S[7].shapes[0].text_frame.paragraphs[0].runs[0].text
ph=[s for s in S[7].placeholders if s.name.startswith("Content")][0]
ph._element.getparent().remove(ph._element)
a=pic(S[7],"F3_pareto_tokens_vs_accuracy",838200,1000000,h=3200000)
b=pic(S[7],"F5_ablation",838200+a.width+200000,1000000,w=10500000-a.width-200000)
tb=S[7].shapes.add_textbox(Emu(838200),Emu(4350000),Emu(10500000),Emu(1800000)); tf=tb.text_frame; tf.word_wrap=True
lines=["Left: tokens vs accuracy trade-off (Ours is on the Pareto front). Right: ablation: fine-grained invalidation is the decisive component.",
"Main run: 98.7% EX, 155 tokens/query (-69% vs no memory), wrong reuse 0.83%.",
"Real GPTCache (untuned): 27.8% EX and 72.1% wrong reuse; real LLM on Spider: -44.3% tokens, -51.6% latency."]
for i,l in enumerate(lines):
    p=tf.paragraphs[0] if i==0 else tf.add_paragraph(); r=p.add_run(); r.text=l; r.font.size=Pt(16); p.space_after=Pt(6)
notes(S[7],"Results: left graph mein token vs accuracy dikhta hai, hamara system best trade-off par hai. Right graph ablation hai: fine-grained invalidation hata do toh accuracy gir jaati hai. Screenshots ke liye pytest ka 32 passed output aur run output yahin dikha sakte hain.")

# ---- Slide 9: scope
body(S[8],["Applies to enterprise analytics assistants and BI chatbots that answer similar questions over changing data",
 "Current limits: single-SELECT queries, lexical encoder, single user stream, six drift types",
 "Most real-database runs use a simulated LLM; real-LLM runs are small",
 "Future: larger real-LLM study on BIRD/Spider, learned embeddings, multi-user workloads, MEM-SQL/AgentSM head-to-head"],20)
notes(S[8],"Scope: enterprise chatbots. Limitations hum seedha batate hain: sirf single SELECT, simulated LLM zyada experiments mein. Future mein bade real-LLM experiments.")

# ---- Slide 10: progress
rows=[["Phase","Status"],
["Study, literature survey, novelty selection","Done"],
["Design and implementation (driftmem, DriftBench)","Done, 32 tests pass"],
["Experiments E1-E13 (synthetic, Spider, BIRD, real LLM, GPTCache, stress)","Done"],
["Thesis report","Written"],
["Research paper","Just started (writing in progress)"],
["Bigger real-LLM test: run the agent with the real Claude model on many more real Spider/BIRD questions (needs API budget)","Remaining"]]
ph=[s for s in S[9].placeholders if s.name.startswith("Content")][0]
ph._element.getparent().remove(ph._element)
table(S[9],rows,838200,1150000,10500000,[0.65,0.35],size=16,rowh=560000)
notes(S[9],"Progress: implementation aur 13 experiments complete hain, thesis complete hai aur paper likhna shuru ho gaya hai (in progress). Baaki hai bada real-LLM study aur paper submission.")

# ---- Slide 11: references
body(S[10],["Books: none; thesis cites papers and documentation",
 "Research papers: T. Yu et al., Spider (EMNLP 2018); J. Li et al., BIRD (NeurIPS 2023); MEM-SQL; AgentSM; MeanCache; Agentic Plan Caching (NeurIPS 2025, arXiv:2506.14852)",
 "Websites: GPTCache (github.com/zilliztech/GPTCache); Anthropic Messages API documentation",
 "Full list: see thesis References (IEEE style)"],18)
notes(S[10],"References ki poori list thesis mein hai.")

# ---- Slide 12: additional
ph=[s for s in S[11].placeholders if s.name.startswith("Content")]
tt=S[11].shapes[0]
r=tt.text_frame.paragraphs[0].runs
r[0].text="Additional Results (E9 to E13)"
for x in r[1:]: x._r.getparent().remove(x._r)
tt.left,tt.top,tt.width,tt.height=Emu(960864),Emu(136525),Emu(10515600),Emu(700000)
r[0].font.size=Pt(40); r[0].font.italic=False; r[0].font.bold=True; r[0].font.color.rgb=RED
if ph: ph[0]._element.getparent().remove(ph[0]._element)
rows=[["Experiment","Finding"],
["E9 Spider (5 DBs, simulated LLM)","Ours 97.8% EX, 203 tok/q, wrong reuse 2.0%"],
["E10 BIRD (4 DBs, simulated LLM)","Ours 97.1% EX, 720 tok/q, wrong reuse 2.0%"],
["E11 real LLM on Spider (small)","-44.3% tokens, -51.6% latency; accuracy inconclusive"],
["E12 real GPTCache library","27.8% EX / 72.1% wrong reuse vs Ours 98.7% / 0.8%"],
["E13 stress scenarios","Decay saves ~47 tok/q on popularity shift; verify-on-thumbs-down adds +2.1 pp"]]
table(S[11],rows,838200,1300000,10500000,[0.38,0.62],size=15,rowh=560000)
notes(S[11],"Real databases par bhi saving confirm hui, lekin StaticTemplate+feedback par token advantage replicate nahi hua. GPTCache real library untuned defaults par bahut galat jawab deti hai. Stress tests mein humari limitations bhi dikhi.")

notes(S[12],"Thank you. Ab aapke sawal.")
prs.save("Minor_Project_Presentation.pptx")
print("saved")
