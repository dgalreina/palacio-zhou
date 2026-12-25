"""La cara de Shen, un funcionario de 45 años: volúmenes, arrugas y piel. Sigue la técnica de rostro.py."""
import math

import numpy as np

import barba
import rostro
import vestuario as v
from rostro import campana, suave

SOMBRA, ROJO, LUZ = (132, 84, 62), (190, 112, 88), (226, 178, 148)
APERTURA = (0.0150, 0.0037, 0.0031, 0.0014)  # Ojos estrechos, de párpado pesado (ver rostro.APERTURA).
SEPARA = 0.0040


class Barba(barba.Joven):
    """Bigote poblado que cae por las comisuras, mosca bajo el labio y perilla en punta."""

    color = (0.021, 0.0165, 0.0145)
    cana = 0.10
    hondo = 0.012
    rugosidad = 0.85
    cuantos = (900, 1500)
    largo_bigote = (0.0062, 0.0098)
    largo_perilla = (0.016, 0.029)
    ancho_perilla = 0.0235
    junta = 0.30

    @staticmethod
    def guia(W):
        return (np.array([0.0006, 0.0060, 0.45 * W, 0.78 * W, W + 0.0008, W + 0.0020]),
                np.array([0.0108, 0.0114, 0.0104, 0.0082, 0.0028, -0.0038]),
                np.array([0.0036, 0.0045, 0.0047, 0.0042, 0.0032, 0.0018]))

    @staticmethod
    def menton(A, alto, labio):
        q = np.clip(alto / labio, 0, 1)
        ancho = np.interp(q, [0, 0.25, 0.45, 0.62, 1], [0.0205, 0.0205, 0.0165, 0.0090, 0.0070])
        barba_ = suave(ancho + 0.0030, ancho - 0.0050, A) * suave(labio - 0.0100, labio - 0.0140, alto) * (alto > -0.004)
        mosca = campana(A, 0.0052) * campana(alto - labio + 0.0088, 0.0022)
        return np.maximum(barba_, np.clip(1.3 * mosca, 0, 1))

    @staticmethod
    def acorta(x, alto):
        return (1 - 0.25 * min(abs(x) / 0.0220, 1)) * (1 - 0.72 * float(suave(0.002, 0.016, alto)))


# Volúmenes de la edad: (distancia al centro, altura, radios a lo ancho y a lo alto, cuánto sale o se hunde), en metros. La altura
# se mide desde el ojo (o), la nariz (n), la boca (b) o la barbilla (m).
VOLUMENES = (
    ("o", 0.050, -0.022, 0.017, 0.013, 0.0016),  # Pómulo.
    ("b", 0.048, 0.010, 0.012, 0.016, -0.0010),  # Mejilla hundida.
    ("m", 0.046, 0.018, 0.016, 0.016, 0.0020),  # Ángulo de la mandíbula.
    ("o", 0.033, -0.0145, 0.012, 0.0042, 0.0011),  # Bolsa del ojo.
    ("o", 0.031, -0.0215, 0.013, 0.0034, -0.0010),  # Y el surco que la cierra.
    ("m", 0.000, 0.006, 0.016, 0.012, 0.0022),  # Mentón.
    ("o", 0.068, 0.012, 0.010, 0.018, -0.0020),  # Sien.
    ("o", 0.034, 0.0080, 0.014, 0.0040, 0.0019),  # Párpado pesado.
)


def surco_nasal(A, Z, medidas):
    """Distancia con signo al pliegue que va de la aleta de la nariz a la comisura (positiva hacia la mejilla), y cuánto se nota."""
    arriba, abajo = medidas.nariz + 0.004, medidas.boca - 0.004
    q = np.clip((arriba - Z) / (arriba - abajo), 0, 1)
    x = 0.0180 + (medidas.semiboca + 0.0085 - 0.0180) * (0.35 * q + 0.65 * np.sin(q * np.pi / 2) ** 1.6)
    return A - x, suave(arriba + 0.004, arriba - 0.004, Z) * suave(abajo - 0.008, abajo + 0.006, Z)


def envejecer(cuerpo, medidas):
    """Cara ancha y huesuda, de mandíbula marcada, con los pliegues de los cuarenta y tantos."""
    en = {"o": medidas.ojo.z, "n": medidas.nariz, "b": medidas.boca, "m": medidas.barbilla}
    delante = medidas.fondo(0, medidas.nariz)
    for w in cuerpo.data.vertices:
        x, y, z = abs(w.co.x), w.co.y, w.co.z
        if x > 0.10 or not medidas.barbilla - 0.04 < z < medidas.ojo.z + 0.10 or y > delante + 0.115:
            continue
        pega = v.suave(delante + 0.115, delante + 0.080, y)
        sale = sum(s * float(campana(x - cx, rx) * campana(z - en[d] - cz, rz)) for d, cx, cz, rx, rz, s in VOLUMENES)
        lado, nota = surco_nasal(np.float64(x), np.float64(z), medidas)
        sale += 0.75 * float(nota) * (0.0017 * float(campana(lado - 0.0052, 0.0050)) - 0.0012 * float(campana(lado, 0.0022)))
        w.co += w.normal * sale * pega


def pelos(cara, nacen, ancho, mide):
    """Pinta pelos: `nacen` da (x, z, rumbo, largo, curva) de cada uno. Devuelve cuánto tapan."""
    n, px = rostro.LADO, rostro.LADO / rostro.ANCHO
    tapa = np.zeros((n, n), np.float32)
    for x, z, rumbo, largo, curva in nacen:
        pasos = int(largo * px * 1.5) + 2
        for k in range(pasos):
            t = k / (pasos - 1)
            a = rumbo + curva * t
            i, j = (x / rostro.ANCHO + 0.5) * n, ((z - cara.centro_z) / rostro.ANCHO + 0.5) * n
            i0, j0 = int(i), int(j)
            w = ancho * px * (1 - 0.75 * t) * min(1, 0.4 + 4 * t)
            for dj in (-1, 0, 1, 2):
                for di in (-1, 0, 1, 2):
                    if 0 <= j0 + dj < n and 0 <= i0 + di < n:
                        d = math.hypot(i0 + di - i, j0 + dj - j)
                        q = mide * min(max(w + 0.5 - d, 0), 1)
                        if q > tapa[j0 + dj, i0 + di]:
                            tapa[j0 + dj, i0 + di] = q
            x, z = x + math.cos(a) * largo / pasos, z + math.sin(a) * largo / pasos
    return tapa


def cejas(cara, medidas):
    """Rectas, tupidas, algo juntas y con el rabo caído."""
    azar, nacen, ojo = np.random.default_rng(31), [], medidas.ojo.z
    xs = np.array([0.0095, 0.0160, 0.0260, 0.0370, 0.0465, 0.0540])
    zs = np.array([0.0126, 0.0142, 0.0160, 0.0170, 0.0158, 0.0128]) + ojo
    medio = np.array([0.0028, 0.0042, 0.0045, 0.0041, 0.0033, 0.0018])
    for s in (1, -1):
        for _ in range(1050):
            x = 0.0090 + 0.0450 * azar.random() ** 0.92
            c, m = np.interp(x, xs, zs), np.interp(x, xs, medio)
            alto = np.clip(azar.normal(0, 0.52), -1.15, 1.15)
            pende = math.atan2(np.interp(x + 0.002, xs, zs) - np.interp(x - 0.002, xs, zs), 0.004)
            q = (x - 0.0090) / 0.0450
            if azar.random() > v.suave(-0.12, 0.22, q):
                continue
            rumbo = pende + 0.95 * (1 - q) ** 2.2 - 0.42 * alto * (0.3 + q) + azar.normal(0, 0.10)
            largo = azar.uniform(0.0052, 0.0085) * (1 - 0.35 * q)
            if s < 0:
                nacen.append((-x, c + m * alto + 0.0006, math.pi - rumbo, largo, azar.normal(0.18, 0.1)))
            else:
                nacen.append((x, c + m * alto, rumbo, largo, -azar.normal(0.18, 0.1)))
    fondo = np.zeros_like(cara.A)
    c, m = np.interp(cara.A, xs, zs), np.interp(cara.A, xs, medio)
    fondo = suave(1.25, 0.2, np.abs(cara.Z - c) / np.maximum(m, 1e-4)) * suave(0.0080, 0.0200, cara.A) * suave(0.0535, 0.047, cara.A)
    return pelos(cara, nacen, 0.00016, 0.9), fondo.astype(np.float32)


def pintar(medidas, base):
    """Lienzo de la cara. Devuelve color, brillo y relieve, como rostro.pintar."""
    cara = rostro.Lienzo(medidas, base)
    X, Z, A, nube, capa = cara.X, cara.Z, cara.A, cara.nube, cara.capa
    lienzo, brillo, relieve = cara.color, cara.brillo, cara.relieve
    ojo, nariz, boca, menton = medidas.ojo, medidas.nariz, medidas.boca, medidas.barbilla

    # Piel curtida: manchas, rojeces y pecas de sol.
    irregular = 0.5 * nube(9) + 0.5 * nube(30)
    lienzo *= 1 + irregular[..., None] * np.array([0.070, 0.125, 0.145], np.float32)
    lienzo *= (1 + 0.040 * nube(110) + 0.035 * nube(380))[..., None]
    azar = np.random.default_rng(17)
    pecas = np.zeros_like(A)
    for _ in range(190):
        x, z, r = azar.normal(0, 0.042), ojo.z + azar.uniform(-0.05, 0.07), azar.uniform(0.0005, 0.0016)
        pecas = np.maximum(pecas, campana(np.hypot(X - x, (Z - z) * 1.2), r) * azar.uniform(0.15, 0.6))
    capa(0.70 * pecas, 132, 82, 58)
    capa(0.34 * campana(A - 0.040, 0.019) * campana(Z - nariz - 0.010, 0.018) * (1 + 0.4 * nube(60)), *ROJO)
    capa(0.36 * campana(A, 0.012) * campana(Z - nariz, 0.010), *ROJO)
    capa(0.30 * suave(0.046, 0.072, A), *SOMBRA)
    capa(0.26 * campana(A - 0.047, 0.012) * campana(Z - boca - 0.012, 0.018), *SOMBRA)
    capa(0.26 * campana(A, 0.034) * campana(Z - ojo.z - 0.045, 0.018), *LUZ)
    capa(0.30 * campana(A - 0.046, 0.012) * campana(Z - ojo.z + 0.022, 0.007), *LUZ)

    # Nariz recta y ancha.
    largo = suave(nariz - 0.004, nariz + 0.012, Z) * suave(ojo.z + 0.016, ojo.z - 0.004, Z)
    capa(0.42 * campana(A - 0.0105 - 0.005 * suave(nariz + 0.02, nariz, Z), 0.0042) * largo, *SOMBRA)
    capa(0.42 * campana(A, 0.0034) * suave(nariz + 0.002, nariz + 0.010, Z) * suave(ojo.z + 0.012, ojo.z - 0.004, Z), *LUZ)
    capa(0.40 * campana(A, 0.0046) * campana(Z - nariz - 0.001, 0.0040), *LUZ)
    capa(0.45 * campana(A, 0.015) * campana(Z - nariz + 0.0125, 0.0034), *SOMBRA)
    capa(0.85 * campana(A - 0.0078, 0.0036) * campana(Z - medidas.narina - 0.10 * (A - 0.0078), 0.0012), 52, 26, 22)
    capa(0.50 * campana(A - 0.0145, 0.0060) * campana(Z - ojo.z - 0.007, 0.010), *SOMBRA)

    # Arrugas: cada una, un trazo fino en sombra con su lomo claro por debajo.
    honda = np.zeros_like(A)

    def arruga(distancia, tramo, grueso, cuanto):
        nonlocal honda
        capa(cuanto * campana(distancia, grueso) * tramo, 104, 60, 44)
        capa(0.35 * cuanto * campana(distancia + 2.4 * grueso, 1.6 * grueso) * tramo, *LUZ)
        honda = np.maximum(honda, campana(distancia, 1.2 * grueso) * tramo * min(1, 1.6 * cuanto))

    for k, (z, x0, fuerza) in enumerate(((0.0365, 0.034, 0.36), (0.0455, 0.042, 0.50), (0.0550, 0.044, 0.46), (0.0640, 0.036, 0.32))):
        d = Z - ojo.z - z - 0.0016 * np.sin(X * 85 + 2.1 * k) - 0.0010 * nube(14) + 0.0022 * (A / 0.04) ** 2
        arruga(d, suave(x0 + 0.010, x0 - 0.012, A) * (0.65 + 0.35 * nube(18)), 0.00085, fuerza)
    for s, x, fuerza in ((1, 0.0062, 0.42), (-1, 0.0074, 0.34)):  # El entrecejo.
        arruga(X * s - x - 0.10 * (Z - ojo.z - 0.018), suave(0.007, 0.012, Z - ojo.z) * suave(0.030, 0.021, Z - ojo.z), 0.00125, 0.75 * fuerza)
    lado, nota = surco_nasal(A, Z, medidas)
    capa(0.34 * campana(lado + 0.0012, 0.0050) * nota, *SOMBRA)
    arruga(lado, nota * (0.65 + 0.35 * nube(20)), 0.00210, 0.24)
    xs, alto, bajo = medidas.parpados()
    dentro, fuera = xs[0], xs[-1]
    for k, (sube, largo_) in enumerate(((0.80, 0.012), (0.42, 0.017), (0.05, 0.019), (-0.32, 0.018), (-0.70, 0.013))):  # Patas de gallo.
        a = A - fuera - 0.0045
        arruga(Z - alto[-1] - 0.0012 * (1.5 - k) - sube * a + 9 * a * np.abs(a), suave(0, 0.004, a) * suave(largo_, largo_ - 0.006, a), 0.00042, 0.26)

    # Ojos: sin afeites, con el párpado pesado y las ojeras de quien madruga.
    U = (A - dentro) / (fuera - dentro)
    arriba, abajo = (np.interp(A, xs, q).astype(np.float32) for q in (alto, bajo))
    arriba -= 0.10 * np.clip(A - fuera, 0, 0.01)
    lejos = np.hypot(np.clip(np.maximum(dentro - A, A - fuera), 0, 1), np.clip(np.maximum(Z - arriba, abajo - Z), 0, 1))
    capa(0.48 * campana(lejos, 0.0075), 142, 88, 72)
    bolsa = abajo - 0.0092 - 0.0016 * np.sin(np.pi * np.clip(U, 0, 1))
    capa(0.34 * suave(0, -0.004, Z - abajo) * suave(-0.0022, 0.0015, Z - bolsa) * suave(-0.05, 0.2, U) * suave(1.15, 0.8, U), 150, 92, 82)
    arruga(Z - bolsa, suave(-0.02, 0.25, U) * suave(1.1, 0.75, U), 0.00070, 0.34)
    arruga(Z - abajo + 0.0040, suave(0.02, 0.2, U) * suave(0.95, 0.6, U), 0.00040, 0.22)
    pliegue = arriba + 0.0016 + 0.0010 * suave(0.0, 0.6, U)
    capa(0.75 * campana(Z - pliegue, 0.00050) * suave(-0.02, 0.12, U) * suave(1.25, 1.0, U), 84, 48, 38)
    capa(0.80 * suave(0.0011, 0.0004, np.abs(Z - arriba - 0.0002)) * suave(-0.04, 0.06, U) * suave(1.10, 0.97, U), 40, 24, 20)
    capa(0.45 * campana(Z - abajo + 0.0002, 0.0006) * suave(0.0, 0.4, U) * suave(1.05, 0.92, U), 126, 74, 62)

    pelo, fondo = cejas(cara, medidas)
    capa(0.56 * fondo, 62, 44, 38)
    capa(0.78 * pelo, 34, 27, 24)

    # Boca de labios secos, del tono de la piel.
    xb, linea = medidas.linea_boca()
    W = medidas.semiboca * 0.98
    D = Z - np.interp(X, xb, linea).astype(np.float32)
    q = np.clip(A / W, 0, 1)
    sube = 0.0050 * (1 - q**1.5) ** 0.85 * (1 - 0.18 * campana(A, 0.0030))
    baja = 0.0088 * (1 - q**2.2) ** 0.80
    capa(0.50 * campana(A, 0.0140) * campana(D + 0.0110, 0.0030), *SOMBRA)
    capa(0.42 * campana(A - W - 0.0025, 0.0032) * campana(D + 0.001, 0.0045), *SOMBRA)
    en_labio = np.where(D > 0, suave(0.0009, -0.0009, D - sube), suave(0.0020, -0.0018, -D - baja)) * suave(W + 0.0006, W - 0.003, A)
    capa(0.70 * en_labio, 172, 100, 86)
    hondo = np.clip(np.where(D > 0, D / np.maximum(sube, 1e-4), -D / np.maximum(baja, 1e-4)), 0, 1)
    capa(en_labio * suave(0.6, 0, hondo) * 0.42, 118, 56, 48)
    grietas = np.sin(X * 4300 + 6 * nube(50))
    lienzo *= (1 - 0.07 * en_labio * grietas)[..., None]
    capa(0.95 * campana(D, 0.00062) * suave(W * 1.05, W * 0.90, A), 48, 20, 17)

    # Barba: la sombra de bigote y perilla, y la de haberse afeitado esta mañana.
    bigote, perilla = barba.densidad(X.astype(np.float32), Z, medidas, Barba)
    capa(0.70 * np.maximum(bigote, 0.85 * perilla) * (1 - en_labio) * (1 + 0.15 * nube(300)), 46, 36, 33)
    afeitado = suave(nariz - 0.006, nariz - 0.016, Z) * (1 - en_labio) * (suave(0.060, 0.052, A) + 0.9 * suave(0.045, 0.055, A) * suave(boca + 0.012, boca - 0.012, Z))
    puntos = np.random.default_rng(3).random(A.shape).astype(np.float32)
    capa(np.clip(0.20 * afeitado * (1 + 0.4 * nube(200)), 0, 1), 110, 86, 78)
    capa(0.42 * afeitado * (puntos > 0.955), 62, 48, 44)

    brillo += 0.05 * nube(200) - 0.06 * campana(A, 0.016) * suave(boca, nariz, Z) - 0.05 * campana(A, 0.03) * campana(Z - ojo.z - 0.045, 0.02)
    brillo += 0.12 * pelo - 0.10 * en_labio
    relieve += 0.10 * en_labio * grietas - 0.95 * honda + 0.05 * nube(260) + 0.25 * pelo
    hueco = 1 - 0.70 * campana(D, 0.0045) * suave(W * 1.15, W * 0.95, A)
    return cara.centro_z, lienzo, brillo, relieve, hueco, cara.borde()
