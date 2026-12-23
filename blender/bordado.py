"""Sedas con dibujo: bordado de hilo de oro y nubes tejidas, por capas (color, relieve,
brillo y metal), como se pintan los materiales en un programa de texturas.

La tira de bordado se repite a lo largo (v, cada 20 cm). A lo ancho (u) lleva tres telas:
    0    - 0.5   ribete del manto, con nubes de oro (5 cm)
    0.5  - 0.75  faja y cintas, con dos hilos de oro
    0.75 - 1     faja, con greca de truenos en oro
"""

import math

import numpy as np

ANCHO, ALTO = 512, 1024
PERIODO = 0.20  # Metros de tela que cubre la tira a lo largo.
ORO = np.array((0.66, 0.42, 0.13))
ORO_HONDO = np.array((0.30, 0.16, 0.04))
RIBETE = np.array((0.255, 0.285, 0.375))
CARBON = np.array((0.034, 0.030, 0.031))


class Lienzo:
    """Hilos bordados sobre una tela, medidos en píxeles. Se repite de arriba abajo."""

    def __init__(self, ancho, alto, repite_x=False):
        self.ancho, self.alto, self.repite_x = ancho, alto, repite_x
        self.cerca = np.full((alto, ancho), 9.0, np.float32)  # 0 en el centro del hilo, 1 en su borde.
        self.largo = np.zeros((alto, ancho), np.float32)
        self.lado = np.zeros((alto, ancho), np.float32)

    def hilo(self, puntos, grueso):
        """`grueso`: función de 0 a 1 a lo largo del trazo, en píxeles."""
        p = np.array(puntos, np.float64)
        tramo = np.r_[0, np.cumsum(np.hypot(*np.diff(p, axis=0).T))]
        n = max(int(tramo[-1] / 0.7), 2)
        s = np.linspace(0, tramo[-1], n)
        q = np.stack([np.interp(s, tramo, p[:, k]) for k in (0, 1)], 1)
        t = np.gradient(q, axis=0)
        t /= np.maximum(np.linalg.norm(t, axis=1), 1e-9)[:, None]
        for (x, y), (tx, ty), si in zip(q, t, s):
            w = grueso(si / tramo[-1]) / 2
            m = int(w) + 2
            xs, ys = np.arange(int(x) - m, int(x) + m + 1), np.arange(int(y) - m, int(y) + m + 1)
            if not self.repite_x:
                xs = xs[(xs >= 0) & (xs < self.ancho)]
            if not len(xs):
                continue
            dx, dy = np.meshgrid(xs - x, ys - y)
            d = np.hypot(dx, dy) / w
            ix = np.ix_(ys % self.alto, xs % self.ancho)
            gana = d < self.cerca[ix]
            for capa, valor in ((self.cerca, d), (self.largo, si + dx * tx + dy * ty), (self.lado, (dx * -ty + dy * tx) / w)):
                trozo = capa[ix]
                trozo[gana] = valor[gana]
                capa[ix] = trozo


def espiral(cx, cy, radio, desde, vueltas, giro):
    """De fuera adentro."""
    t = np.linspace(0, 1, 60)
    a = desde + giro * 2 * np.pi * vueltas * t
    r = radio * (1 - 0.86 * t ** 0.85)
    return np.stack([cx + r * np.cos(a), cy + r * np.sin(a)], 1)


def une(a, b, comba):
    """Arco suave entre dos puntos."""
    a, b = np.array(a, float), np.array(b, float)
    medio = (a + b) / 2 + np.array([-(b - a)[1], (b - a)[0]]) * comba
    t = np.linspace(0, 1, 24)[:, None]
    return (1 - t) ** 2 * a + 2 * t * (1 - t) * medio + t ** 2 * b


def nube(lienzo, cx, cy, r, sentido, grueso, vertical=0):
    """Voluta de nube: una cabeza en espiral, otra menor enfrentada y una cola que se afila.

    Con `vertical` a 1 o -1 corre de abajo arriba, con el lomo a un lado o al otro."""
    def pon(puntos, w):
        p = np.array(puntos)
        if vertical:
            p = np.stack([cx + (p[:, 1] - cy) * vertical, cy + (p[:, 0] - cx)], 1)
        lienzo.hilo(p, w)

    afila = lambda k: (lambda t: grueso * k * (1.0 - 0.55 * t))
    grande = espiral(cx, cy, r, math.pi / 2, 1.45, sentido)
    pon(grande, afila(1))
    chica = espiral(cx + sentido * r * 1.55, cy + r * 0.38, r * 0.62, math.pi / 2, 1.3, -sentido)
    pon(chica, afila(0.85))
    pon(une(grande[0], chica[0], 0.10 * sentido), lambda t: grueso)
    pon(une(grande[0], (cx - sentido * r * 2.5, cy + r * 0.55), 0.22 * sentido), lambda t: grueso * (1 - 0.8 * t))
    pon(une((cx + sentido * r * 1.6, cy + r * 1.35), (cx - sentido * r * 1.5, cy + r * 1.55), 0.10 * sentido),
        lambda t: grueso * 0.75 * math.sin(math.pi * min(max(t, 0.08), 0.92)))


def tira():
    """Las capas de la tira: color lineal, altura, brillo (rugosidad) y metal."""
    f = Lienzo(ANCHO, ALTO)
    # Ribete: nubes encadenadas que cambian de lado, entre dos orillas de hilo.
    medio = ANCHO // 2
    y = np.linspace(-20, ALTO + 20, 400)
    for x, w in ((15, 6.0), (28, 2.6), (medio - 15, 6.0), (medio - 28, 2.6)):
        f.hilo(np.stack([np.full_like(y, x), y], 1), lambda t, w=w: w)
    paso = ALTO // 4
    for k in range(4):
        s = 1 if k % 2 else -1
        nube(f, medio / 2 - s * 14, paso * (k + 0.55), 49, 1, 9.5, vertical=s)
        nube(f, medio / 2 - s * 52, paso * (k + 0.02), 19, -1, 6.0, vertical=s)
        for j in range(3):  # Puntadas sueltas en los huecos.
            f.hilo([(medio / 2 - s * 82, paso * (k + 0.62 + 0.07 * j)), (medio / 2 - s * 82 + 0.1, paso * (k + 0.62 + 0.07 * j) + 7 - 2 * j)],
                   lambda t, j=j: 7 - 1.5 * j)
    # Faja lisa: dos hilos.
    for x in (medio + 31, medio + 97):
        f.hilo(np.stack([np.full_like(y, x), y], 1), lambda t: 4.6)
    # Greca de truenos.
    x0, modulo = medio + 128, ALTO // 16
    for x in (x0 + 14, x0 + 114):
        f.hilo(np.stack([np.full_like(y, x), y], 1), lambda t: 4.0)
    for k in range(16):
        g, a = k * modulo + 6, modulo - 12
        izq, der = x0 + 30, x0 + 98
        camino = [(izq, g), (der, g), (der, g + a), (izq + 14, g + a), (izq + 14, g + 0.36 * a), (der - 16, g + 0.36 * a), (der - 16, g + 0.68 * a), (izq + 30, g + 0.68 * a)]
        if k % 2:
            camino = [(izq + der - px, py) for px, py in camino]
        f.hilo(camino, lambda t: 5.0)

    azar = np.random.default_rng(12)
    hilo = np.clip((1.0 - f.cerca) * 4, 0, 1)
    # Puntada de satén: cada pasada del hilo cruza el trazo, algo inclinada.
    puntada = 0.5 + 0.5 * np.cos(2 * np.pi * (f.largo + 1.6 * f.lado) / 4.4)
    lomo = np.sqrt(np.clip(1 - f.cerca ** 2, 0, 1))
    yy, xx = np.mgrid[0:ALTO, 0:ANCHO]
    sarga = 0.5 + 0.5 * np.cos(2 * np.pi * (xx + yy) / 4)  # La trama de la seda de debajo.
    ruido = azar.normal(0, 1, (ALTO, ANCHO))
    fondo = np.where((xx < medio)[..., None], RIBETE, CARBON) * (1 + 0.10 * (sarga - 0.5) + 0.03 * ruido)[..., None]
    # El hilo da algo de sombra a la tela de alrededor.
    fondo *= (1 - 0.42 * np.clip(1.9 - f.cerca, 0, 1) * (f.cerca < 8))[..., None]
    gastado = np.clip(0.80 + 0.16 * lomo + 0.16 * (puntada - 0.5) + 0.05 * ruido, 0, 1)[..., None]
    oro = ORO_HONDO + (ORO - ORO_HONDO) * gastado
    color = fondo * (1 - hilo[..., None]) + oro * hilo[..., None]
    altura = hilo * (1.5 * lomo + 0.55 * puntada * lomo) + (1 - hilo) * 0.28 * sarga
    rugosidad = (1 - hilo) * np.where(xx < medio, 0.60, 0.52) + hilo * (0.40 - 0.08 * puntada)
    return color.astype(np.float32), altura.astype(np.float32), rugosidad.astype(np.float32), (hilo * 0.92).astype(np.float32)


def nubes(lado=1024):
    """Dibujo de nubes que se repite en las dos direcciones, para tejerlo tono sobre tono."""
    f = Lienzo(lado, lado, repite_x=True)
    k = lado / 1024
    for cx, cy, r, s in ((300, 250, 92, 1), (790, 730, 92, -1), (800, 190, 52, 1), (260, 700, 52, -1), (560, 480, 40, -1), (60, 980, 40, 1)):
        nube(f, cx * k, cy * k, r * k, s, 0.24 * r * k + 6 * k)
    return np.clip((1.0 - f.cerca) * 5, 0, 1).astype(np.float32)


def normales(altura, fuerza):
    """Mapa de normales (la capa azul y morada) de una altura que se repite de arriba abajo."""
    gx = (np.roll(altura, -1, 1) - np.roll(altura, 1, 1)) * fuerza / 2
    gx[:, (0, -1)] = 0
    gy = (np.roll(altura, -1, 0) - np.roll(altura, 1, 0)) * fuerza / 2
    n = np.dstack([-gx, -gy, np.ones_like(gx)])
    return (n / np.linalg.norm(n, axis=2, keepdims=True) * 0.5 + 0.5).astype(np.float32)


def imagen_datos(nombre, rgb):
    """Imagen sin corrección de color, para relieve, brillo y metal."""
    import bpy

    alto, ancho, _ = rgb.shape
    img = bpy.data.images.new(nombre, ancho, alto)
    img.colorspace_settings.name = "Non-Color"
    img.pixels.foreach_set(np.dstack([rgb, np.ones((alto, ancho), np.float32)]).astype(np.float32).ravel())
    img.pack()
    return img


def capas(mat, relieve=None, datos=None):
    """Enchufa a un material el relieve y la textura de brillo (verde) y metal (azul)."""
    nodos, enlaces = mat.node_tree.nodes, mat.node_tree.links
    bsdf = next(n for n in nodos if n.type == "BSDF_PRINCIPLED")
    if relieve:
        tex, mapa = nodos.new("ShaderNodeTexImage"), nodos.new("ShaderNodeNormalMap")
        tex.image = relieve
        enlaces.new(tex.outputs["Color"], mapa.inputs["Color"])
        enlaces.new(mapa.outputs[0], bsdf.inputs["Normal"])
    if datos:
        tex, separa = nodos.new("ShaderNodeTexImage"), nodos.new("ShaderNodeSeparateColor")
        tex.image = datos
        enlaces.new(tex.outputs["Color"], separa.inputs[0])
        enlaces.new(separa.outputs["Green"], bsdf.inputs["Roughness"])
        enlaces.new(separa.outputs["Blue"], bsdf.inputs["Metallic"])


def material():
    import vestuario as v

    color, altura, rugosidad, metal = tira()
    mat = v.material("bordado", v.imagen("bordado", color), 0.6)
    capas(mat, imagen_datos("bordado-relieve", normales(altura, 1.1)),
          imagen_datos("bordado-datos", np.dstack([np.ones_like(metal), rugosidad, metal])))
    return mat
