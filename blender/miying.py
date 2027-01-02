"""Genera a Mi Ying, la furen (referencias/furen-dibujo.png). Aquí van su cara y su piel, sacadas de sus tres retratos como las de Yun;
el pelo está en blender/cascada.py y la ropa, en blender/faisanes.py.

Uso (Blender 5.3 con el complemento MPFB y sus paquetes de recursos):
  blender --background --python blender/miying.py -- [--blend SALIDA]
      [--glb SALIDA] [--vestida SALIDA] [--desde VESTIDA] [--solo-cara --capturas CARPETA] [--medir CARPETA] [--perfil]

--vestida guarda la ropa ya cosida, que es lo que más tarda, y --desde sigue a partir de ahí con la cara, el pelo y la piel.

--medir saca la cabeza sin amoldar, de frente y de lado, para herramientas/tres_vistas.py; --perfil mide lo que falta por adelantar en cada altura.
"""
import json
import math
import os
import sys
from types import SimpleNamespace

import bmesh
import bpy
import numpy as np
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ajuar
import animacion
import cascada
import cortesano
import faisanes
import panos
import principe
import protagonista as base
import retrato
import ropa
import rostro
import sedas
import vestuario as v

TONO = (224, 190, 176)
OJOS = 0.0605  # Entre los centros de los dos ojos.

SUYO = {
    "APERTURA": (0.0134, 0.0040, 0.0040, 0.0060),  # Solo para lo que mide de ella `rostro`: sus párpados son BORDE_ALTO y BORDE_BAJO.
    "SEPARA": 0.0004,
    "VOLUMENES": (),
    "PAPADA": ((-0.006, 0.044), (0.0, 0.0)),
    "CUELLO_SALE": 0.0,
    "OJO_SALE": 0.0,
    "PARPADO": 0.0,
    "PERFIL_FOTO": (0.0002849, (269.9, 0.1148)),  # La escribe herramientas/tres_vistas.py en su .json (`de_lado`).
}

# El borde de sus párpados, calcado del retrato de frente: milímetros desde el centro de la cara y desde el centro del iris.
# El de arriba está a medio bajar, casi recto, y cae hacia el lagrimal: es lo que más la distingue.
BORDE_ALTO = ((16.4, -5.2), (18.5, -3.1), (20.7, -1.5), (22.9, -0.4), (25.2, 0.2), (27.4, 0.6), (29.7, 0.9), (31.9, 1.1), (34.2, 1.2), (36.4, 1.2), (38.6, 1.1), (40.9, 1.0), (43.2, 0.9))
BORDE_BAJO = ((16.4, -5.4), (18.5, -4.8), (20.7, -4.6), (22.9, -4.6), (25.2, -5.0), (27.4, -5.2), (29.7, -5.1), (31.9, -4.8), (34.2, -4.2), (36.4, -3.3), (38.6, -2.1), (40.9, -0.7), (43.2, 0.7))


def textura_ojo(*_, **__):
    """Su ojo: iris castaño oscuro que se aclara hacia abajo, y la sombra que le echa el párpado bajo."""
    n, R = 1024, rostro.RADIO_OJO[0]
    eje = ((np.arange(n) + 0.5) / n * 2 - 1) * R
    X, Z = np.meshgrid(eje, eje)
    suave, lineal = rostro.suave, rostro.lineal
    Z = Z - 0.0007  # El párpado tapa media pupila y por abajo el iris asoma entero, redondo: más bajo, quedaba cuadrado y con cara de susto.
    r, ang = np.hypot(X, Z), np.arctan2(Z, X)
    azar = np.random.default_rng(7)
    img = np.broadcast_to(lineal(196, 174, 165), (n, n, 3)).astype(np.float32).copy()

    def capa(m, *rgb):
        m = np.clip(m, 0, 1)[..., None]
        img[:] = img * (1 - m) + lineal(*rgb) * m

    capa(0.70 * suave(0.0090, 0.0150, np.abs(X)), 190, 136, 128)
    q = r / 0.0053
    fibras = sum(np.sin(ang * k + azar.uniform(0, 6)) for k in (23, 37, 58, 91)) / 4
    capa(suave(1.10, 0.90, q), 46, 33, 28)
    capa(suave(0.98, 0.70, q) * suave(0.28, 0.50, q) * (0.62 + 0.28 * fibras), 86, 56, 38)
    capa(0.55 * suave(0.94, 0.66, q) * suave(0.34, 0.55, q) * suave(0.2, -0.9, Z / 0.0056), 100, 73, 54)
    capa(suave(0.42, 0.34, q), 8, 6, 6)
    borde = np.interp(np.abs(eje), (0, 0.006, 0.013), (0.0031, 0.0026, 0.0008))[None]
    capa(0.60 * suave(borde - 0.0036, borde + 0.0004, Z - 0.0006), 38, 26, 24)  # Sombra del párpado y de las pestañas.
    capa(0.8 * suave(0.00060, 0.00035, np.hypot(X - 0.0014, Z - 0.0004)), 170, 168, 170)
    return img


def humana():
    for objeto in list(bpy.data.objects):
        bpy.data.objects.remove(objeto, do_unlink=True)
    cuerpo = base.crear_humana(base.PIEL, base.CEJAS, "miying")
    base.fijar_forma(cuerpo)
    rig = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    base.arreglar_materiales()
    return cuerpo, rig


RADIO_OJO = (0.0152, 0.0152, 0.0152)  # El globo que abrazan los párpados de serie, que son los de una persona: con uno más ancho y plano, los ojos salían como dos ranuras.
RIGIDEZ = 60  # Lo que se resiste la cara a doblarse. Con menos, el retrato la llena de bultos; con más, no se le parece.
HONDO = 0.0022  # Lo que se meten los ojos bajo la ceja.
CEJA = ((0.0205, 0.033, 0.0016, 0.022, 0.0085), (0.0190, 0.000, 0.0008, 0.015, 0.0100), (-0.050, 0.043, 0.0022, 0.015, 0.022), (-0.024, 0.044, 0.0008, 0.014, 0.012))  # Hueso de la ceja, entrecejo, y la mejilla y el pómulo, que ella tiene llenos (ver rostro.CUENCAS).


LADOS, CUELLO_ANCHO = 0.045, 0.10


def de_serie(cuerpo):
    """Los puntos de la cara de serie, ya afinada: la vara con que se mide cuánto se ha movido cada uno."""
    o = bpy.data.objects.new("serie", cuerpo.data.copy())
    bpy.context.scene.collection.objects.link(o)
    rostro.afinar_malla(o)
    puntos = np.array([w.co[:] for w in o.data.vertices])
    bpy.data.objects.remove(o, do_unlink=True)
    return puntos


def alisar(cuerpo, serie, m, oreja=None):
    """Alisa lo que se ha movido la cara desde la de serie, no la cara: así las rayas de la malla siguen tan limpias como las suyas. Ojos, nariz y boca
    mandan; en las mejillas y la mandíbula, solo pasan las curvas anchas; y el cuello es una sola curva desde la mandíbula hasta su base, que no se mueve."""
    suave = rostro.suave
    P = np.array([w.co[:] for w in cuerpo.data.vertices])
    D = P - serie
    x, y, z = np.abs(P[:, 0]), P[:, 1] - m.ojo.y, P[:, 2]
    alto = z - m.ojo.z
    delante = suave(0.062, 0.040, y)
    rasgo = np.max([suave(1.25, 0.95, np.hypot((x - m.ojo.x) / 0.024, (alto + 0.002) / 0.017)), suave(1.25, 0.95, np.hypot(x / 0.030, (z - m.boca) / 0.014)),
                    suave(1.3, 0.95, np.hypot(x / 0.020, (z - m.nariz - 0.006) / 0.018))], axis=0) * delante
    cuello = np.maximum(suave(m.barbilla + 0.001, m.barbilla - 0.012, z), suave(0.066, 0.084, y) * suave(-0.050, -0.068, alto))
    cuello = np.maximum(cuello, suave(0.030, 0.050, y) * suave(m.barbilla + 0.016, m.barbilla + 0.004, z))
    f = -4.6 + 2.0 * delante * suave(m.barbilla + 0.010, m.barbilla + 0.030, z)
    f = f * (1 - cuello) - 7.6 * cuello
    f = f * (1 - rasgo)
    if oreja is not None:
        f = f * (1 - oreja)
    base_ = suave(1.478, 1.458, z)
    f = np.exp(f * (1 - base_))[:, None]
    D = D * (1 - base_)[:, None]
    e = np.array([a.vertices[:] for a in cuerpo.data.edges])
    n = len(P)
    cuantos = np.maximum(np.bincount(e.ravel(), minlength=n), 1)[:, None]
    suma = lambda q: np.column_stack([np.bincount(e[:, 0], q[e[:, 1], k], n) + np.bincount(e[:, 1], q[e[:, 0], k], n) for k in range(3)])

    def A(q):
        d = q - suma(q) / cuantos
        return f * q + d - suma(d / cuantos)

    S = D.copy()
    r = f * D - A(S)
    p, rr = r.copy(), (r * r).sum()
    fin = rr * 1e-10
    for _ in range(4000):
        if rr <= fin:
            break
        Ap = A(p)
        a = rr / (p * Ap).sum()
        S += a * p
        r -= a * Ap
        rr, viejo = (r * r).sum(), rr
        p = r + rr / viejo * p
    print("ALISA mueve hasta (mm)", (np.linalg.norm(S - D, axis=1).max() * 1000).round(1), "de media", (np.linalg.norm(S - D, axis=1)[z > 1.46].mean() * 1000).round(2))
    cuerpo.data.vertices.foreach_set("co", (serie + S).ravel())
    cuerpo.data.update()


def moldear(cuerpo, m, suyo):
    """La cara de serie, que ya es la de una persona, doblada lo justo para que cada rasgo caiga donde en el retrato: un solo movimiento, el más
    liso que cumple los puntos medidos. De frente mandan todos; de fondo, solo el perfil. La hondura de las mejillas no se toma de la foto de lado:
    sus puntos no son los mismos que los de frente, las hundía hasta 17 mm y la cara quedaba en cuña."""
    red, ojo = principe.Sencilla(cuerpo), m.ojo
    P = np.array([w.co[:] for w in cuerpo.data.vertices])
    suave = rostro.suave
    delante = min(w.co.y for w in next(o for o in bpy.data.objects if "low-poly" in o.name).data.vertices)
    ref = delante + HONDO + 0.00625  # Desde aquí está medido el contorno del perfil.
    z, falta = np.array([(a, ref + b - m.fondo(0, ojo.z + a)) for a, b in suyo.silueta if -0.100 < a < 0.072]).T
    vale = ~((z > -0.014) & (z < 0.013))  # Ahí el contorno son las pestañas.
    alturas = np.linspace(-0.12, 0.12, 241)
    w = np.exp(-0.5 * ((alturas[:, None] - z[vale][None]) / 0.009) ** 2) + 1e-12
    avanza = np.clip((w @ falta[vale]) / w.sum(1), -0.004, 0.005)
    print("PERFIL mm", [(round(a * 1000), round(b * 1000, 1)) for a, b in zip(alturas, avanza)][20:200:12])

    quien, pesa, meta, firme = [], [], [], []
    red.malla.calc_loop_triangles()
    tri = np.array([q.vertices[:] for q in red.malla.loop_triangles])
    from mathutils.bvhtree import BVHTree
    arbol = BVHTree.FromPolygons(P.tolist(), tri.tolist())

    def ata(x, alto, va, cuanto):
        p, _, k, _ = arbol.ray_cast(Vector((x, -0.6, ojo.z + alto)), Vector((0, 1, 0)), 1)
        if p is None or p.y > ojo.y + 0.075:
            return
        a, b, c = (Vector(P[i]) for i in tri[k])
        n = (b - a).cross(c - a)
        u, v_ = (b - p).cross(c - p).dot(n) / n.length_squared, (c - p).cross(a - p).dot(n) / n.length_squared
        quien.append(tri[k]), pesa.append((u, v_, 1 - u - v_)), meta.append(va), firme.append(cuanto)

    for (x, alto), (x2, z2) in zip(suyo.malla, suyo.meta):
        if math.hypot((abs(x) - ojo.x) / 0.0190, (alto - 0.001) / 0.0110) < 1:  # Los párpados van con el globo.
            continue
        sale = float(np.interp(alto, alturas, avanza)) * float(suave(0.060, 0.010, abs(x)))
        ata(x, alto, (x2 - x, sale, z2 - alto), (1.0, 0.25, 1.0))
    for alto in np.arange(-0.100, 0.072, 0.004):
        ata(0.0, alto, (0, float(np.interp(alto, alturas, avanza)), 0), (1.0, 3.0, 0.0))
    quien, pesa, meta, firme = (np.array(q) for q in (quien, pesa, meta, firme))
    quieto = np.maximum(suave(0.080, 0.110, P[:, 1] - ojo.y), suave(m.barbilla - 0.050, m.barbilla - 0.075, P[:, 2]))
    cuenca = suave(1.15, 0.9, np.hypot((np.abs(P[:, 0]) - ojo.x) / 0.0180, (P[:, 2] - ojo.z) / 0.0105)) * (P[:, 1] < ojo.y + 0.03)
    ancla = (0.6 * quieto + 6 * cuenca)[:, None] + 1e-5
    fijo = np.zeros_like(P)
    fijo[:, 1] = HONDO * cuenca
    N = len(P)
    lee = lambda s: (s[quien] * pesa[..., None]).sum(1)
    pon = lambda r: np.stack([np.bincount(quien.ravel(), (pesa * r[:, k:k + 1]).ravel(), N) for k in range(3)], 1)
    A = lambda s: pon(firme * lee(s)) + ancla * s + RIGIDEZ * red.doblez(red.doblez(s), True)
    s = np.zeros_like(P)
    r = pon(firme * meta) + ancla * fijo
    p, rr = r.copy(), (r * r).sum()
    fin = rr * 1e-11
    for _ in range(6000):
        if rr < fin:
            break
        Ap = A(p)
        a = rr / (p * Ap).sum()
        s += a * p
        r -= a * Ap
        rr, viejo = (r * r).sum(), rr
        p = r + rr / viejo * p
    q = (lee(s) - meta) * 1000
    print("MOLDE puntos", len(quien), "queda (mm) x", np.abs(q[:468, 0]).mean().round(2), "z", np.abs(q[:468, 2]).mean().round(2), "mueve hasta", (np.linalg.norm(s, axis=1).max() * 1000).round(1))
    P = P + s
    x, y, alto = np.abs(P[:, 0]), P[:, 1] - ojo.y, P[:, 2] - ojo.z
    for cz, cx, sale, rx, rz in CEJA:
        P[:, 1] -= sale * rostro.campana(x - cx, rx) * rostro.campana(alto - cz, rz) * suave(0.075, 0.045, y)
    # Los lados, algo más llenos; y el cuello, que en el dibujo baja derecho y más ancho que el de serie.
    P[:, 0] *= 1 + LADOS * suave(0.015, 0.095, y) * suave(-0.12, -0.07, alto) + CUELLO_ANCHO * suave(-0.140, -0.120, alto) * suave(-0.07, -0.12, alto)
    cuerpo.data.vertices.foreach_set("co", P.ravel())
    cuerpo.data.update()


def parpados(cuerpo, m):
    """Baja el párpado de arriba girándolo sobre el globo, como al entornar los ojos, y lleva los dos bordes al calco. Cada punto sigue a la misma
    distancia del centro del ojo: así lo abraza y el pliegue se queda en su sitio."""
    xs, alto, bajo = m.parpados()
    dentro, fuera, R = float(xs[0]), float(xs[-1]), RADIO_OJO[0]
    ax, az = np.array(BORDE_ALTO).T / 1000
    bx, bz = np.array(BORDE_BAJO).T / 1000
    ojos = next(o for o in bpy.data.objects if "low-poly" in o.name).data.vertices
    centro = Vector((m.ojo.x, min(w.co.y for w in ojos) + R, m.ojo.z))
    print("PARPADOS", round(dentro * 1000, 1), round(fuera * 1000, 1), "abre", round((max(alto) - min(bajo)) * 1000, 1))
    for w in cuerpo.data.vertices:
        s, p = math.copysign(1, w.co.x), Vector((abs(w.co.x), w.co.y, w.co.z))
        d = p - centro
        if d.length > 0.030 or d.y > 0.006:
            continue
        q = min(max((p.x - dentro) / (fuera - dentro), 0), 1)
        a, b = float(np.interp(p.x, xs, alto)), float(np.interp(p.x, xs, bajo))
        sitio = ax[0] + q * (ax[-1] - ax[0])
        ma, mb = centro.z + float(np.interp(sitio, ax, az)), centro.z + float(np.interp(sitio, bx, bz))
        fuera_x = max(dentro - p.x, p.x - fuera, 0)
        if p.z >= a:
            dz = (ma - a) * v.suave(0.0105, 0.0005, p.z - a)
        elif p.z <= b:
            dz = (mb - b) * v.suave(0.012, 0.0, b - p.z)
        else:
            t = (p.z - b) / max(a - b, 1e-5)
            dz = (mb - b) * (1 - t) + (ma - a) * t
        lejos = max(b - p.z, p.z - a, 0)
        dx = ((ax[0] - dentro) * (1 - q) + (ax[-1] - fuera) * q) * v.suave(0.014, 0, fuera_x) * v.suave(0.014, 0, lejos)
        nuevo = Vector((p.x + dx, p.y, p.z + dz * v.suave(0.010, 0, fuera_x)))
        k = v.suave(R + 0.0065, R + 0.0025, d.length)
        e = nuevo - centro
        hondo = d.length_squared - e.x**2 - e.z**2
        if k > 0 and hondo > 0 and d.y < 0:
            nuevo.y += (centro.y - math.sqrt(hondo) - nuevo.y) * k
        w.co = Vector((nuevo.x * s, nuevo.y, nuevo.z))
    cuerpo.data.update()


# El filo del párpado de abajo, en milímetros desde el centro de la cara y desde el iris: redondo, del lagrimal a la esquina.
FILO_BAJO = ((16.4, -5.3), (18.5, -4.9), (21.0, -4.6), (24.0, -4.75), (27.4, -5.05), (30.5, -5.15), (33.5, -4.95), (36.0, -4.4), (38.2, -3.5), (40.2, -2.25), (41.6, -0.95), (42.4, 0.05), (43.2, 0.9))
# Y el surco en que acaba, medido en el retrato con la misma vara: (ancho, alto, lo que se hunde). Muere antes del rabillo, o volvería la horquilla.
SURCO_BAJO = ((15.5, -6.8, 0.0), (18.0, -7.9, 0.7), (21.0, -8.9, 1.1), (24.0, -9.8, 1.4), (28.0, -10.6, 1.6), (32.0, -10.9, 1.7), (36.0, -10.6, 1.7), (40.0, -9.5, 1.5), (43.0, -7.9, 1.1), (46.0, -5.8, 0.5), (48.5, -4.2, 0.0))


def parpado_bajo(cuerpo, m):
    """Iba al ras del globo, que asomaba a través de él: el filo salía en sierra y el de verdad quedaba tapado. Se lleva a su curva y por delante del ojo."""
    suave = rostro.suave
    xs = np.arange(0.0175, 0.0422, 0.0005)
    zs = np.arange(-0.0100, 0.0030, 0.0001)
    borde, hondo, ojo = [], [], []
    for x in xs:
        piel_ = np.array([m.fondo(x, m.ojo.z + z) for z in zs])
        k = int(np.argmax(piel_ > m.ojo.y + 0.004)) or len(zs) - 1  # Donde se acaba el párpado y empieza el hueco.
        borde.append(zs[k - 1]), hondo.append(piel_[max(k - 6, 0)])
    lisa = lambda a, n=4: np.convolve(np.pad(a, n, mode="edge"), np.ones(2 * n + 1) / (2 * n + 1), "valid")
    meta = lisa(np.interp(xs, *(np.array(FILO_BAJO).T / 1000)), 2)
    borde, hondo = lisa(np.array(borde), 2), lisa(np.array(hondo))
    ojo = lisa(np.array([m.fondo(x, m.ojo.z + z, m.globo) for x, z in zip(xs, meta)]))
    sale = lisa(np.minimum(ojo - 0.0007 - hondo, 0)) * suave(0.0180, 0.0230, xs)
    print("FILO sube", ((meta - borde) * 1000).round(1)[::6], "sale", (sale * 1000).round(1)[::6])
    for w in cuerpo.data.vertices:
        x, z = abs(w.co.x), w.co.z - m.ojo.z
        filo = float(np.interp(x, xs, borde))
        q = z - filo
        lados = v.suave(0.0150, 0.0180, x) * v.suave(0.0450, 0.0425, x)
        if lados <= 0 or not -0.014 < z < 0.002 or q > min(0.0012, 0.5 * max(0.00095 - filo, 0)) or not m.ojo.y - 0.012 < w.co.y < m.ojo.y + 0.012:
            continue
        w.co.z += float(np.interp(x, xs, meta - borde)) * lados * v.suave(-0.0080, -0.0005, q)
        canto = 0.55 * v.suave(-0.0010, 0.0, q)  # El canto, en bisel: es lo que se ve como raya de agua.
        w.co.y += float(np.interp(x, xs, sale)) * lados * v.suave(-0.0085, -0.0010, q) * (1 - canto)
    cuerpo.data.update()


def esquina(cuerpo, m):
    """Pasada la comisura, el párpado de arriba seguía unos milímetros por delante del de abajo: un escalón que acababa en un hoyuelo y, bajo el rabillo
    pintado, se leía como otro que caía. Ahí la piel va seguida; y hacia la sien y la mejilla, en una sola cuesta: caía, se aplanaba y volvía a caer, y eso
    hacía una sombra junto a una gota pálida."""
    paso = 0.0004
    xs, zs = np.arange(0.0390, 0.0590, paso), np.arange(-0.022, 0.018, paso)
    hondo = np.array([[m.fondo(x, m.ojo.z + z) for z in zs] for x in xs])
    for f in hondo:  # El hueco del ojo no cuenta.
        vale = f < m.ojo.y + 0.0095
        if vale.any():
            f[~vale] = np.interp(zs[~vale], zs[vale], f[vale])
    q = np.arange(-20, 21) * paso
    peso = np.exp(-((q / 0.0028) ** 2))
    liso = np.array([np.convolve(np.pad(f, 20, mode="edge"), peso / peso.sum(), "valid") for f in hondo])
    empieza = lambda z: 0.0440 - 0.0025 * rostro.suave(-0.0005, -0.0035, z)  # Por debajo del párpado, desde antes.
    fin = int(round((0.0560 - xs[0]) / paso))
    cuesta = liso.copy()
    for b, z in enumerate(zs):
        i = int(round((empieza(z) - xs[0]) / paso))
        largo, t = fin - i, ((np.arange(len(xs)) - i) / (fin - i)).clip(0, 1)
        recta = (liso[fin, b] - liso[i, b])
        sale, llega = ((liso[c + 3, b] - liso[c - 3, b]) / 6 * largo if z < -0.0015 or c == fin else recta for c in (i, fin))
        sale, llega = np.clip((sale, llega), 0.6 * recta, 1.4 * recta)
        puente = (2 * t**3 - 3 * t**2 + 1) * liso[i, b] + (t**3 - 2 * t**2 + t) * sale + (3 * t**2 - 2 * t**3) * liso[fin, b] + (t**3 - t**2) * llega
        cuanto = rostro.suave(-0.0170, -0.0090, z) * rostro.suave(0.0060, 0.0025, z)
        cuesta[:, b] = np.where((t > 0) & (t < 1), liso[:, b] + (puente - liso[:, b]) * cuanto, liso[:, b])
    for w in cuerpo.data.vertices:
        x, z = abs(w.co.x), w.co.z - m.ojo.z
        e = float(empieza(z))
        k = v.suave(e - 0.0012, e + 0.0008, x) * v.suave(0.0575, 0.0560, x) * v.suave(0.0093, 0.0053, z) * v.suave(-0.0180, -0.0120, z)
        if k <= 0 or w.co.y > m.ojo.y + 0.02:
            continue
        i, j = (x - xs[0]) / paso, (z - zs[0]) / paso
        a, b = int(i), int(j)
        lee = lambda t: float(np.array((1 - i + a, i - a)) @ t[a:a + 2, b:b + 2] @ np.array((1 - j + b, j - b)))
        if w.co.y - lee(hondo) < 0.0026:  # Lo de más adentro es el forro del párpado.
            w.co.y += (lee(cuesta) - w.co.y) * k
    cuerpo.data.update()


def surco_bajo(x):
    """Alto y hondura del surco en cada ancho, sin esquinas; todo en metros."""
    a, z, h = np.array(SURCO_BAJO).T / 1000
    fino = np.arange(a[0] - 0.004, a[-1] + 0.004, 0.0002)
    peso = np.hanning(21)
    lisa = lambda c: np.convolve(np.pad(np.interp(fino, a, c), 10, mode="edge"), peso / peso.sum(), "valid")
    return np.interp(x, fino, lisa(z)), np.interp(x, fino, lisa(h))


def rodete(cuerpo, m):
    """El párpado de abajo abraza el globo y entra hasta su surco; luego la mejilla vuelve a salir, despacio. Iba liso del ojo al moflete."""
    xs = np.arange(0.0150, 0.0490, 0.0005)
    filo = np.interp(xs, *(np.array(FILO_BAJO).T / 1000))
    for w in cuerpo.data.vertices:
        x, z = abs(w.co.x), w.co.z - m.ojo.z
        if not (0.0150 < x < 0.0485 and -0.024 < z < 0.0 and w.co.y < m.ojo.y + 0.012):
            continue
        alto, hunde = (float(c) for c in surco_bajo(x))
        q = z - alto
        sube = max(float(np.interp(x, xs, filo)) - alto - 0.0010, 0.0015)
        valle = 1 - (v.suave(0.0, 0.78 * sube, q) if q > 0 else v.suave(0.0, 0.0090, -q))
        raya = math.exp(-((q / 0.0011) ** 2))
        if w.co.y - m.fondo(x, w.co.z) < 0.002:
            w.co.y += hunde * (0.80 * valle + 0.20 * raya)
    cuerpo.data.update()


def poner_cara(cuerpo, rig, suyo):
    """La cara, medida de frente. Devuelve el centro de la cabeza."""
    base.quitar("eyebrow")  # Vienen en la piel del retrato.
    if suyo:
        moldear(cuerpo, rostro.Medidas(cuerpo), suyo)
    rostro.afinar_malla(cuerpo)
    guarda = rostro.textura_ojo, rostro.RADIO_OJO
    rostro.RADIO_OJO = RADIO_OJO
    rostro.textura_ojo = textura_ojo
    try:
        rostro.ojos(rig, separa=SUYO["SEPARA"], hunde=HONDO - 0.0018 if suyo else 0.0, radio=RADIO_OJO)
    finally:
        rostro.textura_ojo, rostro.RADIO_OJO = guarda
    parpados(cuerpo, rostro.Medidas(cuerpo))
    globos = next(o for o in bpy.data.objects if "low-poly" in o.name)
    delante, eje = min(w.co.y for w in globos.data.vertices), rostro.Medidas(cuerpo).ojo.x
    for w in globos.data.vertices:  # Hacia el lagrimal la carne llega hasta el borde: con el globo solo, quedaba un hueco negro.
        x = abs(w.co.x) - eje
        w.co.y = delante + (w.co.y - delante) * (1 - 0.55 * v.suave(0.0035, 0.0100, -x) - 0.08 * v.suave(0.0060, 0.0110, x))
    globos.data.update()
    parpado_bajo(cuerpo, rostro.Medidas(cuerpo))
    esquina(cuerpo, rostro.Medidas(cuerpo))
    rodete(cuerpo, rostro.Medidas(cuerpo))
    # Que no asome por la piel: fuera de la abertura, siempre por dentro.
    m = rostro.Medidas(cuerpo)
    xs, alto, bajo = m.parpados()
    for w in globos.data.vertices:
        x = abs(w.co.x)
        if not (xs[0] - 0.0005 < x < xs[-1] + 0.0005 and np.interp(x, xs, bajo) - 0.0004 < w.co.z < np.interp(x, xs, alto) + 0.0004):
            w.co.y = max(w.co.y, m.fondo(x, w.co.z) + 0.0009)
    globos.data.update()
    if suyo:
        principe.achatar(cuerpo, rostro.Medidas(cuerpo))
    for _ in range(2):
        rostro.cerrar_boca(cuerpo, rostro.Medidas(cuerpo))
    if suyo:
        por_el_lado(cuerpo, rostro.Medidas(cuerpo), suyo)
    return cortesano.craneo(cuerpo)


def por_el_lado(cuerpo, m, suyo):
    """Dónde cae en la foto de lado cada punto de la cara, con la hondura que tiene de verdad en la malla. Los de la oreja y el cuello, a mano."""
    d, (k, cero) = suyo.lado, suyo.perfil_foto
    borde = {454, 323, 361, 288, 397, 365, 379, 378, 400, 377, 152}
    puntos = []
    for i, _, px, py in suyo.fondo:
        x, z = suyo.meta[int(i)]
        y = m.fondo(x, m.ojo.z + z) - m.ojo.y
        if y < 0.09 and math.hypot((x - m.ojo.x) / 0.0150, z / 0.0080) >= 1:
            puntos.append(((y, cero[1] - py * k if int(i) in borde else z), (px, py)))
    mano = [(p, q) for p, q in zip(d["malla"], d["foto"]) if p[0] > 0.060 or p[1] < -0.13]
    puntos = mano + puntos + list(zip(*(np.atleast_2d(q) for q in suyo.papada)))
    d["malla"], d["foto"] = (np.array([q[j] for q in puntos], float) for j in (0, 1))


def pestañas(medidas):
    """Pelo a pelo, cortas y hacia delante: las de serie miraban al techo y de lejos hacían una raya."""
    o = next(o for o in bpy.data.objects if "eyelash" in o.name)
    azar = np.random.default_rng(5)
    xs, alto, bajo = medidas.parpados()
    puntos, caras = [], []
    for arriba, cuantas in ((True, 74), (False, 26)):
        for k in range(cuantas):
            u = (k + azar.uniform(0.1, 0.9)) / cuantas
            u = 0.08 + 0.89 * u ** 0.85 if arriba else 0.30 + 0.66 * u
            x = xs[0] + u * (xs[-1] - xs[0])
            z = float(np.interp(x, xs, alto if arriba else bajo)) + (0.0002 if arriba else -0.0003)
            largo = (0.0022 + 0.0016 * u) * azar.uniform(0.7, 1.1) if arriba else (0.0012 + 0.0009 * u) * azar.uniform(0.5, 1.1)
            grueso = 0.00011 if arriba else 0.000032
            abre = -0.30 + 1.05 * u + azar.normal(0, 0.12)
            z -= 0.0 if arriba else 0.0006
            raiz = np.array((x, min(medidas.fondo(x, z - q) for q in ((0,) if arriba else (0, 0.0005, 0.0010))) + (0.0002 if arriba else 0.0), z))  # Las de abajo, del canto.
            for lado in (-1, 1):
                n, pasos = len(puntos), 5
                for i in range(pasos):
                    t = i / (pasos - 1)
                    sube = -0.22 * t + 0.42 * t * t if arriba else -0.75 * t + 0.10 * t * t
                    p = raiz + largo * np.array((abre * t, -(0.95 * t - 0.15 * t * t) * (1 if arriba else 0.55), sube))
                    ancho = grueso * (1 - 0.9 * t**1.5)
                    for q in (-1, 1):
                        puntos.append(((p[0] + q * ancho) * lado, p[1], p[2] + q * ancho * 0.4))
                caras += [(n + 2 * i, n + 2 * i + 1, n + 2 * i + 3, n + 2 * i + 2) for i in range(pasos - 1)]
    malla = bpy.data.meshes.new("pestañas")
    malla.from_pydata(puntos, [], caras)
    vieja = bpy.data.materials.get("miying.eyelashes02")
    if vieja:  # El juego la busca por el nombre exacto, sin «.001».
        vieja.name = "de-serie"
    malla.materials.append(v.material("miying.eyelashes02", None, 0.8, (0.016, 0.012, 0.012)))
    malla.uv_layers.new(name="UVMap").data.foreach_set("uv", np.full(len(malla.loops) * 2, 0.5, np.float32))
    o.data = malla
    o.vertex_groups.clear()
    o.vertex_groups.new(name=v.H + "Head").add(range(len(puntos)), 1.0, "REPLACE")


def su_retrato():
    s = retrato.Retrato("miying")
    datos = json.loads((retrato.CARPETA / "miying.json").read_text())
    s.perfil_foto = datos["de_lado"][0], tuple(datos["de_lado"][1])
    s.papada = datos["papada"]
    s.silueta, s.de_frente = datos["silueta"], datos["frente"]
    return s


def camara(tam=1024):
    e = bpy.context.scene
    cam = bpy.data.objects.new("camara", bpy.data.cameras.new("camara"))
    e.collection.objects.link(cam)
    e.camera, cam.data.type = cam, "ORTHO"

    def pon(desde, mira, ancho, ruta):
        cam.data.ortho_scale, cam.location = ancho, desde
        cam.rotation_euler = (Vector(mira) - Vector(desde)).to_track_quat("-Z", "Y").to_euler()
        e.render.resolution_x, e.render.resolution_y = tam if isinstance(tam, tuple) else (tam, tam)
        e.render.filepath = os.path.abspath(ruta)
        bpy.ops.render.render(write_still=True)

    return pon


def medir(carpeta):
    """La cabeza de serie con sus ojos, sin amoldar."""
    cuerpo, rig = humana()
    rig.data.pose_position = "REST"
    bpy.context.view_layer.update()
    centro = poner_cara(cuerpo, rig, None)
    m = rostro.Medidas(cuerpo)
    print("MED", m.ojo[:], m.boca, m.nariz, m.barbilla, m.semiboca)
    rostro.hornear(cuerpo, m, base.TONO, [Vector((0, -0.04, 1.60))], (centro, Vector((0, 0.36, 0.93)).normalized()), np.array((0.02, 0.015, 0.012)))
    base.quitar("teeth")
    base.estudio()
    z, y = m.ojo.z, m.ojo.y + 0.075
    camara(900)((0, -1.1, z - 0.03), (0, 0, z - 0.03), 0.30, f"{carpeta}/serie-frente.png")
    camara(1000)((-1.1, y, z - 0.02), (0, y, z - 0.02), 0.30, f"{carpeta}/serie-lado.png")


# --- La piel -----------------------------------------------------------------
# Va muy empolvada, más que en el retrato: de su piel se guarda el dibujo (poros, lunares, sombras) y se cambia el tono de fondo.
POLVO = rostro.lineal(189, 147, 131)  # Muy pálida, pero con más claro que esto el sol del juego la dejaba en blanco y sin poros.
CUELLO = rostro.lineal(190, 149, 131)
MANOS = rostro.lineal(200, 160, 144)  # En las manos va mucho menos empolvada, como en el dibujo.
PELO = (0.0120, 0.0095, 0.0095)
ANCHO = 0.24  # Su frente es alta: con los 20 cm de los demás, el nacimiento del pelo quedaba fuera del lienzo.
# El nacimiento del pelo, algo por dentro de donde se ve: de frente (ancho, alto) y de lado (hondura, alto), en milímetros desde los ojos.
RAICES = ((0, 90), (20, 88.5), (40, 80), (55, 65)), ((36, 52), (42, 34), (52, 18), (66, 16), (84, 17), (108, 18), (120, 6), (128, -4), (138, -12))


def empolvar(color, media, polvo=POLVO):
    """El polvo tapa el tono y deja pasar el dibujo; en lo oscuro (cejas, pestañas, rabillo, labios) no agarra."""
    luz = color.mean(-1)
    agarra = rostro.suave(0.30, 0.85, luz / media.mean())[..., None]
    rojo = (color[..., 0] - color[..., 1]) / np.maximum(color[..., 0], 0.02)
    labio = rostro.suave(0.42, 0.56, rojo)[..., None]
    k = polvo / media
    return (color * (k * agarra + (0.40 + 0.42 * k) * np.array((1.10, 0.97, 0.88), np.float32) * (1 - agarra)) * (1 - labio) + color * np.array((1.02, 0.66, 0.66), np.float32) * labio).astype(np.float32)


# Dónde caen los rasgos en el retrato ya puesto sobre la cara, en milímetros desde el centro y desde los ojos: el surco de cada aleta (alto, izquierda, derecha),
# el borde de los párpados y la unión de los labios (ancho, alto). `casar` los lleva a donde están en la malla.
SURCO = ((-30, 15.3, 12.8), (-32, 16.2, 14.0), (-34, 17.0, 15.0), (-36, 17.8, 15.8), (-38, 18.3, 16.2), (-40, 18.7, 16.5), (-42, 18.7, 16.4), (-44, 18.1, 15.9), (-46, 16.6, 14.2))
PESTAÑA = ((16.5, -5.2), (19, -2.7), (22, -0.4), (25, 1.7), (28, 2.8), (31, 3.2), (35, 3.4), (40, 2.7), (43.5, 1.5))
OJERA = ((16.5, -5.6), (20, -5.2), (25, -5.3), (30, -5.2), (35, -4.7), (40, -3.2), (43.5, -1.1))
LABIOS = ((0, -68.2), (5, -67.5), (10, -67.8), (15, -68.2), (20, -69.0))


def casar(capas, medidas, X, Z):
    """El retrato, encajado en la malla: el surco de la nariz salía dos veces, el de la foto por fuera del modelado, y lo mismo el borde de los párpados."""
    suave, lado, ojo = rostro.suave, rostro.LADO, medidas.ojo.z
    A, alto = np.abs(X), Z - ojo
    dx, dz = np.zeros((lado, lado), np.float32), np.zeros((lado, lado), np.float32)
    # La nariz: donde acaba la pared de la aleta.
    zs, izq, der = np.array(SURCO).T / 1000
    for s, foto in ((-1, izq), (1, der)):
        pie = []
        for z in zs:
            xs = np.arange(0.0105, 0.0205, 0.0002)
            hondo = np.array([medidas.fondo(s * x, ojo + z) for x in xs])
            baja = np.gradient(hondo, 0.0002)
            k = int(np.argmax(baja))
            fuera = next((i for i in range(k, len(xs)) if baja[i] < max(1.6, 0.5 * baja[k])), k)
            pie.append(xs[fuera] if baja[k] > 1.4 else np.nan)
        pie = np.array(pie)
        falta = foto - pie
        vale = ~np.isnan(falta)
        falta = np.interp(-zs, -zs[vale], falta[vale])
        falta = np.convolve(np.pad(falta, 1, mode="edge"), (0.25, 0.5, 0.25), "valid")
        print("SURCO", s, "sobra (mm)", (falta * 1000).round(1))
        cuanto = np.interp(-alto, -zs, falta) * suave(-0.022, -0.030, alto) * suave(-0.052, -0.045, alto)
        eje = np.interp(-alto, -zs, foto - falta)
        q = X * s - eje
        dx += (s * cuanto * np.where(q < 0, suave(-0.0085, 0.0, q), suave(0.0100, 0.0, q)) * (X * s > 0)).astype(np.float32)
    # Los párpados: el borde de cada uno, y lo de alrededor detrás.
    px, arriba, abajo = medidas.parpados()
    px, arriba, abajo = np.array(px), np.array(arriba) - ojo, np.array(abajo) - ojo
    fx, fa = np.array(PESTAÑA).T / 1000
    bx, fb = np.array(OJERA).T / 1000
    ga, gb = np.interp(A, px, arriba), np.interp(A, px, abajo)
    sa, sb = np.interp(A, fx, fa) - ga, np.interp(A, bx, fb) - gb
    t = np.clip((alto - gb) / np.maximum(ga - gb, 1e-4), 0, 1)
    ojos = suave(0.0125, 0.0165, A) * suave(0.0520, 0.0440, A)
    dz += ((sa * t + sb * (1 - t)) * suave(0.0150, 0.0, alto - ga) * suave(0.0075, 0.0, gb - alto) * ojos).astype(np.float32)
    # Y la unión de los labios.
    lx, linea = medidas.linea_boca()
    g = np.interp(X, lx, np.array(linea) - ojo)
    q = alto - g
    dz += ((np.interp(A, *(np.array(LABIOS).T / 1000)) - g) * np.where(q > 0, suave(0.0075, 0.0, q), suave(-0.0075, 0.0, q)) * suave(0.0235, 0.0195, A)).astype(np.float32)
    por = lado / rostro.ANCHO
    i, j = np.meshgrid(np.arange(lado, dtype=np.float32), np.arange(lado, dtype=np.float32))
    lee = lambda c: retrato._leer(c, i + dx * por, j + dz * por).astype(np.float32)
    return [lee(c) if c.ndim == 3 else lee(np.broadcast_to(c, (lado, lado))[..., None])[..., 0] for c in capas]


def piel(suyo):
    pinta = retrato.pintar(suyo, TONO, aclara=0.55, frente=0.45, pelo=True)

    def lienzo_de(medidas, base_):
        centro_z, color, *resto = pinta(medidas, base_)
        lado, media, suave = rostro.LADO, suyo.media, rostro.suave
        X = ((np.arange(lado) + 0.5) / lado - 0.5) * rostro.ANCHO
        Z = (centro_z + X)[:, None].astype(np.float32)
        X = X[None].astype(np.float32)
        A, alto = np.abs(X), Z - medidas.ojo.z
        color, resto[0], resto[1] = casar((color, resto[0], resto[1]), medidas, X, Z)
        color = retrato.avivar(color, media, np.random.default_rng(8), 0.25, pecas=0)
        luz = color.mean(-1)
        # La sombra que trae la foto junto a la mandíbula y en los lados: ya la pone el juego.
        rasgos = np.maximum(suave(0.058, 0.050, A) * suave(-0.026, -0.020, alto), suave(0.032, 0.026, A) * suave(medidas.boca - 0.022, medidas.boca - 0.016, Z))
        sube = np.clip(0.96 * media.mean() / np.maximum(retrato._borrar(luz, 0.005), 0.02), 1, 2.0)
        color = color * (1 + (sube - 1) * (1 - rasgos))[..., None]
        # El surco de la nariz ya lo hacen la malla y la luz: del de la foto, solo un resto.
        aleta = suave(0.0105, 0.0135, A) * suave(0.0235, 0.0200, A) * suave(-0.024, -0.030, alto) * suave(-0.0535, -0.0490, alto)
        color = levantar(color, aleta, 0.35)
        color = color + (color.mean(-1, keepdims=True) * media / media.mean() - color) * (0.75 * aleta)[..., None]  # Y sin lo encarnado.
        color = empolvar(color, media)
        color = rabillo(color, A, alto)
        ojera = np.exp(-(((A - 0.030) / 0.0175) ** 4)) * suave(-0.0065, -0.0090, alto) * suave(-0.024, -0.016, alto)
        color = levantar(color, ojera, 0.20)
        color = color * (1 + 0.12 * np.exp(-(((A - 0.037) / 0.022) ** 4)) * suave(-0.0065, -0.0110, alto) * suave(-0.026, -0.016, alto))[..., None]
        cerco = np.exp(-(((A - 0.034) / 0.024) ** 4)) * np.exp(-(((alto + 0.002) / 0.019) ** 4)) * suave(0.20, 0.45, color.mean(-1) / media.mean())
        gris = color.mean(-1, keepdims=True) * np.array((1.26, 0.90, 0.84), np.float32)
        color = color + (gris - color) * (0.40 * cerco)[..., None]  # Empolvada: ni ojeras ni el párpado anaranjado.
        # Dentro del ojo, carne: donde el párpado no llega a tapar, asomaba el blanco de la foto como un filo azulado.
        xs, alto_p, bajo_p = medidas.parpados()
        arriba_, abajo_ = np.interp(A, xs, alto_p), np.interp(A, xs, bajo_p)
        hueco = suave(-0.0002, 0.0005, Z - abajo_) * suave(-0.0002, 0.0005, arriba_ - Z) * (A > xs[0] - 0.001) * (A < xs[-1] + 0.0005)
        color = color * (1 - hueco[..., None]) + rostro.lineal(150, 104, 96) * hueco[..., None]
        # El párpado de abajo: la raya de agua en el canto y, hasta el surco, la sombra suave del retrato.
        linde, hunde = surco_bajo(A)
        en_ojo = suave(0.0165, 0.0195, A) * suave(0.0430, 0.0405, A)
        canto = suave(-0.0010, -0.0006, Z - abajo_) * suave(0.0004, 0.0, Z - abajo_) * en_ojo
        color = color * (1 - 0.55 * canto[..., None]) + rostro.lineal(214, 164, 154) * 0.55 * canto[..., None]
        fuerza = np.clip(hunde / 0.0014, 0, 1)
        sombra = fuerza * (suave(-0.0030, 0.0006, alto - linde) * suave(0.0002, -0.0014, Z - abajo_) * 0.15 + 0.08 * np.exp(-(((alto - linde) / 0.0013) ** 2)))
        color = color * (1 - sombra[..., None] * np.array((1.0, 0.95, 0.80), np.float32))
        # La unión de los labios, en sombra: el borde brillaba a puntitos.
        junta = np.exp(-((Z - medidas.boca + 0.0002) / 0.0014) ** 2) * suave(medidas.semiboca + 0.0005, medidas.semiboca - 0.005, A)
        color = levantar(color, np.exp(-(((A - medidas.semiboca - 0.0015) / 0.0042) ** 4)) * np.exp(-(((Z - medidas.boca + 0.0015) / 0.0042) ** 4)))
        color = color * (1 - 0.75 * junta)[..., None]
        resto[0] = np.clip(resto[0] + 0.06, 0, 1) * (1 - junta) + junta  # El polvo mata el brillo.
        color = igualar(color, A, alto, medidas)
        color = nacimiento(suyo, color, A * np.sign(X), alto)
        cara = SimpleNamespace(X=X, Z=Z)
        borde = suave(0.094, 0.070, A) * suave(medidas.barbilla - 0.020, medidas.barbilla - 0.002, Z) * suave(0.094, 0.084, alto)
        borde = borde * np.maximum(suave(0.02, 0.45, retrato._dentro(suyo, cara, medidas, 0.30)), suave(-0.015, 0.0, alto))
        return centro_z, color.astype(np.float32), *resto[:-1], borde

    return lienzo_de


def igualar(color, A, alto, medidas, cuanto=0.85):
    """Las manchas anchas de la foto (grises en la sien y bajo el ojo), al tono del polvo; los poros, los lunares y los rasgos se quedan."""
    suave, boca = rostro.suave, medidas.boca - medidas.ojo.z
    fuera = lambda cx, cz, a, b: suave(1.0, 1.4, np.hypot((A - cx) / a, (alto - cz) / b))
    vale = fuera(0.034, 0.006, 0.022, 0.022) * fuera(0.0, boca, 0.027, 0.013) * fuera(0.0, -0.030, 0.018, 0.012) * suave(0.35, 0.60, color.mean(-1) / POLVO.mean())
    peso = np.maximum(retrato._borrar(vale.astype(np.float32), 0.008), 0.02)
    ancha = np.dstack([retrato._borrar((color[..., k] * vale).astype(np.float32), 0.008) / peso for k in range(3)])
    ajusta = np.clip(POLVO / np.maximum(ancha, 0.02), 0.75, 1.6) ** cuanto
    vale = retrato._borrar(vale.astype(np.float32), 0.003)[..., None] * suave(0.05, 0.4, peso)[..., None]
    return (color * (1 + (ajusta - 1) * vale)).astype(np.float32)


def levantar(color, donde, deja=0.45):
    """Quita sombra a una zona, sin borrarle los poros."""
    luz = color.mean(-1)
    claro = retrato._borrar(np.maximum(luz, retrato._borrar(luz, 0.010)), 0.006)
    sube = np.clip(claro / np.maximum(luz, 0.02), 1, 2.5)
    return color * (1 + (sube - 1) * (1 - deja) * donde)[..., None]


# El trazo del ojo, en milímetros desde el centro de la cara y desde el iris: (ancho, alto, grueso). Sigue el párpado y sale en punta hacia la sien.
TRAZO = ((19.0, -2.9, 0.25), (22.9, -0.3, 0.45), (27.4, 0.8, 0.60), (32.0, 1.35, 0.75), (36.4, 1.5, 0.90), (40.0, 1.4, 1.10), (42.5, 1.45, 1.25), (44.5, 2.05, 1.10), (46.5, 3.1, 0.80), (48.8, 4.6, 0.42), (51.6, 6.6, 0.08))


def rabillo(color, A, alto):
    """El del retrato, al bajar el párpado, se quedaba en un borrón: se tapa con la piel de alrededor y se vuelve a trazar, fino y difuminado por arriba.
    Aclararlo no basta: el resto quedaba por debajo del nuevo, y eran dos rabillos."""
    suave = rostro.suave
    entra = 0.0080 * suave(0.0012, 0.0045, alto)  # Por encima del trazo, poco a poco: de golpe, el humo del párpado acababa en un corte recto.
    bajo = 0.0030 * suave(0.0006, -0.0006, alto)
    borron = suave(0.0425 - 0.4 * entra - bajo, 0.0445 + entra - bajo, A) * suave(0.0565, 0.0525, A) * suave(-0.0075, -0.0035, alto) * suave(0.0125, 0.0085, alto)
    borron = np.maximum(borron, suave(0.031, 0.038, A) * suave(0.0565, 0.0525, A) * suave(-0.0125, -0.0085, alto) * suave(-0.0005, -0.0015, alto)).astype(np.float32)
    libre = (1 - suave(0.0, 0.3, borron)) * suave(0.35, 0.60, color.mean(-1) / POLVO.mean())
    lleva = np.maximum(retrato._borrar(libre.astype(np.float32), 0.0075), 1e-3)
    lisa = np.dstack([retrato._borrar((color[..., k] * libre).astype(np.float32), 0.0075) / lleva for k in range(3)])
    color = color * (1 - borron[..., None]) + lisa * borron[..., None]
    x, z = A * 1000, alto * 1000
    xs, zs, gs = zip(*TRAZO)
    eje, grueso = np.interp(x, xs, zs), np.interp(x, xs, gs)
    d = (z - eje) * 0.90
    dentro = suave(xs[0] - 1, xs[0] + 3, x) * suave(xs[-1] + 0.2, xs[-1] - 1.5, x)
    linea = np.where(d > 0, suave(grueso * 0.55 + 0.28, grueso * 0.30, d), suave(grueso * 0.5 + 0.34, grueso * 0.30, -d)) * dentro
    sombra = 0.55 * suave(5.6, 0.0, d) * suave(-0.6, 0.0, d) * suave(33, 43, x) * suave(54, 47, x)  # El humo de encima.
    color = color * (1 - sombra[..., None] * np.array((0.90, 1.0, 1.0), np.float32))
    color = color * (1 - 0.13 * np.exp(-(((x - 46) / 6.5) ** 2) - ((z + 1.5) / 4.5) ** 2)[..., None] * np.array((0.8, 1.0, 1.0), np.float32))  # Tapada sin más, quedaba como un corrector.
    k = (0.98 * linea * (0.85 + 0.15 * suave(51, 46, x)))[..., None]
    return (color * (1 - k) + rostro.lineal(20, 15, 15) * k).astype(np.float32)


def nacimiento(suyo, color, X, alto):
    """El pelo que nace en la frente, tal como está en el retrato: pelo a pelo, con sus pelitos."""
    foto = suyo.imagen()
    k, (cx, cy) = suyo.de_frente
    x, y = np.broadcast_arrays(X / k + cx, cy - (alto + 0.0030) / k)  # Algo más abajo: entre estos pelos y los del dibujo de la cara quedaba una franja de piel
    luz = retrato._leer(foto, x, y).mean(-1)
    claro = retrato._borrar(np.maximum(luz, suyo.media.mean() * 0.6).astype(np.float32), 0.004)
    pelo = rostro.suave(0.84, 0.12, luz / np.maximum(claro, 0.55 * suyo.media.mean())) * rostro.suave(0.034, 0.042, alto + 0.25 * np.maximum(np.abs(X) - 0.045, 0))
    pelo = pelo * rostro.suave(-0.002, 0.010, y * k)
    return color * (1 - pelo[..., None]) + np.array(PELO, np.float32) * 1.6 * pelo[..., None]


def de_lado(suyo, cuerpo, medidas):
    """La piel de lado, con el pelo que nace en la sien. En el cuello, lo que le toca a cada vértice se reparte entre sus vecinos: si no, el borde salía en sierra."""
    color, datos, vale, sitios = retrato.de_perfil(suyo, cuerpo, medidas, 1.0, 0.45)
    luz, suave = color.mean(-1), rostro.suave
    sube = suyo.media.mean() / np.maximum(retrato._borrar(luz, 0.010 * rostro.ANCHO / retrato.ANCHO_LADO), 0.02)
    color = color * (np.clip(sube, 1, 1.5) ** (0.8 * suave(2.2, 1.5, sube)))[..., None].astype(np.float32)
    n = color.shape[0]
    alto = (((np.arange(n) + 0.5) / n - 0.5) * retrato.ANCHO_LADO - 0.02)[:, None, None]
    baja = suave(-0.095, -0.135, alto)
    color = empolvar(color, suyo.media, POLVO * (1 - baja) + CUELLO * baja)
    # La patilla y los pelos de la nuca de la foto no son de este peinado: bajo la orilla de su pelo, piel.
    hondo = (((np.arange(n) + 0.5) / n - 0.5) * retrato.ANCHO_LADO + 0.075)[None]
    orilla = np.interp(hondo - 0.0045 * suave(0.060, 0.045, hondo), *zip(*[(y, z) for y, z in cascada.SIEN[:8]], (0.104, -0.085), (0.118, -0.095)))
    # En la sien, algo más atrás: por delante del paño asomaba una mancha gris de pelo pintado.
    blando = 0.010 * suave(0.098, 0.108, hondo)  # En la nuca la mancha de pelo acababa en un corte recto.
    metros = lambda a, r: retrato._borrar(a.astype(np.float32), r * rostro.ANCHO / retrato.ANCHO_LADO)
    oreja = suave(1.12, 1.0, np.hypot((hondo - 0.092) / 0.027, (alto[..., 0] + 0.018) / 0.038))
    baja_ = 0.009 + 0.006 * suave(0.004, -0.008, alto[..., 0])  # Bajo el rabillo del ojo la patilla de la foto llega más adelante.
    limpia = suave(0.007 + blando, 0.001 - blando, alto[..., 0] - orilla) * suave(0.032 - baja_, 0.040 - baja_, hondo) * (1 - oreja)
    luz = color.mean(-1)
    clara = suave(0.80, 0.95, luz / np.maximum(metros(luz, 0.010), 0.02)) * suave(0.35, 0.60, luz / luz[vale > 0.9].mean())
    tono = np.median(color[(clara > 0.9) & (vale > 0.9)], axis=0)
    lisa = np.dstack([(metros(color[..., k] * clara, 0.006) + 0.05 * tono[k]) / (np.maximum(metros(clara, 0.006), 0) + 0.05) for k in range(3)])
    k = (0.94 * limpia)[..., None]  # Entera: si solo se tapaba lo oscuro, entre pelo y pelo quedaban manchas claras.
    color = color * (1 - k) + lisa * k
    datos = np.array(datos)
    datos[..., 1] = 0.5 + (datos[..., 1] - 0.5) * (1 - 0.75 * limpia)
    s = np.array(sitios, float)
    e = np.array([a.vertices[:] for a in cuerpo.data.edges])
    n = np.maximum(np.bincount(e.ravel(), minlength=len(s)), 1)
    cuello = np.array([suave(medidas.barbilla + 0.004, medidas.barbilla - 0.012, w.co.z) for w in cuerpo.data.vertices])
    for j in (0, 2):
        k = s[:, j].copy()
        for _ in range(40):
            suma = np.bincount(e[:, 0], k[e[:, 1]], len(s)) + np.bincount(e[:, 1], k[e[:, 0]], len(s))
            k = 0.4 * k + 0.6 * suma / n
        s[:, j] = s[:, j] * (1 - cuello) + k * cuello
    return color.astype(np.float32), datos, vale, [tuple(q) for q in s]


def raices(cuerpo, medidas):
    piel_, ojo = v.arbol(cuerpo), medidas.ojo
    salen = []
    for s in (1, -1):
        for x, z in RAICES[0]:
            salen.append(piel_.ray_cast(Vector((s * x / 1000, -0.6, ojo.z + z / 1000)), Vector((0, 1, 0)))[0])
        for y, z in RAICES[1]:
            salen.append(piel_.ray_cast(Vector((s * 0.5, ojo.y + y / 1000, ojo.z + z / 1000)), Vector((-s, 0, 0)))[0])
    salen = [p for p in salen if p]
    return [a.lerp(b, t) for a, b in zip(salen, salen[1:]) if (a - b).length < 0.06 for t in (0, 0.25, 0.5, 0.75)] + salen


def hornear(cuerpo, rig, suyo, centro, manos=False):
    medidas = rostro.Medidas(cuerpo)
    antes, rostro.ANCHO = rostro.ANCHO, ANCHO
    try:
        rostro.hornear(cuerpo, medidas, TONO, raices(cuerpo, medidas), (centro, Vector((0, 0.36, 0.93)).normalized()), np.array(PELO), piel(suyo), fuerza_relieve=0.75, sombra=0.97,
                       despeja=0.9, fotos=lambda: (CUELLO, (de_lado(suyo, cuerpo, medidas), *(sus_manos(suyo, cuerpo, rig) if manos else ()))))
    finally:
        rostro.ANCHO = antes
    return medidas


def sus_manos(suyo, cuerpo, rig):
    salida = []
    for palma in (True, False):
        color, *resto = retrato.de_manos(suyo, cuerpo, rig, palma=palma)
        salida.append(((color * MANOS / suyo.media).astype(np.float32), *resto))
    return salida


# --- Entera --------------------------------------------------------------------
def vestida():
    """Con su ropa puesta, aún con la cara de serie."""
    cuerpo, rig = humana()
    faisanes.vestir(cuerpo, rig)
    v.recortar_cuerpo(cuerpo, rig, 0.86)
    return cuerpo, rig


PIEZAS = ("tunica", "falda", "cuello", "puno", "faja", "joya", "zapato", "pelo", "lazo")


def rematar(cuerpo, rig):
    """La cara, el pelo, la piel y las animaciones."""
    rig.data.pose_position = "REST"  # La cara se mide y se pinta de frente.
    bpy.context.view_layer.update()
    suyo = su_retrato()
    serie = de_serie(cuerpo)
    centro = poner_cara(cuerpo, rig, suyo)
    alisar(cuerpo, serie, rostro.Medidas(cuerpo))
    seda = bpy.data.objects["tunica"].data.vertices
    como = [w.co.copy() for w in seda]
    ajuar.despegar_cuello(cuerpo, 0.0024)
    for w, p in zip(seda, como):  # Lo de Yun recoge la seda hasta 1,33 m, y aquí el pecho quedaba con un tajo: solo junto al cuello.
        w.co = p.lerp(w.co, float(rostro.suave(1.375, 1.395, p.z)))
    faisanes.cerrar_cuello(rig)
    m = rostro.Medidas(cuerpo)
    oreja = cascada.orejas(cuerpo, m.ojo)
    pestañas(m)
    hornear(cuerpo, rig, suyo, centro, manos=True)
    mats = {n: bpy.data.materials[n] for n in ("seda", "cuentas", "brocado")}
    cascada.peinar(cuerpo, rig, m.ojo, mats)
    afilar(cuerpo, m)
    juntar_labios(cuerpo, rostro.Medidas(cuerpo))
    alisar(cuerpo, serie, rostro.Medidas(cuerpo), oreja)
    quitar_tapado(cuerpo)
    menguar_manos(cuerpo, rig)
    base.quitar("teeth")  # La boca está cerrada: los dientes los pone el juego.
    rig.data.pose_position = "POSE"
    bpy.context.view_layer.update()
    for o in bpy.data.objects:  # Al unirlas, las piezas sin color propio quedarían en negro.
        if o.type == "MESH" and "mechon" not in o.data.color_attributes and o != cuerpo:
            capa = o.data.color_attributes.new("mechon", "FLOAT_COLOR", "POINT")
            capa.data.foreach_set("color", np.ones(len(o.data.vertices) * 4, np.float32))
    base.juntar("vestuario", PIEZAS)
    encoger()
    for a in [a for a in bpy.data.actions if a.name in ("Andar", "Correr", "Reposo", "Vestirse")]:  # Las de coser son de antes de menguar las manos.
        bpy.data.actions.remove(a)
    acciones = faisanes.animar(rig)
    asentar(rig, acciones["Reposo"])
    m = rostro.Medidas(cuerpo)  # Para src/boca.ts.
    print(f"BOCA y {m.boca:.4f}, z {-m.fondo(0, m.boca):.4f}, comisura {m.semiboca:.4f}, nariz {m.nariz:.4f}, barbilla {m.barbilla:.4f}")
    for o in bpy.data.objects:
        if o.type == "MESH":
            print("MALLA", o.name, sum(len(p.vertices) - 2 for p in o.data.polygons), [q.name for q in o.data.materials])
    return acciones, m, suyo


def menguar_manos(cuerpo, rig, cuanto=0.86):
    """Las de serie le quedaban grandes: en el dibujo son pequeñas. Malla y huesos a la vez, desde la muñeca."""
    grupos = {g.index: g.name for g in cuerpo.vertex_groups}
    for lado in ("Left", "Right"):
        raiz = v.H + lado + "Hand"
        eje = rig.data.bones[raiz].head_local.copy()
        suyos = {i for i, n in grupos.items() if n.startswith(raiz)}
        for w in cuerpo.data.vertices:
            k = min(sum(g.weight for g in w.groups if g.group in suyos), 1)
            if k > 0:
                w.co = eje + (w.co - eje) * (1 - (1 - cuanto) * k)
        bpy.context.view_layer.objects.active = rig
        bpy.ops.object.mode_set(mode="EDIT")
        nuevos = {b.name: (eje + (b.head - eje) * cuanto, eje + (b.tail - eje) * cuanto) for b in rig.data.edit_bones if b.name.startswith(raiz)}
        for n, (a, b) in nuevos.items():
            rig.data.edit_bones[n].use_connect = False
        for n, (a, b) in nuevos.items():
            rig.data.edit_bones[n].head, rig.data.edit_bones[n].tail = a, b
        bpy.ops.object.mode_set(mode="OBJECT")
    cuerpo.data.update()


def quitar_tapado(cuerpo, hondo=0.018):
    """La piel que el cuello blanco tapa de sobra se quita: a trozos lo atravesaba, y hundirla hacía una bola en el cuello.
    Por delante no: en el pico del escote quedaba un agujero."""
    blancos = [bpy.data.objects[f"cuello-blanco-{q}"] for q in "RL"]
    tela = ropa.de_objetos(*blancos)
    arriba = [w.co.y for o in blancos for w in o.data.vertices if w.co.z > 1.455]
    eje = sum(arriba) / len(arriba)

    def tapa(p, sube):
        centro, d = Vector((0, eje, p.z + sube)), Vector((p.x, p.y - eje, 0)).normalized()
        return tela.ray_cast(centro + d * 0.14, -d, 0.13)[0] is not None

    bm = bmesh.new()
    bm.from_mesh(cuerpo.data)
    sobra = [w for w in bm.verts if 1.40 < w.co.z < 1.50 and abs(w.co.x) < 0.10 and w.co.y > eje - 0.045 and all(tapa(w.co, h) for h in np.linspace(0, hondo, 6))]
    print("CUELLO tapado", len(sobra))
    bmesh.ops.delete(bm, geom=sobra, context="VERTS")
    bm.to_mesh(cuerpo.data)
    bm.free()


def juntar_labios(cuerpo, m, cuanto=0.0004):
    """Un labio, apenas montado en el otro: entre los dos se veía una rendija clara."""
    xs, linea = m.linea_boca()
    for w in cuerpo.data.vertices:
        x, y = abs(w.co.x), w.co.y - m.fondo(0, m.boca)
        if x < m.semiboca and y < 0.03:
            d = w.co.z - float(np.interp(w.co.x, xs, linea))
            if abs(d) < 0.006:
                w.co.z -= math.copysign(cuanto, d) * v.suave(0.006, 0.0005, abs(d)) * v.suave(m.semiboca, m.semiboca - 0.004, x)
    cuerpo.data.update()


MANDIBULA = 0.065


def afilar(cuerpo, m):
    """La mandíbula y la barbilla, más estrechas y algo más cortas, como en el dibujo. Con la piel ya pintada, que se mueve con ella."""
    for w in cuerpo.data.vertices:
        y, z = w.co.y - m.ojo.y, w.co.z
        k = v.suave(m.nariz + 0.004, m.barbilla + 0.006, z) * v.suave(m.barbilla - 0.032, m.barbilla - 0.004, z) * v.suave(0.082, 0.045, y)
        # Por fuera, un óvalo: los pómulos y el lóbulo entran algo y la mandíbula no se hunde.
        x, alto = abs(w.co.x), z - m.ojo.z
        delante = v.suave(0.082, 0.045, y)
        hasta = delante + (v.suave(0.128, 0.112, y) - delante) * v.suave(-0.066, -0.050, alto)
        fuera = float(np.interp(alto, (m.barbilla - m.ojo.z - 0.034, m.barbilla - m.ojo.z, -0.075, -0.048, -0.028, -0.004), (0, 0.026, -0.012, -0.004, 0.010, 0))) * hasta
        w.co.x *= 1 - (0.050 * k + (fuera - 0.050 * k) * v.suave(0.024, 0.046, x))
        w.co.z += float(np.interp(z, (m.barbilla - 0.040, m.barbilla - 0.004, m.barbilla + 0.004, m.boca, m.nariz, m.nariz + 0.012, m.nariz + 0.034), (0, 0.0070, 0.0069, 0.0058, 0.0062, 0.0050, 0))) * v.suave(0.090, 0.050, y)
        # La nariz y la boca, algo más estrechas.
        w.co.x *= 1 - (0.07 * math.exp(-(((z - m.nariz - 0.003) / 0.012) ** 2)) * v.suave(0.026, 0.017, x) + 0.07 * math.exp(-(((z - m.boca) / 0.011) ** 2)) * v.suave(0.040, 0.022, x)) * v.suave(0.045, 0.025, y)
        # Y la mandíbula, llena: una sola curva de la oreja a la barbilla.
        w.co.x *= 1 + MANDIBULA * rostro.campana(alto + 0.070, 0.024) * v.suave(0.020, 0.048, x) * v.suave(0.105, 0.075, y)
    cuerpo.data.update()


def encoger(cuanto=0.055, cuello=Vector((0, -0.035, 1.470))):
    """La cabeza de serie es la de Yun; la de su dibujo es algo más pequeña para el mismo cuerpo. Todo a la vez: cara, ojos, pestañas y pelo."""
    for o in bpy.data.objects:
        if o.type == "MESH":
            for w in o.data.vertices:
                if w.co.z > 1.455:
                    w.co = cuello + (w.co - cuello) * (1 - cuanto * float(rostro.suave(1.455, 1.520, w.co.z)))
            o.data.update()


def asentar(rig, accion):
    """El dibujo de la seda, sin encogerse ni estirarse, con ella ya en pie."""
    rig.animation_data.action = accion
    bpy.context.scene.frame_set(0)
    o = bpy.data.objects["vestuario"]
    vista = o.evaluated_get(bpy.context.evaluated_depsgraph_get())
    malla = vista.to_mesh()
    puntos = [vista.matrix_world @ w.co for w in malla.vertices]
    vista.to_mesh_clear()
    sedas.DAMASCO = panos.DAMASCO = faisanes.TELA
    for material in ("seda", "falda"):
        panos.asentar(o, puntos, material)


def entera(args):
    trae = lambda n: args[args.index(n) + 1] if n in args else None
    if trae("--desde"):  # Con la ropa ya cosida en otra pasada, que es lo que más tarda.
        bpy.ops.wm.open_mainfile(filepath=os.path.abspath(trae("--desde")))
        cuerpo = next(o for o in bpy.data.objects if o.type == "MESH" and o.data.materials and o.data.materials[0].name.endswith(".body"))
        rig = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    else:
        cuerpo, rig = vestida()
    if trae("--vestida"):
        faisanes.animar(rig)
        bpy.ops.file.pack_all()
        bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(trae("--vestida")))
        return
    rematar(cuerpo, rig)
    if trae("--blend"):
        bpy.ops.file.pack_all()
        bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(trae("--blend")))
    if trae("--glb"):
        base.exportar(trae("--glb"), 4096, comprimir=True)


# --- Fotos de prueba ---------------------------------------------------------
def luz_de_retrato():
    e = bpy.context.scene
    base.estudio()
    e.view_settings.view_transform = "Standard"
    fondo = e.world.node_tree.nodes["Background"]
    fondo.inputs[0].default_value, fondo.inputs[1].default_value = (0.95, 0.97, 1, 1), 0.40
    e.render.film_transparent = True
    for o in [o for o in bpy.data.objects if o.type == "LIGHT"]:
        bpy.data.objects.remove(o, do_unlink=True)
    for p, w, t in (((-0.35, -1.7, 2.35), 13, 0.9), ((1.6, -0.9, 2.0), 6.5, 1.2)):
        d = bpy.data.lights.new("l", "AREA")
        d.energy, d.size = w, t
        o = bpy.data.objects.new("l", d)
        o.location = p
        o.rotation_euler = (Vector((0, -0.05, 1.56)) - o.location).to_track_quat("-Z", "Y").to_euler()
        e.collection.objects.link(o)


def como_en_los_retratos(suyo, medidas, carpeta, nombre="cara"):
    """Las tres fotos de su cara con el giro, el encuadre y la luz de los retratos."""
    luz_de_retrato()
    pon, ojo = camara(), medidas.ojo
    datos = json.loads((retrato.CARPETA / "miying.json").read_text())
    (kf, (cx, cy)), (kl, (xl, bl)), (gt, kt, xt, bt), gl = datos["frente"], datos["de_lado"], datos["tres"], datos["giro_lado"]
    for cual, giro, k, x, b in (("frente", 0, kf, cx, cy * kf), ("lado", gl, kl, xl, bl), ("tres", gt, kt, xt, bt)):
        g = math.radians(giro)
        mira = Vector((0, ojo.y, ojo.z + b - 512 * k)) + Vector((math.cos(g), math.sin(g), 0)) * ((512 - x) * k)
        pon(mira + Vector((math.sin(g), -math.cos(g), 0)) * 1.3, mira, 1024 * k, f"{carpeta}/{nombre}-{cual}.png")


def solo_cara(carpeta, mide=False):
    cuerpo, rig = humana()
    rig.data.pose_position = "REST"
    bpy.context.view_layer.update()
    suyo = su_retrato()
    guarda = principe.adelantar, principe.ahondar, principe.achatar
    if mide:  # El perfil sin adelantar, para saber cuánto falta.
        principe.adelantar = principe.ahondar = principe.achatar = lambda *a: None
    centro = poner_cara(cuerpo, rig, suyo)
    principe.adelantar, principe.ahondar, principe.achatar = guarda
    m = rostro.Medidas(cuerpo)
    print("MED", m.ojo[:], m.boca, m.nariz, m.barbilla, m.semiboca)
    dif = np.array([(z, m.fondo(0, m.ojo.z + z) - m.ojo.y - y) for z, y in suyo.silueta if z < 0.066])
    print("PERFIL mm", [(round(z * 1000), round(d * 1000, 1)) for z, d in dif[::5]])
    if mide:
        z, d = dif.T.copy()
        malo = (z > -0.014) & (z < 0.012)  # Ahí el contorno son las pestañas.
        d[malo] = np.interp(z[malo][::-1], z[~malo][::-1], d[~malo][::-1])[::-1]
        d[z < -0.100] = d[z >= -0.100][-1]
        d = np.convolve(np.pad(d, 3, mode="edge"), np.ones(7) / 7, "valid")
        ruta = retrato.CARPETA / "miying.json"
        datos = json.loads(ruta.read_text())
        datos["perfil"] = [[0.10, float(d[0]) * 0.4]] + [[round(float(a), 4), round(float(b), 5)] for a, b in zip(z, d)][::3] + [[-0.118, float(d[-1])], [-0.170, 0.0]]
        ruta.write_text(json.dumps(datos, separators=(",", ":")))
        return
    pestañas(m)
    hornear(cuerpo, rig, suyo, centro)
    base.quitar("teeth")
    bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(f"{carpeta}/cara.blend"), compress=False)
    como_en_los_retratos(suyo, m, carpeta)


if __name__ == "__main__":
    propios = sys.argv[sys.argv.index("--") + 1:]
    trae = lambda n: propios[propios.index(n) + 1] if n in propios else None
    if trae("--medir"):
        medir(trae("--medir"))
    elif "--perfil" in propios:
        solo_cara(None, True)
    elif "--solo-cara" in propios:
        solo_cara(trae("--capturas"))
    else:
        entera(propios)
