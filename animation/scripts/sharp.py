import bpy,math,time
t=time.time()
for m in bpy.data.meshes: m.set_sharp_from_angle(angle=math.radians(32))
bpy.ops.wm.save_mainfile(compress=False); print('SHARP',round(time.time()-t),'s')
