"""Dibuja los murales del salón: cuatro escenas de un cortejo de carros y jinetes.

Uso: python blender/texturas/murales.py   (necesita Pillow y numpy)

El tema es el de los murales hallados en el palacio nº 3 de Xianyang (carros de cuatro caballos y
cortejos); el dibujo es propio, en siluetas planas con líneas finas, como en las lacas de la época.
Las escenas van en una sola imagen de dos por dos, todas hacia la derecha.
"""
import math
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from pinturas import AQUI, guardar, nube

ANCHO, ALTO = 1536, 1024  # De cada escena.
E = 2
U = ANCHO * E / 6.0  # Unidad de dibujo: la alzada de un caballo.
SUELO = 0.50

CAL = (226, 208, 172)
NEGRO, ROJO, OCRE = (38, 27, 24), (158, 42, 26), (196, 142, 66)
CASTANO, BAYO, AZUL, BLANCO = (112, 44, 28), (190, 138, 74), (62, 92, 104), (238, 226, 198)


def curva(puntos, cerrada=False, n=14):
    """Pasa suave por todos los puntos (Catmull-Rom); vale para pares o para ternas con el grosor."""
    p = np.array(puntos, float)
    p = np.vstack([p[-1], p, p[:2]]) if cerrada else np.vstack([2 * p[0] - p[1], p, 2 * p[-1] - p[-2]])
    t = np.linspace(0, 1, n, endpoint=False)[:, None]
    tramos = [0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t**2 + (3 * b - a - 3 * c + d) * t**3)
              for a, b, c, d in zip(p, p[1:], p[2:], p[3:])]
    return np.vstack([*tramos, p[-2][None]])


class Escena:
    def __init__(self, semilla):
        self.img = Image.new("RGB", (ANCHO * E, ALTO * E), CAL)
        self.d = ImageDraw.Draw(self.img)
        self.azar = np.random.default_rng(semilla)

    def px(self, p, x=0.0, y=0.0, s=1.0):
        p = np.asarray(p, float)
        return [(float((x + a * s) * U), float(ALTO * E - (y + b * s) * U)) for a, b in p[:, :2]]

    def mancha(self, p, tono, x=0.0, y=0.0, s=1.0, borde=0.0, tono_borde=CAL):
        q = self.px(p, x, y, s)
        if borde:
            self.d.line([*q, q[0], q[1]], fill=tono_borde, width=round(borde * U), joint="curve")
        self.d.polygon(q, fill=tono)

    def trazo(self, p, tono, x=0.0, y=0.0, s=1.0, grueso=None, extra=0.0):
        """Pincelada: si los puntos traen grosor, engorda y afina."""
        lejos = np.abs(np.diff(np.array(p, float)[:, :2], axis=0)).sum(1).max() * s * U
        c = curva(p, n=max(30, int(lejos / 4)))  # Sin huecos entre punto y punto.
        q = self.px(c, x, y, s)
        for k, (a, b) in enumerate(q):
            r = ((c[k, 2] * s if grueso is None else grueso) / 2 + extra) * U
            self.d.ellipse((a - r, b - r, a + r, b + r), fill=tono)
        if grueso is not None:
            self.d.line(q, fill=tono, width=max(1, round(grueso * U)), joint="curve")

    def disco(self, x, y, r, tono, grueso=None):
        a, b = self.px([(x, y)])[0]
        caja = (a - r * U, b - r * U, a + r * U, b + r * U)
        if grueso:
            self.d.ellipse(caja, outline=tono, width=round(grueso * U))
        else:
            self.d.ellipse(caja, fill=tono)


# --- Caballo: galope tendido, mirando a la derecha ----------------------------

CUERPO = [(0.80, 1.40), (0.90, 1.385), (0.98, 1.29), (1.10, 1.115), (1.145, 1.04), (1.115, 0.985), (1.05, 0.99),
          (0.97, 1.07), (0.885, 1.10), (0.80, 1.04), (0.71, 0.92), (0.655, 0.80), (0.56, 0.655), (0.38, 0.575), (0.10, 0.555),
          (-0.18, 0.60), (-0.42, 0.69), (-0.62, 0.70), (-0.76, 0.80), (-0.79, 0.93), (-0.70, 1.035), (-0.52, 1.06),
          (-0.28, 1.00), (-0.02, 0.965), (0.20, 1.01), (0.36, 1.10), (0.52, 1.26), (0.66, 1.375)]
# Cada pata, de arriba abajo: sitio y grosor.
DELANTERAS = [[(0.50, 0.74, .26), (0.70, 0.62, .15), (0.92, 0.56, .085), (1.06, 0.45, .055), (1.17, 0.35, .05), (1.25, 0.32, .062)],
              [(0.46, 0.72, .26), (0.62, 0.52, .14), (0.80, 0.40, .08), (0.82, 0.26, .052), (0.77, 0.14, .048), (0.80, 0.08, .06)]]
TRASERAS = [[(-0.58, 0.84, .34), (-0.66, 0.62, .22), (-0.80, 0.46, .105), (-1.01, 0.39, .07), (-1.16, 0.25, .05), (-1.29, 0.19, .062)],
            [(-0.54, 0.82, .34), (-0.52, 0.58, .21), (-0.60, 0.40, .10), (-0.82, 0.29, .066), (-0.90, 0.14, .048), (-1.00, 0.075, .06)]]
COLA = [(-0.72, 0.97, .05), (-0.90, 1.05, .08), (-1.08, 0.99, .12), (-1.26, 0.90, .10), (-1.42, 0.92, .02)]


def caballo(e, x, y, s, pelo, crin, arnes=ROJO, luz=None):
    luz = luz or tuple(min(255, int(c * 1.5 + 26)) for c in pelo)
    oscuro = tuple(int(c * 0.62) for c in pelo)
    e.trazo(COLA, CAL, x, y, s, extra=0.012)
    e.trazo(COLA, crin, x, y, s)
    for lejos, patas in ((1, (DELANTERAS[1], TRASERAS[1])), (0, (DELANTERAS[0], TRASERAS[0]))):
        for pata in patas:
            e.trazo(pata, CAL, x, y, s, extra=0.012)
            e.trazo(pata, oscuro if lejos else pelo, x, y, s)
            (a, b, g), (c, f, h) = pata[-2:]
            e.trazo([(c, f, h * 0.9), (c + 0.045, f - 0.02, h * 1.25)], NEGRO if pelo != NEGRO else ROJO, x, y, s)
    e.mancha(curva(CUERPO, True), pelo, x, y, s, borde=0.028)
    for pata in (DELANTERAS[0], TRASERAS[0]):  # Hombro y anca, por encima del borde.
        e.trazo(pata[:3], pelo, x, y, s)
    # Orejas y crin al viento.
    for d in (0.0, 0.06):
        e.mancha([(0.76 + d, 1.38), (0.775 + d, 1.52), (0.835 + d, 1.385)], pelo, x, y, s)
    for k in range(9):
        t = k / 8
        a, b = 0.79 - 0.52 * t, 1.42 - 0.35 * t ** 1.15
        e.trazo([(a, b, .055), (a - 0.09, b + 0.055, .04), (a - 0.20, b + 0.03 - 0.02 * t, .006)], crin, x, y, s)
    e.trazo([(0.82, 1.41, .05), (0.90, 1.46, .035), (0.96, 1.41, .006)], crin, x, y, s)
    # Líneas del cuerpo: quijada, hombro y anca.
    for p in ([(0.93, 1.27), (0.92, 1.17), (0.985, 1.115)], [(0.42, 1.02), (0.52, 0.86), (0.44, 0.70)],
              [(-0.42, 0.98), (-0.36, 0.82), (-0.50, 0.70)], [(1.075, 1.045), (1.11, 1.035)]):
        e.trazo(p, luz, x, y, s, grueso=0.011 * s)
    ex, ey = x + 0.985 * s, y + 1.235 * s
    e.disco(ex, ey, 0.026 * s, BLANCO)
    e.disco(ex + 0.004 * s, ey, 0.015 * s, NEGRO)
    # Cabezada, collera y cincha.
    for p in ([(0.86, 1.37), (0.93, 1.17)], [(1.035, 1.20), (0.985, 1.075)], [(0.93, 1.17), (1.01, 1.13), (1.10, 1.01)]):
        e.trazo(p, arnes, x, y, s, grueso=0.024 * s)
    e.trazo([(0.38, 1.10), (0.56, 0.99), (0.69, 0.86)], arnes, x, y, s, grueso=0.050 * s)
    e.trazo([(0.38, 1.10), (0.56, 0.99), (0.69, 0.86)], OCRE, x, y, s, grueso=0.014 * s)
    e.trazo([(0.12, 0.98), (0.17, 0.78), (0.13, 0.57)], arnes, x, y, s, grueso=0.034 * s)
    a = np.array(curva([(0.38, 1.10), (0.56, 0.99), (0.69, 0.86)], n=6))
    for q in a[2::3]:
        e.disco(x + q[0] * s, y + q[1] * s, 0.022 * s, BLANCO)


# --- Gente ------------------------------------------------------------------


def persona(e, x, y, s, tunica, borde, brazo, gorro="mono"):
    """De medio cuerpo, de perfil, con túnica cruzada y mangas anchas. `brazo`: por dónde pasa y dónde acaba la mano."""
    cuerpo = [(-0.20, 0.0), (-0.21, 0.24), (-0.16, 0.45), (-0.06, 0.535), (0.05, 0.53), (0.13, 0.42), (0.17, 0.22), (0.21, 0.0)]
    e.mancha(curva(cuerpo, n=10), tunica, x, y, s, borde=0.022)
    e.trazo([(0.055, 0.535), (0.02, 0.40), (-0.12, 0.24)], borde, x, y, s, grueso=0.040 * s)
    e.trazo([(-0.05, 0.53), (0.04, 0.40), (0.15, 0.30)], borde, x, y, s, grueso=0.040 * s)
    e.trazo([(-0.205, 0.17), (0.0, 0.145), (0.18, 0.17)], borde, x, y, s, grueso=0.055 * s)
    # Cabeza de perfil, con moño o gorro alto.
    e.mancha([(-0.05, 0.50), (-0.045, 0.62), (0.045, 0.62), (0.05, 0.50)], BLANCO, x, y, s)
    cara = [(-0.075, 0.74), (0.0, 0.795), (0.065, 0.76), (0.078, 0.70), (0.108, 0.672), (0.078, 0.652), (0.076, 0.612), (0.02, 0.585), (-0.06, 0.63)]
    e.mancha(curva(cara, True, 8), BLANCO, x, y, s, borde=0.016)
    pelo = [(-0.085, 0.63), (-0.105, 0.74), (-0.04, 0.815), (0.045, 0.80), (0.066, 0.755), (0.0, 0.745), (-0.028, 0.69), (-0.04, 0.62)]
    e.mancha(curva(pelo, True, 8), NEGRO, x, y, s)
    if gorro == "mono":
        e.disco(x - 0.045 * s, y + 0.85 * s, 0.050 * s, NEGRO)
        e.trazo([(-0.13, 0.835), (0.04, 0.865)], ROJO, x, y, s, grueso=0.014 * s)
    else:
        e.mancha([(-0.10, 0.795), (-0.15, 0.95), (0.015, 0.93), (0.055, 0.80)], NEGRO, x, y, s)
        e.trazo([(-0.02, 0.80), (0.01, 0.69), (0.03, 0.60)], ROJO, x, y, s, grueso=0.012 * s)
    e.trazo([(0.045, 0.712), (0.072, 0.708)], NEGRO, x, y, s, grueso=0.012 * s)
    e.trazo([(0.036, 0.738), (0.072, 0.738)], NEGRO, x, y, s, grueso=0.009 * s)
    e.trazo([(0.062, 0.640), (0.082, 0.642)], ROJO, x, y, s, grueso=0.012 * s)
    (a, b), (c, f) = brazo
    manga = [(-0.04, 0.44, .15), (a, b, .17), (c - 0.05, f - 0.03, .15)]
    e.trazo(manga, CAL, x, y, s, extra=0.010)
    e.trazo(manga, tunica, x, y, s)
    e.trazo([(c - 0.045, f + 0.055), (c - 0.03, f - 0.04), (c - 0.07, f - 0.12)], borde, x, y, s, grueso=0.036 * s)
    e.trazo([(c - 0.04, f, .045), (c + 0.03, f + 0.005, .035)], BLANCO, x, y, s)


# --- Carro y paisaje ----------------------------------------------------------


def rueda(e, x, y, r, tono, dentro):
    e.disco(x, y, r + 0.014, CAL, 0.014)
    e.disco(x, y, r, tono, 0.062)
    e.disco(x, y, r - 0.018, dentro, 0.012)
    for k in range(26):
        a = 2 * math.pi * k / 26
        p = [(x + q * math.cos(a), y + q * math.sin(a)) for q in (0.08, r - 0.05)]
        e.d.line(e.px(p), fill=tono, width=round(0.017 * U))
    e.disco(x, y, 0.105, tono)
    e.disco(x, y, 0.066, dentro)
    e.disco(x, y, 0.030, tono)


def carro(e, x, y, caja, filo, capota, estandarte=False):
    """Caja baja con barandilla, dos personas y una sombrilla redonda."""
    r = 0.56
    rueda(e, x + 0.16, y + r + 0.05, r, tuple(int(c * 0.6 + 60) for c in NEGRO), OCRE)
    piso = y + 0.80
    if estandarte:
        asta = [(x - 0.62, piso), (x - 0.86, y + 2.72)]
        e.trazo(asta, NEGRO, grueso=0.026)
        for k, tono in enumerate((ROJO, OCRE, ROJO, NEGRO)):
            z = y + 2.62 - 0.17 * k
            a = x - 0.85 + 0.022 * k
            e.trazo([(a, z, .15), (a - 0.20, z + 0.05, .13), (a - 0.40, z - 0.05, .09), (a - 0.62, z + 0.02, .008)], tono)
    else:
        # La sombrilla: una cúpula tendida con flecos.
        e.trazo([(x - 0.13, piso), (x - 0.13, y + 2.40)], NEGRO, grueso=0.034)
    persona(e, x - 0.36, piso, 1.18, caja, OCRE, ((0.08, 0.27), (0.25, 0.33)), "gorro")
    persona(e, x + 0.24, piso, 1.10, ROJO if caja != ROJO else NEGRO, BLANCO, ((0.16, 0.30), (0.40, 0.42)))
    if not estandarte:
        copa = curva([(-0.98, 0.0), (-0.72, 0.17), (-0.32, 0.285), (0.0, 0.32), (0.32, 0.285), (0.72, 0.17), (0.98, 0.0)], n=10)
        sombra = np.vstack([copa, curva([(0.98, 0.0), (0.5, 0.055), (0.0, 0.075), (-0.5, 0.055), (-0.98, 0.0)], n=10)])
        e.mancha(sombra, capota, x - 0.13, y + 2.13, borde=0.02)
        for a in (-0.62, -0.32, 0.0, 0.32, 0.62):
            e.trazo([(0, 0.31), (a * 0.62, 0.235 - abs(a) * 0.05), (a, 0.055)], OCRE, x - 0.13, y + 2.13, grueso=0.013)
        e.trazo([(-0.96, 0.005), (-0.5, 0.06), (0, 0.08), (0.5, 0.06), (0.96, 0.005)], OCRE, x - 0.13, y + 2.13, grueso=0.030)
        e.disco(x - 0.13, y + 2.47, 0.045, OCRE)
        for k in range(23):
            a = -0.94 + 1.88 * k / 22
            z = 0.08 * (1 - (a / 0.96) ** 2)
            e.trazo([(a, z), (a - 0.035, z - 0.10)], ROJO if capota != ROJO else NEGRO, x - 0.13, y + 2.13, grueso=0.013)
    # Caja: delantera más alta, celosía de rombos y cantos pintados.
    lado = [(x - 0.74, piso - 0.10), (x - 0.74, piso + 0.26), (x + 0.36, piso + 0.26), (x + 0.50, piso + 0.42), (x + 0.64, piso + 0.42), (x + 0.60, piso - 0.10)]
    e.mancha(lado, caja, borde=0.022)
    for k in range(7):
        a = x - 0.64 + 0.155 * k
        for q, tono in ((0.074, filo), (0.050, caja), (0.026, filo)):
            e.mancha([(a - q, 0.085), (a, 0.085 + q * 1.35), (a + q, 0.085), (a, 0.085 - q * 1.35)], tono, 0, piso)
    for p in ([lado[0], lado[-1]], [lado[1], lado[2], lado[3], lado[4]]):
        e.d.line(e.px(p), fill=filo, width=round(0.036 * U), joint="curve")
    rueda(e, x - 0.02, y + r, r, NEGRO, ROJO)
    return x + 0.24 + 0.40 * 1.10, piso + 0.42 * 1.10


def cuadriga(e, x, y, pelos, crin, arnes, **cosas):
    manos = carro(e, x, y, **cosas)
    s, lugar = 1.0, lambda k: (x + 2.12 + 0.165 * k, y + 0.085 * k)
    # Lanza del carro, por detrás del primer caballo.
    e.trazo([(x + 0.45, y + 0.72, .06), (x + 1.3, y + 0.78, .055), (x + 2.5, y + 1.05, .045)], NEGRO)
    for k in (3, 2, 1, 0):
        a, b = lugar(k)
        caballo(e, a, b, s, pelos[k % len(pelos)], crin, arnes)
    for k in range(4):
        a, b = lugar(k)
        e.trazo([(manos[0] + 0.03, manos[1]), ((manos[0] + a + 0.5) / 2, manos[1] + 0.02 + 0.03 * k), (a + 0.50, b + 1.27 + 0.01 * k)], NEGRO, grueso=0.010)


def arbol(e, x, y, alto, copa, tronco=NEGRO):
    """Copa alta, de llama, con las ramas dibujadas encima."""
    e.trazo([(x, y, .075), (x + 0.02, y + alto * 0.45, .05), (x, y + alto * 0.92, .012)], tronco)
    forma = [(0.0, 1.0), (0.09, 0.84), (0.155, 0.66), (0.165, 0.48), (0.10, 0.34), (0.0, 0.30), (-0.10, 0.34), (-0.165, 0.48), (-0.155, 0.66), (-0.09, 0.84)]
    e.mancha(curva(forma, True, 8), copa, x, y, alto)
    claro = tuple(min(255, c + 62) for c in copa)
    e.trazo([(0, 0.02, .024), (0.004, 0.45, .016), (0, 0.93, .004)], tronco, x, y, alto)
    for k in range(7):
        z, largo = 0.36 + 0.078 * k, 0.125 - 0.012 * abs(k - 2) - 0.004 * k
        for lado in (-1, 1):
            e.trazo([(0, z), (lado * largo * 0.6, z + 0.025), (lado * largo, z + 0.080)], claro, x, y, alto, grueso=0.015)


def nubes(e, sitios, tono):
    for x, y, s, lado in sitios:
        e.trazo([(0.0 * lado, 0.0, .02), (0.16 * lado, 0.09, .05), (0.30 * lado, 0.02, .05), (0.24 * lado, -0.07, .04), (0.17 * lado, -0.02, .018)], tono, x, y, s)
        e.trazo([(0.02 * lado, 0.0, .03), (-0.22 * lado, 0.05, .045), (-0.55 * lado, -0.02, .006)], tono, x, y, s)


def aves(e, sitios):
    for x, y, s in sitios:
        e.trazo([(-0.26, 0.10, .01), (-0.12, 0.13, .035), (0.0, 0.0, .05), (0.12, 0.16, .035), (0.20, 0.24, .01)], NEGRO, x, y, s)
        e.trazo([(-0.17, -0.05, .03), (0.0, 0.0, .06), (0.17, 0.05, .03), (0.29, 0.05, .008)], NEGRO, x, y, s)


def camino(e):
    w = 6.0
    e.d.rectangle((*e.px([(0, SUELO - 0.02)])[0], *e.px([(w, 0)])[0]), fill=(206, 180, 136))
    e.d.rectangle((*e.px([(0, SUELO)])[0], *e.px([(w, SUELO - 0.045)])[0]), fill=ROJO)
    e.d.rectangle((*e.px([(0, SUELO - 0.07)])[0], *e.px([(w, SUELO - 0.085)])[0]), fill=NEGRO)


def marco(e):
    """Cenefa de rombos entre dos filetes, arriba y abajo: a los lados, la escena llega hasta los postes."""
    w, h = 6.0, 4.0
    for a, b, tono in ((0.0, 0.05, ROJO), (0.05, 0.17, NEGRO), (0.17, 0.21, OCRE)):
        A, B = round(a * U), round(b * U)
        for caja in ((0, A, ANCHO * E, B), (0, ALTO * E - B, ANCHO * E, ALTO * E - A)):
            e.d.rectangle(caja, fill=tono)
    m = 0.11
    for x, y in ((w * (k + 0.5) / 45, z) for k in range(45) for z in (m, h - m)):
        for q, tono in ((0.048, OCRE), (0.024, ROJO)):
            e.mancha([(x - q * 1.25, y), (x, y + q), (x + q * 1.25, y), (x, y - q)], tono)


def escenas():
    lista = []
    y = SUELO + 0.02
    e = Escena(1)
    camino(e)
    for x, a, c in ((0.62, 2.75, AZUL), (3.35, 3.0, AZUL), (5.40, 2.70, AZUL)):
        arbol(e, x, SUELO, a, c)
    aves(e, ((2.75, 3.36, .8), (4.35, 3.38, .7), (4.75, 3.18, .55)))
    cuadriga(e, 1.42, y, (CASTANO, (134, 58, 34)), NEGRO, OCRE, caja=NEGRO, filo=OCRE, capota=ROJO)
    lista.append(e)
    e = Escena(2)
    camino(e)
    for x, a, c in ((2.62, 2.9, (92, 98, 62)), (4.55, 2.95, (92, 98, 62))):
        arbol(e, x, SUELO, a, c)
    nubes(e, ((3.6, 3.35, 1.0, 1), (5.35, 3.12, .9, -1)), ROJO)
    cuadriga(e, 1.74, y, (NEGRO, (58, 44, 40)), ROJO, ROJO, caja=ROJO, filo=OCRE, capota=NEGRO, estandarte=True)
    lista.append(e)
    e = Escena(3)
    camino(e)
    for x, a, c in ((0.55, 2.8, AZUL), (3.0, 2.85, AZUL), (4.95, 3.0, AZUL)):
        arbol(e, x, SUELO, a, c)
    nubes(e, ((3.95, 3.38, 1.0, -1),), OCRE)
    aves(e, ((2.15, 3.42, .7),))
    cuadriga(e, 1.42, y, (BAYO, (206, 158, 96)), NEGRO, ROJO, caja=NEGRO, filo=ROJO, capota=NEGRO)
    lista.append(e)
    e = Escena(4)
    camino(e)
    for x, a, c in ((0.50, 2.9, (92, 98, 62)), (3.10, 3.05, (92, 98, 62)), (5.62, 2.6, (92, 98, 62))):
        arbol(e, x, SUELO, a, c)
    aves(e, ((1.95, 3.40, .75), (4.55, 3.36, .7)))
    for x, pelo, crin, tunica, arnes, gorro in ((1.75, CASTANO, NEGRO, NEGRO, OCRE, "gorro"), (4.25, NEGRO, ROJO, ROJO, ROJO, "mono")):
        s = 1.12
        # La lanza va por detrás, con su borla.
        e.trazo([(x - 0.95, y + 1.62), (x + 1.30, y + 2.52)], NEGRO, grueso=0.028)
        e.mancha([(1.24, 2.46), (1.52, 2.61), (1.27, 2.54)], NEGRO, x, y)
        e.trazo([(1.20, 2.47, .05), (1.12, 2.36, .07), (0.98, 2.30, .01)], ROJO, x, y)
        caballo(e, x, y, s, pelo, crin, arnes)
        # Manta de montar y pierna.
        e.mancha([(-0.22, 1.02), (0.24, 1.04), (0.27, 0.74), (-0.24, 0.74)], OCRE, x, y, s, borde=0.014)
        e.mancha([(-0.17, 0.98), (0.19, 1.0), (0.22, 0.79), (-0.19, 0.79)], ROJO if tunica != ROJO else AZUL, x, y, s)
        persona(e, x - 0.03, y + 1.02 * s, 1.08, tunica, OCRE, ((0.12, 0.24), (0.36, 0.30)), gorro)
        e.trazo([(-0.04, 1.02, .19), (0.13, 0.86, .15), (0.17, 0.66, .10)], BLANCO, x, y, s)
        e.trazo([(0.16, 0.68, .10), (0.17, 0.56, .085), (0.27, 0.53, .055)], NEGRO, x, y, s)
        e.trazo([(x + 0.36, y + 1.02 * s + 0.32), (x + 0.68, y + 1.52), (x + 1.10 * s, y + 1.12 * s)], NEGRO, grueso=0.011)
    lista.append(e)
    return lista


def main():
    hoja = Image.new("RGB", (ANCHO * 2, ALTO * 2))
    for k, e in enumerate(escenas()):
        marco(e)
        hoja.paste(e.img.resize((ANCHO, ALTO), Image.LANCZOS), (k % 2 * ANCHO, k // 2 * ALTO))
    a = np.asarray(hoja).astype(np.float32) / 255
    alto, ancho = a.shape[:2]
    cal = np.array(CAL, np.float32) / 255
    # Pintura al agua sobre cal: la capa es desigual, y donde es más fina asoma la pared.
    grano = nube(alto, ancho, 260, 21)[..., None]
    velo = nube(alto, ancho, 9, 22)[..., None]
    fino = np.clip((grano - 0.50) * 0.9, 0, 0.20) + np.clip((velo - 0.50) * 0.7, 0, 0.12)
    a += (cal - a) * fino
    a *= 0.88 + 0.22 * nube(alto, ancho, 5, 23)[..., None]
    relieve = nube(alto, ancho, 60, 24)
    guardar("mural", a, relieve, 2.0)
    # El relieve es solo el de la cal: no necesita tanto detalle como el dibujo.
    ruta = os.path.join(AQUI, "mural-normal.jpg")
    Image.open(ruta).resize((ancho // 4, alto // 4), Image.LANCZOS).save(ruta, quality=92)


if __name__ == "__main__":
    main()
