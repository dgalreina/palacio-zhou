"""Genera al príncipe Dan: 25 años, túnica cruzada gris azulada con cenefas de nubes, cinto de cuero, jade, y el pelo castaño
ceniza recogido bajo un guan (referencias/dan-dibujo.png). La cara sale de su retrato, como la de Shen y los porteadores.

Uso (Blender 5.3 con el complemento MPFB y sus paquetes de recursos):
  blender --background --python blender/principe.py -- [--blend SALIDA]
      [--glb SALIDA] [--capturas CARPETA] [--solo-cara]
"""
import math
import os
import sys

import bmesh
import bpy
from mathutils import Vector
from mathutils.kdtree import KDTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import animacion
import arrugas
import barba
import coleta
import cortesano
import gala
import numpy as np
import protagonista as base
import retrato
import ropa
import rostro
import telas
import tocado
import vestuario as v

FENOTIPO = {
    "gender": 1.0,
    "age": 0.44,
    "muscle": 0.52,
    "weight": 0.42,
    "proportions": 0.85,
    "height": 0.60,
    "cupsize": 0.5,
    "firmness": 0.5,
    "race": {"asian": 0.94, "caucasian": 0.06, "african": 0.0},
}
RASGOS = {
    "head-oval": 0.55,
    "head-rectangular": 0.20,
    "head-scale-horiz-decr": 0.35,
    "head-scale-vert-incr": 0.10,
    "chin-width-decr": 0.10,
    "chin-prominent-incr": 0.10,
    "nose-scale-horiz-decr": 0.05,
    "nose-hump-decr": 0.5,
    "nose-greek-incr": 0.20,
    "nose-point-up": 0.10,
    "mouth-scale-depth-decr": 0.35,
    "mouth-lowerlip-volume-incr": 0.20,
    "torso-scale-horiz-decr": 0.25,
    "torso-muscle-pectoral-decr": 0.8,
    "torso-muscle-dorsi-decr": 0.6,
}
LADOS = {"eye-scale-incr": 0.65, "eye-corner2-up": 0.15, "cheek-bones-incr": 0.35, "cheek-volume-decr": 0.20, "ear-scale-incr": 0.15,
         "upperarm-scale-horiz-decr": 0.4, "upperarm-scale-depth-decr": 0.3, "upperarm-shoulder-muscle-decr": 0.8}
TONO = (207, 167, 151)
PIEL = "young_asian_male"
ALTURA = 1.80

APERTURA, SEPARA = (0.0133, 0.0052, 0.0036, 0.0042), 0.0034  # Ojos rasgados, de rabillo alto (ver rostro.APERTURA).
VOLUMENES = (("o", 0.050, -0.021, 0.016, 0.011, 0.0013), ("b", 0.048, 0.010, 0.013, 0.017, -0.0012), ("m", 0.045, 0.024, 0.014, 0.016, 0.0013),
             ("m", 0.000, 0.008, 0.014, 0.011, 0.0010))  # Pómulo, mejilla, mandíbula y mentón (ver retrato.modelar).


class Barba(barba.Joven):
    """Bigote ralo y perilla corta: los pelos ya vienen pintados en la piel del retrato; estos les dan cuerpo de perfil."""

    color = (0.050, 0.037, 0.031)
    cuantos = (0, 1150)
    mira_fuera = True
    grueso = 0.34
    tramos = 4
    pelos, gordo = 3, 4.0
    riza = 1.0
    largo_bigote = (0.0038, 0.0062)
    largo_perilla = (0.0022, 0.0085)
    ancho_perilla = 0.0280
    junta = 0.05
    hondo = 0.034
    rugosidad = 0.75

    @staticmethod
    def guia(W):
        return (np.array([0.0040, 0.0085, 0.50 * W, 0.78 * W, W, W + 0.0030]), np.array([0.0112, 0.0114, 0.0102, 0.0080, 0.0050, 0.0022]),
                np.array([0.0012, 0.0024, 0.0027, 0.0023, 0.0016, 0.0008]))

    @staticmethod
    def menton(A, alto, labio):
        s = rostro.suave
        perilla = s(0.0260, 0.0120, A + 0.45 * np.clip(alto - 0.006, 0, 1)) * s(0.0200, 0.0070, alto) * (alto > -0.004)
        baja = labio - alto  # Y el mechón de debajo del labio, que se afina hacia abajo.
        return np.maximum(perilla, 0.8 * s(0.0095, 0.0015, A + 0.55 * np.clip(baja - 0.0115, 0, 1)) * s(0.0100, 0.0120, baja) * s(0.0215, 0.0160, baja))

    @staticmethod
    def acorta(x, alto):
        return 1 - 0.45 * min(abs(x) / 0.0200, 1)


def humano():
    for objeto in list(bpy.data.objects):
        bpy.data.objects.remove(objeto, do_unlink=True)
    cuerpo = base.crear_humana(PIEL, "eyebrow012", "cortesano", FENOTIPO, RASGOS, LADOS)
    base.fijar_forma(cuerpo)
    rig = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    cortesano.escalar(cortesano.ALTURA_CUELLO / v.hueso(rig, "Neck").z)
    bpy.context.view_layer.update()
    base.arreglar_materiales()
    cortesano.arreglar_mirada()
    return cuerpo, rig


def poner_cara(cuerpo, rig, suyo):
    """La cara, medida y pintada de frente. Devuelve el centro de la cabeza."""
    sencilla = Sencilla(cuerpo)
    rostro.afinar_malla(cuerpo)
    serie = np.array([w.co[:] for w in cuerpo.data.vertices])
    pestañas = next(o for o in bpy.data.objects if "eyelash" in o.name)

    def ralas(p):  # Las de serie, en un ojo rasgado, se juntan en una raya negra como de lápiz.
        p[:, :3] = p[:, :3] * 0.6 + np.array((0.075, 0.055, 0.048), np.float32)
        p[:, 3] *= 0.8
        return p

    cortesano.retocar(pestañas, ralas)
    rostro.encuencar([cuerpo, pestañas], rostro.Medidas(cuerpo))
    parpados = rostro.Medidas(cuerpo).parpados()
    rostro.ojos(rig, separa=SEPARA, tinte=(0.95, 0.85), hunde=rostro.HUNDE_OJO, castaño="hondo")
    rostro.rasgar_ojos([cuerpo, pestañas], rostro.Medidas(cuerpo), parpados, APERTURA, SEPARA)
    retrato.modelar(cuerpo, rostro.Medidas(cuerpo), VOLUMENES)
    rostro.esconder_pestañas(pestañas, rostro.Medidas(cuerpo))
    rostro.esculpir(cuerpo, rostro.Medidas(cuerpo), grosor=(0.02, 0.08), ancho=0.02)
    for _ in range(2):
        rostro.cerrar_boca(cuerpo, rostro.Medidas(cuerpo))
    if suyo:
        retrato.amoldar([cuerpo, pestañas], rostro.Medidas(cuerpo), suyo)
        adelantar([cuerpo, pestañas], suyo, rostro.Medidas(cuerpo))
        ahondar([cuerpo, pestañas], suyo, rostro.Medidas(cuerpo))
        achatar(cuerpo, rostro.Medidas(cuerpo))
        amansar(cuerpo, pestañas, sencilla, serie, rostro.Medidas(cuerpo))
        rostro.cerrar_boca(cuerpo, rostro.Medidas(cuerpo))
    return cortesano.craneo(cuerpo)


PAPADA = ((-0.006, 0.0, 0.006, 0.012, 0.018, 0.026, 0.044), (0.0, 0.0024, 0.0062, 0.0092, 0.0125, 0.0145, 0.0))  # Metros tras los ojos, y lo que se sube bajo la barbilla.
CUELLO_SALE = 0.0085
OJO_SALE = 0.003  # Lo que se adelantan los ojos con la cara: menos que el resto, que en el retrato están hundidos.


def mover(malla, cuanto, veces):
    """Mueve cada punto lo suyo, repartido antes entre sus vecinos para que no queden pellizcos."""
    e = np.array([a.vertices[:] for a in malla.data.edges])
    cuantos = np.maximum(np.bincount(e.ravel(), minlength=len(cuanto)), 1)[:, None]
    for _ in range(veces):
        suma = np.zeros_like(cuanto)
        np.add.at(suma, e[:, 0], cuanto[e[:, 1]])
        np.add.at(suma, e[:, 1], cuanto[e[:, 0]])
        cuanto = 0.5 * cuanto + 0.5 * suma / cuantos
    for w, d in zip(malla.data.vertices, cuanto):
        w.co += Vector(d)
    malla.data.update()


def adelantar(mallas, suyo, medidas, oreja=0.085):
    """Vista de lado, la cara sale lo que en el retrato: el perfil, entero, y cada vez menos hasta la oreja. Y la cabeza y el
    cuello, por detrás de la cara, se ensanchan hasta sus medidas."""
    ojo = medidas.ojo.copy()

    # Lo que avanza la cara entera, muy suave; lo propio de la nariz y los labios se queda en ellos. Llevado a todo lo ancho hacía
    # escalones de lado a lado de las mejillas.
    alturas = np.linspace(-0.20, 0.10, 301)
    justo = np.interp(alturas, *suyo.perfil[np.argsort(suyo.perfil[:, 0])].T)
    w = np.exp(-0.5 * ((alturas[:, None] - alturas[None]) / 0.016) ** 2)
    amplio = (w @ justo) / w.sum(1)

    def sale(x, y, z):
        k = float(np.interp(z, alturas, amplio)) + float(np.interp(z, alturas, justo - amplio)) * math.exp(-((x / 0.013) ** 2))
        k *= min(max((oreja - y) / oreja, 0), 1)
        cerca = v.suave(2.0, 1.0, math.hypot((abs(x) - ojo.x) / 0.0180, z / 0.0120))
        return k * (1 - cerca) + OJO_SALE * cerca

    for malla in mallas:
        for w in malla.data.vertices:
            x, y, z = w.co.x, w.co.y - ojo.y, w.co.z - ojo.z
            if z < -0.22 or abs(x) > 0.12:
                continue
            cabeza = 0.105 * v.suave(0.015, 0.095, y) * v.suave(-0.12, -0.07, z)
            cuello = 0.18 * v.suave(-0.215, -0.15, z) * v.suave(-0.07, -0.12, z)
            w.co.y -= sale(x, y, z)
            w.co.x *= 1 + cabeza + cuello
    for w in next(o for o in bpy.data.objects if "low-poly" in o.name).data.vertices:
        w.co.y -= OJO_SALE
    # Bajo la barbilla: en el retrato sube hasta el cuello, que nace más adelante.
    adelante = ojo.y - OJO_SALE
    mueve = np.zeros((len(mallas[0].data.vertices), 3))
    for w in mallas[0].data.vertices:
        x, y, z = w.co.x, w.co.y - adelante, w.co.z - ojo.z
        if -0.20 < z < -0.06 and abs(x) < 0.09:
            sube = float(np.interp(y, *PAPADA)) * v.suave(-0.098, -0.110, z) * v.suave(-0.19, -0.14, z) * v.suave(0.040, 0.015, abs(x)) * v.suave(0.0, -0.45, w.normal.z)
            avanza = CUELLO_SALE * v.suave(0.016, 0.036, y) * v.suave(0.105, 0.055, y) * v.suave(-0.095, -0.118, z) * v.suave(-0.205, -0.165, z)
            mueve[w.index] = 0, -avanza, sube
    mover(mallas[0], mueve, 25)
    # Los puntos medidos de perfil van con ella, contados otra vez desde los ojos. Los de la cara caen en su contorno.
    for p in suyo.lado["malla"]:
        p[0] += OJO_SALE - sale(0 if p[0] < 0.004 else 0.06, p[0], p[1])


CURVA_OJO, PARPADO = 0.35, 0.0095  # Y lo que los puntos de alrededor del ojo caen de más hacia atrás en la foto de lado.
PERFIL_FOTO = (0.0003015, (289.1, 0.1358))  # Metros por píxel en la foto de perfil, y dónde caen los ojos: en píxeles, a lo ancho, y en metros, a lo alto.


# Con qué amplitud se reparte la profundidad: más fino, cada punto tira por su lado y la cara deja de ser una cara.
ANCHOS_FONDO = (0.024, 0.016)


def ahondar(mallas, suyo, medidas, oreja=0.085):
    """Cada rasgo, a su profundidad: el ancho y el alto salen del retrato de frente y el fondo, del de perfil (`fondo`). Sin esto la
    cara era un escudo plano, y de lado las mejillas tapaban la nariz, la comisura y los ojos. Se llama después de `adelantar`."""
    ojo = Vector((medidas.ojo.x, medidas.ojo.y - OJO_SALE, medidas.ojo.z))
    centro_y = medidas.ojo.y  # `adelantar` no mueve la medida de los ojos.
    arbol = v.arbol(mallas[0])
    desde, falta = [], []
    for i, fondo, *_ in suyo.fondo:
        x, z = suyo.meta[int(i)]
        if math.hypot((x - ojo.x) / 0.0175, z / 0.0100) < 1:  # En los párpados manda el globo del ojo.
            continue
        toca = [arbol.ray_cast(Vector((s * x, centro_y - 0.3, ojo.z + z)), Vector((0, 1, 0)), 0.5) for s in (1, -1)]
        toca = [q for q in toca if q[0] and abs(q[1].y) > 0.22]
        if toca:
            desde.append((abs(x), z))
            fondo -= PARPADO * v.suave(1.8, 0.9, math.hypot((x - ojo.x) / 0.0180, (z + 0.007) / 0.0150))
            falta.append(centro_y + fondo - sum(q[0].y for q in toca) / len(toca))
    # El perfil ya está en su sitio, y en él los puntos caen algo por dentro del borde: eso se descuenta, cada vez menos hacia los lados.
    desde, falta = np.array(desde), np.clip(np.array(falta), -0.006, 0.018)
    medio = desde[:, 0] < 0.003
    orden = np.argsort(desde[medio, 1])
    alturas, sobra = desde[medio, 1][orden], falta[medio][orden]
    rejilla = np.linspace(alturas[0], alturas[-1], 60)
    w = np.exp(-0.5 * ((rejilla[:, None] - alturas[None]) / 0.007) ** 2)
    sobra = (w @ sobra) / w.sum(1)
    falta -= np.interp(desde[:, 1], rejilla, sobra) * np.array([v.suave(0.034, 0.008, x) for x in desde[:, 0]])
    falta[medio] = 0
    print("FONDO", len(falta), "puntos; media y extremos en mm", (falta.mean() * 1000).round(1), (falta.min() * 1000).round(1), (falta.max() * 1000).round(1))
    en = retrato.campo(np.vstack([desde, desde * (-1, 1)]), np.r_[falta, falta][:, None], ANCHOS_FONDO)
    # El globo se curva más hacia la sien, y los párpados con él: así el ojo se ve de lado. Lo que nunca asoma se hunde, que no abulte.
    ojos = next(o for o in bpy.data.objects if "low-poly" in o.name)
    antes, puntos = v.arbol(ojos), ojos.data.vertices
    delante, detras = min(w.co.y for w in puntos), max(w.co.y for w in puntos)
    for w in puntos:
        w.co.y = min(delante + (w.co.y - delante) * (1 + CURVA_OJO * v.suave(0, 0.008, abs(w.co.x) - ojo.x)), detras)
    ojos.data.update()
    curvado = v.arbol(ojos)
    for w in puntos:
        w.co.y += (detras - w.co.y) * v.suave(1.0, 1.25, math.hypot((abs(w.co.x) - ojo.x) / 0.0170, (w.co.z - ojo.z) / 0.0080))
    ojos.data.update()
    globo = v.arbol(ojos)

    def toca_en(arbol, x, z, mas=1.0):
        q = arbol.ray_cast(Vector((ojo.x + (x - ojo.x) * mas, delante - 0.1, ojo.z + z * mas)), Vector((0, 1, 0)), 0.2)[0]
        return q.y if q else None

    # Alrededor del ojo, un solo desplazamiento, suave: el del globo en los párpados y el de la cara fuera, sin meterse nunca en el globo.
    paso, lado = 0.0005, 0.036
    rejas = np.arange(-lado, lado + paso / 2, paso)
    n = len(rejas)
    libre = en(np.array([(max(ojo.x + a, 0), b) for b in rejas for a in rejas]))[:, 0].reshape(n, n)
    cerca = np.zeros((n, n))
    for q, b in enumerate(rejas):
        for p, a in enumerate(rejas):
            x, r = ojo.x + a, math.hypot(a / 0.0165, b / (0.0095 if b > 0 else 0.0068))
            piel = arbol.ray_cast(Vector((x, centro_y - 0.3, ojo.z + b)), Vector((0, 1, 0)), 0.5)[0]
            g0, g1, bola = toca_en(antes, x, b), toca_en(curvado, x, b), toca_en(globo, x, b, 0.93)
            con_globo = g1 - g0 if g0 and g1 else libre[q, p]
            tope = bola - 0.0014 - piel.y if bola and piel and not (g0 and piel.y > g0) else libre[q, p]
            fuera = v.suave(0.95, 2.7 if b < 0 else 2.0, r)  # Del párpado al pómulo, sin zanja.
            cerca[q, p] = min(libre[q, p], max(tope, 0)) * fuera + min(con_globo, libre[q, p] if r > 1.3 else con_globo) * (1 - fuera)
    margen = 3
    bajo = np.min([np.roll(cerca, (a, b), (0, 1)) for a in range(-margen, margen + 1) for b in range(-margen, margen + 1)], axis=0)
    dentro = np.hypot(rejas[None] / 0.0165, rejas[:, None] / 0.0095)
    cerca = np.where(dentro > 1.0, bajo, cerca)
    nucleo = np.exp(-0.5 * (np.arange(-12, 13) * paso / 0.0020) ** 2)
    nucleo /= nucleo.sum()
    for eje in (0, 1):
        cerca = np.apply_along_axis(lambda f: np.convolve(np.pad(f, 12, mode="edge"), nucleo, "valid"), eje, cerca)
    orla = np.maximum(np.abs(rejas)[None], np.abs(rejas)[:, None])
    peso = np.clip((lado - orla) / 0.010, 0, 1)

    def hunde(x, z, d):
        a, b = (x - ojo.x + lado) / paso, (z + lado) / paso
        if not (0 <= a < n - 1 and 0 <= b < n - 1):
            return d
        i, j, f, g = int(b), int(a), b % 1, a % 1
        lee = lambda M: (M[i, j] * (1 - g) + M[i, j + 1] * g) * (1 - f) + (M[i + 1, j] * (1 - g) + M[i + 1, j + 1] * g) * f
        return d + (lee(cerca) - d) * lee(peso)

    for malla in mallas:
        quienes = [w for w in malla.data.vertices if abs(w.co.x) < 0.10 and -0.135 < w.co.z - ojo.z < 0.105 and w.co.y - centro_y < oreja]
        sitio = np.array([(abs(w.co.x), w.co.z - ojo.z) for w in quienes])
        for w, d, (x, z) in zip(quienes, en(sitio)[:, 0], sitio):
            k = v.suave(0, 0.010, x) * v.suave(oreja, oreja - 0.045, w.co.y - centro_y) * v.suave(0.105, 0.066, z) * v.suave(-0.122, -0.104, z)
            w.co.y += hunde(x, z, float(d)) * k
    # Y la foto de lado se pega por esos mismos puntos; los de la oreja y el cuello, puestos a mano, se quedan.
    borde = {454, 323, 361, 288, 397, 365, 379, 378, 400, 377, 152}
    de_mano = [(p, q) for p, q in zip(suyo.lado["malla"], suyo.lado["foto"]) if p[0] > 0.060 or p[1] < -0.13]
    escala, cero = PERFIL_FOTO
    puntos = [((fondo, cero[1] - py * escala if int(i) in borde else suyo.meta[int(i)][1]), (px, py)) for i, fondo, px, py in suyo.fondo
              if math.hypot((suyo.meta[int(i)][0] - ojo.x) / 0.0150, suyo.meta[int(i)][1] / 0.0080) >= 1]
    puntos += [((0.025, -0.112), (371.0, 823.0))]  # Donde la barbilla se junta con el cuello.
    suyo.lado["malla"], suyo.lado["foto"] = (np.array([q[k] for q in de_mano + puntos], float) for k in (0, 1))


# Lo que se resiste la cabeza de serie a doblarse. Con menos asoman bollos; con más se pierden el hueso de la ceja y la mandíbula.
RIGIDEZ = 20


class Sencilla:
    """La malla de serie, antes de afinarla: sus rayas rodean los ojos y la boca y bajan por la nariz, como en una cara de verdad."""

    def __init__(self, cuerpo):
        self.malla = cuerpo.data.copy()
        self.puntos = len(self.malla.vertices)
        self.e = np.array([a.vertices[:] for a in self.malla.edges])
        self.cuantos = np.maximum(np.bincount(self.e.ravel(), minlength=self.puntos), 1)[:, None]

    def doblez(self, s, vuelta=False):
        """Lo que cada punto se aparta de la media de sus vecinos; con `vuelta`, la operación traspuesta."""
        q = s / self.cuantos if vuelta else s
        suma = np.column_stack([np.bincount(self.e[:, 0], q[self.e[:, 1], k], self.puntos) + np.bincount(self.e[:, 1], q[self.e[:, 0], k], self.puntos) for k in range(3)])
        return s - (suma if vuelta else suma / self.cuantos)

    def suave(self, d, firme):
        """El movimiento más liso que se parece a `d` (gradiente conjugado); `firme`, cuánto manda cada punto."""
        A = lambda s: firme * s + RIGIDEZ * self.doblez(self.doblez(s), True)
        s = d.copy()
        r = firme * d - A(s)
        p, rr = r.copy(), (r * r).sum()
        meta = rr * 1e-10
        for _ in range(1500):
            if rr <= meta:
                break
            Ap = A(p)
            a = rr / (p * Ap).sum()
            s += a * p
            r -= a * Ap
            rr, antes = (r * r).sum(), rr
            p = r + rr / antes * p
        return s

    def afinar(self, s):
        """Lo mismo, en los puntos de la malla fina."""
        malla = self.malla.copy()
        malla.vertices.foreach_set("co", s.ravel())
        o = bpy.data.objects.new("sencilla", malla)
        bpy.context.scene.collection.objects.link(o)
        rostro.afinar_malla(o)
        fina = np.array([w.co[:] for w in o.data.vertices])
        bpy.data.objects.remove(o, do_unlink=True)
        return fina


def amansar(cuerpo, pestañas, sencilla, serie, medidas):
    """La cara de Dan, como un solo estirón suave de la cabeza de serie, hecho sobre su malla sencilla. Los ajustes de antes mueven cada
    punto por su cuenta y dejaban arrugas y bollos que una cara no tiene: de ellos se toma adónde va cada rasgo, no la forma."""
    P = np.array([w.co[:] for w in cuerpo.data.vertices])
    d = (P - serie)[: sencilla.puntos]
    x, z = np.abs(P[: sencilla.puntos, 0]), P[: sencilla.puntos, 2] - medidas.ojo.z
    firme = 1 + 3 * rostro.suave(0.007, 0.003, x) * rostro.suave(0.0, 0.01, medidas.ojo.y + 0.03 - P[: sencilla.puntos, 1])  # El perfil manda algo más.
    F = serie + sencilla.afinar(sencilla.suave(d, firme[:, None]))
    cambia = np.linalg.norm(F - P, axis=1) * 1000
    print(f"AMANSAR media {cambia[P[:, 2] > medidas.ojo.z - 0.13].mean():.2f} mm, hasta {cambia.max():.1f}")
    arbol = KDTree(len(P))
    for i, q in enumerate(P):
        arbol.insert(q, i)
    arbol.balance()
    for w in pestañas.data.vertices:
        cerca = arbol.find_n(w.co, 6)
        pesa = np.array([1 / (q[2] + 1e-4) for q in cerca])
        w.co += Vector(((F - P)[[q[1] for q in cerca]] * pesa[:, None]).sum(0) / pesa.sum())
    cuerpo.data.vertices.foreach_set("co", F.ravel())
    cuerpo.data.update()


def achatar(cuerpo, medidas, desde=0.045, alto=0.1055):
    """El cráneo de serie es más alto que el del retrato: se baja lo que pasa de la frente. Metros desde los ojos."""
    ojo = medidas.ojo.z
    k = (alto - desde) / (max(w.co.z for w in cuerpo.data.vertices) - ojo - desde)
    print(f"CRANEO k {k:.3f}")
    for w in cuerpo.data.vertices:
        z = w.co.z - ojo - desde
        if z > 0:
            w.co.z = ojo + desde + z * (1 + (k - 1) * v.suave(0, 0.03, z))
    # Y algo más corto por detrás.
    empieza, fin = medidas.ojo.y + 0.120, medidas.ojo.y + 0.160
    nuca = max(w.co.y for w in cuerpo.data.vertices if ojo < w.co.z < ojo + 0.06)
    k = (fin - empieza) / (nuca - empieza)
    print(f"CRANEO por detrás k {k:.3f}")
    for w in cuerpo.data.vertices:
        if w.co.y > empieza and w.co.z > ojo - 0.09:
            w.co.y = empieza + (w.co.y - empieza) * (1 + (k - 1) * v.suave(ojo - 0.09, ojo - 0.03, w.co.z))


def cabeza(cuerpo, rig, suyo, centro):
    medidas = rostro.Medidas(cuerpo)
    barba.crecer(cuerpo, rig, medidas, Barba)
    orejas = tocado.Orejas(cuerpo, medidas.ojo)
    # El moño, donde en el retrato.
    coleta.EJE = (Vector((0, medidas.ojo.y + 0.099, medidas.ojo.z + 0.102)) - centro).normalized()
    casco = coleta.peinar(cuerpo, rig, centro, orejas)
    malla = coleta.nacimiento(centro, casco, suyo, medidas, orejas.craneo)
    rostro.hornear(cuerpo, medidas, TONO, coleta.raices(malla), (centro, coleta.EJE), np.array(coleta.RAIZ), retrato.pintar(suyo, TONO, aclara=0.35, frente=0.30, pelo=True, viva=0.9), fuerza_relieve=0.75,
                   hebras=0.008, sombra=0.90, libre=orejas.es, despeja=0.9,
                   fotos=lambda: (suyo.media, (retrato.de_perfil(suyo, cuerpo, medidas, 1.2, 0.9), retrato.de_manos(suyo, cuerpo, rig, palma=True), retrato.de_manos(suyo, cuerpo, rig))))
    return medidas, coleta.capa(rig, centro, suyo, medidas, malla, orejas)


def recortar_cuerpo(cuerpo, rig):
    """Solo la piel que se ve: la cabeza, el cuello hasta dentro del de la túnica, y las manos. Debajo de la ropa no hay cuerpo: asomaba."""
    bm = bmesh.new()
    bm.from_mesh(cuerpo.data)
    ve = lambda p: (p.z > 1.405 and abs(p.x) < 0.080 + 0.05 * (p.z > 1.47)) or (p.z > 1.30 and p.y < -0.035 and abs(p.x) < 0.052) or (abs(p.x) > 0.25 and cortesano.en_antebrazo(rig, p) > 0.6)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if not ve(f.calc_center_median())], context="FACES")
    for f in bm.faces:
        f.material_index = 0
    bm.to_mesh(cuerpo.data)
    bm.free()
    while len(cuerpo.data.materials) > 1:
        cuerpo.data.materials.pop()


def vestido():
    """El cuerpo, en su postura y con la ropa ya caída y cosida; la cara y el pelo van después."""
    cuerpo, rig = humano()
    entero = cuerpo.copy()  # Para que la tela choque con el cuerpo completo.
    entero.data = cuerpo.data.copy()
    bpy.context.scene.collection.objects.link(entero)
    recortar_cuerpo(cuerpo, rig)
    caidos = {}
    for lado, s in (("Left", 1), ("Right", -1)):  # Hombros caídos: sin esto quedan de percha.
        caidos[lado + "Shoulder"] = q = animacion.girar(rig, lado + "Shoulder", (animacion.Y, 10 * s))
        rig.pose.bones[v.H + lado + "Shoulder"].rotation_mode = "QUATERNION"
        rig.pose.bones[v.H + lado + "Shoulder"].rotation_quaternion = q
    bpy.context.view_layer.update()
    # De pie, los dos brazos colgando; la tela cae además con los codos doblados, las manos hacia el cinto.
    postura = caidos | animacion.recoger_manos(rig, {lado: ((s * 0.262, -0.085, 0.870), animacion.Y, Vector((s * 0.04, -0.20, -1))) for lado, s in (("Left", 1), ("Right", -1))}, cierre=-1.3, junta=0.85)
    doblada = caidos | animacion.recoger_manos(rig, {lado: ((s * 0.125, -0.265, 1.075), -animacion.Z, Vector((-s * 0.80, -0.55, -0.15))) for lado, s in (("Left", 1), ("Right", -1))}, cierre=-1.3, junta=0.85)
    acciones = {"Reposo": animacion.accion(rig, "Reposo", 5.0, animacion.quieta(rig), postura)}
    rig.animation_data.action = acciones["Reposo"]
    bpy.context.scene.frame_set(0)
    prendas = gala.vestir(entero, rig, postura, doblada)
    bpy.data.objects.remove(entero, do_unlink=True)
    return cuerpo, rig, acciones, prendas


def espalda(prendas):
    """Por dónde va la espalda ya vestida, para que el pelo descanse en ella."""
    junta = bmesh.new()
    for o in prendas:
        puesta = telas.copia_en_postura(o, "puesta")
        junta.from_mesh(puesta.data)
        bpy.data.objects.remove(puesta, do_unlink=True)
    arbol = v.BVHTree.FromBMesh(junta)
    junta.free()

    def tras(x, z):
        q = arbol.ray_cast(Vector((x, 0.6, z)), Vector((0, -1, 0)), 0.62)[0]
        return q.y if q else 0.05

    return tras


def encuellar(cuerpo, prendas):
    """Los cuellos rodean el del retrato, más ancho que el de serie con que se cortaron. El granate y el crudo se rehacen como
    dos tiras que nacen de la orilla de la cenefa, para que asomen parejos de un lado al otro."""
    arbol, FILAS, COLUMNAS = v.arbol(cuerpo), 72, 9
    cerca, huesos = KDTree(len(cuerpo.data.vertices)), {g.index: g.name for g in cuerpo.vertex_groups if g.name.startswith(v.H)}
    for w in cuerpo.data.vertices:
        cerca.insert(w.co, w.index)
    cerca.balance()

    def de_la_piel(q):
        reparto = {}
        for _, i, d in cerca.find_n(Vector(q), 4):
            for g in cuerpo.data.vertices[i].groups:
                if g.group in huesos:
                    reparto[huesos[g.group]] = reparto.get(huesos[g.group], 0) + g.weight / (d + 0.004)
        total = sum(reparto.values())
        return {h: x / total for h, x in reparto.items()}

    for lado in "LR":
        nubes, granate, crudo = (next(o for o in prendas if o.name == f"tunica-solapa-{t}-{lado}") for t in ("nubes", "granate", "crudo"))
        P = np.array([w.co[:] for w in nubes.data.vertices]).reshape(FILAS, COLUMNAS, 3)
        reves = abs(P[20, 0, 0]) > abs(P[20, 8, 0])  # La columna 0, por fuera.

        def aparta(q, hueco, tope=None):
            """Fuera de la piel al menos `hueco`; y, si hay `tope`, no más lejos que él."""
            pie, normal, _, lejos = arbol.find_nearest(Vector(q))
            d = (Vector(q) - pie).dot(normal)
            if pie.z < 1.31 or lejos > 0.03:
                return q
            quiere = max(d, hueco) if tope is None else min(max(d, hueco), tope)
            return np.array(Vector(q) + normal * (quiere - d))

        dentro = np.linspace(0, 1, COLUMNAS)[:: 1 if reves else -1]  # Solo la mitad que toca el cuello: la de fuera descansa en los hombros.
        saca = np.array([[(aparta(q, 0.0062) - q) * v.suave(0.35, 0.75, k) for q, k in zip(fila, dentro)] for fila in P])
        for _ in range(3):  # Repartido entre los vecinos, sin quitar a nadie lo suyo.
            m = np.pad(saca, ((1, 1), (1, 1), (0, 0)), mode="edge")
            media = (m[:-2, 1:-1] + m[2:, 1:-1] + m[1:-1, :-2] + m[1:-1, 2:]) / 4
            saca = np.where(np.linalg.norm(media, axis=2, keepdims=True) > np.linalg.norm(saca, axis=2, keepdims=True), media, saca)
        P = P + saca
        nubes.data.vertices.foreach_set("co", P.ravel())
        nubes.data.normals_split_custom_set([(0, 0, 0)] * len(nubes.data.loops))
        nubes.data.update()
        orden = P[:, ::-1] if reves else P  # 0, la orilla de dentro.
        orilla, hacia = orden[:, 0].copy(), orden[:, 0] - orden[:, 2]
        hacia /= np.linalg.norm(hacia, axis=1, keepdims=True)
        largo = np.r_[0, np.cumsum(np.linalg.norm(np.diff(orilla, axis=0), axis=1))]
        nombres = {g.index: g.name for g in nubes.vertex_groups}
        pesos = [{nombres[g.group]: g.weight for g in nubes.data.vertices[i * COLUMNAS + (8 if reves else 0)].groups} for i in range(FILAS)]
        print("CUELLO", lado, orilla[0].round(3), orilla[-1].round(3))
        for o, hueco, desde, delante, detras in ((granate, 0.0038, -0.021, 0.0060, 0.0055), (crudo, 0.0016, 0.0030, 0.0250, 0.0150)):
            Q = np.zeros((FILAS, COLUMNAS, 3))
            for i in range(FILAS):
                asoma = detras + (delante - detras) * v.suave(0.0, -0.075, orilla[i, 1])
                for j, t in enumerate(np.linspace(desde, asoma, COLUMNAS)):
                    q = orilla[i] + hacia[i] * t
                    Q[i, j] = aparta(q, hueco, hueco + 0.0004) if q[2] > 1.36 else q
            for _ in range(8):
                Q[1:-1] = (Q[:-2] + 2 * Q[1:-1] + Q[2:]) / 4
            for i in range(FILAS):  # Más abajo, en el escote, por detrás de la cenefa.
                normal = np.cross(hacia[i], orilla[min(i + 1, FILAS - 1)] - orilla[max(i - 1, 0)])
                normal /= np.linalg.norm(normal)
                normal *= np.sign(normal @ (orilla[i] - np.array([0, 0.02, orilla[i, 2]])))
                k = v.suave(1.40, 1.36, orilla[i, 2])
                Q[i] -= normal * k * (0.0062 - hueco)
                if o is crudo:  # Su orilla, bien metida bajo el granate: asomaba a través de él.
                    Q[i, :3] -= normal * np.array([[0.0022], [0.0012], [0.0004]]) * v.suave(1.52, 1.47, orilla[i, 2])
            for _ in range(10):
                Q[1:-1] = (Q[:-2] + 2 * Q[1:-1] + Q[2:]) / 4
            Q = np.array([[aparta(q, hueco) for q in fila] for fila in Q])
            mat = o.data.materials[0]
            malla = bpy.data.meshes.new(o.name)
            caras = [(i * COLUMNAS + j, i * COLUMNAS + j + 1, (i + 1) * COLUMNAS + j + 1, (i + 1) * COLUMNAS + j) for i in range(FILAS - 1) for j in range(COLUMNAS - 1)
                     if Q[i, j, 2] > gala.CRUCE]
            malla.from_pydata(Q.reshape(-1, 3).tolist(), [], caras)
            malla.materials.append(mat)
            uv = malla.uv_layers.new(name="UVMap").data
            for cara in malla.polygons:
                cara.use_smooth = True
                for b, k in zip(cara.loop_indices, cara.vertices):
                    uv[b].uv = (k % COLUMNAS / 8 * 0.4, largo[k // COLUMNAS] / 0.08)
            o.data = malla
            o.vertex_groups.clear()
            for i, suyos in enumerate(pesos):
                for j in range(COLUMNAS):
                    # Lo que toca la garganta se mueve con ella: al levantar la cara, la piel lo atravesaba a mordiscos.
                    k = v.suave(0, 0.45, j / 8) * v.suave(1.35, 1.41, Q[i, j, 2]) if o is crudo else 0
                    piel = de_la_piel(Q[i, j]) if k else {}
                    for nombre in {**suyos, **piel}:
                        g = o.vertex_groups.get(nombre) or o.vertex_groups.new(name=nombre)
                        g.add([i * COLUMNAS + j], suyos.get(nombre, 0) * (1 - k) + piel.get(nombre, 0) * k, "REPLACE")
            fuera = [c.normal.dot(arbol.find_nearest(c.center)[1]) for c in malla.polygons]
            if sum(fuera) < 0:
                malla.flip_normals()
            bm = bmesh.new()
            bm.from_mesh(malla)
            bmesh.ops.delete(bm, geom=[w for w in bm.verts if not w.link_faces], context="VERTS")
            bm.to_mesh(malla)
            bm.free()
    # La piel que ya tapan los cuellos, fuera: asomaba por los hombros.
    tapa = ropa.de_objetos(*(o for o in prendas if "solapa" in o.name))
    bm = bmesh.new()
    bm.from_mesh(cuerpo.data)
    cubre = {w for w in bm.verts if 1.25 < w.co.z < 1.46 and (tapa.ray_cast(w.co, w.normal, 0.04)[0] or abs(w.co.x) > 0.075)}
    for _ in range(3):  # Con margen: se queda la que toca el borde.
        cubre = {w for w in cubre if all(a.other_vert(w) in cubre for a in w.link_edges)}
    bmesh.ops.delete(bm, geom=[c for c in bm.faces if all(w in cubre for w in c.verts)], context="FACES")
    bm.to_mesh(cuerpo.data)
    bm.free()


def aligerar(o, quedan, deja=None):
    """Junta los puntos que menos forma dan hasta que quede esa parte de los triángulos. `deja(punto)`: de 0, intocable, a 1.
    Los datos de cada punto (dibujo, pesos y las otras caídas de la tela) van con él."""
    malla = o.data
    malla.calc_loop_triangles()
    antes = len(malla.loop_triangles)
    # Las normales propias se guardan según los triángulos vecinos y al juntarlos dejan de valer: viajan como dato de cada punto y se reponen.
    propias = malla.has_custom_normals
    if propias:
        esquina, suma = np.zeros(len(malla.loops) * 3), np.zeros((len(malla.vertices), 3))
        malla.corner_normals.foreach_get("vector", esquina)
        punto = np.array([l.vertex_index for l in malla.loops])
        np.add.at(suma, punto, esquina.reshape(-1, 3))
        suma /= np.maximum(np.linalg.norm(suma, axis=1, keepdims=True), 1e-9)
        print("NORMALES", o.name, np.quantile((suma[punto] * esquina.reshape(-1, 3)).sum(1), (0, 0.001, 0.01, 0.1)).round(3))
        malla.attributes.new("mira", "FLOAT_VECTOR", "POINT").data.foreach_set("vector", suma.ravel())
    grupo = o.vertex_groups.new(name="aligera")
    for w in malla.vertices:
        grupo.add([w.index], deja(w) if deja else 1.0, "REPLACE")
    mod = o.modifiers.new("aligera", "DECIMATE")
    mod.ratio, mod.vertex_group, mod.use_collapse_triangulate = quedan, "aligera", True
    with bpy.context.temp_override(object=o, active_object=o):
        while o.modifiers[0] != mod:
            bpy.ops.object.modifier_move_up(modifier="aligera")
        bpy.ops.object.modifier_apply(modifier="aligera")
    o.vertex_groups.remove(o.vertex_groups["aligera"])
    malla = o.data
    if propias:
        mira = np.zeros(len(malla.vertices) * 3)
        malla.attributes["mira"].data.foreach_get("vector", mira)
        mira = mira.reshape(-1, 3)
        malla.attributes.remove(malla.attributes["mira"])
        malla.normals_split_custom_set_from_vertices(mira / np.maximum(np.linalg.norm(mira, axis=1, keepdims=True), 1e-9))
    malla.calc_loop_triangles()
    print(f"ALIGERA {o.name}: {antes} -> {len(malla.loop_triangles)}")


def aligerar_todo(cuerpo, medidas):
    """La cara se queda entera, que se ve de cerca al hablar; se aligera lo que no se nota: manos, el cráneo bajo el pelo y la tela lisa."""
    ojo = medidas.ojo

    def suelto(w):
        x, y, z = abs(w.co.x), w.co.y - ojo.y, w.co.z - ojo.z
        if x > 0.2:
            return 1.0
        return 1.0 if z > 0.085 or (z > -0.02 and y > 0.115) else 0.0

    aligerar(cuerpo, 0.75, suelto)  # Con menos, las yemas y la muñeca salen a picos.
    for o in [o for o in bpy.data.objects if o.name in ("tunica-tunica", "tunica-cinto", "tunica-jade")]:
        junta, orilla = {}, {}
        for cara in o.data.polygons:  # La raya entre dos telas y los bordes, quietos: si no, ondulan.
            for a in cara.edge_keys:
                junta.setdefault(a, set()).add(cara.material_index)
                orilla[a] = orilla.get(a, 0) + 1
        quietos = {k for a, m in junta.items() if len(m) > 1 or orilla[a] == 1 for k in a}
        if arrugas.CAPA in o.data.uv_layers:  # Y donde se parte el dibujo de las arrugas.
            suyo, capa = {}, o.data.uv_layers[arrugas.CAPA].data
            for b in o.data.loops:
                suyo.setdefault(b.vertex_index, set()).add(tuple(round(c, 4) for c in capa[b.index].uv))
            quietos |= {i for i, q in suyo.items() if len(q) > 1}
        if "canto" in o.data.attributes:  # Y el grueso de la tela.
            quietos |= {i for i, d in enumerate(o.data.attributes["canto"].data) if d.value > 0.5}
            o.data.attributes.remove(o.data.attributes["canto"])
        aligerar(o, 0.45, lambda w: 0.0 if w.index in quietos else 1.0)


def main():
    args = base.argumentos()
    cuerpo, rig, acciones, prendas = vestido()
    tras = espalda(prendas)
    rig.data.pose_position = "REST"  # La cara se mide y se pinta de frente, sin inclinar.
    bpy.context.view_layer.update()
    suyo = retrato.Retrato("dan")
    centro = poner_cara(cuerpo, rig, suyo)
    medidas, casco = cabeza(cuerpo, rig, suyo, centro)
    encuellar(cuerpo, prendas)
    coleta.cabellera(rig, centro, casco, tocado.Orejas(cuerpo, medidas.ojo), tras, suyo, medidas.ojo)
    aligerar_todo(cuerpo, medidas)
    rig.data.pose_position = "POSE"
    bpy.context.view_layer.update()
    # La boca está cerrada: los dientes los pone el juego.
    bpy.data.objects.remove(next(o for o in bpy.data.objects if "teeth" in o.name), do_unlink=True)
    for o in bpy.data.objects:  # Al unirlas, las piezas sin color propio quedarían en negro.
        if o.type == "MESH" and "mechon" not in o.data.color_attributes and o != cuerpo:
            capa = o.data.color_attributes.new("mechon", "FLOAT_COLOR", "POINT")
            capa.data.foreach_set("color", np.ones(len(o.data.vertices) * 4, np.float32))
    for m in bpy.data.materials:  # El juego reconoce su cara por este nombre.
        m.name = m.name.replace("cortesano.", "principe.")
    base.juntar("vestuario", ("tunica", "pelo", "horquilla"))
    altura = max(w.co.z for w in cuerpo.data.vertices)
    m, k = rostro.Medidas(cuerpo), ALTURA / altura  # Para src/boca.ts.
    print(f"BOCA y {m.boca * k:.4f}, z {-m.fondo(0, m.boca) * k:.4f}, comisura {m.semiboca * k:.4f}, nariz {m.nariz * k:.4f}, barbilla {m.barbilla * k:.4f}")
    if args.capturas:
        base.estudio()
        base.capturar(args.capturas, "dan", altura, args.solo_cara, rig, acciones)
    for objeto in bpy.data.objects:
        if not objeto.parent and objeto.type in ("MESH", "ARMATURE"):
            objeto.scale *= ALTURA / altura
    if args.blend:
        bpy.ops.file.pack_all()
        bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(args.blend))
    if args.glb:
        base.exportar(args.glb, 4096, comprimir=True)


if __name__ == "__main__":
    main()
