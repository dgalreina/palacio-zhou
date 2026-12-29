"""Lo que cambia del vestido de Yun respecto al de siempre (ropa.py), según el dibujo aprobado (referencias/yun-dibujo.png): la faja, en su
cintura y un tercio más estrecha; el filo blanco, que sigue en diagonal por debajo de ella; el oro, seda ocre mate; el lazo, un nudo plano;
y un solo colgante, con un disco de jade."""
import math

import numpy as np
from mathutils import Vector

import panos
import ropa
import sedas
import vestuario as v

JADE = (0.42, 0.56, 0.42)
OCRE = (0.46, 0.29, 0.10)


def medidas():
    ropa.SUBE = 0.042
    ropa.FAJA_ALTA, ropa.FAJA_BAJA = 1.109 + ropa.SUBE, 1.031 + ropa.SUBE
    ropa.FILO = (*ropa.FILO, (-0.124, -0.108, 1.118))
    ropa.GAZAS, ropa.VUELO_GAZA, ropa.NUDO = (0.062, 0.052), 0.010, (0.015, 0.016, 0.0085)
    ropa.CABO_SALE = 0.019
    ropa.PINTADAS = False  # No están en el dibujo, y con la tela nueva parecían un fallo.
    ropa.DORADO = OCRE
    sedas.ORO, sedas.ORO_PALIDO, sedas.ORO_HONDO = np.array((0.47, 0.31, 0.12)), np.array((0.70, 0.61, 0.43)), np.array((0.27, 0.165, 0.055))
    sedas.TURQUESA, sedas.TURQUESA_HONDO = np.array((0.46, 0.32, 0.15)), np.array((0.28, 0.18, 0.07))
    sedas.VERDE, sedas.VERDE_HONDO = sedas.TURQUESA, sedas.TURQUESA_HONDO
    sedas.CREMA = np.array((0.70, 0.645, 0.575))
    sedas.METAL = 0.0
    panos.poner()
    ropa.joyas = joyas
    ropa.lazo = con_filo(ropa.lazo)


def con_filo(lazo):
    """El lazo de siempre y, por debajo de él, el filo blanco de la túnica, que asoma bajo la faja y se pierde tras los cabos."""

    def hace(rig, arbol, en, mats, sigue):
        eje = []
        for t in np.linspace(0, 1, 24):
            a = math.radians(p_lerp(-17, -47, t))
            z = p_lerp(ropa.FAJA_BAJA + 0.003, 0.930, t)
            rumbo = Vector((math.sin(a), -math.cos(a), 0))
            centro = Vector((0, ropa.CENTRO_Y, z))
            toca = arbol.ray_cast(centro + rumbo * 0.8, -rumbo, 0.8)[0]
            r = (toca - centro).length if toca else 0.15
            eje.append((centro + rumbo * (r - 0.009 * v.suave(0.10, 0.0, t)), rumbo))  # Nace por dentro de la faja.
        # Baja en una sola curva: siguiendo los pliegues de la gasa hacía una ese.
        lejos = np.array([math.hypot(p.x, p.y - ropa.CENTRO_Y) for p, _ in eje])
        t = np.linspace(0, 1, 24)
        curva = np.polyval(np.polyfit(t[3:], lejos[3:], 2), t)
        curva = curva + max(0, float((lejos - curva)[3:].max()) - 0.001)
        eje = [(Vector((0, ropa.CENTRO_Y, p.z)) + rumbo * float(p_lerp(l, c, v.suave(0.0, 0.2, k))), rumbo) for (p, rumbo), l, c, k in zip(eje, lejos, curva, t)]
        filas = []
        for i, (p, rumbo) in enumerate(eje):
            va = (eje[min(i + 1, 23)][0] - eje[max(i - 1, 0)][0]).normalized()
            cruz = va.cross(rumbo).normalized()
            filas.append([p + cruz * 0.030 * (k / 6 - 0.5) + rumbo * (0.0046 - 0.0022 * abs(k / 3 - 1) ** 3) for k in range(7)])
        for _ in range(4):
            filas = [filas[0]] + [[(a + b * 2 + c) / 4 for a, b, c in zip(*tres)] for tres in zip(filas, filas[1:], filas[2:])] + [filas[-1]]
        filo = ropa.puesta("faja-filo", rig, filas, lambda i, j: (ropa.en_franja("ribete", j / 6), i / 23 * 0.18 / sedas.BROCADO), False, mats["brocado"], sigue)
        return [filo, *lazo(rig, arbol, en, mats, sigue)]

    return hace


def p_lerp(a, b, t):
    return a + (b - a) * t


def disco(rig, centro, mats, pesos, radio=0.0185, hueco=0.0052, grueso=0.0026):
    """Un bi de jade: un disco plano con su agujero y los cantos matados."""
    corte = [(hueco, 0.4), (hueco + 0.0010, 1), (p_lerp(hueco, radio, 0.5), 1.08), (radio - 0.0012, 1), (radio, 0.35),
             (radio, -0.35), (radio - 0.0012, -1), (p_lerp(hueco, radio, 0.5), -1.08), (hueco + 0.0010, -1), (hueco, -0.4)]
    n = 32
    filas = [[centro + Vector((math.cos(a) * r, -k * grueso, math.sin(a) * r)) for a in (2 * math.pi * j / n for j in range(n))] for r, k in (*corte, corte[0])]
    o = ropa.puesta("joya-jade", rig, filas, lambda i, j: (0, 0), True, mats["cuentas"], pesos)
    azar = np.random.default_rng(4)
    vetas = [(azar.uniform(0, 6.3), azar.uniform(120, 420), azar.uniform(0, 6.3)) for _ in range(5)]
    tonos = []
    for fila in filas:
        for p in fila:
            d = p - centro
            veta = sum(math.sin((d.x * math.cos(a) + d.z * math.sin(a)) * f + g) for a, f, g in vetas) / 5
            tonos.append(tuple(c * (1 + 0.22 * veta) for c in JADE))
    ropa.teñir(o, tonos)
    return o


def joyas(rig, arbol, en, mats, sigue, cosido):
    """El collar de siempre y el colgante: perlas, el disco de jade, unas cuentas y la borla, más corta."""
    PERLA, GRANA = ropa.PERLA, ropa.GRANA
    antes, ropa.borla = ropa.borla, lambda *a, **k: None
    cuentas = ropa.cuentas

    def solo(nombre, rig, sartas, *resto):
        if nombre != "joya-collar":
            return None
        junto = lambda i: min((sartas[i][0] - sartas[k][0]).length for k in (i - 1, i + 1) if 0 <= k < len(sartas))
        return cuentas(nombre, rig, [q for i, q in enumerate(sartas) if junto(i) < 0.02], *resto)  # Alguna, en el cogote, quedaba en el aire.

    ropa.cuentas = solo
    piezas = [o for o in SERIE(rig, arbol, en, mats, sigue, cosido) if o]
    ropa.cuentas, ropa.borla = cuentas, antes

    def caida(z, alza=0.007):
        toca = arbol.ray_cast(Vector((x, -0.7, z)), Vector((0, 1, 0)))[0]
        return Vector((x, (toca.y if toca else -0.12) - alza, z))

    j = 8  # A su izquierda: al otro lado lo taparía la manga de la mano recogida.
    x = en(j, 1.02 + ropa.SUBE).x
    alto = ropa.FAJA_ALTA - 0.004
    sartas = []
    z = alto
    while z > ropa.FAJA_BAJA:
        sartas.append((en(j, z, 0.012), 0.0024, PERLA, 1.3))
        z -= 0.0046
    while z > 0.955:
        sartas.append((caida(z), 0.0024, GRANA if int(z * 1000) % 37 < 4 else PERLA, 1.3))
        z -= 0.0046
    jade = caida(z - 0.016, 0.012)
    z = jade.z - 0.019
    for r, color in ((0.0032, PERLA), (0.0050, GRANA), (0.0032, PERLA), (0.0058, OCRE), (0.0032, PERLA)):
        z -= r
        sartas.append((caida(z, 0.012), r, color, 1.05))
        z -= r
    piezas.append(cuentas("joya-colgante", rig, sartas, mats, sigue))
    piezas.append(disco(rig, jade, mats, sigue))
    piezas.append(ropa.borla("joya-borla", rig, caida(z, 0.015), 0.085, 0.0085, mats, sigue))
    return piezas


SERIE = ropa.joyas
