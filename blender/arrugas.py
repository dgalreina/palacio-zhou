"""Las arrugas finas y las sombras de una túnica de manga ancha, en una imagen que el juego pone sobre la tela (src/arrugas.ts).

Son las de la propia caída, las que se le planchan a la malla del juego para que no necesite tantos triángulos. Las mangas
llevan tres juegos, uno por caída (de pie, con el codo doblado y apoyado), y el juego pasa de uno a otro.

La imagen tiene cuatro franjas iguales, de abajo arriba: la falda y las tres de las mangas. Rojo y verde, lo que se inclina la
tela; azul, su sombra."""
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

import ropa

ANCHO, FRANJA, MARGEN = 1024, 512, 6
CAPA = "pliegues"
CAIDAS = ("pie", "codo", "apoyo")
VUELTA = 1.08  # La falda da la vuelta entera y un poco más, para que ninguna cara quede partida.
HASTA = 0.012  # Metros: más hondo no es una arruga, es la forma de la tela.


def plano(malla, sitio):
    """El sitio de cada esquina en la primera franja que le toca, en una capa de UV propia."""
    arcos = [d.vector for d in malla.attributes["arco"].data]
    capa = malla.uv_layers.new(name=CAPA).data
    en = lambda q, lado: (MARGEN + q * (lado - 2 * MARGEN)) / lado
    for cara in malla.polygons:
        p = [sitio[k] for k in cara.vertices]
        if max(s[2] for s in p) > 0:
            todo = max(arcos[k].z for k in cara.vertices)
            a = [arcos[k].x / todo % 1 for k in cara.vertices]
            if max(a) - min(a) > 0.5:
                a = [g if g > 0.5 else g + 1 for g in a]
            uvs = [(en(g / VUELTA, ANCHO), en(1 - s[2], FRANJA) / 4) for g, s in zip(a, p)]
        else:
            t = [s[1] for s in p]
            if max(t) - min(t) > 1:  # La costura de abajo es a la vez el principio y el final.
                t = [k if k > 0 else k + 2 for k in t]
            uvs = [(en((s[0] / ropa.PUNO + 1) / 2, ANCHO), (1 + en((k + 1) / 2, FRANJA)) / 4) for s, k in zip(p, t)]
        for b, uv in zip(cara.loop_indices, uvs):
            capa[b].uv = uv


class Tela:
    """Las hebras de un paño y cómo se alisa por ellas."""

    def __init__(self, malla, sitio):
        self.n = len(sitio)
        self.caras = [tuple(c.vertices) for c in malla.polygons]
        lados, largos = {}, set()
        for c in self.caras:
            for k in range(len(c)):
                a = tuple(sorted((c[k], c[k - 1])))
                lados[a] = lados.get(a, 0) + 1
            if len(c) == 4:
                largos |= {(c[0], c[2]), (c[1], c[3])}
        self.borde = sorted({i for a, k in lados.items() if k == 1 for i in a})
        self.lados = np.array(list(lados))
        self.hebras = np.r_[self.lados, np.array(list(largos))]
        self.vecinos = np.bincount(self.lados.ravel(), minlength=self.n)[:, None]
        self.tiran = np.bincount(self.hebras.ravel(), minlength=self.n)[:, None]
        self.triangulos = np.array([t for c in self.caras for t in ((c[0], c[k], c[k + 1]) for k in range(1, len(c) - 1))])

    def reparte(self, pares, a, b):
        """Suma en cada punto lo que le llega por sus hebras."""
        return np.stack([np.bincount(pares[:, 0], a[:, k], self.n) + np.bincount(pares[:, 1], b[:, k], self.n) for k in range(a.shape[1])], 1)

    def media(self, q):
        return self.reparte(self.lados, q[self.lados[:, 1]], q[self.lados[:, 0]]) / self.vecinos

    def normales(self, p):
        t = self.triangulos
        n = np.cross(p[t[:, 1]] - p[t[:, 0]], p[t[:, 2]] - p[t[:, 0]])
        n = np.stack([np.bincount(t.ravel(), np.repeat(n[:, k], 3), self.n) for k in range(3)], 1)
        return n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)


def finas(tela, puntos, plancha, sitio, hasta=0.0):
    """Lo que se le ha planchado a la caída: es lo que se pinta. Se apaga hacia las orillas y en las cenefas, forradas y tiesas,
    y a la mitad en el pecho. `hasta`: desde qué punto del brazo sobran, si ahí la tela se amontona."""
    s = np.array(sitio)
    x, u = np.abs(s[:, 0]), s[:, 2]
    k = np.where(u > 1e-4, np.interp(u, (0.76, 0.84), (1, 0.15)), np.interp(x, (ropa.PUNO - 0.125, ropa.PUNO - 0.095), (1, 0.15)) * np.interp(x, (0.13, 0.19), (0.5, 1)))[:, None]
    if hasta:
        k[u <= 1e-4] *= np.interp(x, (hasta - 0.10, hasta), (1, 0.1))[u <= 1e-4][:, None]
    k[tela.borde] = 0
    for _ in range(3):
        k = np.minimum(k, 0.35 + tela.media(k))
        k[tela.borde] = 0
    d = (np.array(puntos) - np.array(plancha)) * k
    largo = np.linalg.norm(d, axis=1, keepdims=True)
    return d / (1 + (largo / HASTA) ** 2) ** 0.5


def sombra(tela, p, normal, sueltos, rayos=28, lejos=0.07):
    """Cuánto cielo ve cada punto: el fondo de un pliegue, menos. `sueltos`: cuántos son de la tela; los demás, del
    forro de las orillas, no la tapan."""
    arbol = BVHTree.FromPolygons([tuple(q) for q in p], [c for c in tela.caras if max(c) < sueltos])
    azar = np.random.default_rng(1)
    d = azar.normal(size=(rayos, 3))
    d /= np.linalg.norm(d, axis=1, keepdims=True)
    ve = np.zeros((tela.n, 1))
    for i in range(tela.n):
        n = normal[i]
        o = Vector(p[i] + n * 0.0015)
        for q in d:
            q = n + q  # Más rayos hacia fuera que de lado.
            choca = arbol.ray_cast(o, Vector(q / np.linalg.norm(q)), lejos)[3]
            ve[i] += 1 if choca is None else choca / lejos
    ve /= rayos
    return (ve + tela.media(ve)) / 2


def estampar(lienzo, hecho, uv, valores):
    """Pinta triángulos en el lienzo; `uv` en puntos de la imagen."""
    alto, ancho, _ = lienzo.shape
    bajo, tope = np.floor(uv.min(1)).astype(int), np.ceil(uv.max(1)).astype(int)
    for k in range(len(uv)):
        (x0, y0), (x1, y1) = np.maximum(bajo[k], 0), np.minimum(tope[k], (ancho - 1, alto - 1))
        xs, ys = np.meshgrid(np.arange(x0, x1 + 1), np.arange(y0, y1 + 1))
        a, b, c = uv[k]
        det = (b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1])
        if abs(det) < 1e-9:
            continue
        qx, qy = xs + 0.5 - a[0], ys + 0.5 - a[1]
        l1, l2 = (qx * (c[1] - a[1]) - qy * (c[0] - a[0])) / det, (qy * (b[0] - a[0]) - qx * (b[1] - a[1])) / det
        dentro = (l1 >= -0.02) & (l2 >= -0.02) & (l1 + l2 <= 1.02)
        w = np.stack([1 - l1 - l2, l1, l2], 2)[dentro]
        lienzo[ys[dentro], xs[dentro]] = w @ valores[k]
        hecho[ys[dentro], xs[dentro]] = True


def rellenar(lienzo, hecho, veces=MARGEN + 4):
    """Lo de al lado de cada pieza, con su mismo color: de lejos, si no, asomaría el fondo."""
    for _ in range(veces):
        suma, cuantos = np.zeros_like(lienzo), np.zeros(hecho.shape)
        for eje, paso in ((0, 1), (0, -1), (1, 1), (1, -1)):
            h = np.roll(hecho, paso, eje)
            suma += np.roll(lienzo, paso, eje) * h[..., None]
            cuantos += h
        nuevo = ~hecho & (cuantos > 0)
        lienzo[nuevo] = suma[nuevo] / cuantos[nuevo][:, None]
        hecho = hecho | nuevo


def hornear(malla, sitio, caidas, arrugas, archivo, sueltos):
    """`caidas`: dónde está cada punto, en su postura, en cada una de `CAIDAS`; `arrugas`, lo que se le añade a cada una (`finas`). La malla ya lleva la capa de `plano`."""
    tela = Tela(malla, sitio)
    s = np.array(sitio)
    uv = np.empty(len(malla.loops) * 2)
    malla.uv_layers[CAPA].data.foreach_get("uv", uv)
    uv = uv.reshape(-1, 2) * (ANCHO, FRANJA * 4)
    esquinas = np.array([t for c in malla.polygons for t in ((c.loop_indices[0], c.loop_indices[k], c.loop_indices[k + 1]) for k in range(1, len(c.loop_indices) - 1))])
    es_falda = (s[tela.triangulos, 2].max(1) > 0)
    lienzo, hecho = np.zeros((FRANJA * 4, ANCHO, 3)), np.zeros((FRANJA * 4, ANCHO), bool)
    lienzo[:] = (0, 0, 1)
    rizadas = {}
    for k, caida in enumerate(CAIDAS):
        base = np.array(caidas[caida])
        p = base + arrugas[caida]
        n0, n1 = tela.normales(base), tela.normales(p)
        ve = sombra(tela, p, n1, sueltos)
        hondo = ((p - base) * n0).sum(1, keepdims=True)
        lomo = hondo.copy()
        for _ in range(12):
            lomo = (lomo + tela.media(lomo)) / 2
        tono = np.clip(0.30 + 0.70 * np.clip(ve / 0.92, 0, 1) ** 1.3 + np.clip((hondo - lomo) / 0.004, -1, 1) * 0.13, 0.1, 1)
        rizadas[caida] = p
        usa = np.ones(len(esquinas), bool) if k == 0 else ~es_falda
        tri, esq = tela.triangulos[usa], esquinas[usa]
        # A lo ancho de la imagen, sobre la tela: con eso y la normal, el juego sabe hacia dónde se inclina.
        e1, e2 = base[tri[:, 1]] - base[tri[:, 0]], base[tri[:, 2]] - base[tri[:, 0]]
        d1, d2 = uv[esq[:, 1], 0] - uv[esq[:, 0], 0], uv[esq[:, 2], 0] - uv[esq[:, 0], 0]
        cara = np.cross(e1, e2)
        hacia = (np.cross(e2, cara) * d1[:, None] + np.cross(cara, e1) * d2[:, None])
        valores = np.zeros((len(tri), 3, 3))
        for j in range(3):
            n = n0[tri[:, j]]
            T = hacia - n * (hacia * n).sum(1, keepdims=True)
            T /= np.maximum(np.linalg.norm(T, axis=1, keepdims=True), 1e-15)
            m, B = n1[tri[:, j]], np.cross(n, T)
            z = np.maximum((m * n).sum(1), 0.35)
            x, y = (m * T).sum(1) / z, (m * B).sum(1) / z
            freno = 1 + np.hypot(x, y) / 1.6  # Un pliegue muy cerrado daría un canto de cartón.
            valores[:, j] = np.stack([x / freno, y / freno, tono[tri[:, j], 0]], 1)
        estampar(lienzo, hecho, uv[esq] + np.array([0, FRANJA * k]) * np.ones((len(esq), 3, 1)), valores)
        print("ARRUGAS", caida, "mm", np.quantile(np.abs(hondo) * 1000, (0.5, 0.9, 0.99)).round(1), "sombra", np.quantile(tono, (0.02, 0.2, 0.5)).round(2))
    rellenar(lienzo, hecho)
    lienzo[..., :2] = np.clip(lienzo[..., :2] / 2 * 0.5 + 0.5, 0, 1)  # Hasta 2 de pendiente.
    guardar(lienzo, archivo)
    return rizadas


def guardar(lienzo, archivo):
    alto, ancho, _ = lienzo.shape
    img = bpy.data.images.new(CAPA, ancho, alto)
    img.colorspace_settings.name = "Non-Color"
    img.pixels.foreach_set(np.dstack([lienzo, np.ones((alto, ancho))]).astype(np.float32).ravel())
    img.filepath_raw, img.file_format = archivo, "WEBP"
    img.save(quality=92)
    bpy.data.images.remove(img)
