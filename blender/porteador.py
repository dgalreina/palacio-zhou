"""Genera a los dos porteadores del palanquín, Douzi y Shitou (referencias/porteadores-dibujo.png). Comparten esqueleto,
animaciones, patrón de la ropa y tejido; cambian la cara, el cuerpo, los colores y cómo se atan el pañuelo.

Uso (Blender 5.3 con el complemento MPFB y sus paquetes de recursos):
  blender --background --python blender/porteador.py -- --quien douzi [--blend SALIDA]
      [--glb SALIDA] [--capturas CARPETA] [--solo-cara]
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
import cortesano
import protagonista as base
import retrato
import rostro
import sayal
import vestuario as v

OCRE, CRUDO, HOLLIN, TIERRA, ANIL = (0.335, 0.205, 0.108), (0.560, 0.470, 0.365), (0.072, 0.062, 0.059), (0.200, 0.112, 0.064), (0.064, 0.066, 0.084)

DOUZI = {
    "altura": 1.62,
    "tono": (170, 120, 91),
    "fenotipo": {"gender": 1.0, "age": 0.27, "muscle": 0.46, "weight": 0.36, "proportions": 0.66, "height": 0.45, "cupsize": 0.5, "firmness": 0.5,
                 "race": {"asian": 0.97, "caucasian": 0.03, "african": 0.0}},
    "rasgos": {"head-oval": 0.70, "head-scale-horiz-decr": 0.35, "chin-width-decr": 0.45, "nose-scale-horiz-incr": 0.10, "nose-volume-decr": 0.15,
               "nose-point-up": 0.10, "nose-hump-decr": 0.4, "nose-scale-vert-decr": 0.10, "mouth-trans-up": 0.35, "chin-height-decr": 0.30, "mouth-scale-depth-decr": 0.70, "head-scale-vert-decr": 0.20, "mouth-scale-horiz-decr": 0.25, "mouth-lowerlip-volume-incr": 0.20,
               "torso-scale-horiz-decr": 0.30, "torso-muscle-pectoral-decr": 0.8, "torso-muscle-dorsi-decr": 0.5},
    "lados": {"eye-scale-incr": 0.65, "eye-corner2-up": 0.10, "ear-scale-incr": 0.15, "cheek-volume-decr": 0.10},
    "cara": {
        "apertura": (0.0135, 0.0045, 0.0028, 0.0022), "separa": 0.0015, "oreja": 0.073,
        "volumenes": (("o", 0.049, -0.022, 0.016, 0.012, 0.0010), ("b", 0.047, 0.008, 0.013, 0.016, -0.0008), ("o", 0.032, -0.0125, 0.012, 0.0036, 0.0008)),
    },
    "ropa": {
        # Color, polvo y manchas de cada prenda.
        "colores": {"chaqueta": (OCRE, 0.22, 0.13), "cuello": (tuple(0.86 * c for c in OCRE), 0.15, 0.20), "forro": (CRUDO, 0.10, 0.12), "pantalon": (CRUDO, 0.35, 0.14),
                    "faja": (tuple(0.80 * c for c in CRUDO), 0.10, 0.12), "vendas": (HOLLIN, 0.22, 0.16), "cuerda": ((1.0, 1.0, 1.0), 0.05, 0.10),
                    "retal": ((0.115, 0.072, 0.050), 0.10, 0.20), "hilo": (tuple(0.62 * c for c in CRUDO), 0.0, 0.1), "panuelo": (HOLLIN, 0.0, 0.16)},
        # Dónde van los remiendos, en el patrón: (x, t, u), giro y medidas.
        "remiendos": ((-0.200, -0.12, 0, 0.25, (0.030, 0.026)), (-0.37, -0.45, 0, -0.2, (0.019, 0.017)), (-0.115, -1.0, 0.66, 0.08, (0.024, 0.038)), (0.10, 0.45, 0, 0.1, (0.036, 0.030))),
    },
    "panuelo": {
        "orilla": (0.056, 0.051, 0.037, 0.022, 0.011, 0.003, -0.004, -0.028, -0.048, -0.054), "nudo": 0.0, "recoge": 0.36, "bulto": (0.0165, 0.0200, 0.0150),
        "cabos": ((((0.004, 0.006, 0.008), (0.026, 0.022, 0.014), (0.056, 0.034, 0.010)), (0.008, 0.0170, 0.0230, 0.0215, 0.0100), (0.1, -0.2, 1)),
                  (((-0.004, 0.006, 0.008), (-0.027, 0.023, 0.014), (-0.058, 0.031, 0.006)), (0.008, 0.0175, 0.0235, 0.0210, 0.0110), (-0.1, -0.2, 1))),
    },
}
SHITOU = {
    "altura": 1.75,
    "tono": (152, 106, 80),
    "fenotipo": {"gender": 1.0, "age": 0.40, "muscle": 0.72, "weight": 0.60, "proportions": 0.60, "height": 0.52, "cupsize": 0.5, "firmness": 0.5,
                 "race": {"asian": 0.97, "caucasian": 0.03, "african": 0.0}},
    "rasgos": {"head-square": 0.75, "head-scale-horiz-incr": 0.25, "chin-width-incr": 0.45, "chin-bones-incr": 0.35, "nose-scale-horiz-incr": 0.35, "nose-hump-decr": 0.3, "nose-point-width-incr": 0.2,
               "mouth-scale-depth-decr": 0.50, "mouth-lowerlip-volume-incr": 0.15, "neck-scale-horiz-incr": 0.35, "neck-scale-depth-incr": 0.20,
               "torso-scale-horiz-incr": 0.35, "torso-vshape-incr": 0.25, "torso-muscle-pectoral-decr": 0.3},
    "lados": {"eye-scale-incr": 0.25, "ear-scale-incr": 0.10, "cheek-bones-incr": 0.25, "lowerarm-muscle-incr": 0.35, "upperarm-shoulder-muscle-decr": 0.35},
    "cara": {
        "apertura": (0.0129, 0.0041, 0.0028, 0.0024), "separa": -0.0021, "oreja": 0.074,
        "volumenes": (("o", 0.049, -0.022, 0.016, 0.012, 0.0014), ("m", 0.046, 0.030, 0.014, 0.018, 0.0016), ("o", 0.026, 0.016, 0.018, 0.007, 0.0012)),
    },
    "ropa": {
        "colores": {"chaqueta": (ANIL, 0.26, 0.14), "cuello": (tuple(0.86 * c for c in ANIL), 0.22, 0.20), "forro": (tuple(0.80 * c for c in CRUDO), 0.12, 0.14), "pantalon": (TIERRA, 0.28, 0.16),
                    "faja": ((0.300, 0.215, 0.150), 0.12, 0.14), "vendas": (HOLLIN, 0.24, 0.16), "cuerda": ((1.0, 1.0, 1.0), 0.05, 0.10),
                    "retal": ((0.120, 0.100, 0.090), 0.16, 0.20), "hilo": (tuple(0.60 * c for c in CRUDO), 0.0, 0.1), "panuelo": (HOLLIN, 0.0, 0.16), "hombrera": (tuple(0.84 * c for c in CRUDO), 0.20, 0.18)},
        "remiendos": ((-0.300, -0.10, 0, 0.15, (0.030, 0.028)), (0.27, 0.0, 0, -0.2, (0.022, 0.020)), (-0.075, -1.0, 0.45, 0.08, (0.026, 0.026)), (0.10, 0.45, 0, 0.1, (0.036, 0.030))),
        # Para que no le roce la vara: a su derecha, dónde y cuánto mide a cada lado.
        "hombrera": (-0.112, 0.043),
        "manga": 0.022,
        "saca": 0.012,
    },
    "panuelo": {
        "orilla": (0.046, 0.042, 0.030, 0.018, 0.009, 0.002, -0.005, -0.032, -0.050, -0.056), "nudo": math.pi, "recoge": 0.10, "bulto": (0.0190, 0.0165, 0.0140),
        "cabos": ((((0.0, 0.0, 0.008), (-0.022, -0.022, 0.016), (-0.044, -0.066, 0.018), (-0.056, -0.118, 0.014)), (0.008, 0.0150, 0.0185, 0.0200, 0.0170), (0.2, 0.2, 1)),
                  (((0.0, 0.0, 0.010), (-0.014, -0.030, 0.022), (-0.020, -0.074, 0.026), (-0.022, -0.104, 0.024)), (0.008, 0.0140, 0.0175, 0.0185, 0.0150), (-0.1, 0.2, 1))),
    },
}
QUIENES = {"douzi": DOUZI, "shitou": SHITOU}
CAIDAS = {s: ((k * 0.262, -0.070, 0.815), Vector((k * 0.10, 0.60, -0.3)).normalized(), 0.10) for s, k in (("Left", 1), ("Right", -1))}


def argumentos():
    p = argparse.ArgumentParser()
    p.add_argument("--quien", choices=QUIENES, required=True)
    p.add_argument("--blend")
    p.add_argument("--glb")
    p.add_argument("--capturas")
    p.add_argument("--solo-cara", action="store_true")
    return p.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])


def recortar_cuerpo(cuerpo, rig):
    """La cabeza, el cuello, los antebrazos con las manos y los pies: lo que deja ver la ropa. El codo sigue por dentro de la manga cada vez más fino: entero se salía al doblarlo, y sin él se veía el brazo cortado."""
    bm = bmesh.new()
    bm.from_mesh(cuerpo.data)

    def ve(p):
        cuello = (p.z > 1.375 and abs(p.x) < 0.115) or (p.z > 1.285 and p.y < 0 and abs(p.x) < 0.080)
        return cuello or p.z < 0.135 or (abs(p.x) > 0.25 and cortesano.en_antebrazo(rig, p) > -0.22)

    bmesh.ops.delete(bm, geom=[f for f in bm.faces if not ve(f.calc_center_median())], context="FACES")
    codo, muneca = v.hueso(rig, "LeftForeArm"), v.hueso(rig, "LeftHand")
    for w in bm.verts:
        t = cortesano.en_antebrazo(rig, w.co)
        if abs(w.co.x) > 0.25 and w.co.z > 0.5 and t < 0.06:
            eje = codo.lerp(muneca, t)
            eje.x = math.copysign(eje.x, w.co.x)
            w.co = w.co.lerp(eje, 0.55 * v.suave(0.06, -0.12, t))
    for f in bm.faces:
        f.material_index = 0
    bm.to_mesh(cuerpo.data)
    bm.free()
    while len(cuerpo.data.materials) > 1:
        cuerpo.data.materials.pop()


def vestido(nombre, quien):
    """El cuerpo, de pie y con los brazos caídos, y la ropa ya caída y cosida."""
    for objeto in list(bpy.data.objects):
        bpy.data.objects.remove(objeto, do_unlink=True)
    cuerpo = base.crear_humana("young_asian_male", "eyebrow012", nombre, quien["fenotipo"], quien["rasgos"], quien["lados"])
    base.fijar_forma(cuerpo)
    rig = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    cortesano.escalar(cortesano.ALTURA_CUELLO / v.hueso(rig, "Neck").z)
    bpy.context.view_layer.update()
    for h in ("LeftArm", "LeftForeArm", "LeftHand", "LeftUpLeg", "LeftLeg", "LeftFoot", "LeftToeBase"):
        print("HUESO", h, [round(q, 3) for q in v.hueso(rig, h)])
    base.arreglar_materiales()
    cortesano.arreglar_mirada()
    sayal.levantar_pies(cuerpo)
    entero = cuerpo.copy()  # Para que la tela choque con el cuerpo completo.
    entero.data = cuerpo.data.copy()
    bpy.context.scene.collection.objects.link(entero)
    recortar_cuerpo(cuerpo, rig)
    postura = {}
    for lado, s in (("Left", 1), ("Right", -1)):
        postura[lado + "Shoulder"] = q = animacion.girar(rig, lado + "Shoulder", (animacion.Y, 7 * s))
        rig.pose.bones[v.H + lado + "Shoulder"].rotation_mode = "QUATERNION"
        rig.pose.bones[v.H + lado + "Shoulder"].rotation_quaternion = q
    bpy.context.view_layer.update()
    postura |= animacion.recoger_manos(rig, CAIDAS, codos=(0.60, 0.60, 1.05), relajada=True, junta=0.5)
    acciones = {"Reposo": animacion.accion(rig, "Reposo", 5.0, animacion.quieta(rig, 2.0), postura)}
    rig.animation_data.action = acciones["Reposo"]
    bpy.context.scene.frame_set(0)
    canamo = sayal.vestir(entero, rig, postura, quien["ropa"])
    sayal.descubrir(cuerpo, *(o for o in bpy.data.objects if o.name == "tunica-tunica" or "filo" in o.name))
    bpy.data.objects.remove(entero, do_unlink=True)
    return cuerpo, rig, acciones, canamo


def poner_cara(cuerpo, rig, cara, suyo):
    rostro.afinar_malla(cuerpo)
    pestañas = next(o for o in bpy.data.objects if "eyelash" in o.name)
    rostro.encuencar([cuerpo, pestañas], rostro.Medidas(cuerpo))
    parpados = rostro.Medidas(cuerpo).parpados()
    rostro.ojos(rig, separa=cara["separa"], tinte=(0.92, 0.38), hunde=rostro.HUNDE_OJO)
    rostro.rasgar_ojos([cuerpo, pestañas], rostro.Medidas(cuerpo), parpados, cara["apertura"], cara["separa"])
    retrato.modelar(cuerpo, rostro.Medidas(cuerpo), cara["volumenes"])
    rostro.esconder_pestañas(pestañas, rostro.Medidas(cuerpo))
    rostro.esculpir(cuerpo, rostro.Medidas(cuerpo), grosor=(0.02, 0.06), ancho=0.02)
    for _ in range(2):
        rostro.cerrar_boca(cuerpo, rostro.Medidas(cuerpo))
    retrato.amoldar([cuerpo, pestañas], rostro.Medidas(cuerpo), suyo)
    return cortesano.craneo(cuerpo)


def cabeza(nombre, quien, cuerpo, rig, canamo):
    suyo = retrato.Retrato(nombre)
    centro = poner_cara(cuerpo, rig, quien["cara"], suyo)
    medidas = rostro.Medidas(cuerpo)
    orilla, eje = sayal.panuelo(cuerpo, rig, centro, medidas, quien["panuelo"] | {"colores": quien["ropa"]["colores"]}, canamo)
    pintar = retrato.pintar(suyo, quien["tono"])
    rostro.hornear(cuerpo, medidas, quien["tono"], orilla, (centro, eje), np.array((0.024, 0.019, 0.017)), pintar, fuerza_relieve=0.8, sombra=0.80,
                   fotos=lambda: (suyo.media, (retrato.de_perfil(suyo, cuerpo, medidas), retrato.de_manos(suyo, cuerpo, rig, palma=True), retrato.de_manos(suyo, cuerpo, rig))))
    return medidas


def aligerar_cuerpo(cuerpo, medidas):
    """La cara se queda como está; manos, pies y nuca, con menos caras: su relieve ya va en la textura."""
    g = cuerpo.vertex_groups.new(name="menos")
    for w in cuerpo.data.vertices:
        cara = w.co.z > medidas.barbilla - 0.02 and w.co.y < medidas.ojo.y + 0.085
        g.add([w.index], 0.0 if cara else 1.0, "REPLACE")
    mod = cuerpo.modifiers.new("menos", "DECIMATE")
    mod.ratio, mod.vertex_group, mod.vertex_group_factor = 0.45, "menos", 1.0
    with bpy.context.temp_override(object=cuerpo, active_object=cuerpo):
        while cuerpo.modifiers[0] != mod:
            bpy.ops.object.modifier_move_up(modifier="menos")
        bpy.ops.object.modifier_apply(modifier="menos")
    cuerpo.vertex_groups.remove(cuerpo.vertex_groups["menos"])


PLANOS = (("cara", 0, 1.585, 1.05, 105, (720, 860)), ("tres-cuartos", 38, 1.585, 1.05, 105, (720, 860)), ("perfil", 90, 1.585, 1.05, 85, (720, 860)), ("nuca", 150, 1.585, 1.05, 85, (720, 860)),
          ("busto", -20, 1.36, 1.5, 70, (800, 900)), ("frente", 0, 0.86, 4.6, 78, (800, 1100)), ("lado", 90, 0.86, 4.6, 78, (800, 1100)), ("espalda", 180, 0.86, 4.6, 78, (800, 1100)), ("dibujo", -14, 0.86, 4.6, 78, (800, 1100)),
          ("faja", 10, 0.95, 1.5, 70, (800, 900)), ("piernas", 20, 0.28, 1.5, 70, (800, 900)), ("mano", -50, 0.90, 1.5, 85, (800, 900)))


def capturar(carpeta, nombre, solo_cara):
    base.estudio()
    escena = bpy.context.scene
    camara = bpy.data.objects.new("camara", bpy.data.cameras.new("camara"))
    escena.collection.objects.link(camara)
    escena.camera = camara
    suelo = bpy.data.meshes.new("suelo")
    suelo.from_pydata([(-3, -3, 0), (3, -3, 0), (3, 3, 0), (-3, 3, 0)], [], [(0, 1, 2, 3)])
    bpy.context.scene.collection.objects.link(bpy.data.objects.new("suelo", suelo))
    for plano, giro, z, lejos, focal, tam in PLANOS[:5] if solo_cara else PLANOS:
        a = math.radians(giro)
        camara.data.lens = focal
        camara.location = (math.sin(a) * lejos, -math.cos(a) * lejos, z + 0.02 * lejos)
        camara.rotation_euler = (Vector((0, 0, z)) - camara.location).to_track_quat("-Z", "Y").to_euler()
        escena.render.resolution_x, escena.render.resolution_y = tam
        escena.render.filepath = os.path.join(os.path.abspath(carpeta), f"{nombre}-{plano}.png")
        bpy.ops.render.render(write_still=True)


def main():
    args = argumentos()
    quien = QUIENES[args.quien]
    cuerpo, rig, acciones, canamo = vestido(args.quien, quien)
    rig.data.pose_position = "REST"  # La cara se mide y se pinta de frente, sin inclinar.
    bpy.context.view_layer.update()
    medidas = cabeza(args.quien, quien, cuerpo, rig, canamo)
    aligerar_cuerpo(cuerpo, medidas)
    rig.data.pose_position = "POSE"
    bpy.context.view_layer.update()
    # La boca está cerrada: los dientes los pone el juego.
    bpy.data.objects.remove(next(o for o in bpy.data.objects if "teeth" in o.name), do_unlink=True)
    for o in bpy.data.objects:  # Al unirlas, las piezas sin color propio quedarían en negro.
        if o.type == "MESH" and "mechon" not in o.data.color_attributes and o != cuerpo:
            capa = o.data.color_attributes.new("mechon", "FLOAT_COLOR", "POINT")
            capa.data.foreach_set("color", np.ones(len(o.data.vertices) * 4, np.float32))
    for o in sorted((o for o in bpy.data.objects if o.type == "MESH"), key=lambda o: o.name):
        o.data.calc_loop_triangles()
        print(f"TRIS {o.name}: {len(o.data.loop_triangles)}")
    base.juntar("vestuario", ("tunica", "pelo"))
    altura = max(w.co.z for w in cuerpo.data.vertices)
    m, k = rostro.Medidas(cuerpo), quien["altura"] / altura  # Para src/boca.ts.
    print(f"ALTURA {altura:.3f}")
    print(f"BOCA y {m.boca * k:.4f}, z {-m.fondo(0, m.boca) * k:.4f}, comisura {m.semiboca * k:.4f}, nariz {m.nariz * k:.4f}, barbilla {m.barbilla * k:.4f}")
    if args.capturas:
        capturar(args.capturas, args.quien, args.solo_cara)
    for objeto in bpy.data.objects:
        if not objeto.parent and objeto.type in ("MESH", "ARMATURE"):
            objeto.scale *= quien["altura"] / altura
    if args.blend:
        bpy.ops.file.pack_all()
        bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(args.blend))
    if args.glb:
        for nombre in ("suelo", "camara"):
            if nombre in bpy.data.objects:
                bpy.data.objects.remove(bpy.data.objects[nombre], do_unlink=True)
        base.exportar(args.glb, 2048, comprimir=True)


if __name__ == "__main__":
    main()
