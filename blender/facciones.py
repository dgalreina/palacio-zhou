"""La cara de la protagonista, modelada sobre una cabeza neutra: cada rasgo se
mide y se lleva a su sitio según unas proporciones, en vez de sumar retoques."""
import math

import bmesh
import numpy as np

import rostro
import vestuario as v

# Todo en metros. El alto va del eje de los ojos a la barbilla.
ALTO = 0.101
MEDIO_ANCHO = 0.0655
BASE_NARIZ, BOCA = 0.385, 0.598  # En partes de ese alto, bajando desde los ojos.
MEDIA_NARIZ = 0.0158
MEDIA_BOCA = 0.0228
# Silueta de frente: a cada altura (0 los ojos, 1 la barbilla), qué parte del ancho queda.
SILUETA = ((-0.55, 0.93), (-0.25, 0.985), (0.0, 1.0), (0.25, 1.0), (0.45, 0.955), (0.60, 0.845), (0.75, 0.695), (0.87, 0.53), (0.95, 0.40), (1.0, 0.30))
# Perfil: cuánto sale o entra cada zona de la línea central (altura, metros, radio a lo ancho y a lo alto).
PERFIL = (
    (0.10, 0.0004, 0.007, 0.020),  # Caballete.
    (0.36, -0.0012, 0.010, 0.012),  # Punta de la nariz.
    (0.598, -0.0026, 0.024, 0.014),  # Boca.
    (0.90, 0.0030, 0.018, 0.015),  # Barbilla.
)

# A los lados: altura, distancia al centro, cuánto sale (o entra) y radios a lo ancho y a lo alto.
BULTOS = (
    (0.24, 0.047, 0.0028, 0.017, 0.015),  # Pómulo.
    (-0.23, 0.040, 0.0046, 0.019, 0.011),  # Hueso de la ceja: lo que más sale.
    (-0.52, 0.030, 0.0056, 0.036, 0.022),  # Frente, redonda.
    (0.0, 0.032, -0.0034, 0.015, 0.010),  # Cuenca del ojo.
    (0.74, 0.032, -0.0042, 0.018, 0.022),  # Bajo la mejilla.
)

# Nariz, en milímetros: a cada altura bajo los ojos, cuánto sale el perfil respecto al entrecejo y medio ancho de lo que se mueve.
NARIZ = ((-8, 0.0, 6.5), (0, 0.7, 6.5), (6, 2.3, 6.8), (10, 4.0, 7.2), (14, 6.2, 7.6), (18, 8.7, 8.0), (22, 11.5, 8.4), (26, 14.6, 9.0),
         (30, 17.6, 9.4), (33, 18.9, 9.4), (35.5, 18.6, 9.0), (38, 16.6, 8.0), (41, 11.0, 6.5), (44, 5.8, 6.5), (48, 4.6, 6.5))
# Aleta: centro (hacia dentro desde el entrecejo y bajo los ojos), radios, cuánto se abomba y cuánto se hunde su surco.
ALETA = dict(fondo=-4.2, baja=36.0, largo=7.0, alto=6.4, bulto=0.9, surco=1.3, filo=0.27)

# Perfil de los labios, en milímetros: altura sobre la unión y fondo (negativo, hacia fuera).
LABIOS = ((14, -1.1), (12, -1.3), (10, -2.3), (8.5, -2.9), (7, -3.3), (5, -3.5), (3.5, -3.2), (2, -2.3), (1, -1.1), (0.3, 0.2),
          (-0.3, 0.3), (-1, -0.5), (-2, -1.2), (-4, -1.9), (-6, -1.9), (-8, -1.1), (-10, 0.2), (-12, 1.5))


class Medidas(rostro.Medidas):
    """Las del joven, con la barbilla medida en el perfil: donde la línea se mete hacia el cuello."""

    def __init__(self, cuerpo):
        super().__init__(cuerpo)
        zs = np.arange(self.boca - 0.018, self.boca - 0.075, -0.0005)
        y = np.array([self.fondo(0, z) for z in zs])
        saliente = np.minimum.accumulate(y)
        self.barbilla = float(zs[int(np.argmax(y > saliente + 0.010))])


def media_nariz(medidas, z):
    """Medio ancho de las aletas: donde la superficie cae de golpe hacia la mejilla."""
    xs = np.arange(0.009, 0.026, 0.0004)
    y = np.array([medidas.fondo(x, z) for x in xs])
    return float(xs[int(np.argmax(np.diff(y)))])


def silueta(cuerpo, delante, alturas):
    """Medio ancho de la cara, sin las orejas, a cada altura."""
    p = np.array([(abs(w.co.x), w.co.y, w.co.z) for w in cuerpo.data.vertices])
    p = p[p[:, 1] < delante + 0.078]
    return np.array([p[abs(p[:, 2] - z) < 0.004, 0].max() for z in alturas])


def afinar_rasgos(cuerpo):
    """Otra subdivisión solo en ojos, nariz y boca, que es donde se esculpe."""
    m = Medidas(cuerpo)
    delante = m.fondo(0, m.nariz)
    bm = bmesh.new()
    bm.from_mesh(cuerpo.data)

    def dentro(p):
        return abs(p.x) < 0.058 and m.barbilla - 0.006 < p.z < m.ojo.z + 0.030 and p.y < delante + 0.055

    lados = [e for e in bm.edges if all(dentro(w.co) for w in e.verts)]
    bmesh.ops.subdivide_edges(bm, edges=lados, cuts=1, use_grid_fill=True, smooth=0.0)
    bm.to_mesh(cuerpo.data)
    bm.free()


def modelar(cuerpo):
    # 1. Alturas: nariz, boca y barbilla, cada una a su sitio.
    m = Medidas(cuerpo)
    ojo, delante = m.ojo.z, m.fondo(0, m.nariz)
    base = m.narina - 0.001
    print(f"CARA de serie: nariz {ojo - base:.4f}, boca {ojo - m.boca:.4f}, barbilla {ojo - m.barbilla:.4f}")
    hitos = [m.barbilla - 0.05, m.barbilla - 0.004, m.barbilla + 0.004, m.boca - 0.007, m.boca + 0.007, base - 0.002, base + 0.012, ojo - 0.006]
    mueve = [ojo - ALTO - m.barbilla] * 2 + [ojo - BOCA * ALTO - m.boca] * 2 + [ojo - BASE_NARIZ * ALTO - base] * 2
    alturas = np.linspace(hitos[0], hitos[-1], 300)
    corre = np.interp(alturas, hitos, [0, *mueve, 0])
    corre = np.convolve(np.pad(corre, 10, "edge"), np.ones(21) / 21, "valid")
    for w in cuerpo.data.vertices:
        if hitos[0] < w.co.z < hitos[-1] and abs(w.co.x) < 0.12:
            w.co.z += float(np.interp(w.co.z, alturas, corre)) * v.suave(delante + 0.105, delante + 0.050, w.co.y)

    # 2. Anchos: la silueta entera, y dentro de ella la nariz y la boca.
    m = Medidas(cuerpo)
    delante = m.fondo(0, m.nariz)
    t, parte = np.array(SILUETA).T
    alturas = ojo - np.linspace(t[0], 1.0, 60) * ALTO
    hay = silueta(cuerpo, delante, alturas)
    quiere = np.interp((ojo - alturas) / ALTO, t, parte) * MEDIO_ANCHO
    factor = np.convolve(np.pad(quiere / hay, 3, "edge"), np.ones(7) / 7, "valid")
    base = m.narina - 0.001
    nariz = MEDIA_NARIZ / media_nariz(m, base + 0.005)
    boca = MEDIA_BOCA / m.semiboca
    print(f"CARA silueta {np.round(factor[::10], 2)}, nariz x{nariz:.2f}, boca x{boca:.2f}")
    g = lambda d, ancho: math.exp(-((d / ancho) ** 2))
    for w in cuerpo.data.vertices:
        x, y, z = abs(w.co.x), w.co.y, w.co.z
        if x > 0.12 or z < ojo - ALTO - 0.05:
            continue
        f = float(np.interp(-z, -alturas, factor))
        k = 1 + (f - 1) * v.suave(0.036, 0.060, x) * v.suave(delante + 0.115, delante + 0.075, y) * v.suave(ojo - ALTO - 0.045, ojo - ALTO, z)
        k *= 1 + (nariz - 1) * v.suave(0.030, 0.017, x) * v.suave(base - 0.006, base, z) * v.suave(ojo - 0.004, base + 0.016, z)
        k *= 1 + (boca - 1) * v.suave(0.040, 0.022, x) * g(z - m.boca, 0.013) * v.suave(delante + 0.05, delante + 0.03, y)
        w.co.x *= k
        w.co.z += 0.0017 * g(x - MEDIA_BOCA, 0.007) * g(z - m.boca, 0.010) * v.suave(delante + 0.05, delante + 0.03, y)  # Comisuras.

    # 3. Perfil y relieve de los lados.
    for w in cuerpo.data.vertices:
        if abs(w.co.x) < 0.09 and w.co.y < delante + 0.08:
            x, q = abs(w.co.x), (ojo - w.co.z) / ALTO
            abre = v.suave(delante + 0.08, delante + 0.050, w.co.y)
            sale = abre * sum(s * g(x - cx, rx) * g((q - cq) * ALTO, rz) for cq, cx, s, rx, rz in BULTOS)
            w.co.x += math.copysign(0.5 * sale, w.co.x)
            w.co.y -= 0.86 * sale
            w.co.y -= abre * sum(sale * g(w.co.x, rx) * g(w.co.z - (ojo - q * ALTO), rz) for q, sale, rx, rz in PERFIL)


def nariz(cuerpo):
    """Puente alto y seguido, punta que sale y aletas redondas, separadas de la punta y la mejilla por su surco."""
    m = Medidas(cuerpo)
    ojo, cero = m.ojo.z, m.fondo(0, m.ojo.z)
    baja, sale, ancho = np.array(NARIZ).T
    hay = np.array([(cero - m.fondo(0, ojo - b / 1000)) * 1000 for b in baja])
    falta = sale - hay
    falta[0] = falta[-1] = 0
    fino = np.linspace(baja[0], baja[-1], 200)
    curva = np.convolve(np.pad(np.interp(fino, baja, falta), 6, "edge"), np.ones(13) / 13, "valid")
    for w in cuerpo.data.vertices:
        b, x = (ojo - w.co.z) * 1000, abs(w.co.x) * 1000
        if baja[0] < b < baja[-1] and x < 25 and w.co.y < cero + 0.012:
            w.co.y -= float(np.interp(b, fino, curva)) / 1000 * math.exp(-((x / float(np.interp(b, baja, ancho))) ** 2.6))
    cuerpo.data.update()
    # Las aletas se empujan en la dirección de la piel, porque casi miran de lado.
    a = ALETA
    normales = [w.normal.copy() for w in cuerpo.data.vertices]
    for w, n in zip(cuerpo.data.vertices, normales):
        x, y, b = abs(w.co.x) * 1000, (w.co.y - cero) * 1000, (ojo - w.co.z) * 1000
        if not (5 < x < 24 and -16 < y < 9 and 20 < b < 46):
            continue
        dy, dz = (y - a["fondo"]) / a["largo"], (a["baja"] - b) / a["alto"]
        d = math.hypot(dy, dz)
        arco = v.suave(-0.75, -0.15, dz) * v.suave(-1.25, -0.55, dy + 0.35 * dz)  # Rodea por arriba y por detrás.
        lado = v.suave(5.5, 9.0, x) * v.suave(19.5, 16.5, x)
        bulto = a["bulto"] * v.suave(1.0, 0.35, d) * v.suave(-1.0, -0.4, dz)
        surco = a["surco"] * math.exp(-(((d - 1.08) / a["filo"]) ** 2)) * arco * (0.25 + 0.75 * v.suave(-0.1, 0.8, dy))
        w.co += n * (bulto - surco) * lado / 1000
    cuerpo.data.update()


def llenar_labios(cuerpo):
    """Lleva la línea central de los labios a LABIOS: de serie el de arriba cae hacia dentro como una visera."""
    m = Medidas(cuerpo)
    xs, linea = m.linea_boca()
    centro, delante = float(np.interp(0, xs, linea)), m.fondo(0, m.boca)
    alto, sale = np.array(LABIOS).T
    hay = np.array([m.fondo(0, centro + d / 1000) for d in alto]) * 1000
    falta = sale - (hay - hay[0] + sale[0])
    falta *= np.array([v.suave(14, 9.5, d) * v.suave(-12, -9, d) for d in alto])  # Se funde con la piel de alrededor.
    fino = np.linspace(alto[0], alto[-1], 200)
    curva = np.convolve(np.pad(np.interp(fino[::-1], alto[::-1], falta[::-1]), 5, "edge"), np.ones(11) / 11, "valid")
    for w in cuerpo.data.vertices:
        x, d = w.co.x, (w.co.z - float(np.interp(w.co.x, xs, linea))) * 1000
        if abs(x) < m.semiboca and alto[-1] < d < alto[0]:
            w.co.y += float(np.interp(d, fino[::-1], curva)) / 1000 * (1 - (x / m.semiboca) ** 2) ** 1.5 * v.suave(delante + 0.030, delante + 0.016, w.co.y)
    cuerpo.data.update()


def cerrar_labios(cuerpo):
    """Tapa la rendija con una pieza limpia: baja del labio de arriba al de abajo con un surco en medio."""
    m = Medidas(cuerpo)
    xl, linea = m.linea_boca()
    columnas, filas = 61, 8  # Filas por labio.
    xs = np.linspace(-1, 1, columnas) * m.semiboca * 0.97
    zs = np.interp(xs, xl, linea)
    pasos = np.arange(0.0008, 0.0046, 0.0002)

    def cresta(lado):
        """Dónde sale más cada labio: altura sobre la unión y fondo, iguales a izquierda y derecha."""
        y = np.array([[m.fondo(x, z + lado * d) for d in pasos] for x, z in zip(xs, zs)])
        d, y = pasos[y.argmin(1)], y.min(1)
        d, y = (d + d[::-1]) / 2, (y + y[::-1]) / 2
        for _ in range(3):
            d, y = (np.convolve(np.pad(k, 1, "edge"), (0.25, 0.5, 0.25), "valid") for k in (d, y))
        return d, y

    (da, ya), (db, yb) = cresta(1), cresta(-1)
    # Hacia las comisuras la pieza se estrecha con el labio, y sus bordes se meten bajo él.
    u = np.abs(np.linspace(-1, 1, columnas))
    tope = 0.0003 + 0.0026 * (1 - u**2)
    da, db = np.minimum(da, tope), np.minimum(db, tope)
    ya = np.array([m.fondo(x, z + d) for x, z, d in zip(xs, zs, da)])
    yb = np.array([m.fondo(x, z - d) for x, z, d in zip(xs, zs, db)])
    ya, yb = ((k + k[::-1]) / 2 for k in (ya, yb))
    hondo = np.maximum(ya, yb) + 0.0008 * (1 - u**3)
    puntos = []
    for t in np.linspace(1, 0, filas + 1):  # Labio de arriba, de la cresta a la unión.
        puntos.append([(x, ya[k] + (hondo[k] - ya[k]) * (1 - t) ** 1.25 + 0.00010 * t**6, zs[k] + da[k] * t) for k, x in enumerate(xs)])
    for t in np.linspace(0, 1, filas + 1)[1:]:
        puntos.append([(x, yb[k] + (hondo[k] - yb[k]) * (1 - t) ** 1.25 + 0.00010 * t**6, zs[k] - db[k] * t) for k, x in enumerate(xs)])

    bm = bmesh.new()
    bm.from_mesh(cuerpo.data)
    uv, pesos = bm.loops.layers.uv.active, bm.verts.layers.deform.active
    fondo = m.fondo(0, m.boca) + 0.02
    cerca = [f for f in bm.faces if abs(f.verts[0].co.z - m.boca) < 0.01 and f.verts[0].co.y < fondo]
    area = sum(f.calc_area() for f in cerca)
    escala = math.sqrt(sum(abs(sum(a[uv].uv.cross(b[uv].uv) for a, b in zip(f.loops, [*f.loops[1:], f.loops[0]]))) / 2 for f in cerca) / area)
    cabeza = cuerpo.vertex_groups[v.H + "Head"].index
    malla = [[bm.verts.new(p) for p in fila] for fila in puntos]
    for fila in malla:
        for w in fila:
            w[pesos][cabeza] = 1.0
    for a, b in zip(malla, malla[1:]):
        for k in range(columnas - 1):
            cara = bm.faces.new((a[k], b[k], b[k + 1], a[k + 1]))
            cara.smooth, cara.material_index = True, 0
            for lazo in cara.loops:
                lazo[uv].uv = (lazo.vert.co.x * escala + 0.5, (lazo.vert.co.z - m.boca) * escala + 0.5)
    bm.normal_update()
    print("LABIOS de cara", malla[2][30].normal.y < 0)
    bm.to_mesh(cuerpo.data)
    bm.free()


def alisar_ojeras(cuerpo, vueltas=14):
    """Quita las arrugas que dejan los tirones alrededor del ojo, sin tocar el borde de los párpados."""
    m = Medidas(cuerpo)
    xs, alto, bajo = m.parpados()
    delante = m.fondo(0, m.nariz)
    bm = bmesh.new()
    bm.from_mesh(cuerpo.data)
    fuerza = {}
    for w in bm.verts:
        x, z = abs(w.co.x), w.co.z
        if w.co.y > delante + 0.07 or not xs[0] - 0.002 < x < xs[-1] + 0.022:
            continue
        lejos = math.hypot(max(x - xs[-1], 0), max(float(np.interp(x, xs, bajo)) - z, z - float(np.interp(x, xs, alto)), 0))
        dentro = 0.0022 if x < xs[-1] else 0.0006  # Pasado el rabillo ya no hay párpado que respetar.
        f = v.suave(dentro, dentro + 0.0028, lejos) * v.suave(0.024, 0.014, lejos)
        if f > 0:
            fuerza[w] = 0.6 * f
    for _ in range(vueltas):
        nuevo = {w: w.co.lerp(sum((e.other_vert(w).co for e in w.link_edges), w.co * 0) / len(w.link_edges), f) for w, f in fuerza.items()}
        for w, p in nuevo.items():
            w.co = p
    bm.to_mesh(cuerpo.data)
    bm.free()
