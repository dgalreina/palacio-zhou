"""Rostro pintado: malla fina, rasgos medidos sobre ella y una piel hecha de
capas (tono, rubor, sombras, cejas, labios) a mucha más resolución que la de
serie, con relieve de poros y brillo distinto en cada zona."""
import math
import os
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Vector, kdtree

import barba
import vestuario as v

LADO = int(os.environ.get("PIEL_LADO", 2048))  # Píxeles del lienzo y de las texturas finales.
ANCHO = 0.20  # Metros que abarca el lienzo, centrado en la cara.


def lineal(r, g, b):
    c = np.array([r, g, b], np.float32) / 255
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def suave(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


# Las cejas se sacaron de la referencia: cuánto oscurecen la piel, medido en anchos de
# ojo desde su comisura interior (a lo largo del ojo y hacia arriba). Primero la de
# su derecha y luego la de su izquierda.
CEJAS = Path(__file__).with_name("cejas.png")
CEJA_U, CEJA_V = (-0.45, 1.55), (0.30, 1.10)


def ceja_calcada(lado, u, v):
    """Lo que deja pasar la ceja en cada punto: 1 es piel limpia."""
    imagen = bpy.data.images.load(str(CEJAS), check_existing=True)
    imagen.colorspace_settings.name = "Non-Color"
    ancho, alto = imagen.size
    datos = np.empty(ancho * alto * 4, np.float32)
    imagen.pixels.foreach_get(datos)
    mitad = ancho // 2
    datos = datos.reshape(alto, ancho, 4)[:, :mitad, :3] if lado < 0 else datos.reshape(alto, ancho, 4)[:, mitad:, :3]
    x = (u - CEJA_U[0]) / (CEJA_U[1] - CEJA_U[0]) * mitad - 0.5
    y = (v - CEJA_V[0]) / (CEJA_V[1] - CEJA_V[0]) * alto - 0.5
    dentro = (x > 0) & (x < mitad - 1.01) & (y > 0) & (y < alto - 1.01)
    salida = np.ones(u.shape + (3,), np.float32)
    x, y = x[dentro], y[dentro]
    i, j = x.astype(int), y.astype(int)
    f, g = (x - i)[:, None], (y - j)[:, None]
    salida[dentro] = ((datos[j, i] * (1 - f) + datos[j, i + 1] * f) * (1 - g)
                      + (datos[j + 1, i] * (1 - f) + datos[j + 1, i + 1] * f) * g)
    return salida


def campana(d, ancho):
    return np.exp(-((d / ancho) ** 2))


def afinar_malla(cuerpo):
    """Una subdivisión: cara, cuello y manos sin aristas a la vista."""
    mod = cuerpo.modifiers.new("fina", "SUBSURF")
    mod.levels = mod.render_levels = 1
    with bpy.context.temp_override(object=cuerpo, active_object=cuerpo):
        while cuerpo.modifiers[0] != mod:
            bpy.ops.object.modifier_move_up(modifier="fina")
        bpy.ops.object.modifier_apply(modifier="fina")


class Medidas:
    """Dónde está cada rasgo, medido con rayos desde delante."""

    def __init__(self, cuerpo):
        self.piel = v.arbol(cuerpo)
        grupo = cuerpo.vertex_groups["lips"].index
        labio = [w.co for w in cuerpo.data.vertices for g in w.groups if g.group == grupo and g.weight > 0.5]
        self.boca = (min(p.z for p in labio) + max(p.z for p in labio)) / 2
        self.semiboca = max(p.x for p in labio)
        globos = next(o for o in bpy.data.objects if "low-poly" in o.name)
        ojos = [w.co for w in globos.data.vertices if w.co.x > 0]
        self.ojo = Vector([(min(p[k] for p in ojos) + max(p[k] for p in ojos)) / 2 for k in range(3)])
        self.globo = v.arbol(globos)
        punta = [(self.fondo(0, z), z) for z in np.arange(self.boca + 0.012, self.ojo.z - 0.008, 0.0005)]
        self.nariz = min(punta)[1]
        # Orificios: donde, bajando desde la punta, la superficie se hunde de golpe.
        self.narina = self.nariz - 0.010
        for z in np.arange(self.nariz, self.nariz - 0.018, -0.0003):
            if self.fondo(0.0068, z - 0.0009) - self.fondo(0.0068, z) > 0.0022:
                self.narina = float(z)
                break
        self.barbilla = min(w.co.z for w in cuerpo.data.vertices if abs(w.co.x) < 0.01 and w.co.y < self.fondo(0, self.boca) + 0.02
                            and w.co.z > self.boca - 0.07)

    def fondo(self, x, z, arbol=None):
        choque = (arbol or self.piel).ray_cast(Vector((x, -0.6, z)), Vector((0, 1, 0)), 1)[0]
        return choque.y if choque else 1.0

    def linea_boca(self):
        """Altura de la línea entre los labios: lo más hondo en cada columna."""
        xs = np.linspace(-self.semiboca * 0.92, self.semiboca * 0.92, 41)
        zs = np.arange(-0.007, 0.007, 0.0002) + self.boca
        linea = []
        for x in xs:
            y = np.array([self.fondo(x, z) for z in zs])
            # Lo hondo respecto a la recta que une los labios.
            recta = np.linspace(y[:4].mean(), y[-4:].mean(), len(y))
            hondo = np.clip(y - recta, 0, 0.006) ** 4
            linea.append((hondo * zs).sum() / hondo.sum() if hondo.sum() > 1e-15 else self.boca)
        linea = np.array(linea)
        linea = (linea + linea[::-1]) / 2
        return xs, np.convolve(np.pad(linea, 3, "edge"), np.ones(7) / 7, "valid")

    def parpados(self):
        """Borde de arriba y de abajo del ojo abierto, columna a columna."""
        xs, alto, bajo = [], [], []
        for x in np.arange(self.ojo.x - 0.022, self.ojo.x + 0.022, 0.0005):
            ve = [z for z in np.arange(self.ojo.z - 0.012, self.ojo.z + 0.012, 0.0003)
                  if self.fondo(x, z, self.globo) < self.fondo(x, z)]
            if len(ve) > 1:
                xs.append(x), alto.append(max(ve)), bajo.append(min(ve))
        suaviza = lambda a: np.convolve(np.pad(a, 2, "edge"), np.ones(5) / 5, "valid")
        return np.array(xs), suaviza(alto), suaviza(bajo)


RADIO_OJO = (0.0185, 0.0125, 0.0185)
IRIS = 0.0067


def textura_ojo(tinte=(1, 1), castaño=False):
    """Ojo de frente: blanco con sombra del párpado, iris con fibras y un reflejo. `castaño`: iris menor y más claro, con la pupila a la vista; «hondo», más parejo y sin aclararse por abajo, que al sol salía naranja."""
    n = 1024
    eje = ((np.arange(n) + 0.5) / n * 2 - 1) * RADIO_OJO[0]
    X, Z = np.meshgrid(eje, eje)
    Z = Z - 0.0006  # El párpado de arriba tapa parte del iris.
    r, ang = np.hypot(X, Z), np.arctan2(Z, X)
    azar = np.random.default_rng(7)
    img = np.broadcast_to(lineal(208, 194, 189), (n, n, 3)).astype(np.float32).copy()

    def capa(m, *rgb):
        m = np.clip(m, 0, 1)[..., None]
        img[:] = img * (1 - m) + lineal(*rgb) * m

    capa(0.75 * suave(0.0085, 0.0155, np.abs(X)), 196, 128, 120)  # Rosado hacia los lagrimales.
    hondo = castaño == "hondo"
    q = r / ((0.91 if hondo else 0.88) * IRIS if castaño else IRIS)
    fibras = sum(np.sin(ang * k + azar.uniform(0, 6)) for k in (23, 37, 58, 91)) / 4
    fondo, fibra, claro = ((44, 27, 19), (104, 66, 42), (146, 98, 62)) if castaño else ((34, 20, 17), (60, 37, 29), (104, 68, 50))
    if hondo:
        fondo, fibra, claro = (36, 25, 21), (80, 54, 43), (98, 69, 56)
    capa(suave(1.05, 0.90 if castaño else 0.95, q), *fondo)
    capa(suave(0.98, 0.72, q) * suave(0.30, 0.52, q) * (0.60 + 0.30 * fibras), *fibra)
    # Por abajo el iris se aclara: es lo que le da profundidad.
    capa((0.35 if hondo else 0.55) * suave(0.92, 0.70, q) * suave(0.36, 0.55, q) * suave(0.1, -0.9, Z / IRIS), *claro)
    capa(suave(0.46, 0.38, q), 5, 4, 5)
    capa((0.62 if castaño else 0.78) * suave(-0.0012, 0.0052, Z), 40, 22, 22)  # Sombra del párpado de arriba.
    img *= np.where(q < 1.02, *tinte)[..., None].astype(np.float32)
    brillo = 0.00075 if castaño else 0.00115
    capa(suave(brillo, 0.74 * brillo, np.hypot(X + 0.0020, Z - 0.0021)), 255, 255, 255)
    return img


# Ojo abierto: medio ancho, altura por encima y por debajo del eje, y cuánto sube el rabillo.
APERTURA = (0.0143, 0.0055, 0.0033, 0.0046)
SEPARA = 0.0050  # Cuánto se abren los ojos hacia fuera.


def ojos(rig, separa=SEPARA, tinte=(1, 1), radio=RADIO_OJO, hunde=0.0, castaño=False):
    """Cambia los ojos de MPFB por otros más anchos. `tinte` oscurece el iris y el blanco; `hunde` los mete en la cara."""
    viejo = next(o for o in bpy.data.objects if "low-poly" in o.name)
    p = [w.co for w in viejo.data.vertices if w.co.x > 0]
    centro = Vector([(min(q[k] for q in p) + max(q[k] for q in p)) / 2 for k in range(3)])
    frente = min(q.y for q in p)
    print(f"OJO centro {tuple(round(k, 4) for k in centro)}, radio {(max(q.x for q in p) - min(q.x for q in p)) / 2:.4f}")
    bpy.data.objects.remove(viejo, do_unlink=True)
    mat = v.material("ojo", v.imagen("ojo", textura_ojo(tinte, castaño)), 0.12)
    a, b, h = radio
    for lado, s in (("L", 1), ("R", -1)):
        c = Vector(((centro.x + separa) * s, frente + hunde + b, centro.z))
        puntos = [[c + Vector((a * math.sin(t) * math.cos(f), -b * math.cos(t), h * math.sin(t) * math.sin(f)))
                   for f in (2 * math.pi * j / 32 for j in range(32))]
                  for t in (0.002 + (math.pi / 2 - 0.002) * i / 14 for i in range(15))]
        vs, caras, _, ind = v.rejilla(puntos, lambda i, j: (0, 0), True, lambda i, j: 0)
        uv = [[((vs[k].x - c.x) / (2 * a) + 0.5, (vs[k].z - c.z) / (2 * h) + 0.5) for k in cara] for cara in caras]
        v.crear(f"low-poly-{lado}", rig, vs, caras, uv, [mat], ind, [{"Head": 1}] * len(vs))
    base = bpy.data.objects["low-poly-L"]
    with bpy.context.temp_override(active_object=base, object=base,
                                   selected_editable_objects=[base, bpy.data.objects["low-poly-R"]]):
        bpy.ops.object.join()
    for cara in base.data.polygons:
        if cara.normal.y > 0:
            cara.flip()
        cara.use_smooth = True


def rasgar_ojos(mallas, medidas, parpados, apertura=APERTURA, separa=SEPARA, radio=RADIO_OJO):
    """Lleva el borde de los párpados a una forma de almendra, y con él lo que lo rodea."""
    xs, alto, bajo = parpados  # Medidos con los ojos de serie, a los que ajusta la piel.
    dentro, fuera = float(xs[0]), float(xs[-1])
    medio, ancho = (dentro + fuera) / 2, fuera - dentro
    semi, arriba, abajo, rabillo = apertura
    print(f"PARPADOS ancho {ancho * 1000:.1f} mm, alto {(max(alto) - min(bajo)) * 1000:.1f} mm")
    a, b, h = radio
    delante = min(w.co.y for w in next(o for o in bpy.data.objects if "low-poly" in o.name).data.vertices)
    for malla in mallas:
        for w in malla.data.vertices:
            x, z, s = abs(w.co.x), w.co.z, math.copysign(1, w.co.x)
            if abs(z - medidas.ojo.z) > 0.03 or w.co.y > delante + 0.03 or not dentro - 0.02 < x < fuera + 0.02:
                continue
            u = (x - dentro) / ancho
            q = min(max(u, 0), 1)
            borde_a, borde_b = float(np.interp(x, xs, alto)), float(np.interp(x, xs, bajo))
            eje = medidas.ojo.z - 0.0008 + rabillo * (q - 0.4)
            meta_a = eje + arriba * math.sin(math.pi * min(max(q, 1e-4), 1 - 1e-4) ** 0.86) ** 0.72
            meta_b = eje - abajo * math.sin(math.pi * min(max(q, 1e-4), 1 - 1e-4) ** 1.2) ** 0.80
            fuera_x = max(dentro - x, x - fuera, 0)
            lado = float(campana(fuera_x, 0.008))
            if z >= borde_a:
                dz = (meta_a - borde_a) * v.suave(0.016, 0, z - borde_a)
            elif z <= borde_b:
                dz = (meta_b - borde_b) * v.suave(0.014, 0, borde_b - z)
            else:
                t = (z - borde_b) / max(borde_a - borde_b, 1e-5)
                dz = (meta_b - borde_b) * (1 - t) + (meta_a - borde_a) * t
            lejos = max(borde_b - z, z - borde_a, 0)
            estira = (2 * semi / ancho - 1) * v.suave(0.018, 0, lejos) * v.suave(0.016, 0.002, fuera_x)
            suelto = v.suave(0.018, 0, fuera_x) * v.suave(0.020, 0, lejos)
            nuevo = medio + (x - medio) * (1 + estira) if not fuera_x else x + math.copysign(semi - ancho / 2, x - medio) * suelto
            nuevo += separa * suelto
            w.co.x, w.co.z = nuevo * s, z + dz * lado
            # El párpado se apoya en el globo.
            dx, dzz = (nuevo - medidas.ojo.x) / a, (w.co.z - medidas.ojo.z) / h
            if dx * dx + dzz * dzz < 0.98:
                pared = delante + b * (1 - math.sqrt(1 - dx * dx - dzz * dzz))
                roce = v.suave(0.010, 0.002, lejos)
                if w.co.y > pared - 0.0011 and w.co.y < pared + 0.006:
                    w.co.y += (pared - 0.0011 - w.co.y) * roce


def perfilar(cuerpo, medidas):
    """Cara más estrecha, pómulo alto, mejilla hundida y mandíbula marcada."""
    ojo, nariz, boca = medidas.ojo, medidas.nariz, medidas.boca
    delante = medidas.fondo(0, nariz)
    # Tercio inferior más corto: baja la nariz, sube la boca y algo la barbilla.
    alturas = np.linspace(medidas.barbilla - 0.05, ojo.z + 0.01, 200)
    corre = np.interp(alturas, [medidas.barbilla - 0.04, medidas.barbilla, boca - 0.006, boca + 0.006, nariz - 0.011, nariz + 0.004, ojo.z - 0.008],
                      [0, 0.0025, 0.0036, 0.0036, -0.0026, -0.0026, 0])
    corre = np.convolve(np.pad(corre, 6, "edge"), np.ones(13) / 13, "valid")
    for w in cuerpo.data.vertices:
        x, y, z, s = abs(w.co.x), w.co.y, w.co.z, math.copysign(1, w.co.x)
        if x > 0.15 or z < medidas.barbilla - 0.05:
            continue
        cara = v.suave(medidas.barbilla - 0.045, medidas.barbilla - 0.005, z)
        # Se estrecha a partir del ojo, más cuanto más abajo.
        k = 0.05 + 0.08 * v.suave(ojo.z, boca, z)
        x = x - max(x - 0.028, 0) * k * cara
        g = lambda cx, cz, ax, az: float(campana(x - cx, ax) * campana(z - cz, az)) * v.suave(delante + 0.105, delante + 0.06, y)
        hundido = 0.0003 * g(0.047, boca + 0.014, 0.014, 0.017)
        x += 0.0016 * g(0.0125, nariz - 0.004, 0.006, 0.008)  # Aletas de la nariz.
        saliente = 0.0020 * g(0.050, nariz + 0.020, 0.013, 0.009) + 0.0016 * g(0.046, boca - 0.012, 0.012, 0.010)
        z += float(np.interp(z, alturas, corre)) * v.suave(delante + 0.085, delante + 0.045, y)
        w.co = Vector((x * s, y, z)) + w.normal * (saliente - hundido)


def esconder_pestañas(pestañas, medidas):
    """Pasado el rabillo, la tira de las pestañas se mete bajo la piel: si no, asoma como un parche gris."""
    fuera = float(medidas.parpados()[0][-1])
    for w in pestañas.data.vertices:
        hondo = v.suave(fuera, fuera + 0.0012, abs(w.co.x))
        if hondo > 0:
            w.co.y += max(medidas.fondo(w.co.x, w.co.z) + 0.0015 - w.co.y, 0) * hondo


# Hueso de la ceja y cuenca, en metros: altura sobre el ojo, distancia al centro, cuánto sale (o entra) y radios a lo ancho y a lo alto.
CUENCAS = (
    (0.0190, 0.034, 0.0034, 0.022, 0.0100),  # Hueso de la ceja: lo que más sale.
    (0.0180, 0.000, 0.0014, 0.014, 0.0100),  # Entrecejo.
    (0.0030, 0.000, -0.0022, 0.0080, 0.0085),  # Arranque de la nariz: el escalón del perfil.
    (0.0000, 0.032, -0.0050, 0.017, 0.0110),  # Cuenca: mete el ojo bajo la ceja.
    (0.0480, 0.000, -0.0018, 0.050, 0.0200),  # Frente menos abombada.
)
HUNDE_OJO = 0.0038  # Algo menos que la cuenca: si no, se ve el hueco tras el párpado.


def encuencar(mallas, medidas):
    """Hueso de la ceja que sobresale y ojo metido debajo: sin esto, de perfil el ojo sale como el de una rana."""
    ojo, delante = medidas.ojo.z, medidas.fondo(0, medidas.nariz)
    for w in (w for malla in mallas for w in malla.data.vertices):
        x, y, z = abs(w.co.x), w.co.y, w.co.z - ojo
        if x > 0.09 or not -0.05 < z < 0.11 or y > delante + 0.085:
            continue
        sale = v.suave(delante + 0.085, delante + 0.050, y) * sum(
            s * float(campana(x - cx, rx) * campana(z - cz, rz)) for cz, cx, s, rx, rz in CUENCAS)
        w.co.x += math.copysign(0.25 * max(sale, 0) * min(x / 0.02, 1), w.co.x)
        w.co.y -= sale


def cerrar_boca(cuerpo, medidas):
    """Mide la rendija entre los labios columna a columna y la junta."""
    xl, linea = medidas.linea_boca()
    xs = np.linspace(0, medidas.semiboca, 26)
    arriba, abajo = [], []
    for x in xs:
        centro = float(np.interp(x, xl, linea))
        zs = np.arange(-0.009, 0.009, 0.0002) + centro
        y = np.array([medidas.fondo(x, z) for z in zs])
        tope = max(y[zs > centro].min(), y[zs < centro].min()) + 0.0030
        hueco = zs[(y > tope) & (abs(zs - centro) < 0.005)]
        arriba.append(hueco.max() if len(hueco) else centro)
        abajo.append(hueco.min() if len(hueco) else centro)
    arriba, abajo = np.array(arriba), np.array(abajo)
    print(f"BOCA rendija {(arriba - abajo).max() * 1000:.1f} mm")
    delante = medidas.fondo(0, medidas.boca)
    for w in cuerpo.data.vertices:
        x, z = abs(w.co.x), w.co.z
        if w.co.y > delante + 0.045 or abs(z - medidas.boca) > 0.03 or x > medidas.semiboca:
            continue
        a, b = float(np.interp(x, xs, arriba)), float(np.interp(x, xs, abajo))
        m = (a + b) / 2
        if z > m:
            w.co.z += (m - 0.0001 - max(a, m)) * v.suave(0.010, 0, z - a) if z >= a else m - z
        else:
            w.co.z += (m + 0.0001 - min(b, m)) * v.suave(0.010, 0, b - z) if z <= b else m - z


def esculpir(cuerpo, medidas, grosor=(-0.04, 0.14), ancho=0.13):
    """Labios con grosor propio: fino el de arriba, lleno el de abajo."""
    xs, linea = medidas.linea_boca()
    delante = medidas.fondo(0, medidas.boca)
    for w in cuerpo.data.vertices:
        x, z = w.co.x, w.co.z
        if w.co.y > delante + 0.045 or abs(z - medidas.boca) > 0.035 or abs(x) > 0.045:
            continue
        d = z - float(np.interp(x, xs, linea))
        w.co.z += d * (grosor[0] if d > 0 else grosor[1]) * float(campana(x, 0.027) * campana(d, 0.016))
        w.co.x *= 1 + ancho * float(campana(d, 0.016)) * v.suave(0.045, 0.025, abs(x))


class Lienzo:
    """La cara vista de frente, en metros, con su color, su brillo y su relieve."""

    def __init__(self, medidas, base, sube=0.0):
        self.centro_z, self.sube = (medidas.barbilla + medidas.ojo.z) / 2 + 0.018 + sube, sube
        eje = (np.arange(LADO) + 0.5) / LADO - 0.5
        self.X, Z = np.meshgrid(eje * ANCHO, eje * ANCHO + self.centro_z)
        self.A = np.abs(self.X).astype(np.float32)
        self.Z = Z.astype(np.float32)
        self.azar = np.random.default_rng(12)
        self.color = np.broadcast_to(base, (LADO, LADO, 3)).astype(np.float32).copy()
        self.brillo = np.full((LADO, LADO), 0.54, np.float32)
        self.relieve = np.full((LADO, LADO), 0.5, np.float32)

    def nube(self, celdas):
        """Ruido suave entre -1 y 1."""
        malla = self.azar.uniform(-1, 1, (celdas + 1, celdas + 1))
        q = np.linspace(0, celdas, LADO, endpoint=False)
        i, f = q.astype(int), q % 1
        f = f * f * (3 - 2 * f)
        filas = malla[i] * (1 - f)[:, None] + malla[i + 1] * f[:, None]
        return (filas[:, i] * (1 - f) + filas[:, i + 1] * f).astype(np.float32)

    def capa(self, mascara, *rgb):
        m = np.clip(mascara, 0, 1)[..., None]
        self.color[:] = self.color * (1 - m) + lineal(*rgb) * m

    def borde(self):
        """Fuera del óvalo de la cara manda el tono de base, sin costura."""
        A, Z, c = self.A, self.Z, self.centro_z
        return suave(0.094, 0.070, A) * suave(c - 0.098, c - 0.080 - self.sube, Z) * suave(c + 0.098, c + 0.080 + self.sube, Z)


SOMBRA, ROSA, LUZ = (188, 128, 114), (222, 142, 134), (252, 230, 221)


def piel_viva(lienzo_cara, medidas):
    """La piel sin ojos, cejas ni boca: manchas, rubor, volúmenes y nariz."""
    Z, A = lienzo_cara.Z, lienzo_cara.A
    nube, capa, lienzo = lienzo_cara.nube, lienzo_cara.capa, lienzo_cara.color
    # Piel viva: manchas grandes y pequeñas, no un color plano.
    irregular = 0.55 * nube(9) + 0.45 * nube(28)
    lienzo *= 1 + irregular[..., None] * np.array([0.020, 0.045, 0.050], np.float32)
    lienzo *= (1 + 0.018 * nube(150) + 0.016 * nube(420))[..., None]
    ojo, nariz, boca = medidas.ojo, medidas.nariz, medidas.boca

    capa(0.40 * campana(A - 0.041, 0.017) * campana(Z - nariz - 0.012, 0.015), *ROSA)
    capa(0.08 * suave(0.052, 0.074, A) * suave(ojo.z + 0.03, ojo.z - 0.03, Z), *SOMBRA)  # Afina las mejillas.
    capa(0.35 * suave(0.045, 0.068, A) * suave(ojo.z + 0.02, ojo.z + 0.05, Z), *SOMBRA)  # Sienes.
    capa(0.30 * campana(A, 0.028) * campana(Z - ojo.z - 0.045, 0.020), *LUZ)
    capa(0.22 * campana(A, 0.012) * campana(Z - medidas.barbilla - 0.014, 0.008), *LUZ)

    # Nariz: caballete con luz y costados en sombra.
    largo = suave(nariz - 0.004, nariz + 0.012, Z) * suave(ojo.z + 0.016, ojo.z - 0.004, Z)
    ancho = 0.0088 + 0.004 * suave(nariz + 0.02, nariz, Z)
    capa(0.42 * campana(A - ancho, 0.0034) * largo, *SOMBRA)
    capa(0.55 * campana(A, 0.0026) * suave(nariz + 0.002, nariz + 0.010, Z) * suave(ojo.z + 0.012, ojo.z - 0.004, Z), *LUZ)
    capa(0.50 * campana(A, 0.0036) * campana(Z - nariz - 0.001, 0.0034), *LUZ)
    capa(0.28 * campana(A - 0.011, 0.006) * campana(Z - nariz + 0.004, 0.006), *ROSA)
    capa(0.45 * campana(A, 0.013) * campana(Z - nariz + 0.0125, 0.0032), *SOMBRA)
    capa(0.80 * campana(A - 0.0068, 0.0032) * campana(Z - medidas.narina - 0.10 * (A - 0.0068), 0.0011), 74, 28, 30)
    # Hueco entre la ceja y el arranque de la nariz.
    capa(0.42 * campana(A - 0.0135, 0.0055) * campana(Z - ojo.z - 0.007, 0.009), *SOMBRA)


def pintar(medidas, base):
    """Lienzo de la cara del joven. Devuelve color, brillo y relieve."""
    cara = Lienzo(medidas, base)
    X, Z, A, nube, capa = cara.X, cara.Z, cara.A, cara.nube, cara.capa
    lienzo, brillo, relieve = cara.color, cara.brillo, cara.relieve
    piel_viva(cara, medidas)
    ojo, nariz, boca = medidas.ojo, medidas.nariz, medidas.boca

    # Ojos.
    xs, alto, bajo = medidas.parpados()
    dentro, fuera = xs[0], xs[-1]
    U = (A - dentro) / (fuera - dentro)
    arriba = np.interp(A, xs, alto).astype(np.float32)
    abajo = np.interp(A, xs, bajo).astype(np.float32)
    # Más allá del rabillo la línea sigue, un poco hacia arriba.
    arriba += 0.25 * np.clip(A - fuera, 0, 0.01)
    lejos = np.hypot(np.clip(np.maximum(dentro - A, A - fuera), 0, 1), np.clip(np.maximum(Z - arriba, abajo - Z), 0, 1))
    capa(0.66 * campana(lejos, 0.0064) * (0.65 + 0.35 * suave(0.2, 1, U)), 186, 96, 112)
    capa(0.40 * campana(Z - abajo + 0.0032, 0.0014) * suave(0.0, 0.25, U) * suave(1.0, 0.75, U), *LUZ)
    capa(0.30 * campana(Z - abajo + 0.0066, 0.0017) * suave(0.0, 0.3, U) * suave(1.1, 0.7, U), *SOMBRA)
    pliegue = arriba + 0.0014 + 0.0024 * suave(0.0, 0.55, U)
    tramo = suave(-0.02, 0.10, U) * suave(1.22, 1.0, U)
    capa(0.34 * suave(0.0042, 0, np.abs(Z - pliegue - 0.0016)) * tramo, 176, 104, 96)
    capa(0.80 * campana(Z - pliegue, 0.00042) * tramo, 112, 58, 54)
    raya = 0.0007 + 0.0009 * suave(0.1, 0.9, U)
    capa(0.95 * suave(raya + 0.0006, raya * 0.5, np.abs(Z - arriba - raya * 0.4)) * suave(-0.04, 0.06, U) * suave(1.20, 1.0, U), 34, 18, 18)
    capa(0.55 * campana(Z - abajo + 0.0002, 0.0006) * suave(0.0, 0.5, U) * suave(1.08, 0.95, U), 128, 66, 62)

    # Cejas copiadas de la referencia, cada una colocada según las comisuras de su ojo.
    largo_ojo = np.hypot(fuera - dentro, alto[-1] - alto[0])
    cx, cz = (fuera - dentro) / largo_ojo, (alto[-1] - alto[0]) / largo_ojo
    dx, dz = (A - dentro) / largo_ojo, (Z - alto[0]) / largo_ojo
    u, v = dx * cx + dz * cz, dz * cx - dx * cz
    pelillo = np.sin((u * 1.0 - v * 1.5) * 150 + 3 * nube(60))
    pasa = np.where((X > 0)[..., None], ceja_calcada(1, u, v), ceja_calcada(-1, u, v))
    ceja = 1 - pasa.mean(-1)
    lienzo *= np.clip(1 - (1 - pasa) * (1 + 0.10 * pelillo)[..., None], 0, 1)
    print("CEJA ojo", round(largo_ojo * 1000, 1), "mm, inclinación", round(float(np.degrees(np.arctan2(cz, cx))), 1))

    # Boca.
    xb, linea = medidas.linea_boca()
    W = medidas.semiboca * 0.98
    L = np.interp(X, xb, linea).astype(np.float32)
    U = np.clip(A / W, 0, 1)
    D = Z - L
    sube = 0.0068 * (1 - U**1.5) ** 0.85 * (1 - 0.24 * campana(A, 0.0030)) * (1 + 0.16 * campana(A - 0.0048, 0.003))
    baja = 0.0108 * (1 - U**2.2) ** 0.80
    # Surco sobre el labio, con sus dos crestas, y sombra bajo la boca.
    surco = suave(sube + 0.0002, sube + 0.0025, D) * suave(nariz - 0.0095, nariz - 0.014, Z)
    capa(0.52 * campana(A, 0.0024) * surco, *SOMBRA)
    capa(0.42 * campana(A - 0.0056, 0.0018) * surco, *LUZ)
    capa(0.50 * campana(A, 0.0130) * campana(D + 0.0124, 0.0030), *SOMBRA)
    capa(0.30 * campana(A - W - 0.002, 0.0035) * campana(D, 0.004), *SOMBRA)
    en_labio = np.where(D > 0, suave(0.0007, -0.0007, D - sube), suave(0.0024, -0.0020, -D - baja)) * suave(W + 0.0006, W - 0.003, A)
    q = np.clip(np.where(D > 0, D / np.maximum(sube, 1e-4), -D / np.maximum(baja, 1e-4)), 0, 1)
    capa(0.92 * en_labio, 223, 139, 153)
    centro = 1 - 0.45 * U**2
    capa(en_labio * centro * np.where(D > 0, suave(0.95, 0.1, q), suave(1.0, 0.25, q)) * 0.85, 211, 80, 116)
    capa(en_labio * centro * np.where(D > 0, suave(0.28, 0, q), suave(0.36, 0, q)) * 0.70, 148, 22, 48)
    grietas = np.sin(X * 5200 + 5 * nube(50))
    lienzo *= (1 - 0.05 * en_labio * grietas)[..., None]
    capa(0.40 * en_labio * campana(D + 0.0044, 0.0010) * campana(A - 0.0035, 0.0045) * (0.6 + 0.4 * grietas), 255, 214, 214)
    capa(0.97 * campana(D, 0.00062) * suave(W * 1.05, W * 0.90, A), 64, 12, 18)

    # Sombra de la barba: tiñe la piel entre los mechones y es lo que se ve de lejos.
    bigote, perilla = barba.densidad(X.astype(np.float32), Z, medidas)
    sombra = np.maximum(bigote, 0.6 * perilla) * (1 - en_labio)
    capa(0.62 * sombra * (1 + 0.20 * nube(300)), 92, 64, 56)
    # Y un velo muy leve donde se afeita: labio, barbilla y quijada.
    afeitado = suave(nariz - 0.010, nariz - 0.016, Z) * suave(0.062, 0.040, A) * (1 - en_labio)
    capa(0.13 * afeitado * (1 + 0.3 * nube(260)), 150, 118, 112)

    brillo -= 0.20 * en_labio + 0.07 * campana(A, 0.012) * suave(boca, nariz, Z) + 0.10 * campana(lejos, 0.004)
    brillo += 0.05 * nube(200) + 0.10 * ceja
    relieve += 0.10 * en_labio * grietas
    # Entre los labios la oclusión se come el color: ahí manda la pintura.
    hueco = 1 - 0.85 * campana(D, 0.0045) * suave(W * 1.15, W * 0.95, A)
    return cara.centro_z, lienzo, brillo, relieve, hueco, cara.borde()


def ordenar_uv(cuerpo, manos=0.5):
    """UV nuevas: sin el cuerpo que ya no está, la cara ocupa casi todo."""
    datos = cuerpo.data
    vieja = datos.uv_layers.active
    vieja.name = "vieja"
    nueva = datos.uv_layers.new(name="UVMap", do_init=True)
    vieja, nueva = datos.uv_layers["vieja"], datos.uv_layers["UVMap"]
    for bucle in datos.loops:  # Las manos se ven menos y ocupan menos.
        if abs(datos.vertices[bucle.vertex_index].co.x) > 0.25:
            nueva.data[bucle.index].uv = nueva.data[bucle.index].uv * manos
    datos.uv_layers.active = nueva
    nueva.active_render = True
    bpy.ops.object.select_all(action="DESELECT")
    cuerpo.select_set(True)
    bpy.context.view_layer.objects.active = cuerpo
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.pack_islands(margin=0.006, rotate=False)
    bpy.ops.object.mode_set(mode="OBJECT")


def color_mejilla(cuerpo, imagen, boca):
    """Color medio (lineal) de la textura de serie en la mejilla."""
    pixeles = np.empty(len(imagen.pixels), np.float32)
    imagen.pixels.foreach_get(pixeles)
    ancho, alto = imagen.size
    pixeles = pixeles.reshape(alto, ancho, -1)
    capa, muestras = cuerpo.data.uv_layers.active.data, []
    for bucle in cuerpo.data.loops:
        w = cuerpo.data.vertices[bucle.vertex_index]
        if 0.030 < abs(w.co.x) < 0.050 and 0.012 < w.co.z - boca < 0.035 and w.normal.y < -0.3:
            x, y = capa[bucle.index].uv
            muestras.append(pixeles[int(y * alto) % alto, int(x * ancho) % ancho, :3])
    return lineal(*(np.median(muestras, 0) * 255))


DESDOBLA = 0.8  # Cuánto avanza el lienzo por cada metro que la piel se va hacia atrás.


def hornear(cuerpo, medidas, tono, raices, eje_pelo, color_pelo, pintar=pintar, doblez=None, fuerza_relieve=0.55, orilla=0.007, sombra=0.32, patillas=None, hebras=None, fotos=None, libre=None, despeja=0.0):
    """Compone la piel y la deja en tres texturas: color, relieve y brillo.
    Con `doblez` (x, y) el lienzo no se proyecta de frente más allá de ese punto: sigue la piel hacia la sien.
    `patillas(p)`: cuánto pelo pintado lleva la piel en ese punto. `sombra`: cuánto oscurece la piel el pelo que nace en ella, y `orilla`, hasta dónde se difumina.
    `fotos()`: más piel sacada de fotos, para donde la de frente no llega: el tono de esa piel y, de cada una, color, datos, hasta dónde vale y, por vértice, dónde cae y cuánto.
    `hebras`: en vez de difuminarse, la orilla se deshace en pelitos pintados de hasta ese largo, en metros.
    `libre(p)`: de 0 a 1, dónde no se pinta pelo con `hebras` aunque quede por encima del nacimiento: las orejas.
    `despeja`: cuánto se quita, del pelo pintado, la sombra de los huecos: junto a la oreja hacía una cuña negra. Con él, además, la cara de frente llega
    hasta el nacimiento aunque la frente se vaya hacia atrás: no la tapa un pañuelo."""
    datos = cuerpo.data
    mat = datos.materials[0]
    nodos, enlaces = mat.node_tree.nodes, mat.node_tree.links
    bsdf = next(n for n in nodos if n.type == "BSDF_PRINCIPLED")
    salida = next(n for n in nodos if n.type == "OUTPUT_MATERIAL")
    serie = bsdf.inputs["Base Color"].links[0].from_node.image
    media = color_mejilla(cuerpo, serie, medidas.boca)
    base = lineal(*tono)
    centro_z, lienzo, brillo, relieve, hueco, borde = pintar(medidas, base)
    base, fotos = fotos() if fotos else (base, [])  # Lo que no sale en ninguna, del mismo tono que ellas.
    ordenar_uv(cuerpo, 0.8 if fotos else 0.5)

    arbol = kdtree.KDTree(len(raices))
    for i, r in enumerate(raices):
        arbol.insert(r, i)
    arbol.balance()
    if hebras:
        # Cuánto queda cada punto por dentro del nacimiento del pelo, y hacia dónde mira alrededor del moño: por ahí corren las hebras.
        eje = eje_pelo[1].normalized()
        lado = Vector((1, 0, 0))
        delante = eje.cross(lado).normalized()

        def polares(p):
            d = p - eje_pelo[0]
            return math.atan2(d.dot(lado), d.dot(delante)), d.angle(eje), d.length

        giros, nacen, _ = np.array(sorted(polares(r) for r in raices)).T
        nace = datos.attributes.new("nace", "FLOAT_VECTOR", "POINT")
        for w in datos.vertices:
            a, b, r = polares(w.co)
            nace.data[w.index].vector = (math.cos(a), math.sin(a), (float(np.interp(a, giros, nacen, period=2 * math.pi)) - b) * r - (0.1 * libre(w.co) if libre else 0))
    atributo = datos.color_attributes.new("zonas", "FLOAT_COLOR", "POINT")
    for w in datos.vertices:
        frente = v.suave(*((-0.45, 0.0) if doblez else (0.0, 0.32) if despeja and w.co.z > medidas.ojo.z + 0.028 else (0.22, 0.60) if fotos else (0.10, 0.45)), -w.normal.y) if w.co.z > medidas.barbilla - 0.004 else 0
        cerca, _, lejos = arbol.find(w.co)
        bajo_pelo = (w.co - eje_pelo[0]).angle(eje_pelo[1]) < (cerca - eje_pelo[0]).angle(eje_pelo[1])
        raiz = (1 if bajo_pelo else 0 if fotos else v.suave(orilla, 0, lejos)) if w.co.z > medidas.nariz else 0
        if patillas:
            raiz = max(raiz, patillas(w.co))
        calido = 0 if despeja else v.suave(medidas.barbilla + 0.01, medidas.barbilla - 0.03, w.co.z)  # Con cuello a la vista salía anaranjado.
        # Lo que queda detrás de los labios, a oscuras.
        dentro = abs(w.co.x) < medidas.semiboca and abs(w.co.z - medidas.boca) < 0.012
        dentro = dentro and 0.0045 < w.co.y - medidas.fondo(w.co.x, w.co.z) < 0.115  # Y no la nuca.
        atributo.data[w.index].color = (frente, raiz, calido, 1 if dentro else 0)

    for n in list(nodos):
        if n not in (bsdf, salida):
            nodos.remove(n)

    def nodo(tipo, entradas=(), **ajustes):
        n = nodos.new(tipo)
        for k, valor in ajustes.items():
            setattr(n, k, valor)
        for k, valor in entradas:
            if hasattr(valor, "is_output"):
                enlaces.new(valor, n.inputs[k])
            else:
                n.inputs[k].default_value = valor
        return n

    def mezcla(factor, a, b, modo="MIX"):
        n = nodo("ShaderNodeMix", data_type="RGBA", blend_type=modo)
        for enchufe, valor in ((n.inputs[0], factor), (n.inputs[6], a), (n.inputs[7], b)):
            if hasattr(valor, "is_output"):
                enlaces.new(valor, enchufe)
            else:
                enchufe.default_value = valor
        return n.outputs[2]

    def cuenta(operacion, a, b):
        return nodo("ShaderNodeMath", [(0, a), (1, b)], operation=operacion).outputs[0]

    def lienzo_img(nombre, rgb, alfa=None):
        # Coma flotante y lineal: solo sirve para hornear.
        alto, ancho = np.shape(rgb)[:2]
        img = bpy.data.images.new(nombre, ancho, alto, float_buffer=True, alpha=True)
        img.colorspace_settings.name = "Non-Color"
        img.alpha_mode = "CHANNEL_PACKED"
        p = np.ones((alto, ancho, 4), np.float32)
        p[..., :3] = rgb
        if alfa is not None:
            p[..., 3] = alfa
        img.pixels.foreach_set(p.ravel())
        return img

    marca = nodo("ShaderNodeAttribute", attribute_name="zonas")
    zonas = nodo("ShaderNodeSeparateColor", [(0, marca.outputs["Color"])])
    lugar = nodo("ShaderNodeTexCoord").outputs["Object"]
    p = nodo("ShaderNodeSeparateXYZ", [(0, lugar)])
    a_lo_ancho = p.outputs[0]
    if doblez:
        lado = cuenta("ABSOLUTE", a_lo_ancho, 0)
        cerca = nodo("ShaderNodeMapRange", [(0, lado), (1, doblez[0] - 0.012), (2, doblez[0])], interpolation_type="SMOOTHSTEP").outputs[0]
        detras = cuenta("MULTIPLY", cuenta("MAXIMUM", cuenta("SUBTRACT", p.outputs[1], doblez[1]), 0), DESDOBLA)
        a_lo_ancho = cuenta("MULTIPLY", cuenta("SIGN", a_lo_ancho, 0), cuenta("ADD", lado, cuenta("MULTIPLY", cerca, detras)))
    plano = nodo("ShaderNodeCombineXYZ", [
        (0, cuenta("ADD", cuenta("DIVIDE", a_lo_ancho, ANCHO), 0.5)),
        (1, cuenta("ADD", cuenta("DIVIDE", cuenta("SUBTRACT", p.outputs[2], centro_z), ANCHO), 0.5))]).outputs[0]
    pintura = nodo("ShaderNodeTexImage", [(0, plano)], image=lienzo_img("lienzo", lienzo, borde), extension="EXTEND")
    datos_cara = nodo("ShaderNodeTexImage", [(0, plano)], extension="EXTEND",
                      image=lienzo_img("lienzo-datos", np.dstack([brillo, relieve, hueco]), borde))
    en_cara = cuenta("MULTIPLY", zonas.outputs[0], pintura.outputs["Alpha"])

    # Fuera de la cara, el tono propio con el detalle de la textura de serie.
    vieja = nodo("ShaderNodeTexImage", [(0, nodo("ShaderNodeUVMap", uv_map="vieja").outputs[0])], image=serie)
    detalle = mezcla(1.0, vieja.outputs[0], (*[float(1 / c) for c in media], 1), "MULTIPLY")
    detalle = mezcla(0.5, (1, 1, 1, 1), detalle)
    resto = mezcla(1.0, (*[float(c) for c in base], 1), detalle, "MULTIPLY")
    resto = mezcla(cuenta("MULTIPLY", zonas.outputs[2], 0.6), resto, mezcla(1.0, resto, (0.95, 0.86, 0.84, 1), "MULTIPLY"))
    donde = []
    for i, (rgb, otros, vale, sitios) in enumerate(fotos):
        datos.attributes.new(f"sitio{i}", "FLOAT_VECTOR", "POINT").data.foreach_set("vector", np.array(sitios, np.float32).ravel())
        q = nodo("ShaderNodeSeparateXYZ", [(0, nodo("ShaderNodeAttribute", attribute_name=f"sitio{i}").outputs["Vector"])])
        uv = nodo("ShaderNodeCombineXYZ", [(0, q.outputs[0]), (1, q.outputs[1])]).outputs[0]
        foto = nodo("ShaderNodeTexImage", [(0, uv)], image=lienzo_img(f"foto{i}", rgb, vale), extension="EXTEND")
        suyos = nodo("ShaderNodeSeparateColor", [(0, nodo("ShaderNodeTexImage", [(0, uv)], image=lienzo_img(f"foto{i}-datos", otros), extension="EXTEND").outputs[0])])
        cuanto = cuenta("MULTIPLY", q.outputs[2], foto.outputs["Alpha"])
        resto = mezcla(cuanto, resto, foto.outputs[0])
        donde.append((cuenta("MULTIPLY", cuanto, cuenta("SUBTRACT", 1.0, en_cara)), suyos))
    color = mezcla(en_cara, resto, pintura.outputs[0])
    raiz = zonas.outputs[1]
    if hebras:
        sitio = nodo("ShaderNodeSeparateXYZ", [(0, nodo("ShaderNodeAttribute", attribute_name="nace").outputs["Vector"])])
        hondo = sitio.outputs[2]

        def ruido(finas, largas):
            q = nodo("ShaderNodeCombineXYZ", [(0, cuenta("MULTIPLY", sitio.outputs[0], finas)), (1, cuenta("MULTIPLY", sitio.outputs[1], finas)), (2, cuenta("MULTIPLY", hondo, largas))]).outputs[0]
            return cuenta("SUBTRACT", nodo("ShaderNodeTexNoise", [("Vector", q), ("Scale", 1.0), ("Detail", 1.0)]).outputs[0], 0.5)

        # Pelo a pelo y, además, por matas: la orilla no es una línea.
        largo = 4.6 if despeja else 2.6  # Con la frente a la vista, el pelo se aclara poco a poco hacia la orilla.
        sale = cuenta("ADD", cuenta("MULTIPLY", ruido(240, 60), largo * hebras), cuenta("MULTIPLY", ruido(17, 0), 0.8 * hebras))
        raiz = nodo("ShaderNodeMapRange", [(0, cuenta("ADD", hondo, sale)), (1, -0.0022), (2, 0.0052)], interpolation_type="SMOOTHSTEP").outputs[0]
        raiz = cuenta("MULTIPLY", raiz, nodo("ShaderNodeMapRange", [(0, p.outputs[2]), (1, medidas.nariz), (2, medidas.nariz + 0.01)]).outputs[0])
    color = mezcla(cuenta("MULTIPLY", raiz, sombra), color, (*[float(c) for c in color_pelo], 1))
    oclusion = nodo("ShaderNodeAmbientOcclusion", [("Distance", 0.022)], only_local=True, samples=16)
    canales = nodo("ShaderNodeSeparateColor", [(0, datos_cara.outputs[0])])
    fuerza = nodo("ShaderNodeMix", [(0, en_cara), (2, 1.0), (3, canales.outputs[2])], data_type="FLOAT").outputs[0]
    for cuanto, suyos in donde:
        fuerza = nodo("ShaderNodeMix", [(0, cuanto), (2, fuerza), (3, suyos.outputs[2])], data_type="FLOAT").outputs[0]
    if despeja:
        fuerza = cuenta("MULTIPLY", fuerza, cuenta("SUBTRACT", 1.0, cuenta("MULTIPLY", raiz, despeja)))
    color = mezcla(fuerza, color, mezcla(oclusion.outputs["AO"], (0.32, 0.20, 0.17, 1) if despeja else (0.30, 0.10, 0.075, 1), (1, 1, 1, 1)), "MULTIPLY")

    color = mezcla(marca.outputs["Alpha"], color, (0.030, 0.004, 0.005, 1))

    # Relieve: poros y grano fino por toda la piel, y las grietas de los labios.
    poros = nodo("ShaderNodeTexVoronoi", [("Vector", lugar), ("Scale", 850.0)]).outputs["Distance"]
    grano = nodo("ShaderNodeTexNoise", [("Vector", lugar), ("Scale", 420.0), ("Detail", 3.0)]).outputs[0]
    altura = cuenta("ADD", cuenta("MULTIPLY", poros, 0.5), cuenta("MULTIPLY", grano, 0.6))
    altura = cuenta("ADD", altura, cuenta("MULTIPLY", cuenta("MULTIPLY", canales.outputs[1], en_cara), 2.0))
    for cuanto, suyos in donde:
        altura = cuenta("ADD", altura, cuenta("MULTIPLY", cuenta("MULTIPLY", suyos.outputs[1], cuanto), 2.0))
    bulto = nodo("ShaderNodeBump", [("Strength", fuerza_relieve), ("Distance", 0.00022), ("Height", altura)])
    satinado = nodo("ShaderNodeMix", [(0, en_cara), (2, 0.56), (3, canales.outputs[0])], data_type="FLOAT").outputs[0]
    for cuanto, suyos in donde:
        satinado = nodo("ShaderNodeMix", [(0, cuanto), (2, satinado), (3, suyos.outputs[0])], data_type="FLOAT").outputs[0]

    escena = bpy.context.scene
    ocultos = [o for o in bpy.data.objects if o != cuerpo and not o.hide_render]
    for o in ocultos:  # Solo cuenta la cabeza: así no se calcula el resto.
        o.hide_render = True
    escena.render.engine = "CYCLES"

    def cocer(nombre, tipo, enchufe=None, dato=False):
        escena.cycles.samples = 2 if dato else 16  # Solo la oclusión tiene ruido.
        img = bpy.data.images.new(nombre, LADO, LADO)
        if dato:
            img.colorspace_settings.name = "Non-Color"
        destino = nodo("ShaderNodeTexImage", image=img)
        nodos.active = destino
        if enchufe:
            enlaces.new(nodo("ShaderNodeEmission", [(0, enchufe)]).outputs[0], salida.inputs[0])
        else:
            enlaces.new(bsdf.outputs[0], salida.inputs[0])
        bpy.ops.object.bake(type=tipo, margin=32)
        img.pack()
        return destino

    enlaces.new(bulto.outputs[0], bsdf.inputs["Normal"])
    quedan = [cocer("piel", "EMIT", color), cocer("piel-relieve", "NORMAL", dato=True), cocer("piel-brillo", "EMIT", satinado, True)]
    for o in ocultos:
        o.hide_render = False
    enlaces.new(bsdf.outputs[0], salida.inputs[0])
    for n in list(nodos):
        if n not in (bsdf, salida, *quedan):
            nodos.remove(n)
    enlaces.new(quedan[0].outputs[0], bsdf.inputs["Base Color"])
    enlaces.new(nodo("ShaderNodeNormalMap", [("Color", quedan[1].outputs[0])]).outputs[0], bsdf.inputs["Normal"])
    enlaces.new(nodo("ShaderNodeSeparateColor", [(0, quedan[2].outputs[0])]).outputs[1], bsdf.inputs["Roughness"])
    datos.color_attributes.remove(datos.color_attributes["zonas"])
    for i in range(len(fotos)):
        datos.attributes.remove(datos.attributes[f"sitio{i}"])
    if hebras:
        datos.attributes.remove(datos.attributes["nace"])
    datos.uv_layers.remove(datos.uv_layers["vieja"])
