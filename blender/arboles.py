"""Los árboles del palacio: sófora, sauce y ciprés oriental.

Uso: blender -b --python blender/arboles.py -- --salida public/modelos
Las hojas y las cortezas las dibuja antes blender/texturas/hojas.py.

Las ramas crecen buscando luz («colonización del espacio»): se siembran puntos donde habrá
copa, cada rama tira hacia los que tiene más cerca y los va gastando. El grueso sale de sumar
el de las ramas que lleva encima. El color de cada vértice no es un color:
rojo, la luz del cielo que le llega; verde, su tono; azul, cuánto lo mueve el viento.
"""
import argparse
import itertools
import math
import os
import sys

import bpy
import numpy as np

AQUI = os.path.dirname(os.path.abspath(__file__))
ARRIBA = np.array([0.0, 1.0, 0.0])


def unidad(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


# --- Las ramas ---------------------------------------------------------------------------


def crecer(tronco, luz, paso, alcance, gasta, tira, azar, vueltas=160):
    """Nodos y el padre de cada uno. `tira` es hacia dónde tienden todas las ramas."""
    nodos = [np.array(p, float) for p in tronco]
    padres = [-1] + list(range(len(nodos) - 1))
    lejos, cual = np.full(len(luz), 1e9), np.zeros(len(luz), int)
    nuevos = range(len(nodos))
    for _ in range(vueltas):
        for i in nuevos:
            d = np.linalg.norm(luz - nodos[i], axis=1)
            m = d < lejos
            lejos[m], cual[m] = d[m], i
        queda = lejos > gasta
        luz, lejos, cual = luz[queda], lejos[queda], cual[queda]
        util = lejos < alcance
        if not util.any():
            break
        quien, inverso = np.unique(cual[util], return_inverse=True)
        hacia = np.zeros((len(quien), 3))
        np.add.at(hacia, inverso, unidad(luz[util] - np.array(nodos)[cual[util]]))
        hacia = unidad(unidad(hacia) + tira + azar.normal(0, 0.22, hacia.shape))
        antes = len(nodos)
        for i, h in zip(quien, hacia):
            nodos.append(nodos[i] + h * paso)
            padres.append(int(i))
        nuevos = range(antes, len(nodos))
    return np.array(nodos), np.array(padres)


def engordar(padres, punta, base):
    """Radio de cada rama, con el exponente que hace que el tronco mida lo pedido."""
    def radios(e):
        s = np.zeros(len(padres))
        for i in range(len(padres) - 1, -1, -1):
            s[i] = s[i] or punta ** e
            if padres[i] >= 0:
                s[padres[i]] += s[i]
        return s ** (1 / e)
    a, b = 1.2, 6.0
    for _ in range(26):
        m = (a + b) / 2
        a, b = (m, b) if radios(m)[0] > base else (a, m)
    return radios(a)


def cadenas(padres, radios):
    """Tiras de nodos: cada una sigue por su hijo más grueso."""
    hijos = [[] for _ in padres]
    for i, p in enumerate(padres):
        if p >= 0:
            hijos[p].append(i)
    salida, pendientes = [], [(-1, 0)]
    while pendientes:
        padre, i = pendientes.pop()
        tira = [i] if padre < 0 else [padre, i]
        while hijos[i]:
            orden = sorted(hijos[i], key=lambda h: -radios[h])
            pendientes += [(i, h) for h in orden[1:]]
            i = orden[0]
            tira.append(i)
        salida.append(tira)
    return salida


def alisar(nodos, tiras, veces):
    for _ in range(veces):
        nuevo = nodos.copy()
        for t in tiras:
            if len(t) > 2:
                nuevo[t[1:-1]] = nodos[t[1:-1]] * 0.5 + (nodos[t[:-2]] + nodos[t[2:]]) * 0.25
        nodos = nuevo
    return nodos


class Malla:
    def __init__(self):
        self.p, self.n, self.uv, self.c, self.caras, self.total = [], [], [], [], [], 0

    def poner(self, p, n, uv, c, caras):
        for lista, v in ((self.p, p), (self.n, n), (self.uv, uv), (self.c, c)):
            lista.append(np.asarray(v, np.float32))
        self.caras.append(np.asarray(caras) + self.total)
        self.total += len(p)


def tubo(malla, eje, radios, lados, perfil, primera):
    """Rama con corteza. `perfil(angulo, altura, radio)` abulta el tronco y sus raíces."""
    sentido = unidad(np.gradient(eje, axis=0))
    lado = np.cross(sentido[0], [0.31, 0.2, 0.93])
    recorrido = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(eje, axis=0), axis=1))])
    giros = np.linspace(0, 2 * math.pi, lados + 1)
    veces = max(1, round(2 * math.pi * radios[0] / 0.75))
    p, uv = [], []
    for o, s, r, v in zip(eje, sentido, radios, recorrido):
        lado = unidad(lado - s * lado.dot(s))
        otro = np.cross(s, lado)
        rr = r * (perfil(giros, o[1], r) if primera else 1)
        p.append(o + (np.cos(giros) * rr)[:, None] * lado + (np.sin(giros) * rr)[:, None] * otro)
        uv.append(np.stack([giros / (2 * math.pi) * veces, np.full(lados + 1, v / 1.5)], 1))
    p = np.array(p)
    a = np.gradient(p, axis=0)
    b = np.gradient(p, axis=1)
    b[:, 0] = b[:, -1] = (p[:, 1] - p[:, -2]) / 2  # La costura, sin quiebro.
    n = unidad(np.cross(b, a))
    fuera = p - eje[:, None]
    n *= np.sign((n * fuera).sum(-1, keepdims=True).mean() or 1)
    f = lados + 1
    caras = [(i * f + j, i * f + j + 1, (i + 1) * f + j + 1, (i + 1) * f + j) for i in range(len(eje) - 1) for j in range(lados)]
    tono = np.tile([1, 0.5, 0], (len(eje) * f, 1))
    malla.poner(p.reshape(-1, 3), n.reshape(-1, 3), np.concatenate(uv), tono, caras)


def lenar(nodos, padres, radios, tiras, perfil, minimo, lejos):
    minimo = 0.03 if lejos else minimo
    malla = Malla()
    for k, t in enumerate(tiras):
        r = radios[t].copy()
        if k:
            r[0] = r[1]  # Nace del grueso de la rama, no del tronco.
        for _ in range(4 if len(r) > 3 else 0):  # En cada horquilla adelgaza poco a poco.
            r[1:-1] = r[1:-1] * 0.5 + (r[:-2] + r[2:]) * 0.25
        if r.max() < minimo:
            continue
        lados = 20 if r[0] > 0.2 else 12 if r[0] > 0.09 else 8 if r[0] > 0.04 else 5 if r[0] > 0.016 else 3
        lados = max(3, lados // 2) if lejos else lados
        if lados <= 5 and len(t) > 4:
            sitios = [0, *range(1, len(t) - 1, 2), len(t) - 1]
            t, r = [t[i] for i in sitios], r[sitios]
        r[-1] *= 0.3
        tubo(malla, nodos[t], r, lados, perfil, k == 0)
    return malla


# --- Las hojas ---------------------------------------------------------------------------

# Sitio de cada dibujo en la lámina (u0, v0, u1, v1), con el pie abajo.
SOFORA = [(0, 0.5, 0.5, 1), (0.5, 0.5, 1, 1)]
SAUCE, SAUCE_PUNTA = (0, 0, 0.25, 0.5), (0.25, 0, 0.5, 0.5)
CIPRES = [(0.5, 0, 0.75, 0.5), (0.75, 0, 1, 0.5)]


def ramilla(malla, pie, sentido, cara, largo, ancho, sitio, cae, tono, blando):
    """Una lámina de hojas de dos tramos, doblada hacia abajo por la punta y un poco acanalada."""
    lado = unidad(np.cross(sentido, cara))
    cara = unidad(np.cross(lado, sentido))
    u0, v0, u1, v1 = sitio
    p, uv, n, c = [], [], [], []
    for t in (0, 0.5, 1):
        for s in (-0.5, 0.5):
            q = pie + sentido * largo * t + lado * ancho * s - ARRIBA * cae * largo * t * t
            p.append(q)
            uv.append((u0 + (u1 - u0) * (s + 0.5), v0 + (v1 - v0) * t))
            n.append(unidad(cara * 0.45 + blando + lado * s * 0.5))
            c.append((1, tono, 0.25 + 0.75 * t))
    malla.poner(p, n, uv, c, [(0, 1, 3, 2), (2, 3, 5, 4)])


def varilla(malla, camino, ancho, giro, tono, blando):
    """Rama de sauce que cuelga, en tramos que repiten el dibujo y acaban en punta."""
    n = len(camino) - 1
    lado = np.array([math.cos(giro), 0, math.sin(giro)])
    for i in range(n):
        u0, v0, u1, v1 = SAUCE_PUNTA if i == n - 1 else SAUCE
        p, uv, nn, c = [], [], [], []
        for q, v, k in ((camino[i], v1, i), (camino[i + 1], v0, i + 1)):
            eje = unidad(camino[min(k + 1, n)] - camino[max(k - 1, 0)])
            de = unidad(lado - eje * lado.dot(eje))
            cara = np.cross(eje, de)
            cara *= 1 if cara.dot(blando) > 0 else -1
            for s in (-0.5, 0.5):
                p.append(q + de * ancho * s)
                uv.append((u0 + (u1 - u0) * (s + 0.5), v))
                nn.append(unidad(cara * 0.35 + blando + de * s * 0.6))
                c.append((1, tono, min(1, 0.10 + 0.9 * (k / max(n, 4)) ** 1.3)))
        malla.poner(p, nn, uv, c, [(0, 1, 3, 2)])


def sombrear(hojas, corteza, tapa):
    """Luz del cielo que llega a cada vértice: cuántas hojas hay de camino hacia arriba y hacia los lados."""
    CELDA = 0.4
    todo = np.concatenate(hojas.p)
    menor = todo.min(0) - 1
    talla = ((todo.max(0) + 1 - menor) / CELDA).astype(int) + 1
    rejilla = np.zeros(talla)
    np.add.at(rejilla, tuple(((todo - menor) / CELDA).astype(int).T), 1.0)
    rayos = [(0, 1.0, 0)] + [(math.cos(a) * math.cos(e), math.sin(e), math.sin(a) * math.cos(e))
                             for e, k in ((0.95, 5), (0.35, 7)) for a in np.arange(k) * 2 * math.pi / k]
    for malla in (hojas, corteza):
        p, c = np.concatenate(malla.p), np.concatenate(malla.c)
        luz = np.zeros(len(p))
        for r in rayos:
            suma = np.zeros(len(p))
            for d in np.arange(0.45, 5, CELDA):
                i = ((p + np.array(r) * d - menor) / CELDA).astype(int)
                dentro = ((i >= 0) & (i < talla)).all(1)
                suma[dentro] += rejilla[tuple(i[dentro].T)]
            luz += np.exp(-suma * tapa)
        c[:, 0] = np.clip(0.10 + 0.95 * luz / len(rayos), 0, 1)
        malla.c = [c]


def racimos(centros, radios, cuantos, azar):
    peso = np.array(radios) ** 3
    cual = azar.choice(len(centros), cuantos, p=peso / peso.sum())
    d = unidad(azar.normal(size=(cuantos, 3))) * azar.random((cuantos, 1)) ** 0.4
    return np.array(centros)[cual] + d * np.array(radios)[cual][:, None]


def puntas(nodos, padres, radios, hasta):
    """Nodos finos que llevan hojas y hacia dónde va cada uno."""
    i = np.where((radios < hasta) & (padres >= 0))[0]
    return nodos[i], unidad(nodos[i] - nodos[padres[i]])


# --- Las tres especies -------------------------------------------------------------------


def torcer(puntos, variante):
    """El mismo tronco, con otras curvas en cada variante."""
    azar = np.random.default_rng(100 + variante)
    p = np.array(puntos, float)
    if variante:
        p[2:, [0, 2]] = p[2:, [2, 0]] * [-1.2, 1] + azar.normal(0, 0.10, (len(p) - 2, 2))
    return p


def repartir(pie, va, veces, salto):
    """Varias ramillas en cada punta; de lejos, solo una de cada `salto`."""
    return zip(np.repeat(pie, veces, 0)[::salto], np.repeat(va, veces, 0)[::salto])


def curvar(puntos, paso=0.22):
    """Pasa una curva suave por los puntos dados."""
    q = np.array(puntos, float)
    q = np.vstack([2 * q[0] - q[1], q, 2 * q[-1] - q[-2]])
    salida = []
    for a, b, c, d in zip(q, q[1:], q[2:], q[3:]):
        for t in np.linspace(0, 1, max(2, int(np.linalg.norm(c - b) / paso)), endpoint=False):
            salida.append(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    return salida + [q[-2]]


def raices(lobulos, hondo, ancho, sube, giro=0.0, nervios=0.0):
    """Pie que se abre en raíces y, si hay `nervios`, tronco acanalado y retorcido."""
    def perfil(a, y, r):
        pie = math.exp(-max(y, 0) / sube)
        ola = 0.6 * np.cos(lobulos * a + 0.7) + 0.4 * np.cos((lobulos + 3) * a + 2.1)
        canal = np.cos(5 * a + giro * y) * 0.6 + np.cos(8 * a + giro * 1.3 * y + 1) * 0.4
        return 1 + pie * (ancho + hondo * ola) + nervios * canal * min(1, r * 6) + 0.035 * np.cos(3 * a + y * 1.7)
    return perfil


def sofora(variante, lejos):
    azar = np.random.default_rng(21 + variante * 100)
    centros, tallas = [], []
    # La copa es ancha y redonda, hecha de nubes de hojas con huecos entre ellas.
    for k in range(34):
        a, alto = k * 2.39996, azar.uniform(-0.45, 1)
        r = math.sqrt(max(0, 1 - max(alto, 0) ** 2)) * azar.uniform(0.62, 1.0)
        centros.append((math.cos(a) * 4.7 * r + 0.4, 6.3 + alto * 3.4, math.sin(a) * 4.4 * r))
        tallas.append(azar.uniform(0.95, 1.5))
    luz = racimos(centros, tallas, 5200, azar)
    tronco = curvar(torcer([(0, -0.3, 0), (0.05, 0.6, 0.02), (0.22, 1.5, -0.08), (0.10, 2.5, 0.05), (0.18, 3.0, 0.1)], variante))
    nodos, padres = crecer(tronco, luz, 0.21, 5.0, 0.40, np.array([0, 0.08, 0]), azar)
    radios = engordar(padres, 0.0065, 0.40)
    tiras = cadenas(padres, radios)
    nodos = alisar(nodos, tiras, 2)
    corteza = lenar(nodos, padres, radios, tiras, raices(5, 0.24, 0.42, 0.42, 0.25, 0.05), 0.007, lejos)
    hojas = Malla()
    centro = np.array([0.4, 5.2, 0])
    pie, va = puntas(nodos, padres, radios, 0.0125)
    for p, v in repartir(pie, va, 2, 5 if lejos else 1):
        p = p + azar.normal(0, 0.10, 3)
        fuera = unidad((p - centro) * [1, 1.25, 1])
        s = unidad(v * 0.7 + fuera * 0.5 + azar.normal(0, 0.60, 3))
        cara = unidad(fuera * 0.6 + ARRIBA * 0.7 + azar.normal(0, 0.55, 3))
        largo = azar.uniform(0.60, 0.92) * (1.85 if lejos else 1)
        ramilla(hojas, p - s * 0.12, s, cara, largo, largo, SOFORA[azar.integers(2)], azar.uniform(0.05, 0.3), azar.random(), fuera * 0.75 + ARRIBA * 0.45)
    sombrear(hojas, corteza, 0.012 * (4 if lejos else 1))
    return corteza, hojas, "corteza"


def sauce(variante, lejos):
    azar = np.random.default_rng(8 + variante * 100)
    centros, tallas = [], []
    for k in range(24):
        a, alto = k * 2.39996, azar.uniform(0, 1)
        r = math.sqrt(1 - alto ** 2 * 0.92) * azar.uniform(0.7, 1)
        centros.append((math.cos(a) * 3.3 * r - 0.3, 5.2 + alto * 3.3, math.sin(a) * 3.3 * r))
        tallas.append(azar.uniform(0.6, 1.0))
    luz = racimos(centros, tallas, 1500, azar)
    tronco = curvar(torcer([(0, -0.3, 0), (-0.10, 0.7, 0.05), (-0.34, 1.6, 0.10), (-0.22, 2.4, 0.0), (-0.3, 2.8, 0)], variante))
    nodos, padres = crecer(tronco, luz, 0.22, 5.0, 0.50, np.array([0, 0.18, 0]), azar)
    radios = engordar(padres, 0.008, 0.36)
    tiras = cadenas(padres, radios)
    nodos = alisar(nodos, tiras, 2)
    corteza = lenar(nodos, padres, radios, tiras, raices(4, 0.22, 0.36, 0.38, 0.5, 0.05), 0.008, lejos)
    hojas = Malla()
    centro = np.array([-0.3, 4.6, 0])
    pie, va = puntas(nodos, padres, radios, 0.017)
    for p, v in zip(pie, va):
        for _ in range(2 if lejos else 6):
            fuera = unidad((p - centro) * [1, 0.35, 1])
            q = p + azar.normal(0, 0.16, 3)
            s = unidad(v * 0.8 + fuera * 0.6 + ARRIBA * 0.15 + azar.normal(0, 0.50, 3))
            borde = np.hypot(*(p - centro)[[0, 2]]) / 3.6
            suelo = 0.8 + 3.4 * azar.random() ** 1.3 if borde > 0.6 else azar.uniform(2.8, 6.0)
            tramo = azar.uniform(0.5, 0.72) * (1.5 if lejos else 1)
            camino = [q.copy()]
            # Sale hacia fuera y enseguida el peso la deja a plomo.
            while q[1] > suelo and len(camino) < 10:
                s = unidad(s * 0.62 - ARRIBA * 0.60 + azar.normal(0, 0.05, 3))
                q = q + s * tramo
                camino.append(q.copy())
            if len(camino) > 1:
                blando = unidad((camino[len(camino) // 2] - centro) * [1, 0.6, 1])
                varilla(hojas, camino, tramo * (0.75 if lejos else 0.52), azar.uniform(0, math.pi), azar.random(), blando * 0.8 + ARRIBA * 0.1)
    sombrear(hojas, corteza, 0.009 * (4 if lejos else 1))
    return corteza, hojas, "corteza"


def cipres(variante, lejos):
    azar = np.random.default_rng(5 + variante * 100)
    centros, tallas = [], []
    # Llamas de follaje que suben pegadas al tronco, más anchas a un tercio de la altura.
    for k in range(40):
        t = (k + azar.random()) / 40
        r = 1.75 * math.sin(math.pi * min(1, (t * 0.86 + 0.13)) ** 0.75) ** 0.8
        a = k * 2.39996 + azar.normal(0, 0.3)
        centros.append((math.cos(a) * r * azar.uniform(0.5, 0.95), 2.3 + t * 8.0, math.sin(a) * r * azar.uniform(0.5, 0.95)))
        tallas.append(0.38 + 0.42 * (1 - t))
    c, r = np.array(centros), np.array(tallas)
    luz = racimos(centros, tallas, 4200, azar)
    luz[:, 1] += (luz[:, 1] - 2.3) * 0.04
    tronco = curvar(torcer([(0, -0.3, 0), (0.04, 0.8, 0.02), (0.16, 2.0, -0.06), (0.05, 3.6, 0.08), (0.12, 5.6, 0), (0.05, 8.0, 0.05), (0.08, 9.6, 0)], variante))
    nodos, padres = crecer(tronco, luz, 0.17, 2.5, 0.27, np.array([0, 0.45, 0]), azar)
    radios = engordar(padres, 0.006, 0.36)
    # Un tronco seguido también adelgaza aunque tenga pocas ramas.
    alto = np.clip(nodos[: len(tronco), 1] / 10.2, 0, 1)
    radios[: len(tronco)] = np.minimum(radios[: len(tronco)], 0.36 * (1 - alto) ** 0.8 + 0.012)
    tiras = cadenas(padres, radios)
    nodos = alisar(nodos, tiras, 1)
    corteza = lenar(nodos, padres, radios, tiras, raices(5, 0.26, 0.40, 0.45, 0.9, 0.13), 0.0065, lejos)
    hojas = Malla()
    pie, va = puntas(nodos, padres, radios, 0.0105)
    for p, v in repartir(pie, va, 3, 5 if lejos else 1):
        p = p + azar.normal(0, 0.09, 3)
        eje = np.array([0.08, p[1] - 0.5, 0])
        fuera = unidad(p - eje)
        s = unidad(v * 0.4 + fuera * 0.55 + ARRIBA * 0.75 + azar.normal(0, 0.34, 3))
        cara = unidad(azar.normal(0, 1, 3) * [1, 0.4, 1])
        largo = azar.uniform(0.45, 0.85) * (1.75 if lejos else 1)
        ramilla(hojas, p - s * 0.15, s, cara, largo, largo * 0.55, CIPRES[azar.integers(2)], azar.uniform(-0.05, 0.10), azar.random(), fuera * 1.1 + ARRIBA * 0.35)
    sombrear(hojas, corteza, 0.009 * (4 if lejos else 1))
    return corteza, hojas, "fibra"


# --- Salida ------------------------------------------------------------------------------


def imagen(nombre, datos=False):
    img = bpy.data.images.load(os.path.join(AQUI, "texturas", nombre))
    if datos:
        img.colorspace_settings.name = "Non-Color"
    return img


def material(nombre):
    m = bpy.data.materials.new(nombre)
    if nombre == "hojas":
        return m  # El dibujo va aparte, en hojas.webp.
    m.use_nodes = True
    arbol = m.node_tree
    bsdf = arbol.nodes["Principled BSDF"]
    bsdf.inputs["Roughness"].default_value = 0.95
    color = arbol.nodes.new("ShaderNodeTexImage")
    color.image = imagen(f"{nombre}-color.jpg")
    arbol.links.new(color.outputs[0], bsdf.inputs["Base Color"])
    relieve = arbol.nodes.new("ShaderNodeTexImage")
    relieve.image = imagen(f"{nombre}-normal.jpg", True)
    normal = arbol.nodes.new("ShaderNodeNormalMap")
    arbol.links.new(relieve.outputs[0], normal.inputs["Color"])
    arbol.links.new(normal.outputs[0], bsdf.inputs["Normal"])
    return m


def objeto(nombre, datos, mat, padre):
    p, n, uv, c = (np.concatenate(x) for x in (datos.p, datos.n, datos.uv, datos.c))
    caras = np.concatenate(datos.caras)
    de_blender = lambda v: np.stack([v[:, 0], -v[:, 2], v[:, 1]], 1)
    malla = bpy.data.meshes.new(nombre)
    malla.from_pydata(de_blender(p).tolist(), [], caras.tolist())
    indices = np.empty(len(malla.loops), np.int32)
    malla.loops.foreach_get("vertex_index", indices)
    malla.uv_layers.new(name="UVMap").data.foreach_set("uv", uv[indices].ravel())
    malla.polygons.foreach_set("use_smooth", [True] * len(caras))
    attr = malla.color_attributes.new("Color", "FLOAT_COLOR", "POINT")
    attr.data.foreach_set("color", np.hstack([c, np.ones((len(c), 1), np.float32)]).ravel())
    malla.color_attributes.active_color = attr
    malla.normals_split_custom_set_from_vertices(de_blender(n).tolist())
    malla.materials.append(mat)
    o = bpy.data.objects.new(nombre, malla)
    o.parent = padre
    bpy.context.scene.collection.objects.link(o)
    print(f"MALLA {nombre}: {len(caras) * 2} triángulos, alto {p[:, 1].max():.1f}, ancho {np.ptp(p[:, 0]):.1f} x {np.ptp(p[:, 2]):.1f}, luz {c[:, 0].mean():.2f}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--salida", default="public/modelos")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    bpy.ops.wm.read_factory_settings(use_empty=True)
    materiales = {m: material(m) for m in ("hojas", "corteza", "fibra")}
    # Dos formas de cada especie, y cada una con su versión sencilla para verla de lejos.
    for especie, variante, lejos in itertools.product((sofora, sauce, cipres), (0, 1), (False, True)):
        corteza, hojas, piel = especie(variante, lejos)
        nombre = f"{especie.__name__}-{variante}" + ("-lejos" if lejos else "")
        grupo = bpy.data.objects.new(nombre, None)
        bpy.context.scene.collection.objects.link(grupo)
        objeto(f"{nombre}-tronco", corteza, materiales[piel], grupo)
        objeto(f"{nombre}-hojas", hojas, materiales["hojas"], grupo)
    bpy.ops.export_scene.gltf(
        filepath=os.path.abspath(os.path.join(args.salida, "arboles.glb")), export_format="GLB",
        export_image_format="WEBP", export_image_quality=80, export_vertex_color="ACTIVE", export_animations=False,
        export_draco_mesh_compression_enable=True, export_draco_mesh_compression_level=6,
        export_draco_position_quantization=13, export_draco_normal_quantization=7, export_draco_texcoord_quantization=11, export_draco_color_quantization=8)


main()
