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
BASE_NARIZ, BOCA = 0.385, 0.625  # En partes de ese alto, bajando desde los ojos.
MEDIA_NARIZ = 0.0158
MEDIA_BOCA = 0.0235
# Silueta de frente: a cada altura (0 los ojos, 1 la barbilla), qué parte del ancho queda.
SILUETA = ((-0.55, 0.93), (-0.25, 0.985), (0.0, 1.0), (0.25, 1.0), (0.45, 0.955), (0.60, 0.845), (0.75, 0.695), (0.87, 0.53), (0.95, 0.40), (1.0, 0.30))
# Perfil: cuánto sale o entra cada zona de la línea central (altura, metros, radio a lo ancho y a lo alto).
PERFIL = (
    (0.10, 0.0004, 0.007, 0.020),  # Caballete.
    (0.36, -0.0012, 0.010, 0.012),  # Punta de la nariz.
    (0.625, -0.0026, 0.024, 0.014),  # Boca.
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
        w.co.z += 0.0011 * g(x - MEDIA_BOCA, 0.007) * g(z - m.boca, 0.010) * v.suave(delante + 0.05, delante + 0.03, y)  # Comisuras.

    # 3. Perfil y relieve de los lados.
    for w in cuerpo.data.vertices:
        if abs(w.co.x) < 0.09 and w.co.y < delante + 0.08:
            x, q = abs(w.co.x), (ojo - w.co.z) / ALTO
            abre = v.suave(delante + 0.08, delante + 0.050, w.co.y)
            sale = abre * sum(s * g(x - cx, rx) * g((q - cq) * ALTO, rz) for cq, cx, s, rx, rz in BULTOS)
            w.co.x += math.copysign(0.5 * sale, w.co.x)
            w.co.y -= 0.86 * sale
            w.co.y -= abre * sum(sale * g(w.co.x, rx) * g(w.co.z - (ojo - q * ALTO), rz) for q, sale, rx, rz in PERFIL)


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
    hondo = np.maximum(ya, yb) + 0.0011 * (1 - u**3)
    puntos = []
    for t in np.linspace(1, 0, filas + 1):  # Labio de arriba, de la cresta a la unión.
        puntos.append([(x, ya[k] + (hondo[k] - ya[k]) * (1 - t) ** 1.8 + 0.00010 * t**6, zs[k] + da[k] * t) for k, x in enumerate(xs)])
    for t in np.linspace(0, 1, filas + 1)[1:]:
        puntos.append([(x, yb[k] + (hondo[k] - yb[k]) * (1 - t) ** 1.8 + 0.00010 * t**6, zs[k] - db[k] * t) for k, x in enumerate(xs)])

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
