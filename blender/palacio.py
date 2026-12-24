"""Construye el palacio sobre las medidas de src/plano.ts y calcula su luz.

Uso:
  node blender/plano.mjs
  blender --background --python blender/palacio.py -- --salida public/modelos
      [--muestras N] [--mapa LADO] [--blend SALIDA]

Genera palacio.glb, palacio-luz.webp (luz indirecta) y cielo.webp.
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

# Estos tres valores deben coincidir con los de src/escena.ts.
SOL_DIRECCION = Vector((-18, 12, 33)).normalized()  # del suelo hacia el sol
SOL_FUERZA = 4.6
CIELO_FUERZA = 1.5
MAPA_ESCALA = 1.6  # valor de luz que corresponde al blanco del mapa

SOL_COLOR = (1.0, 0.74, 0.46)

# Metros que cubre cada repetición de la textura.
TEXTURAS = {
    "tierra": (2.6, 0.95), "tapial": (2.4, 0.95), "revoque": (2.2, 0.9), "suelo": (2.4, 0.8),
    "madera": (1.3, 0.7), "laca": (1.2, 0.42), "losas": (2.2, 0.85), "teja": (1.0, 0.8),
    "piso": (3.6, 0.85), "herraje": (0.42, 0.4), "friso": (1.0, 0.4),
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

    def torno(self, material, centro, perfil, lados=20, desde=0.0):
        """Superficie de revolución; `perfil` es una lista de (radio, altura)."""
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
                pts = [(cx + r * math.cos(g), cy + h, cz + r * math.sin(g))
                       for r, h, g in ((r0, h0, b), (r0, h0, a), (r1, h1, a), (r1, h1, b))]
                u = lambda g: g * radio / paso
                uv = [(u(b), largo[i] / paso), (u(a), largo[i] / paso), (u(a), largo[i + 1] / paso), (u(b), largo[i + 1] / paso)]
                if r0 < 1e-5:
                    pts, uv = pts[1:], uv[1:]
                elif r1 < 1e-5:
                    pts, uv = pts[:3], uv[:3]
                self.cara(material, pts, uv, True)

    def objeto(self, materiales):
        malla = bpy.data.meshes.new(self.nombre)
        malla.from_pydata(self.vertices, [], self.caras)
        capa = malla.uv_layers.new(name="UVMap")
        capa.data.foreach_set("uv", [c for cara in self.uvs for uv in cara for c in uv])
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
        archivo = "suelo" if nombre == "piso" else nombre  # El mismo dibujo, más grande, para las terrazas.
        nodos, enlaces = mat.node_tree.nodes, mat.node_tree.links
        bsdf = nodos["Principled BSDF"]
        color = nodos.new("ShaderNodeTexImage")
        color.image = bpy.data.images.load(os.path.join(AQUI, "texturas", f"{archivo}-color.jpg"), check_existing=True)
        normal = nodos.new("ShaderNodeTexImage")
        normal.image = bpy.data.images.load(os.path.join(AQUI, "texturas", f"{archivo}-normal.jpg"), check_existing=True)
        normal.image.colorspace_settings.name = "Non-Color"
        mapa = nodos.new("ShaderNodeNormalMap")
        enlaces.new(color.outputs["Color"], bsdf.inputs["Base Color"])
        enlaces.new(normal.outputs["Color"], mapa.inputs["Color"])
        enlaces.new(mapa.outputs["Normal"], bsdf.inputs["Normal"])
        bsdf.inputs["Roughness"].default_value = rugosidad
        bsdf.inputs["Metallic"].default_value = 0.6 if nombre == "herraje" else 0
        mats[nombre] = mat
    for nombre, color, rugosidad, metal in (
        ("bronce", (0.20, 0.17, 0.10), 0.48, 0.75), ("negro", (0.02, 0.014, 0.012), 0.4, 0),
        ("oro", (0.42, 0.24, 0.07), 0.45, 0.3), ("estera", (0.38, 0.28, 0.14), 0.95, 0),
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
    caja_eje(obra, "herraje", eje, (centro - medio, centro + medio), (y0, y1), (g0, g1))
    paso, diente = TEXTURAS["herraje"][0], (y1 - y0) * 0.62
    for g, cara in ((g0, -1), (g1, 1)):
        for lado in (-1, 1):
            for k in range(3):
                a, b = y0 + (y1 - y0) * k / 3, y0 + (y1 - y0) * (k + 1) / 3
                s = centro + lado * medio
                pts = [(s, a), (s, b), (s + lado * diente, (a + b) / 2)]
                tres = [(u, v, g) if eje == "x" else (g, v, u) for u, v in pts]
                n = (Vector(tres[1]) - Vector(tres[0])).cross(Vector(tres[2]) - Vector(tres[0]))
                if n[2 if eje == "x" else 0] * cara < 0:
                    tres, pts = tres[::-1], pts[::-1]
                obra.cara("herraje", tres, [(u / paso, v / paso) for u, v in pts])


def cinta(obra, eje, largo, alto, g, cara):
    """Franja pintada: el dibujo ocupa justo el alto y se repite a lo largo."""
    (a, b), (y0, y1) = largo, alto
    paso = 4 * (y1 - y0)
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
    obra, lados = (alero, 14) if fina else (base, 20)
    obra.torno("losas", (x, y0, z), [(r + 0.16, 0), (r + 0.15, 0.07), (r + 0.05, 0.13), (r - 0.05, 0.14)], lados)
    if fina:
        obra.torno("laca", (x, y0, z), [(r, 0.1), (r * 0.9, alto - 0.36)], lados)
        c = y1 - 0.40
        alero.torno("herraje", (x, y0, z), [(r + 0.012, alto - 0.62), (r + 0.012, alto - 0.42)], lados)
        alero.caja("negro", (x - 0.2, x + 0.2), (c, c + 0.1), (z - 0.2, z + 0.2))
        return
    base.torno("laca", (x, y0, z), [(r, 0.1), (r * 1.01, 1.4), (r * 0.94, alto - 1.2), (r * 0.86, alto - 0.42)])
    # Capitel y ménsula de madera.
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


def muro(base, alero, p):
    x, y, z = (p["x0"], p["x1"]), (p["y0"], p["y1"]), (p["z0"], p["z1"])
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


def tejas(fuera, eave0, eave1, dentro, t0, t1, alto, y, paso=0.29):
    """Un faldón: del alero eave0–eave1 hacia la cumbrera t0–t1.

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

    trozos = 8
    for k in range(trozos):
        t, u = k / trozos, (k + 1) / trozos
        pts = [punto(c0 * t, t), punto(ancho + (c1 - ancho) * t, t), punto(ancho + (c1 - ancho) * u, u), punto(c0 * u, u)]
        cara_arriba(fuera, "teja", pts, [(p[0] * abs(d.x) + p[2] * abs(d.y), fondo * w) for p, w in zip(pts, (t, t, u, u))])
    n = int(ancho / paso)
    r = 0.078
    for k in range(n + 1):
        s = (ancho - n * paso) / 2 + k * paso
        tope = min(1.0, s / c0 if c0 > 0.01 else 1, (ancho - s) / (ancho - c1) if ancho - c1 > 0.01 else 1)
        largo = tope * fondo
        if largo < 0.15:
            continue
        m = max(1, round(largo / 1.05))
        for i in range(m):
            t, u = tope * i / m - 0.012, tope * (i + 1) / m
            seccion = [(-1, 0.0), (-0.62, 0.72), (0.62, 0.72), (1, 0.0)]
            # Cada teja monta un poco sobre la siguiente.
            abajo = [punto(s + a * r * 1.06, t, b * r * 1.1 + 0.018) for a, b in seccion]
            arriba = [punto(s + a * r * 0.94, u, b * r) for a, b in seccion]
            for q in range(3):
                cara_arriba(fuera, "teja", [abajo[q], abajo[q + 1], arriba[q + 1], arriba[q]],
                            [(q * 0.08 + k * 0.37, t * fondo), (q * 0.08 + 0.08 + k * 0.37, t * fondo),
                             (q * 0.08 + 0.08 + k * 0.37, u * fondo), (q * 0.08 + k * 0.37, u * fondo)])
        # Remate redondo del alero.
        centro = Vector(punto(s, -0.004, 0.012))
        dir3, up = Vector((d.x, 0, d.y)), Vector((0, 1, 0))
        aro = [centro + (dir3 * math.cos(g) + up * math.sin(g)) * r * 1.15 for g in (2 * math.pi * j / 10 for j in range(10))]
        hacia = -Vector((subida.x, 0, subida.y))
        if (aro[1] - aro[0]).cross(aro[2] - aro[0]).dot(hacia) < 0:
            aro.reverse()
        fuera.cara("teja", [tuple(p) for p in aro], [(0.05 * j, 0) for j in range(10)])


def cara_arriba(obra, material, pts, uvs):
    normal = (Vector(pts[1]) - Vector(pts[0])).cross(Vector(pts[2]) - Vector(pts[0]))
    if normal.y < 0:
        pts, uvs = pts[::-1], uvs[::-1]
    obra.cara(material, pts, uvs)


def viga_inclinada(obra, material, camino, ancho, alto):
    """Caballete que sigue una lista de puntos."""
    for a, b in zip(camino, camino[1:]):
        a, b = Vector(a), Vector(b)
        lado = (b - a).cross(Vector((0, 1, 0))).normalized() * ancho / 2
        up = Vector((0, alto, 0))
        s = [a - lado, a - lado * 0.8 + up, a + lado * 0.8 + up, a + lado]
        e = [b - lado, b - lado * 0.8 + up, b + lado * 0.8 + up, b + lado]
        for k in range(3):
            cara_arriba(obra, material, [tuple(p) for p in (s[k], s[k + 1], e[k + 1], e[k])], [(0, 0), (0.2, 0), (0.2, (b - a).length), (0, (b - a).length)])
        for tapa, giro in ((s, 1), (e, -1)):
            pts = [tuple(p) for p in tapa][::giro]
            obra.cara(material, pts, [(0, 0), (0, 0.2), (0.2, 0.2), (0.2, 0)])


def tejado(fuera, alero, t, huella):
    x0, x1, z0, z1, y, alto = (t[k] for k in ("x0", "x1", "z0", "z1", "y", "alto"))
    y += 0.02
    if "cima" in t:
        return faldon_corrido(fuera, alero, t, huella)
    if "apoyo" in t:
        alero.caja("madera", (x0, x1), (t["y"] - 0.15, t["y"]), (z0, z1))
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
        viga_inclinada(fuera, "teja", camino, 0.26, 0.24)
    d = Vector((b[0] - a[0], 0, b[1] - a[1])).normalized() * 0.35
    viga_inclinada(fuera, "teja", [(a[0] - d.x, y + alto - 0.08, a[1] - d.z), (b[0] + d.x, y + alto - 0.08, b[1] + d.z)], 0.36, 0.5)
    for p, s in ((a, -1), (b, 1)):
        q = Vector((p[0], 0, p[1])) + d * s
        fuera.caja("teja", (q.x - 0.2, q.x + 0.2), (y + alto + 0.3, y + alto + 0.72), (q.z - 0.2, q.z + 0.2))

    cabrios(alero, t, huella, t["y"] - (0.15 if "apoyo" in t else 0.3))


def cabrios(alero, t, huella, techo):
    """Las varas que asoman bajo el alero, del muro al borde."""
    x0, x1, z0, z1 = (t[k] for k in ("x0", "x1", "z0", "z1"))
    mx0, mx1, mz0, mz1 = huella
    alto = (techo - 0.11, techo + 0.01)
    for c in reparte(x0 + 0.12, x1 - 0.12, 0.45):
        for z in ((z0 + 0.06, mz0), (mz1, z1 - 0.06)):
            if z[1] - z[0] > 0.3:
                alero.caja("madera", (c - 0.045, c + 0.045), alto, z, sin=("y+",))
    for c in reparte(z0 + 0.12, z1 - 0.12, 0.45):
        if mz0 < c < mz1:
            for x in ((x0 + 0.06, mx0), (mx1, x1 - 0.06)):
                if x[1] - x[0] > 0.3:
                    alero.caja("madera", x, alto, (c - 0.045, c + 0.045), sin=("y+",))


def faldon_corrido(fuera, alero, t, huella):
    """Tejado que no llega a cumbrera: baja de la `cima` al borde por los lados en que hay vuelo."""
    x0, x1, z0, z1, alto = (t[k] for k in ("x0", "x1", "z0", "z1", "alto"))
    y = t["y"] + 0.02
    X0, X1, Z0, Z1 = (t["cima"][k] for k in ("x0", "x1", "z0", "z1"))
    lados = {"s": z1 - Z1 > 0.1, "n": Z0 - z0 > 0.1, "o": X0 - x0 > 0.1, "e": x1 - X1 > 0.1}
    datos = {"s": ((x0, z1), (x1, z1), (0, -1), (X0, Z1), (X1, Z1)), "n": ((x1, z0), (x0, z0), (0, 1), (X1, Z0), (X0, Z0)),
             "o": ((x0, z0), (x0, z1), (1, 0), (X0, Z0), (X0, Z1)), "e": ((x1, z1), (x1, z0), (-1, 0), (X1, Z1), (X1, Z0))}
    perfil = lambda u: y + alto * (u - 0.10 * math.sin(math.pi * u))
    for lado, hay in lados.items():
        if not hay:
            continue
        a, b, dentro, c, d = datos[lado]
        tejas(fuera, a, b, dentro, c, d, alto, y)
        viga_inclinada(fuera, "teja", [(c[0], y + alto - 0.06, c[1]), (d[0], y + alto - 0.06, d[1])], 0.26, 0.24)
        for bajo, cima in ((a, c), (b, d)):
            recto = abs(bajo[0] - cima[0]) < 0.05 or abs(bajo[1] - cima[1]) < 0.05
            if not recto and lado not in "sn":
                continue  # La lima de la esquina ya la pone el otro faldón.
            camino = [(bajo[0] + (cima[0] - bajo[0]) * u, perfil(u), bajo[1] + (cima[1] - bajo[1]) * u) for u in (k / 8 for k in range(9))]
            viga_inclinada(fuera, "teja", camino, 0.26, 0.22)
            if recto:
                # Extremo abierto: lo cierra un tablero.
                tapa = [(p[0], p[1] + 0.02, p[2]) for p in camino] + [(cima[0], t["y"] - 0.1, cima[1]), (bajo[0], t["y"] - 0.1, bajo[1])]
                uvs = [((p[0] + p[2]) / 1.3, p[1] / 1.3) for p in tapa]
                alero.cara("madera", tapa, uvs)
                alero.cara("madera", tapa[::-1], uvs[::-1])
    if "cuello" not in t:
        cabrios(alero, t, (X0, X1, Z0, Z1), t["y"] - 0.15)
        return
    cabrios(alero, t, huella, t["y"] - 0.3)
    # Cuerpo de madera entre los dos aleros: postes, celosía y friso.
    h0, h1 = y + alto - 0.2, y + alto + t["cuello"]
    alero.caja("negro", (X0 + 0.1, X1 - 0.1), (h0, h1), (Z0 + 0.1, Z1 - 0.1), sin=("y-", "y+"))
    for eje, (a, b), g, fuera_ in (("x", (X0, X1), Z1, 1), ("x", (X0, X1), Z0, -1), ("z", (Z0, Z1), X0, -1), ("z", (Z0, Z1), X1, 1)):
        grueso = lambda d, m: (g - fuera_ * d - m, g - fuera_ * d + m)
        postes = reparte(a + 0.1, b - 0.1, 2.0)
        for c in postes:
            caja_eje(alero, "laca", eje, (c - 0.1, c + 0.1), (h0, h1), grueso(0, 0.1), sin=("y-", "y+"))
        for c in reparte(a + 0.1, b - 0.1, 0.17):
            caja_eje(alero, "laca", eje, (c - 0.02, c + 0.02), (h0, h1 - 0.4), grueso(0.04, 0.02), sin=("y-", "y+"))
        for q in (0.5, 0.75):
            caja_eje(alero, "laca", eje, (a, b), (h0 + (h1 - h0) * q - 0.02, h0 + (h1 - h0) * q + 0.02), grueso(0.03, 0.025))
        viga_pintada(alero, eje, (a - 0.15, b + 0.15), (h1 - 0.46, h1 - 0.16), grueso(0, 0.13), postes)


def fachada(base, alero, t):
    """Lo que hay bajo un tejadillo de galería: pared encalada con puertas, y la viga de sus columnas."""
    techo = t["y"] - 0.15
    suelo = techo - 2.45
    X0, X1, Z0, Z1 = (t["cima"][k] for k in ("x0", "x1", "z0", "z1"))
    vuelo = 2.2
    oeste, este = X0 - t["x0"] > 0.1, t["x1"] - X1 > 0.1
    for eje, hay, (a, b), g, fuera_ in (("x", True, (X0, X1), Z1, 1), ("z", oeste, (Z0, Z1), X0, -1), ("z", este, (Z0, Z1), X1, 1)):
        if not hay:
            continue
        capa = lambda d0, d1: tuple(sorted((g + fuera_ * d0, g + fuera_ * d1)))
        atras = ("z-" if fuera_ > 0 else "z+") if eje == "x" else ("x-" if fuera_ > 0 else "x+")
        caja_eje(base, "revoque", eje, (a, b), (suelo, techo), capa(0, 0.05), sin=("y-", "y+", atras))
        caja_eje(base, "madera", eje, (a, b), (suelo, suelo + 0.22), capa(0, 0.09), sin=("y-", atras))
        postes = reparte(a + 0.09, b - 0.09, 2.7)
        for c in postes:
            caja_eje(base, "laca", eje, (c - 0.09, c + 0.09), (suelo, techo), capa(0, 0.13), sin=("y-", "y+", atras))
        vanos = list(zip(postes, postes[1:]))
        con_puerta = [k for k in range(len(vanos)) if eje == "x" and (k % 2 == 1 or len(vanos) == 1)]
        for k, (p, q) in enumerate(vanos):
            if k not in con_puerta:
                banda = (suelo + 1.05, suelo + 1.21)
                caja_eje(base, "laca", eje, (p, q), banda, capa(0, 0.11), sin=("y-", atras))
                for c in (p + 0.22, q - 0.22):
                    gang(alero, eje, c, banda, capa(0, 0.11), 0.12)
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
        # Viga sobre las columnas.
        g2 = g + fuera_ * vuelo
        if eje == "x":
            largo = (X0 - (vuelo if oeste else 0), X1 + (vuelo if este else 0))
        else:
            largo = (Z0, Z1 + vuelo)
        viga_pintada(alero, eje, (largo[0], largo[1]), (techo - 0.30, techo - 0.02), (g2 - 0.1, g2 + 0.1), reparte(largo[0] + 0.3, largo[1] - 0.3, 3))


def escalinata(obra, e):
    """Pretiles de tierra a los lados de una escalinata, rematados con losas."""
    abajo, alto = e["y0"], e["y1"] - e["y0"]
    largo, s = e["largo"], e["sentido"]
    cota = lambda d: abajo + alto * (1 - d / (largo + 0.35)) if d > 0 else e["y1"]

    def punto(d, lat, y):
        c = e["borde"] + s * d
        return (lat, y, c) if e["eje"] == "z" else (c, y, lat)

    for lado in (-1, 1):
        l0, l1 = sorted((e["centro"] + lado * e["medio"], e["centro"] + lado * (e["medio"] + 0.32)))
        fin = largo + 0.35
        for material, a, b, h0, h1 in (("tapial", l0 + 0.03, l1 - 0.03, None, 0.42), ("losas", l0, l1, 0.42, 0.54)):
            n = 1
            tramo = [(fin * k / n, fin * (k + 1) / n) for k in range(n)]
            for d0, d1 in tramo:
                y = lambda d, h: abajo if h is None else cota(d) + h
                caras = []
                for lat in (a, b):
                    caras.append([punto(d0, lat, y(d0, h0)), punto(d1, lat, y(d1, h0)), punto(d1, lat, y(d1, h1)), punto(d0, lat, y(d0, h1))])
                if material == "losas":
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
            p, q = punto(d0, l0 - 0.05, y0), punto(d1, l1 + 0.05, y0 + h)
            caja = [tuple(sorted((p[k], q[k]))) for k in range(3)]
            obra.caja("losas", *caja, sin=("y-",))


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
    for c in reparte(a + 0.05, b - 0.05, 0.375):
        caja_eje(fuera, "laca", eje, (c - 0.016, c + 0.016), (y + 0.14, y + 0.46), (g - 0.016, g + 0.016), sin=("y-", "y+"))


def terraza(obra, p, encima, primera):
    """Una terraza: de sus caras solo se hace lo que se ve, y del suelo, lo que no tapa la de encima."""
    x, y, z = (p["x0"], p["x1"]), (p["y0"], p["y1"]), (p["z0"], p["z1"])
    # Las altas llevan galerías en todos los lados menos el norte.
    obra.caja("tapial", x, y, z, sin=("y-", "y+") if primera else ("y-", "y+", "z+", "x-", "x+"))
    e, h = 0.03, (y[1] - 0.21, y[1] + 0.012)
    for xx, zz in (((x[0] - e, x[1] + e), (z[0] - e, z[0] + 0.4)), ((x[0] - e, x[1] + e), (z[1] - 0.4, z[1] + e)),
                   ((x[0] - e, x[0] + 0.4), (z[0] + 0.4, z[1] - 0.4)), ((x[1] - 0.4, x[1] + e), (z[0] + 0.4, z[1] - 0.4))):
        obra.caja("losas", xx, h, zz, sin=("y-",))
    solo = ("y-", "x-", "x+", "z-", "z+")
    if not encima:
        obra.caja("suelo", x, y, z, sin=solo)
        return
    X, Z = (encima["x0"], encima["x1"]), (encima["z0"], encima["z1"])
    for xx, zz in ((x, (z[0], Z[0])), (x, (Z[1], z[1])), ((x[0], X[0]), Z), ((X[1], x[1]), Z)):
        obra.caja("piso", xx, y, zz, sin=solo)


def albardilla(fuera, p):
    """Tejadillo sobre el muro del recinto."""
    en_x = p["x1"] - p["x0"] > p["z1"] - p["z0"]
    y = p["y1"]
    x0, x1, z0, z1 = p["x0"] - 0.3, p["x1"] + 0.3, p["z0"] - 0.3, p["z1"] + 0.3
    if en_x:
        c = (z0 + z1) / 2
        lados = [((x0, z1), (x1, z1), (0, -1), (x0, c), (x1, c)), ((x1, z0), (x0, z0), (0, 1), (x1, c), (x0, c))]
        cumbre = [(x0, y + 0.42, c), (x1, y + 0.42, c)]
    else:
        c = (x0 + x1) / 2
        lados = [((x0, z0), (x0, z1), (1, 0), (c, z0), (c, z1)), ((x1, z1), (x1, z0), (-1, 0), (c, z1), (c, z0))]
        cumbre = [(c, y + 0.42, z0), (c, y + 0.42, z1)]
    fuera.caja("madera", (x0 + 0.08, x1 - 0.08), (y - 0.1, y + 0.02), (z0 + 0.08, z1 - 0.08))
    for lado in lados:
        tejas(fuera, *lado, 0.45, y + 0.02)
    viga_inclinada(fuera, "teja", cumbre, 0.2, 0.18)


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
    base, fuera, alero, tierra = Obra("estructura"), Obra("exterior"), Obra("alero"), Obra("terraza")
    recinto = plano["recinto"]
    muros = [p for p in plano["piezas"] if p["material"] == "muro"]
    for p in plano["piezas"]:
        x, y, z = (p["x0"], p["x1"]), (p["y0"], p["y1"]), (p["z0"], p["z1"])
        cx, cz, ancho, fondo = sum(x) / 2, sum(z) / 2, x[1] - x[0], z[1] - z[0]
        mat, forma = p["material"], p.get("forma")
        if forma == "columna":
            columna(base, alero, p)
        elif forma == "ding":
            ding(fuera, cx, y[0], cz)
        elif forma == "lampara":
            lampara(alero, cx, y[0], cz)
        elif forma == "peldano":
            # Solo la huella y la cara que se ve al subir.
            mira = "z+" if fondo < ancho else "x-"
            tierra.caja("losas", x, y, z, sin=tuple(c for c in ("x-", "x+", "y-", "z-", "z+") if c != mira))
        elif forma == "zanca":
            pass
        elif forma == "baranda":
            barandilla(fuera, p)
        elif mat == "tierra" and y[0] == 0 and y[1] > 3:
            visible = ("z-" if z[0] >= recinto["z1"] else "z+") if ancho > fondo else ("x-" if x[0] >= recinto["x1"] else "x+")
            tierra.caja("tapial", x, y, z, sin=tuple(c for c in ("x-", "x+", "y-", "y+", "z-", "z+") if c != visible))
            albardilla(fuera, p)
        elif mat == "tierra":
            encima = next((q for q in plano["piezas"] if q["material"] == "tierra" and "forma" not in q and q["y0"] == y[1]
                           and x[0] < q["x0"] and q["x1"] < x[1] and z[0] < q["z0"] and q["z1"] < z[1]), None)
            terraza(tierra, p, encima, y[0] == 0)
        elif mat == "muro":
            muro(base, alero, p)
        elif mat == "madera" and y[1] - y[0] > 1 and min(ancho, fondo) < 0.6 and y[0] > 2:
            celosia(alero, p, next(m["y0"] for m in muros if abs(m["y1"] - y[1]) < 1e-6))
        elif mat == "laca" and y[1] - y[0] > 1.5 and y[0] > 1:
            biombo(base, p)
        elif mat == "laca" and y[0] == 0:
            # Portón: dos hojas de tablones con herrajes.
            for k in range(8):
                a = x[0] + ancho * k / 8
                base.caja("laca", (a + 0.008, a + ancho / 8 - 0.008), y, (z[0] + 0.02, z[1]), sin=("y-", "z+"))
            for h in (0.5, 1.6, 2.7):
                fuera.caja("bronce", (x[0], x[1]), (h - 0.06, h + 0.06), (z[0] - 0.005, z[0] + 0.05))
            base.caja("madera", (x[0] - 0.4, x[1] + 0.4), (3.2, 3.5), (z[0] - 0.2, z[1]))
        elif mat == "laca":
            base.caja("laca", x, (y[1] - 0.09, y[1]), z)
            base.caja("estera", (x[0] + 0.06, x[1] - 0.06), (y[1], y[1] + 0.025), (z[0] + 0.05, z[1] - 0.05), sin=("y-",))
            for a in (x[0] + 0.08, x[1] - 0.08):
                base.caja("laca", (a - 0.05, a + 0.05), (y[0], y[1] - 0.09), z)
        elif mat == "madera" and ancho < 2 and y[0] > 0:
            base.caja("laca", x, (y[1] - 0.06, y[1]), z)
            for a in (z[0] + 0.12, z[1] - 0.12):
                base.caja("laca", x, (y[0], y[1] - 0.06), (a - 0.04, a + 0.04))
        else:
            base.caja("madera", x, y, z)

    for e in plano["escaleras"]:
        escalinata(tierra, e)

    for t in plano["tejados"]:
        if "apoyo" in t:
            tejado(fuera, alero, t, tuple(t["apoyo"][k] for k in ("x0", "x1", "z0", "z1")))
            continue
        if "cima" in t and "cuello" not in t:
            tejado(fuera, alero, t, None)
            fachada(base, alero, t)
            continue
        dentro = [m for m in muros if t["x0"] < m["x0"] and m["x1"] < t["x1"] and t["z0"] < m["z0"] and m["z1"] < t["z1"]]
        huella = (min(m["x0"] for m in dentro), max(m["x1"] for m in dentro), min(m["z0"] for m in dentro), max(m["z1"] for m in dentro))
        tejado(fuera, alero, t, huella)
        techo = t["y"] - 0.3
        medio = lambda p, eje: (p[eje + "0"] + p[eje + "1"]) / 2
        cols = [p for p in plano["piezas"] if p.get("forma") == "columna" and t["x0"] < p["x0"] < t["x1"] and t["z0"] < p["z0"] < t["z1"]]
        fuera_ = lambda p: not (huella[0] < medio(p, "x") < huella[1] and huella[2] < medio(p, "z") < huella[3])
        # Vigas interiores bajo el techo, una por cada fila de columnas.
        for eje, otro in (("x", "z"), ("z", "x")):
            for c in sorted({round(medio(p, eje), 2) for p in cols if not fuera_(p)}):
                a, b = (huella[2], huella[3]) if eje == "x" else (huella[0], huella[1])
                fila = [medio(p, otro) for p in cols if not fuera_(p) and abs(medio(p, eje) - c) < 0.05]
                viga_pintada(alero, otro, (a, b), (techo - 0.34, techo), (c - 0.12, c + 0.12), [f + d for f in fila for d in (-0.95, 0.95)])
        # Pórtico: la viga que une sus columnas y las que lo atan al muro.
        portico = [p for p in cols if fuera_(p)]
        eje = "x" if max(medio(p, "x") for p in portico) - min(medio(p, "x") for p in portico) > 1 else "z"
        otro = "z" if eje == "x" else "x"
        fila, c = sorted(medio(p, eje) for p in portico), medio(portico[0], otro)
        alto = (techo - 0.90, techo - 0.56)
        medios = [(p + q) / 2 for p, q in zip(fila, fila[1:])]
        viga_pintada(alero, eje, (fila[0] - 0.4, fila[-1] + 0.4), alto, (c - 0.12, c + 0.12), medios + [f + d for f in fila for d in (-0.42, 0.42)][1:-1])
        pared = min((huella[2], huella[3]) if eje == "x" else (huella[0], huella[1]), key=lambda v: abs(v - c))
        for f in fila:
            caja_eje(alero, "madera", otro, tuple(sorted((c, pared))), alto, (f - 0.1, f + 0.1))

    # Camino de losas del portón al pie de las dos escalinatas.
    tierra.caja("losas", (-2, 2), (0, 0.012), (-13.2, 19.7), sin=("y-",))
    tierra.caja("losas", (-8.2, 8.2), (0, 0.012), (-15.7, -13.2), sin=("y-",))
    return base, fuera, alero, tierra


def patio(plano):
    """Suelo del recinto, en cuadrícula para variar su tono por vértice."""
    x0, x1, z0, z1 = (plano["recinto"][k] for k in ("x0", "x1", "z0", "z1"))
    nx, nz = round(x1 - x0), round(z1 - z0)
    tapado = [p for p in plano["piezas"] if p["material"] == "tierra" and "forma" not in p and p["y0"] == 0 and p["y1"] < 3]
    malla = bpy.data.meshes.new("patio")
    xs, zs = np.linspace(x0, x1, nx + 1), np.linspace(z0, z1, nz + 1)
    vertices = [(x, -z, 0) for z in zs for x in xs]
    caras = [(j * (nx + 1) + i, (j + 1) * (nx + 1) + i, (j + 1) * (nx + 1) + i + 1, j * (nx + 1) + i + 1) for j in range(nz) for i in range(nx)
             if not any(p["x0"] <= xs[i] and xs[i + 1] <= p["x1"] and p["z0"] <= zs[j] and zs[j + 1] <= p["z1"] for p in tapado)]
    malla.from_pydata(vertices, [], caras)
    uv = malla.uv_layers.new(name="UVMap")
    paso = TEXTURAS["tierra"][0]
    for bucle in malla.loops:
        v = malla.vertices[bucle.vertex_index].co
        uv.data[bucle.index].uv = (v.x / paso, v.y / paso)
    objeto = bpy.data.objects.new("patio", malla)
    bpy.context.scene.collection.objects.link(objeto)
    return objeto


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


def pintar(objeto, r):
    """Color por vértice del patio: se ensucia al pie de los muros y se desgasta por donde se pisa."""
    malla = objeto.data
    attr = malla.color_attributes.new("Color", "FLOAT_COLOR", "POINT")
    n = len(malla.vertices)
    datos = np.ones((n, 4), np.float32)
    co = np.empty(n * 3, np.float32)
    malla.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    x, z = co[:, 0], -co[:, 1]
    manchas = sum(ruido(round(r["x1"] - r["x0"]) + 1, round(r["z1"] - r["z0"]) + 1, (c, c), 5 + c, False) * p for c, p in ((5, 0.45), (13, 0.35), (35, 0.2))).ravel()
    tono = 0.52 + 0.80 * manchas
    # Más oscuro y húmedo al pie de los muros; más claro donde se pisa.
    borde = np.minimum.reduce([x - r["x0"], r["x1"] - x, z - r["z0"], r["z1"] - z])
    tono *= 0.80 + 0.20 * np.clip(borde / 1.6, 0, 1)
    pisado = np.exp(-(((np.abs(x) - 6) / 1.6) ** 2)) * np.clip((-z + 2) / 12, 0, 1) + np.exp(-(((z - 3) / 1.5) ** 2)) * np.clip((x - 2) / 6, 0, 1)
    tono *= 1 + 0.13 * np.clip(pisado, 0, 1)
    datos[:, :3] = (tono[:, None] * np.array([1.0, 0.985, 0.96])).clip(0, 1)
    attr.data.foreach_set("color", datos.ravel())
    malla.color_attributes.active_color = attr


# --- Cielo ------------------------------------------------------------------


def cielo(ruta):
    """Panorama de tarde con cirros y colinas lejanas (mapa equirectangular)."""
    w, h = 2048, 1024
    u, v = (np.arange(w) + 0.5) / w, (np.arange(h) + 0.5) / h  # v = 0 abajo
    # Mismo convenio en Blender y en Three.js.
    az = (u - 0.5) * 2 * math.pi
    el = (v - 0.5) * math.pi
    dx, dz = np.cos(el)[:, None] * np.cos(az), np.cos(el)[:, None] * np.sin(az)
    dy = np.repeat(np.sin(el)[:, None], w, 1)
    s = SOL_DIRECCION
    cos_sol = dx * s.x + dy * s.y + dz * s.z
    t = np.clip(dy, 0, 1)[..., None]
    cenit, medio, bajo = np.array([0.13, 0.25, 0.47]), np.array([0.36, 0.48, 0.62]), np.array([0.86, 0.72, 0.55])
    col = cenit + (medio - cenit) * np.exp(-t * 3.2) + (bajo - medio) * np.exp(-t * 9)
    c = np.clip(cos_sol, 0, 1)[..., None]
    col = col + np.array([1.0, 0.70, 0.40]) * (0.42 * c**8 + 0.9 * c**90)
    # Cirros, más alargados cerca del horizonte.
    nubes = sum(ruido(w, h, (8 * 2**k, 14 * 2**k), 20 + k) * 0.55**k for k in range(6)) / 2.1
    nubes = np.clip((nubes - 0.47) * 3.4, 0, 1) * np.clip(dy * 5, 0, 1) * np.clip(1.5 - dy * 1.3, 0, 1)
    col = col + (np.array([1.0, 0.88, 0.74]) * (0.85 + 0.5 * c) - col) * (nubes[..., None] * 0.62)
    # Tres cadenas de colinas, más azuladas cuanto más lejos.
    grados = np.degrees(el)[:, None]
    for alto, celdas, semilla, tinte in ((7.5, 9, 31, (0.46, 0.47, 0.50)), (4.8, 15, 32, (0.31, 0.32, 0.31)), (2.6, 26, 33, (0.19, 0.20, 0.14))):
        linea = sum(ruido(w, 1, (celdas * 2**k, 1), semilla + 10 * k)[0] * 0.5**k for k in range(5)) / 1.9
        cresta = alto * (0.25 + 1.0 * linea)
        mascara = np.clip((cresta - grados) / 0.22 + 0.5, 0, 1)[..., None]
        bruma = np.clip(1 - grados / alto, 0, 1)[..., None] * 0.30
        color = np.array(tinte) * (1 - bruma) + bajo * 0.92 * bruma
        col = col * (1 - mascara) + color * mascara
    tierra = np.clip(-dy * 25, 0, 1)[..., None]
    col = col * (1 - tierra) + np.array([0.34, 0.26, 0.17]) * tierra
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


def luz_indirecta(objetos, imagen_cielo, lamparas, lado, muestras):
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
    datos.color, datos.angle = SOL_COLOR, 0.01
    sol = bpy.data.objects.new("sol", datos)
    d = SOL_DIRECCION
    sol.rotation_euler = Vector((d.x, -d.z, d.y)).to_track_quat("Z", "Y").to_euler()
    escena.collection.objects.link(sol)
    luces = []
    for x, y, z in lamparas:
        luz = bpy.data.lights.new("lampara", "POINT")
        luz.color, luz.shadow_soft_size = (1.0, 0.50, 0.18), 0.04
        o = bpy.data.objects.new("lampara", luz)
        o.location = (x, -z, y + 1.5)
        escena.collection.objects.link(o)
        luces.append(luz)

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
        datos.energy = SOL_FUERZA * sol_
        fondo.inputs["Strength"].default_value = CIELO_FUERZA * resto
        for luz in luces:
            luz.energy = 95 * resto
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
    return total


def revelar(luz):
    """Quita el grano y abre las sombras, como hace el ojo al entrar en un salón."""
    valido = (luz.sum(2, keepdims=True) > 0).astype(np.float32)
    suma, peso = luz * valido, valido.copy()
    for eje in (0, 1):
        for _ in range(2):
            suma = (np.roll(suma, 1, eje) + 2 * suma + np.roll(suma, -1, eje)) / 4
            peso = (np.roll(peso, 1, eje) + 2 * peso + np.roll(peso, -1, eje)) / 4
    lisa = np.where(valido > 0, suma / np.maximum(peso, 1e-6), 0)
    brillo = lisa.mean(2, keepdims=True)
    gris = lisa * 0.65 + brillo * np.array([1.12, 1.0, 0.84]) * 0.35
    return gris * (1 + 1.9 * np.exp(-brillo / 0.10)) + 0.006 * valido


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


def main():
    propios = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--salida", required=True)
    p.add_argument("--muestras", type=int, default=192)
    p.add_argument("--mapa", type=int, default=2048)
    p.add_argument("--blend")
    args = p.parse_args(propios)
    os.makedirs(args.salida, exist_ok=True)
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)

    with open(os.path.join(AQUI, "plano.json"), encoding="utf-8") as f:
        plano = json.load(f)
    mats = crear_materiales()
    base, fuera, alero, tierra = (obra.objeto(mats) for obra in construir(plano))
    suelo = patio(plano)
    suelo.data.materials.append(mats["tierra"])
    pintar(suelo, plano["recinto"])
    con_mapa = [base, tierra, suelo]
    desplegar(con_mapa)
    imagen_cielo = cielo(os.path.join(args.salida, "cielo.webp"))
    lamparas = [((q["x0"] + q["x1"]) / 2, q["y0"], (q["z0"] + q["z1"]) / 2) for q in plano["piezas"] if q.get("forma") == "lampara"]
    luz = luz_indirecta(con_mapa, imagen_cielo, lamparas, args.mapa, args.muestras)
    luz = revelar(luz)
    llenos = luz[luz.sum(2) > 0]
    print("LUZ percentiles", np.percentile(llenos, [1, 25, 50, 75, 99, 99.9]).round(3), "ocupado", round(len(llenos) / luz[..., 0].size, 2))
    guardar(os.path.join(args.salida, "palacio-luz.webp"), luz / MAPA_ESCALA, 92)
    for o in (base, fuera, alero, tierra, suelo):
        print("MALLA", o.name, sum(len(f.vertices) - 2 for f in o.data.polygons))
        o.data.uv_layers.active_index = 0
        o.data.uv_layers[0].active_render = True
    if args.blend:
        bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(args.blend))
    bpy.ops.object.select_all(action="DESELECT")
    for o in (base, fuera, alero, tierra, suelo):
        o.select_set(True)
    bpy.ops.export_scene.gltf(
        filepath=os.path.abspath(os.path.join(args.salida, "palacio.glb")), export_format="GLB", use_selection=True,
        export_image_format="WEBP", export_image_quality=80, export_vertex_color="ACTIVE", export_animations=False,
        export_lights=False, export_cameras=False, export_draco_mesh_compression_enable=True,
        export_draco_mesh_compression_level=6, export_draco_position_quantization=15,
        export_draco_texcoord_quantization=14, export_draco_color_quantization=10)


main()
