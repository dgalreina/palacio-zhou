"""Las telas, lacas y pinturas del cuarto de Yun. Parte de cinco dibujos hechos con OpenAI para el proyecto y los deja listos: recorta las que
se repiten por donde casan, y les saca el relieve.

  blender -b --python blender/texturas/cuarto.py -- <carpeta con los dibujos>
"""
import os
import sys

import bpy
import numpy as np

AQUI = os.path.dirname(os.path.abspath(__file__))


def leer(ruta):
    img = bpy.data.images.load(os.path.abspath(ruta))
    w, h = img.size
    pix = np.empty(w * h * 4, np.float32)
    img.pixels.foreach_get(pix)
    return pix.reshape(h, w, 4)[::-1, :, :3].copy()  # Fila 0, arriba.


def guardar(nombre, a, calidad=93, datos=False):
    h, w, _ = a.shape
    pix = np.ones((h, w, 4), np.float32)
    pix[..., :3] = np.clip(a[::-1], 0, 1)
    img = bpy.data.images.new(nombre, w, h)
    if datos:
        img.colorspace_settings.name = "Non-Color"
    img.pixels.foreach_set(pix.ravel())
    img.filepath_raw = os.path.join(AQUI, nombre)
    img.file_format = "WEBP"
    img.save(quality=calidad)
    print("HECHA", nombre, w, h)


def escalar(a, w, h):
    for eje, n in ((0, h), (1, w)):
        viejo = a.shape[eje]
        x = np.clip((np.arange(n) + 0.5) * viejo / n - 0.5, 0, viejo - 1)
        i = np.floor(x).astype(int)
        j = np.minimum(i + 1, viejo - 1)
        t = (x - i).reshape((-1, 1, 1) if eje == 0 else (1, -1, 1)).astype(np.float32)
        a = np.take(a, i, eje) * (1 - t) + np.take(a, j, eje) * t
    return a


def casar(a, eje, desde, hasta, funde=46):
    """Corta por el largo en que el dibujo se repite mejor, y funde la orilla con lo que venía después."""
    a = a if eje == 1 else a.transpose(1, 0, 2)
    n = a.shape[1]
    gris = a.mean(2)
    gris = gris - gris.mean()
    mejor = max(range(int(n * desde), int(n * hasta)), key=lambda k: np.corrcoef(gris[:, k:].ravel()[::7], gris[:, : n - k].ravel()[::7])[0, 1])
    funde = min(funde, n - mejor)
    t = np.linspace(0, 1, funde, dtype=np.float32).reshape(1, -1, 1)
    r = a[:, :mejor].copy()
    r[:, :funde] = a[:, mejor : mejor + funde] * (1 - t) + a[:, :funde] * t
    print("CASA", eje, mejor, "de", n)
    return r if eje == 1 else r.transpose(1, 0, 2)


def emborronar(g, r):
    for eje in (0, 1):
        for _ in range(r):
            g = (np.roll(g, 1, eje) + 2 * g + np.roll(g, -1, eje)) / 4
    return g


def emborronar_color(a):
    return np.stack([emborronar(a[..., k], 1) for k in range(3)], 2)


def relieve(a, fuerza, funde=1):
    alto = emborronar(a @ np.array([0.3, 0.59, 0.11], np.float32), funde)
    alto = alto - emborronar(alto, 24)
    dx = (np.roll(alto, -1, 1) - np.roll(alto, 1, 1)) * fuerza
    dy = (np.roll(alto, 1, 0) - np.roll(alto, -1, 0)) * fuerza
    n = np.stack([-dx, -dy, np.ones_like(dx)], 2)
    return n / np.linalg.norm(n, axis=2, keepdims=True) * 0.5 + 0.5


def main():
    donde = sys.argv[sys.argv.index("--") + 1]
    dibujo = lambda n: leer(os.path.join(donde, n + ".png"))
    sale = {}
    sale["seda"] = escalar(casar(casar(dibujo("seda"), 1, 0.35, 0.92), 0, 0.45, 0.92), 1024, 1024), 3.0
    seda, fuerza = sale["seda"]
    # La clara es la misma, con el bordado en oro pálido sobre marfil; y la verde, un punto más clara que el dibujo.
    fondo = np.median(seda.reshape(-1, 3), 0)
    borda = np.clip((emborronar_color(seda) @ np.array([0.6, 0.3, 0.1], np.float32) - fondo @ np.array([0.6, 0.3, 0.1])) / 0.28, 0, 1)[..., None]
    grano = 1 + (seda.mean(2, keepdims=True) - emborronar(seda.mean(2), 6)[..., None]) * 0.5
    sale["marfil"] = (np.array([0.93, 0.885, 0.79]) * (1 - borda) + np.array([0.83, 0.70, 0.46]) * borda) * grano, 2.0
    sale["seda"] = np.clip(seda, 0, 1) ** 0.82, fuerza
    sale["jin"] = escalar(casar(casar(dibujo("jin"), 1, 0.35, 0.92), 0, 0.45, 0.92), 1024, 1024), 3.0
    sale["mural"] = escalar(dibujo("mural"), 2048, 1024), 1.2
    sale["biombo"] = escalar(dibujo("laca"), 1536, 1024), 1.0
    hojas = dibujo("bandas")
    alto = hojas.shape[0] / 6
    franjas = [escalar(casar(hojas[round(k * alto) : round((k + 1) * alto)], 1, 0.3, 0.92, 10), 2048, 170) for k in range(6)]
    sale["bandas"] = escalar(np.concatenate(franjas), 2048, 1024), 1.0
    for n, (a, fuerza) in sale.items():
        guardar(f"cuarto-{n}-color.webp", a)
        guardar(f"cuarto-{n}-normal.webp", relieve(a, fuerza), 88, True)


if __name__ == "__main__":
    main()
