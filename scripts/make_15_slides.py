import re, zipfile, shutil, copy
from pptx import Presentation
from lxml import etree

SRC="Adaptive_SQL_Agent_Final.pptx"
OUT="Adaptive_SQL_Agent_15slides.pptx"
KEEP=[1,2,3,4,5,7,10,14,15,17,18,19,21,22,23]
A="http://schemas.openxmlformats.org/drawingml/2006/main"
P="http://schemas.openxmlformats.org/presentationml/2006/main"

p=Presentation(SRC)
# 1) drop slides
ids=p.slides._sldIdLst
for i,sld in reversed(list(enumerate(list(ids),1))):
    if i not in KEEP:
        p.part.drop_rel(sld.rId); ids.remove(sld)

# 2) contents list on slide 2
rep={"System Architecture and Design":"Decision Flow (Flowchart)","Limitations":"Real Databases and Robustness"}
for s in p.slides[1].shapes:
    if s.has_text_frame:
        for para in s.text_frame.paragraphs:
            for r in para.runs:
                if r.text.strip() in rep: r.text=rep[r.text.strip()]

# 3) hard-coded reds -> navy in slides (charts handled after save)
def recolor(xml):
    xml=re.sub(r'(srgbClr val=")C00000(")',r'\g<1>1F3A5F\2',xml,flags=re.I)
    xml=re.sub(r'(srgbClr val=")7F0000(")',r'\g<1>14284A\2',xml,flags=re.I)
    return xml
for sl in p.slides:
    root=sl._element
    x=etree.tostring(root,encoding="unicode")
    new=recolor(x)
    if new!=x:
        sl._element.getparent() if False else None
        newroot=etree.fromstring(new.encode("utf8"))
        for ch in list(root): root.remove(ch)
        for ch in list(newroot): root.append(ch)

# 4) titles explicitly red (theme accent1 is changed below)
def red_runs(shape):
    for rpr in shape._element.iter("{%s}rPr"%A):
        sf=rpr.find("{%s}solidFill"%A)
        if sf is not None:
            for c in list(sf): sf.remove(c)
            etree.SubElement(sf,"{%s}srgbClr"%A).set("val","C00000")
for i,sl in enumerate(p.slides,1):
    for s in sl.shapes:
        if s.is_placeholder and s.placeholder_format.type is not None and "TITLE" in str(s.placeholder_format.type):
            red_runs(s)
# slide 1: presentation title (red italic) keeps red
for s in p.slides[0].shapes:
    if s.has_text_frame and s.text_frame.text.startswith("Adaptive Self-Learning"):
        red_runs(s)
p.save(OUT)

# 5) theme + charts: accent1 red -> navy, pink tint -> blue tint
tmp=OUT+".tmp"
zin=zipfile.ZipFile(OUT); zout=zipfile.ZipFile(tmp,"w",zipfile.ZIP_DEFLATED)
for it in zin.infolist():
    data=zin.read(it.filename)
    if it.filename.startswith("ppt/theme/theme") and it.filename.endswith(".xml"):
        s=data.decode("utf8")
        s=s.replace('<a:accent1><a:srgbClr val="C00000"/>','<a:accent1><a:srgbClr val="1F3A5F"/>').replace('<a:lt2><a:srgbClr val="FBE9E9"/>','<a:lt2><a:srgbClr val="E8EDF5"/>')
        data=s.encode("utf8")
    elif it.filename.startswith("ppt/charts/chart") and it.filename.endswith(".xml"):
        data=recolor(data.decode("utf8")).encode("utf8")
    zout.writestr(it,data)
zout.close(); zin.close(); shutil.move(tmp,OUT)
print("saved",OUT,len(Presentation(OUT).slides))
