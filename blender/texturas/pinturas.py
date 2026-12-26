"""Dibuja las texturas propias del palacio (el resto son de Poly Haven).

Uso: python blender/texturas/pinturas.py   (necesita Pillow y numpy)

- herraje: bronce con serpientes entrelazadas en ángulos, como los forros de viga
  («gang») hallados en el palacio de Yongcheng.
- friso: laca negra con volutas de nube en bermellón y ocre, para las vigas a la vista.
- cantos: guijarros de río, para la franja donde cae el agua de los tejados.
- cinabrio: el suelo rojo del salón, como el que se halló en Xianyang.
- piso: tierra bruñida, para la terraza al aire.
- canal y cobija: las dos tejas, la que recoge el agua y la que tapa la junta.
- disco: remate de alero con volutas de nube, como los de los palacios de Qin.
- ladrillo: baldosa gris, con alguna grabada de rombos; peldano: el escalón de una pieza
  con la cara de delante grabada, como los ladrillos huecos de Xianyang; piedra: lisa.
- seda: tejido añil de rombos, para cortinas y ribetes; estera: junco trenzado.
- placa: el forro de bronce de las vigas, con su borde.
- vara, juncos y canamo: las varas pintadas, el tejadillo y las telas del palanquín.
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
    alto = np.array([0.66, 0.50, 0.28])
    hondo = np.array([0.24, 0.17, 0.10])
    patina = np.array([0.30, 0.44, 0.36])
    color = hondo + (alto - hondo) * h[..., None] ** 0.8
    # Un asomo de verdín, solo en lo hondo: el palacio está en uso y el bronce, cuidado.
    color += (patina - color) * np.clip((m - 0.52) * 3, 0, 0.45) * (1 - h[..., None])
    guardar("herraje", color * (0.85 + 0.3 * m), h, 2.2)


def friso(ancho=2048, alto=256, periodos=8):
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
    def rombo(cx, q, tono, cy=0.5, v=0.30):
        for salto in (-w, 0, w):
            d.polygon([(cx * p + salto - q * razon * p, cy * h), (cx * p + salto, (cy - v * q / 0.62) * h), (cx * p + salto + q * razon * p, cy * h), (cx * p + salto, (cy + v * q / 0.62) * h)], fill=tono)

    for k in range(-1, periodos + 1):
        if k % periodos in (3, 7):
            # Cada tres nubes, un tramo de rombos.
            for q, tono in ((0.62, ocre), (0.55, (30, 17, 14)), (0.44, rojo), (0.30, (30, 17, 14)), (0.22, ocre), (0.13, rojo)):
                rombo(k + 0.5, q, tono)
            for lado in (0.12, 0.88):
                for q, tono in ((0.20, ocre), (0.13, rojo)):
                    rombo(k + lado, q, tono)
            continue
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


def leer(nombre):
    return np.asarray(Image.open(os.path.join(AQUI, nombre)).convert("RGB")) / 255


def sin_manchas(a, radio, queda=0.15):
    """Quita las manchas grandes, que al repetirse cantan, y deja el grano."""
    alto, ancho = a.shape[:2]
    lisa = Image.fromarray((np.tile(a, (3, 3, 1)) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(radio))
    lisa = (np.asarray(lisa) / 255)[alto:2 * alto, ancho:2 * ancho]
    media = a.mean((0, 1))
    return a / lisa * (lisa * queda + media * (1 - queda)), media


def guardar_color(nombre, color, calidad=90):
    Image.fromarray((np.clip(color, 0, 1) * 255).astype(np.uint8)).save(os.path.join(AQUI, f"{nombre}-color.jpg"), quality=calidad)


def suelos():
    """La tierra bruñida, al natural y teñida de rojo."""
    limpio, media = sin_manchas(leer("suelo-color.jpg"), 34)
    grano = limpio / media
    alto, ancho = grano.shape[:2]
    suave = nube(alto, ancho, 3, 12)[..., None]
    normal = leer("suelo-normal.jpg")
    plano = np.array([0.5, 0.5, 1.0])
    guardar_color("piso", np.array([0.60, 0.50, 0.375]) * grano ** 0.75 * (0.92 + 0.16 * suave))
    luz = grano.mean(2, keepdims=True)
    rojo = np.array([0.45, 0.185, 0.13]) * luz ** 0.55 * (0.90 + 0.20 * suave)
    guardar_color("cinabrio", rojo)
    for nombre, fuerza in (("piso", 0.7), ("cinabrio", 0.35)):  # El rojo está más pulido.
        Image.fromarray(((plano + (normal - plano) * fuerza) * 255).astype(np.uint8)).save(os.path.join(AQUI, f"{nombre}-normal.jpg"), quality=90)


def grano_de_barro(alto, ancho, semilla):
    fino = np.random.default_rng(semilla).random((alto, ancho))
    fino = np.asarray(Image.fromarray((fino * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.8))) / 255 - 0.5
    return fino + (nube(alto, ancho, 9, semilla + 1) - 0.5) * 0.6


def tejas(lado=512):
    """Cuatro tejas a lo ancho y cuatro a lo largo, cada una con su tono. La V sube hacia la cumbrera."""
    for nombre, semilla in (("canal", 41), ("cobija", 43)):
        azar = np.random.default_rng(semilla)
        v, u = np.mgrid[0:lado, 0:lado] / lado
        v = 1 - v
        i, j = (u * 4).astype(int) % 4, (v * 4).astype(int) % 4
        a, b = u * 4 % 1, v * 4 % 1  # a: a lo ancho de la teja; b: 0 en su borde de abajo
        tono = (0.82 + 0.36 * azar.random((4, 4)))[j, i]
        calido = azar.random((4, 4))[j, i][..., None]
        grano = grano_de_barro(lado, lado, semilla)
        gris = np.array([0.36, 0.36, 0.355]) * (1 - calido) + np.array([0.42, 0.375, 0.32]) * calido
        # El borde de abajo de cada teja monta sobre la siguiente y le hace sombra.
        labio = np.exp(-((b - 0.05) / 0.035) ** 2)
        sombra = np.clip((b - 0.90) / 0.10, 0, 1) ** 1.5
        curva = np.sqrt(np.clip(1 - (2 * a - 1) ** 2, 0, 1))
        relieve = labio * 0.05 - sombra * 0.10 + grano * 0.02
        luz = 1 + 0.16 * labio - 0.62 * sombra + grano * 0.38
        if nombre == "canal":
            relieve = relieve - curva * 0.22
            luz *= 0.42 + 0.58 * curva ** 1.4  # La cobija le da sombra por los lados.
        color = gris * (tono * luz)[..., None]
        musgo = np.clip((nube(lado, lado, 5, semilla + 5) - 0.56) * 4, 0, 1)[..., None] * (0.5 if nombre == "canal" else 0.3)
        color += (np.array([0.27, 0.275, 0.17]) * luz[..., None] - color) * musgo
        guardar(nombre, color, relieve, 9)


def disco(lado=256):
    """Cuatro volutas dobles entre radios, con botón en el centro y un aro."""
    e = 4
    n = lado * e
    img = Image.new("L", (n, n), 70)
    d = ImageDraw.Draw(img)
    c = n / 2
    aro = lambda r, tono: d.ellipse((c - r * c, c - r * c, c + r * c, c + r * c), fill=tono)
    for r, tono in ((1.0, 225), (0.84, 60), (0.80, 170), (0.765, 60), (0.30, 180), (0.265, 60), (0.20, 235)):
        aro(r, tono)
    raya = lambda pts, g, tono=210: [d.ellipse((x - g, y - g, x + g, y + g), fill=tono) for x, y in pts]
    en = lambda r, a: (c + r * c * math.cos(a), c + r * c * math.sin(a))
    for q in range(4):
        eje = math.pi / 4 + q * math.pi / 2
        for lado_ in (-0.045, 0.045):
            raya([en(0.31 + 0.46 * k / 60, eje + lado_ / (0.31 + 0.46 * k / 60)) for k in range(61)], n * 0.008)
        medio = eje + math.pi / 4
        for s in (-1, 1):
            # Voluta que nace en el centro del cuarto y se enrosca hacia fuera.
            ox, oy = en(0.56, medio + s * 0.36)
            pts = [(ox + (0.025 + 0.135 * t) * c * math.cos(medio + s * (2.2 - t * 7.4)), oy + (0.025 + 0.135 * t) * c * math.sin(medio + s * (2.2 - t * 7.4))) for t in (k / 90 for k in range(91))]
            raya(pts, n * 0.0095)
    h = np.asarray(img.resize((lado, lado), Image.LANCZOS).filter(ImageFilter.GaussianBlur(0.9))) / 255
    grano = grano_de_barro(lado, lado, 51)
    color = np.array([0.40, 0.385, 0.36]) * ((0.42 + 0.80 * h) * (1 + 0.35 * grano))[..., None]
    guardar("disco", color, h, 3.2)


def rombos(d, x0, y0, x1, y1, nx, ny, g, tono):
    """Rombos encajados unos en otros, grabados en línea."""
    a, b = (x1 - x0) / nx, (y1 - y0) / ny
    for j in range(ny):
        for i in range(nx):
            cx, cy = x0 + (i + 0.5) * a, y0 + (j + 0.5) * b
            for q in (0.48, 0.30, 0.12):
                d.line([(cx - a * q, cy), (cx, cy - b * q), (cx + a * q, cy), (cx, cy + b * q), (cx - a * q, cy), (cx, cy - b * q)], fill=tono, width=g, joint="curve")


def ladrillo(lado=1024, celdas=4):
    azar = np.random.default_rng(61)
    c = lado / celdas
    img = Image.new("L", (lado, lado), 0)
    d = ImageDraw.Draw(img)
    grabados = {(0, 1), (2, 0), (3, 2), (1, 3)}
    for i, j in grabados:
        m = c * 0.10
        rombos(d, i * c + m, j * c + m, (i + 1) * c - m, (j + 1) * c - m, 3, 3, 3, 255)
        d.rectangle((i * c + m * .7, j * c + m * .7, (i + 1) * c - m * .7, (j + 1) * c - m * .7), outline=255, width=3)
    grabado = np.asarray(img.filter(ImageFilter.GaussianBlur(1.4))) / 255
    # Las pisadas lo han ido borrando.
    grabado = grabado * np.clip((nube(lado, lado, 5, 62) - 0.36) * 4, 0.15, 1)
    y, x = np.mgrid[0:lado, 0:lado] / c
    tiembla = (nube(lado, lado, 14, 63) - 0.5) * 0.025
    a, b = x % 1, y % 1
    borde = np.minimum(np.minimum(a, 1 - a), np.minimum(b, 1 - b)) + tiembla
    pieza = np.clip((borde - 0.012) / 0.020, 0, 1)
    i, j = (x.astype(int) % celdas), (y.astype(int) % celdas)
    tono = (0.86 + 0.26 * azar.random((celdas, celdas)))[j, i]
    calido = azar.random((celdas, celdas))[j, i][..., None]
    grano = grano_de_barro(lado, lado, 64)
    gris = np.array([0.44, 0.435, 0.42]) * (1 - calido) + np.array([0.49, 0.45, 0.385]) * calido
    gasto = nube(lado, lado, 4, 66)
    color = gris * (tono * (1 + grano * 0.30) * (0.88 + 0.24 * gasto) * (1 - 0.30 * grabado))[..., None]
    junta = np.array([0.25, 0.215, 0.165])
    guardar("ladrillo", junta + (color - junta) * pieza[..., None], pieza * 0.5 - grabado * 0.22 + grano * 0.05, 3.0)


def peldano(ancho=1024, alto=512):
    """Abajo (V de 0 a 0,64) la huella, lisa y gastada; arriba, la cara de delante, con rombos."""
    corte = round(alto * 0.36)
    img = Image.new("L", (ancho, alto), 0)
    d = ImageDraw.Draw(img)
    d.rectangle((-9, 14, ancho + 9, corte - 16), outline=255, width=4)
    rombos(d, 0, 22, ancho, corte - 24, 10, 1, 4, 255)
    grabado = np.asarray(img.filter(ImageFilter.GaussianBlur(1.2))) / 255
    grano = grano_de_barro(alto, ancho, 71)
    gasto = nube(alto, ancho, 3, 73)
    color = np.array([0.50, 0.475, 0.43]) * ((1 + grano * 0.26) * (0.88 + 0.24 * gasto) * (1 - 0.38 * grabado))[..., None]
    guardar("peldano", color, grano * 0.06 - grabado * 0.30, 3.0)


def piedra(lado=512):
    grano = grano_de_barro(lado, lado, 81)
    azar = np.random.default_rng(83)
    # Marcas de cincel, cortas y en la misma dirección.
    img = Image.new("L", (lado, lado), 128)
    d = ImageDraw.Draw(img)
    for x, y, l, t in zip(azar.random(900) * lado, azar.random(900) * lado, 8 + azar.random(900) * 16, azar.integers(96, 160, 900)):
        for sx in (-lado, 0, lado):
            for sy in (-lado, 0, lado):
                d.line((x + sx, y + sy, x + sx + l * 0.35, y + sy + l), fill=int(t), width=2)
    cincel = np.asarray(img.filter(ImageFilter.GaussianBlur(1.1))) / 255 - 0.5
    m = nube(lado, lado, 3, 85)
    calido = nube(lado, lado, 4, 86)[..., None]
    base = np.array([0.53, 0.52, 0.49]) * (1 - calido) + np.array([0.58, 0.52, 0.43]) * calido
    guardar("piedra", base * (0.82 + 0.34 * m + grano * 0.34 + cincel * 0.30)[..., None], grano * 0.10 + cincel * 0.30, 3.0)


def placa(lado=512):
    """Forro de viga: serpientes enlazadas, a dos mitades iguales, dentro de un borde liso.

    El dibujo ocupa tres cuartos del ancho; el último es para los dientes, lisos.
    """
    e = 3
    n = lado * e
    ancho = round(n * 0.75)
    medio = Image.new("L", (ancho // 2, n), 0)
    d = ImageDraw.Draw(medio)
    a, b = ancho / 2, n
    q = lambda pts: [(x * a, y * b) for x, y in pts]
    cuerpos = [
        [(1.0, .16), (.24, .16), (.24, .44), (.76, .44), (.76, .29), (.48, .29)],
        [(1.0, .56), (.50, .56), (.50, .70), (.78, .70), (.78, .84), (.24, .84), (.24, .56)],
        [(1.0, .30), (.92, .30), (.92, .84), (1.0, .84)],
    ]
    for cuerpo in cuerpos:
        pts = q(cuerpo)
        for grueso, tono in ((0.082, 30), (0.064, 235), (0.018, 130)):
            d.line(pts, fill=tono, width=round(n * grueso), joint="curve")
            for x, y in (pts[0], pts[-1]):
                g = n * grueso / 2
                d.ellipse((x - g, y - g, x + g, y + g), fill=tono)
        x, y = pts[-1]
        for g, tono in ((0.050, 245), (0.022, 60)):
            d.ellipse((x - n * g, y - n * g, x + n * g, y + n * g), fill=tono)
    img = Image.new("L", (n, n), 205)
    img.paste(medio, (0, 0))
    img.paste(medio.transpose(Image.FLIP_LEFT_RIGHT), (ancho - ancho // 2, 0))
    d = ImageDraw.Draw(img)
    g = round(n * 0.062)
    d.rectangle((0, 0, ancho, n - 1), outline=215, width=g)
    d.rectangle((g, g, ancho - g, n - 1 - g), outline=40, width=round(n * 0.010))
    h = np.asarray(img.resize((lado, lado), Image.LANCZOS).filter(ImageFilter.GaussianBlur(1.0))) / 255
    m = nube(lado, lado, 4, 91)[..., None]
    alto, hondo = np.array([0.68, 0.52, 0.29]), np.array([0.17, 0.125, 0.08])
    color = hondo + (alto - hondo) * h[..., None] ** 0.9
    color += (np.array([0.27, 0.38, 0.31]) - color) * np.clip((m - 0.5) * 2.5, 0, 0.4) * (1 - h[..., None])
    guardar("placa", color * (0.85 + 0.3 * m), h, 2.4)


def seda(lado=1024, veces=3):
    """Rombos concéntricos enlazados, como los de las sedas de Chu: añil sobre añil, que de lejos no
    se vuelva gris, con un punto de oro en cada centro."""
    y, x = np.mgrid[0:lado, 0:lado] / lado * veces
    # Dos juegos de rombos, uno en los huecos del otro.
    def rombo(dx, dy):
        return np.abs((x + dx) % 1 - 0.5) + np.abs(((y + dy) * 0.5) % 1 - 0.5) * 1.0
    a, b = rombo(0, 0), rombo(0.5, 1)
    d = np.minimum(a, b)
    linea = lambda r, g: np.clip(1.5 - np.abs(d - r) / g, 0, 1)
    fondo, claro, oro = np.array([0.05, 0.155, 0.27]), np.array([0.13, 0.30, 0.44]), np.array([0.78, 0.55, 0.22])
    color = np.ones((lado, lado, 3)) * fondo
    dibujo = np.zeros((lado, lado))
    for r, g, tono in ((0.44, 0.020, claro), (0.33, 0.014, claro), (0.22, 0.030, claro), (0.12, 0.016, claro)):
        m = linea(r, g)
        color += (tono - color) * m[..., None]
        dibujo = np.maximum(dibujo, m)
    centro = np.clip((0.055 - d) / 0.01, 0, 1)
    color += (oro - color) * centro[..., None]
    azar = np.random.default_rng(12)
    hilo = azar.normal(1, 0.05, (lado, 1)) * azar.normal(1, 0.06, (1, lado))
    color *= hilo[..., None] * (0.90 + 0.2 * nube(lado, lado, 3, 41)[..., None])
    guardar("seda", color, dibujo * 0.3 + (hilo - 1), 1.2)


def estera(lado=512, tiras=16):
    """Juncos planos cruzados, dos por encima y dos por debajo."""
    y, x = np.mgrid[0:lado, 0:lado] / lado * tiras
    i, j = np.floor(x).astype(int), np.floor(y).astype(int)
    encima = ((i + j) % 4) < 2
    fx, fy = np.abs(x % 1 - 0.5) * 2, np.abs(y % 1 - 0.5) * 2
    corte = np.where(encima, fy, fx)
    h = np.sqrt(np.clip(1 - corte ** 2 * 0.96, 0, 1)) * 0.8 + np.where(encima, 0.2, 0.0)
    azar = np.random.default_rng(8)
    tono = np.where(encima, azar.uniform(0.84, 1.10, tiras)[j % tiras], azar.uniform(0.80, 1.06, tiras)[i % tiras])
    veta = np.where(encima, azar.normal(1, 0.05, lado)[:, None], azar.normal(1, 0.05, lado)[None, :])
    color = np.array([0.66, 0.53, 0.33]) * (tono * veta * (0.42 + 0.60 * h))[..., None]
    guardar("estera", color, h, 2.2)


def vara(ancho=1024, alto=256):
    """Laca negra con una greca de nubes en rojo oscuro; `ancho` va a lo largo de la vara y `alto` le da la vuelta."""
    k = 3
    capa = Image.new("L", (ancho * k * 3, alto * k * 3), 0)
    d = ImageDraw.Draw(capa)
    def trazo(puntos, g):
        d.line(puntos, fill=255, width=round(g * k), joint="curve")
        for x, y in (puntos[0], puntos[-1]):
            d.ellipse([x - g * k / 2, y - g * k / 2, x + g * k / 2, y + g * k / 2], fill=255)
    def voluta(cx, cy, r, giro, mano, vueltas=1.35):
        pts = []
        for i in range(60):
            t = i / 59
            a = giro + mano * t * vueltas * 2 * math.pi
            q = r * (1 - 0.82 * t)
            pts.append((cx + q * math.cos(a), cy + q * math.sin(a)))
        trazo(pts, 5)
        return pts[0]
    paso = ancho * k / 4
    for col in range(12):
        for fila in range(3):
            for lado in (0, 1):
                s = 1 if (col + lado) % 2 else -1
                x, y = (col + 0.5 + lado * 0.5) * paso, (fila + 0.25 + lado * 0.5) * alto * k
                a = voluta(x - 30 * k, y, 34 * k, -s * math.pi / 2, s)
                b = voluta(x + 38 * k, y + s * 8 * k, 24 * k, s * math.pi / 2, s)
                trazo([(a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * (3 * t * t - 2 * t ** 3)) for t in np.linspace(0, 1, 30)], 5)
                trazo([(x + 38 * k + q * k, y + s * (32 - 18 * math.sin(q / 60 * math.pi)) * k) for q in np.linspace(0, 60, 30)], 3.5)
    m = np.asarray(capa.crop((ancho * k, alto * k, ancho * k * 2, alto * k * 2)).resize((ancho, alto), Image.LANCZOS)) / 255
    # Años de manos y de hombros: la pintura está comida a trozos.
    gasto = np.clip((nube(alto, ancho, 8, 51) - 0.36) * 7, 0.25, 1)
    m = m * gasto
    laca = np.array([0.055, 0.040, 0.036]) * (0.75 + 0.5 * nube(alto, ancho, 4, 52))[..., None]
    color = laca + (np.array([0.46, 0.10, 0.06]) - laca) * m[..., None]
    guardar("vara", color, m * 0.25 + nube(alto, ancho, 16, 53) * 0.12, 1.5)


def juncos(lado=512, filas=8, canas=64):
    """El tejadillo: haces de junco oscuro, en hiladas que se montan, cosidas con cordel."""
    y, x = np.mgrid[0:lado, 0:lado] / lado
    azar = np.random.default_rng(61)
    f = y * filas
    fila = np.floor(f).astype(int) % filas
    corre = azar.random(filas)[fila] + 0.002 * np.sin(2 * math.pi * (3 * y + x))
    c = (x + corre) % 1 * canas
    i = np.floor(c).astype(int) % canas
    dentro = f % 1
    redondo = np.sqrt(np.clip(1 - ((c % 1 - 0.5) * 2) ** 2 * 0.95, 0, 1))
    # Cada caña acaba a su altura, y la hilada de encima da sombra a la de debajo.
    punta = 0.90 + 0.10 * azar.random((filas, canas))[fila, i]
    tono = azar.uniform(0.80, 1.16, (filas, canas))[fila, i]
    veta = 1 + 0.16 * (nube(lado, lado, 32, 62) - 0.5)
    h = redondo * 0.5 + dentro * 0.9
    corte = dentro > punta
    h = np.where(corte, redondo * 0.3 - 0.1, h)
    sombra = np.clip(dentro / 0.16, 0, 1) * 0.55 + 0.45
    color = np.array([0.31, 0.24, 0.165]) * (tono * veta * (0.45 + 0.65 * redondo) * sombra * np.where(corte, 0.45, 1))[..., None]
    cordel = np.clip(1 - np.abs(dentro - 0.52) / 0.045, 0, 1) * (0.55 + 0.45 * np.sin(c * math.pi) ** 2)
    color += (np.array([0.40, 0.31, 0.20]) - color) * (np.clip(cordel * 1.5, 0, 1) * 0.8)[..., None]
    guardar("juncos", color, h + cordel * 0.35, 1.6)


def canamo(lado=512, hilos=64):
    """Cáñamo basto, casi blanco: cada tela del palanquín lo tiñe de su color."""
    y, x = np.mgrid[0:lado, 0:lado] / lado * hilos
    azar = np.random.default_rng(71)
    i, j = np.floor(x).astype(int), np.floor(y).astype(int)
    encima = (i + j) % 2 == 0
    grueso = azar.uniform(0.75, 1.0, (2, hilos))
    fx, fy = np.abs(x % 1 - 0.5) * 2 / grueso[0][i], np.abs(y % 1 - 0.5) * 2 / grueso[1][j]
    h = np.sqrt(np.clip(1 - np.where(encima, fy, fx) ** 2, 0, 1)) * 0.75 + 0.25 * np.sqrt(np.clip(1 - np.where(encima, fx, fy) ** 2 * 0.5, 0, 1))
    tono = np.where(encima, azar.normal(1, 0.03, hilos)[j], azar.normal(1, 0.03, hilos)[i])
    color = np.array([0.90, 0.87, 0.82]) * (tono * (0.62 + 0.40 * h) * (0.96 + 0.08 * nube(lado, lado, 4, 72)))[..., None]
    guardar("canamo", color, h, 1.4)


if __name__ == "__main__":
    for pinta in (herraje, friso, cantos, suelos, tejas, disco, ladrillo, peldano, piedra, placa, seda, estera, vara, juncos, canamo):
        pinta()
