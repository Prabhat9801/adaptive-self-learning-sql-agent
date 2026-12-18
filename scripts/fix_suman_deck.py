import copy, zipfile, re
from pptx import Presentation
from pptx.util import Inches, Pt, Emu
from pptx.enum.text import MSO_ANCHOR
from lxml import etree

SRC="Adaptive_SQL_Agent_Final.pptx"
TPL="Minor_project_ppt_Format.pptx"
p=Presentation(SRC)
def sh(i,name):
    for s in p.slides[i-1].shapes:
        if s.name==name: return s
    raise KeyError((i,name))
def geom(s,l=None,t=None,w=None,h=None):
    if l is not None: s.left=Inches(l)
    if t is not None: s.top=Inches(t)
    if w is not None: s.width=Inches(w)
    if h is not None: s.height=Inches(h)
def settext(s,txt,size=None):
    para=s.text_frame.paragraphs[0]; r=para.runs
    r[0].text=txt
    for x in r[1:]: x._r.getparent().remove(x._r)
    if size: r[0].font.size=Pt(size)

# ---------- slide 1: university name on two balanced lines, a bit lower
n=sh(1,"Text 8"); geom(n,t=0.42,w=5.4,h=0.9); settext(n,"Chhattisgarh Swami Vivekanand Technical University",24)
n.text_frame.vertical_anchor=MSO_ANCHOR.TOP
geom(sh(1,"Text 9"),t=1.36); geom(sh(1,"Text 10"),t=1.64)
geom(sh(1,"Shape 11"),t=2.02)
geom(sh(1,"Text 12"),t=2.12)

# ---------- slide 4: result boxes wide enough for their text
for row,(code,arrow,box,txt) in enumerate((("Shape 18","Shape 20","Shape 21","Text 22"),("Shape 23","Shape 25","Shape 26","Text 27"))):
    geom(sh(4,code),w=1.8)
    c=[s for s in p.slides[3].shapes if s.name==code][0]
    geom(sh(4,arrow),l=7.05)
    geom(sh(4,box),l=7.3,w=2.15)
    t=sh(4,txt); geom(t,l=7.32,w=2.11)
    for para in t.text_frame.paragraphs:
        for r in para.runs: r.font.size=Pt(9.5)
    t.text_frame.word_wrap=True
for nm in ("Text 19","Text 24"):
    geom(sh(4,nm),w=1.7)

# ---------- slide 5: table wording, spacing
tb=[s for s in p.slides[4].shapes if getattr(s,"has_table",False) and s.has_table][0].table
hdr=tb.cell(0,2).text_frame.paragraphs[0].runs[0]; hdr.text="SQL-specific"
for r in range(1,len(tb.rows)):
    c=tb.cell(r,2)
    for run in c.text_frame.paragraphs[0].runs:
        if run.text=="generic": run.text="no"
    c=tb.cell(r,3)
    for run in c.text_frame.paragraphs[0].runs:
        if run.text.strip() in ("\u2013","-","\u2014"): run.text="not reported"
for r in range(len(tb.rows)):
    tb.rows[r].height=Inches(0.29)
    for c in range(len(tb.columns)):
        cell=tb.cell(r,c); cell.margin_top=cell.margin_bottom=Inches(0.03)
        for para in cell.text_frame.paragraphs:
            for run in para.runs: run.font.size=Pt(11.5)
cols=[1.95,2.4,1.3,1.45,2.0]
for i,w in enumerate(cols): tb.columns[i].width=Inches(w)
for nm,dy in (("Shape 2",0.2),("Shape 3",0.2),("Image 0",0.2),("Text 4",0.2)):
    s=[x for x in p.slides[4].shapes if x.name==nm][0]; s.top=s.top+Inches(dy)
for nm in ("Shape 2","Text 4"):
    s=[x for x in p.slides[4].shapes if x.name==nm][0]; s.height=Inches(0.85) if nm!="Shape 2" else Inches(0.85)
for nm,dy in (("Shape 3",0.0),("Image 0",0.0)):
    pass
for nm,tp in (("Shape 3",4.55),("Image 0",4.68)):
    s=[x for x in p.slides[4].shapes if x.name==nm][0]; s.top=Inches(tp)

# ---------- slide 6: legend aligned in 4 equal cells
cell=9.1/4
for k,(sw,tx) in enumerate((("Shape 39","Text 40"),("Shape 41","Text 42"),("Shape 43","Text 44"),("Shape 45","Text 46"))):
    x0=0.45+k*cell
    geom(sh(6,sw),l=x0+0.05,t=3.58,w=0.22,h=0.17)
    t=sh(6,tx); geom(t,l=x0+0.38,t=3.555,w=cell-0.45,h=0.22)
    tf=t.text_frame; tf.vertical_anchor=MSO_ANCHOR.MIDDLE; tf.margin_left=tf.margin_right=tf.margin_top=tf.margin_bottom=0; tf.word_wrap=False

# ---------- slide 8: tighter boxes, text centred, gap above note
H=1.2
row1=[("Shape 4","Text 5","Text 6"),("Shape 8","Text 9","Text 10"),("Shape 12","Text 13","Text 14"),("Shape 16","Text 17","Text 18")]
row2=[("Shape 21","Text 22","Text 23"),("Shape 25","Text 26","Text 27"),("Shape 29","Text 30","Text 31"),("Shape 33","Text 34","Text 35")]
for rows,top in ((row1,1.63),(row2,3.4)):
    for b,ti,de in rows:
        geom(sh(8,b),t=top,h=H); geom(sh(8,ti),t=top+0.06)
        d=sh(8,de); geom(d,t=top+0.36,h=H-0.42)
        d.text_frame.vertical_anchor=MSO_ANCHOR.MIDDLE
for nm in ("Shape 7","Shape 11","Shape 15"): geom(sh(8,nm),t=1.63+H/2)
for nm in ("Shape 24","Shape 28","Shape 32"): geom(sh(8,nm),t=3.4+H/2)
geom(sh(8,"Shape 19"),t=3.02); geom(sh(8,"Text 20"),t=3.02)
geom(sh(8,"Text 36"),t=4.72,h=0.45)

# ---------- slide 22: drop the closing bar (the template thank-you slide follows)
s22=p.slides[21]
rm=[]
for s in s22.shapes:
    if s.has_text_frame and s.text_frame.text.startswith("Thank you"):
        rm.append(s)
        rm+= [x for x in s22.shapes if x is not s and abs(x.left-s.left)<20000 and abs(x.top-s.top)<20000]
seen=set()
for x in rm:
    if id(x._element) in seen or x._element.getparent() is None: continue
    seen.add(id(x._element)); x._element.getparent().remove(x._element)
for s in s22.shapes:
    if s.has_text_frame and s.text_frame.text.startswith("Sources cited"):
        settext(s,"Key sources (numbering follows the thesis and the paper)")

# ---------- slide 23: template thank-you slide, scaled 0.75 (13.33in -> 10in)
tpl=Presentation(TPL)
tsl=tpl.slides[12]
blank=[l for l in p.slide_layouts if len(l.placeholders)==0]
layout=blank[0] if blank else p.slide_layouts[-1]
ns=p.slides.add_slide(layout)
for ph in list(ns.placeholders): ph._element.getparent().remove(ph._element)
K=0.75
import zipfile as _z
_th=_z.ZipFile(TPL).read("ppt/theme/theme1.xml")
_root=etree.fromstring(_th)
THEME={}
for ch in _root.find(".//{%s}clrScheme"%"http://schemas.openxmlformats.org/drawingml/2006/main"):
    name=etree.QName(ch).localname; c=ch[0]
    THEME[name]=c.get("val") if etree.QName(c).localname=="srgbClr" else c.get("lastClr")
THEME.update({"tx1":THEME["dk1"],"bg1":THEME["lt1"],"tx2":THEME["dk2"],"bg2":THEME["lt2"]})
A="http://schemas.openxmlformats.org/drawingml/2006/main"
for el in tsl.shapes._spTree:
    tag=etree.QName(el).localname
    if tag not in ("sp","grpSp","pic","cxnSp"): continue
    nm=el.xpath(".//p:cNvPr/@name")[0]
    if "Placeholder" in nm: continue
    e=copy.deepcopy(el)
    top=e.xpath("./p:spPr/a:xfrm | ./p:grpSpPr/a:xfrm")
    for x in top:
        for off in x.findall(f"{{{A}}}off"): off.set("x",str(int(int(off.get("x"))*K))); off.set("y",str(int(int(off.get("y"))*K)))
        for ext in x.findall(f"{{{A}}}ext"): ext.set("cx",str(int(int(ext.get("cx"))*K))); ext.set("cy",str(int(int(ext.get("cy"))*K)))
    if tag=="sp":
        for rpr in e.iter(f"{{{A}}}rPr",f"{{{A}}}endParaRPr"):
            if rpr.get("sz"): rpr.set("sz",str(int(int(rpr.get("sz"))*K)))
    for sc in list(e.iter("{http://schemas.openxmlformats.org/drawingml/2006/main}schemeClr")):
        v=sc.get("val")
        if v in THEME:
            new=etree.SubElement(sc.getparent(),"{http://schemas.openxmlformats.org/drawingml/2006/main}srgbClr"); new.set("val",THEME[v])
            for ch in list(sc): new.append(ch)
            sc.getparent().replace(sc,new)
    ns.shapes._spTree.append(e)
p.save(SRC)
print("saved",len(p.slides),"slides")
