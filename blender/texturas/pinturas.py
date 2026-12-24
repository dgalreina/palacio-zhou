"""Dibuja las texturas propias del palacio (el resto son de Poly Haven).

Uso: python blender/texturas/pinturas.py   (necesita Pillow y numpy)

- herraje: bronce con serpientes entrelazadas en ángulos, como los forros de viga
  («gang») hallados en el palacio de Yongcheng.
- friso: laca negra con volutas de nube en bermellón y ocre, para las vigas a la vista.
- cantos: guijarros de río, para la franja donde cae el agua de los tejados.
- cinabrio: el suelo rojo del salón, como el que se halló en Xianyang.
"""
import math
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

AQUI = os.path.dirname(os.path.abspath(__file__))


def guardar(nombre, color, relieve, fuerza):
    Image.fromarray((np.clip(color, 0, 1) * 255).astype(np.uint8)).save(os.path.join(AQUI, f"{nombre}-color.jpg"), quality=92)
    dx = (np.roll(relieve, -1, 1) - np.roll(relieve, 1, 1)) * fuerza
    dy = (np.roll(relieve, -1, 0) - np.roll(relieve, 1, 0)) * fuerza
    n = np.stack([-dx, dy, np.ones_like(dx)], 2)
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    Image.fromarray(((n * 0.5 + 0.5) * 255).astype(np.uint8)).save(os.path.join(AQUI, f"{nombre}-normal.jpg"), quality=92)


def nube(alto, ancho, celdas, semilla):
    """Ruido suave que se repite sin costura."""
    azar = np.random.default_rng(semilla)
    total = np.zeros((alto, ancho))
    for k in range(4):
        n = celdas * 2**k
        g = np.tile(azar.random((n, n)), (3, 3))
        img = Image.fromarray((g * 255).astype(np.uint8)).resize((ancho * 3, alto * 3), Image.BICUBIC)
        total += np.asarray(img)[alto:2 * alto, ancho:2 * ancho] / 255 * 0.5**k
    return total / 1.875


def herraje(lado=512, celdas=6):
    e = 2
    img = Image.new("L", (lado * e, lado * e), 0)
    d = ImageDraw.Draw(img)
    azar = np.random.default_rng(7)
    c = lado * e / celdas
    # Cuerpo de serpiente en ángulos: un gancho que se enrosca y enlaza con el vecino.
    ganchos = [
        [(0, .5), (.18, .5), (.18, .16), (.84, .16), (.84, .82), (.42, .82), (.42, .46), (.62, .46)],
        [(.5, 0), (.5, .2), (.84, .2), (.84, .84), (.18, .84), (.18, .44), (.54, .44), (.54, .62)],
    ]
    for j in range(celdas):
        for i in range(celdas):
            g = ganchos[(i + j) % 2]
            if azar.random() < 0.5:
                g = [(1 - x, y) for x, y in g]
            if azar.random() < 0.5:
                g = [(x, 1 - y) for x, y in g]
            pts = [((i + x) * c, (j + y) * c) for x, y in g]
            for grueso, tono in ((0.17, 235), (0.05, 120)):
                d.line(pts, fill=tono, width=int(c * grueso), joint="curve")
            x, y = pts[-1]
            r = c * 0.10
            d.ellipse((x - r, y - r, x + r, y + r), fill=255)
            d.ellipse((x - r * .4, y - r * .4, x + r * .4, y + r * .4), fill=70)
    h = np.asarray(img.resize((lado, lado), Image.LANCZOS).filter(ImageFilter.GaussianBlur(1.1))) / 255
    m = nube(lado, lado, 4, 3)[..., None]
    alto = np.array([0.80, 0.60, 0.30])
    hondo = np.array([0.24, 0.17, 0.10])
    patina = np.array([0.30, 0.44, 0.36])
    color = hondo + (alto - hondo) * h[..., None] ** 0.8
    # Un asomo de verdín, solo en lo hondo: el palacio está en uso y el bronce, cuidado.
    color += (patina - color) * np.clip((m - 0.52) * 3, 0, 0.45) * (1 - h[..., None])
    guardar("herraje", color * (0.85 + 0.3 * m), h, 2.2)


def friso(ancho=1024, alto=256, periodos=4):
    e = 3
    w, h = ancho * e, alto * e
    img = Image.new("RGB", (w, h), (30, 17, 14))
    d = ImageDraw.Draw(img)
    rojo, ocre = (176, 42, 24), (206, 152, 72)
    for y0, y1, tono in ((0, .085, rojo), (.105, .13, ocre), (.87, .895, ocre), (.915, 1, rojo)):
        d.rectangle((0, y0 * h, w, y1 * h), fill=tono)
    p = w / periodos

    def trazo(f, tono, g0, g1, n=160):
        for k in range(n + 1):
            t = k / n
            x, y = f(t)
            r = (g0 + (g1 - g0) * t) * h
            for salto in (-w, 0, w):
                d.ellipse((x * p + salto - r, y * h - r, x * p + salto + r, y * h + r), fill=tono)

    razon = h / p
    for k in range(-1, periodos + 1):
        for s in (1, -1):
            cx, cy = k + (0.25 if s > 0 else 0.75), 0.5 + 0.045 * s

            def voluta(t, desfase=0.0):
                """Se abre desde el ojo y se tiende hacia la voluta vecina."""
                a = -math.pi * 0.5 * s + t * math.pi * 2.6
                r = 0.035 + 0.215 * t + desfase
                return cx + s * r * math.cos(a) * razon, cy + r * math.sin(a) * s

            trazo(voluta, rojo, 0.026, 0.040)
            trazo(lambda t: voluta(t, 0.0), ocre, 0.006, 0.010)
            fin = voluta(1)

            def cola(t):
                x = fin[0] + s * (0.02 + 0.30 * t)
                return x, fin[1] + (0.5 - 0.27 * s - fin[1]) * math.sin(t * math.pi / 2)

            trazo(cola, rojo, 0.040, 0.006, 90)
        # Entre voluta y voluta, triángulos: montañas arriba y abajo.
        for x, y, g in ((k + 0.5, 0.86, -1), (k, 0.14, 1)):
            for q, tono in ((0.17, ocre), (0.125, (30, 17, 14)), (0.085, rojo)):
                d.polygon([((x - q * razon * .8) * p, y * h), ((x + q * razon * .8) * p, y * h), (x * p, (y + g * q) * h)], fill=tono)
    img = img.resize((ancho, alto), Image.LANCZOS)
    a = np.asarray(img) / 255
    m = nube(alto, ancho, 5, 9)[..., None]
    a = a * (0.80 + 0.34 * m)
    guardar("friso", a, a.mean(2), 0.8)


def cantos(lado=768, celdas=17):
    azar = np.random.default_rng(3)
    centros = (np.stack(np.meshgrid(np.arange(celdas), np.arange(celdas)), 2) + 0.5 + (azar.random((celdas, celdas, 2)) - 0.5) * 0.62) / celdas
    giro, largo, tono = azar.random((celdas, celdas)) * math.pi, 1 + azar.random((celdas, celdas)) * 0.5, azar.random((celdas, celdas))
    calido = azar.random((celdas, celdas))
    y, x = np.mgrid[0:lado, 0:lado] / lado
    ix, iy = (x * celdas).astype(int), (y * celdas).astype(int)
    cerca, segundo, quien = np.full((lado, lado), 9.0), np.full((lado, lado), 9.0), np.zeros((lado, lado, 2), int)
    for dj in range(-2, 3):
        for di in range(-2, 3):
            i, j = ix + di, iy + dj
            a, b = i % celdas, j % celdas
            dx, dy = x - centros[b, a, 0] - (i - a) / celdas, y - centros[b, a, 1] - (j - b) / celdas
            c, s, l = np.cos(giro[b, a]), np.sin(giro[b, a]), largo[b, a]
            d = np.hypot((dx * c + dy * s) / l, (dy * c - dx * s) * l) * celdas
            gana = d < cerca
            segundo = np.where(gana, cerca, np.minimum(segundo, d))
            quien[gana] = np.stack([b, a], 2)[gana]
            cerca = np.where(gana, d, cerca)
    canto = np.clip((segundo - cerca - 0.07) / 0.4, 0, 1)
    relieve = np.sqrt(1 - (1 - canto) ** 2)
    t, k = tono[quien[..., 0], quien[..., 1]], calido[quien[..., 0], quien[..., 1]]
    piedra = (0.30 + 0.34 * t)[..., None] * (np.array([0.95, 1.0, 1.02]) * (1 - k[..., None]) + np.array([1.14, 1.0, 0.82]) * k[..., None])
    grano = nube(lado, lado, 24, 5)[..., None]
    tierra = np.array([0.24, 0.19, 0.13])
    color = tierra + (piedra * (0.82 + 0.36 * grano) - tierra) * np.clip(relieve * 1.5, 0, 1)[..., None]
    guardar("cantos", color, relieve, 7)


def cinabrio():
    """El suelo de tierra bruñida, teñido de rojo y gastado."""
    suelo = np.asarray(Image.open(os.path.join(AQUI, "suelo-color.jpg")).convert("RGB")) / 255
    luz = suelo.mean(2, keepdims=True) / suelo.mean()
    alto, ancho = luz.shape[:2]
    gasto = np.clip((nube(alto, ancho, 4, 11) - 0.52) * 2.6, 0, 1)[..., None] * 0.35
    rojo = np.array([0.50, 0.235, 0.17]) * luz ** 0.8 * (0.84 + 0.32 * nube(alto, ancho, 7, 12)[..., None])
    Image.fromarray((np.clip(rojo * (1 - gasto) + suelo * 0.8 * gasto, 0, 1) * 255).astype(np.uint8)).save(os.path.join(AQUI, "cinabrio-color.jpg"), quality=90)
    Image.open(os.path.join(AQUI, "suelo-normal.jpg")).save(os.path.join(AQUI, "cinabrio-normal.jpg"), quality=92)


if __name__ == "__main__":
    herraje()
    friso()
    cantos()
    cinabrio()
