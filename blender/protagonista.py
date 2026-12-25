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
import numpy as np
from mathutils import Vector
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import animacion
import facciones
import maquillaje
import peinado
import ropa
import rostro
import vestuario
from bl_ext.user_default.mpfb.services.humanservice import HumanService
from bl_ext.user_default.mpfb.services.targetservice import TargetService

# --- Aspecto: estos son los valores que hay que tocar para cambiarla --------

# Una mujer adulta, de unos 25 años. En MPFB 0.5 son 25 años y 1.0 son 90.
FENOTIPO = {
    "gender": 0.0,
    "age": 0.52,
    "muscle": 0.42,
    "weight": 0.42,
    "proportions": 0.85,
    "height": 0.64,
    "cupsize": 0.42,
    "firmness": 0.55,
    "race": {"asian": 0.9, "caucasian": 0.1, "african": 0.0},
}

# La cabeza sale neutra: la cara se modela en facciones.py. «l-» y «r-» van iguales (ver LADOS).
RASGOS = {
    "head-oval": 0.4,
    "nose-point-width-decr": 0.3,
    # Cuerpo esbelto, de hombros estrechos y caídos: el volumen lo pone la ropa.
    "torso-scale-horiz-decr": 0.45,
    "measure-shoulder-dist-decr": 0.55,
    "torso-vshape-decr": 0.35,
    "measure-neck-circ-decr": 0.35,
    "measure-upperarm-circ-decr": 0.4,
    "measure-wrist-circ-decr": 0.4,
}
LADOS = {
    "eye-scale-incr": 0.7,
    "ear-wing-decr": 0.6,
    "upperarm-shoulder-muscle-decr": 0.7,
    "hand-scale-decr": 0.25,
    "hand-fingers-diameter-decr": 0.35,
    "hand-fingers-length-incr": 0.15,
    "hand-fingers-distance-decr": 0.8,
}
TONO = (230, 184, 162)  # Piel clara, empolvada.

# Nacimiento del pelo: frente alta y redondeada, algo por encima de donde cae el pelo (ver peinado.py).
NACIMIENTO = [(0.0, 1.86), (0.30, 1.80), (0.60, 1.77), (0.85, 1.79), (1.05, 1.84), (1.20, 1.86), (1.34, 1.82),
              (1.46, 1.73), (1.62, 1.60), (1.85, 1.56), (2.2, 1.61), (2.8, 1.70), (math.pi, 1.73)]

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
    planos = [("cara", 0, cara, 1.05, 105, (720, 860)), ("tres-cuartos", 40, cara, 1.05, 105, (720, 860)),
              ("perfil", 90, cara, 1.05, 85, (720, 860)),
              # El mismo giro que la foto de referencia, y desde lejos, como ella.
              ("foto", -32, cara, 2.6, 260, (720, 860)),
              ("melena", 180, cara - 0.18, 1.5, 70, (720, 860)), ("melena-lado", 125, cara - 0.18, 1.5, 70, (720, 860)),
              ("busto", 20, cara - 0.12, 1.5, 80, (720, 860))]
    if not solo_cara:
        planos += [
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
        export_attributes=True,  # Solo los que empiezan por «_».
        export_draco_mesh_compression_enable=comprimir,
        export_draco_mesh_compression_level=6,
        export_draco_position_quantization=15,
        export_draco_texcoord_quantization=14,
    )


def quitar(nombre):
    bpy.data.objects.remove(next(o for o in bpy.data.objects if nombre in o.name), do_unlink=True)


def pestañas_nuevas(medidas):
    """Pestañas pelo a pelo, sobre el objeto de las de serie: largas y en abanico arriba, cortas y finas abajo."""
    objeto = next(o for o in bpy.data.objects if "eyelash" in o.name)
    for material in objeto.data.materials:
        for nodo in material.node_tree.nodes:
            if nodo.type == "TEX_IMAGE":  # Son geometría: la textura queda en un punto negro.
                nodo.image.scale(8, 8)
                nodo.image.pixels.foreach_set(np.tile(np.float32((0.012, 0.009, 0.009, 1)), 64))
                nodo.image.pack()
    azar = np.random.default_rng(5)
    xs, alto, bajo = medidas.parpados()
    puntos, caras = [], []
    pasos = 5
    for arriba, cuantas in ((True, 40), (False, 20)):
        for k in range(cuantas):
            u = (k + azar.uniform(0.2, 0.8)) / cuantas
            u = 0.10 + 0.88 * u if arriba else 0.35 + 0.58 * u
            x = xs[0] + u * (xs[-1] - xs[0])
            z = float(np.interp(x, xs, alto if arriba else bajo)) + (0.0004 if arriba else -0.0004)
            largo = (0.0046 + 0.0042 * u) * azar.uniform(0.82, 1.1) if arriba else 0.0024 * azar.uniform(0.7, 1.15)
            grueso = 0.00026 if arriba else 0.00011
            abre = -0.25 + 1.15 * u + azar.normal(0, 0.10)  # Las de fuera miran hacia la sien.
            raiz = np.array((x, medidas.fondo(x, z) + 0.0002, z))
            for lado in (-1, 1):
                base = len(puntos)
                for i in range(pasos):
                    t = i / (pasos - 1)
                    sube = 0.10 * t + 0.62 * t * t if arriba else -0.75 * t + 0.15 * t * t
                    p = raiz + largo * np.array((abre * t, -(0.85 * t - 0.25 * t * t) * (1 if arriba else 0.6), sube))
                    ancho = grueso * (1 - 0.92 * t**1.5)
                    for q in (-1, 1):
                        puntos.append(((p[0] + q * ancho) * lado, p[1], p[2] - q * ancho * 0.25))
                caras += [(base + 2 * i, base + 2 * i + 1, base + 2 * i + 3, base + 2 * i + 2) for i in range(pasos - 1)]
    material = objeto.data.materials[0]
    malla = bpy.data.meshes.new("pestañas")
    malla.from_pydata(puntos, [], caras)
    malla.materials.append(material)
    malla.uv_layers.new(name="UVMap").data.foreach_set("uv", np.full(len(malla.loops) * 2, 0.5, np.float32))
    objeto.data = malla
    objeto.vertex_groups.clear()
    objeto.vertex_groups.new(name=vestuario.H + "Head").add(range(len(puntos)), 1.0, "REPLACE")


def poner_cara(cuerpo, rig):
    """Afina la malla, esculpe los rasgos y peina. Devuelve las medidas y el borde del pelo."""
    quitar("eyebrow")  # Van pintadas en la piel (maquillaje.py).
    pestañas = next(o for o in bpy.data.objects if "eyelash" in o.name)
    rostro.afinar_malla(cuerpo)
    facciones.afinar_rasgos(cuerpo)
    facciones.modelar(cuerpo)
    parpados = facciones.Medidas(cuerpo).parpados()
    rostro.ojos(rig, maquillaje.SEPARA, maquillaje.TINTE_OJO, maquillaje.RADIO_OJO, maquillaje.HUNDE_OJO)
    rostro.rasgar_ojos([cuerpo, pestañas], facciones.Medidas(cuerpo), parpados, maquillaje.APERTURA, maquillaje.SEPARA, maquillaje.RADIO_OJO)
    facciones.alisar_ojeras(cuerpo)
    facciones.nariz(cuerpo)
    rostro.esculpir(cuerpo, facciones.Medidas(cuerpo), grosor=(0.08, 0.08), ancho=0.0)
    for _ in range(3):
        rostro.cerrar_boca(cuerpo, facciones.Medidas(cuerpo))
    facciones.llenar_labios(cuerpo)
    facciones.cerrar_labios(cuerpo)
    quitar("teeth")  # La boca está cerrada: solo asomarían por las comisuras.
    medidas = facciones.Medidas(cuerpo)
    rabillo = float(medidas.parpados()[0][-1])
    pestañas_nuevas(medidas)
    casco = peinado.peinar(cuerpo, rig, NACIMIENTO)
    rostro.hornear(cuerpo, medidas, TONO, casco[0], (vestuario.CRANEO, peinado.MONO),
                   np.array((0.010, 0.008, 0.007)), maquillaje.pintar,
                   doblez=(rabillo, medidas.fondo(rabillo, medidas.ojo.z + 0.007)), fuerza_relieve=0.36)


def main():
    args = argumentos()
    for objeto in list(bpy.data.objects):
        bpy.data.objects.remove(objeto, do_unlink=True)
    cuerpo = crear_humana(args.piel, args.cejas)
    fijar_forma(cuerpo)
    rig = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    arreglar_materiales()
    ropa.vestir(cuerpo, rig)
    vestuario.recortar_cuerpo(cuerpo, rig, 0.78)
    poner_cara(cuerpo, rig)
    for o in bpy.data.objects:  # Al unirlas, las piezas sin color propio quedarían en negro.
        if o.type == "MESH" and "mechon" not in o.data.color_attributes and o != cuerpo:
            capa = o.data.color_attributes.new("mechon", "FLOAT_COLOR", "POINT")
            capa.data.foreach_set("color", np.ones(len(o.data.vertices) * 4, np.float32))
    juntar("vestuario", ("tunica", "falda", "gasa", "medallon", "forro", "cuello", "pintada", "faja", "joya", "zapato", "pelo", "horquilla"))
    acciones = animacion.animar(rig)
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
        exportar(args.glb, comprimir=True)


if __name__ == "__main__":
    main()
