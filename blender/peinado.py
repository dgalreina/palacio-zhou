"""Peinado de la protagonista: raya al medio, dos alas que bajan por la sien, tapan la oreja y
se recogen atrás, un lazo alto abierto con una cadenita de oro y el resto suelto por la espalda.

Todo son mechones con transparencia (mechones.py) sobre un casco opaco (vestuario.peinar).
"""
import math

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

import vestuario as v
from mechones import FONDO, LUZ, SUELTO, TIRAS, TOPE, material_melena, textura_mechones

NEGRO = (0.0155, 0.0122, 0.0118)  # Negro cálido: el color de los mechones con luz.
MONO = Vector((0, 0.34, 0.94)).normalized()  # Hacia dónde sale el moño, desde el centro del cráneo.
LARGO = 1.02  # Altura a la que acaban las puntas de atrás.
CENTRO = v.CRANEO
# La melena cuelga de cadenas de huesos que el juego mueve con inercia (src/melena.ts). La de debajo sale
# de la nuca y cuelga del pecho; la de encima sale de debajo del lazo, baja por la cabeza y cuelga de ella.
# (hueso del que cuelga, cuántas cadenas, hasta dónde llegan a los lados, cuánto se separan, altura, tramos)
CADENAS = {"Melena": ("Spine2", 8, 0.90, 0.010, 1.47, 5), "Coleta": ("Head", 7, 0.86, 0.018, 1.665, 8)}


def dir_(az, el):
    """Dirección desde el centro del cráneo: `az` desde la cara hacia su izquierda, `el` hacia arriba (grados)."""
    az, el = math.radians(az), math.radians(el)
    return Vector((math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el)))


def lerp(a, b, t):
    return a + (b - a) * t


def cadenas(rig, m):
    """Crea los huesos de la melena. Devuelve por capa sus cadenas: (sitio de -1 a 1, (capa, número))."""
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    huesos, centros = rig.data.edit_bones, []
    for nombre, (cuelga, cuantas, hasta, fuera, alto, tramos) in CADENAS.items():
        capa = []
        for k in range(cuantas):
            q = hasta * (2 * k / (cuantas - 1) - 1)
            # Por la cabeza, pegada al cráneo; desde la nuca, por la espalda.
            craneo = sorted((p.z, p.x, p.y) for p in (CENTRO + d * (m.radio(d) + fuera * 0.5) for d in (dir_(180 - 62 * q, el) for el in range(-20, 71, 3))))
            alturas, xs, ys = zip(*craneo)
            puntos = []
            for i in range(tramos + 1):
                z = lerp(alto, LARGO, i / tramos)
                baja = v.suave(1.56, 1.42, z)
                x = lerp(float(np.interp(z, alturas, xs)), 0.085 * q * lerp(1, 0.90, v.suave(1.47, LARGO, z)), baja)
                espalda = max(m.espalda(x, z), 0.045 if z > 1.42 else -1) + fuera
                puntos.append(Vector((x, lerp(float(np.interp(z, alturas, ys)), espalda, baja), z)))
            padre = huesos[v.H + cuelga]
            for i in range(tramos):
                b = huesos.new(f"{v.H}{nombre}{k}_{i}")
                b.head, b.tail, b.parent, b.use_deform = puntos[i], puntos[i + 1], padre, True
                padre = b
            capa.append((q, (nombre, k)))
        centros.append(capa)
    bpy.ops.object.mode_set(mode="OBJECT")
    return centros


def pesos_cadena(cual, z):
    """Reparto de un punto a la altura `z` entre la cabeza y los dos huesos más cercanos de su cadena."""
    nombre, numero = cual
    alto, tramos = CADENAS[nombre][4:]
    cabeza = v.suave(alto - 0.06, alto + 0.04, z) if nombre == "Melena" else v.suave(alto - 0.10, alto, z)
    t = min(max((alto - z) / (alto - LARGO) * tramos - 0.5, 0), tramos - 1)
    i = min(int(t), tramos - 2)
    return {"Head": cabeza, f"{nombre}{numero}_{i}": (1 - cabeza) * (1 - t + i), f"{nombre}{numero}_{i + 1}": (1 - cabeza) * (t - i)}


class Melena:
    """Va juntando tiras y al final hace una sola malla."""

    def __init__(self, cuerpo):
        self.vertices, self.caras, self.uvs, self.pesos, self.colores, self.fueras = [], [], [], [], [], []
        self.cadena = None  # A qué cadena de huesos va lo que se añada; ninguna, a la cabeza.
        self.alas = False  # Cuando ya están puestas, lo demás se apoya en ellas.
        self.cabeza = v.arbol(cuerpo)
        self.casco = v.arbol(bpy.data.objects["pelo-casco"])
        junta = bmesh.new()
        for o in bpy.data.objects:
            if o.type == "MESH" and o.name.startswith(("tunica", "cuello")):
                junta.from_mesh(o.data)
        self.ropa = BVHTree.FromBMesh(junta)
        junta.free()

    def radio(self, d):
        """Hasta dónde llega la cabeza, ya con el casco, en esa dirección."""
        r = max(0.08, self.alas and bulto(d))
        for arbol in (self.cabeza, self.casco):
            choque = arbol.ray_cast(CENTRO + d * 0.3, -d, 0.25)[0]
            if choque:
                r = max(r, (choque - CENTRO).length)
        return r

    def sobre(self, guias, n, alza):
        """Curva pegada a la cabeza que pasa por esas direcciones; `alza(t)` la despega."""
        linea, _ = v.curva([dir_(*g) for g in guias], n)
        linea = [d.normalized() for d in linea]
        radios = [self.radio(d) for d in linea]
        for _ in range(3):
            radios = [(radios[max(i - 1, 0)] + 2 * r + radios[min(i + 1, n - 1)]) / 4 for i, r in enumerate(radios)]
        return [CENTRO + d * (r + alza(i / (n - 1))) for i, (d, r) in enumerate(zip(linea, radios))]

    def espalda(self, x, z):
        choque = self.ropa.ray_cast(Vector((x, 0.6, z)), Vector((0, -1, 0)), 0.9)[0]
        return choque.y if choque else 0.04

    def pecho(self, x, z):
        choque = self.ropa.ray_cast(Vector((x, -0.6, z)), Vector((0, 1, 0)), 0.9)[0]
        return choque.y if choque else -0.06

    def caer(self, p, x_fin, z_fin, fuera, onda, fase, n=11):
        """De un punto de la cabeza hacia abajo, por la nuca y la espalda."""
        hilo = []
        for i in range(1, n + 1):
            t = i / n
            z = lerp(p.z, z_fin, t)
            x = lerp(p.x, x_fin, v.suave(0, 0.75, t)) + onda * math.sin(6.5 * t + fase) * v.suave(0.2, 0.8, t)
            y = lerp(p.y, self.espalda(x, min(z, 1.40)) + fuera, v.suave(1.56, 1.36, z)) if z > 1.36 else self.espalda(x, z) + fuera
            if z < 1.50:  # Por encima también del cuello del vestido.
                y = max(y, self.espalda(x, z) + fuera)
            hilo.append(Vector((x, y + 0.35 * onda * math.cos(5 * t + fase), z)))
        return hilo

    def tira(self, linea, ancho, m, luz=1.0, brillo=lambda t: 1.0, fuera=None, raiz=0.35, punta=0.4, comba=0.0012, ladeo=None):
        """Una tira de tres columnas a lo largo de `linea`; `fuera(p)` es hacia dónde mira."""
        fuera = fuera or self.afuera
        n = len(linea)
        for _ in range(2):
            linea = [linea[0]] + [(linea[i - 1] + 2 * linea[i] + linea[i + 1]) / 4 for i in range(1, n - 1)] + [linea[-1]]
        puntos = []
        for i, p in enumerate(linea):
            t = i / (n - 1)
            va = (linea[min(i + 1, n - 1)] - linea[max(i - 1, 0)]).normalized()
            f = fuera(p)
            lado = va.cross(f)
            lado = lado.normalized() if lado.length > 1e-4 else Vector((1, 0, 0))
            grueso = ancho * lerp(raiz, 1, v.suave(0, 0.22, t)) * lerp(1, punta, v.suave(0.6, 1, t))
            puntos.append([p + lado * grueso * (c / 2 - 0.5) + f * comba * (c == 1) for c in range(3)])
        uv = lambda i, j: ((m + 0.02 + 0.96 * j / 2) / len(TIRAS), 0.994 - 0.988 * i / (n - 1))
        vs, c, u, _ = v.rejilla(puntos, uv, False, lambda i, j: 0)
        base = len(self.vertices)
        self.vertices.extend(vs)
        self.caras.extend([tuple(base + k for k in cara) for cara in c])
        self.uvs.extend(u)
        for k, p in enumerate(vs):
            self.pesos.append({"Head": 1} if self.cadena is None else pesos_cadena(self.cadena, p.z))
            q = min(luz * brillo((k // 3) / (n - 1)) / TOPE, 1)
            self.colores.append((q, q, q, 1))
            self.fueras.append((fuera(p) + ladeo[k // 3]).normalized() if ladeo else fuera(p))

    def mechon(self, hace, azar, tiras, alto, ancho, tono=1.0, brillo=lambda t: 1.0, fuera=None, tipos=LUZ, raiz=0.7, punta=0.6, hondo=0.62):
        """Un mechón: tiras que van juntas y abombadas, con su tono, sobre dos en sombra que marcan el hueco.
        `hace(x, alza)` da la línea de cada una; `x` va de -1 a 1 a lo ancho del mechón."""
        fuera = fuera or self.afuera
        medio = hace(0, 0)
        for k in range(tiras):
            fondo, suelto = k < 2, k == tiras - 1
            x = (-0.75, 0.75)[k] if fondo else azar.uniform(-1.05, 1.05) if suelto else 2 * (k - 1.5 + azar.uniform(-0.3, 0.3)) / (tiras - 3) - 1
            comba = math.sqrt(max(1 - x * x, 0))
            linea = hace(x, 0.0002 if fondo else alto * comba + azar.uniform(0.0003, 0.0009) + 0.0008 * suelto)
            ladeo = []
            for p, q in zip(linea, medio):
                f, d = fuera(p), p - q
                d -= f * d.dot(f)
                ladeo.append(d.normalized() * 0.42 * min(abs(x), 1) if d.length > 1e-5 else Vector((0, 0, 0)))
            tipo = FONDO[k] if fondo else int(azar.choice(SUELTO if suelto else tipos))
            luz = hondo if fondo else tono * azar.uniform(0.88, 1.13) * (0.80 + 0.24 * comba)
            self.tira(linea, ancho * (1.5 if fondo else azar.uniform(0.7, 1.2)), tipo, luz, brillo, fuera, raiz, punta, 0.0006, ladeo)

    def afuera(self, p):
        """Hacia fuera de la cabeza; por debajo de la nuca, hacia fuera del cuerpo."""
        baja = v.suave(1.52, 1.40, p.z)
        cabeza = (p - CENTRO).normalized()
        cuerpo = Vector((p.x * 0.9, (p.y - CENTRO.y) if p.y < -0.06 else 0.12, 0.0)).normalized()
        return cabeza.lerp(cuerpo, baja).normalized()

    def cerrar(self, rig, material):
        objeto = v.crear("pelo-tiras", rig, self.vertices, self.caras, self.uvs, [material], [0] * len(self.caras), self.pesos)
        malla = objeto.data
        capa = malla.color_attributes.new("mechon", "FLOAT_COLOR", "POINT")
        capa.data.foreach_set("color", np.array(self.colores, np.float32).ravel())
        for cara in malla.polygons:
            if cara.normal.dot(self.fueras[cara.vertices[0]]) < 0:
                cara.flip()
        malla.update()
        # La luz resbala por el pelo como un volumen, no tira a tira.
        malla.normals_split_custom_set_from_vertices(
            [(f * 0.82 + (w.normal if w.normal.dot(f) > 0 else -w.normal) * 0.18).normalized() for w, f in zip(malla.vertices, self.fueras)])
        print(f"PELO {len(self.caras) * 2} triángulos")


# Las alas: cada mechón nace en la raya, baja por la sien, da la vuelta bajo la oreja y vuelve
# hacia atrás. (azimut, elevación) del mechón de más afuera, que enmarca la cara, y del de más adentro.
ALA_FUERA = [(1.2, 36), (13, 32), (26, 24), (37, 12), (47, -4), (58, -22), (76, -38), (100, -45), (124, -36), (143, -16), (158, 8)]
ALA_DENTRO = [(5, 73), (17, 68), (34, 58), (53, 47), (71, 39), (89, 36), (106, 37), (123, 42), (139, 49), (153, 56), (165, 62)]
ALA_CENTRO, ALA_RADIOS = Vector((0.042, -0.038, 1.577)), Vector((0.043, 0.076, 0.055))


def bulto(d):
    """Hasta dónde llega el ala en esa dirección (0 si no pasa por ella)."""
    c = Vector(((ALA_CENTRO.x if d.x > 0 else -ALA_CENTRO.x), ALA_CENTRO.y, ALA_CENTRO.z)) - CENTRO
    k = lambda p: Vector((p.x / ALA_RADIOS.x, p.y / ALA_RADIOS.y, p.z / ALA_RADIOS.z))
    e, o = k(d), k(-c)
    a_, b_, c_ = e.dot(e), e.dot(o), o.dot(o) - 1
    dentro = b_ * b_ - a_ * c_
    return max((-b_ + math.sqrt(dentro)) / a_, 0) if dentro > 0 else 0


def ala(m, s, u, n=24, alza=0.0, corre=0.0):
    """Línea de un mechón del ala: `u`, que puede cambiar a lo largo, va de 0, el borde de la cara, a 1, junto al lazo."""
    en = u if callable(u) else lambda t: u
    guias = [dir_((lerp(a0, a1, en(i / 10)) + corre) * s, lerp(e0, e1, en(i / 10)) + corre * 0.4)
             for i, ((a0, e0), (a1, e1)) in enumerate(zip(ALA_FUERA, ALA_DENTRO))]
    linea = [d.normalized() for d in v.curva(guias, n)[0]]
    radios = []
    for i, d in enumerate(linea):
        t = i / (n - 1)
        cabeza, hueco, u = m.radio(d), bulto(d), en(t)
        lleno = (cabeza ** 12 + hueco ** 12) ** (1 / 12)
        # El borde se mete hacia la cara, como un rollo, para que no quede hueco detrás.
        mete = lerp(lerp(0.0, 0.55, v.suave(0.25, 0.6, t)), 1, v.suave(0, 0.20, u))
        sube = 0.006 * v.suave(0, 0.16, t) * (1 - 0.5 * v.suave(0.75, 1, t)) * v.suave(0, 0.12, u)  # Se ahueca al salir de la raya.
        radios.append(lerp(cabeza, lleno, mete) + sube)
    for _ in range(3):
        radios = [(radios[max(i - 1, 0)] + 2 * r + radios[min(i + 1, n - 1)]) / 4 for i, r in enumerate(radios)]
    return [CENTRO + d * (r + 0.0012 + alza * v.suave(0, 0.1, i / (n - 1)) - (0.007 + 0.95 * alza) * v.suave(0.84, 0.96, i / (n - 1))) for i, (d, r) in enumerate(zip(linea, radios))]


def lados(m, rig, azar):
    radial = lambda p: (p - CENTRO).normalized()
    for s in (1, -1):
        hilos = [ala(m, s, j / 27, 30, -0.0012) for j in range(28)]
        vs, c, uv, ind = v.rejilla([list(f) for f in zip(*hilos)], lambda i, j: (j / 27 * 2, 0.95 - 0.7 * i / 29), False, lambda i, j: 0)
        v.crear("pelo-ala", rig, vs, c, uv, [bpy.data.materials["pelo"]], ind, [{"Head": 1}] * len(vs))
        brillo = lambda t: 0.50 + 0.56 * v.suave(0.0, 0.24, t) + 0.08 * math.sin(math.pi * t) - 0.30 * v.suave(0.75, 1, t)

        def suelta(u0, medio, deriva, fase, serpea):
            """Mechón que se cruza un poco con los vecinos, se junta y se abre."""
            def hace(x, alza):
                u = lambda t: max(u0 + medio * x * (1 - 0.30 * math.sin(math.pi * t + fase * 0.2)) + deriva * math.sin(math.pi * t) + serpea * math.sin(8 * t + fase), -0.01)
                return ala(m, s, u, 24, alza)
            return hace

        cuantos = 19
        for g in range(cuantos):
            u0 = (g + azar.uniform(0.25, 0.75)) / cuantos if g else 0.012  # El primero remata la frente.
            grande = math.exp(azar.normal(0, 0.38))
            m.mechon(suelta(u0, 0.030 * grande, azar.normal(0, 0.022) * v.suave(0.05, 0.2, u0), azar.uniform(0, 6), 0.004), azar, 9, min(0.0024 * grande, 0.0036), 0.011 * grande,
                     math.exp(azar.normal(0, 0.15)), brillo, radial, raiz=0.35 if u0 < 0.08 else 0.7, punta=0.9, hondo=0.76)
        for g in range(15):  # Por encima, mechones finos que se separan del resto.
            u0 = azar.uniform(0.06, 0.95)
            hace = suelta(u0, 0.010, azar.normal(0, 0.05), azar.uniform(0, 6), 0.006)
            sube = azar.uniform(0.0008, 0.0022)
            m.mechon(lambda x, alza: hace(x, alza + sube), azar, 6, 0.0014, 0.006, 1.10 * math.exp(azar.normal(0, 0.2)), brillo, radial, raiz=0.5, punta=0.7)
        for u0, deriva in ((0.30, 0.16), (0.52, -0.15), (0.72, 0.13)):  # Tres anchos que cruzan a los demás.
            hace = suelta(u0, 0.026, deriva, azar.uniform(0, 6), 0.004)
            m.mechon(lambda x, alza: hace(x, alza + 0.0014), azar, 9, 0.0016, 0.010, 1.04, brillo, radial, raiz=0.6, punta=0.9, hondo=0.8)
        for k in range(26):  # Pelitos que se escapan, sobre todo del borde.
            u = azar.uniform(0.0, 0.06) if k % 2 else azar.uniform(0, 1)
            linea = ala(m, s, u, 24, azar.uniform(0.0012, 0.0030), azar.normal(0, 1.2))
            i = azar.integers(0, 10)
            m.tira(linea[i:i + 14], azar.uniform(0.004, 0.009), int(azar.choice(SUELTO)), 0.9, fuera=radial, raiz=0.2, punta=0.2)
        for k, u in enumerate((0.004, 0.018, 0.034)):  # Tiras llenas que cierran el borde de la cara, sin muescas.
            m.tira(ala(m, s, u, 40, 0.0006 + 0.0004 * k), 0.0075, FONDO[k], 0.74, brillo, radial, raiz=0.35, punta=0.8, comba=0.0006)
        for k in range(13):  # Y el pelo corto del nacimiento, solo en la frente: en la sien, de lado, se vería a trozos.
            nace, abre = azar.uniform(-0.002, 0.002), azar.uniform(0.4, 1.0)  # Se mete en abanico hacia el pelo.
            i = 2 + k  # Uno por sitio, para que no se amontonen.
            linea = ala(m, s, lambda t: nace + abre * max(t - i / 119, 0), 120, 0.0006)
            m.tira(linea[i:i + int(azar.integers(4, 7))], azar.uniform(0.0012, 0.0024), int(azar.choice(SUELTO)), 1.0, fuera=radial, raiz=0.5, punta=0.2, comba=0.0003)



def espalda(m, centros, azar):
    """Lo de detrás: cae desde debajo del lazo en mechones de distinto largo."""
    brillo = lambda t: 0.80 + 0.24 * v.suave(0, 0.25, t) + 0.05 * math.sin(9 * t)
    for capa, (cuantos, tiras, medio) in enumerate(((17, 8, 0.075), (19, 9, 0.060), (17, 7, 0.036))):
        for g in range(cuantos):
            q0 = 2 * (g + azar.uniform(0.15, 0.85)) / cuantos - 1  # De un hombro al otro.
            grande = math.exp(azar.normal(0, 0.22))
            az0, alto = 180 - 62 * q0, (1 - q0 * q0) * 42 + 18 + azar.uniform(-6, 6)
            fin = LARGO + 0.07 * q0 * q0 + 0.03 * capa + azar.uniform(-0.05, 0.13)
            debajo = 0.0135 + 0.0045 * capa if abs(q0) > 0.60 else 0  # Los de los lados nacen por debajo del ala.
            x_fin, onda, fase = 0.078 * q0 + azar.normal(0, 0.007 + 0.004 * capa), azar.uniform(0.005, 0.013), azar.uniform(0, 6.3)

            def hace(x, alza):
                q = q0 + medio * grande * x
                az = 180 - 66 * q
                linea = m.sobre([(az, alto + 12), (az, alto - 8), (az, alto * 0.4), (lerp(az, 180, 0.12), -22)], 9,
                                lambda t: 0.0055 - debajo * v.suave(1.4, 0.95, t) + alza * v.suave(0, 0.3, t) + 0.0045 * capa * v.suave(0, 0.3, t) + 0.004 * v.suave(0.4, 1, t))
                linea += m.caer(linea[-1], x_fin + 0.085 * medio * grande * x * 0.55, fin + 0.035 * abs(x) + azar.uniform(-0.02, 0.03),
                                0.008 + 0.0055 * capa + alza, onda, fase + 0.25 * x)
                return v.curva(linea[::2] + [linea[-1]], 20)[0]

            # Cada mechón va entero con una cadena: al moverse se separa de sus vecinos.
            m.cadena = min(centros[1 if capa else 0], key=lambda c: abs(c[0] - q0))[1]
            m.mechon(hace, azar, tiras, 0.0045 * grande, 0.013 * grande, math.exp(azar.normal(0, 0.24)) * (0.84 + 0.08 * capa), brillo, tipos=(4, 5, 5), raiz=0.2, punta=0.35)


def corona(m, azar):
    """Entre las alas y el lazo: mechones tirantes hacia arriba, que nacen por debajo de las alas."""
    for s in (1, -1):
        for g in range(15):
            az0 = lerp(10, 170, (g + azar.uniform(0.3, 0.7)) / 15)

            def hace(x, alza):
                az = az0 + 6.5 * x
                sube = [(az, 34 + 14 * abs(math.cos(math.radians(az)))), (az - 8, 52), (az - 14, 66), (az - 18, 78)]
                return m.sobre([(max(a, 5) * s, e) for a, e in sube], 10, lambda t: 0.0004 + alza + 0.002 * t)

            m.mechon(hace, azar, 7, 0.0026, 0.010, math.exp(azar.normal(0, 0.2)) * 0.92, lambda t: 0.75 + 0.3 * v.suave(0.2, 0.7, t), raiz=0.9, punta=0.6)


def tubo(m, rig, nombre, eje, grueso, azar, mechones, pasos=70, ancho=1.0, gira=1.2, filas=36, lado=Vector((1, 0, 0))):
    """Un cordón grueso de pelo a lo largo de `eje(t)`: mechones retorcidos juntos sobre un fondo opaco."""
    def marco(t):
        va = (eje(min(t + 0.01, 1)) - eje(max(t - 0.01, 0))).normalized()
        n1 = (lado - va * lado.dot(va)).normalized()
        return n1, va.cross(n1)

    aros = []
    for i in range(pasos):
        t = i / (pasos - 1)
        n1, n2 = marco(t)
        aros.append([eje(t) + (n1 * math.cos(b) * ancho + n2 * math.sin(b)) * grueso(t) * 0.90 for b in (2 * math.pi * k / 16 for k in range(16))])
    vs, c, uv, ind = v.rejilla(aros, lambda i, j: (j / 16, 0.3 + i / pasos * 0.65), True, lambda i, j: 0)
    v.crear(nombre, rig, vs, c, uv, [bpy.data.materials["pelo"]], ind, [{"Head": 1}] * len(vs))
    centros = [eje(i / (filas - 1)) for i in range(filas)]

    def fuera(p):
        i = min(range(filas), key=lambda i: (centros[i] - p).length)
        va = (centros[min(i + 1, filas - 1)] - centros[max(i - 1, 0)]).normalized()
        d = p - centros[i]
        return (d - va * d.dot(va)).normalized()

    for g in range(mechones):
        b0 = 2 * math.pi * (g + azar.uniform(-0.15, 0.15)) / mechones
        fase, grande = azar.uniform(0, 6), azar.uniform(0.85, 1.25)

        def hace(x, alza):
            linea = []
            for i in range(filas):
                t = i / (filas - 1)
                n1, n2 = marco(t)
                b = b0 + gira * t + math.pi / mechones * grande * x + 0.07 * math.sin(7 * t + fase)
                linea.append(eje(t) + (n1 * math.cos(b) * ancho + n2 * math.sin(b)) * (grueso(t) * 0.93 + alza))
            return linea

        m.mechon(hace, azar, 8, 0.0028, 2 * math.pi * grueso(0.5) / mechones * 0.36, math.exp(azar.normal(0, 0.2)), lambda t: 0.92 + 0.12 * math.sin(math.pi * t), fuera,
                 tipos=LUZ[:2], raiz=0.9, punta=0.9)


# El lazo de perfil, medido en la foto: (hacia delante, hacia arriba, medio grosor) desde su base.
LAZO = [(-0.024, -0.008, 0.0175), (-0.042, 0.014, 0.0180), (-0.046, 0.042, 0.0180), (-0.034, 0.068, 0.0190), (-0.010, 0.080, 0.0210),
        (0.015, 0.075, 0.0240), (0.029, 0.056, 0.0262), (0.027, 0.034, 0.0245), (0.015, 0.014, 0.0205), (0.000, 0.000, 0.0170)]


def lazo(m, rig, base, azar):
    """El lazo abierto de la coronilla y la vuelta de pelo que lo ata."""
    fino, _ = v.curva([Vector((g, -f, h)) for f, h, g in LAZO], 120)

    def en(t):
        q = min(max(t, 0), 1) * 119
        i = min(int(q), 118)
        return fino[i].lerp(fino[i + 1], q - i)

    tubo(m, rig, "pelo-lazo", lambda t: base + Vector((0, en(t).y, en(t).z)), lambda t: en(t).x, azar, 10, ancho=1.06)
    # La vuelta: un anillo tumbado que tapa el arranque.
    x = Vector((1, 0, 0))
    y = MONO.cross(x).normalized()
    aro = lambda t: base + (x * math.cos(2 * math.pi * t + 1.5) * 0.033 + y * math.sin(2 * math.pi * t + 1.5) * 0.040) + MONO * (0.000 + 0.006 * t)
    tubo(m, rig, "pelo-vuelta", aro, lambda t: 0.0125, azar, 6, ancho=1.25, gira=2.6, filas=26, lado=MONO)


def raya(m, rig):
    """La piel que asoma en la raya."""
    piel = v.material("raya", None, 0.7, (0.13, 0.068, 0.050))
    hilo = [dir_(0, lerp(35, 70, i / 15)) for i in range(16)]
    filas = []
    for i, d in enumerate(hilo):
        p = CENTRO + d * (m.radio(d) + 0.0010)
        ancho = 0.0006 * (1 - i / 15) ** 0.8
        filas.append([p + Vector((ancho * j + 0.0003 * math.sin(i * 1.7), 0, 0)) for j in (-1, 1)])
    vs, c, uv, ind = v.rejilla(filas, lambda i, j: (0, 0), False, lambda i, j: 0)
    v.crear("pelo-raya", rig, vs, c, uv, [piel], ind, [{"Head": 1}] * len(vs))


# La cadenita: cuelga del lazo, de delante atrás. (azimut, elevación)
CADENA = [(4, 79), (32, 70), (56, 59), (76, 47), (93, 39), (108, 38), (122, 45), (134, 56), (146, 70)]


def cadena(rig):
    """Cadena fina de oro que cuelga del lazo por cada lado, posada en el pelo."""
    oro = v.material("oro", None, 0.28, (0.86, 0.60, 0.26), 1.0)
    junta = bmesh.new()
    for o in bpy.data.objects:
        if o.type == "MESH" and o.name.startswith("pelo"):
            junta.from_mesh(o.data)
    pelo = BVHTree.FromBMesh(junta)
    junta.free()
    cuentas = []
    for s in (1, -1):
        guia = [dir_(az * s, el) for az, el in CADENA]
        linea, largo = v.curva(guia, 125)
        puntos = []
        for d in linea:
            d = d.normalized()
            choque = pelo.ray_cast(CENTRO + d * 0.3, -d, 0.3)[0]
            puntos.append((choque - CENTRO).length if choque else 0.12)
        for _ in range(4):
            puntos = [max(r, (puntos[max(i - 1, 0)] + 2 * r + puntos[min(i + 1, 124)]) / 4) for i, r in enumerate(puntos)]
        cuentas += [(CENTRO + d.normalized() * (r + 0.0007 - 0.012 * max(1 - k / 9, 1 - (124 - k) / 6, 0)), s) for k, (d, r) in enumerate(zip(linea, puntos))]
    vs, caras, uvs = [], [], []
    for p, s in cuentas:  # Cada cuenta, un octaedro redondeado por la luz.
        n, r = len(vs), 0.00078
        vs += [p + Vector(q) * r for q in ((1, 0, 0), (0, 1, 0), (-1, 0, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1))]
        for i in range(4):
            j = (i + 1) % 4
            caras += [(n + i, n + j, n + 4), (n + j, n + i, n + 5)]
            uvs += [((0, 0),) * 3] * 2
    v.crear("horquilla-cadena", rig, vs, caras, uvs, [oro], [0] * len(caras), [{"Head": 1}] * len(vs))


def fondo(m, centros, rig):
    """Paño opaco bajo la melena, para que no se vea la espalda entre los mechones."""
    hilos = []
    for j in range(22):
        q = 2 * j / 21 - 1
        az = 180 - 60 * q
        linea = m.sobre([(az, 20), (az, 0), (lerp(az, 180, 0.12), -22)], 6, lambda t: 0.0)
        linea += m.caer(linea[-1], 0.064 * q, LARGO + 0.17 + 0.05 * q * q, 0.006, 0, 0)
        hilos.append(v.curva(linea, 24)[0])
    vs, c, uv, ind = v.rejilla([list(f) for f in zip(*hilos)], lambda i, j: (j / 21 * 3, 0.95 - 0.6 * i / 23), False, lambda i, j: 0)
    pesos = []
    for p in vs:  # Repartido entre las dos cadenas vecinas: es un paño, no un mechón.
        q = min(max(p.x / 0.080, -0.899), 0.899)
        d = next(k for k in range(len(centros[0]) - 1) if centros[0][k + 1][0] >= q)
        (qa, a), (qb, b) = centros[0][d], centros[0][d + 1]
        parte, reparto = (q - qa) / (qb - qa), {}
        for numero, peso in ((a, 1 - parte), (b, parte)):
            for hueso, w in pesos_cadena(numero, p.z).items():
                reparto[hueso] = reparto.get(hueso, 0) + w * peso
        pesos.append(dict(sorted(reparto.items(), key=lambda r: -r[1])[:4]))
    v.crear("pelo-fondo", rig, vs, c, uv, [bpy.data.materials["pelo"]], ind, pesos)


def peinar(cuerpo, rig, nacimiento):
    """Pone todo el pelo. Devuelve el casco, cuyo borde es el nacimiento."""
    azar = np.random.default_rng(11)
    base, casco = v.peinar(cuerpo, rig, hitos=nacimiento, eje_mono=MONO, repite=5, rugosidad=0.55, borde=0.07,
                           color=tuple(0.6 * c for c in NEGRO))
    for nombre in ("pelo-mono", "horquilla", "horquilla-remate"):
        if nombre in bpy.data.objects:
            bpy.data.objects.remove(bpy.data.objects[nombre], do_unlink=True)
    m = Melena(cuerpo)
    base = CENTRO + MONO * (m.radio(MONO) + 0.004)
    raya(m, rig)
    corona(m, azar)
    lados(m, rig, azar)
    m.alas = True
    centros = cadenas(rig, m)
    fondo(m, centros, rig)
    espalda(m, centros, azar)
    m.cadena = None
    lazo(m, rig, base, azar)
    m.cerrar(rig, material_melena(*textura_mechones(azar, NEGRO)))
    cadena(rig)
    return casco
