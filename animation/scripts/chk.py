import bpy,sys,glob,os,numpy as np
S='/private/tmp/claude-501/s/463175837232/scratchpad/work/frames/'; pat=sys.argv[-1]; bad=[]; prev={}
fs=sorted(glob.glob(S+pat+'*.jpg'))
for p in fs:
    im=bpy.data.images.load(p); q=np.empty(im.size[0]*im.size[1]*4,'f4'); im.pixels.foreach_get(q); bpy.data.images.remove(im); g=q.reshape(-1,4)[::37,:3]; m=float(g.mean()); k=os.path.basename(p)[:5]
    th=.02 if k[2:5] in('s15','s16','s17') else .15
    if m<th or (k in prev and abs(m-prev[k])>.08): bad.append((os.path.basename(p),round(m,3)))
    prev[k]=m
print('CHK',len(fs),'files; bad:',len(bad),bad[:12])
if os.environ.get("RM"):
    [os.remove(S+b[0]) for b in bad]
