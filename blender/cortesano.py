"""Genera al joven de la corte que espera en el salón: un adulto de unos 25
años, de melena larga medio recogida y túnica clara cerrada. Comparte con la
protagonista las herramientas (cuerpo, falda, peinado y movimiento).

Uso (Blender 5.3 con el complemento MPFB y sus paquetes de recursos):
  blender --background --python blender/cortesano.py -- [--blend SALIDA]
      [--glb SALIDA] [--capturas CARPETA] [--solo-cara]
"""
import math
import os
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import animacion
import protagonista as base
import rostro
import vestuario as v
from vestuario import suave

# --- Aspecto ----------------------------------------------------------------

FENOTIPO = {
    "gender": 1.0,
    "age": 0.53,
    "muscle": 0.52,
    "weight": 0.42,
    "proportions": 0.9,
    "height": 0.62,
    "cupsize": 0.5,
    "firmness": 0.5,
    "race": {"asian": 0.8, "caucasian": 0.2, "african": 0.0},
}
RASGOS = {
    "head-oval": 0.45,
    "head-invertedtriangular": 0.35,
    "head-fat-decr": 0.6,
    "head-scale-horiz-decr": 0.6,
    "nose-scale-horiz-decr": 0.55,
    "nose-width1-decr": 0.3,
    "nose-width2-decr": 0.35,
    "nose-width3-decr": 0.35,
    "nose-point-width-decr": 0.35,
    "nose-greek-incr": 0.2,
    "nose-point-up": 0.35,
    "nose-base-up": 0.2,
    "chin-triangle": 0.15,
    "chin-width-decr": 0.35,
    "mouth-scale-vert-decr": 0.7,
    "mouth-cupidsbow-incr": 0.4,
    "mouth-angles-up": 0.5,
    "neck-scale-horiz-decr": 0.15,
}
LADOS = {"eye-scale-incr": 1.0, "eye-height2-decr": 0.1, "eye-corner2-up": 0.15, "cheek-bones-incr": 0.3, "cheek-volume-decr": 0.25}
TONO = (238, 199, 189)  # Piel clara.
PIEL = "young_asian_male"
CEJAS = "eyebrow012"
ALTURA = 1.80

# La ropa se diseñó sobre el cuerpo de ella: él se viste con el cuello a la
# misma altura y al final se lleva a su estatura.
ALTURA_CUELLO = 1.424

HUESO = (0.56, 0.52, 0.44)
AZUL = (0.022, 0.060, 0.072)
PLATA = (0.24, 0.29, 0.28)
LINO = (0.70, 0.68, 0.62)
CENIZA = (0.138, 0.098, 0.078)  # Castaño ceniza del pelo.

# Recogido pequeño por detrás de la coronilla: de frente solo se ve el volumen.
MONO = Vector((0, 0.80, 0.60)).normalized()
# Nacimiento del pelo, con pico en el centro de la frente y entradas a los lados
# (ver vestuario.py). Por detrás solo se recoge la mitad de arriba.
NACIMIENTO = [(0.0, 1.99), (0.16, 1.90), (0.38, 1.80), (0.62, 1.79), (0.85, 1.85), (1.10, 1.92), (1.30, 1.72),
              (1.46, 1.52), (1.70, 1.32), (2.2, 1.20), (math.pi, 1.14)]

# Borde del cuello: (altura, distancia al centro). El lado izquierdo cruza sobre
# el derecho y muere en la faja; el derecho acaba debajo de él.
BORDE = [(1.06, -0.115), (1.12, -0.100), (1.19, -0.072), (1.26, -0.036), (1.32, 0.000), (1.37, 0.030), (1.41, 0.056),
         (1.45, 0.078)]
CRUCE = 1.32
PUÑO = 0.84  # Dónde empieza el ribete de la manga, a lo largo del antebrazo.
HOMBRO = 0.080

# ---------------------------------------------------------------------------


def borde_x(z):
    for (z0, x0), (z1, x1) in zip(BORDE, BORDE[1:]):
        if z <= z1:
            return x0 + (x1 - x0) * max((z - z0) / (z1 - z0), 0)
    return BORDE[-1][1]


def escalar(factor):
    m = Matrix.Scale(factor, 4)
    for datos in {o.data for o in bpy.data.objects if o.type in ("MESH", "ARMATURE")}:
        datos.transform(m)


def ensanchar_mangas(bm, rig):
    """Da vuelo a las mangas ceñidas: la tela cuelga cada vez más hacia el puño."""
    for lado, s in (("Left", 1), ("Right", -1)):
        hombro, codo, muneca = (v.hueso(rig, lado + n) for n in ("Arm", "ForeArm", "Hand"))
        cae = (v.hueso(rig, lado + "HandPinky1") - v.hueso(rig, lado + "HandIndex1")).normalized()
        largo = (muneca - codo).length
        for w in bm.verts:
            if w.co.x * s < 0.20:
                continue
            t = (w.co - codo).dot(muneca - codo) / largo**2
            a, b = (codo, muneca) if t > 0 else (hombro, codo)
            eje = (b - a).normalized()
            radial = (w.co - a) - eje * (w.co - a).dot(eje)
            abajo = Vector((0, 0, -1)).lerp(cae, 0.55 * v.suave(-0.2, 1, t))
            abajo = (abajo - eje * abajo.dot(eje)).normalized()
            lado_t = eje.cross(abajo)
            hondo, ancho = radial.dot(abajo), radial.dot(lado_t)
            c = hondo / max(radial.length, 1e-5)
            vuelo = v.suave(-0.9, 1.05, t)
            baja = (0.045 * v.suave(-1.2, 0.2, t) + 0.17 * vuelo) * max(c, 0) ** 0.8
            onda = 0.011 * vuelo * max(c, 0) * math.sin(9 * t + 4 * c + s) + 0.004 * v.suave(-1.3, -0.4, t) * math.sin(17 * t + 3 * c)
            w.co += abajo * baja + lado_t * (onda + ancho * (0.30 * vuelo - 0.35 * vuelo * max(c, 0) ** 2))


def torso(cuerpo, cuerpo_bvh, rig, tela, borde):
    """Devuelve el torso ya abierto y la superficie entera, que sostiene los bordes."""
    objeto = cuerpo.copy()
    objeto.data = cuerpo.data.copy()
    objeto.name = "tunica-torso"
    bpy.context.scene.collection.objects.link(objeto)
    bm = bmesh.new()
    bm.from_mesh(objeto.data)

    def fuera(p):
        q = Vector((abs(p.x), p.y, p.z))
        return p.z > 1.53 or (en_antebrazo(rig, q) > 1.1 if q.x > 0.25 else p.z < 0.98)

    bmesh.ops.delete(bm, geom=[f for f in bm.faces if fuera(f.calc_center_median())], context="FACES")
    bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=1, use_grid_fill=True)
    for _ in range(30):
        bmesh.ops.smooth_vert(bm, verts=[w for w in bm.verts if not w.is_boundary], factor=0.5,
                              use_axis_x=True, use_axis_y=True, use_axis_z=True)
    bm.normal_update()
    for w in bm.verts:
        # Pliegues: verticales al ceñirse en la cintura y en diagonal hacia el cruce.
        vuelta = math.atan2(w.co.x, -w.co.y)
        ceñido = v.suave(1.26, 1.12, w.co.z) * (abs(w.co.x) < 0.2)
        arruga = 0.0035 * ceñido * math.sin(26 * vuelta + 1.3 * math.sin(3 * vuelta))
        arruga += 0.0022 * v.suave(1.42, 1.30, w.co.z) * math.sin(70 * (w.co.z * 0.8 - w.co.x * 0.6))
        w.co += w.normal * (0.013 + arruga)
    # Donde el alisado haya hundido la tela en el cuerpo, se saca.
    for w in bm.verts:
        pie, normal, _, _ = cuerpo_bvh.find_nearest(w.co)
        falta = 0.009 - (w.co - pie).dot(normal)
        if falta > 0:
            w.co += normal * falta
    ensanchar_mangas(bm, rig)
    # Puño y ribete, cortados por planos exactos.
    for lado in ("Left", "Right"):
        codo, muneca = v.hueso(rig, lado + "ForeArm"), v.hueso(rig, lado + "Hand")
        for t in (PUÑO, 1.0):
            bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=codo.lerp(muneca, t),
                                   plane_no=muneca - codo)
    sobra = lambda p: abs(p.x) > 0.25 and en_antebrazo(rig, p) > 1
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if sobra(f.calc_center_median())], context="FACES")
    bm.normal_update()
    entera = v.BVHTree.FromBMesh(bm)

    def abierto(p):
        if p.z > 1.478:
            return True
        if p.y > 0.0:
            return p.z > 1.468 and abs(p.x) < 0.066
        return abs(p.x) < borde_x(p.z) - 0.004

    bmesh.ops.delete(bm, geom=[f for f in bm.faces if abierto(f.calc_center_median())], context="FACES")
    capa = bm.loops.layers.uv.verify()
    for cara in bm.faces:
        cara.smooth = True
        cara.material_index = 0
        for bucle in cara.loops:
            p = bucle.vert.co
            bucle[capa].uv = ((p.y if abs(cara.normal.x) > 0.75 else p.x) / 0.12, p.z / 0.12)
        centro = cara.calc_center_median()
        if abs(centro.x) > 0.25 and en_antebrazo(rig, centro) > PUÑO:
            cara.material_index = 1
            # La greca corre alrededor del puño: se mide a lo largo de su caída.
            for bucle in cara.loops:
                p = bucle.vert.co
                bucle[capa].uv = ((p.z + 0.5 * p.y) / 0.045, (en_antebrazo(rig, p) - PUÑO) / (1 - PUÑO))
    # Antes de volcar la malla: al vaciar los materiales se pierden los índices.
    objeto.data.materials.clear()
    objeto.data.materials.append(tela)
    objeto.data.materials.append(borde)
    bm.to_mesh(objeto.data)
    bm.free()
    for m in list(objeto.modifiers):
        if m.type != "ARMATURE":
            objeto.modifiers.remove(m)
    return entera


def solapas(rig, superficie, borde, lino):
    n, columnas = 90, 7

    def linea(s, fuera):
        """Curva sobre la tela, a `fuera` metros del borde de la abertura."""
        def rayo(desde, hacia, cerca):
            choque = superficie.ray_cast(Vector(desde), Vector(hacia), 1)[0]
            return choque or superficie.find_nearest(Vector(cerca))[0]

        arriba = max(fuera, -0.02)  # Junto al cuello no puede entrar más.
        puntos = [rayo((x * s, 0.4, 1.452 - arriba), (0, -1, 0), (x * s, 0.05, 1.452 - arriba)) for x in (0, 0.045)]
        puntos.append(rayo(((HOMBRO + arriba) * s, 0.015, 1.8), (0, 0, -1), ((HOMBRO + arriba) * s, 0.015, 1.45)))
        for z, x in reversed(BORDE[:-1]):  # El último ya es el hombro.
            if s > 0 or z >= CRUCE:
                puntos.append(rayo(((x + fuera) * s, -0.6, z), (0, 1, 0), ((x + fuera) * s, -0.08, z)))
        return v.curva(puntos, n)

    # El lado izquierdo cruza por encima del derecho.
    for nombre, s, dentro, fuera, alza, mat in (
        ("lino-R", -1, -0.030, 0.0, 0.002, lino), ("seda-R", -1, -0.018, 0.022, 0.006, borde),
        ("lino-L", 1, -0.030, 0.0, 0.009, lino), ("seda-L", 1, -0.018, 0.022, 0.013, borde),
    ):
        (a, largo), (b, _) = linea(s, dentro), linea(s, fuera)
        puntos = []
        for p, q in zip(a, b):
            fila = []
            for j in range(columnas):
                u = j / (columnas - 1)
                pie, normal, _, _ = superficie.find_nearest(p.lerp(q, u))
                fila.append(pie + normal * (alza - 0.003 * (2 * u - 1) ** 4))
            puntos.append(fila)
        for _ in range(4):
            for i in range(1, n - 1):
                puntos[i] = [(x + 2 * y + z) / 4 for x, y, z in zip(puntos[i - 1], puntos[i], puntos[i + 1])]
        tile = fuera - dentro
        vs, c, uv, ind = v.rejilla(
            puntos, lambda i, j: (i / n * largo / tile, j / (columnas - 1)), False, lambda i, j: 0)
        v.crear(f"tunica-cuello-{nombre}", rig, vs, c, uv, [mat], ind, [v.pesos_tronco(p) for p in vs])


def retocar(objeto, cambio):
    """Aplica `cambio` a los píxeles (n, 4) de la textura de un objeto."""
    for nodo in objeto.data.materials[0].node_tree.nodes:
        if nodo.type == "TEX_IMAGE" and nodo.image:
            pixeles = np.empty(len(nodo.image.pixels), np.float32)
            nodo.image.pixels.foreach_get(pixeles)
            nodo.image.pixels.foreach_set(cambio(pixeles.reshape(-1, 4)).ravel())
            nodo.image.pack()


def arreglar_mirada():
    """Pestañas oscuras; ojos y cejas propios (rostro.py)."""

    def pestañas(p):
        p[:, :3] *= 0.15
        p[:, 3] = np.clip(p[:, 3], 0, 1) * 0.55
        return p

    retocar(next(o for o in bpy.data.objects if "eyelash" in o.name), pestañas)
    # Las cejas van pintadas en la piel (rostro.py).
    bpy.data.objects.remove(next(o for o in bpy.data.objects if "eyebrow" in o.name), do_unlink=True)


def en_antebrazo(rig, p):
    """Posición a lo largo del antebrazo: 0 en el codo y 1 en la muñeca."""
    codo, muneca = v.hueso(rig, "LeftForeArm"), v.hueso(rig, "LeftHand")
    eje = muneca - codo
    return (Vector((abs(p.x), p.y, p.z)) - codo).dot(eje) / eje.length_squared


# --- Melena -----------------------------------------------------------------


# Las tiras de la textura: (pelos, claridad, desde dónde empiezan las puntas).
# Las tres primeras son fondo en sombra; las siguientes, mechones con luz; las
# dos últimas, unos pocos pelos sueltos.
TIRAS = ((420, 0.40, 0.30), (360, 0.50, 0.34), (300, 0.62, 0.30), (260, 0.95, 0.045), (210, 1.35, 0.045),
         (170, 1.80, 0.30), (34, 2.10, 0.30), (20, 2.60, 0.40))
FONDO, LUZ, RAIZ, SUELTO = (0, 1, 2), (3, 4, 5), (3, 4), (6, 7)


def textura_mechones(azar):
    """Un mechón por tira, pelo a pelo: puntas desiguales y brillo propio."""
    ancho, alto = 4096, 1024
    hueco = ancho // len(TIRAS)
    alfa, tono = np.zeros((alto, ancho), np.float32), np.zeros((alto, ancho), np.float32)
    v_ = np.linspace(0, 1, alto)
    filas = np.arange(alto)
    for m, (pelos, claridad, corte) in enumerate(TIRAS):
        # Los pelos van en hebras: cada una se junta, ondula y brilla a su manera.
        hebras = [(azar.uniform(0.08, 0.92), azar.uniform(2, 6), azar.uniform(0, 6), azar.uniform(0.55, 1.5))
                  for _ in range(max(6, pelos // 14))]
        for k in range(pelos):
            eje, frec, fase, luz = hebras[k % len(hebras)]
            u = np.clip(eje + azar.normal(0, 0.045), 0.03, 0.97)
            punta = 0.015 + corte * (azar.random() ** 1.8 + 0.5 * abs(eje - 0.5))
            junta = 0.35 + 0.65 * v_  # Hacia la punta cada hebra se estrecha.
            x = eje + (u - eje) * junta + 0.018 * np.sin(v_ * frec + fase) + 0.004 * np.sin(v_ * azar.uniform(6, 14) + k)
            x = 0.5 + (x - 0.5) * (0.80 + 0.20 * v_)
            j = ((m + np.clip(x, 0.02, 0.98)) * hueco).astype(int)
            # Pocos pelos muy claros sobre muchos oscuros, y un brillo que va y viene.
            pelo = claridad * luz * (0.45 + 1.1 * azar.random() ** 2.2)
            franja = pelo * (0.80 + 0.35 * np.sin(v_ * 7 + fase + azar.normal(0, 0.5)))
            fuerza = np.clip((v_ - punta) / (0.018 if corte < 0.1 else 0.07), 0, 1)
            for d, w in ((0, 1.0), (1, 0.9), (2, 0.45), (-1, 0.45)):
                q = np.clip(j + d, m * hueco, (m + 1) * hueco - 1)
                gana = fuerza * w > alfa[filas, q] - 0.05 * (azar.random() < 0.5)
                alfa[filas[gana], q[gana]] = (fuerza * w)[gana]
                tono[filas[gana], q[gana]] = franja[gana]
    tono[alfa == 0] = 0.6
    tono = np.clip(tono, 0.12, 3.2)[..., None]
    # Lo oscuro tira a castaño y lo claro a ceniza.
    ceniza = np.array(CENIZA) * tono
    gris = ceniza.mean(2, keepdims=True) * np.array([1.12, 0.98, 0.88])
    return (ceniza + (gris - ceniza) * np.clip((tono - 0.9) / 2.5, 0, 0.6)).astype(np.float32), alfa


def cabellera(cuerpo, rig, ropa, centro, casco):
    """Todo el pelo visible: cientos de tiras finas con transparencia, en capas.
    Debajo solo queda un fondo opaco para que no asome la piel."""
    azar = np.random.default_rng(4)
    rgb, alfa = textura_mechones(azar)
    tiras = v.material("melena", v.imagen("melena", rgb, alfa), 0.66, alfa=True)
    cabeza = v.arbol(cuerpo)
    vertices, caras, uvs, pesos = [], [], [], []
    cuello = bmesh.new()
    for o in bpy.data.objects:
        if o.name.startswith("tunica-cuello"):
            cuello.from_mesh(o.data)
    cuello = v.BVHTree.FromBMesh(cuello)

    def aparta(p):
        """Saca un punto fuera del cuello de la túnica, si lo atraviesa."""
        if not 1.39 < p.z < 1.52:
            return p
        pie, _, _, lejos = cuello.find_nearest(p)
        fuera = Vector((pie.x, pie.y - centro.y, 0)).normalized()
        falta = 0.007 - (p - pie).dot(fuera)
        return p + fuera * falta if lejos < 0.035 and falta > 0 else p

    def tira(puntos, m):
        """Añade una tira; `puntos` va por filas, de la raíz a la punta."""
        filas, columnas = len(puntos), len(puntos[0])
        for _ in range(2):
            for i in range(1, filas - 1):
                puntos[i] = [(a + 2 * b + d) / 4 for a, b, d in zip(puntos[i - 1], puntos[i], puntos[i + 1])]
        puntos = [[aparta(p) for p in fila] for fila in puntos]
        # Sin llegar a los bordes de la textura, que se repite.
        uv = lambda i, j: ((m + 0.02 + 0.96 * j / (columnas - 1)) / len(TIRAS), 0.994 - 0.988 * i / (filas - 1))
        vs, c, u, _ = v.rejilla(puntos, uv, False, lambda i, j: 0)
        n = len(vertices)
        vertices.extend(vs)
        caras.extend([tuple(n + k for k in cara) for cara in c])
        uvs.extend(u)
        for p in vs:
            a = v.suave(1.43, 1.53, p.z)
            pesos.append({"Head": a, "Spine2": 1 - a})

    # 1. Lo recogido: del moño al nacimiento, siguiendo el casco y cruzándose.
    alto, vuelta = len(casco), len(casco[0])

    def en_casco(i, j):
        i = min(max(i, 0), alto - 1.001)
        a, b = int(i), int(math.floor(j))
        fi, fj = i - a, j - b
        fila = lambda k: casco[k][b % vuelta].lerp(casco[k][(b + 1) % vuelta], fj)
        return fila(a).lerp(fila(a + 1), fi)

    def tras(x, z):
        choque = ropa.ray_cast(Vector((x, 0.6, z)), Vector((0, -1, 0)), 1)[0]
        return choque.y if choque else 0.05

    filas, arranque = 30, centro.z + 0.070

    def caida(th, fin, separa, fase, onda):
        radio, hilo = 0.0, []
        for i in range(filas):
            t = i / (filas - 1)
            z = arranque + (fin - arranque) * t
            d = Vector((math.sin(th), math.cos(th), 0))
            eje = Vector((0, centro.y, z))
            choque = cabeza.ray_cast(eje + d * 0.3, -d, 0.3)[0] if z > 1.47 else None
            radio = max(radio * 0.984, (choque - eje).length if choque else 0)
            fuera = 0.004 + separa * v.suave(0.05, 0.35, t)
            arriba = eje + d * (radio + fuera)
            x = arriba.x * (1.12 - 0.20 * v.suave(0.5, 1, t)) + onda * math.sin(5 * t + fase) * v.suave(0.25, 0.8, t)
            abajo = Vector((x, tras(x, z) + fuera + 0.4 * onda * math.cos(6 * t + fase), z))
            hilo.append(arriba.lerp(abajo, v.suave(1.49, 1.39, z)))
        return hilo

    def peinado(j0, medio, tipo, alza, levanta, abre, fase, serpea, nace=0.0, cae=0.0, onda=0.006, filas_=20):
        """Un mechón desde el recogido (arriba) hasta el nacimiento del pelo. `abre`
        lo aparta del centro al subir y `levanta` lo despega nada más nacer."""
        hilos = []
        for col in range(3):
            hilo = []
            for i in range(filas_):
                t = i / (filas_ - 1)  # 1 en la frente, 0 en el recogido.
                sube = 1 - t
                desvio = abre * math.sin(math.pi * min(sube * 0.75, 1)) + serpea * math.sin(6 * t + fase)
                p = en_casco((alto - 1) * sube + nace * t, j0 + desvio + medio * (col - 1) * (0.55 + 0.45 * t))
                bulto = v.suave(0, 0.20, sube) * (1 - 0.75 * v.suave(0.35, 1, sube))
                if cae:
                    bulto = 0.4 + 0.6 * math.sin(math.pi * min(sube, 1))
                hilo.append(p + (p - centro).normalized() * (alza * (0.25 + 0.75 * v.suave(0, 0.1, sube)) + levanta * bulto
                                                             + 0.0010 * (col == 1)))
            if cae:
                # Deja el casco donde más sobresale, no donde ya se mete hacia la nuca.
                corte = max(range(filas_ // 2, filas_), key=lambda i: math.hypot(hilo[i].x, hilo[i].y - centro.y))
                hilo = hilo[:corte + 1]
                p = hilo[-1]
                th = max(-1.75, min(1.75, math.atan2(p.x, p.y - centro.y)))
                resto = caida(th, p.z - cae, 0.014 + alza, fase, onda)
                # Sale del casco a su misma altura y se va posando en la melena.
                salto = p - min(resto, key=lambda q: abs(q.z - p.z))
                salto.z = 0
                resto = [q + salto * v.suave(0.20, 0, p.z - q.z) for q in resto if q.z < p.z - 0.022]
                hilo, _ = v.curva(hilo[:-1] + resto[::2], 30)
            hilos.append(hilo)
        tira([list(f) for f in zip(*hilos)], tipo)

    elige = lambda grupo: int(grupo[azar.integers(len(grupo))])
    # Fondo tupido y en sombra, pegado al casco.
    for k in range(170):
        peinado(vuelta * k / 170, azar.uniform(1.8, 2.8), elige(RAIZ if k % 2 and not 0.27 < k / 170 < 0.73 else FONDO), 0.0012 + 0.001 * azar.random(), 0.002,
                0, azar.random() * 6, 0.3, nace=azar.uniform(0, 1.2), cae=azar.uniform(0.10, 0.30) if 0.27 < k / 170 < 0.73 else 0)
    # Mechones de delante y de los lados: nacen en la frente, se levantan y se
    # abren desde el pico hacia atrás. Van en grupos que comparten movimiento.
    for g in range(76):
        a = (g + azar.uniform(0.2, 0.8)) / 64 * 2 - 1  # De sien a sien.
        if g >= 64:  # Refuerzo en la raya, donde se separan.
            a = (g - 69.5) / 64
        j0 = a * vuelta * 0.27
        abre = math.copysign(azar.uniform(3.0, 8.0) * (1 - 0.5 * abs(a)) * (0.10 + 0.90 * v.suave(0, 0.16, abs(a))), a)
        levanta, fase, serpea = azar.uniform(0.002, 0.010) * (1 - 0.45 * abs(a)), azar.random() * 6, azar.uniform(0.2, 0.9)
        for k in range(7):
            peinado(j0 + azar.normal(0, 0.8), azar.uniform(0.5, 1.3), elige(LUZ if k > 1 else FONDO), 0.0025 + 0.0011 * k,
                    levanta + azar.uniform(-0.001, 0.0015), abre + azar.normal(0, 0.7), fase + azar.normal(0, 0.2), serpea,
                    nace=azar.uniform(0, 1.0) if k < 5 else azar.uniform(1, 7))
        for _ in range(2):
            peinado(j0 + azar.normal(0, 1.5), azar.uniform(0.6, 1.2), elige(SUELTO), 0.010, levanta + azar.uniform(0, 0.006),
                    abre + azar.normal(0, 2.0), azar.random() * 6, azar.uniform(0.4, 1.4), nace=azar.uniform(0, 5))
    # Por detrás el mechón no acaba en el casco: sigue y cae con la melena.
    for capa in range(6):
        for k in range(44):
            j0 = vuelta * (0.205 + 0.59 * (k + azar.random()) / 44)
            peinado(j0, azar.uniform(1.2, 2.4), elige(FONDO if capa < 2 else SUELTO if capa == 5 else LUZ), 0.002 + 0.0022 * capa,
                    azar.uniform(0, 0.004), azar.normal(0, 1.2), azar.random() * 6, azar.uniform(0.2, 0.8),
                    cae=azar.uniform(0.14, 0.42), onda=azar.uniform(0.008, 0.018), filas_=16)

    # 2. Lo suelto: baja pegado a la cabeza y luego a la espalda.
    hilos = [caida(1.40 * (2 * j / 39 - 1), 1.24, 0.011, 0, 0) for j in range(40)]
    vs, c, u, ind = v.rejilla([[aparta(p) for p in f] for f in zip(*hilos)],
                              lambda i, j: (j / 40 * 5, 0.95 - 0.6 * i / filas), False, lambda i, j: 0)
    v.crear("pelo-fondo", rig, vs, c, u, [bpy.data.materials["pelo"]], ind,
            [{"Head": v.suave(1.43, 1.53, p.z), "Spine2": 1 - v.suave(1.43, 1.53, p.z)} for p in vs])
    for capa, (cuantas, fin, separa, abre) in enumerate(
            ((50, 1.06, 0.012, 1.78), (50, 1.07, 0.015, 1.74), (46, 1.09, 0.018, 1.68), (42, 1.12, 0.021, 1.60),
             (38, 1.15, 0.024, 1.54), (30, 1.09, 0.029, 1.62))):
        for k in range(cuantas):
            th = abre * (2 * (k + 0.5) / cuantas - 1) + azar.normal(0, 0.04)
            medio = azar.uniform(0.05, 0.12)
            final = fin + azar.uniform(-0.04, 0.08) + 0.06 * (th / abre) ** 2
            fase, sube, onda = azar.random() * 6, azar.uniform(-0.002, 0.003), azar.uniform(0.010, 0.022)
            hilos = [caida(th + medio * j, final, separa + sube + 0.003 * (j == 0), fase, onda) for j in (-1, 0, 1)]
            tira([list(f) for f in zip(*hilos)], elige(FONDO if capa < 2 else SUELTO if capa == 5 else LUZ))

    # 3. Mechones por delante de los hombros y pelos finos junto a la cara.
    def delante(x, z):
        choque = ropa.ray_cast(Vector((x, -0.6, z)), Vector((0, 1, 0)), 1)[0]
        return choque.y if choque else -0.08

    def mechon(guia, ancho, m, s, frontal):
        linea, _ = v.curva(guia, 26)
        puntos = []
        for i, p in enumerate(linea):
            t = i / 25
            lateral = Vector((0.35, -0.94, 0)).lerp(Vector((1, 0, 0)), max(v.suave(0.1, 0.45, t), frontal)).normalized()
            lateral.x *= s
            normal = Vector((0, 0, 1)).cross(lateral).normalized() * s
            puntos.append([p + lateral * ancho * (1 - 0.35 * t) * (c / 2 - 0.5) + normal * 0.0025 * (c == 1)
                           for c in range(3)])
        tira(puntos, m)

    for s in (1, -1):
        for k in range(26):
            q = (k % 13) / 12
            corre, fin = 0.026 * q + azar.normal(0, 0.002), 1.17 + azar.uniform(-0.04, 0.08)
            guia = [Vector((0.052 * s, centro.y + 0.006 + corre, 1.604)), Vector((0.071 * s, centro.y + 0.002 + corre, 1.580)),
                    Vector(((0.080 + 0.004 * q) * s, centro.y + corre, 1.545)),
                    Vector(((0.086 + 0.006 * q) * s, centro.y - 0.002 + corre * 0.8, 1.480))]
            fase = 1.3 * (k % 4) + azar.normal(0, 0.35)  # Cuatro ondas, no un pelo por su cuenta.
            for z in (1.40, 1.33, 1.26, fin):
                x = 0.104 + corre * 0.9 + 0.015 * math.sin(z * 30 + fase)
                guia.append(Vector((x * s, delante(x * s, z) - 0.026 - 0.008 * azar.random(), z)))
            mechon(guia, azar.uniform(0.010, 0.020), elige(FONDO if k < 8 else SUELTO if k > 22 else LUZ), s, 0)
        for k in range(6):
            # Nacen en la sien, se abren y bajan rozando el pómulo.
            j0 = vuelta * (0.085 + 0.012 * k) * s
            raiz, antes = en_casco(1.5, j0), en_casco(7, j0)
            fuera = (raiz - centro).normalized()
            largo = azar.uniform(0.12, 0.21)
            p1 = raiz + fuera * 0.010 + Vector((0.012 * s, 0, -0.018))
            riza = azar.uniform(0.004, 0.010)
            guia = [antes + fuera * 0.003, raiz + fuera * 0.008, p1,
                    Vector((0.082 * s + riza * s, p1.y + 0.010, raiz.z - 0.40 * largo)),
                    Vector(((0.079 - riza) * s, p1.y + 0.014, raiz.z - 0.70 * largo)),
                    Vector(((0.080 + riza) * s, p1.y + 0.006, raiz.z - largo))]
            mechon(guia, azar.uniform(0.006, 0.013), 5 + k % 3, s, 0.6)
    # El fondo del casco se mete por detrás, para que su borde no asome entre las tiras.
    for w in bpy.data.objects["pelo-casco"].data.vertices:
        hondo = 0.012 * v.suave(centro.y, centro.y + 0.03, w.co.y) * v.suave(centro.z + 0.06, centro.z - 0.01, w.co.z)
        w.co -= (w.co - centro).normalized() * hondo
    v.crear("pelo-tiras", rig, vertices, caras, uvs, [tiras], [0] * len(caras), pesos)
    # La luz resbala por la melena como un volumen, no tira a tira.
    malla = bpy.data.objects["pelo-tiras"].data
    normales = []
    for cara in malla.polygons:  # Todas miran hacia fuera.
        if cara.normal.dot(cara.center - Vector((0, centro.y, min(max(cara.center.z, 1.40), centro.z)))) < 0:
            cara.flip()
    malla.update()
    for w in malla.vertices:
        eje = Vector((0, centro.y, min(max(w.co.z, 1.40), centro.z)))
        n = w.normal if w.normal.dot(w.co - eje) > 0 else -w.normal
        normales.append(((w.co - eje).normalized() * 0.6 + n * 0.4).normalized())
    malla.normals_split_custom_set_from_vertices(normales)
    print(f"PELO {len(caras) * 2} triángulos")


def recogido(rig, base):
    """Moño alto y prieto, sujeto con un aro de bronce."""
    bpy.data.objects.remove(bpy.data.objects["pelo-mono"], do_unlink=True)
    sube = MONO * 0.010  # Lo que levanta el volumen del pelo.
    base = base + sube
    talla = 0.78
    bpy.data.objects["horquilla"].data.transform(Matrix.Translation(sube))
    lado = Vector((1, 0, 0))
    frente = lado.cross(MONO).normalized()

    def torno(nombre, perfil, mat, pliegue=0.0, uv=lambda i, j: (0, 0), n=48):
        aro = []
        for h, r in perfil:
            aro.append([base + MONO * h * talla + (lado * math.cos(a) + frente * math.sin(a)) * r * talla
                        * (1 + pliegue * (math.sin(9 * a + 60 * h) + 0.6 * math.sin(17 * a + 90 * h)))
                        for a in (2 * math.pi * k / n for k in range(n))])
        vs, c, uvs, ind = v.rejilla(aro, uv, True, lambda i, j: 0)
        v.crear(nombre, rig, vs, c, uvs, [mat], ind, [{"Head": 1}] * len(vs))

    perfil = [(-0.022, 0.044), (-0.008, 0.026), (0.004, 0.0205), (0.014, 0.0215), (0.024, 0.0275), (0.034, 0.0315),
              (0.044, 0.0315), (0.052, 0.0275), (0.058, 0.0195), (0.061, 0.010), (0.062, 0.0005)]
    fino, _ = v.curva([Vector((h, r, 0)) for h, r in perfil], 40)
    torno("pelo-mono", [(p.x, max(p.y, 0.0004)) for p in fino], bpy.data.materials["pelo"], 0.022,
          lambda i, j: (j / 48 * 2, 0.2 + 0.75 * i / 40))
    torno("horquilla-aro", [(-0.004, 0.0235), (-0.004, 0.0262), (0.000, 0.0275), (0.012, 0.0268), (0.020, 0.0300),
                            (0.023, 0.0318), (0.023, 0.0285)], bpy.data.materials["bronce"])


# --- Conjunto ---------------------------------------------------------------


def recortar_cuerpo(cuerpo, rig):
    """Deja solo la piel que se ve: cabeza, cuello, escote y manos."""
    bm = bmesh.new()
    bm.from_mesh(cuerpo.data)

    def visible(p):
        if p.z > 1.40 and abs(p.x) < 0.11:
            return True
        if p.z > 1.28 and p.y < 0 and abs(p.x) < max(borde_x(p.z), 0) + 0.02:
            return True
        return abs(p.x) > 0.25 and en_antebrazo(rig, p) > 0.6

    bmesh.ops.delete(bm, geom=[f for f in bm.faces if not visible(f.calc_center_median())], context="FACES")
    for f in bm.faces:
        f.material_index = 0
    bm.to_mesh(cuerpo.data)
    bm.free()
    while len(cuerpo.data.materials) > 1:
        cuerpo.data.materials.pop()


def lisa(nombre, color, rugosidad, azar, contraste=1.0):
    trama = 1 + (v.trama(512, azar) - 1) * contraste
    return v.material(nombre, v.imagen(nombre, (np.array(color) * trama).astype(np.float32)), rugosidad)


TRUENO = """
#########.
........#.
.######.#.
.#....#.#.
.#.##.#.#.
.#.#..#.#.
.#.####.#.
.#......#.
.########.
..........
"""


def greca(nombre, fondo, hilo, azar):
    """Espirales cuadradas («dibujo del trueno»), las de los bronces de la época."""
    celda = np.array([[c == "#" for c in fila] for fila in TRUENO.split()], float)
    par = np.hstack([celda, celda[:, ::-1]])
    margen = np.zeros((3, 20))
    raya = np.ones((1, 20))
    dibujo = np.vstack([margen[:1], raya, margen[:1], par, margen[:1], raya, margen[:1]])
    filas = (np.arange(512) * dibujo.shape[0] // 512)[:, None]
    mezcla = dibujo[filas, (np.arange(512) * 20 // 512)[None]][..., None]
    rgb = (np.array(fondo) * (1 - mezcla) + np.array(hilo) * mezcla) * v.trama(512, azar)
    return v.material(nombre, v.imagen(nombre, rgb.astype(np.float32)), 0.6)


def delantal(rig, falda, tela, borde):
    """Bixi: el paño que colgaba de la faja en el traje de corte masculino."""
    filas, columnas = 34, 17
    fondo, puntos, pesos = 0.36, [], []
    sale = [0.0] * columnas
    for i in range(filas):
        t = i / (filas - 1)
        z = 1.06 + (fondo - 1.06) * t
        fila = []
        for j in range(columnas):
            u = 2 * j / (columnas - 1) - 1
            x = u * (0.088 + 0.030 * t)
            choque = falda.ray_cast(Vector((x, -0.9, z)), Vector((0, 1, 0)), 1)[0]
            # No vuelve hacia dentro: cuelga recto desde lo más saliente.
            sale[j] = max(sale[j], -(choque.y if choque else -0.1))
            fila.append(Vector((x, -sale[j] - 0.012 - 0.003 * math.cos(5 * u + 0.6) * t, z)))
        puntos.append(fila)
        pesos += [{"Hips": 1 - 0.3 * t, "LeftUpLeg": 0.15 * t, "RightUpLeg": 0.15 * t}] * columnas
    for _ in range(4):
        puntos = [[sum((f[min(max(j + d, 0), columnas - 1)] for d in (-1, 0, 1)), Vector()) / 3 for j in range(columnas)]
                  for f in puntos]
    vs, c, uv, ind = v.rejilla(puntos, lambda i, j: (j / 16 * 1.6, i / filas * 5), False, lambda i, j: 0)
    v.crear("faja-delantal", rig, vs, c, uv, [tela], ind, pesos)
    # Ribete, como tira aparte para que la greca siga el borde.
    camino = [(i, 0) for i in range(filas)] + [(filas - 1, j) for j in range(1, columnas)]
    camino += [(i, columnas - 1) for i in range(filas - 2, -1, -1)]
    tira, largo = [], 0.0
    pasos = []
    for k, (i, j) in enumerate(camino):
        p = puntos[i][j]
        q = p.copy()
        if j == 0 or j == columnas - 1:
            q.x += 0.026 if j == 0 else -0.026
        if i == filas - 1:
            q.z += 0.026
        q.y = min(p.y, puntos[i][min(max(j, 2), columnas - 3)].y)
        fuera = Vector((0, -0.005, 0))
        tira.append([p + fuera, q + fuera])
        largo += (p - puntos[camino[k - 1][0]][camino[k - 1][1]]).length if k else 0
        pasos.append(largo)
    vs, c, uv, ind = v.rejilla(tira, lambda i, j: (pasos[i] / 0.045, j), False, lambda i, j: 0)
    v.crear("faja-ribete", rig, vs, c, uv, [borde], ind, [{"Hips": 0.85, "LeftUpLeg": 0.075, "RightUpLeg": 0.075}] * len(vs))


def vestir(cuerpo, rig):
    azar = np.random.default_rng(5)
    seda = lisa("seda-hueso", HUESO, 0.72, azar, 0.7)
    borde = greca("seda-azul", AZUL, PLATA, azar)
    azul = lisa("seda-azul-lisa", AZUL, 0.6, azar)
    lino = v.material("lino-cuello", None, 0.9, LINO)
    negro = v.material("zapato", None, 0.85, v.NEGRO)
    cuerpo_bvh = v.arbol(cuerpo)
    entera = torso(cuerpo, cuerpo_bvh, rig, seda, borde)
    pano = v.falda(cuerpo_bvh, rig, seda, borde, vuelo=0.95)
    solapas(rig, entera, borde, lino)
    falda = v.arbol(pano)
    delantal(rig, falda, azul, borde)
    v.faja(rig, falda, borde)
    v.zapatos(cuerpo, rig, negro)
    return entera


def craneo(cuerpo):
    """Centro de la cabeza, colocado como en la protagonista."""
    alto = max(w.co.z for w in cuerpo.data.vertices)
    ys = [w.co.y for w in cuerpo.data.vertices if w.co.z > alto - 0.13]
    return Vector((0, (min(ys) + max(ys)) / 2, alto - 0.104 * (max(ys) - min(ys)) / 0.183))


def main():
    args = base.argumentos()
    for objeto in list(bpy.data.objects):
        bpy.data.objects.remove(objeto, do_unlink=True)
    piel = PIEL if args.piel == base.PIEL else args.piel
    cejas = CEJAS if args.cejas == base.CEJAS else args.cejas
    cuerpo = base.crear_humana(piel, cejas, "cortesano", FENOTIPO, RASGOS, LADOS)
    base.fijar_forma(cuerpo)
    rig = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    escalar(ALTURA_CUELLO / v.hueso(rig, "Neck").z)
    bpy.context.view_layer.update()
    base.arreglar_materiales()
    arreglar_mirada()
    ropa = vestir(cuerpo, rig)
    recortar_cuerpo(cuerpo, rig)
    rostro.afinar_malla(cuerpo)
    rostro.perfilar(cuerpo, rostro.Medidas(cuerpo))
    parpados = rostro.Medidas(cuerpo).parpados()
    rostro.ojos(rig)
    pestañas = next(o for o in bpy.data.objects if "eyelash" in o.name)
    rostro.rasgar_ojos([cuerpo, pestañas], rostro.Medidas(cuerpo), parpados)
    rostro.esculpir(cuerpo, rostro.Medidas(cuerpo))
    for _ in range(2):
        rostro.cerrar_boca(cuerpo, rostro.Medidas(cuerpo))
    centro = craneo(cuerpo)
    base_mono, casco = v.peinar(cuerpo, rig, centro, NACIMIENTO, MONO, repite=5, rugosidad=0.6, borde=0.07, nuca=0.3,
                                volumen_maximo=0.013, color=tuple(0.55 * c for c in CENIZA))
    recogido(rig, base_mono)
    # Antes que la melena, que tiene muchas más caras.
    rostro.hornear(cuerpo, rostro.Medidas(cuerpo), TONO, casco[0], (centro, MONO), np.array(CENIZA) * 0.5)
    cabellera(cuerpo, rig, ropa, centro, casco)
    # La boca está cerrada: los dientes solo asomarían por las comisuras.
    bpy.data.objects.remove(next(o for o in bpy.data.objects if "teeth" in o.name), do_unlink=True)
    base.juntar("vestuario", ("tunica", "faja", "zapato", "pelo", "horquilla"))
    # Un antebrazo recogido ante la faja, luciendo la manga, y el otro suelto.
    postura = animacion.recoger_manos(rig, {
        "Left": ((0.275, -0.07, 0.885), animacion.Y, Vector((0.05, -0.22, -1))),
        "Right": ((-0.085, -0.225, 1.095), -animacion.Z, Vector((0.95, -0.12, -0.22))),
    }, cierre=-1.5)
    acciones = {"Reposo": animacion.accion(rig, "Reposo", 5.0, animacion.quieta(rig), postura)}
    altura = max(w.co.z for w in cuerpo.data.vertices)
    print(f"ALTURA {altura:.3f} m, hombros {v.hueso(rig, 'LeftArm')}, craneo {craneo(cuerpo)}")
    if args.capturas:
        base.estudio()
        base.capturar(args.capturas, "el", altura, args.solo_cara, rig, acciones)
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
