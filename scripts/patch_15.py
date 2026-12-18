import re, copy, zipfile, shutil
from pptx import Presentation
from lxml import etree
SRC="Adaptive_SQL_Agent_15slides.pptx"
F="Adaptive_SQL_Agent_15slides_v2.pptx"
p=Presentation(SRC)
A="http://schemas.openxmlformats.org/drawingml/2006/main"
# ---- renumber citations (old -> new)
MAP={"8":"3","9":"4","10":"5","11":"6","12":"7","13":"8","14":"9"}
def renum(t): return re.sub(r"\[(\d+)\]",lambda m:"["+MAP.get(m.group(1),m.group(1))+"]",t)
tbl=[s for s in p.slides[4].shapes if getattr(s,"has_table",False) and s.has_table][0].table
for r in tbl.rows:
    for para in r.cells[0].text_frame.paragraphs:
        for run in para.runs: run.text=renum(run.text)
# slide 11: cite datasets
t11=[s for s in p.slides[10].shapes if getattr(s,"has_table",False) and s.has_table][0].table
for r in t11.rows:
    for para in r.cells[0].text_frame.paragraphs:
        for run in para.runs:
            if run.text.strip()=="E9: Spider": run.text="E9: Spider [1]"
            if run.text.strip()=="E10: BIRD": run.text="E10: BIRD [2]"
# ---- references slide
s=p.slides[13]
boxes={sh.name:sh for sh in s.shapes if sh.has_text_frame}
old={}
for nm in ("Text 2","Text 3"):
    for para in boxes[nm].text_frame.paragraphs:
        txt="".join(r.text for r in para.runs)
        m=re.match(r"\[(\d+)\]\s*(.*)",txt)
        if m: old[m.group(1)]=m.group(2)
order=["1","2","8","9","10","11","12","13","14"]
newtxt=[f"[{i+1}] {old[o]}" for i,o in enumerate(order)]
def fill(box,items):
    tb=box.text_frame._txBody
    paras=tb.findall("{%s}p"%A)
    proto=copy.deepcopy(paras[0])
    for pp in paras: tb.remove(pp)
    for it in items:
        q=copy.deepcopy(proto)
        runs=q.findall("{%s}r"%A)
        runs[0].find("{%s}t"%A).text=it
        for r in runs[1:]: q.remove(r)
        tb.append(q)
fill(boxes["Text 2"],newtxt[:5]); fill(boxes["Text 3"],newtxt[5:])
for para in boxes["Text 1"].text_frame.paragraphs:
    for r in para.runs: r.text="Key sources cited in this presentation"
# ---- slide 1: remove the word "Mentor:"
for sh in p.slides[0].shapes:
    if sh.has_text_frame:
        for para in sh.text_frame.paragraphs:
            for r in para.runs:
                if r.text.startswith("Mentor:"): r.text=r.text.replace("Mentor:","").lstrip()
p.save(F)
# ---- blue -> black (not on the template thank-you slide = last slide)
last=f"ppt/slides/slide{len(p.slides)}.xml"
names=[sl.part.partname for sl in p.slides]
lastname=str(names[-1]).lstrip("/")
M={"1F3A5F":"212121","14284A":"000000","E4EAF3":"EFEFEF","E8EDF5":"EFEFEF","156082":"212121"}
def rec(s):
    for k,v in M.items(): s=re.sub(r'(srgbClr val=")%s(")'%k,r"\g<1>%s\2"%v,s,flags=re.I)
    return s
tmp=F+".tmp"; zin=zipfile.ZipFile(F); zout=zipfile.ZipFile(tmp,"w",zipfile.ZIP_DEFLATED)
for it in zin.infolist():
    d=zin.read(it.filename); n=it.filename
    if n.startswith("ppt/theme/") and n.endswith(".xml"):
        s=d.decode("utf8")
        for k,v in M.items(): s=s.replace(f'val="{k}"',f'val="{v}"')
        d=s.encode("utf8")
    elif (n.startswith("ppt/slides/slide") and n.endswith(".xml") and n!=lastname) or (n.startswith("ppt/charts/") and n.endswith(".xml")):
        d=rec(d.decode("utf8")).encode("utf8")
    zout.writestr(it,d)
zout.close(); zin.close(); shutil.move(tmp,F)
print("done",lastname)
