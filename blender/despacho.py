"""El despacho de Shen. Usa las herramientas del cuarto de Yun (cuarto.py); las medidas, de src/despacho.ts (node blender/plano.mjs).

  blender -b --python blender/despacho.py -- --ver foto.png [--ojo a alto b] [--mira a alto b]
  blender -b --python blender/despacho.py -- --salida public/modelos --calidad alta --muestras 160
  blender -b --python blender/despacho.py -- --salida public/modelos --calidad normal --muestras 160

Como el cuarto de Yun: dos versiones con los mismos objetos, `despacho-alta` y `despacho`, la del móvil. Hay que lanzar las dos.
"""
import argparse
import json
import math
import os
import random
import sys

import bpy
from mathutils import Matrix, Vector

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import cuarto as c  # noqa: E402
import palacio as p  # noqa: E402
from cuarto import canto, tubo, tramo  # noqa: E402

with open(os.path.join(AQUI, "plano-despacho.json"), encoding="utf-8") as f:
    PLANO = json.load(f)
# Las piezas de cuarto.py miden desde estas: se ponen las del despacho.
# El suelo, un dedo por encima del de la terraza, que pasa por debajo.
c.PLANO, c.SUELO, c.TECHO = PLANO, PLANO["y0"] + 0.012, PLANO["y1"]
c.ALTO = ALTO = c.TECHO - c.SUELO
c.OX, c.OZ = PLANO["puerta"]["x"], PLANO["puerta"]["z"]
A0, A1 = PLANO["x0"] - c.OX, PLANO["x1"] - c.OX
FONDO = c.OZ - PLANO["z0"]
VANO = {v["pared"]: v for v in PLANO["vanos"]}

c.PROPIAS.update({"c-tablillas": ("despacho-tablillas", (0.5, 0.5), 0.55), "c-cesta": ("despacho-cesta", (0.30, 0.30), 0.55), "c-canto": ("despacho-canto", (1, 1), 0.6)})
c.LISAS.update({
    "c-bambu": ((0.46, 0.30, 0.13), 0.5, 0), "c-bambu-2": ((0.36, 0.22, 0.09), 0.5, 0), "c-arcilla": ((0.23, 0.075, 0.04), 0.85, 0),
    "c-orilla": ((0.075, 0.095, 0.125), 0.85, 0), "c-tinta": ((0.015, 0.012, 0.01), 0.6, 0), "c-sello": ((0.25, 0.02, 0.012), 0.7, 0), "c-piedra-tinta": ((0.045, 0.048, 0.05), 0.45, 0),
})


# Son los materiales del palacio, teñidos: el juego hará la misma cuenta (`vestirCuarto`, en src/escena.ts).
TINTES = {"c-miel": ("madera", (3.0, 2.4, 1.6)), "c-suelo": ("madera", (3.4, 3.0, 2.4)), "c-enlucido": ("revoque", (1.25, 1.12, 0.9))}


def tenidos(mats):
    for nombre, (de, tinte) in TINTES.items():
        mats[nombre] = mat = mats[de].copy()
        mat.name = nombre
        n, e = mat.node_tree.nodes, mat.node_tree.links
        b = n["Principled BSDF"]
        por = n.new("ShaderNodeVectorMath")
        por.operation = "MULTIPLY"
        e.new(b.inputs["Base Color"].links[0].from_socket, por.inputs[0])
        por.inputs[1].default_value = tinte
        sale = por.outputs[0]
        if nombre == "c-suelo":  # Las tablas, más calmadas: con la veta entera, el suelo se comía el cuarto.
            calma = n.new("ShaderNodeVectorMath")
            calma.operation = "MULTIPLY_ADD"
            e.new(sale, calma.inputs[0])
            calma.inputs[1].default_value = (0.4, 0.4, 0.4)
            calma.inputs[2].default_value = (0.17, 0.105, 0.052)
            sale = calma.outputs[0]
        e.new(sale, b.inputs["Base Color"])
        p.TEXTURAS[nombre] = p.TEXTURAS[de]


def medio(que):
    x, z = c.sitio(que)
    return sum(x) / 2, sum(z) / 2


# --- La caja ------------------------------------------------------------------------


def paredes(obra, metal):
    g = 0.25
    # Norte y este, enteras; oeste, con su celosía; sur, con su puerta.
    obra.caja("c-enlucido", (A0 - g, A1 + g), (0, ALTO), (-FONDO - g, -FONDO))
    obra.caja("c-enlucido", (A1, A1 + g), (0, ALTO), (-FONDO, 0))
    v = VANO["oeste"]
    z0, z1 = -v["centro"] - v["medio"], -v["centro"] + v["medio"]
    for z, y in (((-FONDO, z0), (0, ALTO)), ((z1, 0), (0, ALTO)), ((z0, z1), (0, v["y0"])), ((z0, z1), (v["y1"], ALTO))):
        obra.caja("c-enlucido", (A0 - g, A0), y, z)
    s = VANO["sur"]
    x0, x1 = s["centro"] - s["medio"], s["centro"] + s["medio"]
    for x, y in (((A0 - g, x0), (0, ALTO)), ((x1, A1 + g), (0, ALTO)), ((x0, x1), (s["y1"], ALTO))):
        obra.caja("c-enlucido", x, y, (0, g))
    # La celosía y los marcos.
    with obra.en(A0 - 0.12, 0, -v["centro"], math.pi / 2):
        c.rejas(obra, (-v["medio"], v["medio"]), (v["y0"], v["y1"]), (-0.025, 0.025), 0.14)
    for z in (z0, z1):
        canto(obra, "c-miel", (A0 - g, A0 + 0.04), (v["y0"] - 0.06, v["y1"] + 0.06), (z - 0.06, z + 0.06), 0.01)
    for y in (v["y0"], v["y1"]):
        canto(obra, "c-miel", (A0 - g, A0 + 0.05), (y - 0.06, y + 0.06), (z0 - 0.1, z1 + 0.1), 0.01)
    for x in (x0, x1):
        canto(obra, "c-miel", (x - 0.07, x + 0.07), (0, s["y1"] + 0.07), (-0.04, g), 0.012)
    canto(obra, "c-miel", (x0 - 0.12, x1 + 0.12), (s["y1"] - 0.02, s["y1"] + 0.12), (-0.045, g), 0.012)
    # Zócalo, travesaño a media altura y carrera arriba.
    for y, sale in (((0, 0.14), 0.035), ((0.92, 1.06), 0.04), ((ALTO - 0.30, ALTO - 0.08), 0.08)):
        canto(obra, "c-miel", (A0, A1), y, (-FONDO, -FONDO + sale), 0.008)
        canto(obra, "c-miel", (A1 - sale, A1), y, (-FONDO, 0), 0.008)
        partes = [(-FONDO, 0)] if y[0] > v["y1"] or y[1] < v["y0"] else [(-FONDO, z0), (z1, 0)]
        for z in partes:
            canto(obra, "c-miel", (A0, A0 + sale), y, z, 0.008)
        for x in ([(A0, A1)] if y[0] > s["y1"] else [(A0, x0 - 0.07), (x1 + 0.07, A1)]):
            canto(obra, "c-miel", x, y, (-sale, 0), 0.008)
    # Postes redondos, con su basa de piedra y su forro de bronce.
    for x, z in ((A0, -FONDO), (A1, -FONDO), (A0, 0), (A1, 0), ((A0 + A1) / 2, -FONDO), (A0, -FONDO * 0.66), (A1, -FONDO / 2)):
        x, z = x + (0.04 if x == A0 else -0.04 if x == A1 else 0), z + (0.04 if z == -FONDO else -0.04 if z == 0 else 0)
        obra.torno("c-miel", (x, 0, z), [(0.13, 0.06), (0.125, ALTO)], 24)
        obra.torno("piedra", (x, 0, z), [(0.19, 0), (0.18, 0.05), (0.14, 0.07)], 24)
        for y in (0.07, ALTO - 0.46):
            metal.torno("herraje", (x, y, z), [(0.134, 0), (0.138, 0.02), (0.138, 0.15), (0.132, 0.17)], 24)


def hojas(obra, metal):
    """La puerta, abierta del todo, contra la pared por dentro: tablero abajo y celosía arriba. A medio abrir, el cuarto quedaba apretado."""
    s = VANO["sur"]
    for lado in (-1, 1):
        sitio = (lado * (s["medio"] + 0.08), 0, -0.07, lado * math.radians(-180))
        with obra.en(*sitio), metal.en(*sitio):
            x = tramo(0, -lado * 0.80)
            canto(obra, "laca", x, (0.06, 0.98), (-0.022, 0.022), 0.006)
            for g in (-1, 1):
                c.cuadro(obra, "c-biombo", (sum(x) / 2, 0.50, g * 0.0235), 0.66, 0.70, (0, 0, g), (0.03, 0.03, 0.5, 0.97))
            c.rejas(obra, x, (0.97, 2.46), (-0.022, 0.022))
            for g in (-1, 1):
                metal.torno("bronce", (-lado * 0.70, 1.02, g * 0.024), [(0.0, -0.03), (0.030, 0.0), (0.0, 0.03)], 14, chafa=0.45)
                p.aro(metal, "bronce", (-lado * 0.70, 0.985, g * 0.034), 0.035, 0.0055, "z", 20, 8)


class Recorte:
    """Una obra que solo se queda con lo que cae dentro de un tramo de su pared y fuera de sus huecos."""

    def __init__(self, obra, eje, tramo_, huecos):
        self.obra, self.eje, self.tramo, self.huecos = obra, eje, tramo_, huecos

    def caja(self, material, x, y, z, sin=(), encima=None):
        k = self.eje
        a0, a1 = (x, y, z)[k]
        trozos = [((max(a0, self.tramo[0]), min(a1, self.tramo[1])), y)]
        for (h0, h1), (y0, y1) in self.huecos:
            nuevos = []
            for (p0, p1), (q0, q1) in trozos:
                if p1 <= h0 or p0 >= h1 or q1 <= y0 or q0 >= y1:
                    nuevos.append(((p0, p1), (q0, q1)))
                    continue
                nuevos += [((p0, h0), (q0, q1)), ((h1, p1), (q0, q1)), ((max(p0, h0), min(p1, h1)), (q0, y0)), ((max(p0, h0), min(p1, h1)), (y1, q1))]
            trozos = nuevos
        for (p0, p1), (q0, q1) in trozos:
            if p1 - p0 > 0.004 and q1 - q0 > 0.004:
                self.obra.caja(material, (p0, p1) if k == 0 else x, (q0, q1), (p0, p1) if k == 2 else z, sin, encima)

    def cara(self, material, puntos, uvs, lisa=False):
        k = self.eje
        a = sum(q[k] for q in puntos) / len(puntos)
        y = sum(q[1] for q in puntos) / len(puntos)
        if a < self.tramo[0] or a > self.tramo[1] or any(h0 < a < h1 and y0 < y < y1 for (h0, h1), (y0, y1) in self.huecos):
            return
        largo = [min(max(q[k], self.tramo[0]), self.tramo[1]) for q in puntos]
        if max(largo) - min(largo) > 0.6:  # El friso: se recorta, con su dibujo.
            x0, x1 = min(q[k] for q in puntos), max(q[k] for q in puntos)
            u0, u1 = (next(uv[0] for q, uv in zip(puntos, uvs) if q[k] == v) for v in (x0, x1))
            uvs = [(u0 + (u1 - u0) * (v - x0) / (x1 - x0), uv[1]) for v, uv in zip(largo, uvs)]
            puntos = [tuple(v if i == k else w for i, w in enumerate(q)) for q, v in zip(puntos, largo)]
        self.obra.cara(material, puntos, uvs, lisa)


def fachada():
    """Por fuera, la misma pared del palacio, con sus postes y su friso, abierta en la puerta y en la celosía. En medidas del palacio."""
    obra = p.Obra("fachada-despacho")
    y0 = PLANO["y0"]
    for f in PLANO["fachadas"]:
        eje = 0 if f["eje"] == "x" else 2
        v = VANO["sur" if eje == 0 else "oeste"]
        centro = c.OX + v["centro"] if eje == 0 else c.OZ - v["centro"]
        # Los marcos asoman 7 cm alrededor del hueco.
        hueco = ((centro - v["medio"] - 0.02, centro + v["medio"] + 0.02), (y0 + v["y0"] - 0.05, y0 + v["y1"] + 0.06))
        recorte = Recorte(obra, eje, f["aparte"], [hueco])
        p.fachada(recorte, recorte, {k: q for k, q in f.items() if k != "aparte"})
    return obra


def suelo_y_techo(obra):
    n = round((A1 - A0) / 0.28)
    for k in range(n):
        x = (A0 + (A1 - A0) * k / n + 0.002, A0 + (A1 - A0) * (k + 1) / n - 0.002)
        obra.caja("c-suelo", x, (-0.02, 0), (-FONDO, 0), sin=("y-",))
    obra.caja("negro", (A0, A1), (-0.04, -0.01), (-FONDO, 0))
    obra.caja("c-miel", (A0 - 0.25, A1 + 0.25), (ALTO, ALTO + 0.05), (-FONDO - 0.25, 0.25))
    for z in p.reparte(-FONDO + 0.2, -0.2, 0.48):
        canto(obra, "c-miel", (A0, A1), (ALTO - 0.11, ALTO), (z - 0.045, z + 0.045), 0.01)
    for x in ((A0 + A1) / 2 - 1.2, (A0 + A1) / 2 + 1.2):
        canto(obra, "laca", (x - 0.1, x + 0.1), (ALTO - 0.33, ALTO - 0.1), (-FONDO, 0), 0.012)


# --- Los muebles ---------------------------------------------------------------------


def esteras(cosas, telas):
    for que, alto in (("estera-suya", 0.014), ("estera-visita", 0.013)):
        x, z = c.sitio(que)
        c.estera(cosas, telas, x, z, alto, "c-orilla", 0.11)
        for k in (z[0] + 0.125, z[1] - 0.14):
            telas.caja("c-orilla", (x[0] + 0.11, x[1] - 0.11), (alto, alto + 0.0015), (k, k + 0.015))
        for a in (x[0] + 0.125, x[1] - 0.14):
            telas.caja("c-orilla", (a, a + 0.015), (alto, alto + 0.0012), (z[0] + 0.14, z[1] - 0.14))


def pata(obra, metal, a, k, sa, sc, h):
    """Pata de mesa: recta, con el pie vuelto hacia dentro y su filo rojo, como la greca de las lacas."""
    canto(obra, "negro", tramo(a, a + sa * 0.085), (0.0, h), tramo(k, k + sc * 0.11), 0.012)
    canto(obra, "negro", tramo(a, a + sa * 0.085), (0.0, 0.055), tramo(k, k + sc * 0.24), 0.01)
    canto(obra, "negro", tramo(a, a + sa * 0.085), (0.05, 0.13), tramo(k + sc * 0.19, k + sc * 0.24), 0.008)
    for y in (0.014, h - 0.05):
        canto(obra, "laca", tramo(a - sa * 0.004, a + sa * 0.089), (y, y + 0.012), tramo(k - sc * 0.004, k + sc * 0.114), 0.003)
    canto(metal, "oro", tramo(a - sa * 0.008, a + sa * 0.095), (0.0, 0.012), tramo(k - sc * 0.008, k + sc * 0.248), 0.004)


def la_mesa():
    """Su centro, y su fondo y su largo en medidas propias: girada, +x es el norte y +z, el este."""
    x, z = c.sitio("mesa")
    w, largo = z[1] - z[0], x[1] - x[0]
    return (sum(x) / 2, 0, sum(z) / 2), (-w / 2, w / 2), (-largo / 2, largo / 2)


def mesa(obra, metal):
    centro, x, z = la_mesa()
    with obra.en(*centro, math.pi / 2), metal.en(*centro, math.pi / 2):
        tablero(obra, metal, x, z)


def tablero(obra, metal, x, z):
    h = 0.38
    canto(obra, "negro", x, (h - 0.05, h), z, 0.012)
    # Filo rojo alrededor del tablero y un hilo dentro.
    for y0, y1, m, g in ((h - 0.038, h - 0.026, -0.004, 0.008), (h - 0.001, h + 0.0012, 0.045, 0.012)):
        for k, sc in ((z[0] + m, 1), (z[1] - m, -1)):
            canto(obra, "laca", (x[0] + m, x[1] - m), (y0, y1), tramo(k, k + sc * g), 0.001)
        for a, sa in ((x[0] + m, 1), (x[1] - m, -1)):
            canto(obra, "laca", tramo(a, a + sa * g), (y0, y1 - 0.0004), (z[0] + m + g, z[1] - m - g), 0.001)
    canto(obra, "negro", (x[0] + 0.05, x[1] - 0.05), (h - 0.13, h - 0.05), (z[0] + 0.07, z[1] - 0.07), 0.006)
    for a, sa in ((x[0] + 0.05, -1), (x[1] - 0.05, 1)):
        c.franja(obra, c.ESES, (a + sa * 0.0015, h - 0.09, sum(z) / 2), z[1] - z[0] - 0.3, 0.062, (sa, 0, 0))
    for k, sc in ((z[0] + 0.07, -1), (z[1] - 0.07, 1)):
        c.franja(obra, c.ESES, (sum(x) / 2, h - 0.09, k + sc * 0.0015), x[1] - x[0] - 0.22, 0.062, (0, 0, sc))
    for a, sa in ((x[0] + 0.02, 1), (x[1] - 0.02, -1)):
        for k, sc in ((z[0] + 0.04, 1), (z[1] - 0.04, -1)):
            pata(obra, metal, a, k, sa, sc, h - 0.045)
            canto(metal, "herraje", tramo(a - sa * 0.022, a + sa * 0.08), (h - 0.052, h + 0.002), tramo(k - sc * 0.042, k + sc * 0.07), 0.004)


def tablilla_suelta(obra, x, z, y, ancho, largo, giro):
    with obra.en(x, y, z, giro):
        canto(obra, "c-bambu", (-ancho / 2, ancho / 2), (0, 0.008), (-largo / 2, largo / 2), 0.002)


def rollo(obra, x, y, z, r, largo, azar, etiqueta=False, funda=None):
    """Un atado de tablillas enrollado, con el extremo hacia +z: el canto en espiral es un dibujo, y así pesa muy poco."""
    n = max(10, round(18 * c.FINO))
    aro = [(math.cos(2 * math.pi * k / n), math.sin(2 * math.pi * k / n)) for k in range(n)]
    z0, z1 = z - largo / 2, z + largo / 2
    lado = funda or "c-tablillas"
    u0 = azar.random()
    for k in range(n):
        (a, b), (d, e) = aro[k], aro[(k + 1) % n]
        u, v = u0 + k / n * 0.5, u0 + (k + 1) / n * 0.5
        obra.cara(lado, [(x + a * r, y + b * r, z1), (x + a * r, y + b * r, z0), (x + d * r, y + e * r, z0), (x + d * r, y + e * r, z1)], [(u, 0.62), (u, 0.1), (v, 0.1), (v, 0.62)], True)
    giro = azar.uniform(0, 6.28)
    cg, sg = math.cos(giro), math.sin(giro)
    obra.cara("c-canto", [(x + a * r, y + b * r, z1 + 0.001) for a, b in aro], [(0.5 + (a * cg - b * sg) * 0.48, 0.5 + (a * sg + b * cg) * 0.48) for a, b in aro])
    for q in (z0 + largo * 0.2, z1 - largo * 0.2):
        p.aro(obra, "c-sello" if funda else "c-cuerda", (x, y, q), r + 0.002, 0.0035, "z", n, 4)
    if etiqueta:
        caida = azar.uniform(0.03, 0.06)
        obra.caja("c-sello", (x - 0.0015, x + 0.0015), (y - r - caida, y - r * 0.4), (z1 + 0.012, z1 + 0.015))
        canto(obra, "c-bambu", (x - 0.022, x + 0.022), (y - r - caida - 0.11, y - r - caida), (z1 + 0.014, z1 + 0.021), 0.002)
        for k in range(4):
            h = y - r - caida - 0.022 - k * 0.022
            obra.caja("c-tinta", (x - 0.009, x + azar.uniform(0.004, 0.01)), (h, h + 0.009), (z1 + 0.021, z1 + 0.0216), sin=("z-",))


def estante(obra, metal, que, semilla, giro=0.0):
    """Estantería abierta de cuatro baldas; `giro` la vuelve hacia donde mire."""
    x, z = c.sitio(que)
    w, d = sorted((x[1] - x[0], z[1] - z[0]), reverse=True)
    azar = random.Random(semilla)
    baldas = (0.09, 0.46, 0.83, 1.20)
    fundas = ("c-jin", "c-seda", "c-carmin", None, None, None, None, None, None, None, None)
    with obra.en(sum(x) / 2, 0, sum(z) / 2, giro), metal.en(sum(x) / 2, 0, sum(z) / 2, giro):
        for a in (-w / 2, w / 2 - 0.06):
            for k in (-d / 2, d / 2 - 0.06):
                canto(obra, "laca", (a, a + 0.06), (0, 1.45), (k, k + 0.06), 0.01)
                canto(metal, "oro", (a - 0.004, a + 0.064), (1.43, 1.47), (k - 0.004, k + 0.064), 0.006)
                canto(metal, "herraje", (a - 0.003, a + 0.063), (0.0, 0.07), (k - 0.003, k + 0.063), 0.004)
        for n, y in enumerate(baldas):
            canto(obra, "c-miel", (-w / 2 - 0.02, w / 2 + 0.02), (y - 0.035, y), (-d / 2 - 0.01, d / 2 + 0.01), 0.006)
            canto(obra, "negro", (-w / 2, w / 2), (y - 0.03, y - 0.012), (d / 2 + 0.008, d / 2 + 0.016), 0.002)
            a = -w / 2 + 0.07
            while True:
                r = azar.uniform(0.05, 0.072)
                if a + 2 * r > w / 2 - 0.065:
                    break
                largo = azar.uniform(0.36, 0.42)
                rollo(obra, a + r, y + r, d / 2 - 0.02 - largo / 2 - azar.uniform(0, 0.03), r, largo, azar, n > 0 and azar.random() < 0.55, azar.choice(fundas))
                if a + 3.8 * r < w / 2 - 0.065 and azar.random() < 0.75:
                    r2 = r * azar.uniform(0.72, 0.88)
                    rollo(obra, a + 2 * r, y + r + math.sqrt(max(0.0, (r + r2) ** 2 - r * r)), d / 2 - 0.05 - largo / 2, r2, largo, azar, azar.random() < 0.15, azar.choice(fundas))
                a += 2 * r + azar.uniform(0.004, 0.015)


def cesta(obra, metal, que, giro):
    x, z = c.sitio(que)
    alto = next(q for q in PLANO["muebles"] if q["que"] == que)["alto"]
    cx, cz, w, d = sum(x) / 2, sum(z) / 2, (x[1] - x[0]) / 2 - 0.02, (z[1] - z[0]) / 2 - 0.02
    pisos = 2 if alto > 0.8 else 1
    for piso in range(pisos):
        h, m = alto / pisos, 1 - 0.12 * piso
        a, b = w * m, d * m
        with obra.en(cx, piso * h, cz, giro + 0.09 * piso), metal.en(cx, piso * h, cz, giro + 0.09 * piso):
            canto(obra, "c-cesta", (-a, a), (0.02, h - 0.09), (-b, b), 0.02)
            canto(obra, "c-cesta", (-a - 0.016, a + 0.016), (h - 0.105, h - 0.012), (-b - 0.016, b + 0.016), 0.03)
            # El armazón de caña que la refuerza: cantos, bordes y asas.
            for y in (0.02, h - 0.098, h - 0.014):
                for k in (-b - 0.018, b + 0.018):
                    tubo(obra, "c-bambu-2", [(-a - 0.018, y, k), (a + 0.018, y, k)], 0.011, 8, 2)
                for q in (-a - 0.018, a + 0.018):
                    tubo(obra, "c-bambu-2", [(q, y, -b - 0.018), (q, y, b + 0.018)], 0.011, 8, 2)
            for q in (-a, a):
                for k in (-b, b):
                    tubo(obra, "c-bambu-2", [(q, 0.0, k), (q, h - 0.095, k)], 0.014, 8, 2)
            for q in (-a * 0.45, a * 0.45):
                tubo(obra, "c-cuerda", [(q, 0.02, b + 0.014), (q, h - 0.09, b + 0.03), (q, h + 0.004, b - 0.02), (q, h + 0.004, -b)], 0.006, 6, 5)
            tubo(obra, "c-cuerda", [(-a * 0.45, h - 0.13, b + 0.03), (0, h - 0.16, b + 0.035), (a * 0.45, h - 0.13, b + 0.03)], 0.005, 6, 5)
            obra.torno("c-arcilla", (0, h - 0.165, b + 0.04), [(0.0, -0.038), (0.04, 0.0), (0.0, 0.038)], 14, chafa=0.4)
            canto(obra, "c-bambu", (a * 0.6 - 0.02, a * 0.6 + 0.02), (h - 0.27, h - 0.14), (b + 0.024, b + 0.031), 0.002)
            for k in range(4):
                obra.caja("c-tinta", (a * 0.6 - 0.008, a * 0.6 + 0.008), (h - 0.17 - k * 0.022, h - 0.16 - k * 0.022), (b + 0.031, b + 0.0316), sin=("z-",))


def agrandado(obra, x, y, z, k):
    """Lo que se haga dentro crece `k` veces desde ese punto."""
    t = Matrix.Translation((x, y, z))
    return c._Sitio(obra, t @ Matrix.Scale(k, 4) @ t.inverted())


def sobre_la_mesa(obra, metal):
    centro, x, z = la_mesa()
    with obra.en(*centro, math.pi / 2), metal.en(*centro, math.pi / 2):
        punto = (0, 0.38, 0)
        with agrandado(obra, *punto, 1.3), agrandado(metal, *punto, 1.3):
            escribania(obra, metal)
        # Los rollos por leer, apilados en la punta de su izquierda.
        azar = random.Random(41)
        for a, y, q in ((-0.06, 0.0, 0), (0.08, 0.0, 1), (0.22, 0.0, 2), (0.01, 0.115, 3), (0.15, 0.115, 4)):
            rollo(obra, a, 0.38 + 0.068 + y, z[0] + 0.22, 0.068, 0.34, azar, q == 1, "c-jin" if q == 3 else None)
        # El aguamanil de bronce, con su pico y su asa, en la punta derecha.
        k = z[1] - 0.17
        metal.torno("bronce", (0.12, 0.38, k), [(0.0, 0.0), (0.06, 0.0), (0.055, 0.025), (0.092, 0.07), (0.098, 0.11), (0.07, 0.165), (0.042, 0.185), (0.05, 0.205), (0.0, 0.215)], 36)
        metal.torno("bronce", (0.12, 0.595, k), [(0.018, 0.0), (0.01, 0.02), (0.018, 0.032), (0.0, 0.04)], 16)
        tubo(metal, "bronce", [(0.12, 0.47, k - 0.085), (0.12, 0.505, k - 0.14), (0.12, 0.565, k - 0.175)], [0.02, 0.014, 0.01], 12, 6)
        tubo(metal, "bronce", [(0.12, 0.54, k + 0.05), (0.12, 0.555, k + 0.135), (0.12, 0.48, k + 0.15), (0.12, 0.44, k + 0.085)], 0.009, 8, 6)


def escribania(obra, metal):
    """Lo que tiene sobre la mesa, visto desde su sitio (-x): de izquierda (-z) a derecha."""
    y, cx, cz = 0.38, 0, 0
    # El documento abierto: tablillas de 23 cm (un chi), de pie para quien lee, una junto a otra y cosidas con dos cordones.
    w, d, n = 0.32, 0.72, 40
    for k in range(n):
        k0, k1 = cz - d / 2 + d * k / n + 0.0012, cz - d / 2 + d * (k + 1) / n - 0.0012
        h = y + 0.0075 + 0.0006 * (k % 3)
        sale = 0.004 * math.sin(k * 2.7)
        x0, x1 = cx - w / 2 + sale, cx + w / 2 + sale
        u0, u1 = k / n, (k + 1) / n
        obra.cara("c-tablillas", [(x0, h, k1), (x1, h, k1), (x1, h, k0), (x0, h, k0)], [(u1, 0), (u1, 1), (u0, 1), (u0, 0)])
        obra.caja("c-bambu-2", (x0, x1), (y, h), (k0, k1), sin=("y-", "y+"))
    for a in (-w * 0.33, w * 0.33):
        tubo(obra, "c-cuerda", [(cx + a, y + 0.0095, cz - d / 2), (cx + a, y + 0.0095, cz + d / 2 + 0.01), (cx + a - 0.03, y + 0.004, cz + d / 2 + 0.05)], 0.0022, 6, 8)
    rollo_z = cz - d / 2 - 0.035
    tubo(obra, "c-bambu-2", [(cx - w / 2, y + 0.032, rollo_z), (cx + w / 2, y + 0.032, rollo_z)], 0.032, 14, 2)
    for a in (-0.08, 0.08):
        p.aro(obra, "c-cuerda", (cx + a, y + 0.032, rollo_z), 0.034, 0.003, "x", 16, 5)
    # Pinceles con sus fundas de bambú.
    for k, a in enumerate((cz + d / 2 + 0.07, cz + d / 2 + 0.105)):
        with obra.en(cx - 0.01 * k, y + 0.008, a, 0.06 + 0.04 * k):
            tubo(obra, "laca", [(-0.12, 0, 0), (0.08, 0, 0)], 0.0065, 8, 2)
            tubo(obra, "c-tinta", [(0.08, 0, 0), (0.105, 0, 0), (0.13, 0, 0)], [0.0075, 0.006, 0.0005], 8, 3)
    tubo(obra, "c-bambu", [(cx - 0.13, y + 0.018, cz + d / 2 + 0.15), (cx + 0.11, y + 0.018, cz + d / 2 + 0.17)], 0.018, 12, 2)
    # El cuchillo de raspar, con su anilla.
    with obra.en(cx - 0.21, y + 0.006, cz + d / 2 + 0.3, 1.0), metal.en(cx - 0.21, y + 0.006, cz + d / 2 + 0.3, 1.0):
        canto(metal, "bronce", (-0.009, 0.009), (-0.004, 0.004), (-0.11, 0.09), 0.003)
        p.aro(metal, "bronce", (0, 0, 0.112), 0.022, 0.005, "y", 20, 8)
    # La piedra de moler la tinta, con su mano, y el agua.
    canto(obra, "c-piedra-tinta", (cx - 0.06, cx + 0.12), (y, y + 0.032), (cz + d / 2 + 0.23, cz + d / 2 + 0.38), 0.008)
    obra.torno("c-tinta", (cx + 0.03, y + 0.032, cz + d / 2 + 0.305), [(0.048, 0.0), (0.045, 0.0015), (0.0, 0.002)], 24)
    obra.torno("c-piedra-tinta", (cx + 0.03, y + 0.034, cz + d / 2 + 0.305), [(0.026, 0.0), (0.028, 0.012), (0.018, 0.024), (0.0, 0.026)], 20)
    metal.torno("bronce", (cx - 0.1, y, cz + d / 2 + 0.47), [(0.0, 0.0), (0.038, 0.0), (0.072, 0.035), (0.07, 0.065), (0.064, 0.066), (0.06, 0.04), (0.0, 0.025)], 32)
    # El sello de la casa, en su caja abierta, y las bolitas de arcilla.
    s = (cx - 0.04, cz - d / 2 - 0.2)
    canto(obra, "negro", (s[0] - 0.07, s[0] + 0.07), (y, y + 0.045), (s[1] - 0.07, s[1] + 0.07), 0.006)
    obra.caja("c-sello", (s[0] - 0.058, s[0] + 0.058), (y + 0.045, y + 0.046), (s[1] - 0.058, s[1] + 0.058), sin=("y-",))
    with obra.en(s[0] - 0.105, y, s[1], 0, 0):
        canto(obra, "negro", (-0.012, 0.012), (0, 0.14), (-0.07, 0.07), 0.004)
        obra.caja("c-sello", (0.012, 0.013), (0.012, 0.128), (-0.058, 0.058), sin=("x-",))
    canto(metal, "bronce", (s[0] - 0.027, s[0] + 0.027), (y + 0.046, y + 0.078), (s[1] - 0.027, s[1] + 0.027), 0.005)
    metal.torno("bronce", (s[0], y + 0.078, s[1]), [(0.022, 0.0), (0.012, 0.016), (0.0, 0.022)], 4, math.pi / 4)
    tubo(obra, "c-sello", [(s[0], y + 0.092, s[1]), (s[0] + 0.05, y + 0.07, s[1] + 0.03), (s[0] + 0.09, y + 0.008, s[1] + 0.02), (s[0] + 0.13, y + 0.006, s[1] + 0.07)], 0.0035, 6, 6)
    plato = (cx + 0.19, cz - d / 2 - 0.22)
    metal.torno("bronce", (plato[0], y, plato[1]), [(0.0, 0.0), (0.05, 0.0), (0.085, 0.024), (0.08, 0.027), (0.05, 0.01), (0.0, 0.009)], 32)
    azar = random.Random(3)
    for k in range(7):
        g, q = k * 2.4, 0.012 * math.sqrt(k)
        obra.torno("c-arcilla", (plato[0] + q * 2 * math.cos(g), y + 0.022, plato[1] + q * 2 * math.sin(g)), [(0.0, -0.01), (azar.uniform(0.014, 0.019), 0.0), (0.0, 0.011)], 10)
    # La tablilla de Ling: una tabla ancha, con sus trazos torcidos.
    with obra.en(cx - 0.16, y, cz - d / 2 - 0.42, 0.22):
        canto(obra, "c-bambu", (-0.075, 0.075), (0, 0.012), (-0.115, 0.115), 0.003)
        for i in range(3):
            for j in range(4):
                with obra.en(-0.042 + i * 0.043, 0.0122, -0.08 + j * 0.052, azar.uniform(-0.5, 0.5)):
                    for _ in range(3):
                        a, k = azar.uniform(-0.012, 0.006), azar.uniform(-0.014, 0.012)
                        h = azar.random() < 0.5
                        obra.caja("c-tinta", (a, a + (0.017 if h else 0.0035)), (0, 0.0006), (k, k + (0.0035 if h else 0.017)), sin=("y-",))


def apoyo(obra, metal):
    x, z = c.sitio("apoyo")
    cx, cz = sum(x) / 2, sum(z) / 2
    canto(obra, "negro", (cx - 0.1, cx + 0.1), (0.285, 0.315), (z[0], z[1]), 0.012)
    canto(obra, "c-jin", (cx - 0.092, cx + 0.092), (0.31, 0.352), (z[0] + 0.04, z[1] - 0.04), 0.02)
    for k in (z[0] + 0.02, z[1] - 0.04):
        canto(metal, "oro", (cx - 0.104, cx + 0.104), (0.283, 0.318), (k, k + 0.02), 0.004)
    for k in (z[0] + 0.07, z[1] - 0.07):
        canto(obra, "laca", (cx - 0.075, cx + 0.075), (0, 0.29), (k - 0.022, k + 0.022), 0.012)
        canto(obra, "negro", (cx - 0.11, cx + 0.11), (0, 0.03), (k - 0.032, k + 0.032), 0.01)


def medida(obra, metal):
    """La medida de capacidad de bronce, como el «fangsheng» de Shang Yang: una caja baja con su mango."""
    x, z = medio("medida")
    for a in (-0.22, 0.22):
        for k in (-0.13, 0.13):
            canto(obra, "negro", (x + a - 0.022, x + a + 0.022), (0, 0.22), (z + k - 0.022, z + k + 0.022), 0.006)
    canto(obra, "negro", (x - 0.27, x + 0.27), (0.21, 0.245), (z - 0.17, z + 0.17), 0.008)
    y = 0.245
    canto(metal, "bronce", (x - 0.12, x + 0.12), (y, y + 0.012), (z - 0.075, z + 0.075), 0.004)
    for a, b in (((-0.12, 0.12), (-0.075, -0.063)), ((-0.12, 0.12), (0.063, 0.075)), ((-0.12, -0.108), (-0.063, 0.063)), ((0.108, 0.12), (-0.063, 0.063))):
        canto(metal, "bronce", (x + a[0], x + a[1]), (y + 0.012, y + 0.085), (z + b[0], z + b[1]), 0.004)
    tubo(metal, "bronce", [(x + 0.12, y + 0.045, z), (x + 0.26, y + 0.045, z)], 0.018, 12, 2)


def tinaja(obra, metal):
    x, z = medio("tinaja")
    obra.torno("negro", (x, 0, z), [(0.0, 0.0), (0.17, 0.0), (0.27, 0.2), (0.28, 0.42), (0.21, 0.6), (0.14, 0.65), (0.15, 0.69)], 40)
    for y, r in ((0.22, 0.276), (0.44, 0.279)):
        obra.torno("laca", (x, y, z), [(r, 0), (r + 0.005, 0.012), (r, 0.026)], 40)
    obra.torno("laca", (x, 0.69, z), [(0.165, 0.0), (0.15, 0.025), (0.05, 0.045), (0.03, 0.07), (0.0, 0.075)], 40)


def candil(metal, que):
    x, z = medio(que)
    metal.torno("bronce", (x, 0, z), [(0.0, 0.0), (0.14, 0.0), (0.14, 0.02), (0.08, 0.05), (0.032, 0.11), (0.018, 0.16), (0.016, 0.55), (0.03, 0.58), (0.016, 0.61), (0.015, 1.05), (0.035, 1.09), (0.12, 1.12), (0.135, 1.15), (0.128, 1.155), (0.11, 1.135), (0.0, 1.128)], 36)
    c.llama(metal, (x, 1.135, z), 1.2)


def vasijas(obra, metal):
    """Dos «hu» de bronce con incrustaciones, sobre una tarima de laca."""
    x, z = c.sitio("vasijas")
    cx = sum(x) / 2
    canto(obra, "negro", x, (0.09, 0.14), z, 0.008)
    for k in (z[0] + 0.05, z[1] - 0.11):
        canto(obra, "laca", (x[0] + 0.04, x[1] - 0.04), (0, 0.09), (k, k + 0.06), 0.008)
    for k, talla in ((z[0] + 0.36, 1.25), (z[1] - 0.34, 1.05)):
        perfil = [(0.0, 0.0), (0.085, 0.0), (0.09, 0.03), (0.075, 0.05), (0.13, 0.13), (0.165, 0.23), (0.14, 0.33), (0.08, 0.41), (0.065, 0.47), (0.09, 0.53), (0.095, 0.545), (0.078, 0.548)]
        metal.torno("bronce", (cx, 0.14, k), [(r * talla, h * talla) for r, h in perfil], 36)
        for r, h in ((0.131, 0.13), (0.163, 0.245), (0.127, 0.352), (0.071, 0.44), (0.09, 0.53)):
            metal.torno("oro", (cx, 0.14 + h * talla, k), [(r * talla - 0.002, -0.006), (r * talla + 0.005, 0.0), (r * talla - 0.002, 0.008)], 36)
        for s in (-1, 1):
            p.aro(metal, "bronce", (cx, 0.14 + 0.30 * talla, k + s * 0.165 * talla), 0.028 * talla, 0.006, "x", 16, 6)
        metal.torno("bronce", (cx, 0.14 + 0.548 * talla, k), [(0.078 * talla, 0.0), (0.06 * talla, 0.02), (0.015, 0.035), (0.022, 0.055), (0.0, 0.065)], 28)


def arcon(obra, metal):
    """Arca baja de laca pintada bajo la celosía, con lo que se quiere tener a mano."""
    x, z = c.sitio("arcon")
    canto(obra, "negro", x, (0.06, 0.40), z, 0.016)
    canto(obra, "laca", (x[0] - 0.015, x[1] + 0.015), (0.385, 0.42), (z[0] - 0.015, z[1] + 0.015), 0.008)
    c.cuadro(obra, "c-biombo", (x[1] + 0.0015, 0.225, sum(z) / 2), z[1] - z[0] - 0.06, 0.28, (1, 0, 0), (0.0, 0.2, 1.0, 0.8))
    for a in x:
        for k in z:
            sa, sc = (1 if a == x[0] else -1), (1 if k == z[0] else -1)
            canto(metal, "oro", tramo(a - sa * 0.006, a + sa * 0.06), (0.05, 0.13), tramo(k - sc * 0.006, k + sc * 0.06), 0.008)
            canto(obra, "laca", tramo(a, a + sa * 0.08), (0, 0.07), tramo(k, k + sc * 0.08), 0.01)
    azar = random.Random(31)
    for k in range(3):
        rollo(obra, sum(x) / 2, 0.485, z[0] + 0.2 + k * 0.135, 0.064, 0.38, azar, False, ("c-jin", None, "c-seda")[k])
    y, k = 0.42, z[1] - 0.32
    metal.torno("bronce", (sum(x) / 2, y, k), [(0.0, 0.0), (0.06, 0.0), (0.045, 0.03), (0.11, 0.07), (0.13, 0.12), (0.12, 0.13), (0.10, 0.09), (0.0, 0.07)], 32)
    metal.torno("oro", (sum(x) / 2, y, k), [(0.129, 0.108), (0.136, 0.118), (0.129, 0.128)], 32)


def adornos(obra, metal):
    """Friso pintado, ménsulas en lo alto de los postes, vigas vestidas de bronce y la persiana de caña de la celosía."""
    v = VANO["oeste"]
    alto = ALTO - 0.46
    c.franja(obra, c.DRAGONES, ((A0 + A1) / 2, alto, -FONDO + 0.004), A1 - A0, 0.26, (0, 0, 1))
    c.franja(obra, c.DRAGONES, (A0 + 0.004, alto, -FONDO / 2), FONDO, 0.26, (1, 0, 0))
    c.franja(obra, c.DRAGONES, (A1 - 0.004, alto, -FONDO / 2), FONDO, 0.26, (-1, 0, 0))
    for y in (alto - 0.15, alto + 0.15):
        canto(obra, "laca", (A0, A1), (y - 0.018, y + 0.018), (-FONDO, -FONDO + 0.022), 0.004)
        canto(obra, "laca", (A0, A0 + 0.022), (y - 0.018, y + 0.018), (-FONDO, 0), 0.004)
        canto(obra, "laca", (A1 - 0.022, A1), (y - 0.018, y + 0.018), (-FONDO, 0), 0.004)
    for x in (A0 + 0.04, (A0 + A1) / 2, A1 - 0.04):
        z = -FONDO + 0.04
        for n, (w, h) in enumerate(((0.17, 0.62), (0.27, 0.47), (0.38, 0.32))):
            canto(obra, "negro" if n % 2 else "laca", (x - w, x + w), (ALTO - h, ALTO - h + 0.09), (z - 0.03, z + 0.15 + 0.02 * n), 0.016)
            for s in (-1, 1):
                canto(metal, "oro", (x + s * w - 0.012, x + s * w + 0.012), (ALTO - h - 0.006, ALTO - h + 0.096), (z - 0.03, z + 0.156 + 0.02 * n), 0.004)
    for x in ((A0 + A1) / 2 - 1.2, (A0 + A1) / 2 + 1.2):
        for s in (-1, 1):
            c.franja(obra, c.NUBES, (x + s * 0.1015, ALTO - 0.215, -FONDO / 2), FONDO, 0.17, (s, 0, 0))
        c.franja(obra, c.ESCALONES, (x, ALTO - 0.3315, -FONDO / 2), FONDO, 0.16, (0, -1, 0), (1, 0, 0))
        for z in (-0.25, -FONDO / 2, -FONDO + 0.25):
            canto(metal, "herraje", (x - 0.112, x + 0.112), (ALTO - 0.342, ALTO - 0.09), (z - 0.11, z + 0.11), 0.01)
    for n, que in enumerate(("estante-1", "estante-2", "estante-3", "estante-4")):
        x, z = c.sitio(que)
        cx, cz = sum(x) / 2, sum(z) / 2
        if n % 2:
            for a in (-0.27, 0.27):
                canto(obra, "negro", (cx + a - 0.2, cx + a + 0.2), (1.47, 1.66), (cz - 0.15, cz + 0.15), 0.012)
                canto(obra, "laca", (cx + a - 0.21, cx + a + 0.21), (1.655, 1.69), (cz - 0.16, cz + 0.16), 0.008)
                c.franja(obra, c.ROMBOS, (cx + a, 1.565, cz + 0.151), 0.36, 0.09, (0, 0, 1))
        else:
            perfil = [(0.0, 0.0), (0.07, 0.0), (0.06, 0.04), (0.14, 0.11), (0.17, 0.2), (0.15, 0.27), (0.1, 0.3), (0.11, 0.34), (0.095, 0.345)]
            metal.torno("bronce", (cx, 1.47, cz), perfil, 32)
            for r, h in ((0.166, 0.2), (0.105, 0.325)):
                metal.torno("oro", (cx, 1.47, cz), [(r, -0.008), (r + 0.007, 0.0), (r, 0.008)], 32)
    c.franja(obra, c.ESES, ((A0 + A1) / 2, 0.83, -FONDO + 0.003), A1 - A0, 0.14, (0, 0, 1))
    c.franja(obra, c.ESES, (A1 - 0.003, 0.83, -FONDO / 2), FONDO, 0.14, (-1, 0, 0))
    c.franja(obra, c.ESES, (A0 + 0.003, 0.83, -FONDO * 0.82), FONDO * 0.33, 0.14, (1, 0, 0))
    # La persiana, recogida arriba con dos cintas.
    zc, w, y = -v["centro"], v["medio"] + 0.06, v["y1"] - 0.02
    tubo(obra, "c-bambu", [(A0 + 0.09, y - 0.03, zc - w), (A0 + 0.09, y - 0.03, zc + w)], 0.072, 16, 2)
    for k in range(8):
        obra.caja("c-bambu-2", (A0 + 0.07, A0 + 0.082), (y - 0.1 - k * 0.016, y - 0.087 - k * 0.016), (zc - w, zc + w))
    for q in (-0.6, 0.6):
        tubo(obra, "c-sello", [(A0 + 0.07, y + 0.08, zc + q * w), (A0 + 0.175, y - 0.02, zc + q * w), (A0 + 0.1, y - 0.23, zc + q * w), (A0 + 0.09, y - 0.36, zc + q * w)], 0.008, 8, 6)


def construir():
    caja, cosas, telas, metal = (c.Taller(n) for n in ("despacho", "cosas-despacho", "telas-despacho", "metal-despacho"))
    paredes(caja, metal)
    suelo_y_techo(caja)
    esteras(cosas, telas)
    mesa(cosas, metal)
    sobre_la_mesa(cosas, metal)
    apoyo(cosas, metal)
    for k in (1, 2, 3, 4):
        estante(cosas, metal, f"estante-{k}", 10 + k)
    estante(cosas, metal, "estante-5", 15, -math.pi / 2)
    for k, giro in ((1, -0.05), (2, -0.16), (3, -0.4)):
        cesta(cosas, metal, f"cesta-{k}", giro)
    vasijas(cosas, metal)
    arcon(cosas, metal)
    adornos(cosas, metal)
    hojas(cosas, metal)
    medida(cosas, metal)
    tinaja(cosas, metal)
    c.brasero(cosas, metal)
    candil(metal, "candil")
    candil(metal, "candil-2")
    return caja, cosas, telas, metal, fachada()


def retrato(ruta, ojo, mira):
    """Foto con el sol de la tarde entrando por la celosía, para juzgar formas y materiales."""
    escena = bpy.context.scene
    escena.render.engine = "CYCLES"
    p.usar_gpu(escena)
    escena.cycles.samples, escena.cycles.use_denoising = 96, True
    escena.render.resolution_x, escena.render.resolution_y = 1536, 1024
    escena.world = mundo = bpy.data.worlds.new("v")
    mundo.use_nodes = True
    mundo.node_tree.nodes["Background"].inputs["Color"].default_value = (0.55, 0.7, 1, 1)
    mundo.node_tree.nodes["Background"].inputs["Strength"].default_value = 3.0
    # `q`: a, alto, b.
    mundo_de = lambda q: Vector((c.OX + q[0], -(c.OZ - q[2]), c.SUELO + q[1]))

    def luz(tipo, energia, color, sitio=None, hacia=None, **mas):
        l = bpy.data.lights.new("l", tipo)
        l.energy, l.color = energia, color
        for k, v in mas.items():
            setattr(l, k, v)
        o = bpy.data.objects.new("l", l)
        if sitio:
            o.location = mundo_de(sitio)
        if hacia:
            o.rotation_euler = Vector(hacia).to_track_quat("Z", "Y").to_euler()
        escena.collection.objects.link(o)

    fuera = c.Taller("fuera")
    fuera.caja("ladrillo", (A0 - 2.6, A0 - 0.25), (-0.05, 0), (-FONDO - 2, 1))
    for z in (-0.6, -2.9, -5.2):
        fuera.torno("laca", (A0 - 2.3, 0, z), [(0.14, 0), (0.14, 2.6)], 20)
    fuera.caja("laca", (A0 - 2.42, A0 - 2.18), (2.55, 2.75), (-FONDO - 2, 1))
    for y in (0.45, 0.8):
        fuera.caja("laca", (A0 - 2.55, A0 - 2.47), (y, y + 0.07), (-FONDO - 2, 1))
    for z in p.reparte(-FONDO - 1, 0.5, 0.55):
        fuera.caja("laca", (A0 - 2.55, A0 - 2.47), (0, 0.8), (z - 0.035, z + 0.035))
    fuera.objeto(MATS)
    luz("SUN", 34, (1, 0.68, 0.38), hacia=(-0.78, -0.36, 0.5), angle=0.006)
    # La claridad que rebotaría dentro: sin ella, con un solo hueco, saldría a oscuras.
    luz("AREA", 50, (1, 0.9, 0.75), sitio=((A0 + A1) / 2, ALTO - 0.45, FONDO / 2), size=4)
    for q in PLANO["llamas"]:
        luz("POINT", 14, (1, 0.5, 0.18), sitio=(q["x"] - c.OX, q["y"] + 0.15 - c.SUELO, c.OZ - q["z"]), shadow_soft_size=0.05)
    cam = bpy.data.cameras.new("c")
    cam.lens_unit, cam.angle, cam.clip_start = "FOV", math.radians(88), 0.02
    o = bpy.data.objects.new("c", cam)
    o.location = mundo_de(ojo)
    o.rotation_euler = (mundo_de(mira) - o.location).to_track_quat("-Z", "Y").to_euler()
    escena.collection.objects.link(o)
    escena.camera = o
    escena.view_settings.view_transform = "AgX"
    escena.view_settings.exposure = 1.35
    escena.render.filepath = os.path.abspath(ruta)
    bpy.ops.render.render(write_still=True)


def por_donde(sol):
    """Por dónde entra la luz por la celosía del oeste, siempre algo desde el sur y ni rasante ni a plomo. Como `porElOeste`, en src/luz.ts."""
    x, y, z = Vector(sol).normalized()
    rumbo = max(0.2, min(0.6, math.atan2(z, abs(x)) * 0.5))
    alto = max(math.radians(20), min(math.radians(36), math.asin(y)))
    return [-math.cos(rumbo) * math.cos(alto), math.sin(alto), math.sin(rumbo) * math.cos(alto)]


def alrededores(mats):
    """Lo de fuera que da luz: el suelo de las galerías. Por el norte, el este y arriba, macizo: que no se cuele el cielo."""
    obra = p.Obra("fuera")
    x0, x1, z0, z1, y = PLANO["x0"], PLANO["x1"], PLANO["z0"], PLANO["z1"], PLANO["y0"]
    obra.caja("ladrillo", (x0 - 3, x0 - 0.3), (y - 0.3, y), (z0 - 3, z1 + 3), sin=("y-",))
    obra.caja("ladrillo", (x0 - 0.3, x1 + 3), (y - 0.3, y), (z1 + 0.3, z1 + 3), sin=("y-",))
    obra.caja("tierra", (x0 - 60, x0 - 3), (-0.02, 0), (z0 - 40, z1 + 40), sin=("y-",))
    obra.caja("tapial", (x0 - 0.3, x1 + 1), (y + 3.4, y + 3.8), (z0 - 1, z1 + 0.3))
    obra.caja("tapial", (x1 + 0.3, x1 + 1), (y, y + 3.4), (z0 - 1, z1 + 0.3))
    obra.caja("tapial", (x0 - 0.3, x1 + 1), (y, y + 3.4), (z0 - 1, z0 - 0.3))
    return obra.objeto(mats)


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--ver")
    a.add_argument("--salida")
    a.add_argument("--calidad", choices=("alta", "normal"), default="alta")
    a.add_argument("--muestras", type=int, default=256)
    a.add_argument("--horas", nargs="+", default=[k for k, v in p.HORAS.items() if v["hornea"]])
    a.add_argument("--ojo", type=float, nargs=3, default=(0.6, 1.42, 0.5), help="a, alto, b")
    a.add_argument("--mira", type=float, nargs=3, default=(-1.0, 0.36, 3.6))
    args = a.parse_args(sys.argv[sys.argv.index("--") + 1 :])
    alta = args.calidad == "alta"
    c.FINO = 1.0 if alta else 0.5
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    global MATS
    MATS = mats = c.materiales()
    p.TEXTURAS["estera"] = (0.3, 0.9)
    tenidos(mats)
    objetos = [o.objeto(mats) for o in construir()]
    for o in objetos:
        print("MALLA", o.name, sum(len(f.vertices) - 2 for f in o.data.polygons))
    if args.ver:
        retrato(args.ver, args.ojo, args.mira)
    if args.salida:
        exportar(objetos, mats, args, alta)


def exportar(objetos, mats, args, alta):
    for o in list(bpy.data.objects):
        if o not in objetos:
            bpy.data.objects.remove(o)
    os.makedirs(args.salida, exist_ok=True)
    nombre = "despacho-alta" if alta else "despacho"
    fuera = alrededores(mats)
    con_mapa = objetos[:3]
    p.desplegar(con_mapa)
    args.mapa = 2048 if alta else 1024
    lamparas = [(q["x"], q["y"] + 0.12 - 1.5, q["z"], 0.4) for q in PLANO["llamas"]]
    for h in args.horas:
        # De día, el ojo se hace a la penumbra: más claridad de fuera y las llamas, en poco.
        dia = h != "noche"
        hora = p.HORAS[h]
        p.HORAS[h] = {**hora, "sol": por_donde(hora["sol"]), "fuerza": hora["fuerza"] * (3 if dia else 1.5), "cielo": hora["cielo"] * (3 if dia else 1), "mapa": hora["mapa"] / (1.6 if dia else 1.15)}
        p.hornear_hora(h, con_mapa, [(*q, f * (0.4 if dia else 1)) for *q, f in lamparas], args, f"{nombre}-luz", bpy.app.tempdir)
    bpy.data.objects.remove(fuera)
    # El juego ya tiene los materiales del palacio y los del cuarto de Yun: aquí viajan solo sus nombres, y con dibujo, los propios.
    for n, mat in mats.items():
        if not (n in c.PROPIAS and c.PROPIAS[n][0].startswith("despacho")):
            for nodo in [q for q in mat.node_tree.nodes if q.type == "TEX_IMAGE"]:
                mat.node_tree.nodes.remove(nodo)
    if not alta:
        for img in bpy.data.images:
            if max(img.size) > 512:
                k = 512 / max(img.size)
                img.scale(round(img.size[0] * k), round(img.size[1] * k))
    p.exportar(objetos, os.path.join(args.salida, nombre + ".glb"))


if __name__ == "__main__":
    main()
