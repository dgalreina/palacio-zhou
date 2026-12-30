"""La falda de Yun en su cama: sentada en el borde, con los pies en el suelo, y tumbada boca arriba. Lo de encima, como en blender/sentada.py.
Es la cama la que sube hasta ella: así la tela de atrás queda debajo sin que nada la atraviese. Primero tumbada, y de ella sale la otra.
  blender -b --python blender/acostada.py -- --salida carpeta --postura borde|tumbada [--ver foto]
Después, blender/sentada.mjs. Las medidas salen de la ropa de cama de blender/cuarto.py; si cambian, cambiar también src/acostada.ts.
"""
import argparse
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sentada as s

COLCHA, MANTA = 0.455, 0.49  # Alturas: la colcha y, a los pies, la manta doblada.
CADERA_LARGO, MANTA_LARGO = 1.11, (1.68, 2.11)  # Desde la cabecera: su cadera, tumbada, y la manta.
CAMA_LARGO, CAMA_HONDO = 2.30, 1.55
BORDE = np.array((0.57, 0.518))  # Sentada: la cadera, hacia atrás desde donde estaba de pie, y su altura.
FILO = 0.31  # Del sitio en que está de pie al filo de la cama.
TUMBADA = 0.108  # De la articulación de la cadera a la colcha.
DOBLA = 84  # Grados, en la cadera y en la rodilla, sentada en el borde.
SUBE = 70  # Fotogramas que tarda la cama en llegar.


def bloque(x, y, z, canto=0.04):
    bpy.ops.mesh.primitive_cube_add(size=1, location=[sum(k) / 2 for k in (x, y, z)])
    o = bpy.context.object
    o.dimensions = [b - a for a, b in (x, y, z)]
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    b = o.modifiers.new("canto", "BEVEL")
    b.width, b.segments, b.limit_method = canto, 4, "NONE"
    bpy.ops.object.modifier_apply(modifier="canto")
    return s.choca(o, 10)


def piernas(cadera, rodilla, tobillo, punta):
    """Cada punto: cuánto se separa a los lados, hacia atrás y altura."""
    piezas = []
    for lado in (1, -1):
        h, r, t, p = [np.array((q[0] * lado, *q[1:])) for q in (cadera, rodilla, tobillo, punta)]
        piezas += [s.capsula(h, r, 0.092, 0.062), s.capsula(r, t, 0.058, 0.043), s.capsula(t, p, 0.040, 0.026)]
    entre = lambda q, x: np.array((x, *q[1:]))
    piezas.append(s.capsula(entre(cadera, 0), entre(rodilla, 0), 0.080, 0.045))  # Entre muslo y muslo la tela no se hunde.
    piezas.append(s.capsula(entre(cadera, -0.07), entre(cadera, 0.07), 0.098, 0.098))
    return piezas


def doblar(P):
    """De piernas estiradas a sentada: gira lo que hay de la cadera para abajo y, de la rodilla para abajo, lo contrario."""
    cadera, rodilla = np.array(s.DE_PIE), np.array((-0.028, 0.485))
    q = P[:, 1:].copy()
    for eje, grados, desde, hasta in ((rodilla, -DOBLA, 0.09, -0.09), (cadera, DOBLA, 0.06, -0.12)):
        k = np.clip((desde - (P[:, 2] - eje[1])) / (desde - hasta), 0, 1)
        a = np.radians(grados) * k * k * (3 - 2 * k)
        y, z = (q - eje).T
        q = np.c_[y * np.cos(a) + z * np.sin(a), -y * np.sin(a) + z * np.cos(a)] + eje
    return np.c_[P[:, 0], q + BORDE - cadera]


def borde(Q, F, T):
    """Sale de la falda tumbada, `T`: se le doblan las piernas y la cama sube otra vez hasta ella."""
    s.BAJA = np.array((0, BORDE[0] - s.DE_PIE[0], BORDE[1] - s.DE_PIE[1]))
    rodilla, tobillo, punta = (doblar(np.array([(0.085, *q)]))[0] for q in ((-0.028, 0.485), (0.0, 0.075), (-0.125, 0.030)))
    print("PIERNA", rodilla.round(3), tobillo.round(3), punta.round(3))
    piernas((0.085, *BORDE), rodilla, tobillo, punta)
    s.capsula((0, BORDE[0], BORDE[1] + 0.09), (0, BORDE[0], BORDE[1] + 0.21), 0.105, 0.098)
    x = (-CADERA_LARGO, CAMA_LARGO - CADERA_LARGO)
    cama = [bloque(x, (FILO - 0.02, FILO + CAMA_HONDO), (0, COLCHA)), bloque([k - CADERA_LARGO for k in MANTA_LARGO], (FILO - 0.035, FILO + CAMA_HONDO), (0.2, MANTA), 0.015)]
    subir(cama, 0.14, 40)
    bpy.ops.mesh.primitive_plane_add(size=6)
    s.choca(bpy.context.object, 12, 0.003)
    bpy.context.view_layer.update()
    *_, e, n = s.rumbos(Q, F)
    W = np.clip((Q[:, 2] - s.MONTA) / 0.05, 0, 1)
    ini = doblar(T)
    ini[:, 2] = np.maximum(ini[:, 2], 0.012)
    return s.dejar_caer(Q, F, ini, W, 105), W, e, n


def subir(cama, desde, hasta):
    for o in cama:
        z = o.location.z
        for f, k in ((1, desde), (hasta, 0)):
            o.location.z = z - k
            o.keyframe_insert("location", index=2, frame=f)


def tumbada(Q, F):
    """Se hace en la cama de verdad y se devuelve como si estuviera de pie: de girarla se encarga el juego."""
    s.BAJA = np.zeros(3)
    h = np.array((0, *s.DE_PIE))
    # Su izquierda, al fondo de la cama; su frente, arriba; su cabeza, a la cabecera.
    gira = lambda P: np.c_[-(P[:, 2] - h[2]), P[:, 0], -(P[:, 1] - h[1]) + COLCHA + TUMBADA]
    vuelve = lambda P: np.c_[P[:, 1], h[1] - (P[:, 2] - COLCHA - TUMBADA), h[2] - P[:, 0]]
    alza = lambda q: gira(np.array([q]))[0]
    huesos = [(0.085, *s.DE_PIE), (0.085, -0.028, 0.485), (0.075, 0.018, 0.072), (0.085, -0.075, -0.045)]
    piezas = []
    for lado in (1, -1):
        c, r, t, p = [alza((q[0] * lado, *q[1:])) for q in huesos]
        piezas += [s.capsula(c, r, 0.088, 0.062), s.capsula(r, t, 0.058, 0.043), s.capsula(t, p, 0.040, 0.026)]
    piezas.append(s.capsula(alza((0, *huesos[0][1:])), alza((0, *huesos[1][1:])), 0.078, 0.045))
    piezas.append(s.capsula(alza((-0.07, *huesos[0][1:])), alza((0.07, *huesos[0][1:])), 0.095, 0.095))
    # Las piernas miran hacia +x en Blender: la cama va de la cabecera, atrás, a los pies.
    x = (-CADERA_LARGO, CAMA_LARGO - CADERA_LARGO)
    fondo = 0.73
    cama = [bloque(x, (-fondo - 0.02, CAMA_HONDO - fondo), (-0.3, COLCHA)), bloque([k - CADERA_LARGO for k in MANTA_LARGO], (-fondo - 0.03, CAMA_HONDO - fondo), (-0.3, MANTA), 0.015)]
    ini = gira(Q)
    subir(cama, COLCHA - ini[:, 2].min() + 0.03, SUBE)
    bpy.context.view_layer.update()
    *_, e, n = s.rumbos(Q, F)
    W = np.clip((Q[:, 2] - s.MONTA) / 0.05, 0, 1)
    return vuelve(s.dejar_caer(Q, F, ini, W, SUBE + 60)), W, e, n


def ver(R, F, foto, postura):
    o = s.malla("vista", R, F)
    for otro in s.escena.collection.objects:
        otro.hide_render = otro is not o
    for q in o.data.polygons:
        q.use_smooth = True
    m = bpy.data.materials.new("seda")
    m.diffuse_color = (0.6, 0.12, 0.1, 1)
    o.data.materials.append(m)
    s.escena.render.engine = "BLENDER_WORKBENCH"
    s.escena.display.shading.show_cavity = True
    s.escena.render.resolution_x, s.escena.render.resolution_y = 700, 700
    c = R.mean(0)
    for k, d in enumerate(((0.3, -2.2, 0.6), (2.2, -0.2, 0.3), (0.2, 2.2, 0.2), (1.0, -1.4, 1.5))):
        cam = bpy.data.objects.new("c", bpy.data.cameras.new("c"))
        s.escena.collection.objects.link(cam)
        cam.location = Vector(c) + Vector(d)
        cam.rotation_euler = (-Vector(d)).to_track_quat("-Z", "Y").to_euler()
        s.escena.camera, s.escena.render.filepath = cam, f"{foto}-{postura}-{k}.png"
        bpy.ops.render.render(write_still=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--salida", required=True)
    ap.add_argument("--postura", choices=("borde", "tumbada"), required=True)
    ap.add_argument("--ver")
    ap.add_argument("--vestir", action="store_true", help="La falda ya cayó: solo rehace lo que lleva encima.")
    a = ap.parse_args(sys.argv[sys.argv.index("--") + 1:])
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=os.path.join(s.RAIZ, "public/modelos/yun.glb"))
    s.escena = bpy.context.scene
    ropa = bpy.data.objects["vestuario"]
    todos, repite, Q, F = s.pieza(ropa, "falda")
    caida = lambda postura: os.path.join(a.salida, f"{postura}.npy")
    if a.vestir:
        R = np.load(caida(a.postura))
        s.BAJA = np.array((0, BORDE[0] - s.DE_PIE[0], BORDE[1] - s.DE_PIE[1])) if a.postura == "borde" else np.zeros(3)
    else:
        R, W, e, n = tumbada(Q, F) if a.postura == "tumbada" else borde(Q, F, np.load(caida("tumbada")))
        for _ in range(2):
            media = np.c_[[np.bincount(e[:, 0], R[e[:, 1], k], len(R)) for k in range(3)]].T / n[:, None]
            R += (media - R) * 0.35 * (1 - W)[:, None]
        os.makedirs(a.salida, exist_ok=True)
        np.save(caida(a.postura), R)
    e = np.array(F)[:, [0, 1, 1, 2, 2, 0]].reshape(-1, 2)
    largo = np.linalg.norm(R[e[:, 0]] - R[e[:, 1]], axis=1) / np.maximum(np.linalg.norm(Q[e[:, 0]] - Q[e[:, 1]], axis=1), 1e-6)
    print("FALDA", a.postura, "caja", R.min(0).round(3), R.max(0).round(3), "estira p50/p95/max", np.percentile(largo, (50, 95, 100)).round(2))
    s.guardar(a.salida, a.postura, s.vestir(ropa, todos, repite, Q, F, R, plegada=True))
    if a.ver:
        ver(R, F, a.ver, a.postura)


if __name__ == "__main__":
    main()
