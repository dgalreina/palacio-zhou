"""Genera a Shen, el escriba de los sellos: 45 años, túnica negra hasta la rodilla y sombrero lacado de funcionario
(referencias/funcionario-dibujo.png). Comparte con Dan y con la protagonista el cuerpo, la caída de la tela y la piel.

Uso (Blender 5.3 con el complemento MPFB y sus paquetes de recursos):
  blender --background --python blender/funcionario.py -- [--blend SALIDA]
      [--glb SALIDA] [--capturas CARPETA] [--solo-cara]
"""
import os
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import animacion
import barba
import cortesano
import protagonista as base
import retrato
import rostro
import telas
import tocado
import toga
import vestuario as v
import veterano

FENOTIPO = {
    "gender": 1.0,
    "age": 0.62,
    "muscle": 0.46,
    "weight": 0.52,
    "proportions": 0.72,
    "height": 0.56,
    "cupsize": 0.5,
    "firmness": 0.5,
    "race": {"asian": 0.96, "caucasian": 0.04, "african": 0.0},
}
RASGOS = {
    "head-rectangular": 0.55,
    "head-square": 0.20,
    "head-scale-horiz-decr": 0.12,
    "head-scale-vert-incr": 0.15,
    "chin-width-incr": 0.18,
    "chin-bones-incr": 0.10,
    "chin-prominent-incr": 0.15,
    "nose-scale-horiz-incr": 0.35,
    "nose-width3-incr": 0.45,
    "nose-point-width-incr": 0.40,
    "nose-volume-incr": 0.25,
    "nose-greek-incr": 0.15,
    "nose-point-up": 0.10,
    "nose-hump-decr": 0.3,
    "mouth-scale-vert-decr": 0.35,
    "mouth-scale-horiz-incr": 0.10,
    "mouth-lowerlip-volume-incr": 0.25,
    "torso-scale-horiz-decr": 0.30,
    "torso-muscle-pectoral-decr": 1.0,
    "torso-muscle-dorsi-decr": 0.7,
}
LADOS = {"eye-scale-incr": 0.55, "eye-corner2-up": 0.05, "cheek-bones-incr": 0.7, "cheek-volume-decr": 0.25, "ear-scale-incr": 0.25,
         "upperarm-scale-horiz-decr": 0.5, "upperarm-scale-depth-decr": 0.3, "upperarm-shoulder-muscle-decr": 1.0}
TONO = (182, 128, 99)  # Piel de quien va y viene a pie.
PIEL = "middleage_asian_male"
ALTURA = 1.74
NEGRO = (0.026, 0.022, 0.021)


def poner_cara(cuerpo, rig, suyo):
    """La cara, medida y pintada de frente. Devuelve el centro de la cabeza."""
    rostro.afinar_malla(cuerpo)
    pestañas = next(o for o in bpy.data.objects if "eyelash" in o.name)
    rostro.encuencar([cuerpo, pestañas], rostro.Medidas(cuerpo))
    parpados = rostro.Medidas(cuerpo).parpados()
    rostro.ojos(rig, separa=veterano.SEPARA, tinte=(0.78, 0.66), hunde=rostro.HUNDE_OJO)
    rostro.rasgar_ojos([cuerpo, pestañas], rostro.Medidas(cuerpo), parpados, veterano.APERTURA, veterano.SEPARA)
    veterano.envejecer(cuerpo, rostro.Medidas(cuerpo))
    rostro.esconder_pestañas(pestañas, rostro.Medidas(cuerpo))
    rostro.esculpir(cuerpo, rostro.Medidas(cuerpo), grosor=(-0.10, 0.02), ancho=0.06)
    for _ in range(2):
        rostro.cerrar_boca(cuerpo, rostro.Medidas(cuerpo))
    retrato.amoldar([cuerpo, pestañas], rostro.Medidas(cuerpo), suyo)
    return cortesano.craneo(cuerpo)


def recortar_cuerpo(cuerpo, rig):
    """La cabeza, el cuello y del antebrazo a las manos, que solo se ven al separarlas."""
    bm = bmesh.new()
    bm.from_mesh(cuerpo.data)
    ve = lambda p: (p.z > 1.375 and abs(p.x) < 0.115) or (p.z > 1.30 and p.y < 0 and abs(p.x) < 0.075) or (abs(p.x) > 0.25 and cortesano.en_antebrazo(rig, p) > 0.97)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if not ve(f.calc_center_median())], context="FACES")
    for f in bm.faces:
        f.material_index = 0
    bm.to_mesh(cuerpo.data)
    bm.free()
    while len(cuerpo.data.materials) > 1:
        cuerpo.data.materials.pop()


def encoger_cabeza(k=0.055, cuello=Vector((0, -0.005, 1.424))):
    """La cabeza se modela con las medidas de siempre y al final se ajusta al cuerpo: en el dibujo es pequeña."""
    for o in bpy.data.objects:
        if o.type == "MESH" and not o.name.startswith("tunica"):
            for w in o.data.vertices:
                p = o.matrix_world @ w.co
                w.co = o.matrix_world.inverted() @ (cuello + (p - cuello) * (1 - k * v.suave(1.385, 1.44, p.z)))


def vestido():
    """El cuerpo, con las manos juntas ante el vientre y la ropa ya caída y cosida."""
    for objeto in list(bpy.data.objects):
        bpy.data.objects.remove(objeto, do_unlink=True)
    cuerpo = base.crear_humana(PIEL, "eyebrow012", "funcionario", FENOTIPO, RASGOS, LADOS)
    base.fijar_forma(cuerpo)
    rig = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    cortesano.escalar(cortesano.ALTURA_CUELLO / v.hueso(rig, "Neck").z)
    bpy.context.view_layer.update()
    base.arreglar_materiales()
    cortesano.arreglar_mirada()
    entero = cuerpo.copy()  # Para que la tela choque con el cuerpo completo.
    entero.data = cuerpo.data.copy()
    bpy.context.scene.collection.objects.link(entero)
    recortar_cuerpo(cuerpo, rig)
    manos = {g.index for g in entero.vertex_groups if "Hand" in g.name}  # Cada mano iría dentro de la otra manga y estorbaría a la tela.
    bm = bmesh.new()
    bm.from_mesh(entero.data)
    sobra = {w.index for w in entero.data.vertices if sum(g.weight for g in w.groups if g.group in manos) > 0.7}
    bmesh.ops.delete(bm, geom=[w for w in bm.verts if w.index in sobra], context="VERTS")
    bm.to_mesh(entero.data)
    bm.free()
    postura = {}
    for lado, s in (("Left", 1), ("Right", -1)):  # Hombros caídos: sin esto quedan de percha.
        postura[lado + "Shoulder"] = q = animacion.girar(rig, lado + "Shoulder", (animacion.Y, 9 * s))
        rig.pose.bones[v.H + lado + "Shoulder"].rotation_mode = "QUATERNION"
        rig.pose.bones[v.H + lado + "Shoulder"].rotation_quaternion = q
    bpy.context.view_layer.update()
    postura |= animacion.recoger_manos(rig, {"Left": ((0.058, -0.187, 0.995), -animacion.Z), "Right": ((-0.058, -0.187, 0.995), -animacion.Z)}, codos=(0.95, 0.10, 1.05), junta=0.6)
    acciones = {"Reposo": animacion.accion(rig, "Reposo", 5.0, animacion.quieta(rig, animacion.JUNTA), postura)}
    acciones["Separadas"] = animacion.accion(rig, "Separadas", 5.0, animacion.quieta(rig, animacion.JUNTA), postura | toga.separadas(rig))
    rig.animation_data.action = acciones["Reposo"]
    bpy.context.scene.frame_set(0)
    prendas = toga.vestir(entero, rig, postura)
    bpy.data.objects.remove(entero, do_unlink=True)
    return cuerpo, rig, acciones, prendas


def main():
    args = base.argumentos()
    cuerpo, rig, acciones, _ = vestido()
    rig.data.pose_position = "REST"  # La cara se mide y se pinta de frente, sin inclinar.
    bpy.context.view_layer.update()
    suyo = retrato.Retrato("shen")
    centro = poner_cara(cuerpo, rig, suyo)
    medidas = rostro.Medidas(cuerpo)
    barba.crecer(cuerpo, rig, medidas, veterano.Barba)
    orejas = tocado.Orejas(cuerpo, medidas.ojo)
    base_mono, casco = tocado.peinar(cuerpo, rig, centro, orejas)
    rostro.hornear(cuerpo, medidas, TONO, casco[0], (centro, tocado.EJE), np.array(NEGRO), retrato.pintar(suyo, TONO, frente=0.17), fuerza_relieve=1.0, hebras=0.007, sombra=0.94, libre=orejas.es,
                   fotos=lambda: (suyo.media, (retrato.de_perfil(suyo, cuerpo, medidas), retrato.de_manos(suyo, cuerpo, rig, palma=True), retrato.de_manos(suyo, cuerpo, rig))))
    tocado.cabellera(rig, centro, casco, base_mono)
    tocado.cordon(rig, medidas.piel, casco, centro, medidas, tocado.sombrero(rig, base_mono))
    encoger_cabeza()
    rig.data.pose_position = "POSE"
    bpy.context.view_layer.update()
    # La boca está cerrada: los dientes los pone el juego.
    bpy.data.objects.remove(next(o for o in bpy.data.objects if "teeth" in o.name), do_unlink=True)
    for o in bpy.data.objects:  # Al unirlas, las piezas sin color propio quedarían en negro.
        if o.type == "MESH" and "mechon" not in o.data.color_attributes and o != cuerpo:
            capa = o.data.color_attributes.new("mechon", "FLOAT_COLOR", "POINT")
            capa.data.foreach_set("color", np.ones(len(o.data.vertices) * 4, np.float32))
    base.juntar("vestuario", ("tunica", "pelo", "horquilla"))
    altura = max(w.co.z for w in cuerpo.data.vertices)
    m, k = rostro.Medidas(cuerpo), ALTURA / altura  # Para src/boca.ts.
    print(f"BOCA y {m.boca * k:.4f}, z {-m.fondo(0, m.boca) * k:.4f}, comisura {m.semiboca * k:.4f}, nariz {m.nariz * k:.4f}, barbilla {m.barbilla * k:.4f}")
    if args.capturas:
        base.estudio()
        base.capturar(args.capturas, "shen", altura, args.solo_cara, rig, acciones)
    for objeto in bpy.data.objects:
        if not objeto.parent and objeto.type in ("MESH", "ARMATURE"):
            objeto.scale *= ALTURA / altura
    if args.blend:
        bpy.ops.file.pack_all()
        bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(args.blend))
    if args.glb:
        base.exportar(args.glb, 4096, comprimir=True)


if __name__ == "__main__":
    main()
