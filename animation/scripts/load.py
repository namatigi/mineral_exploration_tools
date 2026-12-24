import bpy, json, numpy as np, re, time
S='/private/tmp/claude-501/s/463175837232/scratchpad/work/'
t0=time.time()
bpy.ops.wm.read_factory_settings(use_empty=True)
I=json.load(open(S+'index.json')); raw=np.memmap(S+'mesh.bin',dtype=np.uint8,mode='r')
skip=re.compile(r'^(940|950|960|970)')
drop=re.compile(r'HV conductors|insulator',re.I)
lin=lambda c:tuple((x/12.92 if x<=.04045 else ((x+.055)/1.055)**2.4) for x in c)
mats={}
def mat(c,tr):
    k=(c,tr)
    if k in mats: return mats[k]
    m=bpy.data.materials.new('P_%02x%02x%02x_%d'%(*c,tr)); m.use_nodes=True
    b=m.node_tree.nodes['Principled BSDF']; f=[x/255 for x in c]
    b.inputs['Base Color'].default_value=(*lin(f),1)
    b.inputs['Roughness'].default_value=.5
    sat=max(f)-min(f)
    b.inputs['Metallic'].default_value=.35 if (sat<.08 and .4<max(f)<.9) else 0
    if tr>0:
        b.inputs['Alpha'].default_value=max(.12,1-tr/100); m.surface_render_method='BLENDED'
    m.diffuse_color=(*lin(f),1); mats[k]=m; return m
cols={}; n=0
for i in I:
    g=i['g']
    if not g or skip.match(g) or drop.search(i['l']): continue
    a=i['off']; nb=i['nv']*12
    v=np.frombuffer(raw[a:a+nb].tobytes(),'<f4'); f=np.frombuffer(raw[a+nb:a+nb+i['nf']*12].tobytes(),'<i4')
    me=bpy.data.meshes.new(i['l']); me.vertices.add(i['nv']); me.vertices.foreach_set('co',v)
    me.loops.add(len(f)); me.loops.foreach_set('vertex_index',f)
    me.polygons.add(i['nf']); me.polygons.foreach_set('loop_start',np.arange(0,len(f),3,dtype=np.int32))
    me.polygons.foreach_set('use_smooth',np.ones(i['nf'],dtype=bool)); me.update(calc_edges=True)
    h,tr=i['c']; b=bytes.fromhex(h); me.materials.append(mat((b[11],b[10],b[9]),tr))
    o=bpy.data.objects.new(i['l'],me); k=g[:3]
    if k not in cols:
        cols[k]=bpy.data.collections.new(k); bpy.context.scene.collection.children.link(cols[k])
    cols[k].objects.link(o); n+=i['nf']
bpy.ops.wm.save_as_mainfile(filepath=S+'plant.blend',compress=False)
print('LOADED',n,'tris',list(cols),round(time.time()-t0),'s')
