"""Lleva una cara a la de su retrato (blender/retratos): la malla, a sus proporciones, y la piel, a su color.

Los retratos, de frente y con luz plana, los hizo OpenAI a partir del dibujo aprobado. En el .json de cada uno van los
puntos de la cara (los 468 de MediaPipe): `malla`, dónde los tiene el modelo sin amoldar, en metros desde el punto
medio de los ojos; `meta`, dónde le tocan; y `foto`, en qué píxel del retrato están. Si se cambia la cara de serie en
porteador.py o funcionario.py, hay que volver a medir `malla` con MediaPipe, sobre un render de frente sin amoldar.

De frente solo se ve la cara: la mejilla, la sien, la oreja y el cuello salen de otra foto, de perfil (`-lado.webp`), y en
`lado` van sus puntos, puestos a mano sobre un render de perfil: `malla` (hacia atrás y hacia arriba desde el ojo), `foto` y
`vale`, el contorno de lo que sirve. El dorso de las manos sale de mano.webp, la misma para todos menos Dan, hueso a hueso."""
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
        self.lado = {k: np.array(d, np.float64) for k, d in datos["lado"].items()}
        self.perfil = np.array(datos.get("perfil", [[0, 0]]), np.float64)[::-1]  # Por alturas, lo que hay que adelantar la cara vista de lado.
        self.fondo = datos.get("fondo", [])  # Cada punto de la cara, lo que está detrás de los ojos y dónde cae en la foto de perfil.
        self.media = None  # El tono de su piel, ya pintada la cara.

    def imagen(self, archivo=None):
        img = bpy.data.images.load(str(archivo or self.archivo), check_existing=True)
        img.colorspace_settings.name = "Non-Color"
        ancho, alto = img.size
        p = np.empty(ancho * alto * 4, np.float32)
        img.pixels.foreach_get(p)
        return _a_lineal(p.reshape(alto, ancho, 4)[::-1, :, :3])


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


def avivar(color, media, azar, cuanto, escala=1.0, pecas=0):
    """Lo que una piel tiene de cerca y una foto pequeña pierde: marca más el poro y las rojeces que trae y añade manchas suaves,
    rosadas, y alguna peca. No toca cejas, barba ni labios. `escala`: lo que abarca este lienzo, en caras."""
    lado, luz = color.shape[0], color.mean(-1)
    piel = suave(0.62, 0.80, _borrar(luz, 0.0010 / escala) / media.mean()) * suave(0.62, 0.55, (color[..., 0] - color[..., 1]) / np.maximum(color[..., 0], 0.02))
    cerca = lambda a, metros: _borrar(a * piel, metros / escala) / np.maximum(_borrar(piel, metros / escala), 0.05)  # Solo con piel: si no, junto a las cejas salía un halo.
    fino = np.clip((luz - cerca(luz, 0.0016)) / np.maximum(luz, 0.02), -0.2, 0.2)
    tinte = color / np.maximum(luz, 0.02)[..., None]
    rojez = np.dstack([np.clip(tinte[..., k] - cerca(tinte[..., k], 0.010), -0.12, 0.12) for k in range(3)])
    color = color * (1 + (cuanto * piel * fino)[..., None] + cuanto * 0.8 * piel[..., None] * rojez)
    mancha = np.zeros((lado, lado), np.float32)
    for metros, peso in ((0.0055, 0.5), (0.0022, 0.35), (0.0008, 0.40)):
        n = _borrar(azar.normal(size=(lado, lado)).astype(np.float32), metros / escala)
        mancha += peso * n / n.std()
    color = color * (1 + 0.020 * cuanto * (piel * mancha)[..., None] * np.array((0.35, -1.0, -1.1), np.float32) - 0.010 * cuanto * (piel * mancha)[..., None])
    color = color * (1 + piel[..., None] * np.array((0.035, -0.015, -0.040), np.float32) * cuanto)  # La luz del juego la enfría.
    por_metro = lado / (rostro.ANCHO * escala)
    for x, y, r, k in zip(azar.uniform(0.06, 0.94, pecas) * lado, azar.uniform(0.06, 0.94, pecas) * lado, azar.uniform(0.00028, 0.00062, pecas) * por_metro, azar.uniform(0.06, 0.24, pecas) ** 1.2):
        a, b, c, d = int(max(x - 4 * r, 0)), int(min(x + 4 * r + 2, lado)), int(max(y - 4 * r, 0)), int(min(y + 4 * r + 2, lado))
        yy, xx = np.mgrid[c:d, a:b]
        punto = np.exp(-((xx - x) ** 2 + (yy - y) ** 2) / (2 * r * r)) * k * piel[c:d, a:b]
        color[c:d, a:b] *= 1 - punto[..., None] * np.array((0.75, 1.1, 1.2), np.float32)
    return color.astype(np.float32)


def pintar(retrato, tono, aclara=0.75, frente=0.0, pelo=False, viva=0.0):
    """La función que pinta la cara, para `rostro.hornear`. `aclara`: cuánto se quita de la sombra que trae el retrato;
    `frente`: cuánto sigue la piel del retrato por encima del óvalo medido, si no la tapa un pañuelo (0,2, un quinto más).
    `pelo`: el nacimiento del pelo sale también de la foto, sin aclararlo como si fuera sombra (Dan, que lleva la frente despejada)."""

    def lienzo_de(medidas, base):
        cara = rostro.Lienzo(medidas, base, 0.012 if pelo else 0.0)  # Con la frente despejada, el lienzo llega más arriba.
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
        lejos = 1 - suave(0.040, 0.062, p[:, 1])[:, None] if pelo else 1.0  # Por encima de la frente ya no hay puntos medidos.
        px = (np.column_stack([p, np.ones(len(p))]) @ afin + en(p) * lejos).reshape(m, m, 2)
        px = np.dstack([_ampliar(px[..., k], rostro.LADO) for k in (0, 1)])
        color = _leer(foto, px[..., 0], px[..., 1])

        # Lo que no es piel (pañuelo, pelo, orejas, fondo) se deja fuera.
        dentro = _dentro(retrato, cara, medidas, frente)
        media = np.array([np.median(color[..., k][(dentro > 0.9)]) for k in range(3)], np.float32)
        retrato.media = media
        luz = color.mean(-1)
        if pelo:  # El de la frente lo pone la capa del peinado, hebra a hebra: aquí, la piel de al lado.
            clara = suave(0.80, 0.93, _borrar(luz, 0.0012) / media.mean())
            tapa = (1 - clara) * suave(0.028, 0.036, cara.Z - medidas.ojo.z)
            junta = lambda a: _borrar(a * clara * dentro, 0.006) + 0.05 * _borrar(a * clara * dentro, 0.025)
            piel = np.dstack([junta(color[..., k]) for k in range(3)]) / np.maximum(junta(np.ones_like(luz)), 1e-4)[..., None]
            # Con el poro de la frente de más abajo: el relleno solo, liso, parecía cera.
            sube = int(0.020 / rostro.ANCHO * rostro.LADO)
            poro = np.clip(np.roll(luz / np.maximum(_borrar(luz, 0.0016), 0.02), sube, 0), 0.88, 1.12)
            color = color * (1 - tapa[..., None]) + piel * poro[..., None] * tapa[..., None]
            luz = color.mean(-1)
        # Las sombras grandes, casi fuera: las pone el juego. Las pequeñas son las que dibujan los rasgos.
        for metros, cuanto in ((0.026, aclara), (0.010, 0.15)):
            clara = dentro * suave(0.40, 0.60, luz / media.mean()) if pelo else dentro
            borroso = _borrar(luz * clara, metros) / np.maximum(_borrar(clara, metros), 0.05)
            color = color * ((media.mean() / np.clip(borroso, 0.03, 1)) ** (cuanto * suave(0.0, 0.3, dentro)))[..., None]
        print("PIEL retrato", (255 * np.where(media <= 0.0031308, media * 12.92, 1.055 * media ** (1 / 2.4) - 0.055)).round())
        cara.color[:] = cara.color * (1 - dentro[..., None]) + color * dentro[..., None]

        if viva:
            cara.color[:] = avivar(cara.color.copy(), media, np.random.default_rng(8), viva, pecas=420)
            # Las sombras de la foto vienen anaranjadas y el juego las suma a las suyas: al tono de la piel. Y el pelo de cejas y barba, ceniza. Los labios no.
            c, alto_ = cara.color, cara.Z - medidas.ojo.z
            l = c.mean(-1)
            no_labio = suave(0.60, 0.50, (c[..., 0] - c[..., 1]) / np.maximum(c[..., 0], 0.02))
            parpado = suave(0.016, 0.012, np.abs(alto_))
            k = (0.65 * suave(0.95, 0.60, l / media.mean()) * no_labio)[..., None]
            c = c * (1 - k) + l[..., None] * media / media.mean() * k
            k = (0.70 * suave(0.78, 0.45, l / media.mean()) * no_labio * (1 - parpado) * np.maximum(suave(0.0, 0.004, alto_), suave(medidas.nariz, medidas.nariz - 0.004, cara.Z)))[..., None]
            # El mechón de debajo del labio ya trae la sombra del labio, y el juego pone otra.
            bajo = suave(0.017, 0.009, cara.A) * suave(medidas.boca - 0.007, medidas.boca - 0.011, cara.Z) * suave(medidas.boca - 0.026, medidas.boca - 0.019, cara.Z)
            c = c * (1 + 0.9 * bajo * suave(0.75, 0.35, l / media.mean()))[..., None]
            # Las pestañas de la foto se estiran sobre el borde del párpado de arriba y hacían una raya negra, como de lápiz.
            borde = suave(0.0175, 0.0140, np.abs(cara.A - medidas.ojo.x)) * suave(0.0, 0.0015, alto_) * suave(0.0105, 0.0080, alto_) * suave(0.55, 0.20, l / media.mean())
            c = c * (1 - borde[..., None]) + borde[..., None] * np.maximum(l, 0.05)[..., None] * 2.1 * np.array((1.28, 0.92, 0.80), np.float32)
            l = c.mean(-1)
            cara.color[:] = c * (1 - k) + 1.12 * l[..., None] * np.array((1.38, 0.88, 0.76), np.float32) * k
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


ANCHO_LADO, LADO_LADO = 0.30, 1536  # Metros y píxeles del lienzo de perfil.


def _igualar(color, piel, media, metros, cuanto):
    """Quita las sombras grandes y lleva el tono de la piel a `media`. `piel`: dónde la hay."""
    luz = color.mean(-1)
    borroso = _borrar(luz * piel, metros) / np.maximum(_borrar(piel, metros), 0.05)
    propia = np.median(luz[piel > 0.9])
    color = color * ((propia / np.clip(borroso, 0.35 * propia, 3 * propia)) ** cuanto)[..., None]
    return color * (media / np.array([np.median(color[..., k][piel > 0.9]) for k in range(3)])).astype(np.float32)


def _dentro_de(contorno, x, y):
    """1 en los puntos que caen dentro del polígono."""
    dentro = np.zeros(x.shape, bool)
    for (x0, y0), (x1, y1) in zip(contorno, np.roll(contorno, -1, 0)):
        dentro ^= ((y0 > y) != (y1 > y)) & (x < (x1 - x0) * (y - y0) / (y1 - y0 + 1e-9) + x0)
    return dentro.astype(np.float32)


def semejanza(d):
    """De la cara de perfil, en metros desde el ojo, a la foto: una semejanza, que no deforma, y lo que se aparta de ella cada punto."""
    y, z = d["malla"].T
    uno, nada = np.ones(len(y)), np.zeros(len(y))
    A = np.vstack([np.column_stack([y, -z, uno, nada]), np.column_stack([-z, -y, nada, uno])])
    a, b, tx, ty = np.linalg.lstsq(A, d["foto"].T.ravel(), rcond=None)[0]
    semeja = lambda p: np.column_stack([a * p[:, 0] - b * p[:, 1] + tx, -a * p[:, 1] - b * p[:, 0] + ty])
    return semeja, campo(d["malla"], d["foto"] - semeja(d["malla"]), (0.045, 0.020, 0.010))


def de_perfil(retrato, cuerpo, medidas, patilla=1.0, viva=0.0):
    """La piel de lado, para `rostro.hornear`: su dibujo, su relieve y, en cada vértice, dónde le toca y cuánto.
    `patilla`: cuánto se aclara la que viene pintada en la piel, que al sol no brilla como el pelo de al lado y salía negra."""
    foto, d, n = retrato.imagen(retrato.archivo.with_name(retrato.archivo.stem + "-lado.webp")), retrato.lado, LADO_LADO
    semeja, en = semejanza(d)
    centro = (0.075, -0.02)
    m = 160
    q = (np.linspace(0, n - 1, m) + 0.5) / n - 0.5
    gy, gz = np.meshgrid(q * ANCHO_LADO + centro[0], q * ANCHO_LADO + centro[1])
    p = np.column_stack([gy.ravel(), gz.ravel()])
    px = (semeja(p) + en(p)).reshape(m, m, 2)
    px = [_ampliar(px[..., k], n) for k in (0, 1)]
    color = _leer(foto, *px)
    vale = suave(0.55, 0.95, _borrar(_dentro_de(d["vale"], *px), 0.0040 * rostro.ANCHO / ANCHO_LADO))
    luz = color.mean(-1)
    piel = vale * suave(0.45, 0.62, luz / np.median(luz[vale > 0.9]))
    color = _igualar(color, piel, retrato.media, 0.024 * rostro.ANCHO / ANCHO_LADO, 0.70)
    luz = color.mean(-1)
    if patilla != 1:
        gy, gz = np.meshgrid(((np.arange(n) + 0.5) / n - 0.5) * ANCHO_LADO + centro[0], ((np.arange(n) + 0.5) / n - 0.5) * ANCHO_LADO + centro[1])
        color = color * (1 + (patilla - 1) * suave(0.62, 0.36, luz / retrato.media.mean()) * suave(0.030, 0.040, gy) * suave(-0.075, -0.060, gz))[..., None]
        # Y sin el rojo que coge al igualar el tono: la punta parecía teñida.
        pelo = (suave(0.86, 0.60, luz / retrato.media.mean()) * suave(0.030, 0.040, gy) * suave(-0.075, -0.060, gz))[..., None] * 0.7
        color = color * (1 - pelo) + color.mean(-1, keepdims=True) * np.array((1.24, 0.95, 0.81), np.float32) * pelo
        luz = color.mean(-1)
    if viva:
        color = avivar(color.astype(np.float32), retrato.media, np.random.default_rng(9), viva, ANCHO_LADO / rostro.ANCHO, 500)
    fino = luz - _borrar(luz, 0.0012 * rostro.ANCHO / ANCHO_LADO)
    brillo = 0.55 + 0.25 * np.clip(0.55 - luz / retrato.media.mean(), 0, 0.5)
    datos = np.dstack([brillo, 0.5 + np.clip(fino * 2.2, -0.35, 0.35), np.full_like(luz, 0.55)])
    sitios = []
    for w in cuerpo.data.vertices:
        x, y, z = w.co
        cabeza = v.suave(0.125, 0.115, abs(x)) * v.suave(medidas.barbilla - 0.150, medidas.barbilla - 0.075, z)
        # Por detrás, la nuca coge lo último que se ve de perfil: su pelo.
        nuca = v.suave(0.0, 0.35, w.normal.y) * v.suave(medidas.ojo.y + 0.09, medidas.ojo.y + 0.12, y)
        # Y la garganta, lo primero: si no, la piel nueva se cortaba en diagonal a los lados del cuello.
        garganta = v.suave(0.05, 0.45, -w.normal.y) * v.suave(medidas.barbilla - 0.012, medidas.barbilla - 0.040, z)
        y += (0.022 * v.suave(0.35, 0.95, -w.normal.y)) * garganta - 0.016 * v.suave(0.55, 0.95, w.normal.y) * nuca
        sitios.append(((y - medidas.ojo.y - centro[0]) / ANCHO_LADO + 0.5, (z - medidas.ojo.z - centro[1]) / ANCHO_LADO + 0.5, cabeza * max(nuca, garganta, v.suave(0.10, 0.42, abs(w.normal.x)))))
    return np.clip(color, 0, 1), datos, vale, sitios


def de_manos(retrato, cuerpo, rig, palma=False):
    """Lo mismo con el dorso de las manos, o con la palma, que es otra foto con la misma postura: cada punto va con sus huesos, como cuando se mueven, pero sobre la foto."""
    cual = "palma.webp" if palma else "mano.webp"
    suya = CARPETA / f"{retrato.archivo.stem}-{cual}"  # Dan lleva las suyas, sin callos y con la misma silueta.
    foto = retrato.imagen(suya if suya.exists() else CARPETA / cual)
    alto, ancho = foto.shape[:2]
    puntos = {k: np.array(p, float) for k, p in json.loads((CARPETA / "mano.json").read_text()).items()}
    luz = foto.mean(-1)
    piel = suave(0.10, 0.20, (foto[..., 0] - foto[..., 2]) / np.maximum(luz, 0.02))
    n = 1024
    yy, xx = np.meshgrid(np.linspace(alto - 1, 0, n), np.linspace(0, ancho - 1, n), indexing="ij")
    color, piel = _leer(foto, xx, yy), _leer(piel[..., None], xx, yy)[..., 0]
    vale = suave(0.5, 0.9, _borrar(piel, 0.0008))
    color = _igualar(color, vale, retrato.media, 0.018, 0.55)
    # Fuera de la mano, el fondo gris se cambia por la piel que tiene al lado: así no asoma por los bordes.
    dentro = suave(0.6, 1.0, _borrar(vale, 0.002))
    relleno = np.broadcast_to(retrato.media, color.shape)
    for radio in (0.060, 0.025, 0.010, 0.004):
        hay = _borrar(dentro, radio)
        cerca = np.dstack([_borrar(color[..., k] * dentro, radio) for k in range(3)]) / np.maximum(hay, 1e-4)[..., None]
        relleno = relleno + (cerca - relleno) * suave(0.02, 0.25, hay)[..., None]
    color = color * dentro[..., None] + relleno * (1 - dentro[..., None])
    luz = color.mean(-1)
    datos = np.dstack([np.full_like(luz, 0.60), 0.5 + np.clip((luz - _borrar(luz, 0.0015)) * 2.2, -0.35, 0.35), np.full_like(luz, 0.6)])
    grupos = {g.index: g.name.replace(v.H, "") for g in cuerpo.vertex_groups}
    sitios = [(0.0, 0.0, 0.0)] * len(cuerpo.data.vertices)
    for lado in ("Left", "Right"):
        en = lambda hueso: np.array(v.hueso(rig, lado + hueso))
        muneca, medio, indice, menique = en("Hand"), en("HandMiddle1"), en("HandIndex1"), en("HandPinky1")
        largo = (medio - muneca) / np.linalg.norm(medio - muneca)
        # Hacia el pulgar; el dorso, a un lado o a otro según la mano.
        pulgar = indice - menique
        pulgar -= largo * pulgar.dot(largo)
        pulgar /= np.linalg.norm(pulgar)
        dorso = np.cross(largo, pulgar) * (1 if lado == "Right" else -1)
        suyos = [(w, [(grupos[g.group][len(lado):], g.weight) for g in w.groups if grupos.get(g.group, "").startswith((lado + "Hand", lado + "ForeArm")) and g.weight > 0.01]) for w in cuerpo.data.vertices]
        suyos = [(w, gs) for w, gs in suyos if gs]
        escala = np.linalg.norm(puntos["Hand"][1] - puntos["Hand"][0]) / np.linalg.norm(medio - muneca)
        tramos = {"Hand": (muneca, medio, *puntos["Hand"]), "ForeArm": (en("ForeArm"), muneca, *puntos["ForeArm"])}
        for dedo in ("Index", "Middle", "Ring", "Pinky", "Thumb"):
            js = [en(f"Hand{dedo}{k}") for k in (1, 2, 3)]
            eje = (js[2] - js[1]) / np.linalg.norm(js[2] - js[1])
            punta = max((np.array(w.co) - js[2]).dot(eje) for w, gs in suyos if max(gs, key=lambda g: g[1])[0] == f"Hand{dedo}3")
            js.append(js[2] + eje * punta)
            for k in range(3):
                tramos[f"Hand{dedo}{k + 1}"] = (js[k], js[k + 1], puntos["Hand" + dedo][k], puntos["Hand" + dedo][k + 1])
        mira = {}
        for h, (a, b, pa, pb) in tramos.items():
            eje = (b - a) / np.linalg.norm(b - a)
            # El pulgar enseña la uña de lado: su dorso mira hacia fuera.
            arriba = dorso + 0.9 * pulgar if "Thumb" in h else dorso
            arriba = arriba - eje * arriba.dot(eje)
            arriba /= np.linalg.norm(arriba)
            traves = np.cross(arriba, eje) * (1 if lado == "Right" else -1)
            if traves.dot(pulgar) < 0 and "Thumb" not in h:
                traves = -traves
            ejef = (pb - pa) / np.linalg.norm(pb - pa)
            mira[h] = (a, eje, traves, arriba, pa, pb - pa, np.linalg.norm(b - a), np.array((ejef[1], -ejef[0])))  # En la foto el pulgar queda a la izquierda.
        for w, gs in suyos:
            gs = [(h, k) for h, k in gs if h in mira]
            total = sum(k for _, k in gs)
            if total < 0.02:
                continue
            p, cuanto = np.zeros(2), 0.0
            for h, k in gs:
                a, eje, traves, arriba, pa, tramo, mide, trav = mira[h]
                q = np.array(w.co) - a
                p += k / total * (pa + tramo * (q.dot(eje) / mide) + trav * q.dot(traves) * escala)
                cuanto += k / total * float(np.dot(np.array(w.normal), arriba))
            sitios[w.index] = (p[0] / ancho, 1 - p[1] / alto, (v.suave(0.45, 0.25, cuanto) if palma else v.suave(-0.25, 0.25, cuanto)) * v.suave(1520, 1380, p[1]))
    return np.clip(color, 0, 1), datos, np.ones_like(luz), sitios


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
