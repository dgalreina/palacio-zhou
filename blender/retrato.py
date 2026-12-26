"""Lleva una cara a la de su retrato (blender/retratos): la malla, a sus proporciones, y la piel, a su color.

Los retratos, de frente y con luz plana, los hizo OpenAI a partir del dibujo aprobado. En el .json de cada uno van los
puntos de la cara (los 468 de MediaPipe): `malla`, dónde los tiene el modelo sin amoldar, en metros desde el punto
medio de los ojos; `meta`, dónde le tocan; y `foto`, en qué píxel del retrato están. Si se cambia la cara de serie en
porteador.py o funcionario.py, hay que volver a medir `malla` con MediaPipe, sobre un render de frente sin amoldar."""
import json
import math
from pathlib import Path

import bpy
import numpy as np

import rostro
import vestuario as v
from rostro import campana, suave

CARPETA = Path(__file__).with_name("retratos")


class Retrato:
    def __init__(self, quien):
        datos = json.loads((CARPETA / f"{quien}.json").read_text())
        self.malla, self.meta, self.foto = (np.array(datos[k], np.float64) for k in ("malla", "meta", "foto"))
        self.contorno = np.array(datos["contorno"])
        self.archivo = CARPETA / f"{quien}.webp"

    def imagen(self):
        img = bpy.data.images.load(str(self.archivo), check_existing=True)
        img.colorspace_settings.name = "Non-Color"
        ancho, alto = img.size
        p = np.empty(ancho * alto * 4, np.float32)
        img.pixels.foreach_get(p)
        return _a_lineal(p.reshape(alto, ancho, 4)[::-1, :, :3])


def patillas(medidas, oreja, alto=0.012, bajo=-0.040):
    """El pelo corto ante la oreja, que va pintado. `oreja`, lo que queda por detrás del ojo; `alto` y `bajo`, desde su altura."""

    def hay(p):
        z = p.z - medidas.ojo.z
        if abs(p.x) < 0.045:
            return 0
        detras = medidas.ojo.y + oreja + 0.12 * z
        ancho = 0.007 + 0.014 * v.suave(bajo, alto + 0.012, z)
        return 0.95 * v.suave(detras - ancho - 0.004, detras - ancho + 0.003, p.y) * v.suave(detras + 0.007, detras + 0.002, p.y) * v.suave(bajo - 0.004, bajo + 0.014, z) * v.suave(0.080, 0.070, z)

    return hay


def _a_lineal(c):
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4).astype(np.float32)


def campo(desde, mueve, anchos):
    """Función que reparte por el plano lo que se mueve cada punto: primero lo grande y luego lo que falta, cada vez más fino.
    Lejos de todos los puntos vale lo que el más cercano."""
    capas, resto = [], mueve.copy()

    def suma(p, ancho, valores, primero):
        d2 = ((p[:, None, :] - desde[None]) ** 2).sum(-1)
        w = np.exp(-(d2 - d2.min(1, keepdims=True) * primero) / ancho**2)
        return (w @ valores) / (w.sum(1, keepdims=True) + (0 if primero else 0.15))

    for i, ancho in enumerate(anchos):
        capas.append((ancho, resto.copy(), i == 0))
        resto = resto - suma(desde, ancho, resto, i == 0)

    def en(p):
        p = np.atleast_2d(p)
        return sum(np.vstack([suma(q, a, val, pr) for q in np.array_split(p, max(1, len(p) // 4000))]) for a, val, pr in capas)

    return en


def modelar(cuerpo, medidas, volumenes):
    """Suma bultos y huecos a la cara: (desde dónde se mide la altura, distancia al centro, altura, radios, cuánto sale)."""
    en = {"o": medidas.ojo.z, "n": medidas.nariz, "b": medidas.boca, "m": medidas.barbilla}
    delante = medidas.fondo(0, medidas.nariz)
    for w in cuerpo.data.vertices:
        x, y, z = abs(w.co.x), w.co.y, w.co.z
        if x > 0.10 or not medidas.barbilla - 0.04 < z < medidas.ojo.z + 0.10 or y > delante + 0.115:
            continue
        sale = sum(s * float(campana(x - cx, rx) * campana(z - en[d] - cz, rz)) for d, cx, cz, rx, rz, s in volumenes)
        w.co += w.normal * sale * v.suave(delante + 0.115, delante + 0.080, y)


def amoldar(mallas, medidas, retrato):
    """Mueve la cara, vista de frente, hasta que cada rasgo cae donde en el retrato. Los ojos ya están en su sitio."""
    en = campo(retrato.malla, retrato.meta - retrato.malla, (0.022, 0.011, 0.006))
    ojo, delante = medidas.ojo.z, medidas.fondo(0, medidas.nariz)
    menton = medidas.barbilla - ojo
    for malla in mallas:
        quienes = [w for w in malla.data.vertices if abs(w.co.x) < 0.11 and w.co.z > medidas.barbilla - 0.09]
        sitio = np.array([(w.co.x, w.co.z - ojo) for w in quienes])
        for w, d, (x, z) in zip(quienes, en(sitio), sitio):
            k = v.suave(menton - 0.085, menton - 0.015, z) * v.suave(0.120, 0.060, z) * v.suave(delante + 0.175, delante + 0.090, w.co.y)
            # El globo del ojo no se mueve: sus párpados, tampoco.
            k *= 1 - v.suave(1.35, 0.95, math.hypot((abs(x) - medidas.ojo.x) / 0.0165, z / 0.0085))
            w.co.x += float(d[0]) * k
            w.co.z += float(d[1]) * k


def pintar(retrato, tono, aclara=0.75, frente=0.0):
    """La función que pinta la cara, para `rostro.hornear`. `aclara`: cuánto se quita de la sombra que trae el retrato;
    `frente`: cuánto sigue la piel del retrato por encima del óvalo medido, si no la tapa un pañuelo (0,2, un quinto más)."""

    def lienzo_de(medidas, base):
        cara = rostro.Lienzo(medidas, base)
        foto = retrato.imagen()
        alto, ancho = foto.shape[:2]
        # De metros a píxeles: la semejanza que mejor casa y, encima, lo que se aparta cada punto.
        n = len(retrato.meta)
        A = np.column_stack([retrato.meta, np.ones(n)])
        afin, *_ = np.linalg.lstsq(A, retrato.foto, rcond=None)
        en = campo(retrato.meta, retrato.foto - A @ afin, (0.018, 0.008, 0.004))
        m = 160
        q = np.linspace(0, rostro.LADO - 1, m).astype(int)
        gx, gz = np.meshgrid(cara.X[0, q], cara.Z[q, 0] - medidas.ojo.z)
        p = np.column_stack([gx.ravel(), gz.ravel()]).astype(np.float64)
        px = (np.column_stack([p, np.ones(len(p))]) @ afin + en(p)).reshape(m, m, 2)
        px = np.dstack([_ampliar(px[..., k], rostro.LADO) for k in (0, 1)])
        color = _leer(foto, px[..., 0], px[..., 1])

        # Lo que no es piel (pañuelo, pelo, orejas, fondo) se deja fuera.
        dentro = _dentro(retrato, cara, medidas, frente)
        media = np.array([np.median(color[..., k][(dentro > 0.9)]) for k in range(3)], np.float32)
        luz = color.mean(-1)
        # Las sombras grandes, casi fuera: las pone el juego. Las pequeñas son las que dibujan los rasgos.
        for metros, cuanto in ((0.026, aclara), (0.010, 0.15)):
            borroso = _borrar(luz * dentro, metros) / np.maximum(_borrar(dentro, metros), 0.05)
            color = color * ((media.mean() / np.clip(borroso, 0.03, 1)) ** (cuanto * suave(0.0, 0.3, dentro)))[..., None]
        print("PIEL retrato", (255 * np.where(media <= 0.0031308, media * 12.92, 1.055 * media ** (1 / 2.4) - 0.055)).round())
        cara.color[:] = cara.color * (1 - dentro[..., None]) + color * dentro[..., None]

        fino = luz - _borrar(luz, 0.0012)
        cara.relieve += np.clip(fino * 2.2, -0.35, 0.35) * dentro
        xb, linea = medidas.linea_boca()
        D = cara.Z - np.interp(cara.X, xb, linea).astype(np.float32)
        labio = campana(D, 0.0060) * suave(medidas.semiboca, medidas.semiboca * 0.8, cara.A)
        cara.brillo += 0.05 * cara.nube(200) - 0.07 * campana(cara.A, 0.015) * suave(medidas.boca, medidas.nariz, cara.Z) - 0.08 * labio
        cara.brillo += 0.25 * np.clip(0.55 - luz / media.mean(), 0, 0.5) * dentro
        # El retrato ya trae sus huecos: la oclusión, solo por fuera.
        hueco = 1 - 0.75 * dentro
        return cara.centro_z, cara.color, cara.brillo, cara.relieve, hueco, cara.borde()

    return lienzo_de


def _ampliar(a, n):
    m = a.shape[0]
    q = np.linspace(0, m - 1, n)
    filas = np.stack([np.interp(q, np.arange(m), a[:, j]) for j in range(m)], 1)
    return np.stack([np.interp(q, np.arange(m), f) for f in filas]).astype(np.float32)


def _leer(img, x, y):
    alto, ancho = img.shape[:2]
    x, y = np.clip(x, 0, ancho - 1.01), np.clip(y, 0, alto - 1.01)
    i, j = x.astype(int), y.astype(int)
    f, g = (x - i)[..., None], (y - j)[..., None]
    return (img[j, i] * (1 - f) + img[j, i + 1] * f) * (1 - g) + (img[j + 1, i] * (1 - f) + img[j + 1, i + 1] * f) * g


def _borrar(a, metros):
    """Desenfoque por frecuencias, con el lienzo como si diera la vuelta."""
    n = a.shape[0]
    f = np.fft.fftfreq(n, rostro.ANCHO / n)
    g = np.exp(-2 * (np.pi * metros * f) ** 2)
    return np.fft.ifft2(np.fft.fft2(a) * g[:, None] * g[None]).real.astype(np.float32)


def _dentro(retrato, cara, medidas, frente=0.0):
    """1 en la piel de la cara y 0 fuera de su óvalo, con el borde difuminado."""
    c = retrato.meta[retrato.contorno]
    centro = c.mean(0)
    ang, r = np.arctan2(c[:, 1] - centro[1], c[:, 0] - centro[0]), np.hypot(*(c - centro).T)
    o = np.argsort(ang)
    X, Z = cara.X - centro[0], cara.Z - medidas.ojo.z - centro[1]
    borde = np.interp(np.arctan2(Z, X), ang[o], r[o], period=2 * np.pi)
    borde = borde * (1 + frente * suave(0.35, 0.85, Z / np.maximum(np.hypot(X, Z), 1e-6)))
    return suave(1.0, 0.84, np.hypot(X, Z) / borde).astype(np.float32)
