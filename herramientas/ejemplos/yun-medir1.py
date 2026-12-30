"""blender -b --python medir1.py : la cabeza de serie de Yun, sin amoldar, de frente y de lado"""
import os,sys,time
R="blender"; sys.path.insert(0,R)
import bpy,numpy as np
from mathutils import Vector
import protagonista as B, principe as P, rostro, vestuario as vv, yun as Y
aqui=os.path.dirname(os.path.abspath(__file__))
for o in list(bpy.data.objects): bpy.data.objects.remove(o,do_unlink=True)
c=B.crear_humana(B.PIEL,"eyebrow012"); B.fijar_forma(c); rig=next(o for o in bpy.data.objects if o.type=="ARMATURE"); B.arreglar_materiales()
rig.data.pose_position="REST"; bpy.context.view_layer.update()
print("OBJ",[o.name for o in bpy.data.objects]); m=rostro.Medidas(c); print("SERIE",m.ojo[:],m.boca,m.nariz,m.barbilla,"alto",max(w.co.z for w in c.data.vertices),"cuello",vv.hueso(rig,"Neck")[:])
for q in list(bpy.data.objects): bpy.data.objects.remove(q,do_unlink=True)
c,rig=Y.humana(); rig.data.pose_position='REST'; bpy.context.view_layer.update()
centro=Y.poner_cara(c,rig,None); m=rostro.Medidas(c); print("MED",m.ojo[:],m.boca,m.nariz,m.barbilla,m.semiboca,centro[:])
rostro.hornear(c,m,B.TONO,[Vector((0,-.04,1.60))],(centro,Vector((0,.36,.93)).normalized()),np.array((.02,.015,.012)))
bpy.data.objects.remove(next(o for o in bpy.data.objects if "teeth" in o.name),do_unlink=True)
bpy.ops.wm.save_as_mainfile(filepath=aqui+"/serie.blend",compress=False)
e=bpy.context.scene; B.estudio()
cam=bpy.data.objects.new("camara",bpy.data.cameras.new("camara")); e.collection.objects.link(cam); e.camera=cam; cam.data.type="ORTHO"; cam.data.ortho_scale=.3
def pon(loc,mira,tam,n):
    cam.location=loc; cam.rotation_euler=(Vector(mira)-Vector(loc)).to_track_quat("-Z","Y").to_euler(); e.render.resolution_x=e.render.resolution_y=tam; e.render.filepath=f"{aqui}/{n}.png"; bpy.ops.render.render(write_still=True)
z=m.ojo.z; pon((0,-1.1,z-.03),(0,0,z-.03),900,"s-frente"); y=m.ojo.y+.075; pon((-1.1,y,z-.02),(0,y,z-.02),1000,"s-lado")
