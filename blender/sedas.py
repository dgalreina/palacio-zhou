"""Las telas de la protagonista: damasco coral de nubes, brocados crema y oro, gasa y la
filigrana bordada de las mangas. Cada una con su color, su relieve, su brillo y su metal.

El damasco se repite cada 32 cm en las dos direcciones. El brocado se repite cada 20 cm a lo
largo (v) y a lo ancho (u) lleva las telas de `FRANJAS`."""
import math

import numpy as np

from bordado import Lienzo, espiral, normales, une

DAMASCO = 0.32  # Metros que cubre el dibujo antes de repetirse.
BROCADO = 0.20
FRANJAS = {"puno": (0.0, 0.36), "faja": (0.36, 0.64), "cuello": (0.64, 0.80), "forro": (0.80, 0.93), "ribete": (0.93, 1.0)}

# La seda se pinta con el velo rosado que tienen las mangas; en el cuerpo, `HONDO` la tiñe de coral.
CORAL = np.array((0.455, 0.105, 0.072))
HONDO = (0.88, 0.50, 0.38)
CREMA = np.array((0.64, 0.565, 0.44))
LILA = np.array((0.53, 0.455, 0.48))
BLANCO = np.array((0.76, 0.715, 0.70))
ORO = np.array((0.60, 0.44, 0.155))
ORO_PALIDO = np.array((0.76, 0.66, 0.33))
ORO_HONDO = np.array((0.30, 0.195, 0.055))
TURQUESA, TURQUESA_HONDO = np.array((0.085, 0.36, 0.47)), np.array((0.03, 0.17, 0.25))
VERDE, VERDE_HONDO = np.array((0.20, 0.23, 0.075)), np.array((0.09, 0.11, 0.03))
METAL = 0.45  # Lo que el hilo de oro tiene de metal.


def suave(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def damasco(lado=1024):
    """Nubes en voluta que se tapan unas a otras. Devuelve el dibujo, de 0 a 1."""
    azar = np.random.default_rng(21)
    yy, xx = np.mgrid[0:lado, 0:lado] / lado
    dibujo = np.zeros((lado, lado))
    celdas = 6
    sitios = [((i + 0.5 * (j % 2) + azar.uniform(-0.28, 0.28)) / celdas, (j + azar.uniform(-0.28, 0.28)) / celdas) for i in range(celdas) for j in range(celdas)]
    azar.shuffle(sitios)
    for cx, cy in sitios:
        dx, dy = (xx - cx + 0.5) % 1 - 0.5, (yy - cy + 0.5) % 1 - 0.5
        r, a = np.hypot(dx, dy), np.arctan2(dy, dx)
        giro, fase = azar.choice((-1, 1)), azar.uniform(0, 6.28)
        # Contorno de nube: un disco con lóbulos y una cola que se estira.
        radio = azar.uniform(0.085, 0.125) * (1 + 0.10 * np.cos(3 * a + fase) + 0.30 * np.clip(np.cos(a - fase), 0, 1) ** 4)
        dentro = r < radio
        k = r / radio
        onda = 4.0 * k + giro * (a - fase) / (2 * math.pi)
        linea = suave(0.30, 0.12, np.abs((onda + 0.5) % 1 - 0.5))
        borde = suave(0.045, 0.015, np.abs(k - 0.97))
        nuevo = np.clip(np.maximum(linea * 0.85, borde) + 0.10 * (1 - k), 0, 1)
        dibujo = np.where(dentro, nuevo, dibujo)
    for eje in (0, 1):
        dibujo = (np.roll(dibujo, 1, eje) + 2 * dibujo + np.roll(dibujo, -1, eje)) / 4
    return dibujo


def coral():
    d = damasco()
    n = d.shape[0]
    azar = np.random.default_rng(5)
    hilo = azar.normal(1, 0.018, (n, 1)) * azar.normal(1, 0.018, (1, n)) * azar.normal(1, 0.025, (n, n))
    claro = CORAL * np.array((1.10, 1.30, 1.36))
    color = (CORAL * 0.94 * (1 - d[..., None]) + claro * d[..., None]) * hilo[..., None]
    # El dibujo está tejido en raso: refleja más liso que el fondo.
    return color, d * 0.9, 0.72 - 0.17 * d, np.zeros_like(d)


def flor(f, cx, cy, r, w):
    """Florón de cuatro hojas con volutas entre ellas."""
    for k in range(4):
        a = k * math.pi / 2
        t = np.linspace(0, 1, 40)
        radio = r * (0.22 + 0.78 * np.sin(math.pi * t) ** 0.8)
        b = a + (t - 0.5) * 1.35
        f.hilo(np.stack([cx + radio * np.cos(b), cy + radio * np.sin(b)], 1), lambda t: w)
        for s in (-1, 1):
            f.hilo(espiral(cx + r * 1.02 * math.cos(a + s * 0.62), cy + r * 1.02 * math.sin(a + s * 0.62), r * 0.24, a, 1.1, s), lambda t: w * 0.8)
    f.hilo([(cx, cy), (cx + 0.1, cy)], lambda t: w * 2.6)


def brocado(ancho=1024, alto=1024):
    oro, turquesa, verde = (Lienzo(ancho, alto) for _ in range(3))
    yy, xx = np.mgrid[0:alto, 0:ancho]
    u = xx / ancho
    centro = lambda franja: ancho * sum(FRANJAS[franja]) / 2
    recta = lambda x, w: oro.hilo([(x, -20), (x, alto + 20)], lambda t: w)
    # Puño: florones grandes de oro que alternan con una pieza de turquesa.
    c = centro("puno")
    for x, w in ((26, 4), (318, 5), (336, 3)):
        recta(x, w)
    flor(oro, c - 12, alto * 0.24, 88, 8)
    flor(oro, c - 12, alto * 0.24, 44, 6)
    for s in (-1, 1):
        for k in (0.47, 0.99):
            oro.hilo(espiral(c - 12 + s * 58, alto * k, 44, math.pi / 2, 1.5, s), lambda t: 8 - 3 * t)
            oro.hilo(une((c - 12 + s * 58, alto * k + 44), (c - 12, alto * k - 60), 0.25 * s), lambda t: 7 - 3 * t)
    for k, w in ((-1, 26), (1, 26), (0, 40)):
        (turquesa if k == 0 else verde).hilo([(c - 12, alto * 0.74 + k * 44 - 13), (c - 12, alto * 0.74 + k * 44 + 13)], lambda t, w=w: w)
        for s in (-1, 1):
            verde.hilo(espiral(c - 12 + s * 26, alto * 0.74 + k * 34, 19, 0, 0.9, s), lambda t: 8)
    # Faja: manchas de brocado de oro con hojarasca sobre crema.
    c, r = centro("faja"), 0.14 * ancho
    for k in range(4):
        s = 1 if k % 2 else -1
        for j in range(3):
            oro.hilo(espiral(c + s * (j - 1) * 82, alto * (k + 0.25 + 0.22 * j) / 4, 40 - 7 * j, j + k, 1.4, s), lambda t: 4 - 2 * t)
    # Cuello: media tira bordada en oro y media de raso liso.
    a, b = (ancho * q for q in FRANJAS["cuello"])
    for x, w in ((a + 6, 5), (a + 88, 4)):
        recta(x, w)
    for k in range(4):
        flor(oro, a + 47, alto * (k + 0.5) / 4, 27, 4)
        for s in (-1, 1):
            oro.hilo(espiral(a + 47 + s * 18, alto * (k + 0.5) / 4 + 82 + s * 20, 20, k, 1.2, s), lambda t: 4.5)
    azar = np.random.default_rng(9)
    ruido = azar.normal(0, 1, (alto, ancho))
    sarga = 0.5 + 0.5 * np.cos(2 * np.pi * (xx + yy) / 4)
    en = lambda franja: (u >= FRANJAS[franja][0]) & (u < FRANJAS[franja][1])
    d = damasco(1024)[: alto, : ancho]
    fondo = np.where(en("forro")[..., None], LILA, CREMA)
    fondo = np.where((en("cuello") | en("ribete") | en("faja"))[..., None], BLANCO, fondo)
    fondo = np.where(en("faja")[..., None], np.array((0.80, 0.76, 0.67)), fondo)
    fondo = np.where((en("puno") & (xx > 340))[..., None], LILA * 1.08, fondo)
    # Manchas de la faja: donde el fondo mismo es de oro mate.
    q, p = 2 * np.pi * yy / alto, 2 * np.pi * (u - FRANJAS["faja"][0]) / 0.28
    onda = np.sin(2 * q + 0.9 * np.sin(p + 1) + 0.5 * np.sin(3 * q + 2 * p)) + 0.75 * np.sin(3 * q - 1.1 * p + 0.8 * np.sin(q)) + 0.35 * np.sin(7 * q + 3 * p)
    mancha = suave(0.10, 0.28, onda) * en("faja")
    perfil = suave(0.16, 0.05, np.abs(onda - 0.12)) * en("faja")  # Hilo de oro que contornea cada mancha.
    fondo = fondo * (1 - 0.80 * mancha[..., None]) + ORO_PALIDO * 0.80 * mancha[..., None]
    fondo = fondo * (1 - 0.45 * perfil[..., None]) + ORO * 1.1 * 0.45 * perfil[..., None]
    fondo = fondo * (1 - 0.13 * d[..., None]) * (1 + 0.07 * (sarga - 0.5) + 0.022 * ruido)[..., None]
    altura, metal, rugosidad = 0.25 * sarga + 0.35 * d, 0.04 * mancha, 0.62 - 0.12 * d - 0.10 * mancha
    color = fondo
    for f, tono, hondo, m in ((oro, ORO, ORO_HONDO, METAL), (verde, VERDE, VERDE_HONDO, 0.0),
                              (turquesa, TURQUESA, TURQUESA_HONDO, 0.0)):
        hilo = np.clip((1 - f.cerca) * 4, 0, 1)
        lomo = np.sqrt(np.clip(1 - f.cerca ** 2, 0, 1))
        puntada = 0.5 + 0.5 * np.cos(2 * np.pi * (f.largo + 1.6 * f.lado) / 5)
        color = color * (1 - 0.35 * np.clip(1.7 - f.cerca, 0, 1) * (f.cerca < 8))[..., None]
        hebra = hondo + (tono - hondo) * np.clip(0.72 + 0.2 * lomo + 0.2 * (puntada - 0.5) + 0.05 * ruido, 0, 1)[..., None]
        color = color * (1 - hilo[..., None]) + hebra * hilo[..., None]
        altura = altura * (1 - hilo) + hilo * (1.4 * lomo + 0.5 * puntada * lomo)
        rugosidad = rugosidad * (1 - hilo) + hilo * (0.42 - 0.08 * puntada)
        metal = metal * (1 - hilo) + hilo * m
    return color, altura, rugosidad, metal


def filigrana(lado=1024):
    """Medallón triangular de loto con sartas de perlas. La base queda abajo; devuelve también el alfa."""
    f, perlas, relleno = (Lienzo(lado, lado) for _ in range(3))
    m, w = lado / 2, 11
    arriba, abajo = 70, 720  # Punta y base, en píxeles desde arriba.

    def par(puntos, grueso):
        p = np.array(puntos, float)
        f.hilo(p, grueso)
        f.hilo(np.stack([2 * m - p[:, 0], p[:, 1]], 1), grueso)

    lleno = lambda k=1.0: (lambda t: w * k)
    afila = lambda k=1.0: (lambda t: w * k * (1 - 0.6 * t))
    # Contorno de lóbulos, doble, de la punta a las esquinas.
    esquinas = [(m, arriba), (m + 95, 215), (m + 175, 330), (m + 285, 470), (m + 380, abajo - 40)]
    for dentro, k in ((0, 1.25), (26, 0.7)):
        for a, b in zip(esquinas, esquinas[1:]):
            a, b = ((m + (x - m) * (1 - dentro / 380), y + dentro * 0.9) for x, y in (a, b))
            par(une(a, b, -0.24), lleno(k))
    base = [(m, abajo + 34), (m + 135, abajo + 10), (m + 265, abajo + 6), (m + 380, abajo - 40)]
    for sube, k in ((0, 1.25), (24, 0.7)):
        for a, b in zip(base, base[1:]):
            par(une((a[0], a[1] - sube), (b[0], b[1] - sube), 0.22), lleno(k))
    # Florón del centro, con pétalos.
    for r, k in ((118, 1.1), (92, 0.7)):
        f.hilo([(m, 470 - r), (m + r, 470), (m, 470 + r), (m - r, 470), (m, 470 - r)], lleno(k))
    for k in range(4):
        a = math.pi / 4 + k * math.pi / 2
        for r in (30, 18):
            t = np.linspace(0, 2 * math.pi, 40)
            f.hilo(np.stack([m + 34 * math.cos(a) + r * np.cos(t), 470 + 34 * math.sin(a) + r * np.sin(t)], 1), lleno(0.6))
    # Volutas y pétalos que llenan los lados y la punta.
    for x, y, r, a, s in ((60, 215, 40, 1.5, 1), (62, 300, 46, -1.2, -1), (165, 420, 50, 2.0, 1), (205, 545, 58, -1.6, -1), (110, 640, 52, 0.6, 1),
                          (292, 610, 44, 1.2, 1), (215, 660, 34, 2.6, -1), (30, 660, 30, 0, 1)):
        par(espiral(m + x, y, r, a, 1.35, s), afila(0.95))
        par(espiral(m + x, y, r * 1.28, a + 2.6, 0.55, s), afila(0.6))
    for a, b, c in (((8, 150), (60, 260), 0.3), ((20, 330), (130, 395), -0.3), ((135, 470), (250, 500), 0.35), ((120, 560), (190, 610), 0.3),
                    ((20, 600), (90, 590), 0.35), ((255, 545), (330, 655), 0.25), ((150, 700), (260, 690), -0.2)):
        par(une((m + a[0], a[1]), (m + b[0], b[1]), c), afila(0.9))
    for x, y in ((0, arriba - 14), (396, abajo - 34)):
        for s in (-1, 1):
            perlas.hilo([(m + s * x, y), (m + s * x + 0.1, y)], lambda t: 34)
    # Sartas de perlas en ondas y tres colgantes.
    nudos = [m - 300, m - 105, m + 105, m + 300]
    for a, b in zip(nudos, nudos[1:]):
        for t in np.linspace(0, 1, 13):
            x, y = a + (b - a) * t, abajo + 52 + 62 * 4 * t * (1 - t)
            perlas.hilo([(x, y), (x + 0.1, y)], lambda t: 13)
    for x in nudos:
        for k in range(7):
            perlas.hilo([(x, abajo + 52 + 19 * k), (x + 0.1, abajo + 52 + 19 * k)], lambda t: 15)
        f.hilo([(x, abajo + 182), (x + 20, abajo + 205), (x, abajo + 228), (x - 20, abajo + 205), (x, abajo + 182)], lleno(0.7))
    hilo, bola = (np.clip((1 - q.cerca) * 4, 0, 1) for q in (f, perlas))
    lomo, esfera = (np.sqrt(np.clip(1 - q.cerca ** 2, 0, 1)) for q in (f, perlas))
    puntada = 0.5 + 0.5 * np.cos(2 * np.pi * (f.largo + 1.6 * f.lado) / 5)
    marfil, hondo = np.array((0.80, 0.66, 0.42)), np.array((0.42, 0.27, 0.10))
    color = hondo + (marfil - hondo) * np.clip(0.62 + 0.30 * lomo + 0.2 * (puntada - 0.5), 0, 1)[..., None]
    color = color * (1 - bola[..., None]) + np.array((0.86, 0.82, 0.76)) * (0.65 + 0.35 * esfera)[..., None] * bola[..., None]
    altura = np.maximum(hilo * (1.3 * lomo + 0.4 * puntada * lomo), bola * 2.6 * esfera)
    return color, altura, 0.42 - 0.17 * bola, 0.18 * hilo * (1 - bola), np.maximum(hilo, bola)


def teñible(mat):
    """El color de cada vértice (sombra y tono) multiplica al de la tela."""
    nodos, enlaces = mat.node_tree.nodes, mat.node_tree.links
    base = nodos["Principled BSDF"].inputs["Base Color"]
    tono, mezcla = nodos.new("ShaderNodeVertexColor"), nodos.new("ShaderNodeMix")
    tono.layer_name = "mechon"
    mezcla.data_type, mezcla.blend_type = "RGBA", "MULTIPLY"
    mezcla.inputs[0].default_value = 1.0
    if base.links:
        enlaces.new(base.links[0].from_socket, mezcla.inputs[6])
    else:
        mezcla.inputs[6].default_value = base.default_value
    enlaces.new(tono.outputs[0], mezcla.inputs[7])
    enlaces.new(mezcla.outputs[2], base)


def materiales():
    """Los materiales de Blender: seda, brocado, filigrana y gasa."""
    import vestuario as v
    from bordado import capas, imagen_datos

    salida = {}
    for nombre, telas, fuerza in (("seda", coral(), 0.5), ("brocado", brocado(), 1.2), ("filigrana", filigrana(), 1.2)):
        color, altura, rugosidad, metal, *alfa = (c.astype(np.float32) for c in telas)
        mat = v.material(nombre, v.imagen(nombre, color, *alfa), 0.6, alfa=bool(alfa))
        relieve = normales(altura, fuerza)
        capas(mat, imagen_datos(nombre + "-relieve", relieve), imagen_datos(nombre + "-datos", np.dstack([np.ones_like(metal), rugosidad, metal])))
        salida[nombre] = mat
    gasa = v.material("gasa", None, 0.55, (0.84, 0.77, 0.75))
    gasa.node_tree.nodes["Principled BSDF"].inputs["Alpha"].default_value = 0.30
    salida["gasa"] = gasa
    salida["hilo"] = v.material("hilo", None, 0.55, (0.90, 0.85, 0.80))  # Costuras y dobladillo de la gasa.
    salida["cuentas"] = v.material("cuentas", None, 0.28, (1, 1, 1))  # El color de cada una va en sus vértices.
    # Aparte, para que el juego sepa cuáles son: la falda y los cabos del lazo van siempre detrás de lo que los roza, y el zapato no la atraviesa.
    salida["zapato"] = v.material("zapato", None, 0.55, tuple(float(c) for c in CORAL))
    for mat in salida.values():
        teñible(mat)
    for nombre in ("falda", "lazo"):
        salida[nombre] = salida["seda"].copy()
        salida[nombre].name = nombre
    return salida
