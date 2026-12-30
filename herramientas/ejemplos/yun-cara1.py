"""blender -b --python cara1.py : la cara amoldada, con su piel, sin pelo; mide el perfil contra el del retrato"""
import os,sys,json
R="blender"; sys.path.insert(0,R)
import bpy,numpy as np
from mathutils import Vector
import protagonista as B, principe as P, rostro, retrato, vestuario as vv, yun as Y
aqui=os.path.dirname(os.path.abspath(__file__)); mide="perfil" in sys.argv
c,rig=Y.humana(); rig.data.pose_position="REST"; bpy.context.view_layer.update(); s=retrato.Retrato("yun")
con=np.load(aqui+"/contorno.npy")
if mide:  # el perfil sin adelantar, para saber cuanto falta
    P.adelantar=lambda *a:None; P.ahondar=lambda *a:None; P.achatar=lambda *a:None
centro=Y.poner_cara(c,rig,s); m=rostro.Medidas(c); print("MED",m.ojo[:],m.boca,m.nariz,m.barbilla,m.semiboca)
va=[(z,m.fondo(0,m.ojo.z+z)-m.ojo.y) for z,_ in con]; dif=[(float(z),float(v-w)) for (z,v),(_,w) in zip(va,con)]
print("PERFIL mm",[(round(z*1000),round(d*1000,1)) for z,d in dif[::6]])
if mide:
    z=np.array([q[0] for q in dif]); d=np.array([q[1] for q in dif]); malo=(z>-.012)&(z<.012); d[malo]=np.interp(z[malo][::-1],z[~malo][::-1],d[~malo][::-1])[::-1]; d[z<-.096]=d[z>=-.096][-1]; d=np.convolve(np.pad(d,3,mode="edge"),np.ones(7)/7,"valid")
    json.dump([[.10,float(d[0])*.4]]+[[round(float(a),4),round(float(b),5)] for a,b in zip(z,d)][::3]+[[-.115,float(d[-1])],[-.165,0.0]],open(aqui+"/perfil.json","w")); sys.exit()
rostro.hornear(c,m,Y.TONO,[Vector((0,-.02,1.68))],(centro,Vector((0,.36,.93)).normalized()),np.array((.02,.015,.012)),Y.piel(s),fuerza_relieve=.75,fotos=lambda:(s.media,(Y.de_lado(s,c,m),)))
bpy.data.objects.remove(next(o for o in bpy.data.objects if "teeth" in o.name),do_unlink=True)
bpy.ops.wm.save_as_mainfile(filepath=aqui+"/cara.blend",compress=False)
e=bpy.context.scene; B.estudio()
e.view_settings.view_transform="Standard"; e.world.node_tree.nodes["Background"].inputs[0].default_value=(.95,.97,1,1); e.world.node_tree.nodes["Background"].inputs[1].default_value=.42
for o in [o for o in bpy.data.objects if o.type=="LIGHT"]: bpy.data.objects.remove(o,do_unlink=True)
def luz(p,w,t):
    d=bpy.data.lights.new("l","AREA"); d.energy=w; d.size=t; o=bpy.data.objects.new("l",d); o.location=p; o.rotation_euler=(Vector((0,-.05,1.56))-o.location).to_track_quat("-Z","Y").to_euler(); e.collection.objects.link(o)
luz((-.35,-1.7,2.35),23,.9); luz((1.6,-.9,2.0),10,1.2)
cam=bpy.data.objects.new("camara",bpy.data.cameras.new("camara")); e.collection.objects.link(cam); e.camera=cam; cam.data.type="ORTHO"
def pon(loc,mira,tam,n,esc):
    cam.data.ortho_scale=esc; cam.location=loc; cam.rotation_euler=(Vector(mira)-Vector(loc)).to_track_quat("-Z","Y").to_euler(); e.render.resolution_x=e.render.resolution_y=tam; e.render.filepath=f"{aqui}/{n}.png"; bpy.ops.render.render(write_still=True)
z=m.ojo.z; k=.0605/227.3*1024; pon((0,-1.1,z-.0205),(0,0,z-.0205),1024,"k-frente",k)
k=.0002849*1024; y=m.ojo.y+(512-269.9)*.0002849; h=z+.1148-512*.0002849; pon((1.1,y,h),(0,y,h),1024,"k-lado",k); import math; g=math.radians(36.7); pon((1.2*math.sin(g),-.05-1.2*math.cos(g),h),(0,-.05,h),1024,"k-tres",.0002867*1024)
