"""Genera la protagonista: cuerpo y cara con MPFB, ropa y pelo
con vestuario.py y movimiento con animacion.py.

Uso (Blender 5.3 con el complemento MPFB y sus paquetes de recursos):
  blender --background --python blender/protagonista.py -- [--piel NOMBRE]
      [--blend SALIDA] [--glb SALIDA] [--capturas CARPETA] [--solo-cara]
"""
import argparse
import math
import os
import sys

import bmesh
import bpy
from mathutils import Vector
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import animacion
import vestuario
from bl_ext.user_default.mpfb.services.humanservice import HumanService
from bl_ext.user_default.mpfb.services.targetservice import TargetService

# --- Aspecto: estos son los valores que hay que tocar para cambiarla --------

# Una mujer adulta, de unos 35 años. En MPFB 0.5 son 25 años y 1.0 son 90.
FENOTIPO = {
    "gender": 0.0,
    "age": 0.58,
    "muscle": 0.42,
    "weight": 0.42,
    "proportions": 0.75,
    "height": 0.64,
    "cupsize": 0.42,
    "firmness": 0.55,
    "race": {"asian": 1.0, "caucasian": 0.0, "african": 0.0},
}

# Ajustes finos de la cara. «l-» y «r-» van siempre iguales (ver LADOS).
RASGOS = {
    "head-oval": 0.55,
    "head-scale-vert-incr": 0.25,
    "head-fat-decr": 0.35,
    "head-age-incr": 0.15,
    "eyebrows-angle-up": 0.12,
    "eyebrows-trans-up": 0.15,
    "nose-scale-horiz-decr": 0.25,
    "chin-width-decr": 0.25,
    "chin-height-incr": 0.1,
    "mouth-angles-up": 0.35,
    "mouth-lowerlip-height-incr": 0.3,
    "torso-scale-horiz-decr": 0.35,
}
LADOS = {
    "eye-scale-incr": 0.12,
    "eye-corner2-up": 0.12,
    "cheek-bones-incr": 0.35,
    "cheek-volume-decr": 0.15,
}

PIEL = "young_asian_female"
CEJAS = "eyebrow010"
RIG = "mixamo"

# ---------------------------------------------------------------------------


def argumentos():
    propios = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--piel", default=PIEL)
    p.add_argument("--cejas", default=CEJAS)
    p.add_argument("--blend")
    p.add_argument("--glb")
    p.add_argument("--capturas")
    p.add_argument("--solo-cara", action="store_true")
    return p.parse_args(propios)


def crear_humana(piel, cejas, nombre="protagonista", fenotipo=FENOTIPO, rasgos=RASGOS, lados=LADOS):
    objetivos = [{"target": k, "value": v} for k, v in rasgos.items()]
    for rasgo, valor in lados.items():
        objetivos += [{"target": f"{lado}-{rasgo}", "value": valor} for lado in "lr"]
    ajustes = HumanService.get_default_deserialization_settings()
    ajustes["subdiv_levels"] = 0
    info = HumanService._create_default_human_info_dict()
    info.update(
        name=nombre,
        phenotype=fenotipo,
        targets=objetivos,
        rig=RIG,
        eyes="low-poly.mhclo",
        eyebrows=f"{cejas}.mhclo",
        eyelashes="eyelashes02.mhclo",
        teeth="teeth_base.mhclo",
        skin_mhmat=f"{piel}.mhmat",
        skin_material_type="GAMEENGINE",
        eyes_material_type="GAMEENGINE",
        clothes_material_type="GAMEENGINE",
    )
    return HumanService.deserialize_from_dict(info, ajustes)


def fijar_forma(cuerpo):
    """Aplica los rasgos y borra la geometría auxiliar de MPFB."""
    TargetService.bake_targets(cuerpo)
    cuerpo_visible = cuerpo.vertex_groups["body"].index
    sobran = [v.index for v in cuerpo.data.vertices if cuerpo_visible not in {g.group for g in v.groups}]
    bm = bmesh.new()
    bm.from_mesh(cuerpo.data)
    bm.verts.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[bm.verts[i] for i in sobran], context="VERTS")
    bm.to_mesh(cuerpo.data)
    bm.free()
    for m in list(cuerpo.modifiers):
        if m.type == "MASK":
            cuerpo.modifiers.remove(m)


def arreglar_materiales():
    """Solo cejas y pestañas llevan transparencia; el resto, opaco y mate."""
    for objeto in bpy.data.objects:
        if objeto.type != "MESH" or "eyebrow" in objeto.name or "eyelash" in objeto.name:
            continue
        for material in objeto.data.materials:
            bsdf = next(n for n in material.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
            for enlace in list(bsdf.inputs["Alpha"].links):
                material.node_tree.links.remove(enlace)
            bsdf.inputs["Alpha"].default_value = 1
            if "low-poly" in objeto.name:
                bsdf.inputs["Roughness"].default_value = 0.08
            elif material.name.endswith(".body"):
                bsdf.inputs["Roughness"].default_value = 0.52


def aligerar(nombre, proporcion):
    """Quita polígonos a piezas que apenas se ven."""
    for objeto in bpy.data.objects:
        if objeto.type == "MESH" and nombre in objeto.name:
            mod = objeto.modifiers.new("aligerar", "DECIMATE")
            mod.ratio = proporcion


def juntar(nombre, prefijos):
    """Une piezas en una sola malla: menos trabajo para la tarjeta gráfica."""
    piezas = [o for o in bpy.data.objects if o.type == "MESH" and o.name.startswith(prefijos)]
    for pieza in piezas:
        pieza.data.uv_layers.active.name = "UVMap"
    with bpy.context.temp_override(active_object=piezas[0], object=piezas[0], selected_editable_objects=piezas):
        bpy.ops.object.join()
    piezas[0].name = nombre


def estudio():
    escena = bpy.context.scene
    escena.render.engine = "BLENDER_EEVEE"
    escena.view_settings.view_transform = "AgX"
    mundo = bpy.data.worlds.new("estudio")
    escena.world = mundo
    mundo.use_nodes = True
    mundo.node_tree.nodes["Background"].inputs[0].default_value = (0.55, 0.5, 0.45, 1)
    mundo.node_tree.nodes["Background"].inputs[1].default_value = 0.5
    for nombre, pos, fuerza, tam, color in (
        ("principal", (-1.6, -2.2, 2.6), 110, 1.2, (1, 0.93, 0.84)),
        ("relleno", (2.2, -1.8, 1.7), 35, 2, (0.86, 0.92, 1)),
        ("contra", (0.8, 2.2, 2.4), 90, 1, (1, 0.95, 0.9)),
    ):
        datos = bpy.data.lights.new(nombre, "AREA")
        datos.energy, datos.size, datos.color = fuerza, tam, color
        luz = bpy.data.objects.new(nombre, datos)
        luz.location = pos
        luz.rotation_euler = (Vector((0, 0, 1.4)) - luz.location).to_track_quat("-Z", "Y").to_euler()
        escena.collection.objects.link(luz)


def capturar(carpeta, prefijo, altura, solo_cara, rig, acciones):
    escena = bpy.context.scene
    camara = bpy.data.objects.new("camara", bpy.data.cameras.new("camara"))
    escena.collection.objects.link(camara)
    escena.camera = camara
    cara = altura * 0.925
    planos = [("cara", 0, cara, 1.05, 70, (640, 800)), ("tres-cuartos", 40, cara, 1.05, 70, (640, 800))]
    if not solo_cara:
        planos += [
            ("perfil", 90, cara, 1.05, 70, (640, 800)),
            ("frente", 0, altura / 2, 4.6, 75, (900, 1000)),
            ("lado", 90, altura / 2, 4.6, 75, (900, 1000)),
            ("espalda", 150, altura / 2, 4.6, 75, (900, 1000)),
            ("nuca", 150, cara, 1.05, 70, (640, 800)),
            ("manos", 25, 1.15, 1.5, 60, (800, 800)),
            ("andar", 35, altura / 2, 4.6, 75, (900, 1000)),
            ("correr", 70, altura / 2, 4.6, 75, (900, 1000)),
        ]
    for nombre, giro, z, distancia, focal, (ancho, alto) in planos:
        nombre_accion, fotograma = {"andar": ("Andar", 8), "correr": ("Correr", 6)}.get(nombre, ("Reposo", 0))
        if nombre_accion not in acciones:
            continue
        rig.animation_data.action = acciones[nombre_accion]
        escena.frame_set(fotograma)
        a = math.radians(giro)
        camara.data.lens = focal
        camara.location = (math.sin(a) * distancia, -math.cos(a) * distancia, z)
        mira = Vector((0, 0, z)) - camara.location
        camara.rotation_euler = mira.to_track_quat("-Z", "Y").to_euler()
        escena.render.resolution_x, escena.render.resolution_y = ancho, alto
        escena.render.filepath = os.path.join(os.path.abspath(carpeta), f"{prefijo}-{nombre}.png")
        bpy.ops.render.render(write_still=True)


def exportar(ruta, lado_textura=2048, comprimir=False):
    """GLB para la web: con texturas WebP y, si se pide, la malla comprimida (Draco)."""
    for imagen in bpy.data.images:
        if max(imagen.size) > lado_textura:
            factor = lado_textura / max(imagen.size)
            imagen.scale(int(imagen.size[0] * factor), int(imagen.size[1] * factor))
    os.makedirs(os.path.dirname(os.path.abspath(ruta)), exist_ok=True)
    bpy.ops.export_scene.gltf(
        filepath=os.path.abspath(ruta),
        export_format="GLB",
        export_apply=True,
        export_image_format="WEBP",
        export_image_quality=85,
        export_lights=False,
        export_cameras=False,
        export_animations=True,
        export_animation_mode="ACTIONS",
        export_optimize_animation_size=True,
        export_draco_mesh_compression_enable=comprimir,
        export_draco_mesh_compression_level=6,
        export_draco_position_quantization=15,
        export_draco_texcoord_quantization=14,
    )


def main():
    args = argumentos()
    for objeto in list(bpy.data.objects):
        bpy.data.objects.remove(objeto, do_unlink=True)
    cuerpo = crear_humana(args.piel, args.cejas)
    fijar_forma(cuerpo)
    rig = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    arreglar_materiales()
    vestuario.vestir(cuerpo, rig)
    vestuario.recortar_cuerpo(cuerpo, rig)
    vestuario.peinar(cuerpo, rig)
    juntar("vestuario", ("tunica", "faja", "zapato", "colgante", "pelo", "horquilla"))
    acciones = animacion.animar(rig)
    aligerar("teeth", 0.2)
    altura = max(v.co.z for v in cuerpo.data.vertices)
    print(f"ALTURA {altura:.3f} m")
    for o in bpy.data.objects:
        if o.type == "MESH":
            print("MALLA", o.name, len(o.data.polygons), [m.name for m in o.data.materials])
    if args.capturas:
        estudio()
        capturar(args.capturas, "ella", altura, args.solo_cara, rig, acciones)
    if args.blend:
        os.makedirs(os.path.dirname(os.path.abspath(args.blend)), exist_ok=True)
        bpy.ops.file.pack_all()
        bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(args.blend))
    if args.glb:
        exportar(args.glb)


if __name__ == "__main__":
    main()
