import bpy, sys, os, math, random, re, time
from mathutils import Vector as V, Euler, Matrix, noise
S='/private/tmp/claude-501/s/463175837232/scratchpad/work/'
A=sys.argv[sys.argv.index('--')+1:]
SHOT=A[0]; MODE=A[1]; W,H=int(A[2]),int(A[3]); FPS=24
T0=time.time()
random.seed(7); R=random.uniform
sc=bpy.context.scene; COL=bpy.data.collections.new('ANIM'); sc.collection.children.link(COL)
UPD=[]          # functions f(t) called every frame, t in seconds
sm=lambda x:(lambda x:x*x*(3-2*x))(min(1,max(0,x)))
mix=lambda a,b,u:a+(b-a)*u
# ---------- materials
def M(name,col,rough=.5,metal=0,emit=0,alpha=1,noise_=None,emcol=None):
    m=bpy.data.materials.new(name); m.use_nodes=True; nt=m.node_tree; b=nt.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value=(*col,1); b.inputs['Roughness'].default_value=rough; b.inputs['Metallic'].default_value=metal
    if emit: b.inputs['Emission Color'].default_value=(*(emcol or col),1); b.inputs['Emission Strength'].default_value=emit
    if alpha<1: b.inputs['Alpha'].default_value=alpha; m.surface_render_method='BLENDED'
    if noise_:
        sc_,cols,bump=noise_
        tc=nt.nodes.new('ShaderNodeTexCoord'); n=nt.nodes.new('ShaderNodeTexNoise'); n.inputs['Scale'].default_value=sc_; n.inputs['Detail'].default_value=6
        oi=nt.nodes.new('ShaderNodeObjectInfo'); ad=nt.nodes.new('ShaderNodeVectorMath'); ad.operation='ADD'
        mu=nt.nodes.new('ShaderNodeMath'); mu.operation='MULTIPLY'; mu.inputs[1].default_value=37
        nt.links.new(oi.outputs['Random'],mu.inputs[0]); nt.links.new(tc.outputs['Object'],ad.inputs[0]); nt.links.new(mu.outputs[0],ad.inputs[1]); nt.links.new(ad.outputs[0],n.inputs['Vector'])
        r=nt.nodes.new('ShaderNodeValToRGB'); e=r.color_ramp.elements
        while len(e)<len(cols): e.new(.5)
        for q,(p,c) in zip(e,cols): q.position=p; q.color=(*c,1)
        nt.links.new(n.outputs['Fac'],r.inputs['Fac']); nt.links.new(r.outputs['Color'],b.inputs['Base Color'])
        bp=nt.nodes.new('ShaderNodeBump'); bp.inputs['Strength'].default_value=bump; bp.inputs['Distance'].default_value=.05
        nt.links.new(n.outputs['Fac'],bp.inputs['Height']); nt.links.new(bp.outputs['Normal'],b.inputs['Normal'])
    return m
rock=M('rock',(.2,.16,.12),.85,noise_=(3,[(.3,(.07,.055,.045)),(.5,(.22,.17,.13)),(.62,(.30,.24,.18)),(.70,(.05,.30,.22))],.6))
gold=M('gold',(1.0,.62,.12),.22,1); goldglow=M('goldglow',(1,.45,.02),.35,.3,.22)
copper=M('copper',(.93,.42,.24),.28,1); steelball=M('ball',(.45,.46,.48),.25,1)
slurry=M('slurry',(.19,.14,.10),.35); froth=M('froth',(.42,.36,.22),.25,.55)
bluecu=M('bluecu',(.01,.33,.42),.2,0,.35); blueflow=M('blueflow',(.02,.55,.65),.25,0,.9)
carbon=M('carbon',(.012,.012,.013),.6); goldsol=M('goldsol',(.95,.48,.03),.25,.1,.12)
molten=M('molten',(.02,.004,0),.6,0,1.3,emcol=(1,.13,.0)); liqb=M('liqb',(.24,.16,.09),.3,0,0,.42); wood=M('wood',(.35,.22,.11),.8); dark=M('dark',(.02,.02,.022),.45)
castiron=M('iron',(.06,.06,.065),.55,.6)
XR=M('xray',(.45,.68,.9),.2,0,0,.09)
# ---------- meshes
def icos(name,sub,amp,mat,sq=(1,1,1)):
    import bmesh
    bm=bmesh.new(); bmesh.ops.create_icosphere(bm,subdivisions=sub,radius=.5); off=V((R(0,99),R(0,99),R(0,99)))
    for v in bm.verts:
        d=1+amp*(noise.noise(v.co*2.6+off)*1.1+.5*noise.noise(v.co*6+off)); v.co=V((v.co.x*sq[0],v.co.y*sq[1],v.co.z*sq[2]))*d
    me=bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); me.materials.append(mat)
    if amp<.05: me.polygons.foreach_set('use_smooth',[True]*len(me.polygons))
    return me
ROCKS=[icos('r%d'%i,3,.55,rock,(R(.8,1.2),R(.7,1.1),R(.7,1))) for i in range(5)]
def ball(mat,sub=2): return icos('b'+mat.name,sub,0,mat)
def obj(me,p=(0,0,0),s=1,r=(0,0,0)):
    o=bpy.data.objects.new(me.name,me); COL.objects.link(o); o.location=p; o.scale=(s,s,s) if not hasattr(s,'__len__') else s; o.rotation_euler=r; return o
def boxm(name,x,y,z,mat,bev=0,top=1.0):
    import bmesh
    bm=bmesh.new(); bmesh.ops.create_cube(bm,size=1)
    for v in bm.verts:
        k=top if v.co.z>0 else 1; kx=1-(1-top)*y/x if v.co.z>0 else 1
        v.co=V((v.co.x*x*kx,v.co.y*y*k,(v.co.z+.5)*z))
    if bev: bmesh.ops.bevel(bm,geom=bm.edges[:]+bm.verts[:],offset=bev,segments=3,profile=.6,affect='EDGES')
    me=bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); me.materials.append(mat)
    me.polygons.foreach_set('use_smooth',[bev>0]*len(me.polygons)); 
    return me
# ---------- particles on a path
def flow(pts,n,size,meshes,speed,jit=(0,0,0),t0=0,t1=None,grow=.03,spin=3,loop=True,warm=True):
    P=[V(p) for p in pts]; L=[0]
    for a,b in zip(P,P[1:]): L.append(L[-1]+(b-a).length)
    T=L[-1]
    def at(d):
        for k in range(len(P)-1):
            if d<=L[k+1]: return P[k].lerp(P[k+1],(d-L[k])/max(1e-6,L[k+1]-L[k]))
        return P[-1]
    for i in range(n):
        o=obj(random.choice(meshes)); s=R(*size); j=V([R(-a,a) for a in jit]); ph=(i+R(0,.8))/n; e0=V((R(0,6),R(0,6),R(0,6))); ax=V((R(-1,1),R(-1,1),R(-1,1)))*spin
        def f(t,o=o,s=s,j=j,ph=ph,e0=e0,ax=ax):
            x=ph+(t-t0)*speed/T if warm else (t-t0)*speed/T-ph
            u=x%1 if x>=0 else -1
            if u<0: o.scale=(0,0,0); return
            o.location=at(u*T)+j; o.rotation_euler=e0+ax*t
            k=s*min(1,u/grow,(1-u)/grow); o.scale=(k,k,k)
        UPD.append(f)
def swirl(c,rad,z0,z1,n,size,meshes,om=.7,rise=.15,rmin=.25):
    for i in range(n):
        o=obj(random.choice(meshes)); r=rad*math.sqrt(R(rmin**2,.93)); a=R(0,6.283); s=R(*size); z=R(0,1); w=om*R(.7,1.3)*(1.3-.5*r/rad)
        def f(t,o=o,r=r,a=a,s=s,z=z,w=w):
            q=(z+t*rise)%1; k=s*min(1,q*12,(1-q)*12); o.location=(c[0]+r*math.cos(a+w*t),c[1]+r*math.sin(a+w*t),mix(z0,z1,q)); o.scale=(k,k,k); o.rotation_euler=(a+t,t*1.3,a)
        UPD.append(f)
def liquid(c,rad,z0,z1,mat):
    import bmesh
    bm=bmesh.new(); bmesh.ops.create_cone(bm,cap_ends=True,segments=64,radius1=rad,radius2=rad,depth=z1-z0); me=bpy.data.meshes.new('liq'); bm.to_mesh(me); bm.free(); me.materials.append(mat); return obj(me,(c[0],c[1],(z0+z1)/2))
def tumble(xa,xb,cy,cz,rad,n,items,dirn=1,rate=.55):
    for i in range(n):
        me,(s0,s1)=random.choice(items); o=obj(me); s=R(s0,s1); r=rad*math.sqrt(R(.35,.97))-s/2; x=R(xa,xb); ph=R(0,1); w=rate*R(.85,1.15)
        def f(t,o=o,s=s,r=r,x=x,ph=ph,w=w):
            u=(ph+t*w)%1; a0,a1=math.radians(-115),math.radians(38)
            if u<.6: a=mix(a0,a1,u/.6); y,z=r*math.cos(a),r*math.sin(a)
            else:
                q=(u-.6)/.4; ya,za=r*math.cos(a1),r*math.sin(a1); yb,zb=r*math.cos(a0),r*math.sin(a0)
                y=mix(ya,yb,q); z=mix(za,zb,q*q)+.35*r*4*q*(1-q)*.5
            o.location=(x,cy+dirn*y,cz+z); o.scale=(s,s,s); o.rotation_euler=(t*5+ph*6,ph*9,t*2)
        UPD.append(f)
def tube(pts,r,mat):
    cu=bpy.data.curves.new('tube','CURVE'); cu.dimensions='3D'; cu.bevel_depth=r; cu.bevel_resolution=4; sp=cu.splines.new('POLY'); sp.points.add(len(pts)-1)
    for q,p in zip(sp.points,pts): q.co=(*p,1)
    cu.materials.append(mat); o=bpy.data.objects.new('tube',cu); COL.objects.link(o); return o
# ---------- plant visibility
def show(*g):
    for c in sc.collection.children:
        if c.name!='ANIM': c.hide_render=not(g==('*',) or c.name in g); c.hide_viewport=c.hide_render
def each(pat,fn):
    n=0; rx=re.compile(pat,re.I)
    for o in bpy.data.objects:
        if o.name not in COL.objects and rx.search(o.name): fn(o); n+=1
    if not n: print('NO MATCH',pat)
def hide(p): each(p,lambda o:setattr(o,'hide_render',True))
def paint(p,m): each(p,lambda o:(o.data.materials.clear(),o.data.materials.append(m)))
def xray(p): paint(p,XR); each(p,lambda o:setattr(o,'visible_shadow',False))
def lerpmat(m,c0,c1,ta,tb,metal=(1,1)):
    b=m.node_tree.nodes['Principled BSDF']
    def f(t):
        u=sm((t-ta)/(tb-ta)); b.inputs['Base Color'].default_value=(*[mix(p,q,u) for p,q in zip(c0,c1)],1); b.inputs['Metallic'].default_value=mix(*metal,u)
    UPD.append(f)
# ---------- camera / light
cam=bpy.data.objects.new('cam',bpy.data.cameras.new('cam')); sc.collection.objects.link(cam); sc.camera=cam; cam.data.clip_end=3000; cam.data.clip_start=.02
def camera(*keys,lens=35,dof=None):
    cam.data.lens=lens
    if dof: cam.data.dof.use_dof=True; cam.data.dof.aperture_fstop=dof
    def f(t):
        a=keys[0]; b=keys[-1]
        for p,q in zip(keys,keys[1:]):
            if p[0]<=t<=q[0]: a,b=p,q; break
        u=min(1,max(0,(t-a[0])/max(1e-6,b[0]-a[0]))); u=sm(u) if len(keys)>2 else mix(u,sm(u),.5)
        pos=V(a[1]).lerp(V(b[1]),u); tg=V(a[2]).lerp(V(b[2]),u); cam.location=pos; cam.rotation_euler=(tg-pos).to_track_quat('-Z','Y').to_euler(); cam.data.dof.focus_distance=(tg-pos).length
    UPD.append(f)
w=bpy.data.worlds.new('w'); sc.world=w; w.use_nodes=True; nt=w.node_tree; bg=nt.nodes['Background']
def world(hor,top,st):
    tc=nt.nodes.new('ShaderNodeTexCoord'); sx=nt.nodes.new('ShaderNodeSeparateXYZ'); r=nt.nodes.new('ShaderNodeValToRGB'); r.color_ramp.elements[0].position=0; r.color_ramp.elements[0].color=(*hor,1); r.color_ramp.elements[1].position=.45; r.color_ramp.elements[1].color=(*top,1)
    nt.links.new(tc.outputs['Generated'],sx.inputs[0]); nt.links.new(sx.outputs['Z'],r.inputs['Fac']); nt.links.new(r.outputs['Color'],bg.inputs['Color']); bg.inputs['Strength'].default_value=st
sund=bpy.data.lights.new('sun','SUN'); sun=bpy.data.objects.new('sun',sund); sc.collection.objects.link(sun); sund.angle=.02
def light(e=3.2,rot=(50,0,-35),col=(1,.93,.82)): sund.energy=e; sun.rotation_euler=[math.radians(a) for a in rot]; sund.color=col
def day(): world((.80,.80,.76),(.20,.40,.72),.5); light(3.6)
def area(p,tg,e,size,col=(1,1,1)):
    l=bpy.data.lights.new('a','AREA'); l.energy=e; l.size=size; l.color=col; o=bpy.data.objects.new('a',l); sc.collection.objects.link(o); o.location=p; o.rotation_euler=(V(tg)-V(p)).to_track_quat('-Z','Y').to_euler(); return l
def drop_in(me,p,t,h=.5,r=(0,0,0),d=.35):
    o=obj(me,p,1,r)
    def f(x):
        u=(x-t)/d; o.hide_render=u<=0
        u=min(1,max(0,u)); o.location=(p[0],p[1],p[2]+h*(1-u*u))
    UPD.append(f); return o
def bars(me,org,nx,ny,nz,dx,dy,dz,t0,gap,h=.4):
    k=0
    for z in range(nz):
        for y in range(ny-z):
            for x in range(nx): drop_in(me,(org[0]+(x-(nx-1)/2)*dx,org[1]+(y-(ny-z-1)/2)*dy,org[2]+z*dz),t0+k*gap,h,(0,0,R(-.02,.02))); k+=1
CUBAR=boxm('cubar',.62,.16,.11,copper,.012,.78); AUBAR=boxm('aubar',.25,.08,.05,gold,.006,.78)
# ================= SHOTS =================
D={}
def s01():
    show('*'); day(); camera((0,(120,-190,105),(0,20,0)),(6,(30,-185,80),(-15,20,0)),lens=38)
def s02():
    show('000','100','150'); hide('Crusher building roof|hoist|rock breaker|structural steel'); day()
    flow([(-97,157.5,15.6),(-97,151.2,12.6),(-97,149,11.4),(-97,146.6,8.0)],85,(.35,1.05),ROCKS,5.2,(1.9,.7,.35),spin=2.2)
    for i in range(110): obj(random.choice(ROCKS),(R(-99.4,-94.6),R(143.7,148.2),R(7.6,8.4)),R(.4,1.1),(R(0,6),R(0,6),R(0,6)))
    camera((0,(-84,132,19),(-97,150,11.5)),(5.5,(-88,135,15),(-97,148,10)),lens=33)
def s03():
    show('000','100','150'); hide('Crusher building roof|hoist|Dust collector|dust ext|grizzly undersize|flywheels|springs'); xray('100-CR-001 Primary|100-CR-001 discharge|100-FE-001 Vib')
    hide('handrail|structural steel|100 - concrete|100 - grating'); day()
    flow([(-97,145.5,6.5),(-97,140.3,6.2),(-97,138.7,5.2),(-97,138.2,3.6)],42,(.45,.85),ROCKS,1.7,(.5,.15,.12),spin=1)
    flow([(-97,138.2,3.6),(-97,138,1.7),(-97,132,2.45),(-97,123.4,3.8)],230,(.10,.26),ROCKS,2.4,(.36,.2,.08),spin=1)
    camera((0,(-109,129,7.5),(-97,138.5,4)),(5.5,(-106,131,5.5),(-97,136.5,3.6)),lens=35)
def s04():
    show('000','100','150','160'); hide('Grinding mill building|handrail|EOT crane|structural steel - x'); day()
    flow([(-97,121.7,2.5),(-97,82,13.15)],260,(.18,.42),ROCKS,4,(.33,.1,.06),spin=.3)
    flow([(-97,81.9,13.1),(-97,81.3,12.6),(-97,81,10.6)],26,(.2,.4),ROCKS,5,(.35,.2,.1))
    for k in range(10):
        a=k*.628+.3; flow([(-97,81,10.5),(-97+13*math.cos(a),81+13*math.sin(a),.5)],16,(.2,.45),ROCKS,3.2,(.5,.5,.12),spin=5)
    camera((0,(-72,122,15),(-97,106,6)),(6,(-70,84,19),(-98,84,6)),lens=35)
MILLS=[(81,5,'160-ML-001 (SAG mill|discharge trommel)')]
def spin_x(pat,cy,cz,w):
    def g(o):
        me=o.data; me.transform(Matrix.Translation((0,-cy,-cz))); o.location=(0,cy,cz); UPD.append(lambda t:setattr(o,'rotation_euler',(w*t,0,0)))
    each(pat,g)
def s05():
    show('000','150','160'); hide('Grinding mill building|crane|handrail|structural steel'); xray('160-ML-001 (SAG mill|discharge)|feed chute'); day(); spin_x('160-ML-001 (SAG mill|discharge)',81,5,1.1)
    B=ball(steelball); tumble(-48,-41.2,81,5,2.85,420,[(m,(.25,.6)) for m in ROCKS]+[(B,(.24,.3))]*3,-1,.5)
    flow([(-62,81,7.2),(-51.6,81,9.5),(-50.2,81,7),(-48.2,81,5)],60,(.2,.5),ROCKS,3,(.3,.3,.08),spin=1)
    camera((0,(-30,68,11.5),(-44.5,80.5,5)),(5.5,(-35,66.5,8.5),(-45,80.5,4.8)),lens=35)
def s06():
    show('000','160'); hide('Grinding mill building|crane|handrail|structural steel|grating|160-ML-002 (girth|gearbox|mill motor)'); xray('160-ML-002 (Ball|discharge)|160-CY-001'); day(); spin_x('160-ML-002 (Ball|discharge)',71,4,1.3)
    B=ball(steelball); F=ball(slurry,1); tumble(-48.3,-39.4,71,4,2.05,420,[(B,(.2,.3)),(F,(.14,.26))],1,.6)
    pipe=[(-33.5,74.5,1.2),(-33.5,72,1.2),(-33.5,72,15.5),(-53.25,72,15.8)]
    flow(pipe,240,(.22,.36),[F],6,(.12,.12,.12))
    for k in range(6):
        a=k*math.pi/3; cx,cy=-53.25+.9*math.cos(a),72+.9*math.sin(a); H_=[]
        for q in range(34): u=q/33; H_.append((cx+(.27-.2*u)*math.cos(q*1.1),cy+(.27-.2*u)*math.sin(q*1.1),15-2.7*u))
        flow(H_,26,(.09,.15),[F],3.5)
    flow([(-53.25,72,12),(-50.5,71.4,9),(-49.3,71,6),(-48.4,71,4.5)],110,(.18,.3),[F],4,(.12,.12,.1))
    flow([(-53.25,70.5,15.6),(-53.25,64,15.4),(-53.25,58,13)],80,(.18,.28),[F],4,(.12,.12,.1))
    camera((0,(-34,57,8),(-44,71,4.5)),(2.6,(-37,57,10),(-45.5,71,6)),(5.5,(-43,59,16.5),(-51.5,71.5,12.5)),lens=35)
def s07():
    show('000','200'); hide('handrail|structural steel'); xray(r'200-FC-00[1-4] (Rougher)'); day(); hide('00[1-4] froth')
    BB=ball(froth,2); BA=[ball(M('bub',(.75,.85,.9),.1,0,0,.5),1),ball(froth,1)]; F=ball(slurry,1)
    paint('concentrate collection launder',M('laun',(.35,.38,.42),.4,.5))
    for k,(x,z) in enumerate([(-37,5.2),(-32.5,5.0),(-28,4.75),(-23.5,4.5)]):
        me=boxm('fr',.1,.1,.1,froth); o=obj(me); 
        swirl((x,42),1.8,z-2.8,z-.05,150,(.06,.15),BA,.9,.4,.05); swirl((x,42),1.8,z-2.9,z-.5,70,(.05,.1),[F],1.2,.2,.05)
        for i in range(330):
            r=1.85*math.sqrt(R(0,1)); a=R(0,6.28); s=R(.16,.36); ph=R(0,1); b=obj(BB)
            def f(t,b=b,r=r,a=a,s=s,ph=ph,x=x,z=z):
                q=(ph+t*.35)%1; k_=s*math.sin(math.pi*q)**.5; rr=min(1.95,r+q*.4); b.location=(x+rr*math.cos(a+.25*t),42+rr*math.sin(a+.25*t),z+.02+.05*math.sin(5*t+a*3)); b.scale=(k_,k_,k_*.8)
            UPD.append(f)
        flow([(x,43.7,z+.05),(x,44.35,z),(x,44.65,z-1.2),(x,44.7,1.9)],60,(.13,.26),[BB],1.3,(.8,.06,.05))
    flow([(-21,44.7,2.15),(-41,44.7,1.95)],200,(.14,.28),[BB],2,(0,.18,.04))
    camera((0,(-27,51.5,9),(-32,42.5,4)),(5.5,(-36,49.5,7.6),(-34.5,42.8,4.2)),lens=30)
def s08():
    show('000','250','260'); hide('handrail|structural steel|Foam|settler cover|EW tankhouse|grating|inter-tank'); day(); xray('250-TK-00[123] Acid')
    paint('250-TK-00. slurry level|clarified solution',bluecu); paint('260-MS-00. aqueous',bluecu); paint('260-MS-00. organic',M('org',(.75,.36,.05),.25))
    paint('25.-.. ?slab',XR) if 0 else None
    F=ball(blueflow,2)
    for x,z in((-72,10.4),(-61,10.1),(-50,9.8)): swirl((x,19),4.2,1.4,z,130,(.16,.34),[F,ball(slurry,1)],.8,.12)
    flow([(-72,19,10.7),(-61,19,10.4),(-50,19,10.1),(-50,13,9.5),(-53,4,6.2)],90,(.3,.45),[F],5,(.2,.2,.1))
    flow([(-53,-4,6),(-60,-10,8),(-77,-24,8),(-77,-29,6)],80,(.3,.45),[F],5,(.2,.2,.1))
    flow([(-77,-33,3),(-81,-37,3),(-80,-39.5,2.6),(-60,-39.5,2.1),(-57,-46,3),(-55.5,-53,5.4),(-47,-49,3)],130,(.28,.42),[F],5,(.3,.3,.08))
    camera((0,(-88,46,24),(-61,16,4)),(3,(-98,8,24),(-66,-6,2)),(6.5,(-92,-62,20),(-66,-40,2)),lens=32)
def s09():
    show('000','260'); hide('handrail|EW tankhouse - (walls|roof)|structural steel|crane|Foam|concrete foundations'); day()
    cm=M('cath',(.6,.6,.62),.32,1); lerpmat(cm,(.5,.5,.53),(.93,.40,.22),0,3.2); paint('cathodes plating',cm)
    pl=boxm('plate',.035,1.0,1.05,cm,.008); hang=boxm('hang',.05,1.3,.05,steelball); E_=bpy.data.objects.new('pack',None); COL.objects.link(E_)
    for i in range(14):
        for me,z in((pl,0),(hang,1.05)): o=obj(me,((i-6.5)*.16,0,z)); o.parent=E_
    o=obj(boxm('beam',2.7,.25,.25,M('yel',(.9,.55,.03),.4)),(0,0,1.25)); o.parent=E_
    for sx in(-1,1): 
        c=tube([(sx*1.0,0,1.4),(sx*.2,0,9)],.02,dark); c.parent=E_
    def f(t): u=sm((t-2.9)/2.1); E_.location=(-30.5+3.2*sm((t-4.4)/1.4),-46.4,1.55+2.6*u)
    UPD.append(f)
    camera((0,(-20,-60.5,8.5),(-35,-48.5,1.8)),(6,(-22.5,-54.5,5.4),(-30,-47,3)),lens=32)
def s10():
    show('000','260'); hide('handrail|structural steel|EW tankhouse|crane|Foam'); day(); light(3.4,(48,0,25))
    paint('copper cathode bundles',copper); obj(boxm('pal',2.3,1.3,.14,wood),(-19.3,-55.4,.0))
    bars(CUBAR,(-19.3,-55.4,.14),3,5,4,.68,.2,.112,.3,.075,.6); area((-16,-58,4),(-19,-55,0),160,2)
    camera((0,(-15.6,-59.4,2.4),(-19.3,-54.6,.5)),(5,(-17.2,-58.6,1.3),(-19.3,-55.2,.42)),lens=36)
def s11():
    show('000','300','200'); hide('handrail|structural steel|grating|baffles'); hide('300-TK-00[12] Leach tank'); day()
    hide('300-TK-00. slurry level')
    F=ball(slurry,1); G=ball(goldglow,1)
    for x,z in((0,14.2),(17,13.8)):
        liquid((x,14),6.3,1.4,z,liqb); swirl((x,14),6.2,1.5,z,420,(.18,.42),[F],.8,.06); swirl((x,14),6.2,1.5,z,130,(.10,.17),[G],.8,.09)
    flow([(-29,14,6.4),(-29,14,9),(-14,17,17.4),(-7,17,15.5),(-4,16,14.6)],90,(.25,.42),[F],5,(.2,.2,.1))
    flow([(5.5,14,14.2),(11,14,13.9)],26,(.25,.4),[F],3,(.1,.4,.08))
    camera((0,(-14,40,21),(6,14,7.5)),(5,(14,40,16),(8.5,14,7)),lens=33)
def s12():
    show('000','310'); hide('handrail|structural steel|grating|carbon transfer|baffles|slurry level'); hide('310-TK-00[123]|310-SC-00[123]'); hide('310-TK-00[456] CIP'); day()
    C_=icos('carb',1,.2,carbon); Cg=icos('carbg',1,.2,goldglow); F=ball(slurry,1); G=ball(goldglow,1)
    for (x,z,k) in((10,7.3,.12),(20,7.5,.35),(30,7.8,.7)):
        n=300; liquid((x,-11),3.4,1.1,z,liqb); swirl((x,-11),3.3,1.2,z,int(n*(1-k)),(.16,.26),[C_],.9,.07); swirl((x,-11),3.3,1.2,z,int(n*k),(.17,.27),[Cg],.9,.07); swirl((x,-11),3.3,1.2,z,120,(.12,.2),[F],1,.07)
    flow([(12,-11,8),(15,-11,9.4),(18,-11,8.2)],26,(.18,.26),[C_,C_,Cg],2.5,(.1,.2,.1)); flow([(22,-11,8.2),(25,-11,9.4),(28,-11,8.5)],26,(.18,.26),[C_,Cg],2.5,(.1,.2,.1))
    camera((0,(6,-29,11),(18,-11,4.4)),(5.5,(24,-27.5,9),(23,-11,4.6)),lens=34)
def s13():
    show('000','400','420'); hide('handrail|structural steel|grating|Gold room \\(secure'); xray('400-CO-00|400-TK-002'); hide('400-SC-001|410-SC'); day()
    Cg=icos('carbg',1,.2,goldglow); C_=icos('carb',1,.2,carbon); G=ball(goldsol,2)
    n=[]
    for i in range(520):
        a=R(0,6.28); r=.55*math.sqrt(R(0,1)); z=R(3.4,12.6); p=(53.5+r*math.cos(a),-5+r*math.sin(a),z); s=R(.13,.2); g=obj(Cg,p,s); c=obj(C_,p,s*1.02)
        def f(t,g=g,c=c,z=z): u=t>(z-3.4)/9.2*4.2+.5; g.hide_render=u; c.hide_render=not u
        UPD.append(f)
    flow([(53.5,-5,2.6),(53.5,-5,13.2),(56,-6,13.6),(62,-9.5,10),(67,-12,6.6)],210,(.12,.24),[G],4,(.25,.25,.05))
    swirl((67,-12),1.6,.6,5.6,120,(.15,.28),[G],.6,.1)
    camera((0,(57,-29,13),(56,-6,8.8)),(5.5,(66,-27,12),(60,-7,7.4)),lens=33)
def s14():
    show('000','420'); hide('handrail|structural steel|Gold room \\(secure'); xray('420-EW-00[12] Electrowinning'); day(); light(2.6)
    gm=M('gcath',(.5,.5,.52),.35,1); lerpmat(gm,(.5,.5,.53),(1,.62,.12),.3,4.2); paint('420-EW-00[12] cathodes',gm)
    G=ball(goldsol,2)
    for y in(-2.5,2.5): flow([(67.0,y,.9),(70,y,1.1)],130,(.05,.11),[G],.8,(0,.55,.45))
    camera((0,(73.2,-7.2,4.6),(68.5,-2.2,1.4)),(5,(70.8,-6,3.3),(68.4,-2.4,1.6)),lens=35)
def s15():
    show('000','420'); hide('handrail|structural steel|Gold room \\(secure|420-EW-003|RC-003|420-FN-001|420 dore|fume hood|OV-001|sludge'); world((.05,.05,.07),(.015,.02,.04),.6); light(.35,(55,0,30),(.7,.8,1))
    fx,fy=74.5,2.5
    obj(boxm('pit',2.2,2.0,.5,castiron,.03),(fx+.3,fy,0)); 
    # tilting crucible: lathe
    import bmesh
    bm=bmesh.new(); prof=[(0,-.6),(.42,-.6),(.52,-.45),(.55,.55),(.43,.55),(.40,-.35),(0,-.42)]
    vs=[bm.verts.new((r,0,z)) for r,z in prof]; es=[bm.edges.new(q) for q in zip(vs,vs[1:])]
    bmesh.ops.spin(bm,geom=vs+es,cent=(0,0,0),axis=(0,0,1),angle=6.28318,steps=48); bmesh.ops.remove_doubles(bm,verts=bm.verts,dist=.001)
    me=bpy.data.meshes.new('cruc'); bm.to_mesh(me); bm.free(); me.materials.append(M('cruc',(.28,.12,.07),.7,0,.25,emcol=(1,.2,.03))); me.polygons.foreach_set('use_smooth',[True]*len(me.polygons))
    c=obj(me); lp=(fx,fy-.45,1.75)     # pour lip stays put
    piv=V((0,-.55,.55))
    def tilt(t): return math.radians(82)*sm(t/1.3) if t<4.4 else math.radians(82)*(1-.5*sm((t-4.4)/1))
    surf=liquid((0,0),.40,-.01,.01,molten)
    def f(t):
        a=tilt(t); M_=Matrix.Rotation(a,4,'X'); c.rotation_euler=(a,0,0); c.location=V(lp)-M_@piv
        surf.rotation_euler=(a,0,0); surf.location=c.location+M_@V((0,-.03,.38-.35*sm((t-1)/4)))
    UPD.append(f)
    # moulds on a moving table
    mould=boxm('mould',.42,.2,.12,castiron,.01,.9); fill=boxm('fill',.32,.12,.02,molten); X=[(-.9+.5*i) for i in range(5)]
    TB=bpy.data.objects.new('tb',None); COL.objects.link(TB); o=obj(boxm('tab',2.9,.5,.08,steelball,.01),(0.1,0,-.08)); o.parent=TB
    for i,x in enumerate(X):
        o=obj(mould,(x,0,0)); o.parent=TB; q=obj(fill,(x,0,.09)); q.parent=TB
        def g(t,q=q,i=i): u=sm((t-1.35-i*.62)/.5); q.scale=(max(.001,.4+.6*u),max(.001,.4+.6*u),1); q.location.z=.06+.05*u; q.hide_render=u<=0
        UPD.append(g)
    def tb(t):
        k=min(4,max(0,(t-1.35)/.62)); i=int(k); fr=k-i; p=i+sm((fr-.78)/.22); TB.location=(lp[0]-(X[0]+p*.5),lp[1]-.12,.78)
    UPD.append(tb)
    st=[obj(ball(molten,2)) for _ in range(46)]
    for i,o in enumerate(st):
        def g(t,o=o,i=i):
            u=((i+R(0,.0))/46+t*2.3)%1; on=1.05<t-u*.35<4.4; o.hide_render=not on; s=.075*(1-.35*u); o.location=(lp[0]+.006*math.sin(40*t+i),lp[1]-.12*u**.5,lp[2]-.86*u); o.scale=(s,s,s*2.3)
        UPD.append(g)
    spk=ball(molten,1)
    for i in range(46):
        o=obj(spk); ph=R(0,1); a=R(0,6.28); v=R(.3,1); z=R(.8,1.9)
        def g(t,o=o,ph=ph,a=a,v=v,z=z): u=(ph+t*1.7)%1; o.hide_render=not(1.4<t<4.4); o.location=(lp[0]+v*u*math.cos(a)*.6,lp[1]-.12+v*u*math.sin(a)*.6,.9+z*u-1.9*u*u); s=.013*(1-u); o.scale=(s,s,s)
        UPD.append(g)
    pl=bpy.data.lights.new('p','POINT'); pl.color=(1,.38,.08); pl.shadow_soft_size=.2; po=bpy.data.objects.new('p',pl); sc.collection.objects.link(po); po.location=(lp[0]+.1,lp[1]-.7,1.5)
    UPD.append(lambda t:setattr(pl,'energy',25+95*sm((t-.9)/.4)*(1-sm((t-4.3)/.5))+6*math.sin(31*t)))
    area((78,-3,4.5),(74.5,2,1),130,2,(.6,.75,1)); area((71.5,-1.5,3.5),(74.5,2,1),70,1.5,(1,.8,.6))
    camera((0,(76.9,-1.3,2.35),(74.5,2.1,1.35)),(5.5,(76.2,-1.0,2.0),(74.45,2.0,1.3)),lens=33)
def studio(z):
    show(); world((.03,.03,.035),(1.0,.95,.88),.9); light(.0)
    obj(boxm('fl',60,60,.1,M('floor',(.018,.02,.026),.65)),(0,0,z-.1))
    area((-3,-3,z+4),(0,0,z),150,2.5,(1,.92,.8)); area((4,-1,z+3),(0,0,z),90,2,(.8,.88,1)); area((0,4,z+3.5),(0,0,z+.2),110,3)
def s16():
    studio(0); bars(AUBAR,(0,0,0),3,5,5,.28,.1,.051,.25,.055,.4)
    camera((0,(.95,-1.25,.62),(0,0,.1)),(5,(-.35,-1.1,.36),(0,0,.11)),lens=42,dof=8)
def s17():
    studio(0)
    pile=[]
    for i in range(70):
        r=.62*math.sqrt(R(0,1)); a=R(0,6.28); h=max(0,.42*(1-r/.66)); pile.append(obj(random.choice(ROCKS),(-1.3+r*math.cos(a),r*math.sin(a)*.8,.08+R(0,h)),R(.16,.32),(R(0,6),R(0,6),R(0,6))))
    bars(CUBAR,(0.08,0,0),1,4,4,.66,.19,.112,-9,0); AU2=boxm('au2',.40,.13,.08,gold,.009,.78); bars(AU2,(1.12,0,0),2,5,5,.44,.16,.081,-9,0)
    camera((0,(-1.5,-2.2,.75),(-1.45,0,.15)),(2.6,(.2,-2.4,.8),(.2,0,.2)),(4.6,(1.0,-1.9,.6),(1.05,0,.16)),(7,(-.2,-4.2,1.25),(-.2,0,.25)),lens=36)
DUR=dict(s01=6,s02=5.5,s03=5.5,s04=6,s05=5.5,s06=5.5,s07=5.5,s08=6.5,s09=6,s10=5,s11=5,s12=5.5,s13=5.5,s14=5,s15=5.5,s16=5,s17=7.5)
globals()[SHOT]()
# ---------- render
r=sc.render; r.engine='BLENDER_EEVEE_NEXT'; r.resolution_x,r.resolution_y=W,H; r.resolution_percentage=100; r.fps=FPS
e=sc.eevee; e.taa_render_samples=16; e.use_shadows=True; e.use_raytracing=SHOT in('s10','s15','s16','s17'); e.shadow_ray_count=1; e.shadow_step_count=4
sc.view_settings.view_transform='AgX'; sc.view_settings.look='AgX - Medium High Contrast'; sc.view_settings.exposure=.7 if SHOT not in('s15','s16','s17') else .45
r.image_settings.file_format='JPEG'; r.image_settings.quality=94
N=round(DUR[SHOT]*FPS)
if MODE=='test': fr=[int(N*x) for x in (.12,.5,.92)]; out=S+'test/'
else:
    fr=[]; out=S+'frames/'
os.makedirs(out,exist_ok=True); t1=time.time()
r.use_persistent_data=True; e.use_shadows=False; e.use_raytracing=False; e.taa_render_samples=6; e.gi_irradiance_pool_size='16'; e.shadow_pool_size='16'; e.use_fast_gi=False; sc.render.use_simplify=False; w.probe_resolution='128'; r.use_motion_blur=False
def see_through(o): return any(m and (m.surface_render_method=='BLENDED' or m.name.startswith('molten')) for m in getattr(o.data,'materials',[]) or [])
def mask_pass(on):
    if on:
        bpy.app.driver_namespace['h']=H_=[o for o in bpy.data.objects if o.type in('MESH','CURVE') and see_through(o)]
        COLH.hide_render=False
        for o in H_:
            for c in list(o.users_collection): c.objects.unlink(o)
            COLH.objects.link(o)
        COLH.hide_render=True
        r.engine='BLENDER_WORKBENCH'; d=sc.display; h=d.shading; h.light='FLAT'; h.color_type='SINGLE'; h.single_color=(1,1,1); h.show_shadows=True; h.shadow_intensity=.5; h.show_cavity=True; h.cavity_type='BOTH'; h.cavity_ridge_factor=0; h.curvature_ridge_factor=0; h.cavity_valley_factor=1.3; d.matcap_ssao_distance=1.2; d.render_aa='8'
        L_=(sun.rotation_euler.to_matrix()@V((0,0,1))) if sund.energy>0 else V((-.35,-.35,.87)); d.light_direction=(L_.x,L_.z,-L_.y); w.use_nodes=False; w.color=(1,1,1)
        sc.view_settings.view_transform='Standard'; sc.view_settings.look='None'; sc.view_settings.exposure=0
COLH=bpy.data.collections.new('HID'); sc.collection.children.link(COLH)
def tick(scene,dg=None):
    t=scene.frame_current/FPS
    for u in UPD: u(t)
bpy.app.handlers.frame_change_pre.append(tick)
for m_ in bpy.data.materials:
    if m_.name.startswith('P_') and m_.use_nodes:
        b_=m_.node_tree.nodes['Principled BSDF']; gnd=any(m_.name==q.name for o_ in bpy.data.collections['000'].objects for q in o_.data.materials if q)
        b_.inputs['Specular IOR Level'].default_value=.04 if gnd else .3
        if gnd: b_.inputs['Roughness'].default_value=1; b_.inputs['Metallic'].default_value=0
def run(tag,a,b): sc.frame_start=a; sc.frame_end=b; r.filepath=out+tag+'_'+SHOT+'_####.jpg'; bpy.ops.render.render(animation=True)
if MODE=='test':
    for f in fr: run('c',f,f)
    t2=time.time(); mask_pass(True)
    for f in fr: run('m',f,f)
    import numpy as np
    def rd(p): im=bpy.data.images.load(p); q=np.empty(W*H*4,'f4'); im.pixels.foreach_get(q); return q
    big=np.concatenate([rd(out+'c_%s_%04d.jpg'%(SHOT,f))*rd(out+'m_%s_%04d.jpg'%(SHOT,f)) for f in fr[::-1]]); im=bpy.data.images.new('o',W,H*len(fr)); im.pixels.foreach_set(big); im.file_format='JPEG'; im.filepath_raw=out+SHOT+'.jpg'; im.save()
    for f in fr:
        for k in 'cm': os.remove(out+'%s_%s_%04d.jpg'%(k,SHOT,f))
else:
    r.use_overwrite=False; r.use_placeholder=False
    a,b=(int(x) for x in A[4].split('-')) if len(A)>4 else (0,N-1); b=min(b,N-1); fr=range(a,b+1)
    run('c',a,b); t2=time.time(); mask_pass(True); run('m',a,b)
print('DONE',SHOT,len(fr),'frames, setup %.0fs, colour %.2f mask %.2f s/frame'%(t1-T0,(t2-t1)/len(fr),(time.time()-t2)/len(fr)))
