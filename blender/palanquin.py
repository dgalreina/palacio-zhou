"""El palanquín, copia del de la tumba nº 1 de Hougudui (siglo V a. C.): 1,34 × 0,90 m de base y laca negra.

Uso: blender -b --python blender/palanquin.py -- --salida public/modelos
Sus dibujos (vara, juncos, canamo) los hace antes blender/texturas/pinturas.py.

Medidas en metros, como en el juego: +Y arriba y el frente, por donde se sube, hacia +Z. Del original son el armazón,
las varas, las barandillas y la laca; el tejadillo de junco, los ribetes, las cortinas y el cojín son nuestros.
El color de cada vértice no es un color: rojo, la luz del cielo que le llega; verde, su tono; azul, cuánto lo mueve el viento.
"""
import argparse
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

AQUI = os.path.dirname(os.path.abspath(__file__))
#: Material: su dibujo y cuántos metros abarca una vuelta entera del dibujo, (u, v).
TELAS = {"varas": ("vara", (1.0, 1.0)), "juncos": ("juncos", (0.62, 0.62)), "canamo": ("canamo", (0.16, 0.16)),
         "rojo": ("canamo", (0.12, 0.12)), "estera": ("estera", (0.30, 0.30)), "negro": (None, (1, 1)), "bronce": (None, (1, 1))}

MEDIO_X, MEDIO_Z = 0.45, 0.67
SUELO, BARANDA, DINTEL = 0.07, 0.42, 1.0
ALERO = dict(x=0.58, z=0.80, y=0.985)
CUMBRE = dict(z=0.30, y=1.262)
VARA = dict(x=0.487, largo=2.15, r=0.037)
azar = np.random.default_rng(3)


class Pieza:
    """Todo lo que lleva un mismo material."""

    def __init__(self):
        self.p, self.uv, self.tono, self.mece, self.caras, self.lisas = [], [], [], [], [], []

    def suma(self, puntos, uvs, caras, tono=0.5, mece=0.0, lisa=True):
        n = len(self.p)
        self.p += [tuple(q) for q in puntos]
        self.uv += [tuple(q) for q in uvs]
        self.tono += [tono] * len(puntos)
        self.mece += list(mece) if np.ndim(mece) else [mece] * len(puntos)
        self.caras += [tuple(n + i for i in c) for c in caras]
        self.lisas += [lisa] * len(caras)


piezas = {m: Pieza() for m in TELAS}


def malla(material, rejilla, uvs, tono=0.5, mece=None, vuelta=False):
    """Una superficie: `rejilla` es [filas][columnas][xyz]."""
    f, c = rejilla.shape[:2]
    caras = [(i * c + j, i * c + j + 1, (i + 1) * c + j + 1, (i + 1) * c + j) for i in range(f - 1) for j in range(c - 1)]
    if vuelta:
        caras = [k[::-1] for k in caras]
    piezas[material].suma(rejilla.reshape(-1, 3), uvs.reshape(-1, 2), caras, tono, 0.0 if mece is None else mece.ravel())


def tubo(material, a, b, r, lados=6, tapas=True, r2=None, vueltas=1):
    """Un palo de `a` a `b`."""
    a, b = np.array(a, float), np.array(b, float)
    eje = b - a
    largo = np.linalg.norm(eje)
    eje /= largo
    u = np.cross(eje, [0, 1, 0] if abs(eje[1]) < 0.9 else [0, 0, 1])
    u /= np.linalg.norm(u)
    v = np.cross(eje, u)
    g = np.linspace(0, 2 * math.pi, lados + 1)
    aro = np.cos(g)[:, None] * u + np.sin(g)[:, None] * v
    rejilla = np.stack([a + aro * r, b + aro * (r2 or r)])
    paso = TELAS[material][1]
    uvs = np.stack([np.stack([np.full(lados + 1, t * largo / paso[0]), g / (2 * math.pi) * vueltas], 1) for t in (0, 1)])
    malla(material, rejilla, uvs, azar.uniform(0.2, 0.8))
    if tapas:
        for centro, radio, s in ((a, r, -1), (b, r2 or r, 1)):
            anillo = centro + aro[:-1] * radio
            piezas[material].suma(anillo, [(0.5, 0.5)] * lados, [tuple(range(lados))[::s]], 0.5, lisa=False)


def caja(material, x, y, z, bisel=0.004):
    """Un listón con los cantos matados."""
    lo, hi = np.array([x[0], y[0], z[0]]), np.array([x[1], y[1], z[1]])
    largo = int(np.argmax(hi - lo))
    otros = [k for k in range(3) if k != largo]
    perfil = []
    for sa, sb in ((0, 0), (1, 0), (1, 1), (0, 1)):
        for da, db in ((0, 1), (1, 0)) if sa == sb else ((1, 0), (0, 1)):
            q = []
            for k, s, d in ((otros[0], sa, da), (otros[1], sb, db)):
                q.append((hi[k] - d * bisel) if s else (lo[k] + d * bisel))
            perfil.append(q)
    for i in range(len(perfil)):
        p0, p1 = perfil[i], perfil[(i + 1) % len(perfil)]
        pts = []
        for q, fin in ((p0, lo), (p1, lo), (p1, hi), (p0, hi)):
            v = np.zeros(3)
            v[otros[0]], v[otros[1]], v[largo] = q[0], q[1], fin[largo]
            pts.append(v)
        n = np.cross(pts[1] - pts[0], pts[3] - pts[0])
        fuera = (pts[0] + pts[2]) / 2 - (lo + hi) / 2
        piezas[material].suma(pts, [(0, 0), (0, 1), (1, 1), (1, 0)], [(0, 1, 2, 3) if n @ fuera > 0 else (3, 2, 1, 0)], lisa=False)
    for fin, s in ((lo, 1), (hi, -1)):
        pts = []
        for q in perfil:
            v = np.zeros(3)
            v[otros[0]], v[otros[1]], v[largo] = q[0], q[1], fin[largo]
            pts.append(v)
        n = np.cross(pts[1] - pts[0], pts[2] - pts[0])
        orden = tuple(range(len(pts)))
        piezas[material].suma(pts, [(0, 0)] * len(pts), [orden if (n[largo] < 0) == (s == 1) else orden[::-1]], lisa=False)


# --- El armazón ------------------------------------------------------------------------------


def base():
    for s in (-1, 1):
        x = s * MEDIO_X
        caja("negro", sorted((x, x - s * 0.055)), (0.008, SUELO), (-MEDIO_Z, MEDIO_Z))
        z = s * MEDIO_Z
        caja("negro", (-MEDIO_X + 0.055, MEDIO_X - 0.055), (0.008, SUELO - 0.004), sorted((z, z - s * 0.055)))
        # Las varas, con sus casquillos y un travesaño en cada punta.
        x, r, l = s * VARA["x"], VARA["r"], VARA["largo"]
        tubo("varas", (x, r, -l), (x, r, l), r, 14, tapas=False)
        for t in (-1, 1):
            tubo("bronce", (x, r, t * (l - 0.05)), (x, r, t * (l + 0.012)), r + 0.003, 14)
            # Las ata a la base una abrazadera.
            tubo("bronce", (x, r, t * 0.52 - 0.018), (x, r, t * 0.52 + 0.018), r + 0.003, 14, tapas=False)
        tubo("negro", (-VARA["x"], r, s * 1.9), (VARA["x"], r, s * 1.9), 0.02, 10, tapas=False)
    # La estera del suelo y el cojín.
    x, z = MEDIO_X - 0.05, MEDIO_Z - 0.05
    xs, zs = np.linspace(-x, x, 6), np.linspace(-z, z, 8)
    rejilla = np.array([[(a, SUELO + 0.006, b) for a in xs] for b in zs])
    malla("estera", rejilla, rejilla[..., [0, 2]] / 0.30, 0.5, vuelta=True)
    cojin(0, SUELO + 0.007, -0.12, 0.235, 0.065)


def cojin(cx, y, cz, medio, alto):
    n, m = 32, 7
    filas = []
    for i in range(m + 1):
        t = i / m * math.pi
        lado, h = math.sin(t) ** 0.55 if 0 < i < m else 0, (1 - math.cos(t)) / 2
        fila = []
        for g in np.linspace(0, 2 * math.pi, n + 1):
            c, s = math.cos(g), math.sin(g)
            k = (abs(c) ** 5 + abs(s) ** 5) ** (-1 / 5) * medio * lado
            hunde = 0.016 * math.exp(-((k / medio) ** 2) * 5) * h  # Alguien se sienta ahí a diario.
            fila.append((cx + c * k, y + alto * h - hunde, cz + s * k))
        filas.append(fila)
    rejilla = np.array(filas)
    malla("rojo", rejilla, (rejilla[..., [0, 2]] + rejilla[..., [1]] * 0.7) / 0.12, 0.35, vuelta=False)


def lado_largo(s):
    """Un costado: barandilla tupida abajo y listones más abiertos arriba."""
    x, z = s * (MEDIO_X - 0.016), MEDIO_Z - 0.016
    for zz in (-0.23, 0.23):
        tubo("negro", (x, SUELO, zz), (x, DINTEL, zz), 0.0125, 8, False)
    rejilla((x, -z), (x, z), 13)


def frente(s):
    z = s * (MEDIO_Z - 0.016)
    x = MEDIO_X - 0.016
    if s < 0:
        tubo("negro", (0, SUELO, z), (0, DINTEL, z), 0.0125, 8, False)
        rejilla((-x, z), (x, z), 9)
        return
    for t in (-1, 1):  # Por delante se entra: solo barandilla a los lados.
        tubo("negro", (t * 0.235, SUELO, z), (t * 0.235, DINTEL, z), 0.0125, 8, False)
        rejilla((t * x, z), (t * 0.235, z), 3)


def rejilla(a, b, huecos):
    """Listones finos entre dos postes (x, z): nueve hasta la baranda y cinco más arriba, y sus pies derechos."""
    a, b = np.array(a), np.array(b)
    de = lambda t, y: (a[0] + (b[0] - a[0]) * t, y, a[1] + (b[1] - a[1]) * t)
    baja = lambda y: y + azar.normal(0, 0.0012)
    for y in np.linspace(SUELO + 0.035, BARANDA - 0.045, 7):
        tubo("negro", de(0, baja(y)), de(1, baja(y)), 0.0045, 6, False)
    tubo("negro", de(0, BARANDA), de(1, BARANDA), 0.0095, 8, False)
    for y in np.linspace(BARANDA + 0.105, DINTEL - 0.09, 5):
        tubo("negro", de(0, baja(y)), de(1, baja(y)), 0.0055, 6, False)
    for i in range(1, huecos):
        t = i / huecos
        tubo("negro", de(t, SUELO), de(t, BARANDA), 0.0065, 6, False)
        # Los pares cortos del original, a media altura.
        for k in (-0.2, 0.2):
            if i % 2:
                tubo("negro", de(t + (0.5 + k) / huecos, 0.155), de(t + (0.5 + k) / huecos, 0.265), 0.0042, 5, False)
    for i in range(2, huecos - 1, 2):
        tubo("negro", de(i / huecos, BARANDA), de(i / huecos, DINTEL), 0.006, 6, False)


def armazon():
    base()
    for s in (-1, 1):
        lado_largo(s)
        frente(s)
        for t in (-1, 1):
            x, z = s * (MEDIO_X - 0.016), t * (MEDIO_Z - 0.016)
            tubo("negro", (x, SUELO - 0.01, z), (x, DINTEL, z), 0.0165, 10, False)
            for y, h in ((SUELO, 0.045), (BARANDA - 0.014, 0.028), (DINTEL - 0.05, 0.03)):
                tubo("bronce", (x, y, z), (x, y + h, z), 0.0195, 10)
        caja("negro", sorted((s * (MEDIO_X + 0.002), s * (MEDIO_X - 0.03))), (DINTEL - 0.012, DINTEL + 0.018), (-MEDIO_Z, MEDIO_Z))
        caja("negro", (-MEDIO_X, MEDIO_X), (DINTEL - 0.010, DINTEL + 0.016), sorted((s * (MEDIO_Z + 0.002), s * (MEDIO_Z - 0.03))))


# --- El tejadillo ------------------------------------------------------------------------------


def tejadillo():
    ex, ez, ey = ALERO["x"], ALERO["z"], ALERO["y"]
    cz, cy = CUMBRE["z"], CUMBRE["y"]
    esquinas = [np.array(p, float) for p in ((-ex, ey, ez), (ex, ey, ez), (ex, ey, -ez), (-ex, ey, -ez))]
    cumbre = [np.array((0, cy, cz)), np.array((0, cy, -cz))]
    #: Cada agua: sus dos esquinas de abajo, vista de frente de izquierda a derecha, y las dos de arriba.
    aguas = [(esquinas[0], esquinas[1], cumbre[0], cumbre[0]), (esquinas[1], esquinas[2], cumbre[0], cumbre[1]),
             (esquinas[2], esquinas[3], cumbre[1], cumbre[1]), (esquinas[3], esquinas[0], cumbre[1], cumbre[0])]
    normales = []
    GRUESO = 0.022
    for k, (a, b, c, d) in enumerate(aguas):
        n = np.cross(b - a, c - a)
        n /= np.linalg.norm(n)
        normales.append(n)
        eje = (b - a) / np.linalg.norm(b - a)
        sube = np.cross(n, eje)
        f, q = 9, 15
        t, u = np.meshgrid(np.linspace(0, 1, f), np.linspace(0, 1, q), indexing="ij")
        p = (a + (b - a) * u[..., None]) * (1 - t[..., None]) + (c + (d - c) * u[..., None]) * t[..., None]
        uvs = np.stack([(p - a) @ eje, (p - a) @ sube], -1) / 0.62 + k * 0.37 * np.array([1, 0])
        # Cede un poco entre los pares, y los filos no: ahí va el ribete.
        cede = 0.010 * np.sin(u * math.pi) ** 0.7 * np.sin(np.clip(t, 0, 1) * math.pi) ** 0.8
        malla("juncos", p - n * cede[..., None], uvs, 0.55)
        malla("juncos", p - n * (GRUESO + cede[..., None]), uvs, 0.25, vuelta=True)
        # El canto, forrado de rojo: asoma por arriba, dobla y vuelve por debajo.
        abajo = -sube
        ancho = 0.036
        perfil = [n * 0.0045 - abajo * ancho, n * 0.0055 + abajo * 0.002, n * 0.001 + abajo * 0.006, -n * GRUESO + abajo * 0.006, -n * (GRUESO + 0.004) + abajo * 0.001, -n * (GRUESO + 0.004) - abajo * ancho]
        largo = np.linalg.norm(b - a)
        us = np.linspace(0, 1, 9)
        corto = lambda q: max(0.0, float(-(q @ abajo))) * abs(((c - a) @ eje) / ((c - a) @ sube))
        otro = lambda q: max(0.0, float(-(q @ abajo))) * abs(((d - b) @ eje) / ((d - b) @ sube))
        rej = np.array([[a + eje * (corto(q) + (largo - corto(q) - otro(q)) * w) + q for w in us] for q in perfil])
        dist = np.array([0, 0.036, 0.044, 0.066, 0.074, 0.11])
        uv2 = np.array([[(w * largo, h) for w in us] for h in dist]) / 0.12
        malla("rojo", rej, uv2, 0.6, vuelta=True)
        # Los pares, a la vista por debajo.
        cuantos = 7 if k % 2 else 5
        for i in range(1, cuantos):
            w = i / cuantos
            pie = a + (b - a) * w
            # Hasta la lima o la cumbre, lo que antes encuentre.
            arriba = 1.0
            x = (pie - a) @ eje
            izq, der = (c - a) @ eje, (d - a) @ eje
            if x < izq:
                arriba = x / izq
            elif x > der:
                arriba = (largo - x) / (largo - der)
            alto = (c - a) @ sube
            tubo("negro", pie - n * (GRUESO + 0.012) + sube * 0.02, pie + sube * alto * arriba * 0.97 - n * (GRUESO + 0.012), 0.0075, 6, False)
    # Un ribete rojo tapa las limas, y la cumbre es un palo con remates de bronce.
    for i, (esq, cima) in enumerate(((0, 0), (1, 0), (2, 1), (3, 1))):
        a, b = esquinas[esq], cumbre[cima]
        n1, n2 = normales[(i - 1) % 4], normales[i]
        eje = (b - a) / np.linalg.norm(b - a)
        d1, d2 = np.cross(eje, n1), np.cross(n2, eje)
        lomo = (n1 + n2) / np.linalg.norm(n1 + n2)
        ancho = 0.026
        perfil = [d1 * ancho - n1 * 0.004, d1 * ancho + n1 * 0.005, d1 * ancho * 0.4 + n1 * 0.0075, lomo * 0.0095, d2 * ancho * 0.4 + n2 * 0.0075, d2 * ancho + n2 * 0.005, d2 * ancho - n2 * 0.004]
        ws = np.linspace(-0.004, 1, 8)
        rej = np.array([[a + (b - a) * w + q for w in ws] for q in perfil])
        uv2 = np.array([[(w * 0.95, h * 0.011) for w in ws] for h in range(7)]) / 0.12
        malla("rojo", rej, uv2, 0.6)
        fuera = -eje
        punta = a - lomo * 0.012
        tubo("bronce", punta - fuera * 0.030, punta + fuera * 0.022, 0.0165, 10, r2=0.0145)
        tubo("negro", a - lomo * 0.044 - fuera * 0.06, b - lomo * 0.04, 0.010, 6, False)
    y = cy + 0.010
    tubo("negro", (0, y, -cz - 0.05), (0, y, cz + 0.05), 0.017, 10, False)
    for s in (-1, 1):
        tubo("bronce", (0, y, s * (cz + 0.03)), (0, y, s * (cz + 0.075)), 0.0215, 12)
        d = normales[1] if s > 0 else normales[3]
        abajo = np.array([s * 0.9, -(0.9 * d[0] * s) / d[1], 0])
        abajo /= np.linalg.norm(abajo)
        rej = np.array([[np.array((0, cy, w)) + abajo * h + d * 0.005 for w in np.linspace(-cz, cz, 6)] for h in (0, 0.034, 0.0345)])
        rej[2] -= d * 0.008
        uv2 = np.array([[(w, h) for w in np.linspace(0, 0.6, 6)] for h in (0, 0.034, 0.04)]) / 0.12
        malla("rojo", rej, uv2, 0.6, vuelta=s > 0)


# --- Las telas ------------------------------------------------------------------------------


def cortina(s):
    """La de la entrada, recogida a un lado con un cordel. `u` va del marco al centro."""
    z0, arriba, lazo, abajo = MEDIO_Z - 0.052, DINTEL - 0.018, 0.50, 0.082
    filas, cols = 30, 61
    u = np.linspace(0, 1, cols)
    # Los pliegues no son iguales: unos gordos y otros finos.
    fase = np.cumsum(np.interp(u, np.linspace(0, 1, 9), azar.uniform(0.7, 1.4, 9)))
    fase = fase / fase[-1] * 5.5 * 2 * math.pi
    hondo = np.interp(u, np.linspace(0, 1, 7), azar.uniform(0.7, 1.25, 7))
    rejilla, mece = np.zeros((filas, cols, 3)), np.zeros((filas, cols))
    for i, v in enumerate(np.linspace(0, 1, filas)):
        y = arriba + (abajo - arriba) * v
        t = (arriba - y) / (arriba - lazo)
        if t < 1:
            fuera = 0.427 - 0.022 * t ** 2
            dentro = 0.030 + (0.345 - 0.030) * t ** 1.7
        else:
            k = (y - abajo) / (lazo - abajo)
            abre = 1 - k
            fuera = 0.405 + 0.012 * math.sin(abre * 1.5)
            dentro = 0.345 - 0.080 * abre ** 0.6 + 0.012 * abre
        junta = 1 - (fuera - dentro) / 0.40
        amp = (0.006 + 0.024 * junta) * hondo
        ondas = np.sin(fase + 0.5 * math.sin(v * 5))
        cae = 0.05 * np.clip(t, 0, 1) * u * (t < 1)  # Los pliegues van en diagonal hacia el lazo.
        junto = 1 - 0.45 * math.exp(-((t - 1) / 0.06) ** 2)
        x = fuera + (dentro - fuera) * (u + 0.25 / 34 * np.cos(fase) * junta * 5)
        rejilla[i] = np.stack([s * x, np.full(cols, y) - cae * math.sin(min(t, 1) * math.pi), z0 + ondas * amp * junto + 0.012 * math.exp(-((t - 1) / 0.15) ** 2)], 1)
        mece[i] = np.clip((t - 1) * 0.9, 0, 1) if t > 1 else 0.35 * math.sin(max(t, 0) * math.pi) * u
    uvs = np.stack(np.meshgrid(u * 0.62, np.linspace(0, 0.9, filas)), -1)
    borde = 50
    vuelta = s > 0
    malla("canamo", rejilla[:, : borde + 1], uvs[:, : borde + 1] / 0.16, 0.6, mece[:, : borde + 1], vuelta)
    malla("rojo", rejilla[:, borde:], uvs[:, borde:] / 0.12, 0.6, mece[:, borde:], vuelta)
    # El cordel, con dos vueltas y los cabos colgando.
    cx, cy, cz = s * 0.375, lazo, z0 + 0.012
    for dy in (-0.006, 0.006):
        aro = [(cx + 0.043 * math.cos(g), cy + dy + 0.004 * math.sin(g * 2), cz + 0.030 * math.sin(g)) for g in np.linspace(0, 2 * math.pi, 17)]
        for a, b in zip(aro, aro[1:]):
            tubo("canamo", a, b, 0.0045, 6, False)
    for dx, l in ((-0.010, 0.085), (0.008, 0.11)):
        tubo("canamo", (cx + dx * 0.3, cy, cz + 0.034), (cx + dx, cy - l, cz + 0.036), 0.0035, 5)


def pano(a, b, y1, y0, hacia, fase):
    """Un paño que cuelga recto por dentro entre dos puntos (x, z), con un ribete rojo abajo."""
    a, b, hacia = np.array(a), np.array(b), np.array(hacia)
    cols, filas = 49, 9
    u = np.linspace(0, 1, cols)
    f = np.cumsum(np.interp(u, np.linspace(0, 1, 9), azar.uniform(0.5, 1.5, 9)))
    f = f / f[-1] * 6.5 * 2 * math.pi + fase
    altos = np.append(np.linspace(y1, y0 + 0.03, filas - 1), y0)
    r, mece = np.zeros((filas, cols, 3)), np.zeros((filas, cols))
    for i, y in enumerate(altos):
        v = (y1 - y) / (y1 - y0)
        amp = 0.004 + 0.009 * v
        plano = a + (b - a) * u[:, None] + hacia * (np.sin(f + 0.4 * v) * amp)[:, None]
        r[i] = np.stack([plano[:, 0], y - 0.006 * v * np.sin(u * 9 + fase), plano[:, 1]], 1)
        mece[i] = v ** 1.5 * 0.55
    ancho = np.linalg.norm(b - a) * 1.12
    uvs = np.stack(np.broadcast_arrays(u[None, :] * ancho, altos[:, None]), -1)
    malla("canamo", r[:-1], uvs[:-1] / 0.16, azar.uniform(0.45, 0.7), mece[:-1])
    malla("rojo", r[-2:], uvs[-2:] / 0.12, 0.6, mece[-2:])


def telas():
    for s in (-1, 1):
        cortina(s)
        x = s * (MEDIO_X - 0.046)
        for i, (z0, z1) in enumerate(((0.60, -0.02), (0.02, -0.60))):
            pano((x - s * 0.012 * i, z0), (x - s * 0.012 * i, z1), DINTEL - 0.016, 0.50 + azar.uniform(-0.01, 0.01), (1, 0), i * 2 + s)
    pano((-0.385, -MEDIO_Z + 0.05), (0.385, -MEDIO_Z + 0.05), DINTEL - 0.016, 0.50, (0, 1), 0.7)


# --- Salida ------------------------------------------------------------------------------


def material(nombre):
    m = bpy.data.materials.new(nombre)
    m.use_nodes = True
    arbol = m.node_tree
    bsdf = arbol.nodes["Principled BSDF"]
    dibujo = TELAS[nombre][0]
    if dibujo:
        color = arbol.nodes.new("ShaderNodeTexImage")
        color.image = bpy.data.images.load(os.path.join(AQUI, "texturas", f"{dibujo}-color.jpg"), check_existing=True)
        arbol.links.new(color.outputs[0], bsdf.inputs["Base Color"])
        relieve = arbol.nodes.new("ShaderNodeTexImage")
        relieve.image = bpy.data.images.load(os.path.join(AQUI, "texturas", f"{dibujo}-normal.jpg"), check_existing=True)
        relieve.image.colorspace_settings.name = "Non-Color"
        if nombre == "rojo":
            return m  # En las tiras estrechas del ribete, el relieve sacaba destellos.
        normal = arbol.nodes.new("ShaderNodeNormalMap")
        arbol.links.new(relieve.outputs[0], normal.inputs["Color"])
        arbol.links.new(normal.outputs[0], bsdf.inputs["Normal"])
    return m


de_blender = lambda p: (p[0], -p[2], p[1])


def cielo_visto(mallas):
    """Cuánto cielo ve cada vértice: rayos a todas partes contra el palanquín entero."""
    puntos, caras = [], []
    for m in mallas:
        n = len(puntos)
        puntos += [v.co.copy() for v in m.vertices]
        caras += [tuple(n + i for i in p.vertices) for p in m.polygons]
    arbol = BVHTree.FromPolygons(puntos, caras)
    k = np.arange(96) + 0.5
    alto, giro = 1 - 2 * k / 96, math.pi * (1 + 5 ** 0.5) * k
    r = np.sqrt(1 - alto ** 2)
    rayos = [Vector(q) for q in np.stack([r * np.cos(giro), r * np.sin(giro), alto], 1)]
    salida = []
    for m in mallas:
        # Las telas se ven por las dos caras: lo que ve la mejor.
        doble = m.name in ("canamo", "rojo")
        luz = []
        for v in m.vertices:
            mejor = 0
            for n in ((v.normal, -v.normal) if doble else (v.normal,)):
                ve = total = 0.0
                for d in rayos:
                    c = d.dot(n)
                    if c <= 0.02:
                        continue
                    # La tierra soleada también da luz, pero menos.
                    peso = c * (1 if d.z > 0 else 0.35)
                    total += c * (1 if d.z > 0 else 0.35)
                    if arbol.ray_cast(v.co + n * 0.003, d, 1.6)[0] is None:
                        ve += peso
                mejor = max(mejor, ve / max(total, 1e-6))
            luz.append(mejor)
        salida.append(luz)
    return salida


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--salida", default="public/modelos")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    bpy.ops.wm.read_factory_settings(use_empty=True)
    armazon()
    tejadillo()
    telas()
    mallas = []
    for nombre, p in piezas.items():
        m = bpy.data.meshes.new(nombre)
        m.from_pydata([de_blender(q) for q in p.p], [], p.caras)
        indices = np.empty(len(m.loops), np.int32)
        m.loops.foreach_get("vertex_index", indices)
        m.uv_layers.new(name="UVMap").data.foreach_set("uv", np.array(p.uv)[indices].ravel())
        m.polygons.foreach_set("use_smooth", p.lisas)
        m.materials.append(material(nombre))
        o = bpy.data.objects.new(nombre, m)
        bpy.context.scene.collection.objects.link(o)
        mallas.append(m)
    total = 0
    for (nombre, p), m, luz in zip(piezas.items(), mallas, cielo_visto(mallas)):
        attr = m.color_attributes.new("Color", "FLOAT_COLOR", "POINT")
        attr.data.foreach_set("color", np.stack([luz, p.tono, p.mece, np.ones(len(luz))], 1).astype(np.float32).ravel())
        m.color_attributes.active_color = attr
        tri = sum(len(c) - 2 for c in p.caras)
        total += tri
        print(f"MALLA {nombre}: {tri} triángulos, luz {np.mean(luz):.2f}")
    print("TOTAL", total)
    bpy.ops.export_scene.gltf(
        filepath=os.path.abspath(os.path.join(args.salida, "palanquin.glb")), export_format="GLB",
        export_image_format="WEBP", export_image_quality=82, export_vertex_color="ACTIVE", export_animations=False,
        export_draco_mesh_compression_enable=True, export_draco_mesh_compression_level=6,
        export_draco_position_quantization=15, export_draco_normal_quantization=9, export_draco_texcoord_quantization=12, export_draco_color_quantization=8)


main()
