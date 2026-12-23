"""El maquillaje de la protagonista: sombra roja que se abre hacia la sien, raya
negra acabada en punta, cejas rectas pelo a pelo y labios rojos mate. La piel de
debajo y el horneado son los mismos que los del joven (rostro.py)."""
import numpy as np

from rostro import ANCHO, LADO, LUZ, SOMBRA, Lienzo, campana, piel_viva, suave

# Ojo abierto: medio ancho, altura por encima y por debajo del eje, y cuánto sube el rabillo.
APERTURA = (0.0160, 0.0049, 0.0034, 0.0031)
SEPARA = 0.0014
RADIO_OJO = (0.0185, 0.0145, 0.0185)  # Más curvo que el del joven: el rabillo queda más atrás.
HUNDE_OJO = 0.0016  # Algo menos que la cuenca (facciones.py): si no, se ve el hueco tras el párpado.
TINTE_OJO = (0.62, 0.86)  # Iris y blanco.

# La ceja, en anchos de ojo desde el lagrimal: a lo largo, altura del centro y medio grosor.
CEJA = ((-0.06, 0.655, 0.085), (0.15, 0.665, 0.118), (0.45, 0.685, 0.120), (0.85, 0.70, 0.102), (1.30, 0.665, 0.074), (1.85, 0.56, 0.014))
PELOS = 520


def cejas(cara, a_metros, largo_ojo):
    """Cuánto tapa la ceja en cada punto: un fondo tenue y, encima, sus pelos."""
    us, vs, grosores = np.array(CEJA, np.float32).T
    tinta = np.zeros((LADO, LADO), np.float32)
    paso = ANCHO / LADO
    grueso = max(0.00011, paso * 0.6)
    for lado in (-1, 1):
        for _ in range(PELOS):
            u = cara.azar.uniform(us[0], us[-1] - 0.03)
            alto = np.interp(u, us, grosores)
            v = np.interp(u, us, vs) + alto * cara.azar.uniform(-0.95, 0.8)
            # Nacen hacia arriba junto a la nariz y se van tumbando hacia la sien.
            giro = np.interp(u, [0, 0.25, 0.7, 1.3], [1.15, 0.65, 0.25, -0.12]) + cara.azar.normal(0, 0.13)
            largo = cara.azar.uniform(0.09, 0.17) * np.interp(u, [-0.04, 0.15, 1.3], [0.75, 1, 0.8])
            fuerza = cara.azar.uniform(0.45, 0.92) * np.interp(u, [-0.04, 0.22, 1.34], [0.45, 1, 0.9])
            for t in np.linspace(0, 1, 26):
                x, z = a_metros(u + largo * t * np.cos(giro - 0.35 * t), v + largo * t * np.sin(giro - 0.35 * t))
                i = int((x * lado / ANCHO + 0.5) * LADO)
                j = int(((z - cara.centro_z) / ANCHO + 0.5) * LADO)
                r = 3
                ventana = np.s_[j - r:j + r + 1, i - r:i + r + 1]
                d = np.hypot(cara.X[ventana] - x * lado, cara.Z[ventana] - z)
                tinta[ventana] = np.maximum(tinta[ventana], fuerza * (1 - 0.6 * t) * campana(d, grueso))
    return tinta


def pintar(medidas, base):
    """Lienzo de su cara. Devuelve lo mismo que rostro.pintar."""
    cara = Lienzo(medidas, base)
    X, Z, A, nube, capa = cara.X, cara.Z, cara.A, cara.nube, cara.capa
    lienzo, brillo, relieve = cara.color, cara.brillo, cara.relieve
    piel_viva(cara, medidas)
    nariz, boca = medidas.nariz, medidas.boca

    # --- Ojos. (u, v) mide en anchos de ojo desde el lagrimal, a lo largo del ojo y hacia arriba.
    xs, alto, bajo = medidas.parpados()
    dentro, fuera = xs[0], xs[-1]
    largo_ojo = float(np.hypot(fuera - dentro, alto[-1] - alto[0]))
    cx, cz = (fuera - dentro) / largo_ojo, (alto[-1] - alto[0]) / largo_ojo
    dx, dz = (A - dentro) / largo_ojo, (Z - alto[0]) / largo_ojo
    u, v = dx * cx + dz * cz, dz * cx - dx * cz

    def a_metros(u, v):
        return dentro + (u * cx - v * cz) * largo_ojo, alto[0] + (u * cz + v * cx) * largo_ojo

    U = (A - dentro) / (fuera - dentro)
    arriba = np.interp(A, xs, alto).astype(np.float32)
    abajo = np.interp(A, xs, bajo).astype(np.float32)
    lejos = np.hypot(np.clip(np.maximum(dentro - A, A - fuera), 0, 1), np.clip(np.maximum(Z - arriba, abajo - Z), 0, 1))

    # Sombra roja: nace a mitad del párpado, arde en el rabillo y se deshace en la sien.
    grano = 1 + 0.05 * nube(320)
    capa(0.55 * campana(u - 1.40, 0.78) * campana(v - 0.20, 0.46) * suave(0.35, 1.0, u) * grano, 234, 104, 84)
    capa(0.66 * campana(u - 1.06, 0.55) * campana(v - 0.17, 0.32) * suave(0.45, 1.0, u) * grano, 216, 58, 44)
    capa(0.52 * suave(0.10, 0.9, u) * campana(v - 0.20, 0.17) * suave(1.3, 1.0, u), 214, 84, 72)
    capa(0.30 * campana(lejos, 0.0050) * suave(0.5, 0.0, U), 206, 134, 122)
    # Bajo el ojo, un toque de luz y la bolsita apenas marcada.
    capa(0.36 * campana(Z - abajo + 0.0034, 0.0015) * suave(0.0, 0.25, U) * suave(0.95, 0.65, U), *LUZ)
    capa(0.16 * campana(Z - abajo + 0.0068, 0.0018) * suave(0.0, 0.3, U) * suave(1.0, 0.7, U), *SOMBRA)
    # Doble párpado fino.
    pliegue = arriba + 0.0013 + 0.0019 * suave(0.0, 0.5, U)
    tramo = suave(-0.02, 0.12, U) * suave(1.12, 0.92, U)
    capa(0.70 * campana(Z - pliegue, 0.00040) * tramo, 118, 50, 46)

    # Raya negra: fina en el lagrimal, gruesa hacia fuera y acabada en punta.
    punta = 0.0100
    fuera_x = np.clip(A - fuera, 0, None)
    linea = arriba + 0.34 * fuera_x
    raya = np.where(A <= fuera, 0.00085 + 0.00235 * suave(0.05, 0.95, U), 0.0034 * np.clip(1 - fuera_x / punta, 0, 1) ** 0.8)
    medio = linea + raya * 0.35
    borde = 0.00025
    capa(0.97 * suave(raya * 0.75 + borde, raya * 0.75 - borde, np.abs(Z - medio)) * suave(-0.05, 0.04, U) * (fuera_x < punta), 16, 10, 11)
    capa(0.85 * suave(0.0012, 0.0004, lejos) * suave(0.94, 1.02, U) * (A < fuera + 0.0003), 16, 10, 11)  # Cierra el rabillo.
    capa(0.60 * campana(Z - abajo + 0.0002, 0.00055) * suave(0.35, 0.90, U) * suave(1.0, 0.95, U), 60, 24, 24)

    # --- Cejas.
    us, vs, grosores = np.array(CEJA, np.float32).T
    centro_ceja, medio_ceja = np.interp(u, us, vs), np.interp(u, us, grosores)
    fondo = suave(1.35, 0.35, np.abs(v - centro_ceja) / medio_ceja) * suave(us[0] - 0.05, 0.30, u) * suave(us[-1], us[-1] - 0.18, u)
    ceja = np.maximum(0.84 * fondo * (1 + 0.03 * nube(200)), cejas(cara, a_metros, largo_ojo))
    capa(ceja, 48, 30, 29)
    print("CEJA ojo", round(largo_ojo * 1000, 1), "mm, inclinación", round(float(np.degrees(np.arctan2(cz, cx))), 1))

    # --- Labios rojos mate, de borde nítido.
    xb, linea_boca = medidas.linea_boca()
    W = medidas.semiboca * 0.97
    D = Z - np.interp(X, xb, linea_boca).astype(np.float32)
    U = np.clip(A / W, 0, 1)
    sube = 0.0077 * (1 - U**1.45) ** 0.88 * (1 - 0.17 * campana(A, 0.0032)) * (1 + 0.07 * campana(A - 0.0046, 0.003))
    baja = 0.0112 * (1 - U**2.2) ** 0.80
    surco = suave(sube + 0.0002, sube + 0.0025, D) * suave(nariz - 0.0095, nariz - 0.014, Z)
    capa(0.40 * campana(A, 0.0024) * surco, *SOMBRA)
    capa(0.45 * campana(A - 0.0054, 0.0018) * surco, *LUZ)
    capa(0.42 * campana(A, 0.0120) * campana(D + 0.0134, 0.0028), *SOMBRA)
    en_labio = np.where(D > 0, suave(0.0005, -0.0005, D - sube), suave(0.0006, -0.0006, -D - baja)) * suave(W + 0.0005, W - 0.0015, A)
    q = np.clip(np.where(D > 0, D / np.maximum(sube, 1e-4), -D / np.maximum(baja, 1e-4)), 0, 1)
    grietas = np.sin(X * 5200 + 5 * nube(50))
    capa(0.97 * en_labio, 150, 12, 22)
    capa(0.55 * en_labio * suave(0.45, 0, q), 92, 5, 14)
    capa(0.30 * en_labio * (D < 0) * campana(q - 0.45, 0.22) * campana(A, 0.011), 186, 36, 42)
    lienzo *= (1 - 0.02 * en_labio * grietas)[..., None]
    capa(0.92 * campana(D, 0.0008) * suave(W * 0.98, W * 0.86, A), 52, 12, 16)

    brillo += 0.07 + 0.35 * campana(D, 0.0010) * suave(W * 1.05, W * 0.9, A)
    brillo -= 0.07 * en_labio + 0.07 * campana(A, 0.012) * suave(boca, nariz, Z) + 0.06 * campana(lejos, 0.004)
    brillo += 0.05 * nube(200) + 0.10 * ceja
    relieve += 0.035 * en_labio * grietas
    hueco = 1 - np.maximum(0.85 * campana(D, 0.0045) * suave(W * 1.15, W * 0.95, A), 0.95 * en_labio)
    # Por la mejilla se funde antes, para que no se vea dónde acaba el lienzo.
    mejilla = np.maximum(suave(0.094, 0.052, A), suave(medidas.ojo.z - 0.030, medidas.ojo.z - 0.010, Z))
    return cara.centro_z, lienzo, brillo, relieve, hueco, cara.borde() * mejilla
