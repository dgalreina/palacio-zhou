"""Prepara las muestras de Mi Ying, de los originales de OpenAI (referencias/originales/furen, 20 a 25):
  herramientas/.venv/Scripts/python blender/texturas/miying.py
Deja miying-tela, miying-faja y miying-jade aquí y las manos en blender/retratos."""
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter

AQUI = Path(__file__).parent
DE, MANOS = AQUI.parents[1] / "referencias" / "originales" / "furen", AQUI.parent / "retratos"
abre = lambda n: Image.open(DE / n).convert("RGB")


def coser(a, orla, eje):
    """Funde el principio con lo que seguiría tras el final, para que al repetirse no se vea la junta."""
    a = np.moveaxis(a, eje, 0)
    n = len(a) - orla
    k = np.linspace(0, 1, orla)
    k = (k * k * (3 - 2 * k)).reshape(-1, *[1] * (a.ndim - 1))
    b = a[:n].copy()
    b[:orla] = a[n:] * (1 - k) + a[:orla] * k
    return np.moveaxis(b, 0, eje)


def tela():
    """La muestra casi casa de un lado a otro: se funde la junta. Y se le devuelve el hilo, que a este tamaño no se veía."""
    a = np.asarray(abre("25-tela.png")).astype(float)
    for eje in (0, 1):
        a = coser(a, 14, eje)
    n = 2048
    a = np.asarray(Image.fromarray(a.clip(0, 255).astype(np.uint8)).resize((n, n), Image.LANCZOS)).astype(float)
    azar = np.random.default_rng(3)
    hilo = lambda largo: gaussian_filter(azar.normal(size=(n, n)), largo, mode="wrap")
    trama, urdimbre = hilo((0.7, 9)), hilo((9, 0.7))
    a *= (1 + 0.045 * trama / trama.std() + 0.035 * urdimbre / urdimbre.std())[..., None]
    Image.fromarray(a.clip(0, 255).astype(np.uint8)).save(AQUI / "miying-tela.webp", quality=90)


def faja():
    """De abajo arriba, en la hoja: seda roja lisa, cinta y faja ancha; cada una se repite a lo largo."""
    a = np.asarray(abre("21-faja.png")).astype(float)
    trozos = [a[8:446], a[456:650], a[690:1000]]
    altos = [440, 200, 160]
    hoja = []
    for t, alto in zip(trozos, altos):
        t = coser(t, 90, 1)
        hoja.append(np.asarray(Image.fromarray(t.clip(0, 255).astype(np.uint8)).resize((1536, alto if t.shape[0] >= alto else alto), Image.LANCZOS)))
    Image.fromarray(np.concatenate(hoja)).save(AQUI / "miying-faja.webp", quality=93)


def jade():
    """El colgante suelto, recortado del fondo gris."""
    im = abre("20-jade.png")
    a = np.asarray(im).astype(float)
    fondo = np.median(a[:, 100:300], axis=1, keepdims=True)
    # Lo más claro que el fondo o lo que tiene color: su sombra, gris y más oscura, no cuenta.
    d = np.maximum((a - fondo).max(-1), 0.9 * (a.max(-1) - a.min(-1) - 12))
    alfa = ((d - 12) / 20).clip(0, 1)
    yy, xx = np.mgrid[:a.shape[0], :a.shape[1]]
    for x, y, r in ((511, 731, 19), (511, 60, 14)):  # Dos cuentas del mismo gris que el fondo.
        alfa = np.maximum(alfa, (r + 0.5 - np.hypot(xx - x, yy - y)).clip(0, 1))
    x = np.where((alfa > 0.8).sum(0) > 12)[0]
    # Por dentro del borde, el color de la pieza: si no, queda un cerco gris.
    lleno = Image.fromarray((alfa > 0.97).astype(np.uint8) * 255)
    m = np.asarray(lleno).astype(float) / 255
    c, peso = a * m[..., None], m
    for r in (2, 5, 12):
        borra = lambda q: gaussian_filter(q, r)
        w = borra(peso)
        rell = np.dstack([borra(c[..., k]) for k in range(3)]) / np.maximum(w, 1e-3)[..., None]
        falta = (peso < 0.5) & (w > 0.02)
        c[falta], peso = rell[falta], np.where(falta, 1.0, peso)
    y = np.where(alfa.max(1) > 0.8)[0]
    x0, x1 = int(x.min()) - 6, int(x.max()) + 7
    medio = (x0 + x1) // 2
    ancho = 88
    sale = np.dstack([c, alfa * 255])[y.min():y.max() + 1, medio - ancho:medio + ancho]
    print("jade", sale.shape, "columnas", x0, x1)
    Image.fromarray(sale.clip(0, 255).astype(np.uint8), "RGBA").save(AQUI / "miying-jade.webp", quality=95)


if __name__ == "__main__":
    tela()
    faja()
    jade()
    for de, a in (("22-mano", "mano"), ("23-palma", "palma")):
        abre(f"{de}.png").save(MANOS / f"miying-{a}.webp", quality=92)
