import re, copy, zipfile, shutil
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.opc.constants import RELATIONSHIP_TYPE as RT
from lxml import etree

SRC="Adaptive_SQL_Agent_Final.pptx"
OUT="Adaptive_SQL_Agent_20slides.pptx"
A="http://schemas.openxmlformats.org/drawingml/2006/main"
R="http://schemas.openxmlformats.org/officeDocument/2006/relationships"
p=Presentation(SRC)
S=lambda i:p.slides[i-1]
def byname(slide,name):
    for s in slide.shapes:
        if s.name==name: return s
    raise KeyError(name)
def settext(shape,txt,size=None):
    para=shape.text_frame.paragraphs[0]; r=para.runs
    r[0].text=txt
    for x in r[1:]: x._r.getparent().remove(x._r)
    if size: r[0].font.size=Pt(size)
def setparas(shape,lines,size=None,bold_first=False,after=300):
    tf=shape.text_frame; tb=tf._txBody
    paras=tb.findall("{%s}p"%A); proto=copy.deepcopy(paras[0])
    for q in paras: tb.remove(q)
    for t in lines:
        q=copy.deepcopy(proto); runs=q.findall("{%s}r"%A)
        runs[0].find("{%s}t"%A).text=t
        for x in runs[1:]: q.remove(x)
        pPr=q.find("{%s}pPr"%A)
        if pPr is None: pPr=etree.SubElement(q,"{%s}pPr"%A); q.insert(0,pPr)
        sp=pPr.find("{%s}spcAft"%A)
        if sp is None: sp=etree.SubElement(pPr,"{%s}spcAft"%A)
        for c in list(sp): sp.remove(c)
        etree.SubElement(sp,"{%s}spcPts"%A).set("val",str(after))
        if size: runs[0].find("{%s}rPr"%A).set("sz",str(int(size*100)))
        tb.append(q)

# ------------- new status slide: copy of slide 14 (Expected Outcome layout)
src=S(14)
ns=p.slides.add_slide(src.slide_layout)
for ph in list(ns.placeholders): ph._element.getparent().remove(ph._element)
for el in src.shapes._spTree:
    tag=etree.QName(el).localname
    if tag not in ("sp","pic","grpSp","cxnSp"): continue
    e=copy.deepcopy(el)
    for blip in e.iter("{%s}blip"%A):
        rid=blip.get("{%s}embed"%R)
        part=src.part.related_part(rid)
        blip.set("{%s}embed"%R, ns.part.relate_to(part,RT.IMAGE))
    ns.shapes._spTree.append(e)
settext(byname(ns,"Text 0"),"Project Status: Done, In Progress, On Hold")
settext(byname(ns,"Text 1"),"What we have finished, what we are doing now, and what is waiting")
for nm,big,small in (("3","13","experiments finished (E1 to E13)"),("6","32","automated tests pass (1 skipped)"),("9","79","pages of thesis written")):
    pass
settext(byname(ns,"Text 3"),"13"); settext(byname(ns,"Text 4"),"experiments finished (E1 to E13)")
settext(byname(ns,"Text 6"),"32"); settext(byname(ns,"Text 7"),"automated tests pass (1 skipped)")
settext(byname(ns,"Text 9"),"5 chapters"); settext(byname(ns,"Text 10"),"thesis written (79 pages)")
# swap the first two cards so that "Done" (green card with tick) is first
dx=Inches(3.08)
col1=["Shape 11","Shape 12","Image 0","Text 13","Text 14"]; col2=["Shape 15","Shape 16","Image 1","Text 17","Text 18"]
for n in col1: byname(ns,n).left=byname(ns,n).left+dx
for n in col2: byname(ns,n).left=byname(ns,n).left-dx
settext(byname(ns,"Text 17"),"Done"); settext(byname(ns,"Text 13"),"In progress")
settext(byname(ns,"Text 21"),"On hold (waiting)")
setparas(byname(ns,"Text 18"),["• driftmem package, DriftBench and 7 systems","• Experiments E1 to E13: synthetic, Spider, BIRD, real LLM, GPTCache, stress tests","• Thesis report and slides"],11)
setparas(byname(ns,"Text 14"),["• Research paper: writing has just started","• Final polishing of the thesis","• Demo and screenshots for the viva"],11)
setparas(byname(ns,"Text 22"),["• Large real-LLM study on real databases: waiting for API budget (about USD 4.6 of 5 used)","• Paper submission: venue not yet decided","• Plagiarism check: after the institute check"],11)
for n in ("Text 18","Text 14","Text 22"): byname(ns,n).text_frame.word_wrap=True

# ------------- slide 21: scope only + recommendations
s21=S(21)
settext(byname(s21,"Text 0"),"Scope of Project")
settext(byname(s21,"Text 1"),"What the project covers, and how the findings can be used")
settext(byname(s21,"Text 13"),"Recommendations")
for n in ("Shape 14","Shape 15","Image 0","Text 16","Text 17","Shape 18","Shape 19","Image 1","Text 20","Text 21","Shape 22","Shape 23","Image 2","Text 24","Text 25"):
    pass
# remove status boxes (green+orange) and the old recommendation card; rebuild one tall card from the green box
for n in ("Shape 18","Shape 19","Image 1","Text 20","Text 21","Shape 22","Shape 23","Image 2","Text 24","Text 25"):
    e=byname(s21,n)._element; e.getparent().remove(e)
box=byname(s21,"Shape 14"); box.height=Inches(2.5)
for nm in ("Shape 26","Text 27"):
    e=copy.deepcopy(byname(s21,nm)._element); s21.shapes._spTree.append(e)
    new=s21.shapes[-1]; new.left=Inches(5.1)
    if nm=="Text 27": new.left=Inches(5.23); oos=new

settext(byname(s21,"Text 16"),"How to use the findings")
t=byname(s21,"Text 17"); t.height=Inches(2.2)
setparas(t,["• Store SQL as typed-slot templates","• Monitor the columns each entry depends on","• Test silent drift, not only loud errors","• Set the poll interval from the acceptable stale window","• Report wrong reuse next to tokens"],14,after=500)
setparas(oos,["Out of scope: multi-turn dialogue, multi-user use, and queries beyond a single SELECT on real databases."],11)
oos.text_frame.paragraphs[0].runs[0].font.bold=False

# ------------- slide 2 list, slide 1 mentor word
rep={"Research Methodology":"Methodology and Architecture","System Architecture and Design":"Decision Flow and Drift Detection","Limitations":"Real Databases and Robustness","Scope of Project and Progress So Far":"Limitations, Scope and Status"}
for s in S(2).shapes:
    if s.has_text_frame:
        for para in s.text_frame.paragraphs:
            for r in para.runs:
                if r.text.strip() in rep: r.text=rep[r.text.strip()]
for s in S(1).shapes:
    if s.has_text_frame:
        for para in s.text_frame.paragraphs:
            for r in para.runs:
                if r.text.startswith("Mentor:"): r.text=r.text.replace("Mentor:","").lstrip()

# ------------- citations (new numbering [1]-[9])
MAP={"8":"3","9":"4","10":"5","11":"6","12":"7","13":"8","14":"9"}
def renum(t): return re.sub(r"\[(\d+)\]",lambda m:"["+MAP.get(m.group(1),m.group(1))+"]",t)
def tables(sl): return [s.table for s in sl.shapes if getattr(s,"has_table",False) and s.has_table]
for tb in tables(S(5)):
    for r in tb.rows:
        for para in r.cells[0].text_frame.paragraphs:
            for run in para.runs: run.text=renum(run.text)
for tb in tables(S(18)):
    for r in tb.rows:
        for para in r.cells[0].text_frame.paragraphs:
            for run in para.runs:
                if run.text.strip()=="E9: Spider": run.text="E9: Spider [1]"
                if run.text.strip()=="E10: BIRD": run.text="E10: BIRD [2]"
s=S(22); boxes={sh.name:sh for sh in s.shapes if sh.has_text_frame}
old={}
for nm in ("Text 2","Text 3"):
    for para in boxes[nm].text_frame.paragraphs:
        txt="".join(r.text for r in para.runs); m=re.match(r"\[(\d+)\]\s*(.*)",txt)
        if m: old[m.group(1)]=m.group(2)
order=["1","2","8","9","10","11","12","13","14"]
newtxt=[f"[{i+1}] {old[o]}" for i,o in enumerate(order)]
setparas(boxes["Text 2"],newtxt[:5]); setparas(boxes["Text 3"],newtxt[5:])
settext(boxes["Text 1"],"Key sources cited in this presentation")

# ------------- order + drop
KEEP=[1,2,3,4,5,7,9,8,10,11,14,15,17,18,19,20,21,24,22,23]
ids=p.slides._sldIdLst; items=list(ids)
by={i:items[i-1] for i in range(1,len(items)+1)}
for i,sld in by.items():
    if i not in KEEP: p.part.drop_rel(sld.rId)
for sld in items: ids.remove(sld)
for i in KEEP: ids.append(by[i])

# ------------- colours: red only for titles, black instead of blue
def recolor(xml):
    xml=re.sub(r'(srgbClr val=")C00000(")',r'\g<1>212121\2',xml,flags=re.I)
    xml=re.sub(r'(srgbClr val=")7F0000(")',r'\g<1>000000\2',xml,flags=re.I)
    return xml
for sl in p.slides:
    root=sl._element; x=etree.tostring(root,encoding="unicode"); new=recolor(x)
    if new!=x:
        nr=etree.fromstring(new.encode("utf8"))
        for ch in list(root): root.remove(ch)
        for ch in list(nr): root.append(ch)
def red_runs(shape):
    for rpr in shape._element.iter("{%s}rPr"%A):
        sf=rpr.find("{%s}solidFill"%A)
        if sf is not None:
            for c in list(sf): sf.remove(c)
            etree.SubElement(sf,"{%s}srgbClr"%A).set("val","C00000")
for sl in p.slides:
    for sh in sl.shapes:
        if sh.is_placeholder and "TITLE" in str(sh.placeholder_format.type): red_runs(sh)
for sh in p.slides[0].shapes:
    if sh.has_text_frame and sh.text_frame.text.startswith("Adaptive Self-Learning"): red_runs(sh)
p.save(OUT)
lastname=str(p.slides[-1].part.partname).lstrip("/")
M={"1F3A5F":"212121","14284A":"000000","E4EAF3":"EFEFEF","E8EDF5":"EFEFEF","156082":"212121","FBE9E9":"EFEFEF","C00000":"212121"}
def rec2(s):
    for k,v in M.items():
        if k=="C00000": continue
        s=re.sub(r'(srgbClr val=")%s(")'%k,r"\g<1>%s\2"%v,s,flags=re.I)
    return s
tmp=OUT+".tmp"; zin=zipfile.ZipFile(OUT); zout=zipfile.ZipFile(tmp,"w",zipfile.ZIP_DEFLATED)
for it in zin.infolist():
    d=zin.read(it.filename); n=it.filename
    if n.startswith("ppt/theme/") and n.endswith(".xml"):
        s_=d.decode("utf8")
        s_=s_.replace('<a:accent1><a:srgbClr val="C00000"/>','<a:accent1><a:srgbClr val="212121"/>')
        for k,v in M.items():
            if k!="C00000": s_=s_.replace(f'val="{k}"',f'val="{v}"')
        d=s_.encode("utf8")
    elif (n.startswith("ppt/slides/slide") and n.endswith(".xml") and n!=lastname) or (n.startswith("ppt/charts/") and n.endswith(".xml")):
        d=rec2(d.decode("utf8")).encode("utf8") if n.startswith("ppt/slides/") else recolor(rec2(d.decode("utf8"))).encode("utf8")
    zout.writestr(it,d)
zout.close(); zin.close(); shutil.move(tmp,OUT)
print("saved",OUT,len(Presentation(OUT).slides))
