"""Construye la mitad oeste del palacio sobre las medidas de src/plano.ts y calcula su luz.

La mitad este es su reflejo, y lo pone el juego.

Uso:
  node blender/plano.mjs
  blender --background --python blender/palacio.py -- --salida public/modelos
      [--muestras N] [--mapa LADO] [--blend SALIDA] [--otro 2|3|5]

Genera palacio.glb, cielo-velo.webp y, de cada momento del día, su palacio-luz (luz indirecta).
Con --otro N, uno de los otros palacios (src/palacio2.ts, palacio3.ts, palacio5.ts):
palacioN.glb, sin dibujos, que los toma el juego del nuestro, y palacioN-luz.webp.
Coordenadas de trabajo: las del juego (Y arriba, norte -Z); se pasan a Blender
al crear cada malla.
"""
import argparse
import json
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Vector

AQUI = os.path.dirname(os.path.abspath(__file__))

# La luz de cada momento del día es la misma que usa el juego (src/hora.ts).
with open(os.path.join(AQUI, "../src/horas.json"), encoding="utf-8") as _f:
    HORAS = json.load(_f)
JUNTO_A_PARED = 0.4
# El nº 3 solo se ve por fuera y casi siempre de lejos: menos caras en lo que se repite.
LIGERO = "--otro" in sys.argv

CANDIL = 0.5  # fuerza de los candiles de pared respecto a las lámparas de pie

# Metros que cubre cada repetición de la textura.
TEXTURAS = {
    "tierra": (2.6, 0.95), "tapial": (2.4, 0.95), "revoque": (2.2, 0.9), "madera": (1.3, 0.7), "laca": (1.2, 0.42),
    "losas": (2.2, 0.85), "ladrillo": (1.6, 0.72), "piedra": (1.0, 0.8), "peldano": (1.3, 0.7), "cantos": (1.1, 0.75),
    "piso": (2.6, 0.85), "cinabrio": (2.6, 0.42), "herraje": (0.42, 0.4), "friso": (1.0, 0.4),
    # Estas llevan sus UV a medida.
    "estera": (0.6, 0.9), "mural": (1.0, 0.9), "seda": (0.5, 0.55), "placa": (1.0, 0.4), "canal": (1.0, 0.85), "cobija": (1.0, 0.8), "disco": (1.0, 0.8),
}


class Obra:
    """Acumula caras por material para crear una sola malla."""

    def __init__(self, nombre):
        self.nombre = nombre
        self.vertices, self.caras, self.uvs, self.materiales, self.lisas = [], [], [], [], []

    def cara(self, material, puntos, uvs, lisa=False):
        n = len(self.vertices)
        self.vertices += [(p[0], -p[2], p[1]) for p in puntos]
        self.caras.append(tuple(range(n, n + len(puntos))))
        self.uvs.append(uvs)
        self.materiales.append(material)
        self.lisas.append(lisa)

    def caja(self, material, x, y, z, sin=(), encima=None):
        """Caja con textura a escala real; `sin` omite caras: x- x+ y- y+ z- z+."""
        (x0, x1), (y0, y1), (z0, z1) = x, y, z
        lados = [x1 - x0, y1 - y0, z1 - z0]
        largo = lados.index(max(lados))
        for eje in range(3):
            u, v = [k for k in range(3) if k != eje]
            # La veta (la V de la textura) sigue el lado largo de la pieza.
            if material in ("madera", "laca"):
                if largo == u:
                    u, v = v, u
            elif v != 1 and u == 1:
                u, v = v, u
            for signo in (0, 1):
                if "xyz"[eje] + "-+"[signo] in sin:
                    continue
                minimo, maximo = (x0, y0, z0), (x1, y1, z1)
                esquinas = []
                for a, b in ((0, 0), (1, 0), (1, 1), (0, 1)):
                    p = [0, 0, 0]
                    p[eje] = (minimo, maximo)[signo][eje]
                    p[u] = (minimo, maximo)[a][u]
                    p[v] = (minimo, maximo)[b][v]
                    esquinas.append(tuple(p))
                normal = (Vector(esquinas[1]) - Vector(esquinas[0])).cross(Vector(esquinas[3]) - Vector(esquinas[0]))
                if (normal[eje] > 0) != (signo == 1):
                    esquinas.reverse()
                mat = encima if encima and eje == 1 and signo == 1 else material
                paso = TEXTURAS.get(mat, (1, 1))[0]
                desfase = (x0 * 0.37 + z0 * 0.61) % 1 if material in ("madera", "laca") else 0
                self.cara(mat, esquinas, [(p[u] / paso + desfase, p[v] / paso) for p in esquinas])

    def torno(self, material, centro, perfil, lados=20, desde=0.0, chafa=1.0):
        """Superficie de revolución; `perfil` es una lista de (radio, altura). `chafa` la aplasta de delante atrás."""
        cx, cy, cz = centro
        paso = TEXTURAS.get(material, (1, 1))[0]
        largo = [0.0]
        for (r0, h0), (r1, h1) in zip(perfil, perfil[1:]):
            largo.append(largo[-1] + math.hypot(r1 - r0, h1 - h0))
        radio = max(r for r, _ in perfil)
        for i in range(len(perfil) - 1):
            for k in range(lados):
                a, b = (2 * math.pi * (k + d) / lados + desde for d in (0, 1))
                (r0, h0), (r1, h1) = perfil[i], perfil[i + 1]
                pts = [(cx + r * math.cos(g), cy + h, cz + r * math.sin(g) * chafa)
                       for r, h, g in ((r0, h0, b), (r0, h0, a), (r1, h1, a), (r1, h1, b))]
                u = lambda g: g * radio / paso
                uv = [(u(b), largo[i] / paso), (u(a), largo[i] / paso), (u(a), largo[i + 1] / paso), (u(b), largo[i + 1] / paso)]
                if r0 < 1e-5:
                    pts, uv = pts[1:], uv[1:]
                elif r1 < 1e-5:
                    pts, uv = pts[:3], uv[:3]
                self.cara(material, pts, uv, True)

    def antes_de_unir(self, malla):
        """Para quien herede: aquí las caras siguen en el orden en que se hicieron."""

    def objeto(self, materiales):
        malla = bpy.data.meshes.new(self.nombre)
        malla.from_pydata(self.vertices, [], self.caras)
        capa = malla.uv_layers.new(name="UVMap")
        capa.data.foreach_set("uv", [c for cara in self.uvs for uv in cara for c in uv])
        self.antes_de_unir(malla)
        nombres = sorted(set(self.materiales))
        for n in nombres:
            malla.materials.append(materiales[n])
        malla.polygons.foreach_set("material_index", [nombres.index(m) for m in self.materiales])
        malla.polygons.foreach_set("use_smooth", self.lisas)
        objeto = bpy.data.objects.new(self.nombre, malla)
        bpy.context.scene.collection.objects.link(objeto)
        bpy.context.view_layer.objects.active = objeto
        objeto.select_set(True)
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.mesh.remove_doubles(threshold=0.0002)
        bpy.ops.object.mode_set(mode="OBJECT")
        objeto.select_set(False)
        return objeto


# --- Materiales -------------------------------------------------------------


def crear_materiales():
    mats = {}
    for nombre, (_, rugosidad) in TEXTURAS.items():
        mat = bpy.data.materials.new(nombre)
        mat.use_nodes = True
        nodos, enlaces = mat.node_tree.nodes, mat.node_tree.links
        bsdf = nodos["Principled BSDF"]
        color = nodos.new("ShaderNodeTexImage")
        color.image = bpy.data.images.load(os.path.join(AQUI, "texturas", f"{nombre}-color.jpg"), check_existing=True)
        normal = nodos.new("ShaderNodeTexImage")
        normal.image = bpy.data.images.load(os.path.join(AQUI, "texturas", f"{nombre}-normal.jpg"), check_existing=True)
        normal.image.colorspace_settings.name = "Non-Color"
        mapa = nodos.new("ShaderNodeNormalMap")
        enlaces.new(color.outputs["Color"], bsdf.inputs["Base Color"])
        enlaces.new(normal.outputs["Color"], mapa.inputs["Color"])
        enlaces.new(mapa.outputs["Normal"], bsdf.inputs["Normal"])
        bsdf.inputs["Roughness"].default_value = rugosidad
        bsdf.inputs["Metallic"].default_value = 0.6 if nombre in ("herraje", "placa") else 0
        mats[nombre] = mat
    for nombre, color, rugosidad, metal in (
        ("bronce", (0.20, 0.17, 0.10), 0.48, 0.75), ("negro", (0.02, 0.014, 0.012), 0.4, 0),
        ("oro", (0.42, 0.24, 0.07), 0.45, 0.3),
        ("llama", (1.0, 0.55, 0.15), 1, 0),
    ):
        mat = bpy.data.materials.new(nombre)
        mat.use_nodes = True
        bsdf = mat.node_tree.nodes["Principled BSDF"]
        bsdf.inputs["Base Color"].default_value = (*color, 1)
        bsdf.inputs["Roughness"].default_value = rugosidad
        bsdf.inputs["Metallic"].default_value = metal
        if nombre == "llama":
            bsdf.inputs["Emission Color"].default_value = (1.0, 0.42, 0.09, 1)
            bsdf.inputs["Emission Strength"].default_value = 6
        mats[nombre] = mat
    return mats


# --- Piezas -----------------------------------------------------------------


def caja_eje(obra, material, eje, largo, alto, grueso, **resto):
    """Caja descrita por su eje: `largo` a lo largo de él y `grueso` de través."""
    obra.caja(material, *((largo, alto, grueso) if eje == "x" else (grueso, alto, largo)), **resto)


def gang(obra, eje, centro, alto, grueso, medio=0.17):
    """Forro de bronce de una viga, con dientes en punta a los dos lados, como los de Yongcheng."""
    e = 0.012
    y0, y1, g0, g1 = alto[0] - e, alto[1] + e, grueso[0] - e, grueso[1] + e
    diente = (y1 - y0) * 0.62
    # El dibujo, con su borde, ocupa justo la placa; los dientes y el canto usan la parte lisa de la textura.
    liso = lambda u, v: (0.80 + 0.17 * u, v)
    s0, s1 = centro - medio, centro + medio
    abajo = [(s0, y0, g0), (s1, y0, g0), (s1, y0, g1), (s0, y0, g1)]
    if eje == "z":
        abajo = [(g, y, s) for s, y, g in abajo][::-1]
    obra.cara("placa", abajo, [liso(0, 0), liso(1, 0), liso(1, 1), liso(0, 1)])
    for g, cara in ((g0, -1), (g1, 1)):
        pts, uv = [(s0, y0), (s1, y0), (s1, y1), (s0, y1)], [(0, 0), (0.75, 0), (0.75, 1), (0, 1)]
        tres = [(u, v, g) if eje == "x" else (g, v, u) for u, v in pts]
        n = (Vector(tres[1]) - Vector(tres[0])).cross(Vector(tres[2]) - Vector(tres[0]))
        if n[2 if eje == "x" else 0] * cara < 0:
            tres, uv = tres[::-1], uv[::-1]
        obra.cara("placa", tres, uv)
        for lado in (-1, 1):
            for k in range(3):
                a, b = y0 + (y1 - y0) * k / 3, y0 + (y1 - y0) * (k + 1) / 3
                s = centro + lado * medio
                pts = [(s, a), (s, b), (s + lado * diente, (a + b) / 2)]
                tres = [(u, v, g) if eje == "x" else (g, v, u) for u, v in pts]
                n = (Vector(tres[1]) - Vector(tres[0])).cross(Vector(tres[2]) - Vector(tres[0]))
                if n[2 if eje == "x" else 0] * cara < 0:
                    tres = tres[::-1]
                obra.cara("placa", tres, [liso(0, 0), liso(0, 1), liso(1, 0.5)])


def cinta(obra, eje, largo, alto, g, cara):
    """Franja pintada: el dibujo ocupa justo el alto y se repite a lo largo."""
    (a, b), (y0, y1) = largo, alto
    paso = 8 * (y1 - y0)
    pts = [(a, y0), (b, y0), (b, y1), (a, y1)]
    tres = [(u, v, g) if eje == "x" else (g, v, u) for u, v in pts]
    uvs = [(u / paso, (v - y0) / (y1 - y0)) for u, v in pts]
    n = (Vector(tres[1]) - Vector(tres[0])).cross(Vector(tres[2]) - Vector(tres[0]))
    if n[2 if eje == "x" else 0] * cara < 0:
        tres, uvs = tres[::-1], uvs[::-1]
    obra.cara("friso", tres, uvs)


def viga_pintada(obra, eje, largo, alto, grueso, herrajes=()):
    """Viga de madera con las dos caras pintadas y forros de bronce."""
    caja_eje(obra, "madera", eje, largo, alto, grueso)
    cinta(obra, eje, largo, alto, grueso[0] - 0.004, -1)
    cinta(obra, eje, largo, alto, grueso[1] + 0.004, 1)
    for c in herrajes:
        gang(obra, eje, c, alto, grueso)


def reparte(a, b, paso):
    n = max(1, round((b - a) / paso))
    return [a + (b - a) * k / n for k in range(n + 1)]


def columna(base, alero, p):
    x, z, y0, y1 = (p["x0"] + p["x1"]) / 2, (p["z0"] + p["z1"]) / 2, p["y0"], p["y1"]
    r, alto = (p["x1"] - p["x0"]) / 2, y1 - y0
    fina = r < 0.2
    # Las de las galerías van sin mapa de luz: son muchas y pequeñas.
    obra, lados = (alero, 9 if LIGERO else 14) if fina else (base, 20)
    obra.torno("piedra", (x, y0, z), [(r + 0.16, 0), (r + 0.15, 0.07), (r + 0.05, 0.13), (r - 0.05, 0.14)], lados)
    if fina:
        obra.torno("laca", (x, y0, z), [(r, 0.1), (r * 0.9, alto - 0.36)], lados)
        c = y1 - 0.40
        alero.torno("herraje", (x, y0, z), [(r + 0.012, alto - 0.62), (r + 0.012, alto - 0.42)], lados)
        alero.caja("negro", (x - 0.2, x + 0.2), (c, c + 0.1), (z - 0.2, z + 0.2))
        return
    # El capitel y sus brazos quedan bajo las vigas que se cruzan encima.
    viga = 0.34
    alto, y1 = alto - viga, y1 - viga
    base.torno("laca", (x, y0, z), [(r, 0.1), (r * 1.01, 1.4), (r * 0.94, alto - 1.2), (r * 0.86, alto - 0.42)])
    c = y1 - 0.42
    alero.caja("negro", (x - 0.24, x + 0.24), (c, c + 0.14), (z - 0.24, z + 0.24))
    for dx, dz in ((0.72, 0.085), (0.085, 0.72)):
        alero.caja("laca", (x - dx, x + dx), (c + 0.14, c + 0.29), (z - dz, z + dz))
    for dx, dz in ((0, 0), (0.6, 0), (-0.6, 0), (0, 0.6), (0, -0.6)):
        alero.caja("negro", (x + dx - 0.12, x + dx + 0.12), (c + 0.29, y1), (z + dz - 0.12, z + dz + 0.12))


def celosia(alero, p, suelo):
    """Dintel calado: vigas arriba y abajo y rejilla entre ellas."""
    a_lo_largo = "x" if p["x1"] - p["x0"] > p["z1"] - p["z0"] else "z"
    medio = (p["z0"] + p["z1"]) / 2 if a_lo_largo == "x" else (p["x0"] + p["x1"]) / 2
    inicio, fin = p[a_lo_largo + "0"], p[a_lo_largo + "1"]

    def barra(material, largo, alto, fondo):
        grueso = (medio - fondo, medio + fondo)
        alero.caja(material, *((largo, alto, grueso) if a_lo_largo == "x" else (grueso, alto, largo)))

    y0, y1 = p["y0"], p["y1"]
    barra("madera", (inicio, fin), (y0, y0 + 0.24), 0.27)
    barra("madera", (inicio, fin), (y1 - 0.2, y1), 0.25)
    n = round((fin - inicio) / 0.17)
    for k in range(1, n):
        c = inicio + (fin - inicio) * k / n
        barra("laca", (c - 0.02, c + 0.02), (y0 + 0.24, y1 - 0.2), 0.03)
    for h in (0.30, 0.5, 0.70):
        c = y0 + 0.24 + (y1 - y0 - 0.44) * h
        barra("laca", (inicio, fin), (c - 0.02, c + 0.02), 0.035)
    eje = a_lo_largo
    for g, cara in ((medio - 0.274, -1), (medio + 0.274, 1)):
        cinta(alero, eje, (inicio, fin), (y0 + 0.01, y0 + 0.23), g, cara)
    for c in (inicio + 0.2, (inicio + fin) / 2, fin - 0.2):
        gang(alero, eje, c, (y0, y0 + 0.24), (medio - 0.27, medio + 0.27), 0.13)
    # Jambas de la puerta.
    for c in (inicio + 0.07, fin - 0.07):
        barra("madera", (c - 0.07, c + 0.07), (suelo, y0), 0.28)


def mural(obra, eje, centro, cara, fuera, y, ancho, escena, volver):
    """Una escena pintada en la pared. `fuera`: hacia dónde mira la cara; `volver`: el cortejo va a la izquierda."""
    alto = ancho / 1.5
    # La derecha de quien la mira de frente.
    derecha = fuera if eje == "x" else -fuera
    a, b = centro - derecha * ancho / 2, centro + derecha * ancho / 2
    pts = [(a, y), (b, y), (b, y + alto), (a, y + alto)]
    u, v = (escena % 2) / 2, 0.5 - (escena // 2) / 2
    uvs = [(u + p * 0.5, v + q * 0.5) for p, q in ((0, 0), (1, 0), (1, 1), (0, 1))]
    if volver:
        uvs = [uvs[1], uvs[0], uvs[3], uvs[2]]
    g = cara + fuera * 0.006
    obra.cara("mural", [(s, h, g) if eje == "x" else (g, h, s) for s, h in pts], uvs)


def muro(base, alero, p, salon):
    x, y, z = (p["x0"], p["x1"]), (p["y0"], p["y1"]), (p["z0"], p["z1"])
    if max(x[1] - x[0], z[1] - z[0]) < 0.6:
        # Lo que queda entre una puerta y la esquina es solo un poste.
        base.caja("madera", (x[0] - 0.03, x[1] + 0.03), y, (z[0] - 0.03, z[1] + 0.03), sin=("y-", "y+"))
        return
    base.caja("revoque", x, y, z, sin=("y-", "y+"))
    # Postes de madera a la vista y zócalo.
    en_x = x[1] - x[0] > z[1] - z[0]
    a, b = x if en_x else z
    n = max(1, round((b - a) / 3))
    for k in range(n + 1):
        c = min(max(a + (b - a) * k / n, a + 0.1), b - 0.1)
        largo = (c - 0.1, c + 0.1)
        if en_x:
            base.caja("madera", largo, y, (z[0] - 0.035, z[1] + 0.035), sin=("y-", "y+"))
        else:
            base.caja("madera", (x[0] - 0.035, x[1] + 0.035), y, largo, sin=("y-", "y+"))
    e = 0.02
    zocalo = (y[0], y[0] + 0.28)
    base.caja("madera", (x[0] - e, x[1] + e) if not en_x else x, zocalo, (z[0] - e, z[1] + e) if en_x else z, sin=("y-",))
    # Banda de madera a media altura, con bronces donde cruza los postes, y friso pintado arriba.
    eje, grueso, e = ("x", z, 0.05) if en_x else ("z", x, 0.05)
    grueso = (grueso[0] - e, grueso[1] + e)
    banda = (y[0] + 1.12, y[0] + 1.30)
    caja_eje(base, "laca", eje, (a, b), banda, grueso)
    for k in range(n + 1):
        gang(alero, eje, min(max(a + (b - a) * k / n, a + 0.16), b - 0.16), banda, grueso, 0.14)
    friso = (y[1] - 0.50, y[1] - 0.20)
    caja_eje(alero, "madera", eje, (a, b), friso, grueso)
    cinta(alero, eje, (a, b), friso, grueso[0] - 0.004, -1)
    cinta(alero, eje, (a, b), friso, grueso[1] + 0.004, 1)
    # Los murales, solo en el salón de abajo y por dentro: el cortejo va hacia el estrado, al norte.
    if abs(y[0] - salon["y0"]) > 0.01:
        return
    for cara, fuera in zip(z if en_x else x, (-1, 1)):
        lado, frente = ("z", "x") if en_x else ("x", "z")
        if abs(cara - salon[lado + ("0" if fuera > 0 else "1")]) > 0.02 or a > salon[frente + "1"] or b < salon[frente + "0"]:
            continue
        al_norte = en_x and fuera > 0
        medio = (salon["x0"] + salon["x1"]) / 2
        if al_norte and a < medio < b:
            continue  # Ahí está el biombo.
        for k in range(n):
            q0, q1 = (min(max(a + (b - a) * j / n, a + 0.1), b - 0.1) for j in (k, k + 1))
            c = (max(q0, salon[frente + "0"]) + min(q1, salon[frente + "1"])) / 2
            libre = min(q1, salon[frente + "1"]) - max(q0, salon[frente + "0"])
            hueco = (banda[1], friso[0])
            ancho = min(libre, (hueco[1] - hueco[0]) * 1.5)
            volver = c > medio + 0.5 if en_x else fuera < 0
            if en_x and not al_norte:
                volver = c < medio - 0.5
            escena = (k + (0 if fuera > 0 else 2) + (0 if not en_x else 1 if c < medio else 3) + (2 if not en_x and a < (salon["z0"] + salon["z1"]) / 2 - 1 else 0)) % 4
            mural(base, eje, c, cara, fuera, (hueco[0] + hueco[1] - ancho / 1.5) / 2, ancho, escena, volver)
            print("MURAL", eje, round(c, 2), round(ancho, 2), escena, volver)


CANTOS = 8 if LIGERO else 12  # de los discos del alero


def tejas(fuera, eave0, eave1, dentro, t0, t1, alto, y, paso=0.29):
    """Un faldón: del alero eave0–eave1 hacia la cumbrera t0–t1, que puede ser más corta o más larga.

    Los puntos son (x, z). `dentro` es el vector unitario ladera arriba.
    """
    borde = Vector(eave1) - Vector(eave0)
    ancho = borde.length
    d = borde / ancho
    subida = Vector(dentro)
    fondo = (Vector(t0) - Vector(eave0)).dot(subida)
    c0, c1 = (Vector(t0) - Vector(eave0)).dot(d), (Vector(t1) - Vector(eave0)).dot(d)
    perfil = lambda t: y + alto * (t - 0.10 * math.sin(math.pi * t))

    def punto(s, t, h=0.0):
        q = Vector(eave0) + d * s + subida * (fondo * t)
        return (q.x, perfil(t) + h, q.y)

    inicio, fin = min(0, c0), max(ancho, c1)
    n = int((fin - inicio) / paso)
    primera = inicio + (fin - inicio - n * paso) / 2  # Las canales del dibujo caen entre cobija y cobija.
    trozos = 8
    for k in range(trozos):
        t, u = k / trozos, (k + 1) / trozos
        pts = [punto(c0 * t, t), punto(ancho + (c1 - ancho) * t, t), punto(ancho + (c1 - ancho) * u, u), punto(c0 * u, u)]
        a_lo_largo = [c0 * t, ancho + (c1 - ancho) * t, ancho + (c1 - ancho) * u, c0 * u]
        cara_arriba(fuera, "canal", pts, [((s - primera) / (4 * paso), fondo * w / 1.4) for s, w in zip(a_lo_largo, (t, t, u, u))])
    r = 0.078
    for k in range(n + 1):
        s = primera + k * paso
        # Donde el faldón entra en una esquina, la hilera nace más arriba; donde sale, muere antes.
        base = s / c0 if s < 0 else (s - ancho) / (c1 - ancho) if s > ancho else 0
        tope = min(1.0, s / c0 if c0 > 0.01 else 1, (ancho - s) / (ancho - c1) if ancho - c1 > 0.01 else 1)
        largo = (tope - base) * fondo
        if largo < 0.15:
            continue
        m = max(1, round(largo / (2.6 if LIGERO else 1.05)))
        columna_, salto = k * 3 % 4, (k * 5 % 4) / 4  # Que no se repita la misma teja en la de al lado.
        for i in range(m):
            t, u = base + (tope - base) * i / m - 0.012, base + (tope - base) * (i + 1) / m
            seccion = [(-1, 0.0), (-0.62, 0.72), (0.62, 0.72), (1, 0.0)]
            # Cada teja monta un poco sobre la siguiente.
            abajo = [punto(s + a * r * 1.06, t, b * r * 1.1 + 0.018) for a, b in seccion]
            arriba = [punto(s + a * r * 0.94, u, b * r) for a, b in seccion]
            for q in range(3):
                u0, u1 = (columna_ + 0.02 + 0.32 * q) / 4, (columna_ + 0.34 + 0.32 * q) / 4
                v0, v1 = t * fondo / 1.4 + salto, u * fondo / 1.4 + salto
                cara_arriba(fuera, "cobija", [abajo[q], abajo[q + 1], arriba[q + 1], arriba[q]], [(u0, v0), (u1, v0), (u1, v1), (u0, v1)], True)
        if base > 0:
            continue
        # Remate redondo del alero.
        centro = Vector(punto(s, -0.004, 0.012))
        dir3, up = Vector((d.x, 0, d.y)), Vector((0, 1, 0))
        aro = [centro + (dir3 * math.cos(g) + up * math.sin(g)) * r * 1.3 for g in (2 * math.pi * j / CANTOS for j in range(CANTOS))]
        hacia = -Vector((subida.x, 0, subida.y))
        if (aro[1] - aro[0]).cross(aro[2] - aro[0]).dot(hacia) < 0:
            aro.reverse()
        fuera.cara("disco", [tuple(p) for p in aro], [(0.5 + (p - centro).dot(dir3) / (r * 2.6), 0.5 + (p - centro).dot(up) / (r * 2.6)) for p in aro])


def cara_arriba(obra, material, pts, uvs, lisa=False):
    normal = (Vector(pts[1]) - Vector(pts[0])).cross(Vector(pts[2]) - Vector(pts[0]))
    if normal.y < 0:
        pts, uvs = pts[::-1], uvs[::-1]
    obra.cara(material, pts, uvs, lisa)


def viga_inclinada(obra, material, camino, ancho, alto):
    """Caballete que sigue una lista de puntos."""
    for a, b in zip(camino, camino[1:]):
        a, b = Vector(a), Vector(b)
        lado = (b - a).cross(Vector((0, 1, 0))).normalized() * ancho / 2
        up = Vector((0, alto, 0))
        s = [a - lado, a - lado * 0.8 + up, a + lado * 0.8 + up, a + lado]
        e = [b - lado, b - lado * 0.8 + up, b + lado * 0.8 + up, b + lado]
        for k in range(3):
            cara_arriba(obra, material, [tuple(p) for p in (s[k], s[k + 1], e[k + 1], e[k])], [(0.02, 0), (0.23, 0), (0.23, (b - a).length / 1.4), (0.02, (b - a).length / 1.4)])
        for tapa, giro in ((s, 1), (e, -1)):
            pts = [tuple(p) for p in tapa][::giro]
            obra.cara(material, pts, [(0, 0), (0, 0.2), (0.2, 0.2), (0.2, 0)])


def tejado(fuera, alero, dentro, forro, t):
    """Tejado a cuatro aguas."""
    x0, x1, z0, z1, y, alto = (t[k] for k in ("x0", "x1", "z0", "z1", "y", "alto"))
    y += 0.02
    lx, lz = x1 - x0, z1 - z0
    cx, cz = (x0 + x1) / 2, (z0 + z1) / 2
    if lx > lz:
        media = (lx - lz) / 2 + 0.8
        a, b = (cx - media, cz), (cx + media, cz)
        faldones = [((x0, z1), (x1, z1), (0, -1), a, b), ((x1, z0), (x0, z0), (0, 1), b, a),
                    ((x0, z0), (x0, z1), (1, 0), a, a), ((x1, z1), (x1, z0), (-1, 0), b, b)]
        esquinas = [((x0, z0), a), ((x0, z1), a), ((x1, z0), b), ((x1, z1), b)]
    else:
        media = (lz - lx) / 2 + 0.8
        a, b = (cx, cz - media), (cx, cz + media)
        faldones = [((x0, z0), (x0, z1), (1, 0), a, b), ((x1, z1), (x1, z0), (-1, 0), b, a),
                    ((x1, z0), (x0, z0), (0, 1), a, a), ((x0, z1), (x1, z1), (0, -1), b, b)]
        esquinas = [((x0, z0), a), ((x1, z0), a), ((x0, z1), b), ((x1, z1), b)]
    for faldon in faldones:
        tejas(fuera, *faldon, alto, y)
    perfil = lambda u: y + alto * (u - 0.10 * math.sin(math.pi * u))
    for e, c in esquinas:
        camino = [(e[0] + (c[0] - e[0]) * u, perfil(u), e[1] + (c[1] - e[1]) * u) for u in (k / 8 for k in range(9))]
        viga_inclinada(fuera, "cobija", camino, 0.26, 0.24)
    d = Vector((b[0] - a[0], 0, b[1] - a[1])).normalized() * 0.35
    viga_inclinada(fuera, "cobija", [(a[0] - d.x, y + alto - 0.08, a[1] - d.z), (b[0] + d.x, y + alto - 0.08, b[1] + d.z)], 0.36, 0.5)
    for p, s in ((a, -1), (b, 1)):
        q = Vector((p[0], 0, p[1])) + d * s
        fuera.caja("piedra", (q.x - 0.2, q.x + 0.2), (y + alto + 0.3, y + alto + 0.72), (q.z - 0.2, q.z + 0.2))

    if t.get("abierto"):
        armadura(dentro, forro, t, media)

    # Las varas que asoman bajo el alero, del muro al borde.
    mx0, mx1, mz0, mz1 = (t["apoyo"][k] for k in ("x0", "x1", "z0", "z1"))
    techo = t["y"] - t["losa"]
    for c in reparte(x0 + 0.12, x1 - 0.12, 0.45):
        cabrio(alero, "z", c, (z0 + 0.06, mz0), techo)
        cabrio(alero, "z", c, (mz1, z1 - 0.06), techo)
    for c in reparte(z0 + 0.12, z1 - 0.12, 0.45):
        if mz0 < c < mz1:
            cabrio(alero, "x", c, (x0 + 0.06, mx0), techo)
            cabrio(alero, "x", c, (mx1, x1 - 0.06), techo)


def cara_hacia(obra, material, pts, hacia):
    """Cara plana con textura a escala real que mira hacia `hacia`."""
    v = [Vector(p) for p in pts]
    n = (v[1] - v[0]).cross(v[2] - v[0]).normalized()
    if n.dot(Vector(hacia)) < 0:
        v, n = v[::-1], -n
    paso = TEXTURAS.get(material, (1, 1))[0]
    lado = Vector((0, 1, 0)).cross(n)
    lado = lado.normalized() if lado.length > 0.05 else Vector((1, 0, 0))
    arriba = n.cross(lado)
    if material == "madera" and abs(n.y) < 0.98:
        lado, arriba = arriba, lado  # Las tablas van a lo largo, no cuesta arriba.
    obra.cara(material, [tuple(p) for p in v], [(p.dot(lado) / paso, p.dot(arriba) / paso) for p in v])


def barra(obra, material, a, b, ancho, alto):
    """Madero entre dos puntos, que cuelga por debajo de la línea que los une."""
    a, b = Vector(a), Vector(b)
    d = (b - a).normalized()
    lado = d.cross(Vector((0, 1, 0)))
    lado = (lado.normalized() if lado.length > 0.01 else Vector((1, 0, 0))) * ancho / 2
    baja = d.cross(lado).normalized() * alto
    if baja.y > 0 or (abs(baja.y) < 1e-6 and baja.z > 0):
        baja = -baja
    anillo = [-lado, lado, lado + baja, -lado + baja]
    medio = baja / 2
    paso, largo, v = TEXTURAS[material][0], (b - a).length, 0.0
    for k in range(4):
        p, q = anillo[k], anillo[(k + 1) % 4]
        w = (q - p).length
        pts = [a + p, b + p, b + q, a + q]
        uv = [(v / paso, 0), (v / paso, largo / paso), ((v + w) / paso, largo / paso), ((v + w) / paso, 0)]
        n = (pts[1] - pts[0]).cross(pts[2] - pts[0])
        if n.dot((p + q) / 2 - medio) < 0:
            pts, uv = pts[::-1], uv[::-1]
        obra.cara(material, [tuple(x) for x in pts], uv)
        v += w


def armadura(vigas, forro, t, cumbre):
    """Tejado visto desde dentro: forro de tablas, pares, correas y vigas escalonadas."""
    x0, x1, z0, z1 = (t["abierto"][k] for k in ("x0", "x1", "z0", "z1"))
    cx, cz, y0 = (x0 + x1) / 2, (z0 + z1) / 2, t["y"]
    alto = t["alto"] * 0.85
    mx, mz, r = (x1 - x0) / 2, (z1 - z0) / 2, cumbre
    # A cada altura (de 0 a 1), lo que mide el hueco hacia cada lado.
    punto = lambda sx, sz, h: (cx + sx * (r + (mx - r) * (1 - h)), y0 + alto * h, cz + sz * mz * (1 - h))
    for s in (-1, 1):
        cara_hacia(forro, "madera", [punto(-1, s, 0), punto(1, s, 0), punto(1, s, 1), punto(-1, s, 1)], (0, -1, 0))
        cara_hacia(forro, "madera", [punto(s, -1, 0), punto(s, 1, 0), punto(s, 0, 1)], (0, -1, 0))
        for x in reparte(-mx + 0.05, mx - 0.05, 0.62):
            h = min(1, 1 - (abs(x) - r) / (mx - r)) if abs(x) > r else 1
            if h > 0.04:
                barra(vigas, "madera", (cx + x, y0 - 0.01, cz + s * mz), (cx + x, y0 + alto * h - 0.01, cz + s * mz * (1 - h)), 0.09, 0.11)
        for z in reparte(-mz + 0.05, mz - 0.05, 0.62):
            h = 1 - abs(z) / mz
            if h > 0.04:
                barra(vigas, "madera", (cx + s * mx, y0 - 0.01, cz + z), (cx + s * (r + (mx - r) * (1 - h)), y0 + alto * h - 0.01, cz + z), 0.09, 0.11)
        for q in (-1, 1):
            barra(vigas, "madera", punto(s, q, 0), punto(s, q, 1), 0.18, 0.2)
    barra(vigas, "madera", punto(-1, 0, 1), punto(1, 0, 1), 0.22, 0.26)
    # Correas a dos alturas, y las vigas y los pies derechos que las sostienen.
    niveles = (1 / 3, 2 / 3)
    baja = lambda p, d: (p[0], p[1] - d, p[2])
    for h in niveles:
        for s in (-1, 1):
            barra(vigas, "madera", baja(punto(-1, s, h), 0.11), baja(punto(1, s, h), 0.11), 0.16, 0.18)
            barra(vigas, "madera", baja(punto(s, -1, h), 0.11), baja(punto(s, 1, h), 0.11), 0.16, 0.18)
    dx = r + (mx - r) / 3
    for s in (-1, 1):
        x = cx + s * dx
        barra(vigas, "laca", (x, y0 + 0.02, z0), (x, y0 + 0.02, z1), 0.24, 0.3)
        pie = y0 + 0.02
        for h in niveles:
            z, y = mz * (1 - h), y0 + alto * h - 0.29
            barra(vigas, "laca", (x, y, cz - z - 0.25), (x, y, cz + z + 0.25), 0.2, 0.22)
            for q in (-1, 1):
                vigas.torno("laca", (x, pie, cz + q * z), [(0.09, 0), (0.09, y - 0.22 - pie)], 10)
                vigas.caja("herraje", (x - 0.12, x + 0.12), (y - 0.3, y - 0.21), (cz + q * z - 0.12, cz + q * z + 0.12))
            pie = y
    vigas.torno("laca", (cx, y0 - 0.32, cz), [(0.13, 0), (0.11, alto + 0.1)], 12)


def rampa(base, r):
    """La rampa con sus paredes, su techo inclinado y los escalones que entran al piso alto."""
    x0, x1, y0, y1, (t0, t1) = (r[k] for k in ("x0", "x1", "y0", "y1", "techo"))
    pie, alto, fondo, entrada = r["pie"], r["alto"], r["fondo"], r["entrada"]
    suelo = lambda z: y0 + (y1 - y0) * min(1, (pie - z) / (pie - alto))
    techo = lambda z: t0 + (t1 - t0) * (entrada - z) / (entrada - fondo)
    cara_hacia(base, "ladrillo", [(x0, y0, pie), (x1, y0, pie), (x1, y1, alto), (x0, y1, alto)], (0, 1, 0))
    cara_hacia(base, "ladrillo", [(x0, y1, alto), (x1, y1, alto), (x1, y1, fondo), (x0, y1, fondo)], (0, 1, 0))
    cara_hacia(base, "madera", [(x0, t0, entrada), (x1, t0, entrada), (x1, t1, fondo), (x0, t1, fondo)], (0, -1, 0))
    for a, b in ((entrada, alto), (alto, fondo)):
        for x, s in ((x0, 1), (x1 - 0.1, -1)):
            if s < 0 and b == fondo:
                continue  # Ahí están los escalones y la puerta.
            cara_hacia(base, "revoque", [(x, suelo(a), a), (x, suelo(b), b), (x, techo(b), b), (x, techo(a), a)], (s, 0, 0))
            for h, m, d in ((0.24, "madera", 0.24), (1.25, "laca", 0.14)):
                barra(base, m, (x + s * 0.02, suelo(a) + h, a), (x + s * 0.02, suelo(b) + h, b), 0.08, d)
    cara_hacia(base, "revoque", [(x0, y1, fondo), (x1, y1, fondo), (x1, t1, fondo), (x0, t1, fondo)], (0, 0, 1))
    for z in reparte(fondo + 0.09, entrada - 0.09, 2.9):
        base.caja("laca", (x0, x0 + 0.07), (suelo(z) - 0.05, techo(z)), (z - 0.09, z + 0.09), sin=("x-", "y-", "y+"))
        base.caja("madera", (x0, x1), (techo(z) - 0.2, techo(z) + 0.05), (z - 0.09, z + 0.09), sin=("x-", "x+", "y+"))
    e = r["escalones"]
    for k in range(e["cuantos"]):
        x = x1 - (e["cuantos"] - k) * e["huella"]
        alza = (y1 + k * e["alza"], y1 + (k + 1) * e["alza"])
        peldano(base, (x, x + e["huella"]), alza, (fondo, e["z1"]), "x-")
        base.caja("piedra", (x, x1), alza, (fondo, e["z1"]), sin=("x-", "x+", "y-", "y+", "z-"))


def candil(alero, c):
    """Candil de bronce en una pared."""
    x, y, z, sx, sz = c["x"], c["y"], c["z"], c["dx"], c["dz"]
    lados = [tuple(sorted((p - 0.02 * (1 - abs(s)), p + s * 0.2 + 0.02 * (1 - abs(s))))) for p, s in ((x, sx), (z, sz))]
    alero.caja("bronce", lados[0], (y - 0.05, y - 0.01), lados[1])
    x, z = x + sx * 0.24, z + sz * 0.24
    alero.torno("bronce", (x, y - 0.05, z), [(0.0, 0), (0.06, 0.01), (0.11, 0.06), (0.10, 0.06), (0.0, 0.03)], 12)
    alero.torno("llama", (x, y, z), [(0.0, 0), (0.018, 0.03), (0.011, 0.07), (0.0, 0.12)], 8)


def cabrio(alero, eje, c, largo, techo):
    if largo[1] - largo[0] > 0.3:
        caja_eje(alero, "madera", eje, largo, (techo - 0.11, techo + 0.01), (c - 0.045, c + 0.045), sin=("y+",))


def faldon(fuera, alero, f):
    """Tejado de una sola agua, de la línea `cima` al `borde`, con sus limas y remates."""
    (a, b), (c, d), y, alto = f["borde"], f["cima"], f["y"] + 0.02, f["alto"]
    tejas(fuera, a, b, f["dentro"], c, d, alto, y)
    if c != d:
        viga_inclinada(fuera, "cobija", [(c[0], y + alto - 0.06, c[1]), (d[0], y + alto - 0.06, d[1])], 0.26, 0.24)
    perfil = lambda u: y + alto * (u - 0.10 * math.sin(math.pi * u))
    # Por debajo, tablas que siguen la curva, y otra de canto que cierra el alero.
    en = lambda p, q, u, h: (p[0] + (q[0] - p[0]) * u, perfil(u) - h, p[1] + (q[1] - p[1]) * u)
    for j in range(8):
        u0, u1 = j / 8, (j + 1) / 8
        pts = [en(a, c, u0, 0.06), en(b, d, u0, 0.06), en(b, d, u1, 0.06), en(a, c, u1, 0.06)]
        cara_hacia(alero, "madera", pts if c != d or j < 7 else pts[:3], (0, -1, 0))
    fuera_ = (-f["dentro"][0] * 0.03, -f["dentro"][1] * 0.03)
    canto = [(p[0] + fuera_[0] * k, f["y"] + h, p[1] + fuera_[1] * k) for k, h, p in ((-1, -0.15, a), (-1, -0.15, b), (-1, 0.05, b), (-1, 0.05, a))]
    cara_hacia(alero, "madera", canto, (fuera_[0], 0, fuera_[1]))
    if f.get("visto"):
        largo_ = math.dist(a, b)
        i_ = 0 if abs(a[1] - b[1]) < 1e-6 else 1
        for q in reparte(0.2, largo_ - 0.2, 0.6):
            p = [a[k] + (b[k] - a[k]) * q / largo_ for k in (0, 1)]
            if not min(c[i_], d[i_]) < p[i_] < max(c[i_], d[i_]):
                continue
            r_ = [c[k] if k != i_ else p[k] for k in (0, 1)]
            for j in range(4):
                barra(alero, "madera", en(p, r_, j / 4, 0.055), en(p, r_, (j + 1) / 4, 0.055), 0.08, 0.1)
    for corte in f.get("cortes", ()):
        # Donde empieza el techo plano, un tablero cierra el hueco hasta el tejado.
        t_ = (corte - c[0]) / (d[0] - c[0])
        if not 0.001 < t_ < 0.999:
            continue
        camino = [(corte, perfil(j / 8), a[1] + (c[1] - a[1]) * j / 8) for j in range(9)]
        tapa = camino + [(corte, f["y"] - 0.15, c[1]), (corte, f["y"] - 0.15, a[1])]
        uvs = [(q[2] / 1.3, q[1] / 1.3) for q in tapa]
        alero.cara("madera", tapa, uvs)
        alero.cara("madera", [(q[0] + 0.02, *q[1:]) for q in tapa][::-1], uvs[::-1])
    for k, (bajo, cima) in enumerate(((a, c), (b, d))):
        remate = f["remates"][k]
        if remate == "esquina" and k:
            continue  # La lima de cada esquina la pone el faldón que empieza en ella.
        camino = [(bajo[0] + (cima[0] - bajo[0]) * u, perfil(u), bajo[1] + (cima[1] - bajo[1]) * u) for u in (j / 8 for j in range(9))]
        if remate == "valle":
            continue
        viga_inclinada(fuera, "cobija", camino, 0.26, 0.22)
        if remate == "recto":
            # Extremo abierto: lo cierra un tablero.
            tapa = [(p[0], p[1] + 0.02, p[2]) for p in camino] + [(cima[0], f["y"] - 0.1, cima[1]), (bajo[0], f["y"] - 0.1, bajo[1])]
            uvs = [((p[0] + p[2]) / 1.3, p[1] / 1.3) for p in tapa]
            alero.cara("madera", tapa, uvs)
            alero.cara("madera", tapa[::-1], uvs[::-1])
    en_x = abs(a[1] - b[1]) < 1e-6
    i, j = (0, 1) if en_x else (1, 0)
    fondo = sorted((a[j], c[j]))
    if fondo[1] - fondo[0] > 5:
        return
    lejos = 1 if a[j] == fondo[1] else 0
    hondo = (fondo[0] + 0.06 * (1 - lejos), fondo[1] - 0.06 * lejos)
    for q in reparte(min(a[i], b[i]) + 0.12, max(a[i], b[i]) - 0.12, 0.45):
        if f.get("cortes") and min(f["cortes"]) - 0.05 < q < max(f["cortes"]) + 0.05:
            continue  # Ahí se ve el tejado: ya están sus pares, y sobre las escaleras darían en la cabeza.
        cabrio(alero, "z" if en_x else "x", q, hondo, f["y"] - 0.15)


class Partida:
    """Reparte entre dos obras lo que cae dentro y fuera de un tramo de X: lo largo se corta por el borde."""

    def __init__(self, fuera, dentro, tramo, eje=0):
        self.fuera, self.dentro, self.tramo, self.eje = fuera, dentro, tramo, eje

    def caja(self, material, x, y, z, sin=(), encima=None):
        a, b = self.tramo
        k = self.eje
        e, letra = (x, y, z)[k], "xyz"[k]
        cortes = [e[0], *(c for c in (a, b) if e[1] - e[0] > 0.6 and e[0] < c < e[1]), e[1]]
        for p, q in zip(cortes, cortes[1:]):
            quita = (*sin, *((letra + "-",) if p > e[0] else ()), *((letra + "+",) if q < e[1] else ()))
            (self.dentro if a < (p + q) / 2 < b else self.fuera).caja(material, *((p, q) if i == k else t for i, t in enumerate((x, y, z))), quita, encima)

    def cara(self, material, puntos, uvs, lisa=False):
        a, b = self.tramo
        e = self.eje
        x0, x1 = min(p[e] for p in puntos), max(p[e] for p in puntos)
        if x1 - x0 < 0.6:
            return (self.dentro if a < (x0 + x1) / 2 < b else self.fuera).cara(material, puntos, uvs, lisa)
        for p, q, obra in ((x0, a, self.fuera), (a, b, self.dentro), (b, x1, self.fuera)):
            # Es un rectángulo: basta con llevar cada punto, y su dibujo, al corte.
            t = [((q if k[e] == x1 else p) - x0) / (x1 - x0) for k in puntos]
            u0, u1 = (next(uv[0] for k, uv in zip(puntos, uvs) if k[e] == x) for x in (x0, x1))
            obra.cara(material, [tuple((q if k[e] == x1 else p) if i == e else v for i, v in enumerate(k)) for k in puntos], [(u0 + (u1 - u0) * s, uv[1]) for s, uv in zip(t, uvs)], lisa)


def fachada(base, alero, f, cuarto=None):
    """Pared encalada con postes y zócalo; con `puertas`, dos hojas de celosía en un vano de cada dos."""
    eje, a, b, g, fuera_, suelo, techo = (f[k] for k in ("eje", "desde", "hasta", "cara", "fuera", "suelo", "techo"))
    if cuarto and "aparte" in f:
        base, alero = (Partida(o, d, f["aparte"], 0 if eje == "x" else 2) for o, d in zip((base, alero), cuarto))
    capa = lambda d0, d1: tuple(sorted((g + fuera_ * d0, g + fuera_ * d1)))
    atras = ("z-" if fuera_ > 0 else "z+") if eje == "x" else ("x-" if fuera_ > 0 else "x+")
    caja_eje(base, "revoque", eje, (a, b), (suelo, techo), capa(0, 0.05), sin=("y-", "y+", atras))
    caja_eje(base, "madera", eje, (a, b), (suelo, suelo + 0.22), capa(0, 0.09), sin=("y-", atras))
    # Cada puerta va entre sus dos postes; los demás se reparten en lo que queda.
    cortes = [a + 0.09, *(c + s * 1.2 for c in sorted(f["puertas"]) for s in (-1, 1)), b - 0.09]
    postes = []
    for p, q in zip(cortes, cortes[1:]) if b - a > 0.6 and "postes" not in f else ():
        nuevos = reparte(p, q, 2.7) if q - p > 0.5 else [p] if q - p < 0.15 else [p, q]
        postes += [n for n in nuevos if not postes or n - postes[-1] > 0.15]
    for c in postes:
        caja_eje(base, "laca", eje, (c - 0.09, c + 0.09), (suelo, techo), capa(0, 0.13), sin=("y-", "y+", atras))
    if "postes" in f:
        for c in f["postes"]:
            c = min(max(c, a + 0.09), b - 0.09)
            caja_eje(base, "laca", eje, (c - 0.09, c + 0.09), (suelo, techo), capa(0, 0.13), sin=("y-", "y+", atras))
        return
    vanos = list(zip(postes, postes[1:]))
    if techo - suelo > 3:
        # Las paredes altas llevan arriba el friso pintado.
        friso = (techo - 0.48, techo - 0.18)
        caja_eje(alero, "madera", eje, (a, b), friso, capa(0, 0.15), sin=(atras,))
        cinta(alero, eje, (a, b), friso, g + fuera_ * 0.154, fuera_)
    for k, (p, q) in enumerate(vanos):
        if not any(p < c < q for c in f["puertas"]):
            banda = (suelo + 1.05, suelo + 1.21)
            caja_eje(base, "laca", eje, (p, q), banda, capa(0, 0.11), sin=("y-", atras))
            continue
        m, medio = (p + q) / 2, 0.85
        alto = (suelo + 0.12, suelo + 2.05)
        caja_eje(alero, "negro", eje, (m - medio, m + medio), alto, capa(0, 0.09), sin=("y-", atras))
        for c in (m - medio, m + medio):
            caja_eje(alero, "laca", eje, (c - 0.07, c + 0.07), (suelo, alto[1] + 0.12), capa(0, 0.16), sin=("y-", atras))
        caja_eje(alero, "laca", eje, (m - medio, m + medio), (alto[1], alto[1] + 0.12), capa(0, 0.16), sin=(atras,))
        # Dos hojas: tablero abajo y celosía arriba.
        for lado in (-1, 1):
            h = tuple(sorted((m + lado * 0.015, m + lado * (medio - 0.07))))
            caja_eje(alero, "laca", eje, h, (alto[0], suelo + 0.95), capa(0, 0.125), sin=("y-", atras))
            for c in reparte(h[0] + 0.03, h[1] - 0.03, 0.12):
                ancho = 0.03 if c in (h[0] + 0.03, h[1] - 0.03) else 0.014
                caja_eje(alero, "laca", eje, (c - ancho, c + ancho), (suelo + 0.95, alto[1]), capa(0.08, 0.12), sin=("y-", "y+", atras))
            for y in (1.22, 1.5, 1.78):
                caja_eje(alero, "laca", eje, h, (suelo + y - 0.014, suelo + y + 0.014), capa(0.08, 0.115), sin=(atras,))
            gang(alero, eje, m + lado * 0.42, (suelo + 0.62, suelo + 0.76), capa(0.02, 0.125), 0.1)


def escalinata(obra, e):
    """Pretiles de tierra a los lados de una escalinata, rematados con losas."""
    abajo, alto = e["y0"], e["y1"] - e["y0"]
    largo, s = e["largo"], e["sentido"]
    fin = largo + (0.35 if e["machones"] else 0)
    cota = lambda d: abajo + alto * (1 - d / fin) if d > 0 else e["y1"]

    def punto(d, lat, y):
        c = e["borde"] + s * d
        return (lat, y, c) if e["eje"] == "z" else (c, y, lat)

    for lado in (-1, 1):
        l0, l1 = sorted((e["centro"] + lado * e["medio"], e["centro"] + lado * (e["medio"] + 0.32)))
        for material, a, b, h0, h1 in (("tapial", l0 + 0.03, l1 - 0.03, None, 0.42), ("piedra", l0, l1, 0.42, 0.54)):
            n = 1
            tramo = [(fin * k / n, fin * (k + 1) / n) for k in range(n)]
            for d0, d1 in tramo:
                y = lambda d, h: abajo if h is None else cota(d) + h
                caras = []
                for lat in (a, b):
                    caras.append([punto(d0, lat, y(d0, h0)), punto(d1, lat, y(d1, h0)), punto(d1, lat, y(d1, h1)), punto(d0, lat, y(d0, h1))])
                if material == "tapial":
                    caras.append([punto(d1, a, abajo), punto(d1, b, abajo), punto(d1, b, y(d1, h1)), punto(d1, a, y(d1, h1))])
                if material == "piedra":
                    caras.append([punto(d0, a, y(d0, h1)), punto(d0, b, y(d0, h1)), punto(d1, b, y(d1, h1)), punto(d1, a, y(d1, h1))])
                    caras.append([punto(d1, a, y(d1, h0)), punto(d1, b, y(d1, h0)), punto(d1, b, y(d1, h1)), punto(d1, a, y(d1, h1))])
                centro = sum((Vector(p) for c in caras[:2] for p in c), Vector()) / 8
                paso = TEXTURAS[material][0]
                for pts in caras:
                    n_ = (Vector(pts[1]) - Vector(pts[0])).cross(Vector(pts[2]) - Vector(pts[0]))
                    if n_.dot(sum((Vector(p) for p in pts), Vector()) / 4 - centro) < 0:
                        pts = pts[::-1]
                    plana = abs(n_.y) > 0.5 * n_.length
                    corre = 2 if e["eje"] == "z" else 0
                    obra.cara(material, pts, [((p[2 - corre] if plana else p[1]) / paso, p[corre] / paso) if plana else (p[corre] / paso + p[2 - corre] / paso, p[1] / paso) for p in pts])
        # Machones al pie y en lo alto.
        for d0, d1, y0, h in ((fin - 0.04, fin + 0.38, abajo, 0.72), (-0.42, 0.0, e["y1"], 0.95)):
            if y0 == abajo and not e["machones"]:
                continue
            p, q = punto(d0, l0 - 0.05, y0), punto(d1, l1 + 0.05, y0 + h)
            caja = [tuple(sorted((p[k], q[k]))) for k in range(3)]
            obra.caja("piedra", *caja, sin=("y-",))


def peldano(obra, x, y, z, mira):
    """Escalón de una pieza: huella lisa, canto matado y la cara de delante grabada."""
    en_x = mira[0] == "x"
    (a, b), (c, d) = (z, x) if en_x else (x, z)  # a–b a lo largo; c–d, de fondo
    frente, atras = (c, d) if mira[1] == "-" else (d, c)
    s = 1 if atras > frente else -1
    paso, bisel = TEXTURAS["peldano"][0], 0.018
    corre = (a * 0.31 + y[1] * 1.7) % 1
    perfil = [(frente, y[0], 0.99), (frente, y[1] - bisel, 0.645), (frente + s * bisel, y[1], 0.60), (atras, y[1], max(0.02, 0.60 - abs(atras - frente) * 1.1))]
    hacia = lambda k: ((-s, 0), (-s, 1), (0, 1))[k]
    for k in range(3):
        (g0, h0, v0), (g1, h1, v1) = perfil[k], perfil[k + 1]
        pts = [(a, h0, g0), (b, h0, g0), (b, h1, g1), (a, h1, g1)]
        uv = [(a / paso + corre, v0), (b / paso + corre, v0), (b / paso + corre, v1), (a / paso + corre, v1)]
        pts = [(g, h, l) for l, h, g in pts] if en_x else pts
        n = (Vector(pts[1]) - Vector(pts[0])).cross(Vector(pts[2]) - Vector(pts[0]))
        dg, dh = hacia(k)
        if n.dot(Vector((dg, dh, 0) if en_x else (0, dh, dg))) < 0:
            pts, uv = pts[::-1], uv[::-1]
        obra.cara("peldano", pts, uv)


def barandilla(fuera, p):
    eje = "x" if p["x1"] - p["x0"] > p["z1"] - p["z0"] else "z"
    a, b = p[eje + "0"], p[eje + "1"]
    otro = "z" if eje == "x" else "x"
    g = (p[otro + "0"] + p[otro + "1"]) / 2
    y = p["y0"]
    for c in reparte(a + 0.05, b - 0.05, 1.5):
        caja_eje(fuera, "laca", eje, (c - 0.05, c + 0.05), (y, y + 0.90), (g - 0.05, g + 0.05), sin=("y-", "y+"))
        caja_eje(fuera, "herraje", eje, (c - 0.06, c + 0.06), (y + 0.84, y + 0.96), (g - 0.06, g + 0.06), sin=("y-",))
    for h, m in ((0.76, 0.035), (0.46, 0.025), (0.14, 0.025)):
        caja_eje(fuera, "laca", eje, (a, b), (y + h - m, y + h + m), (g - m, g + m))
    for c in reparte(a + 0.05, b - 0.05, 0.5 if LIGERO else 0.375):
        caja_eje(fuera, "laca", eje, (c - 0.016, c + 0.016), (y + 0.14, y + 0.46), (g - 0.016, g + 0.016), sin=("y-", "y+"))


def filo(obra, x, z, y):
    """Losas en el borde de la terraza."""
    obra.caja("piedra", x, (y - 0.3, y + 0.012), z, sin=("y-",))


def ding(fuera, x, y, z):
    """Caldero ritual de tres patas y dos asas."""
    perfil = [(0.0, 0.36), (0.20, 0.37), (0.34, 0.44), (0.42, 0.56), (0.43, 0.70), (0.41, 0.78), (0.45, 0.80),
              (0.45, 0.83), (0.39, 0.83), (0.38, 0.72), (0.30, 0.50), (0.0, 0.44)]
    fuera.torno("bronce", (x, y, z), perfil, 28)
    for h in (0.60, 0.72):
        fuera.torno("bronce", (x, y, z), [(0.42, h - 0.016), (0.452, h - 0.01), (0.452, h + 0.01), (0.42, h + 0.016)], 28)
    for k in range(3):
        g = 2 * math.pi * k / 3 + math.pi / 2
        fuera.torno("bronce", (x + 0.27 * math.cos(g), y, z + 0.27 * math.sin(g)),
                    [(0.0, 0.0), (0.085, 0.0), (0.075, 0.05), (0.05, 0.2), (0.075, 0.42), (0.09, 0.52)], 12)
    for s in (-1, 1):
        cx = x + s * 0.40
        for dz in (-0.12, 0.09):
            fuera.caja("bronce", (cx - 0.02, cx + 0.02), (y + 0.82, y + 1.02), (z + dz, z + dz + 0.03))
        fuera.caja("bronce", (cx - 0.02, cx + 0.02), (y + 0.99, y + 1.03), (z - 0.12, z + 0.12))


def lampara(alero, x, y, z):
    alero.torno("bronce", (x, y, z), [(0.0, 0.0), (0.16, 0.0), (0.15, 0.03), (0.05, 0.07), (0.022, 0.16), (0.022, 0.6), (0.036, 0.64),
                                      (0.022, 0.68), (0.022, 1.2), (0.05, 1.25), (0.15, 1.29), (0.155, 1.34), (0.14, 1.34), (0.13, 1.30), (0.0, 1.29)], 20)
    alero.torno("llama", (x, y + 1.30, z), [(0.0, 0.0), (0.020, 0.025), (0.024, 0.05), (0.013, 0.095), (0.0, 0.14)], 10)


def hu(alero, x, y, z):
    """Jarra de vino de bronce, de panza baja y cuello alto, con dos asas de anilla."""
    alero.torno("bronce", (x, y, z), [(0.0, 0.0), (0.15, 0.0), (0.155, 0.06), (0.13, 0.09), (0.21, 0.20), (0.245, 0.32), (0.225, 0.44), (0.15, 0.56),
                                      (0.112, 0.66), (0.118, 0.74), (0.138, 0.79), (0.12, 0.80), (0.10, 0.72), (0.0, 0.70)], 28)
    for h, r in ((0.20, 0.215), (0.33, 0.25), (0.46, 0.215), (0.60, 0.137)):
        alero.torno("herraje", (x, y, z), [(r - 0.01, h - 0.022), (r + 0.004, h - 0.018), (r + 0.004, h + 0.018), (r - 0.01, h + 0.022)], 28)
    for s in (-1, 1):
        aro(alero, "bronce", (x + s * 0.165, y + 0.52, z), 0.05, 0.010, "z")


def tinaja(fuera, x, y, z):
    """Tinaja de barro gris, de boca ancha."""
    fuera.torno("cobija", (x, y, z), [(0.0, 0.0), (0.19, 0.0), (0.27, 0.18), (0.345, 0.42), (0.35, 0.58), (0.29, 0.76), (0.235, 0.83), (0.265, 0.9),
                                      (0.24, 0.91), (0.205, 0.83), (0.26, 0.7), (0.0, 0.66)], 18, x % 6)


def pozo(fuera, alero, x, y, z):
    """Brocal de anillos de barro, como los hallados en Xianyang, con su horca y su palo."""
    for k in range(2):
        fuera.torno("cobija", (x, y + 0.3 * k, z), [(0.5, 0.0), (0.53, 0.02), (0.53, 0.27), (0.5, 0.3), (0.43, 0.3), (0.43, 0.0)], 22, k * 0.2)
    alero.torno("negro", (x, y, z), [(0.44, 0.2), (0.0, 0.2)], 22)
    for s in (-1, 1):
        alero.caja("madera", (x + s * 0.74 - 0.06, x + s * 0.74 + 0.06), (y, y + 1.75), (z - 0.06, z + 0.06), sin=("y-",))
    alero.caja("madera", (x - 0.95, x + 0.95), (y + 1.5, y + 1.6), (z - 0.05, z + 0.05))
    alero.torno("madera", (x + 0.02, y + 1.28, z), [(0.0, 0.0), (0.1, 0.0), (0.12, 0.2), (0.0, 0.2)], 10)


def lena(alero, x, y, z):
    """Leña apilada entre dos estacas."""
    r = 0.085
    for fila in range(5):
        n = int((x[1] - x[0] - 0.2) / (2 * r)) - fila % 2
        for k in range(n):
            cx = x[0] + 0.1 + r * (1 + fila % 2) + 2 * r * k
            cy = y[0] + r + fila * r * 1.74
            q = r * (0.8 + 0.2 * ((k * 7 + fila * 3) % 5) / 4)
            sale = 0.05 * ((k * 5 + fila) % 4) / 3
            largo = (z[0] + sale, z[1] - 0.05 + sale)
            anillo = [(cx + q * math.cos(a), cy + q * math.sin(a)) for a in (2 * math.pi * j / 7 + k for j in range(7))]
            for (a0, b0), (a1, b1) in zip(anillo, anillo[1:] + anillo[:1]):
                cara_hacia(alero, "madera", [(a0, b0, largo[0]), (a1, b1, largo[0]), (a1, b1, largo[1]), (a0, b0, largo[1])], ((a0 + a1) / 2 - cx, (b0 + b1) / 2 - cy, 0))
            for g, h in ((largo[0], -1), (largo[1], 1)):
                cara_hacia(alero, "madera", [(a, b, g) for a, b in anillo], (0, 0, h))
    for a in (x[0] + 0.04, x[1] - 0.04):
        alero.caja("madera", (a - 0.035, a + 0.035), (y[0], y[1] + 0.1), (sum(z) / 2 - 0.035, sum(z) / 2 + 0.035), sin=("y-",))


def aro(obra, material, centro, radio, grueso, eje, n=16, m=6):
    """Anilla; `eje` es hacia dónde mira."""
    cx, cy, cz = centro
    def punto(k, j):
        a, b = 2 * math.pi * k / n, 2 * math.pi * j / m
        r = radio + grueso * math.cos(b)
        p, h, q = r * math.cos(a), r * math.sin(a), grueso * math.sin(b)
        return (cx + p, cy + h, cz + q) if eje == "z" else (cx + q, cy + h, cz + p)
    for k in range(n):
        for j in range(m):
            pts = [punto(k, j), punto(k + 1, j), punto(k + 1, j + 1), punto(k, j + 1)]
            obra.cara(material, pts if eje == "z" else pts[::-1], [(0, 0), (0.1, 0), (0.1, 0.1), (0, 0.1)], True)


def estera(base, p):
    """Junco trenzado con ribete de seda."""
    x, y, z = (p["x0"], p["x1"]), (p["y0"], p["y1"]), (p["z0"], p["z1"])
    r = 0.07
    base.caja("estera", (x[0] + r, x[1] - r), (y[0], y[1] - 0.004), (z[0] + r, z[1] - r), sin=("y-", "x-", "x+", "z-", "z+"))
    for zz in ((z[0], z[0] + r), (z[1] - r, z[1])):
        base.caja("seda", x, y, zz, sin=("y-",))
    for xx in ((x[0], x[0] + r), (x[1] - r, x[1])):
        base.caja("seda", xx, y, (z[0] + r, z[1] - r), sin=("y-", "z-", "z+"))


def mesa(base, alero, p, cual):
    """Mesa baja de laca negra con el tablero rojo, los cantos levantados y la vajilla puesta."""
    x, y, z = (p["x0"], p["x1"]), (p["y0"], p["y1"]), (p["z0"], p["z1"])
    t = y[1] - 0.035
    base.caja("negro", x, (t - 0.030, t), z)
    base.caja("laca", (x[0] + 0.04, x[1] - 0.04), (t, t + 0.004), (z[0] + 0.07, z[1] - 0.07), sin=("y-",))
    for g in (z[0], z[1] - 0.035):
        base.caja("negro", x, (t, y[1]), (g, g + 0.035), sin=("y-",))
    for g in (z[0] + 0.10, z[1] - 0.14):
        base.caja("negro", (x[0] + 0.02, x[1] - 0.02), (y[0], y[0] + 0.035), (g, g + 0.04), sin=("y-",))
        for a in (0.05, 0.16, 0.27, 0.38):
            alero.caja("laca", (x[0] + a, x[0] + a + 0.03), (y[0] + 0.035, t - 0.03), (g + 0.005, g + 0.035), sin=("y-", "y+"))
    cx, cz, h = (x[0] + x[1]) / 2, (z[0] + z[1]) / 2, t + 0.004
    s = 1 if cual % 2 else -1
    # Copas de orejas, un plato con pie y tapa, y una jarrita.
    for a, b in ((-0.06, -0.10), (0.07, 0.06)):
        copa(alero, cx + a, h, cz + s * b)
    alero.torno("bronce", (cx + 0.02, h, cz + s * 0.30), [(0.0, 0.0), (0.052, 0.0), (0.045, 0.012), (0.014, 0.03), (0.014, 0.075), (0.05, 0.092), (0.082, 0.125), (0.085, 0.15),
                                                         (0.080, 0.16), (0.055, 0.195), (0.016, 0.21), (0.016, 0.222), (0.03, 0.228), (0.0, 0.232)], 20)
    alero.torno("negro", (cx - 0.02, h, cz - s * 0.32), [(0.0, 0.0), (0.045, 0.0), (0.07, 0.05), (0.066, 0.10), (0.032, 0.145), (0.030, 0.18), (0.040, 0.195), (0.026, 0.19), (0.0, 0.17)], 18)
    alero.torno("oro", (cx - 0.02, h, cz - s * 0.32), [(0.0705, 0.062), (0.0725, 0.066), (0.0725, 0.074), (0.0700, 0.078)], 18)


def copa(obra, x, y, z):
    """Copa de orejas: ovalada, negra por fuera y roja por dentro."""
    obra.torno("negro", (x, y, z), [(0.0, 0.0), (0.030, 0.0), (0.050, 0.018), (0.062, 0.040)], 18, chafa=0.66)
    obra.torno("laca", (x, y, z), [(0.062, 0.040), (0.056, 0.039), (0.042, 0.016), (0.0, 0.007)], 18, chafa=0.66)
    for s in (-1, 1):
        g = z + s * 0.047
        obra.caja("negro", (x - 0.030, x + 0.030), (y + 0.036, y + 0.041), (g - 0.010, g + 0.010))


def pano(obra, a, b, y0, y1, g, fuera, recoge, lazo=0.42, pliegues=7):
    """Paño de seda que cuelga de `a` a `b` y se recoge hacia `b` con un lazo, como una cortina abierta."""
    filas, columnas = 22, pliegues * 6
    ancho, alto = b - a, y1 - y0
    def punto(i, j):
        t, q = i / filas, j / columnas  # De arriba abajo y a lo ancho.
        h = 1 - t
        # Lo que queda de ancho: se estrecha hasta el lazo y por debajo se vuelve a abrir.
        k = (h - lazo) / (1 - lazo) if h > lazo else (lazo - h) / lazo
        resto = 0.17 + ((1 - 0.17) * k ** 1.5 if h > lazo else 0.16 * min(1, k * 1.6))
        if not recoge:
            resto = 1
        s = b - ancho * resto * (1 - q)
        honda = (0.022 + 0.030 * (1 - resto)) * math.sin(q * pliegues * 2 * math.pi + 0.5 * math.sin(3 * t))
        # La tela que cruza hacia el lazo cae en comba.
        comba = -0.10 * math.sin(math.pi * min(1, (1 - k) if h > lazo else 0)) * (1 - q) if recoge and h > lazo else 0
        return s, y1 - alto * t + comba, g + fuera * (0.05 + honda)
    for i in range(filas):
        for j in range(columnas):
            pts = [punto(*e) for e in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))]
            uv = [(n / columnas * abs(ancho) * 1.5 / 0.5, -m / filas * alto / 0.5) for m, n in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))]
            n = (Vector(pts[1]) - Vector(pts[0])).cross(Vector(pts[3]) - Vector(pts[0]))
            if n[2] * fuera < 0:
                pts, uv = pts[::-1], uv[::-1]
            obra.cara("seda", pts, uv, True)
    if recoge:
        c, h = b - ancho * 0.085, y0 + alto * lazo
        r = abs(ancho) * 0.085 + 0.018
        obra.torno("oro", (c, h, g + fuera * 0.05), [(r - 0.01, -0.028), (r + 0.006, -0.022), (r + 0.006, 0.022), (r - 0.01, 0.028)], 20, chafa=0.075 / r)
        # Borla.
        obra.torno("oro", (c, h - 0.26, g + fuera * 0.135), [(0.0, 0.0), (0.026, 0.0), (0.020, 0.10), (0.012, 0.125), (0.018, 0.14), (0.0, 0.155), (0.004, 0.156), (0.004, 0.25)], 10)


def cortina(obra, c):
    y0, y1 = c["y"] + 0.03, c["y"] + c["alto"] - 0.02
    g = c["cara"]
    fuera = c["fuera"]
    medio = c["ancho"] / 2
    barra = (c["centro"] - medio - 0.22, c["centro"] + medio + 0.22)
    obra.caja("laca", barra, (y1 - 0.02, y1 + 0.03), tuple(sorted((g + fuera * 0.07, g + fuera * 0.12))))
    for s in (-1, 1):
        pano(obra, c["centro"] + s * medio * 0.42, c["centro"] + s * (medio + 0.16), y0, y1 - 0.02, g + fuera * 0.045, fuera, True)


def dosel(base, alero, p):
    """Marco lacado sobre cuatro postes, con un faldón de seda alrededor y los paños recogidos delante."""
    x, y, z = (p["x0"], p["x1"]), (p["y0"], p["y1"]), (p["z0"], p["z1"])
    r = 0.045
    for a in x:
        for c in z:
            alero.torno("laca", (a, y[0], c), [(0.0, 0.0), (0.075, 0.0), (0.075, 0.05), (r, 0.08), (r, y[1] - y[0])], 14)
            alero.torno("bronce", (a, y[1] - 0.17, c), [(r + 0.002, 0.0), (r + 0.014, 0.008), (r + 0.014, 0.09), (r + 0.002, 0.098)], 14)
    for c in z:
        alero.caja("laca", (x[0] - 0.09, x[1] + 0.09), (y[1] - 0.07, y[1]), (c - 0.04, c + 0.04))
        cinta(alero, "x", (x[0], x[1]), (y[1] - 0.066, y[1] - 0.004), c + 0.043, 1)
    for a in x:
        alero.caja("laca", (a - 0.04, a + 0.04), (y[1] - 0.07, y[1]), z, sin=("z-", "z+"))
    # Cielo del dosel y faldón.
    alero.caja("seda", x, (y[1] - 0.012, y[1] - 0.006), z, sin=("x-", "x+", "z-", "z+"))
    pano(alero, x[0], x[1], y[1] - 0.42, y[1] - 0.06, z[1], 1, False, pliegues=16)
    for a, s in zip(x, (-1, 1)):
        pano(alero, a - s * 0.62, a, y[0] + 0.05, y[1] - 0.10, z[1] - 0.12, 1, True, pliegues=5)


def campana(obra, x, y, z, alto):
    """Campana de corte: de perfil almendrado, abierta por abajo, con púas y un asa. `y` es de donde cuelga."""
    r, h = alto * 0.36, alto * 0.72
    asa = alto - h
    base = y - alto
    obra.torno("bronce", (x, base, z), [(r * 0.90, 0.0), (r, 0.0), (r * 0.96, h * 0.4), (r * 0.80, h), (0.0, h)], 20, chafa=0.72)
    obra.torno("negro", (x, base, z), [(r * 0.90, 0.0), (r * 0.84, h * 0.4), (0.0, h * 0.7)], 20, chafa=0.72)
    obra.torno("herraje", (x, base, z), [(r * 0.995, h * 0.06), (r * 1.02, h * 0.08), (r * 0.99, h * 0.36), (r * 0.955, h * 0.38)], 20, chafa=0.72)
    obra.torno("bronce", (x, base, z), [(r * 0.24, h), (r * 0.17, h + asa * 0.8), (0.0, h + asa * 0.8)], 10)
    aro(obra, "bronce", (x, y - asa * 0.05, z), asa * 0.26, asa * 0.07, "z", 10, 5)
    for fila in range(3):
        t = 0.50 + 0.17 * fila
        rr = r * (0.94 - 0.16 * (t - 0.4) / 0.6)
        for k in (-3, -2, 2, 3) if fila < 3 else ():
            g = math.pi / 2 + k * 0.30
            px, pz = x + rr * math.cos(g), z + rr * math.sin(g) * 0.72
            obra.torno("bronce", (px, base + h * t, pz), [(0.0, -r * 0.085), (r * 0.075, 0.0), (0.0, r * 0.085)], 6)


def campanas(base, alero, p):
    """Juego de campanas en dos alturas, de la más grave a la más aguda, en un armazón lacado con remates de bronce."""
    x, y, z = (p["x0"], p["x1"]), (p["y0"], p["y1"]), (p["z0"], p["z1"])
    c = (z[0] + z[1]) / 2
    for a in (x[0] + 0.10, x[1] - 0.10):
        base.caja("piedra", (a - 0.17, a + 0.17), (y[0], y[0] + 0.10), z, sin=("y-",))
        alero.torno("bronce", (a, y[0] + 0.10, c), [(0.13, 0.0), (0.13, 0.03), (0.09, 0.09), (0.055, 0.12)], 18)
        alero.torno("laca", (a, y[0], c), [(0.05, 0.15), (0.05, 1.93)], 14)
    for h in (y[0] + 1.12, y[0] + 1.93):
        alero.caja("laca", x, (h - 0.06, h + 0.06), (c - 0.05, c + 0.05))
        cinta(alero, "x", (x[0] + 0.1, x[1] - 0.1), (h - 0.052, h + 0.052), c + 0.054, 1)
        cinta(alero, "x", (x[0] + 0.1, x[1] - 0.1), (h - 0.052, h + 0.052), c - 0.054, -1)
        for a in x:
            gang(alero, "x", a + (0.11 if a == x[0] else -0.11), (h - 0.062, h + 0.062), (c - 0.052, c + 0.052), 0.10)
    n = 8
    for k in range(n):
        campana(alero, x[0] + 0.42 + (x[1] - x[0] - 0.84) * k / (n - 1), y[0] + 1.04, c, 0.68 - 0.034 * k)
    n = 12
    for k in range(n):
        campana(alero, x[0] + 0.34 + (x[1] - x[0] - 0.68) * k / (n - 1), y[0] + 1.85, c, 0.42 - 0.015 * k)


def citara(base, alero, p, cuerdas=True):
    """Cítara de 25 cuerdas («se»): caja de laca algo combada, con sus cuerdas y puentes."""
    x, y, z = (p["x0"], p["x1"]), (p["y0"], p["y1"]), (p["z0"], p["z1"])
    n = 10
    arco = [(z[0] + (z[1] - z[0]) * k / n, y[1] - 0.04 + 0.035 * math.sin(math.pi * k / n)) for k in range(n + 1)]
    base.caja("negro", x, (y[1] - 0.13, y[1] - 0.04), z)
    for (c0, h0), (c1, h1) in zip(arco, arco[1:]):
        base.cara("laca", [(x[0], h0, c0), (x[0], h1, c1), (x[1], h1, c1), (x[1], h0, c0)], [(0, 0), (0.05, 0), (0.05, 1.4), (0, 1.4)], True)
    for a in (x[0], x[1]):
        base.cara("negro", [(a, h, c) for c, h in (arco if a == x[1] else arco[::-1])], [(0, 0)] * (n + 1))
    for a in (x[0] + 0.10, x[1] - 0.16):
        base.caja("negro", (a, a + 0.05), (y[1] - 0.04, y[1] + 0.012), (z[0] + 0.03, z[1] - 0.03), sin=("y-",))
        base.caja("laca", (a, a + 0.06), (y[0], y[1] - 0.13), (z[0] + 0.05, z[1] - 0.05), sin=("y-", "y+"))
    for k in range(17 if cuerdas else 0):
        c = z[0] + 0.05 + (z[1] - z[0] - 0.10) * k / 16
        alero.caja("oro", (x[0] + 0.12, x[1] - 0.12), (y[1] + 0.012, y[1] + 0.0145), (c - 0.0012, c + 0.0012), sin=("y-", "x-", "x+"))
        a = x[0] + 0.45 + 0.75 * k / 16
        alero.caja("oro", (a, a + 0.012), (y[1] - 0.02, y[1] + 0.012), (c - 0.008, c + 0.008), sin=("y-",))


def biombo(base, p):
    x, y, z = (p["x0"], p["x1"]), (p["y0"], p["y1"]), (p["z0"], p["z1"])
    base.caja("negro", x, y, z)
    c = z[1] + 0.012
    marco = lambda a, b, h0, h1: base.caja("laca", (a, b), (h0, h1), (z[0] - 0.02, c + 0.02))
    marco(x[0] - 0.05, x[1] + 0.05, y[1] - 0.09, y[1] + 0.03)
    marco(x[0] - 0.05, x[1] + 0.05, y[0], y[0] + 0.12)
    n = 4
    for k in range(n + 1):
        a = x[0] + (x[1] - x[0]) * k / n
        marco(a - 0.04, a + 0.04, y[0], y[1])
    # Rombos dorados pintados en cada hoja.
    for k in range(n):
        cx = x[0] + (x[1] - x[0]) * (k + 0.5) / n
        for j in range(3):
            cy = y[0] + 0.42 + j * 0.56
            for r in (0.24, 0.13):
                for q in range(4):
                    g0, g1 = q * math.pi / 2, (q + 1) * math.pi / 2
                    pts = [(cx + e * math.cos(g) * 0.72, cy + e * math.sin(g), c) for e, g in ((r, g0), (r, g1), (r - 0.035, g1), (r - 0.035, g0))]
                    base.cara("oro", pts, [(0, 0)] * 4)


def construir(plano):
    base, fuera, alero, tierra, dentro, enseres = (Obra(n) for n in ("estructura", "exterior", "alero", "terraza", "armadura", "muebles"))
    # La fachada del cuarto de Yun: al oeste la pone blender/cuarto.py, abierta.
    cuarto = Obra("fachada-cuarto"), Obra("alero-cuarto")
    muros = [p for p in plano["piezas"] if p["forma"] == "muro"]
    for p in plano["piezas"]:
        x, y, z = (p["x0"], p["x1"]), (p["y0"], p["y1"]), (p["z0"], p["z1"])
        cx, cz, ancho, fondo = sum(x) / 2, sum(z) / 2, x[1] - x[0], z[1] - z[0]
        forma = p["forma"]
        if forma == "columna":
            columna(base, alero, p)
        elif forma == "ding":
            ding(fuera, cx, y[0], cz)
        elif forma == "lampara":
            lampara(enseres, cx, y[0], cz)
        elif forma == "peldano":
            # Solo la huella y la cara que se ve al subir.
            peldano(tierra, x, y, z, p.get("mira") or ("x-" if fondo > ancho else "z-" if z[0] < -40 else "z+"))
        elif forma == "baranda":
            barandilla(fuera, p)
        elif forma == "zocalo" and y[0] < 0:
            tierra.caja("piedra", x, y, z, sin=("y-", "y+"))
        elif forma == "zocalo":
            tierra.caja("tapial", x, y, z, sin=("y-", "y+", "x-", "x+"))
            for g in z:
                tierra.caja("piedra", x, (y[1] - 0.16, y[1] + 0.004), (g - 0.03, g + 0.03), sin=("y-",))
        elif forma == "techo":
            alero.caja("madera", x, y, z)
        elif forma == "muro":
            muro(base, alero, p, plano["salon"])
        elif forma == "dintel":
            celosia(alero, p, next(m["y0"] for m in muros if abs(m["y1"] - y[1]) < 1e-6))
        elif forma == "tinaja":
            tinaja(fuera, cx, y[0], cz)
        elif forma == "pozo":
            pozo(fuera, alero, cx, y[0], cz)
        elif forma == "lena":
            lena(alero, x, y, z)
        elif forma == "hu":
            hu(enseres, cx, y[0], cz)
        elif forma == "estera":
            estera(base, p)
        elif forma == "mesa":
            mesa(base, enseres, p, round(cz * 10))
        elif forma == "campanas":
            campanas(base, enseres, p)
        elif forma == "citara":
            citara(base, enseres, p)
        elif forma == "biombo":
            biombo(base, p)
        elif forma == "estrado":
            base.caja("madera", x, y, z, sin=("y-",))
        elif forma == "asiento":
            base.caja("laca", x, (y[1] - 0.09, y[1]), z)
            base.caja("estera", (x[0] + 0.06, x[1] - 0.06), (y[1], y[1] + 0.025), (z[0] + 0.05, z[1] - 0.05), sin=("y-",))
            for a in (x[0] + 0.08, x[1] - 0.08):
                base.caja("laca", (a - 0.05, a + 0.05), (y[0], y[1] - 0.09), z)

    for s in plano["suelos"]:
        tierra.caja(s["material"], (s["x0"], s["x1"]), (s["y"] - 0.01, s["y"]), (s["z0"], s["z1"]), sin=("x-", "x+", "y-", "z-", "z+"))
    for e in plano["escaleras"]:
        escalinata(tierra, e)
    for f in plano["fachadas"]:
        fachada(base, alero, f, cuarto)
    for f in plano["faldones"]:
        faldon(fuera, alero, f)
        # Filo de la terraza sobre las galerías de abajo.
        if f.get("filo") or f["y"] < 3 and not f.get("suelto"):
            (a, b), (dx, dz) = f["cima"], f["dentro"]
            x, z = (tuple(sorted((a[k] - (0.03 * (dx, dz)[k]), b[k] + (0.4 * (dx, dz)[k])))) for k in (0, 1))
            filo(tierra, x, z, f.get("filo", 4.9))
    for t in plano["tejados"]:
        tejado(fuera, alero, dentro, tierra, t)
    for r in plano["rampas"]:
        rampa(base, r)
    for c in plano["candiles"]:
        candil(alero, c)
    for c in plano["cortinas"]:
        cortina(enseres, c)
    for p in plano["doseles"]:
        dosel(base, enseres, p)
    for m in plano["murales"]:
        mural(base, m["eje"], m["centro"], m["cara"], m["fuera"], m["y"], m["ancho"], m["escena"], m["volver"])
    for v in plano["vigas"]:
        viga_pintada(alero, v["eje"], (v["desde"], v["hasta"]), (v["y0"], v["y1"]), (v["cara"] - 0.1, v["cara"] + 0.1), v["herrajes"])
    return base, fuera, alero, tierra, dentro, enseres, *cuarto


def malla_suelo(nombre, vertices, caras, uvs, tonos, materiales, cuales, lisas=True):
    """Malla con color por vértice; `uvs`, una por vértice, y `cuales`, el material de cada cara."""
    malla = bpy.data.meshes.new(nombre)
    malla.from_pydata([(x, -z, y) for x, y, z in vertices], [], caras)
    uv = malla.uv_layers.new(name="UVMap")
    indices = np.empty(len(malla.loops), np.int32)
    malla.loops.foreach_get("vertex_index", indices)
    uv.data.foreach_set("uv", np.asarray(uvs, np.float32)[indices].ravel())
    malla.polygons.foreach_set("use_smooth", [lisas] * len(caras))
    attr = malla.color_attributes.new("Color", "FLOAT_COLOR", "POINT")
    datos = np.ones((len(vertices), 4), np.float32)
    datos[:, :3] = (np.asarray(tonos)[:, None] * np.array([1.0, 0.985, 0.96])).clip(0, 1)
    attr.data.foreach_set("color", datos.ravel())
    malla.color_attributes.active_color = attr
    for m in materiales:
        malla.materials.append(m)
    malla.polygons.foreach_set("material_index", cuales)
    objeto = bpy.data.objects.new(nombre, malla)
    bpy.context.scene.collection.objects.link(objeto)
    return objeto


def patio(plano, mats):
    """Suelo de la mitad oeste, con sus desniveles, hasta el borde del camino."""
    xs, zs, ys = (np.array(plano["patio"][k]) for k in ("xs", "zs", "y"))
    macizo = [p for p in plano["piezas"] if p["forma"] == "oculta" and p["y0"] == 0 and p["x1"] - p["x0"] > 2]
    n = len(xs)
    vertices = [(x, ys[j][i], z) for j, z in enumerate(zs) for i, x in enumerate(xs)]
    caras = [(j * n + i, (j + 1) * n + i, (j + 1) * n + i + 1, j * n + i + 1) for j in range(len(zs) - 1) for i in range(n - 1)
             if not any(p["x0"] <= xs[i] and xs[i + 1] <= p["x1"] and p["z0"] <= zs[j] and zs[j + 1] <= p["z1"] for p in macizo)]
    v = np.array(vertices)
    paso = TEXTURAS["tierra"][0]
    return malla_suelo("patio", vertices, caras, np.stack([v[:, 0], -v[:, 2]], 1) / paso, tono_suelo(v[:, 0], v[:, 2], plano["recinto"]), [mats["tierra"]], [0] * len(caras))


def camino(plano, mats):
    """El camino de carros entre las dos mitades: rodadas, paredes de tapial y bordillo. Va entero, sin espejo."""
    c, r = plano["camino"], plano["recinto"]
    medio, zs, suelo = c["medio"], np.array(c["zs"]), np.array(c["y"])
    rod = c["rodada"]
    azar = np.random.default_rng(12)
    vertices, caras, uvs, tonos, cuales = [], [], [], [], []

    def cinta(filas, uv, tono, material, al_reves=False):
        """Filas de puntos seguidas, cosidas entre sí."""
        base_, n = len(vertices), len(filas[0])
        for fila, u, t in zip(filas, uv, tono):
            vertices.extend(map(tuple, fila))
            uvs.extend(u)
            tonos.extend(t)
        for j in range(len(filas) - 1):
            for i in range(n - 1):
                a = base_ + j * n + i
                q = (a, a + n, a + n + 1, a + 1)
                caras.append(q[::-1] if al_reves else q)
                cuales.append(material)

    onda = lambda z, semilla: sum(math.sin(z * f + semilla * 1.7 + k) * p for k, (f, p) in enumerate(((0.31, 0.5), (0.83, 0.3), (2.1, 0.2))))
    # El firme.
    xs = np.unique(np.round(np.concatenate([np.linspace(-medio, medio, 33)] + [s * rod["x"] + np.linspace(-0.16, 0.16, 9) for s in (-1, 1)]), 3))
    paso = TEXTURAS["tierra"][0]
    filas, uv, tono = [], [], []
    for z, y in zip(zs, suelo):
        h = min(1, -y / 0.8)
        lado = np.abs(xs)
        borde = np.clip((medio - lado) / 0.35, 0, 1)
        huella = sum(np.exp(-(((xs - s * rod["x"] - 0.03 * onda(z, s)) / rod["ancho"]) ** 2)) for s in (-1, 1))
        alto = -huella * rod["hondo"] * (0.8 + 0.4 * onda(z, 5)) + 0.02 * np.cos(xs * 2.2) * borde + 0.014 * azar.standard_normal(len(xs)) * borde
        # Tierra caída al pie de las paredes.
        alto += h * (0.10 + 0.06 * np.array([onda(z, 8 if x < 0 else 9) for x in xs])) * np.exp(-((medio - lado) / 0.13) ** 2)
        # En las dos puntas se junta con el campo, que dibuja el juego con la rodada lisa.
        f = np.clip(min(r["z1"] - z, z - r["z0"]) / 2, 0, 1)
        lisa = -sum(np.exp(-(((xs - s * rod["x"]) / rod["ancho"]) ** 2)) for s in (-1, 1)) * rod["hondo"]
        alto = alto * f + lisa * (1 - f)
        filas.append([(x, y + a, z) for x, a in zip(xs, alto)])
        uv.append([(x / paso, -z / paso) for x in xs])
        t = tono_suelo(xs, np.full(len(xs), z), r)
        tono.append(t * (1 - 0.26 * huella) * (1 + 0.10 * borde * (1 - huella)) * (1 - 0.22 * h * (1 - borde)))
    cinta(filas, uv, tono, 0)
    # Paredes de tapial y, encima, un caballón de tierra que cae hacia el patio.
    b = c["bordillo"]
    dentro = [k for k, z in enumerate(zs) if c["norte"][0] <= z <= c["sur"][0]]
    pt, ps = TEXTURAS["tapial"][0], TEXTURAS["tierra"][0]
    for s in (-1, 1):
        pared, caballon = ([], [], []), ([], [], [])
        for k in dentro:
            z, y = zs[k], suelo[k]
            comer = lambda a: max(0, 0.022 + 0.024 * onda(z * 1.3 + a * 2.6, 20 + s) + 0.012 * math.sin(a * 48) + 0.007 * azar.random())
            punta = np.clip(min(c["sur"][0] - z, z - c["norte"][0]) / 1.2, 0, 1) ** 0.5
            # Donde el caballón se acaba, la pared se mete en el suelo: si no, asomaba un pico.
            fila, u, t = [], [], []
            for i, a in enumerate(np.linspace(y - 0.05, 0.09 * punta - 0.03, 14)):
                fila.append((s * (medio + comer(a) * min(1, (i + 1) / 3)), a, z))
                u.append((z / pt + 0.37 * s, a / pt))
                sucio = 0.30 * math.exp(-max(0, a - y) / 0.35) + 0.20 * math.exp(-abs(a) / 0.35) * (0.6 + 0.6 * onda(z * 2, 40 + s))
                t.append((0.95 - sucio) * (1 + 0.08 * onda(z * 0.8 + a, 50 + s)))
            for lista, v in zip(pared, (fila, u, t)):
                lista.append(v)
            # Junto al palacio no hay sitio: ahí es estrecho y empinado. En las puntas se desvanece.
            libre = np.clip(max((z + 13.2) / 2, (-38.2 - z) / 2), 0, 1)
            ancho = b["ancho"] + 0.5 * libre
            alto = (b["alto"] + 0.05 * onda(z * 1.7, 30 + s)) * punta
            fila, u, t = [], [], []
            for i, q in enumerate((0.0, 0.03, 0.10, 0.2, 0.34, 0.5, 0.68, 0.85, 1.0)):
                g = q * ancho
                h = alto * min(1, (g / 0.12 + 0.25)) ** 0.6 * (1 - max(0, (q - 0.3) / 0.7) ** 1.5) if i else 0.05 * punta
                h += (0.02 * onda(z * 3 + q * 4, 60 + s) + 0.006 * azar.standard_normal()) * punta if 0 < i < 8 else 0
                if i == 8:
                    h = -0.04
                fila.append((s * (medio + 0.012 + g), h, z))
                # Lo recorrido sobre un perfil liso, para que el dibujo no se estire en lo empinado.
                u.append((s * (medio + g + 0.45 * min(1, g / 0.12)) / ps, -z / ps))
                t.append(1.08 * float(tono_suelo([medio + g], [z], r)[0]) * (0.86 + 0.24 * h / b["alto"]))
            for lista, v in zip(caballon, (fila, u, t)):
                lista.append(v)
        cinta(*pared, 1, al_reves=s < 0)
        cinta(*caballon, 0, al_reves=s < 0)
    return malla_suelo("camino", vertices, caras, uvs, tonos, [mats["tierra"], mats["tapial"]], cuales)


def ruido(ancho, alto, celdas, semilla, periodico=True):
    azar = np.random.default_rng(semilla)
    cx, cy = celdas
    g = azar.random((cy + 1, cx + (0 if periodico else 1)))
    x, y = np.arange(ancho) / ancho * cx, np.arange(alto) / alto * cy
    ix, iy = x.astype(int), y.astype(int)
    fx, fy = x - ix, y - iy
    fx, fy = fx * fx * (3 - 2 * fx), (fy * fy * (3 - 2 * fy))[:, None]
    sig = (ix + 1) % cx if periodico else ix + 1
    a = g[iy][:, ix] * (1 - fx) + g[iy][:, sig] * fx
    b = g[iy + 1][:, ix] * (1 - fx) + g[iy + 1][:, sig] * fx
    return a * (1 - fy) + b * fy


def tono_suelo(x, z, r):
    """Tono de la tierra en cada punto: manchas sueltas, y se desgasta por donde se pisa."""
    x = -np.abs(np.asarray(x, float))
    z = np.asarray(z, float)
    ancho, alto = round(r["x1"] - r["x0"]) + 1, round(r["z1"] - r["z0"]) + 1
    manchas = sum(ruido(ancho, alto, (c, c), 5 + c, False) * p for c, p in ((5, 0.45), (13, 0.35), (35, 0.2)))
    i, j = np.clip(x - r["x0"], 0, ancho - 1.001), np.clip(z - r["z0"], 0, alto - 1.001)
    i0, j0 = i.astype(int), j.astype(int)
    fi, fj = i - i0, j - j0
    m = (manchas[j0, i0] * (1 - fi) + manchas[j0, i0 + 1] * fi) * (1 - fj) + (manchas[j0 + 1, i0] * (1 - fi) + manchas[j0 + 1, i0 + 1] * fi) * fj
    tono = 0.52 + 0.80 * m
    pisado = np.exp(-(((np.abs(x) - 3.6) / 1.6) ** 2)) + np.exp(-(((z + 11.5) / 1.6) ** 2)) * (x > -76)
    tono *= 1 + 0.13 * np.clip(pisado, 0, 1)
    # Alrededor se junta con el campo, que dibuja el juego: ahí el tono es siempre el mismo (TONO, en src/campo.ts).
    f = np.clip(np.minimum(np.minimum(x - r["x0"], z - r["z0"]), r["z1"] - z) / 7, 0, 1)
    f = f * f * (3 - 2 * f)
    return tono * f + 0.9 * (1 - f)


# --- Cielo ------------------------------------------------------------------


COLINAS = ((7.5, 9, 31), (4.8, 15, 32), (2.6, 26, 33))  # grados de alto, picos y semilla, de la más lejana a la más cercana


def cirros(w, h, dy):
    """Cuánto tapan las nubes, más alargadas cerca del horizonte."""
    nubes = sum(ruido(w, h, (8 * 2**k, 14 * 2**k), 20 + k) * 0.55**k for k in range(6)) / 2.1
    return np.clip((nubes - 0.47) * 3.4, 0, 1) * np.clip(dy * 5, 0, 1) * np.clip(1.5 - dy * 1.3, 0, 1)


def colina(w, grados, alto, celdas, semilla):
    linea = sum(ruido(w, 1, (celdas * 2**k, 1), semilla + 10 * k)[0] * 0.5**k for k in range(5)) / 1.9
    return np.clip((alto * (0.25 + 1.0 * linea) - grados) / 0.22 + 0.5, 0, 1)


def velo(ruta):
    """Lo que no cambia con la hora, para el cielo que pinta el juego (src/hora.ts): nubes en rojo, colinas en verde y cuál, en azul."""
    w, h = 2048, 1024
    el = ((np.arange(h) + 0.5) / h - 0.5) * math.pi
    dy, grados = np.repeat(np.sin(el)[:, None], w, 1), np.degrees(el)[:, None]
    tapa, cual = np.zeros((h, w)), np.zeros((h, w))
    for i, (alto, celdas, semilla) in enumerate(COLINAS):
        m = colina(w, grados, alto, celdas, semilla)
        cual = np.where(tapa > 0, cual * (1 - m) + i / 2 * m, i / 2)
        tapa = 1 - (1 - tapa) * (1 - m)
    img = bpy.data.images.new("velo", w, h)
    img.pixels.foreach_set(np.stack([cirros(w, h, dy), tapa, cual, np.ones((h, w))], -1).astype(np.float32).ravel())
    img.filepath_raw, img.file_format = os.path.abspath(ruta), "WEBP"
    img.save(quality=96)


def cielo(ruta, hora):
    """Panorama con cirros y colinas lejanas (mapa equirectangular)."""
    w, h = 2048, 1024
    u, v = (np.arange(w) + 0.5) / w, (np.arange(h) + 0.5) / h  # v = 0 abajo
    # Mismo convenio en Blender y en Three.js.
    az = (u - 0.5) * 2 * math.pi
    el = (v - 0.5) * math.pi
    dx, dz = np.cos(el)[:, None] * np.cos(az), np.cos(el)[:, None] * np.sin(az)
    dy = np.repeat(np.sin(el)[:, None], w, 1)
    p = {k: np.array(v) for k, v in hora["panorama"].items()}
    s = Vector(hora["sol"]).normalized()
    cos_sol = dx * s.x + dy * s.y + dz * s.z
    t = np.clip(dy, 0, 1)[..., None]
    cenit, medio, bajo = p["cenit"], p["medio"], p["bajo"]
    col = cenit + (medio - cenit) * np.exp(-t * 3.2) + (bajo - medio) * np.exp(-t * 9)
    c = np.clip(cos_sol, 0, 1)[..., None]
    col = col + p["halo"] * (p["ancho"] * c**8 + p["disco"] * c**90)
    nubes = cirros(w, h, dy)
    col = col + (p["nubes"] * (0.85 + 0.5 * c) - col) * (nubes[..., None] * p["densas"])
    # Tres cadenas de colinas, más azuladas cuanto más lejos.
    grados = np.degrees(el)[:, None]
    for (alto, celdas, semilla), tinte in zip(COLINAS, p["colinas"]):
        mascara = colina(w, grados, alto, celdas, semilla)[..., None]
        bruma = np.clip(1 - grados / alto, 0, 1)[..., None] * p["bruma"]
        color = np.array(tinte) * (1 - bruma) + bajo * 0.92 * bruma
        col = col * (1 - mascara) + color * mascara
    tierra = np.clip(-dy * 25, 0, 1)[..., None]
    col = col * (1 - tierra) + p["suelo"] * tierra
    return guardar(ruta, col, 90)


def guardar(ruta, lineal, calidad):
    """Guarda un array lineal (0–1, fila 0 abajo) como WebP sRGB y devuelve la imagen."""
    a = np.clip(lineal, 0, 1)
    srgb = np.where(a <= 0.0031308, a * 12.92, 1.055 * a ** (1 / 2.4) - 0.055)
    srgb = srgb + (np.random.default_rng(1).random(srgb.shape) - 0.5) / 255
    h, w, _ = srgb.shape
    pix = np.ones((h, w, 4), np.float32)
    pix[..., :3] = srgb
    img = bpy.data.images.new(os.path.basename(ruta), w, h)
    img.pixels.foreach_set(pix.ravel())
    img.filepath_raw = os.path.abspath(ruta)
    img.file_format = "WEBP"
    img.save(quality=calidad)
    return img


# --- Luz --------------------------------------------------------------------


def usar_gpu(escena):
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for tipo in ("OPTIX", "CUDA"):
        try:
            prefs.compute_device_type = tipo
        except TypeError:
            continue
        prefs.refresh_devices()
        activos = [d for d in prefs.devices if d.type == tipo]
        if activos:
            for d in prefs.devices:
                d.use = d.type == tipo
            escena.cycles.device = "GPU"
            print("CALCULO", activos[0].name)
            return
    print("CALCULO procesador")


def luz_indirecta(objetos, imagen_cielo, lamparas, lado, muestras, hora):
    escena = bpy.context.scene
    escena.render.engine = "CYCLES"
    usar_gpu(escena)
    escena.cycles.samples = muestras
    escena.cycles.max_bounces = 6
    escena.cycles.diffuse_bounces = 5
    mundo = bpy.data.worlds.new("cielo")
    escena.world = mundo
    mundo.use_nodes = True
    fondo = mundo.node_tree.nodes["Background"]
    tex = mundo.node_tree.nodes.new("ShaderNodeTexEnvironment")
    tex.image = imagen_cielo
    mundo.node_tree.links.new(tex.outputs["Color"], fondo.inputs["Color"])
    datos = bpy.data.lights.new("sol", "SUN")
    datos.color, datos.angle = hora["color"], 0.01
    sol = bpy.data.objects.new("sol", datos)
    d = Vector(hora["sol"]).normalized()
    sol.rotation_euler = Vector((d.x, -d.z, d.y)).to_track_quat("Z", "Y").to_euler()
    escena.collection.objects.link(sol)
    luces = []
    for x, y, z, *fuerza in lamparas:
        luz = bpy.data.lights.new("lampara", "POINT")
        luz.color, luz.shadow_soft_size = (1.0, 0.50, 0.18), 0.04
        o = bpy.data.objects.new("lampara", luz)
        o.location = (x, -z, y + 1.5)
        escena.collection.objects.link(o)
        luces.append((luz, *fuerza, 1))

    img = bpy.data.images.new("luz", lado, lado, float_buffer=True)
    img.colorspace_settings.name = "Non-Color"
    for o in objetos:
        for mat in o.data.materials:
            nodo = mat.node_tree.nodes.get("luz") or mat.node_tree.nodes.new("ShaderNodeTexImage")
            nodo.name, nodo.image = "luz", img
            mat.node_tree.nodes.active = nodo
    bpy.ops.object.select_all(action="DESELECT")
    for o in objetos:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objetos[0]

    def pasada(sol_, resto, filtro):
        datos.energy = hora["fuerza"] * sol_
        fondo.inputs["Strength"].default_value = hora["cielo"] * resto
        for luz, fuerza, *_ in luces:
            luz.energy = 95 * fuerza * resto
        img.pixels.foreach_set(np.zeros(lado * lado * 4, np.float32))
        bpy.ops.object.bake(type="DIFFUSE", pass_filter=filtro, margin=6, use_clear=True)
        pix = np.empty(lado * lado * 4, np.float32)
        img.pixels.foreach_get(pix)
        return pix.reshape(lado, lado, 4)[..., :3].copy()

    # El sol directo lo pone el juego: aquí solo entran sus rebotes.
    total = pasada(1, 0, {"INDIRECT"}) + pasada(0, 1, {"DIRECT", "INDIRECT"})
    for o in objetos:
        for mat in o.data.materials:
            nodo = mat.node_tree.nodes.get("luz")
            if nodo:
                mat.node_tree.nodes.remove(nodo)
    for dato in (datos, *(l[0] for l in luces)):
        bpy.data.lights.remove(dato)
    bpy.data.images.remove(img)
    return total


def revelar(luz, tinte):
    """Quita el grano y abre las sombras, como hace el ojo al entrar en un salón."""
    valido = (luz.sum(2, keepdims=True) > 0).astype(np.float32)
    suma, peso = luz * valido, valido.copy()
    for eje in (0, 1):
        for _ in range(2):
            suma = (np.roll(suma, 1, eje) + 2 * suma + np.roll(suma, -1, eje)) / 4
            peso = (np.roll(peso, 1, eje) + 2 * peso + np.roll(peso, -1, eje)) / 4
    lisa = np.where(valido > 0, suma / np.maximum(peso, 1e-6), 0)
    brillo = lisa.mean(2, keepdims=True)
    gris = lisa * 0.65 + brillo * np.array(tinte) * 0.35
    return gris * (1 + 1.9 * np.exp(-brillo / 0.10)) + 0.018 * valido


def desplegar(objetos):
    """Segunda capa de UV, sin solapes, para el mapa de luz."""
    bpy.ops.object.select_all(action="DESELECT")
    for o in objetos:
        capa = o.data.uv_layers.new(name="Luz")
        o.data.uv_layers.active = capa
        o.select_set(True)
    bpy.context.view_layer.objects.active = objetos[0]
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=0.0, scale_to_bounds=False)
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.average_islands_scale()
    bpy.ops.object.mode_set(mode="OBJECT")
    # Lo de fuera es enorme y su luz casi uniforme: le basta menos resolución.
    for o in objetos:
        menos = {"patio": 0.4, "terraza": 0.55}.get(o.name)
        if menos:
            capa = o.data.uv_layers["Luz"]
            uv = np.empty(len(capa.data) * 2, np.float32)
            capa.data.foreach_get("uv", uv)
            capa.data.foreach_set("uv", uv * menos)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.pack_islands(rotate=True, margin_method="FRACTION", margin=0.0012)
    bpy.ops.object.mode_set(mode="OBJECT")


def hornear_hora(nombre, con_mapa, lamparas, args, mapa, donde_cielo):
    """El cielo y la luz indirecta de un momento del día. Los de la tarde van sin apellido."""
    hora = HORAS[nombre]
    apellido = "" if nombre == "tarde" else f"-{nombre}"
    imagen_cielo = cielo(os.path.join(donde_cielo, f"cielo{apellido}.webp"), hora)
    luz = revelar(luz_indirecta(con_mapa, imagen_cielo, lamparas, args.mapa, args.muestras, hora), hora["panorama"]["revela"])
    llenos = luz[luz.sum(2) > 0]
    print("LUZ", nombre, "percentiles", np.percentile(llenos, [1, 25, 50, 75, 99, 99.9]).round(3), "ocupado", round(len(llenos) / luz[..., 0].size, 2))
    guardar(os.path.join(args.salida, f"{mapa}{apellido}.webp"), luz / hora["mapa"], 92)


def otro_palacio(plano, mats, args):
    """Uno de los otros palacios, entero. Debajo, un suelo que solo sirve para que rebote la luz."""
    base, fuera, alero, tierra = (o.objeto(mats) for o in construir({**plano, "salon": {"y0": -99}})[:4])
    con_mapa = [base, tierra]
    ejes = {e: (min(p[e + "0"] for p in plano["piezas"]), max(p[e + "1"] for p in plano["piezas"])) for e in "xz"}
    desplegar(con_mapa)
    bpy.ops.mesh.primitive_plane_add(size=1, location=(sum(ejes["x"]) / 2, -sum(ejes["z"]) / 2, 0))
    suelo = bpy.context.active_object
    suelo.scale = (ejes["x"][1] - ejes["x"][0] + 140, ejes["z"][1] - ejes["z"][0] + 140, 1)
    suelo.data.materials.append(mats["tierra"].copy())
    lamparas = [(c["x"] + c["dx"] * 0.5, c["y"] - 1.3, c["z"] + c["dz"] * 0.5, CANDIL) for c in plano["candiles"]]
    for nombre in args.horas:
        hornear_hora(nombre, con_mapa, lamparas, args, f"palacio{args.otro}-luz", bpy.app.tempdir)
    bpy.data.objects.remove(suelo)
    exportar((base, fuera, alero, tierra), os.path.join(args.salida, f"palacio{args.otro}.glb"), "NONE")


def exportar(todo, ruta, imagenes="WEBP"):
    for o in todo:
        print("MALLA", o.name, sum(len(f.vertices) - 2 for f in o.data.polygons))
        o.data.uv_layers.active_index = 0
        o.data.uv_layers[0].active_render = True
    bpy.ops.object.select_all(action="DESELECT")
    for o in todo:
        o.select_set(True)
    bpy.ops.export_scene.gltf(
        filepath=os.path.abspath(ruta), export_format="GLB", use_selection=True,
        export_image_format=imagenes, export_image_quality=80, export_vertex_color="ACTIVE", export_animations=False,
        export_lights=False, export_cameras=False, export_draco_mesh_compression_enable=True,
        export_draco_mesh_compression_level=6, export_draco_position_quantization=15,
        export_draco_texcoord_quantization=14, export_draco_color_quantization=10)


def main():
    propios = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--salida", required=True)
    p.add_argument("--muestras", type=int, default=192)
    p.add_argument("--mapa", type=int, default=2048)
    p.add_argument("--horas", nargs="+", choices=tuple(HORAS), default=[k for k, v in HORAS.items() if v["hornea"]])
    p.add_argument("--blend")
    p.add_argument("--otro", type=int, choices=(2, 3, 5))
    args = p.parse_args(propios)
    os.makedirs(args.salida, exist_ok=True)
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)

    with open(os.path.join(AQUI, f"plano{args.otro}.json" if args.otro else "plano.json"), encoding="utf-8") as f:
        plano = json.load(f)
    mats = crear_materiales()
    if args.otro:
        return otro_palacio(plano, mats, args)
    base, fuera, alero, tierra, dentro, enseres, pared, puertas = (obra.objeto(mats) for obra in construir(plano))
    suelo, hondo = patio(plano, mats), camino(plano, mats)
    con_mapa = [base, tierra, suelo, hondo, pared]
    desplegar(con_mapa)
    # La otra mitad del palacio también da sombra y rebota la luz.
    reflejo = []
    todo = (base, fuera, alero, tierra, dentro, enseres, pared, puertas, suelo, hondo)
    for o in todo[:-1]:  # El camino va entero.
        q = bpy.data.objects.new(o.name + "-reflejo", o.data)
        q.scale.x = -1
        bpy.context.scene.collection.objects.link(q)
        reflejo.append(q)
    lamparas = [((q["x0"] + q["x1"]) / 2, q["y0"], (q["z0"] + q["z1"]) / 2) for q in plano["piezas"] if q.get("forma") == "lampara"]
    # Las que están junto a una pared alumbran menos: si no, la queman.
    salon = plano["salon"]
    lamparas = [(*q, JUNTO_A_PARED) if min(q[0] - salon["x0"], salon["x1"] - q[0]) < 1 else q for q in lamparas]
    for c in plano["candiles"]:
        lamparas.append((c["x"] + c["dx"] * 0.5, c["y"] - 1.3, c["z"] + c["dz"] * 0.5, CANDIL))
    velo(os.path.join(args.salida, "cielo-velo.webp"))
    for nombre in args.horas:
        hornear_hora(nombre, con_mapa, lamparas, args, "palacio-luz", bpy.app.tempdir)
    for q in reflejo:
        bpy.data.objects.remove(q)
    if args.blend:
        bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(args.blend))
    exportar(todo, os.path.join(args.salida, "palacio.glb"))


if __name__ == "__main__":
    main()
