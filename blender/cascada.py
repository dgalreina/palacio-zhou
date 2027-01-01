"""El pelo de Mi Ying (referencias/furen-dibujo.png): raya al medio, dos paños muy lisos que cubren la sien, pasan por detrás de la oreja y caen por la espalda;
abajo, a la altura de la faja, se juntan en una bola suave, los ciñe un anillo de jade con un cabo de su misma seda y siguen en una cola recta.
Sin mechones sueltos ni horquillas. Las capas y el dibujo del pelo son los de Yun (alas.py): una llena, otra por mechones encima, y pelitos."""
import math

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
import bmesh

import alas
import tocado
import peinado as p_
import ropa
import vestuario as v
from mechones import SUELTO, material_melena
from rostro import suave

CENTRO = Vector((0, -0.045, 1.600))
FILAS_CABEZA, FILAS, COLUMNAS = 36, 104, 48
# Donde empieza el paño, del centro de la frente a la patilla, en metros desde el ojo: (medio ancho, altura). Va algo por dentro del nacimiento, que está
# pintado en la piel con los pelos del retrato: con el paño justo en la orilla parecía una peluca.
FRENTE = ((0.0016, 0.0772), (0.016, 0.0775), (0.032, 0.0717), (0.0445, 0.0622), (0.0530, 0.0510), (0.0570, 0.0400), (0.0580, 0.0300))
# De ahí, visto de lado, cae en línea recta hacia la espalda y tapa la oreja entera: (hondura desde el ojo, altura).
SIEN = ((0.0265, 0.0190), (0.0330, 0.0050), (0.0390, -0.0110), (0.0460, -0.0270), (0.0540, -0.0420), (0.0640, -0.0560), (0.0760, -0.0680), (0.0890, -0.0780))
# La silueta de frente: a cada altura desde los ojos, el medio ancho del pelo.
SILUETA = ((-0.080, 0.0790), (-0.045, 0.0855), (-0.027, 0.0905), (0.0, 0.0935), (0.021, 0.0925), (0.036, 0.0890), (0.051, 0.0825), (0.066, 0.0750), (0.079, 0.0660), (0.088, 0.0570), (0.097, 0.0455), (0.105, 0.0320), (0.110, 0.0180), (0.113, 0.004))
# De perfil, lo de más atrás baja recto desde la nuca hasta media espalda: (altura, hondura). Siguiendo el cuello hacía una curva, y tiene mucho pelo.
RECTO = ((1.600, 0.0385), (1.290, 0.0950), (1.250, 0.0960), (1.205, 0.0920), (1.160, 0.0900), (1.100, 0.0850))
# Lo que cuelga, por alturas: medio ancho, lo que abulta sobre la espalda y la hondura de su orilla.
ALTURAS = np.linspace(-0.09, 0.16, 126)  # Sin esquinas entre una medida y otra: de frente, el contorno salía a tramos rectos.
MEDIOS = np.interp(ALTURAS, *zip(*SILUETA))
for _ in range(40):
    MEDIOS[1:-1] = (MEDIOS[:-2] + 2 * MEDIOS[1:-1] + MEDIOS[2:]) / 4
CAIDA = ((1.494, 0.0790, 0.034, -0.022), (1.460, 0.0765, 0.033, -0.004), (1.420, 0.0745, 0.032, 0.026), (1.375, 0.0770, 0.036, None), (1.330, 0.0825, 0.042, None),
         (1.290, 0.0800, 0.045, None), (1.258, 0.0680, 0.047, None), (1.228, 0.0480, 0.039, None), (1.205, 0.0240, 0.030, None), (1.186, 0.0180, 0.027, None),
         (1.165, 0.0260, 0.029, None), (1.130, 0.0390, 0.029, None), (1.060, 0.0465, 0.028, None), (0.985, 0.0440, 0.026, None), (0.915, 0.0335, 0.021, None),
         (0.880, 0.0265, 0.016, None), (0.856, 0.0205, 0.011, None), (0.838, 0.0155, 0.007, None), (0.828, 0.0125, 0.005, None), (0.824, 0.0110, 0.004, None))
ANILLO = 1.190  # Altura del anillo.
PUNTA = 0.824
CADENAS = 3
ALTOS = (1.470, 1.390, 1.310, 1.235, 1.150, 1.045, 0.940, PUNTA)
JADE = (0.50, 0.60, 0.50)
GOZNE, PEGA, LOBULO = (0.0790, 0.066), math.radians(16), 0.30  # Por dónde giran las orejas (medio ancho, hondura), cuánto, y lo que entra el lóbulo.


def orejas(cuerpo, ojo):
    """Las de serie, giradas enteras hacia la cabeza por donde nacen, como una puerta: así siguen siendo una oreja. Aplastarlas contra ella las dejaba
    en aletas dentadas, y se llevaba un trozo de cráneo."""
    red = tocado.Orejas(cuerpo, ojo)
    ws = cuerpo.data.vertices
    k = np.zeros(len(ws))
    for w in ws:
        if red.en(w.co, 0.004):
            pie, normal, _, lejos = red.craneo.find_nearest(w.co)
            k[w.index] = v.suave(0.0005, 0.0050, lejos) if (w.co - pie).dot(normal) > 0 else 0
    e = np.array([a.vertices[:] for a in cuerpo.data.edges])
    cuantos = np.maximum(np.bincount(e.ravel(), minlength=len(k)), 1)
    for _ in range(4):
        k = 0.5 * k + 0.5 * (np.bincount(e[:, 0], k[e[:, 1]], len(k)) + np.bincount(e[:, 1], k[e[:, 0]], len(k))) / cuantos
    for w in ws:
        q = float(k[w.index])
        if q > 1e-4:
            s, x, y, alto = math.copysign(1, w.co.x), abs(w.co.x) - GOZNE[0], w.co.y - ojo.y - GOZNE[1], w.co.z - ojo.z
            a = PEGA * q
            w.co.x = s * (GOZNE[0] + x * math.cos(a) - y * math.sin(a) - LOBULO * q * max(-0.012 - alto, 0))
            w.co.y = ojo.y + GOZNE[1] + x * math.sin(a) + y * math.cos(a)
    cuerpo.data.update()
    return np.clip(k * 1.5, 0, 1)


class Pelo:
    def __init__(self, cuerpo, ojo):
        self.ojo, self.piel = ojo, tocado.Orejas(cuerpo, ojo).craneo  # Sin orejas: el paño sigue el cráneo y, donde las hay, les pasa por encima (`libra`).
        self.entera = v.arbol(cuerpo)
        junta = bmesh.new()
        for o in bpy.data.objects:
            if o.type == "MESH" and o.name.startswith(("tunica", "cuello", "faja", "falda")):
                junta.from_mesh(o.data)
        self.ropa = BVHTree.FromBMesh(junta)
        junta.free()
        self.espaldas = {}
        self.alturas = np.linspace(0.80, 1.62, 165)
        self.lomo_ = np.array([max(float(np.interp(z, *zip(*RECTO[::-1]))), self.cae(0, z) + 0.004 + 0.6 * float(np.interp(z, [c[0] for c in CAIDA][::-1], [c[2] for c in CAIDA][::-1]))) if z < 1.45 else float(np.interp(z, *zip(*RECTO[::-1]))) for z in self.alturas])
        for _ in range(12):
            self.lomo_[1:-1] = (self.lomo_[:-2] + 2 * self.lomo_[1:-1] + self.lomo_[2:]) / 4
        print("LOMO", [(round(float(z), 2), round(float(y) * 1000)) for z, y in zip(self.alturas[::8], self.lomo_[::8])])
        # El nacimiento y la oreja, como rumbos desde el centro de la cabeza.
        linea = []
        for x, z in FRENTE:
            toca = self.piel.ray_cast(Vector((x, -0.6, ojo.z + z)), Vector((0, 1, 0)))[0]
            linea.append(toca)
        for y, z in SIEN:
            toca = self.entera.ray_cast(Vector((0.3, ojo.y + y, ojo.z + z)), Vector((-1, 0, 0)))[0]
            cuelga = 0.0850 - 0.0060 * v.suave(0.060, 0.092, y)  # De la oreja para abajo ya no toca la piel: cuelga.
            linea.append(Vector((max(toca.x + 0.0014, cuelga * v.suave(0.056, 0.066, y)), toca.y, toca.z)) if toca else Vector((cuelga, ojo.y + y, ojo.z + z)))
        self.orilla, _ = v.curva(linea, FILAS_CABEZA)
        # Hasta el ruedo de la nuca, donde empieza a colgar.
        self.delante = self.piel.ray_cast(Vector((0, -0.6, ojo.z + FRENTE[0][1])), Vector((0, 1, 0)))[0]
        a = lambda p: math.atan2(p.y - CENTRO.y, p.z - CENTRO.z)
        self.raya = (a(self.delante), math.radians(62))
        self.hilos = {}

    def espalda(self, x, z):
        clave = round(x, 3), round(z, 3)
        if clave not in self.espaldas:
            toca = [self.ropa.ray_cast(Vector((clave[0] + dx, 0.6, clave[1] + dz)), Vector((0, -1, 0)), 0.9)[0] for dx in (-0.012, 0, 0.012) for dz in (-0.012, 0.012)]
            nuca = self.piel.ray_cast(Vector((clave[0], 0.4, clave[1])), Vector((0, -1, 0)), 0.5)[0] if z > 1.40 else None
            self.espaldas[clave] = max([t.y for t in toca if t] + ([nuca.y] if nuca else []) or [0.03])
        return self.espaldas[clave]

    def cae(self, x, z):
        """El pelo no se mete en la cintura: cae recto de la espalda a la cadera."""
        cerca = [self.espalda(x, z + d) for d in np.linspace(-0.08, 0.08, 9)]
        return max(self.espalda(x, z), sum(cerca) / 9 + 0.15 * (max(cerca) - sum(cerca) / 9))

    def libra(self, puntos, w):
        """Por fuera de la piel y de la oreja: es el paño el que se aparta. Metiendo la carne para que no asomara, la sien quedaba con un surco."""
        aire = 0.0014 + 0.0041 * v.suave(0.0, 0.10, w)
        falta = []
        for q in puntos:
            toca = self.entera.ray_cast(Vector((0.3, q.y, q.z)), Vector((-1, 0, 0)))[0] if q.x > 0.040 and self.ojo.z - 0.085 < q.z < self.ojo.z + 0.07 else None
            falta.append(max(toca.x + aire - q.x, 0) if toca else 0)
        justo = falta
        for _ in range(16):  # Sin escalón al pasar de la cabeza a la oreja.
            falta = [max(j, (falta[max(i - 1, 0)] + 2 * f + falta[min(i + 1, len(falta) - 1)]) / 4) for i, (f, j) in enumerate(zip(falta, justo))]
        return [Vector((q.x + f, q.y, q.z)) for q, f in zip(puntos, falta)]

    def aparta(self, p, aire=0.005):
        """Por fuera del cuello de la ropa: rozándolo, en cuanto el pelo se mecía lo atravesaba en manchas pardas."""
        cerca = [self.piel.ray_cast(Vector((0, y, p.z)), Vector((0, -y, 0)).normalized(), 0.6)[0] for y in (-0.5, 0.5)]
        if not 1.40 < p.z < 1.50 or not all(cerca):
            return p
        eje = Vector((0, (cerca[0].y + cerca[1].y) / 2, p.z))
        d = (p - eje).normalized()
        toca = self.ropa.ray_cast(eje + d * 0.12, -d, 0.115)[0]
        return eje + d * max((p - eje).length, (toca - eje).length + aire) if toca and (toca - eje).length < 0.085 else p

    def radio(self, d):
        toca = self.piel.ray_cast(CENTRO + d * 0.3, -d, 0.28)[0]
        return (toca - CENTRO).length if toca else 0.09

    def seccion(self, w, z):
        """Donde pasa el hilo `w` (0, la orilla de delante; 1, el centro de la espalda) a la altura `z`."""
        zs = [c[0] for c in CAIDA][::-1]
        W = float(np.interp(z, zs, [c[1] for c in CAIDA][::-1]))
        atras = float(np.interp(z, self.alturas, self.lomo_))
        q = 1 - w
        x = W * math.sin(math.pi / 2 * q) ** 0.9 if q > 0 else W * q
        lomo = max(1 - abs(q) ** 2.6, 0) ** 0.5
        if z < 1.40:
            canto = self.cae(x, z) + 0.004
            return Vector((x, canto + max(atras - canto, 0.004) * lomo, z))
        orilla = float(np.interp(z, [c[0] for c in CAIDA[2::-1]], [c[3] for c in CAIDA[2::-1]]))
        cuelga = Vector((x, orilla + (atras - orilla) * lomo, z))
        canto = self.cae(x, 1.40) + 0.004
        baja = canto + max(atras - canto, 0.004) * lomo
        return Vector((x, cuelga.y + (baja - cuelga.y) * v.suave(1.45, 1.40, z), z))

    def hilo(self, w):
        clave = round(w, 5)
        if clave in self.hilos:
            return self.hilos[clave]
        q = min(max(w, 0), 1)
        ang = self.raya[0] + (self.raya[1] - self.raya[0]) * q ** 0.85
        desde = Vector((0.0006 + 0.0100 * v.suave(0.42, 0.0, q), math.sin(ang), math.cos(ang))).normalized()  # La raya se abre un poco hacia la frente.
        hasta = (self.seccion(w, CAIDA[0][0]) - CENTRO).normalized()
        linea, giro = [], desde.rotation_difference(hasta)
        fin0 = (self.seccion(0, CAIDA[0][0]) - CENTRO).normalized()
        ang0 = self.raya[0]
        desde0 = Vector((0.0106, math.sin(ang0), math.cos(ang0)))
        giro0 = desde0.rotation_difference(fin0)
        eje, a = giro.to_axis_angle()
        eje0, a0 = giro0.to_axis_angle()
        from mathutils import Quaternion
        for i in range(FILAS_CABEZA):
            s = i / (FILAS_CABEZA - 1) * 0.93
            d = Quaternion(eje, a * s) @ desde
            orilla = (self.orilla[i] - CENTRO).normalized()
            k = (1 - q) ** 3.0
            d = (d + (orilla - Quaternion(eje0, a0 * s) @ desde0) * k).normalized()
            linea.append(d)
        radios = [self.radio(d) for d in linea]
        for _ in range(5):
            radios = [(radios[max(i - 1, 0)] + 2 * r + radios[min(i + 1, len(radios) - 1)]) / 4 for i, r in enumerate(radios)]
        puntos = []
        for i, (d, r) in enumerate(zip(linea, radios)):
            s = i / (FILAS_CABEZA - 1)
            lleno = v.suave(-0.03, 0.20, w)
            # Nace pegado al cráneo, en la raya, y se va ahuecando hacia los lados: con el mismo hueco arriba parecía un casco.
            alza = 0.0018 + 0.0020 * v.suave(0.90, 1.0, d.z) + (0.0030 * v.suave(0.010, 0.12, s) + 0.0060 * v.suave(0.20, 0.50, s)) * lleno
            q = CENTRO + d * (r + alza)
            # Se ahueca hasta la silueta del dibujo.
            alto = q.z - self.ojo.z
            medio, cx = float(np.interp(alto, ALTURAS, MEDIOS)), self.ojo.y + 0.095
            meta = medio * math.sin(math.atan2(q.x / medio, (q.y - cx) / 0.125))  # Cada hilo, en su sitio de la elipse: el del centro sigue en el centro.
            q.x += max(meta - q.x, 0) * v.suave(0.0, 0.30, w) * v.suave(0.03, 0.40, s)
            q.x -= max(q.x - meta, 0) * (0.8 * v.suave(0.05, 0.30, w) * v.suave(0.35, 0.6, s) + 0.95 * v.suave(0.0, 0.10, w) * v.suave(0.05, 0.20, s) * v.suave(0.045, 0.075, alto) * v.suave(0.6, 0.35, s))
            puntos.append(q)
        for q in puntos[1:]:  # Por detrás, la nuca llena: ahí el pelo ya cae recto.
            if q.z < 1.62 and q.y > -0.03:
                medio = float(np.interp(q.z - self.ojo.z, ALTURAS, MEDIOS))
                lomo = max(1 - min(abs(q.x) / medio, 1) ** 2.6, 0) ** 0.5
                q.y += max(float(np.interp(q.z, self.alturas, self.lomo_)) * lomo - q.y, 0) * v.suave(1.62, 1.585, q.z) * v.suave(0.2, 0.5, w)
        for _ in range(12):  # Liso: copiaba los bultos de la oreja y de la sien.
            puntos = puntos[:1] + [(a + 2 * b + c) / 4 for a, b, c in zip(puntos, puntos[1:], puntos[2:])] + puntos[-1:]
        for _ in range(3):  # Pero siempre por fuera de la piel: si no, la oreja y la sien asomaban a trozos.
            puntos = puntos[:1] + self.libra(puntos[1:], w)
            for q in puntos[1:]:
                if q.z > self.ojo.z + 0.012:  # Ni en la frente: el paño nacía por dentro de ella.
                    pie, normal, _, _ = self.piel.find_nearest(q)
                    q += normal * max(0.0012 - (q - pie).dot(normal), 0)
            puntos = puntos[:1] + [(a + 2 * b + c) / 4 for a, b, c in zip(puntos, puntos[1:], puntos[2:])] + puntos[-1:]
        cae = [self.seccion(w, z) for z, *_ in CAIDA]
        linea = puntos + cae[1:]
        for _ in range(16):  # Que de la cabeza a la espalda pase sin quiebro.
            n = FILAS_CABEZA
            for i in range(n - 10, n + 3):
                linea[i] = (linea[i - 1] + linea[i] * 2 + linea[i + 1]) / 4
        fina, _ = v.curva(linea, FILAS)
        lejos = [(q - CENTRO).length for q in fina]
        for _ in range(30):  # Por encima de la oreja las hebras hacían un codo.
            fina = [q if not 0 < i < FILAS - 1 else q.lerp((fina[i - 1] + fina[i + 1]) / 2, 0.7 * v.suave(0.02, 0.10, w) * v.suave(0.09, 0.17, i / FILAS) * v.suave(0.40, 0.33, i / FILAS)) for i, q in enumerate(fina)]
        for _ in range(4):
            lejos = lejos[:1] + [(a + 2 * b + c) / 4 for a, b, c in zip(lejos, lejos[1:], lejos[2:])] + lejos[-1:]
        fina = [q.lerp(CENTRO + (q - CENTRO).normalized() * r, v.suave(0.02, 0.10, w) * v.suave(0.09, 0.17, i / FILAS) * v.suave(0.40, 0.33, i / FILAS)) for i, (q, r) in enumerate(zip(fina, lejos))]  # Sin perder volumen.
        fina = fina[:1] + self.libra(fina[1:], w)
        self.hilos[clave] = fina
        return fina


def fuera_de(p):
    """Hacia dónde mira el pelo: en la cabeza, hacia fuera de ella; por la espalda, hacia atrás."""
    cabeza = (p - CENTRO).normalized()
    return cabeza.lerp(Vector((p.x * 7, 0.6, 0)).normalized(), v.suave(1.52, 1.40, p.z)).normalized()


def pesos(p):
    cabeza = v.suave(1.35, 1.52, p.z)  # Poco a poco: al volver la cabeza, el pelo se quebraba en el hombro.
    zs = ALTOS
    t = float(np.interp(-p.z, [-z for z in zs], range(len(zs)))) - 0.5
    t = min(max(t, 0), len(zs) - 2)
    i = min(int(t), len(zs) - 3)
    medio = float(np.interp(p.z, [c[0] for c in CAIDA][::-1], [c[1] for c in CAIDA][::-1]))
    lado = max(min(p.x / medio, 1), -1) * v.suave(1.215, 1.28, p.z)  # Del anillo para abajo es una sola cola.
    c = 1 + lado
    salida = {"Head": cabeza}
    for n, pc in ((int(c), 1 - c % 1), (min(int(c) + 1, 2), c % 1)):
        for k, pk in ((i, 1 - t + i), (i + 1, t - i)):
            h = f"Melena{n}_{k}"
            salida[h] = salida.get(h, 0) + (1 - cabeza) * pc * pk
    return {h: x for h, x in salida.items() if x > 1e-4}


def cadenas(rig, pelo):
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    huesos = rig.data.edit_bones
    for c in range(CADENAS):
        padre = huesos[v.H + "Spine2"]
        puntos = []
        for z in ALTOS:
            medio = pelo.seccion(0, z).x
            p = pelo.seccion(1 - abs(c - 1) * 0.55, z)
            puntos.append(Vector(((c - 1) * medio * 0.6 * v.suave(1.19, 1.26, z) + (c - 1) * 0.004, p.y - 0.010, z)))
        for i in range(len(ALTOS) - 1):
            b = huesos.new(f"{v.H}Melena{c}_{i}")
            b.head, b.tail, b.parent, b.use_deform = puntos[i], puntos[i + 1], padre, True
            padre = b
    bpy.ops.object.mode_set(mode="OBJECT")


def capa(nombre, rig, pelo, mat, s, ws, uv, alza, azar, escala=1.0):
    ondas = [(k, azar.uniform(0, 6.3), azar.uniform(0, 6.3), a) for k, a in ((6, 0.0005), (11, 0.0002), (19, 0.0001))]
    hilos = []
    for w in ws:
        hilo = pelo.hilo(float(w))
        nuevo = []
        for i, p in enumerate(hilo):
            t = i / (FILAS - 1)
            onda = sum(a * (1 + 0.6 * math.sin(5 * t + f)) * math.sin(k * 2 * math.pi * (w + 0.05 * math.sin(3.4 * t + f)) + g + 0.6 * s) for k, f, g, a in ondas)
            q = p + fuera_de(p) * (alza * v.suave(0, 0.08, t) + onda * v.suave(0.0, 0.10, t) * v.suave(0, 0.08, w))
            nuevo.append(Vector((q.x * s, q.y, q.z)))
        hilos.append(nuevo)
    filas = [list(f) for f in zip(*hilos)]
    vs, c, uvs, ind = v.rejilla(filas, uv, False, lambda i, j: 0)
    o = v.crear(nombre, rig, vs, c, uvs, [mat], ind, [{h: x for x, h in ropa.cuatro(pesos(p))} for p in vs])
    for cara in o.data.polygons:
        if cara.normal.dot(fuera_de(cara.center)) < 0:
            cara.flip()
    o.data.update()
    # Los dos paños se encuentran en la espalda: que la luz no marque la junta.
    o.data.normals_split_custom_set_from_vertices([(w.normal * 0.6 + fuera_de(w.co) * 0.4).normalized() for w in o.data.vertices])
    return o


def fondo(rig, pelo, mat):
    """Lo opaco de debajo, por fuera y por dentro: sin él se veía el aire entre la nuca y la melena."""
    ws = np.concatenate([np.linspace(0.045, 1, 22), 2 - np.linspace(1, 0.045, 22)[1:]])
    filas = []
    for i in range(0, int(FILAS * 0.955)):
        t = i / (FILAS - 1)
        fila = []
        for w in ws:
            s, q = (1, w) if w <= 1 else (-1, 2 - w)
            q = q - 0.036 * v.suave(0.040, 0.012, t) * v.suave(0.2, 0.05, q)  # Al pie de la raya, sobre la frente, asomaban rayitas de piel.
            q = q - 0.038 * v.suave(0.08, 0.13, t) * v.suave(0.2, 0.05, q)  # Desde la sien, hasta la misma orilla: por los claros se veía la oreja.
            p = pelo.hilo(float(q))[i]
            p = p - fuera_de(p) * (0.0036 * v.suave(0.05, 0.25, t) + 0.0004)
            fila.append(Vector((p.x * s, p.y, p.z)))
        filas.append(fila)
    vs, c, uvs, ind = v.rejilla(filas, lambda i, j: (j / 43 * 1.6, 1 - i / FILAS), False, lambda i, j: 0)
    o = v.crear("pelo-fondo", rig, vs, c, uvs, [mat], ind, [{h: x for x, h in ropa.cuatro(pesos(p))} for p in vs])
    for cara in o.data.polygons:
        if cara.normal.dot(fuera_de(cara.center)) < 0:
            cara.flip()
    # Por dentro, de la nuca para abajo: una segunda cara pegada a la espalda.
    fuera = v.arbol(o)
    dentro = []
    def en_alto(w, z):
        hilo = pelo.hilo(round(w, 3))[FILAS // 4:]
        return hilo[min(range(len(hilo)), key=lambda i: abs(hilo[i].z - z))]

    for z in np.linspace(1.565, 0.90, 34):
        fila = []
        for q in np.linspace(-0.985, 0.985, 23):
            p = pelo.seccion(abs(1 - abs(q)), float(z)) if z < 1.35 else en_alto(abs(1 - abs(q)), float(z))
            x = p.x * math.copysign(0.990 - 0.012 * v.suave(0.4, 0.9, abs(q)), q)
            y = p.y + 0.006 * v.suave(0.75, 0.98, abs(q)) - 0.004 * v.suave(0.98, 0.75, abs(q)) - 0.008 * (1 - abs(q)) ** 0.5 - 0.6 * max(p.y - (pelo.seccion(0, float(z)) if z < 1.35 else en_alto(0, float(z))).y, 0) if z > 1.40 else 0.45 * (pelo.espalda(p.x, float(z)) + 0.004) + 0.55 * p.y
            piel = pelo.piel.ray_cast(Vector((x, 0.4, z)), Vector((0, -1, 0)), 0.5)[0] if z > 1.42 else None
            y = max(y, piel.y + 0.002) if piel else y
            tope = fuera.ray_cast(Vector((math.copysign(0.3, x), y, z)), Vector((-math.copysign(1, x), 0, 0)), 0.3)[0] if z > 1.40 and abs(q) > 0.3 else None
            if tope and abs(x) > abs(tope.x) - 0.0018:  # Que no pinche lo de fuera: de perfil se veía un tajo negro.
                x = math.copysign(max(abs(tope.x) - 0.0018, 0), x)
            fila.append(pelo.aparta(Vector((x, y, z))))
        dentro.append(fila)
    vs, c, uvs, ind = v.rejilla(dentro, lambda i, j: (j / 22, 1 - i / 40), False, lambda i, j: 0)
    v.crear("pelo-dentro", rig, vs, c, uvs, [mat], ind, [{h: x for x, h in ropa.cuatro(pesos(p))} for p in vs])


def forro(rig, pelo, mat):
    """La cara de dentro de los paños, pegada a ellos: de frente, a los lados del cuello, se les veía el revés, gris."""
    filas = []
    for i in range(int(FILAS * 0.23), int(FILAS * 0.93), 2):
        fila = []
        for q, s in [(q, 1) for q in np.linspace(-0.008, 1, 16)] + [(q, -1) for q in np.linspace(1, -0.008, 16)[1:]]:
            q = max(q, 0.14 * v.suave(0.42, 0.24, i / FILAS))  # Nace metido: con la orilla del paño, de perfil se le veía el corte.
            p = pelo.hilo(round(float(q), 3))[i]
            p = pelo.aparta(p - fuera_de(p) * 0.0062 * v.suave(-0.008, 0.10, q) - Vector((0, 0.0012, 0)))
            fila.append(Vector((p.x * s, p.y, p.z)))
        filas.append(fila)
    vs, c, uvs, ind = v.rejilla(filas, lambda i, j: (j / 30, 1 - i / len(filas)), False, lambda i, j: 0)
    o = v.crear("pelo-forro", rig, vs, c, uvs, [mat], ind, [{h: x for x, h in ropa.cuatro(pesos(p))} for p in vs])
    for cara in o.data.polygons:
        if cara.normal.dot(fuera_de(cara.center)) > 0:
            cara.flip()


def pelitos(m, pelo, azar):
    """Los que rompen el borde: en el nacimiento salen de la piel y entran en el paño; en la silueta, se despegan y vuelven. Muy pocos y pegados."""
    def linea(w, s, a, b, alza, cruza=0.0):
        i0, i1 = int(a * (FILAS - 1)), max(int(b * (FILAS - 1)), int(a * (FILAS - 1)) + 4)
        salida = []
        for i in range(i0, min(i1, FILAS)):
            k = (i - i0) / max(i1 - i0 - 1, 1)
            q = min(max(w + cruza * k, -0.02), 1)
            p = pelo.hilo(round(q, 2) if q > 0.02 else round(q, 3))[i]
            p = p + fuera_de(p) * alza(k)
            salida.append(Vector((p.x * s, p.y, p.z)))
        return salida

    def pon(l, ancho, luz, raiz=0.4, punta=0.5):
        antes = len(m.vertices)
        m.tira(l, ancho, int(azar.choice(SUELTO)), luz, fuera=fuera_de, raiz=raiz, punta=punta, comba=0.0)
        for k in range(antes, len(m.vertices)):
            m.pesos[k] = pesos(m.vertices[k])

    for s in (1, -1):
        for _ in range(420):  # El nacimiento: salen de la piel, por delante del paño, y entran en él.
            a = azar.uniform(0.0, 0.21)
            pon(linea(-azar.uniform(0, 0.02), s, a, a + azar.uniform(0.04, 0.09), lambda k: 0.0002 + 0.0016 * k, azar.uniform(0.01, 0.10)), azar.uniform(0.0005, 0.0011), 0.6)
        for _ in range(46):  # Sobre los paños: hebras que cruzan apenas. Más altas, en el contorno salían como motas.
            w, a = azar.uniform(0.04, 0.98), azar.uniform(0.02, 0.6)
            alto = azar.uniform(0.0003, 0.0008)
            pon(linea(w, s, a, a + azar.uniform(0.2, 0.4), lambda k: 0.0012 + alto * math.sin(math.pi * k), azar.normal(0, 0.03)), azar.uniform(0.0012, 0.0036), 0.75, 0.3, 0.2)


def aro(rig, pelo, mats):
    """El anillo de jade, plano contra el pelo, y el cabo de seda que pasa por él."""
    p = pelo.seccion(1, ANILLO)
    centro = Vector((0, max(pelo.seccion(1, ANILLO + d).y for d in (0.036, 0.028, 0.02, 0.0, -0.02, -0.03)) + 0.0018, ANILLO))  # Medio hundido en el pelo: de perfil parecía suelto.
    R, r, filas, n, m = 0.0245, 0.0082, [], 40, 14
    for a in np.linspace(0, 2 * np.pi, n, endpoint=False):
        d = Vector((math.cos(a), 0, math.sin(a)))
        filas.append([centro + d * (R + r * math.cos(b)) + Vector((0, 0.0060 * math.sin(b), 0)) for b in np.linspace(0, 2 * np.pi, m, endpoint=False)])
    filas.append(filas[0])
    todo = lambda q: pesos(Vector((0, q.y, ANILLO)))
    o = ropa.puesta("joya-anillo", rig, filas, lambda i, j: (0, 0), True, mats["cuentas"], todo)
    if sum((c.center - centro - Vector((c.center.x, 0, c.center.z - ANILLO)).normalized() * R).dot(c.normal) for c in o.data.polygons) < 0:
        o.data.flip_normals()
    azar = np.random.default_rng(4)
    vetas = [(azar.uniform(0, 6.3), azar.uniform(60, 220), azar.uniform(0, 6.3)) for _ in range(5)]
    ropa.teñir(o, [tuple(c * (1 + 0.14 * sum(math.sin((w.co.x * math.cos(a) + w.co.z * math.sin(a)) * f + g) for a, f, g in vetas) / 5) for c in JADE) for w in o.data.vertices])
    # El cabo: rodea el pelo por dentro del anillo, sale por él y cae recto.
    piezas = [o]
    eje = []
    for t in np.linspace(0, 1, 26):
        z = ANILLO + 0.004 - 0.165 * t
        y = centro.y + 0.0045 + 0.0032 * v.suave(0.02, 0.10, t) * v.suave(0.36, 0.22, t)
        y = max(y, pelo.seccion(1, z).y + 0.0032)
        eje.append(Vector((0.0025 + 0.006 * t, y, z)))
    for _ in range(2):
        eje = [eje[0]] + [(a + 2 * b + c) / 4 for a, b, c in zip(eje, eje[1:], eje[2:])] + [eje[-1]]
    filas = []
    for i, q in enumerate(eje):
        t = i / 25
        ancho = 0.020 + 0.018 * v.suave(0.10, 0.45, t)
        filas.append([q + Vector((ancho * (k / 6 - 0.5), 0.0016 * (1 - abs(k / 3 - 1) ** 3) + 0.0012 * math.sin(k * 1.3 + 9 * t) * (1 - t), 0)) for k in range(7)])
    largo = 0.165
    canto = [[q - Vector((0, 0.0022, 0)) for q in f] for f in filas]
    tela = ropa.puesta("lazo-pelo", rig, filas, lambda i, j: (0.62 + j / 6 * 0.038 / 0.45, 0.55 - i / 25 * largo / 0.45), False, mats["seda"], pesos)
    envés = ropa.puesta("lazo-pelo-dentro", rig, canto, lambda i, j: (0.2 + j / 6 * 0.038 / 0.45, 0.55 - i / 25 * largo / 0.45), False, mats["seda"], pesos)
    for q, signo in ((tela, 1), (envés, -1)):
        if q.data.polygons[len(q.data.polygons) // 2].normal.y * signo < 0:
            q.data.flip_normals()
        piezas.append(q)
    # El nudo que se ve por el hueco: la seda que ciñe el pelo.
    nudo = [[centro + Vector((0.0155 * math.cos(a) * math.sin(b), -0.002 + 0.0050 * math.cos(b), 0.0155 * math.sin(a) * math.sin(b))) for a in np.linspace(0, 2 * np.pi, 16, endpoint=False)] for b in np.linspace(0.05, 1.6, 5)]
    q = ropa.puesta("pelo-hueco", rig, nudo, lambda i, j: (0.5 + 0.02 * j, 0.5), True, bpy.data.materials["pelo"], todo)
    if q.data.polygons[0].normal.y < 0:
        q.data.flip_normals()
    return piezas


def raya(rig, pelo, azar):
    """La piel que asoma en la raya: fina, en sombra y con pelos que la cruzan; hacia la coronilla se pierde."""
    alto, ancho = 1024, 64
    X = ((np.arange(ancho) + 0.5) / ancho * 2 - 1)[None]
    T = ((np.arange(alto) + 0.5) / alto)[:, None]
    ruido = lambda k: np.interp(np.arange(alto), np.linspace(0, alto, k), azar.normal(0, 1, k))[:, None]
    medio = (0.13 + 0.09 * ruido(40)) * (0.10 + 0.90 * suave(0.80, 0.0, T))
    piel = suave(medio + 0.55, medio - 0.35, np.abs(X - 0.14 * ruido(9) - 0.07 * ruido(50)))
    for _ in range(760):  # Los que la cruzan.
        t0, sesgo, x0 = azar.uniform(0, 1), azar.uniform(-0.035, 0.035), azar.choice((-1, 1))
        largo = azar.uniform(0.9, 1.6)
        toca = azar.uniform(0.3, 1) * suave(0.0016, 0.0003, np.abs(T - t0 - sesgo * X)) * (np.abs(X - x0) < largo)
        piel = piel * (1 - 0.8 * toca)
    piel = piel * (1 - suave(0.25, 0.85, T))
    color = np.array((0.010, 0.0075, 0.0065)) * (1 - piel[..., None]) + np.array((0.21, 0.140, 0.112)) * piel[..., None]
    mat = v.material("raya", v.imagen("raya", color.astype(np.float32)), 0.85)
    mat.node_tree.nodes["Principled BSDF"].inputs["Specular IOR Level"].default_value = 0.05
    filas, n = [], 60
    for i in range(n):
        t = i / (n - 1)
        p = pelo.hilo(round(t * 0.46, 3))[0]
        d = (p - CENTRO).normalized()
        filas.append([Vector((0.0020 * k, p.y, p.z)) + d * (-0.0001 - 0.0024 * abs(k) - 0.0022 * v.suave(0.80, 1, t)) for k in (-1, -0.33, 0.33, 1)])
    vs, c, uv, ind = v.rejilla(filas, lambda i, j: (0.02 + 0.32 * j, 0.002 + 0.996 * i / (n - 1)), False, lambda i, j: 0)
    o = v.crear("pelo-raya", rig, vs, c, uv, [mat], ind, [{"Head": 1}] * len(vs))
    if sum(q.normal.dot(q.center - CENTRO) for q in o.data.polygons) < 0:
        o.data.flip_normals()


def remolino(t, u):
    """En la bola las hebras no bajan rectas: se cruzan hacia el anillo."""
    return 0.17 * math.sin(2 * math.pi * (t - 0.26) / 0.46) * suave(0.26, 0.42, t) * suave(0.72, 0.56, t) * math.sin(math.pi * min(u / 0.925, 1)) ** 1.5


def brillar(mat):
    """El brillo ancho y suave de un pelo muy liso: una franja en la coronilla y otra en la bola. Y con menos contraste de hebra a hebra: a rayas parecía plástico."""
    img = next(n.image for n in mat.node_tree.nodes if n.type == "TEX_IMAGE" and n.image.name == "pelo-capa")
    ancho, alto = img.size
    a = np.empty(ancho * alto * 4, np.float32)
    img.pixels.foreach_get(a)
    a = a.reshape(alto, ancho, 4)
    t = 1 - (np.arange(alto) + 0.5) / alto
    z = np.interp(t, *zip(*BRILLA))[:, None, None]
    luz = a[..., :3]
    gris = luz.mean(-1)
    luz = luz * ((alas.borra(gris, 150, 110) / np.maximum(alas.borra(gris, 150, 7), 1e-4)) ** 0.75)[..., None]  # Sin mechones más claros: hacían tiras.
    orla = np.arange(ancho) / ancho * 4 % 1
    luz = luz * (1 - 0.65 * suave(0.20, 0.10, orla)[None] * suave(0.20, 0.28, t)[:, None])[..., None]  # El canto que se ve de frente, junto al cuello, en sombra: salía gris.
    fondo_ = np.dstack([alas.borra(luz[..., k], 50, 9) for k in range(3)])
    # Mechones anchos, que siguen a la hebra: sin ellos el remolino de la bola no se ve.
    s = np.arange(ancho) / ancho * 4 * 2 * np.pi
    mechon = (np.sin(5 * s + 1.0) + np.sin(8 * s + 2.4) + 0.8 * np.sin(13 * s + 0.6) + 0.6 * np.sin(21 * s)) / 3.4
    z = z * (1 + (0.12 + 0.55 * np.exp(-(((t - 0.46) / 0.13) ** 4)))[:, None] * mechon[None])[..., None]
    azar = np.random.default_rng(11)
    hebra = lambda n: alas.borra(np.repeat(azar.normal(size=(1, ancho)).astype(np.float32), 8, 0), 1, n)[0]
    corta = 0.965 + 0.022 * (lambda q: q / q.std())(hebra(1.5)) + 0.018 * (lambda q: q / q.std())(hebra(9))
    corta += 0.055 * ((np.arange(ancho) / ancho * 4 % 1) - 0.65)  # Más largas las del centro.
    a[..., 3] *= suave(0.0, 0.020, np.minimum(corta, 0.995)[None] - t[:, None])  # Cada hebra acaba a su altura.
    a[..., :3] = np.clip((fondo_ + 0.55 * (luz - fondo_)) * z, 0, 1)
    img.pixels.foreach_set(a.ravel().astype(np.float32))
    img.update()
    img.pack()


BRILLA = ((0, 1.0), (0.07, 1.0), (0.15, 2.1), (0.25, 1.3), (0.35, 0.75), (0.41, 1.8), (0.455, 2.3), (0.51, 1.4), (0.585, 0.50), (0.66, 0.85), (0.75, 1.1), (0.88, 1.0), (1, 0.85))  # A lo largo del pelo, de la raíz a la punta.


def peinar(cuerpo, rig, ojo, mats):
    azar = np.random.default_rng(23)
    foto = alas.foto() * np.array((0.405, 0.355, 0.325), np.float32)
    pelo = Pelo(cuerpo, ojo)
    cadenas(rig, pelo)
    liso = v.material("pelo", v.imagen("pelo-liso", (foto[:, : foto.shape[0]] * 0.25).astype(np.float32)), 0.85)
    mat = alas.material(foto, azar)
    for m in (liso, mat):
        m.node_tree.nodes["Principled BSDF"].inputs["Specular IOR Level"].default_value = 0.09 if m is mat else 0.0
    mat.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.6  # Al canto, el cielo lo ponía gris.
    brillar(mat)
    fondo(rig, pelo, liso)
    forro(rig, pelo, liso)
    raya(rig, pelo, np.random.default_rng(3))
    ws = np.concatenate([[-0.012], np.linspace(0, 1, COLUMNAS - 1) ** 1.3 * 1.04])
    rala, prieta = (np.interp(ws, (-0.012, 0.0, 0.03, 0.10, 1.04), us) for us in ((0.036, 0.050, 0.085, 0.150, 0.925), (0.040, 0.075, 0.110, 0.180, 0.925)))
    # Entre 0,025 y 0,045 el dibujo tiene un claro: con la orilla ahí, se veía una rendija de piel junto a la oreja.
    u = lambda t, j: float(prieta[j] + (rala[j] - prieta[j]) * suave(0.03, 0.09, t) * (1 - 0.55 * suave(0.09, 0.15, t)))  # La orilla, deshilachada, menos al pie de la raya, que dejaba una calva.
    for s in (1, -1):
        for n in range(2):
            capa("pelo-capa", rig, pelo, mat, s, ws, lambda i, j, n=n: ((n + u(i / (FILAS - 1), j) + remolino(i / (FILAS - 1), u(i / (FILAS - 1), j))) / 4, 1 - (0.004 + 0.992 * i / (FILAS - 1))), 0.0010 * n, azar)
    # Los pelitos van en la malla de tiras de siempre.
    m = p_.Melena.__new__(p_.Melena)
    m.vertices, m.caras, m.uvs, m.pesos, m.colores, m.fueras = [], [], [], [], [], []
    m.cadena, m.alas = None, True
    pelitos(m, pelo, azar)
    m.cerrar(rig, material_melena(*alas.mechones(foto, azar)))
    aro(rig, pelo, mats)
    return pelo
