"""Dibuja las hojas y las cortezas de los árboles.

Uso: python blender/texturas/hojas.py   (necesita Pillow y numpy)

- public/modelos/hojas.webp: una sola lámina, con transparencia, de 2048 de lado:
  arriba, dos ramillas de sófora (cada hoja son hojuelas en pares, como una pluma);
  abajo, dos tramos de sauce colgando (el primero casa consigo mismo por arriba y por abajo,
  el segundo es la punta) y dos ramillas de ciprés oriental, planas y en abanico.
- public/modelos/mies.webp: dos franjas que casan consigo mismas por los lados: arriba, mijo maduro; abajo, hierba alta.
- corteza: de grietas hondas, para la sófora y el sauce; fibra: en tiras, para el ciprés.
"""
import math
import os

import numpy as np
from PIL import Image, ImageDraw

from pinturas import AQUI, guardar, nube

E = 3  # Se dibuja más grande y se reduce: así los bordes salen finos.
LADO = 1024


class Lamina:
    """Una casilla de la lámina, en medidas de 0 a 1 y con el pie abajo."""

    def __init__(self, ancho, alto, vuelta=False, ronda=False):
        """Con `vuelta`, lo que sale por arriba entra por abajo; con `ronda`, lo mismo por los lados."""
        self.ancho, self.alto, self.vuelta, self.ronda = ancho, alto, vuelta, ronda
        self.img = Image.new("RGBA", (ancho * E, alto * E), (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.img)

    def poligono(self, puntos, tono):
        rgb = tuple(int(255 * min(1, max(0, c))) for c in tono) + (255,)
        for salto in ((-1, 0, 1) if self.vuelta else (0,)):
            for gira in ((-1, 0, 1) if self.ronda else (0,)):
                self.d.polygon([((x + gira) * self.ancho * E, (1 - y + salto) * self.alto * E) for x, y in puntos], fill=rgb)

    def sombra(self, fuerza=0.72):
        """Lo ya pintado queda detrás: más oscuro."""
        r, g, b, a = self.img.split()
        self.img = Image.merge("RGBA", [c.point(lambda v: int(v * fuerza)) for c in (r, g, b)] + [a])
        self.d = ImageDraw.Draw(self.img)

    def acabar(self):
        """Reduce y extiende el color por lo transparente, para que de lejos no salga un filo oscuro."""
        a = np.asarray(self.img, np.float32) / 255
        color, alfa = a[..., :3] * a[..., 3:], a[..., 3]
        chico = lambda c: np.asarray(Image.fromarray(c).resize((self.ancho, self.alto), Image.BOX))
        alfa = chico(alfa)
        color = np.stack([chico(color[..., i]) for i in range(3)], 2)
        lleno, peso = color.copy(), alfa.copy()
        for paso in (4, 16, 64, 512):
            # Encoger y volver a agrandar emborrona, que es lo que hace falta.
            borroso = lambda c: np.asarray(Image.fromarray(c).resize((self.ancho // paso, self.alto // paso), Image.BOX).resize((self.ancho, self.alto), Image.BILINEAR))
            m = borroso(alfa)
            c = np.stack([borroso(color[..., i]) for i in range(3)], 2)
            falta = peso < 1e-3
            lleno[falta], peso[falta] = c[falta], m[falta]
        return np.dstack([lleno / np.maximum(peso, 1e-4)[..., None], alfa])


def hoja(lam, x, y, giro, largo, ancho, tono, azar, punta=1.0, ver=1.0):
    """Hoja con su nervio y una mitad más clara que la otra. `ver` la estrecha, como si estuviera de lado."""
    prop = lam.ancho / lam.alto
    c, s = math.cos(giro), math.sin(giro)
    pon = lambda a, b: (x + a * c - b * s, y + (a * s + b * c) * prop)
    curva = azar.normal(0, 0.10) * largo
    ts = np.linspace(0, 1, 11)
    medio = [largo * t for t in ts]
    comba = [curva * math.sin(math.pi * t) for t in ts]
    borde = [ancho * ver * (math.sin(math.pi * t ** (0.75 * punta)) ** 0.85 if 0 < t < 1 else 0) for t in ts]
    brillo = azar.uniform(0.84, 1.14)
    for lado, luz in ((1, 1.10), (-1, 0.86)):
        lam.poligono([pon(a, b) for a, b in zip(medio, comba)] + [pon(a, b + lado * w) for a, b, w in reversed(list(zip(medio, comba, borde)))],
                     np.array(tono) * brillo * luz)
    fino = largo * 0.012
    lam.poligono([pon(a, b + fino) for a, b in zip(medio, comba)] + [pon(a, b - fino) for a, b in reversed(list(zip(medio, comba)))],
                 np.array(tono) * brillo * np.array([1.35, 1.28, 1.2]))


def rama(lam, puntos, grueso, fino, tono):
    p = np.array(puntos, float)
    prop = lam.ancho / lam.alto
    d = np.gradient(p, axis=0) * [1, 1 / prop]
    n = np.stack([-d[:, 1], d[:, 0]], 1) / np.maximum(np.linalg.norm(d, axis=1), 1e-9)[:, None] * [1, prop]
    w = np.linspace(grueso, fino, len(p))[:, None]
    lam.poligono(list(map(tuple, p + n * w)) + list(map(tuple, (p - n * w)[::-1])), tono)
    lam.poligono(list(map(tuple, p + n * w)) + list(map(tuple, (p + n * w * 0.2)[::-1])), np.array(tono) * 1.4)


def curva(x, y, giro, largo, dobla, pasos=14):
    puntos = [(x, y)]
    for _ in range(pasos):
        x, y = x + math.cos(giro) * largo / pasos, y + math.sin(giro) * largo / pasos
        giro += dobla / pasos
        puntos.append((x, y))
    return puntos


def sofora(semilla):
    """Ramilla de la que salen hojas compuestas, de 9 a 15 hojuelas ovaladas."""
    azar = np.random.default_rng(semilla)
    lam = Lamina(LADO, LADO)
    verdes = [(0.31, 0.38, 0.13), (0.36, 0.42, 0.14), (0.43, 0.45, 0.15), (0.56, 0.50, 0.15), (0.68, 0.54, 0.16)]
    pesos = [0.30, 0.34, 0.22, 0.10, 0.04]
    for capa in range(3):
        tallos = [curva(0.5, 0.0, math.pi / 2 + azar.normal(0, 0.10), 0.62, azar.normal(0, 0.5))]
        for k in range(3):
            i = int(azar.integers(3, 11))
            tallos.append(curva(*tallos[0][i], math.pi / 2 + azar.choice([-1, 1]) * azar.uniform(0.5, 1.0), 0.34, azar.normal(0, 0.6)))
        for t in tallos:
            rama(lam, t, 0.0055, 0.002, (0.25, 0.22, 0.12))
        for t in tallos:
            for i in range(2, len(t), 2 if capa else 3):
                rumbo = math.atan2(t[i][1] - t[i - 1][1], t[i][0] - t[i - 1][0])
                for lado in (-1, 1) if i < len(t) - 1 else (0,):
                    giro = rumbo + lado * azar.uniform(0.7, 1.25)
                    raquis = curva(*t[i], giro, azar.uniform(0.17, 0.26), azar.normal(-0.25 * lado, 0.35), 8)
                    if not all(0.03 < x < 0.97 and 0.0 <= y < 0.97 for x, y in raquis):
                        continue
                    tono = np.array(verdes[azar.choice(5, p=pesos)]) * azar.uniform(0.9, 1.1)
                    rama(lam, raquis, 0.0022, 0.0012, tono * 1.25)
                    ver = azar.uniform(0.6, 1)
                    for j in range(1, 9):
                        va = math.atan2(raquis[j][1] - raquis[j - 1][1], raquis[j][0] - raquis[j - 1][0])
                        for m in (-1, 1) if j < 8 else (0,):
                            largo = azar.uniform(0.046, 0.058) * (0.75 + 0.35 * math.sin(math.pi * (j + 1) / 10))
                            hoja(lam, *raquis[j], va + m * azar.uniform(0.95, 1.25), largo, largo * 0.23, tono * azar.uniform(0.88, 1.12), azar, 1.0, ver)
        if capa < 2:
            lam.sombra(0.78)
    return lam.acabar()


def sauce(semilla, punta):
    """Varilla colgante: hojas largas y estrechas que miran hacia abajo."""
    azar = np.random.default_rng(semilla)
    lam = Lamina(LADO // 2, LADO, vuelta=not punta)
    verdes = [(0.35, 0.40, 0.15), (0.43, 0.46, 0.18), (0.54, 0.51, 0.20), (0.66, 0.57, 0.22)]
    for capa in range(3):
        for cual in range(2 if capa else 1):
            medio = 0.5 + (azar.uniform(-0.12, 0.12) if capa < 2 else (cual - 0.5) * 0.26)
            hasta = azar.uniform(0.06, 0.45) if punta else 0
            fase = azar.uniform(0, 6)
            eje = lambda y: medio + 0.035 * math.sin(2 * math.pi * y + fase) * (1 if not punta else y ** 0.3)
            ys = np.linspace(1, hasta, 40)
            rama(lam, [(eje(y), y) for y in ys], 0.007, 0.007 if not punta else 0.002, (0.40, 0.33, 0.12))
            for y in np.arange(hasta, 1, 0.034):
                y += azar.uniform(-0.006, 0.006)
                lado = azar.choice([-1, 1])
                largo = azar.uniform(0.24, 0.36) * (1 if not punta else 0.6 + 0.4 * min(1, (y - hasta) * 3))
                giro = -math.pi / 2 + lado * azar.uniform(0.15, 0.62)
                if punta and y - largo * 0.5 < 0.01:
                    continue
                tono = np.array(verdes[azar.choice(4, p=[0.34, 0.40, 0.19, 0.07])])
                hoja(lam, eje(min(max(y, 0), 1)), y, giro, largo, 0.013, tono, azar, 0.85, azar.uniform(0.65, 1))
        if capa < 2:
            lam.sombra(0.70)
    return lam.acabar()


def cipres(semilla):
    """Ramillas de escamas: cada una se parte en el mismo plano, como un abanico con huecos."""
    azar = np.random.default_rng(semilla)
    lam = Lamina(LADO // 2, LADO)

    def brote(x, y, giro, largo, nivel, tono):
        t = curva(x, y, giro, largo, azar.normal(0, 0.3) + (math.pi / 2 - giro) * 0.4, max(4, int(largo / (0.05, 0.036, 0.026)[nivel])))
        if nivel < 2:
            for i in range(1, len(t) - 1):
                queda = 1 - i / len(t)
                sub = (0.20 * queda + 0.07, 0.062 * queda + 0.030)[nivel] * azar.uniform(0.7, 1.2)
                rumbo = math.atan2(t[i][1] - t[i - 1][1], t[i][0] - t[i - 1][0])
                brote(*t[i], rumbo + (-1) ** i * azar.uniform(0.45, 0.85), sub, nivel + 1, tono * azar.uniform(0.88, 1.12))
        grueso = (0.009, 0.011, 0.0125)[nivel]
        rama(lam, t, grueso, grueso * 0.6, tono * (0.85 + 0.12 * nivel))

    verdes = [(0.225, 0.27, 0.12), (0.265, 0.305, 0.125), (0.335, 0.34, 0.135)]
    for capa in range(3):
        # Una rama principal de la que salen abanicos sueltos, unos más largos que otros.
        eje = curva(0.5, 0, math.pi / 2, 0.55, azar.normal(0, 0.3), 10)
        rama(lam, eje, 0.010, 0.006, (0.25, 0.19, 0.10))
        for k in range(1, 11):
            lado = (-1) ** k if k < 10 else 0
            brote(*eje[k], math.pi / 2 + lado * azar.uniform(0.25, 0.8), azar.uniform(0.24, 0.40), 0, np.array(verdes[azar.integers(3)]))
        if capa < 2:
            lam.sombra(0.76)
    return lam.acabar()


def mies():
    """Cañas de mijo con hojas en arco y la espiga vencida por el peso."""
    azar = np.random.default_rng(31)
    lam = Lamina(LADO, LADO // 2, ronda=True)
    for capa in range(4):
        for x in np.arange(0, 1, 0.026):
            x += azar.uniform(-0.012, 0.012)
            tono = np.array([(0.62, 0.47, 0.19), (0.70, 0.54, 0.23), (0.55, 0.47, 0.19)][azar.integers(3)]) * azar.uniform(0.85, 1.12)
            alto = azar.uniform(0.62, 0.84)
            lado = azar.choice([-1, 1])
            cana = curva(x, -0.02, math.pi / 2 + azar.normal(0, 0.04), alto / 2, -lado * azar.uniform(0.05, 0.25), 12)
            cana = [(px, -0.02 + (py + 0.02) * 2) for px, py in cana]  # La lámina es el doble de ancha que de alta.
            rama(lam, cana, 0.0022, 0.0014, tono * 0.95)
            for _ in range(3):
                i = int(azar.integers(2, 10))
                s = azar.choice([-1, 1])
                hoja_ = curva(*cana[i], math.pi / 2 - s * azar.uniform(0.35, 0.7), azar.uniform(0.07, 0.12), -s * azar.uniform(1.0, 2.2), 9)
                y0 = cana[i][1]
                rama(lam, [(px, y0 + (py - y0) * 2) for px, py in hoja_], 0.0028, 0.0004, tono * np.array([0.92, 1.0, 0.85]))
            # La espiga: granos apretados alrededor de un eje que se dobla.
            espiga = curva(*cana[-1], math.pi / 2 - lado * 0.2, azar.uniform(0.055, 0.085), -lado * azar.uniform(1.0, 2.3), 16)
            y0 = cana[-1][1]
            for j, (px, py) in enumerate(espiga):
                gordo = 0.0062 * math.sin(math.pi * (j + 1.5) / 18) ** 0.6
                for _ in range(5):
                    gx, gy = px + azar.normal(0, 0.45) * gordo, y0 + (py - y0) * 2 + azar.normal(0, 0.9) * gordo
                    r = azar.uniform(0.0016, 0.0026)
                    grano = np.array([0.80, 0.59, 0.24]) * azar.uniform(0.7, 1.2)
                    lam.poligono([(gx + r * math.cos(a), gy + 2.6 * r * math.sin(a)) for a in np.arange(6) * math.pi / 3], grano)
        if capa < 3:
            lam.sombra(0.80)
    a = lam.acabar()
    # Abajo no llega la luz.
    a[..., :3] *= np.interp(np.linspace(1, 0, LADO // 2), [0, 0.55, 1], [0.42, 0.9, 1.0])[:, None, None]
    return a


def pasto():
    """Hierba alta de otoño, ya casi toda seca, con alguna espiguilla."""
    azar = np.random.default_rng(37)
    lam = Lamina(LADO, LADO // 2, ronda=True)
    for capa in range(4):
        for x in np.arange(0, 1, 0.0075):
            x += azar.uniform(-0.01, 0.01)
            verde = azar.random() < 0.28
            tono = np.array((0.42, 0.42, 0.17) if verde else (0.68, 0.55, 0.28)) * azar.uniform(0.75, 1.15)
            largo = azar.uniform(0.35, 0.95) * (0.8 + 0.2 * math.sin(x * 12.57))
            brizna = curva(x, -0.01, math.pi / 2 + azar.normal(0, 0.16), largo / 2, azar.normal(0, 0.9), 12)
            brizna = [(px, -0.01 + (py + 0.01) * 2) for px, py in brizna]
            rama(lam, brizna, azar.uniform(0.0016, 0.0032), 0.0003, tono)
            if azar.random() < 0.10:
                for px, py in brizna[-4:]:
                    hoja(lam, px, py, math.pi / 2 + azar.normal(0, 0.5), 0.022, 0.004, (0.74, 0.58, 0.33), azar)
        if capa < 3:
            lam.sombra(0.82)
    a = lam.acabar()
    a[..., :3] *= np.interp(np.linspace(1, 0, LADO // 2), [0, 0.5, 1], [0.45, 0.9, 1.0])[:, None, None]
    return a


def corteza(ancho=512, alto=1024):
    """Placas alargadas, separadas por grietas hondas que se juntan y se abren."""
    y, x = np.mgrid[0:alto, 0:ancho]
    x = x / ancho + (nube(alto, ancho, 5, 3) - 0.5) * 0.16 + (nube(alto, ancho, 22, 4) - 0.5) * 0.035
    y = y / alto + (nube(alto, ancho, 6, 8) - 0.5) * 0.06
    azar = np.random.default_rng(9)
    # Dos tamaños de placa; la grieta está donde dos centros quedan igual de lejos.
    h = np.ones((alto, ancho))
    for cuantas, estira, fondo in ((60, 0.21, 1.0), (260, 0.30, 0.35)):
        cerca = np.full((2, alto, ancho), 9.0)
        for cx, cy in azar.random((cuantas, 2)):
            dx, dy = np.abs((x - cx + 0.5) % 1 - 0.5), np.abs((y - cy + 0.5) % 1 - 0.5)
            d = np.hypot(dx, dy * estira * 2)
            cerca = np.sort(np.stack([cerca[0], cerca[1], d]), axis=0)[:2]
        grieta = np.clip((cerca[1] - cerca[0]) * math.sqrt(cuantas) * 1.9, 0, 1) ** 0.6
        h *= 1 - fondo * (1 - grieta)
    h = np.clip(h * (0.80 + 0.40 * nube(alto, ancho, 9, 5)) + (nube(alto, ancho, 40, 6) - 0.5) * 0.30, 0, 1)
    tono = np.array([0.095, 0.070, 0.050]) + (np.array([0.40, 0.34, 0.27]) - [0.095, 0.070, 0.050]) * (h ** 1.2)[..., None]
    guardar("corteza", tono * (0.78 + 0.44 * nube(alto, ancho, 4, 7))[..., None], h, 3.0)


def fibra(ancho=512, alto=1024):
    """Tiras finas y largas que se despegan."""
    y, x = np.mgrid[0:alto, 0:ancho]
    x, y = x / ancho, y / alto
    dobla = (nube(alto, ancho, 2, 13) - 0.5) * 0.22
    azar = np.random.default_rng(14)
    perfil = np.zeros(ancho * 4)
    for n, f in ((16, 1.0), (43, 0.6), (120, 0.35)):
        perfil += f * np.interp(np.linspace(0, n, ancho * 4), np.arange(n + 1), np.append(v := azar.random(n), v[0]))
    h = perfil[(((x + dobla) % 1) * ancho * 4).astype(int) % (ancho * 4)] / 1.95
    # Las tiras se despegan a trozos: se cortan a distintas alturas y dejan ver la madera de debajo.
    suelta = np.clip((nube(alto, ancho, 7, 17) - 0.47) * 10, 0, 1)
    h = np.clip((h - 0.28) * 2.1, 0, 1) * (0.60 + 0.30 * suelta) + (nube(alto, ancho, 40, 15) - 0.5) * 0.45
    h = np.clip(h, 0, 1)
    tono = np.array([0.13, 0.085, 0.055]) + (np.array([0.45, 0.375, 0.295]) - [0.13, 0.085, 0.055]) * (h ** 1.2)[..., None]
    guardar("fibra", tono * (0.75 + 0.5 * nube(alto, ancho, 3, 16))[..., None], h, 2.4)


if __name__ == "__main__":
    arriba = np.hstack([sofora(1), sofora(2)])
    abajo = np.hstack([sauce(3, False), sauce(4, True), cipres(5), cipres(6)])
    todo = np.vstack([arriba, abajo])
    for nombre, dibujo in (("hojas", todo), ("mies", np.vstack([mies(), pasto()]))):
        # `exact` guarda también el color de lo transparente: sin él, de lejos las hojas tendrían un filo negro.
        Image.fromarray((np.clip(dibujo, 0, 1) * 255).astype(np.uint8), "RGBA").save(
            os.path.join(AQUI, f"../../public/modelos/{nombre}.webp"), quality=84, alpha_quality=90, method=6, exact=True)
    corteza()
    fibra()
