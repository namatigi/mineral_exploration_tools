import bpy,sys,os,glob
S='/private/tmp/claude-501/s/463175837232/scratchpad/work/'; OUT=sys.argv[-1]; PREV=sys.argv[-2]=='still'
DUR=dict(s01=6,s02=5.5,s03=5.5,s04=6,s05=5.5,s06=5.5,s07=5.5,s08=6.5,s09=6,s10=5,s11=5,s12=5.5,s13=5.5,s14=5,s15=5.5,s16=5,s17=7.5)
G=(1,.72,.22,1); K=(.96,.56,.36,1); N=(.62,.80,.95,1)
CAP={
's02':(N,'1  Mined ore','Haul trucks tip copper-gold rock into the ROM bin'),
's03':(N,'2  Primary crushing','A jaw crusher breaks the boulders to about 150 mm'),
's04':(N,'3  Coarse ore stockpile','A conveyor builds the stockpile that feeds the mill'),
's05':(N,'4  SAG mill','Rock and steel balls tumble together, breaking the ore down'),
's06':(N,'5  Ball mill and cyclones','Ground to a fine slurry: 80% finer than 0.106 mm'),
's07':(K,'6  Copper flotation','Copper minerals stick to air bubbles and float off as concentrate'),
's08':(K,'7  Acid leach and solvent extraction','Acid dissolves the oxide copper; solvent extraction purifies it'),
's09':(K,'8  Copper electrowinning','Electric current plates pure copper onto cathode sheets'),
's10':(K,'9  Copper bars','The plant ships cathode; casting into bars is shown for illustration'),
's11':(G,'10  Gold leaching','Washed residue moves on: cyanide solution dissolves the fine gold'),
's12':(G,'11  Carbon-in-pulp (CIP)','Activated carbon collects the dissolved gold, tank by tank'),
's13':(G,'12  Elution','Hot solution strips the gold off the loaded carbon'),
's14':(G,'13  Gold electrowinning','Gold plates onto steel-mesh cathodes'),
's15':(G,'14  Smelting','Molten gold is poured into bar moulds'),
's16':(G,'15  Gold dore bars','Ready for the refinery'),
}
PF=dict(s04=40,s01=90,s07=60)
bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene; r=sc.render; r.resolution_x,r.resolution_y=1280,720; r.fps=24; sc.view_settings.view_transform='Standard'
FT={b:bpy.data.fonts.load('/System/Library/Fonts/Supplemental/Arial%s.ttf'%(' Bold' if b else '')) for b in(False,True)}
ed=sc.sequence_editor_create(); sq=ed.strips; X=10; at=1
def imgs(tag,s,ch,at,n):
    g0=PF.get(s,0) if PREV else 0
    st=sq.new_image(tag+s,S+'frames/%s_%s_%04d.jpg'%(tag,s,g0),ch,at)
    for f in range(1,1 if PREV else n): st.elements.append('%s_%s_%04d.jpg'%(tag,s,f))
    st.frame_final_duration=n; return st
def fade(st,prop,keys):
    for f,v in keys: setattr(st,prop,v); st.keyframe_insert(prop,frame=f)
def text(t,ch,a,b,x,y,size,col,ax='LEFT',bold=False,io=10):
    st=sq.new_effect('t%d_%d'%(ch,a),'TEXT',ch,frame_start=a,frame_end=b); st.text=t; st.font_size=size; st.color=col; st.location=(x,y); st.anchor_x=ax; st.anchor_y='CENTER'; st.font=FT[bold]
    st.use_shadow=True; st.shadow_color=(0,0,0,.6); st.blend_type='ALPHA_OVER'; fade(st,'blend_alpha',[(a,0),(a+io,1),(b-io,1),(b,0)]); return st
def panel(ch,a,b,col,y,h,alpha,x=0,w=1280,io=8):
    st=sq.new_effect('p%d_%d'%(ch,a),'COLOR',ch,frame_start=a,frame_end=b); st.color=col; st.blend_type='ALPHA_OVER'
    st.transform.scale_x=w/1280; st.transform.scale_y=h/720; st.transform.offset_x=x+w/2-640; st.transform.offset_y=y+h/2-360
    fade(st,'blend_alpha',[(a,0),(a+io,alpha),(b-io,alpha),(b,0)])
marks={}
for i,s in enumerate(sorted(DUR)):
    n=round(DUR[s]*24); marks[s]=at
    c=imgs('c',s,1,at,n); m=imgs('m',s,2,at,n); m.blend_type='MULTIPLY'; m.color_multiply=1.22
    a,b=at,at+n
    # dip to black between shots
    k=sq.new_effect('k'+s,'COLOR',3,frame_start=a,frame_end=b); k.color=(0,0,0); k.blend_type='ALPHA_OVER'
    fade(k,'blend_alpha',[(a,1),(a+(14 if i==0 else 5),0),(b-(20 if s=='s17' else 5),0),(b-1,1)])
    if s in CAP:
        col,t1,t2=CAP[s]; panel(4,a+4,b-3,(.015,.02,.03),40,92,.72,40,900); panel(5,a+4,b-3,col[:3],40,92,1,40,6)
        text(t1,6,a+6,b-3,.052,.146,34,(1,1,1,1),bold=True); text(t2,7,a+9,b-3,.052,.093,23,(.86,.88,.91,1))
    elif s=='s01':
        panel(4,a+14,b-3,(.015,.02,.03),40,120,.74,40,1000); text('From rock to copper and gold',6,a+18,b-3,.055,.185,46,(1,1,1,1),bold=True)
        text('1.0 Mtpa Cu-Au CIP plant  |  concept design, mode C (oxide-rich ore)',7,a+26,b-3,.055,.106,23,(.86,.88,.91,1))
    else:
        text('Ore',6,a+118,b-4,.20,.27,34,(1,1,1,1),'CENTER',True); text('Copper',7,a+126,b-4,.525,.27,34,K,'CENTER',True); text('Gold',8,a+134,b-4,.80,.27,34,G,'CENTER',True)
        text('Concept visualisation. Equipment from the FreeCAD plant model; flows and colours are illustrative.',9,a+126,b-4,.5,.06,18,(.75,.77,.8,1),'CENTER')
    at=b
sc.frame_start=1; sc.frame_end=at-1; r.use_sequencer=True
if PREV:
    r.image_settings.file_format='JPEG'
    for s in OUT.split(','):
        n=round(DUR[s]*24); sc.frame_set(marks[s]+int(n*(.93 if s=='s17' else .55))); r.filepath=S+'test/A_%s.jpg'%s; bpy.ops.render.render(write_still=True)
else:
    r.image_settings.file_format='FFMPEG'; f=r.ffmpeg; f.format='MPEG4'; f.codec='H264'; f.constant_rate_factor='HIGH'; f.ffmpeg_preset='GOOD'; f.gopsize=24; r.filepath=OUT; bpy.ops.render.render(animation=True)
print('ASSEMBLED',at-1,'frames',(at-1)/24,'s')
