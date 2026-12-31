"""La cabeza en arcilla y en alambre, sin pelo ni pintura, para juzgar su topografía: de frente, tres cuartos, perfil, desde arriba y desde abajo.
  blender -b --python herramientas/topografia.py -- carpeta/nombre --glb public/modelos/QUIEN.glb   (o --serie, la de MPFB sin amoldar)
Deja carpeta/nombre-liso-VISTA.png y -alambre-VISTA.png."""
import sys,os,math
sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','blender'))
import bpy
from mathutils import Vector
a=sys.argv[sys.argv.index('--')+1:]
if '--serie' in a:
    import miying; c,r=miying.humana()
if '--glb' in a:
    bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.gltf(filepath=os.path.abspath(a[a.index('--glb')+1]))
import protagonista as base
e=bpy.context.scene; base.estudio(); e.view_settings.view_transform='Standard'
rig=next(o for o in bpy.data.objects if o.type=='ARMATURE'); rig.data.pose_position='REST'
w=e.world.node_tree.nodes['Background']; w.inputs[0].default_value=(1,1,1,1); w.inputs[1].default_value=.18
for o in [o for o in bpy.data.objects if o.type=='LIGHT']: bpy.data.objects.remove(o,do_unlink=True)
body=next(o for o in bpy.data.objects if o.type=='MESH' and any('body' in m.name for m in o.data.materials if m))
ojo=[o for o in bpy.data.objects if o.type=='MESH' and any(('ojo' in m.name or 'poly' in o.name) for m in o.data.materials if m)]
for o in bpy.data.objects:
    if o.type=='MESH' and o!=body and o not in ojo: o.hide_render=True
def mat(n,col,wire):
    m=bpy.data.materials.new(n); m.use_nodes=True; t=m.node_tree; b=t.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value=col; b.inputs['Roughness'].default_value=.55; b.inputs['Specular IOR Level'].default_value=.35
    if wire:
        wf=t.nodes.new('ShaderNodeWireframe'); wf.use_pixel_size=True; wf.inputs[0].default_value=.9
        mx=t.nodes.new('ShaderNodeMix'); mx.data_type='RGBA'; mx.inputs[6].default_value=col; mx.inputs[7].default_value=(.02,.05,.25,1)
        t.links.new(wf.outputs[0],mx.inputs[0]); t.links.new(mx.outputs[2],b.inputs['Base Color'])
    return m
e.render.film_transparent=True
cam=bpy.data.objects.new('cam',bpy.data.cameras.new('cam'));e.collection.objects.link(cam);e.camera=cam;cam.data.type='PERSP';cam.data.angle=2*math.atan(.135/1.4)
dg=bpy.context.evaluated_depsgraph_get()
P=[ojo[0].evaluated_get(dg).matrix_world@v.co for v in ojo[0].evaluated_get(dg).data.vertices]
cy=sum(p.y for p in P)/len(P); cz=sum(p.z for p in P)/len(P)
print('OJO',cy,cz,'tris',sum(len(p.vertices)-2 for p in body.data.polygons))
for n,wire in (('liso',0),('alambre',1)):
    for o,col in [(body,(.55,.50,.47,1))]+[(q,(.75,.75,.75,1)) for q in ojo]:
        m=mat(n,col,wire); o.data.materials.clear(); o.data.materials.append(m)
        for p in o.data.polygons: p.material_index=0
    e.render.resolution_x=e.render.resolution_y=800
    for v,(g,s) in {'frente':(0,0),'tres':(40,0),'perfil':(90,0),'arriba':(15,45),'abajo':(15,-40)}.items():
        for o in [o for o in bpy.data.objects if o.type=='LIGHT']: bpy.data.objects.remove(o,do_unlink=True)
        g,s=math.radians(g),math.radians(s); c=Vector((0,cy+.035,cz-.018))
        d=Vector((math.sin(g)*math.cos(s),-math.cos(g)*math.cos(s),math.sin(s))); cam.location=c+d*1.4; cam.rotation_euler=(-d).to_track_quat('-Z','Y').to_euler()
        for (x,y,z),W,T in (((-.9,-1.3,1.1),20,.5),((1.3,-1,.2),4,.9)):
            L=bpy.data.lights.new('l','AREA');L.energy,L.size=W,T;o=bpy.data.objects.new('l',L)
            q=Vector((x*math.cos(g)-y*math.sin(g),x*math.sin(g)+y*math.cos(g),z)); o.location=c+q; o.rotation_euler=(-q).to_track_quat('-Z','Y').to_euler(); e.collection.objects.link(o)
        e.render.filepath=f'{os.path.abspath(a[0])}-{n}-{v}.png'; bpy.ops.render.render(write_still=True)
