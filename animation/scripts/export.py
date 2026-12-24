import FreeCAD, re, struct, json, os, time
import xml.etree.ElementTree as ET
S='/private/tmp/claude-501/s/463175837232/scratchpad/'
t=time.time()
gui=ET.parse(S+'fc/GuiDocument.xml').getroot()
col={}
for vp in gui.iter('ViewProvider'):
    n=vp.get('name'); f=None; tr=0
    for p in vp.iter('Property'):
        if p.get('name')=='ShapeAppearance':
            m=p.find('MaterialList'); f=m.get('file') if m is not None else None
        if p.get('name')=='Transparency':
            i=p.find('Integer'); tr=int(i.get('value')) if i is not None else 0
    if f:
        b=open(S+'fc/'+f,'rb').read()
        col[n]=(b[:28].hex(),tr)
doc=FreeCAD.openDocument('/Users/mangu/Sites/mining plants/.claude/worktrees/angry-pasteur-a1ea71/CIP_Au_Cu_Plant.FCStd')
out=open(S+'work/mesh.bin','wb'); idx=[]
par={}
for o in doc.Objects:
    if o.isDerivedFrom('App::DocumentObjectGroup'):
        for c in o.Group: par[c.Name]=o.Label
for o in doc.Objects:
    if not hasattr(o,'Shape') or o.Shape.isNull(): continue
    bb=o.Shape.BoundBox
    g=par.get(o.Name,'')
    far=max(bb.XLength,bb.YLength)>150000
    try: v,f=o.Shape.tessellate(400 if far else 30)
    except Exception as e: print('fail',o.Label,e); continue
    if not f: continue
    off=out.tell()
    out.write(struct.pack('<%df'%(3*len(v)),*[c/1000 for p in v for c in p]))
    out.write(struct.pack('<%di'%(3*len(f)),*[i for q in f for i in q]))
    idx.append(dict(n=o.Name,l=o.Label,g=g,nv=len(v),nf=len(f),off=off,c=col.get(o.Name),bb=[round(q/1000,2) for q in (bb.XMin,bb.YMin,bb.ZMin,bb.XMax,bb.YMax,bb.ZMax)]))
json.dump(idx,open(S+'work/index.json','w'))
print('objs',len(idx),'tris',sum(i['nf'] for i in idx),'s',time.time()-t)
