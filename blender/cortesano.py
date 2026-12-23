"""Genera al joven de la corte que espera en el salón: un adulto de unos 25
años, de melena larga medio recogida y túnica gris cruzada bajo un manto azul niebla. Comparte con la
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
from mathutils import Matrix, Vector, kdtree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import animacion
import barba
import bordado
import protagonista as base
import rostro
import telas
import vestuario as v
from vestuario import suave

# --- Aspecto ----------------------------------------------------------------

FENOTIPO = {
    "gender": 1.0,
    "age": 0.53,
    "muscle": 0.40,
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
    "nose-scale-horiz-decr": 0.25,
    "nose-width1-decr": 0.3,
    "nose-width2-decr": 0.35,
    "nose-width3-incr": 0.15,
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
    "torso-scale-horiz-decr": 0.65,
    "torso-scale-depth-decr": 0.35,
    "torso-muscle-pectoral-decr": 1.0,
    "torso-muscle-dorsi-decr": 0.7,
}
LADOS = {"eye-scale-incr": 1.0, "eye-height2-decr": 0.1, "eye-corner2-up": 0.15, "cheek-bones-incr": 0.3, "cheek-volume-decr": 0.05,
         "upperarm-scale-horiz-decr": 0.6, "upperarm-scale-depth-decr": 0.4, "upperarm-shoulder-muscle-decr": 1.0}
TONO = (237, 199, 195)  # Piel clara.
PIEL = "young_asian_male"
CEJAS = "eyebrow012"
ALTURA = 1.80

# La ropa se diseñó sobre el cuerpo de ella: él se viste con el cuello a la
# misma altura y al final se lleva a su estatura.
ALTURA_CUELLO = 1.424

TOPO = (0.165, 0.138, 0.128)
TOPO_CLARO = (0.176, 0.149, 0.139)
NIEBLA = (0.38, 0.415, 0.50)
NIEBLA_CLARA = (0.45, 0.485, 0.565)
LINO = (0.66, 0.645, 0.62)
LINO_CLARO = (0.74, 0.725, 0.70)
CENIZA = (0.148, 0.107, 0.098)  # Castaño ceniza del pelo.

# Recogido pequeño por detrás de la coronilla: de frente solo se ve el volumen.
MONO = Vector((0, 0.80, 0.60)).normalized()
# Nacimiento del pelo, con pico en el centro de la frente y entradas a los lados
# (ver vestuario.py). Por detrás solo se recoge la mitad de arriba.
NACIMIENTO = [(0.0, 1.99), (0.16, 1.90), (0.38, 1.80), (0.62, 1.79), (0.85, 1.85), (1.10, 1.92), (1.30, 1.72),
              (1.46, 1.52), (1.70, 1.32), (2.2, 1.20), (math.pi, 1.14)]

# Borde del cuello: (altura, distancia al centro). El lado izquierdo cruza sobre
# el derecho y muere en la faja; el derecho acaba debajo de él.
BORDE = [(1.06, -0.092), (1.12, -0.070), (1.19, -0.042), (1.26, -0.012), (1.32, 0.016), (1.37, 0.038), (1.41, 0.056), (1.45, 0.070)]
CRUCE = 1.18
PUÑO = 0.84  # Dónde empieza el ribete de la manga, a lo largo del antebrazo.

# ---------------------------------------------------------------------------


def borde_x(z):
    for (z0, x0), (z1, x1) in zip(BORDE, BORDE[1:]):
        if z <= z1:
            return x0 + (x1 - x0) * max((z - z0) / (z1 - z0), 0)
    return BORDE[-1][1]


def entra(metido, z):
    """Cuánto asoma una túnica bajo la otra: poco en la nuca y más en el pecho."""
    return metido if metido < 0 else metido * (0.40 + 0.60 * v.suave(1.45, 1.36, z))


def escalar(factor):
    m = Matrix.Scale(factor, 4)
    for datos in {o.data for o in bpy.data.objects if o.type in ("MESH", "ARMATURE")}:
        datos.transform(m)


def aplanar_pecho(cuerpo, cuerpo_bvh):
    """Lo que tapa la ropa: del cuello a la faja, en línea recta, para que la tela caiga a plomo."""
    alto, bajo = 1.395, 1.10

    def frente(x, z):
        ys = [q.y for q in (cuerpo_bvh.ray_cast(Vector((x + d, -0.6, z)), Vector((0, 1, 0)), 1)[0] for d in (-0.02, 0, 0.02)) if q]
        return sum(ys) / len(ys) if ys else None

    lineas = {k: (frente(k * 0.01, alto), frente(k * 0.01, bajo)) for k in range(-19, 20)}
    for w in cuerpo.data.vertices:
        p = w.co
        if not (bajo < p.z < alto and abs(p.x) < 0.18 and p.y < -0.02):
            continue
        k = math.floor(p.x / 0.01)
        a, b = lineas[k], lineas[k + 1]
        if None in a + b:
            continue
        t, f = (p.z - bajo) / (alto - bajo), p.x / 0.01 - k
        recta = (a[1] + (a[0] - a[1]) * t) * (1 - f) + (b[1] + (b[0] - b[1]) * t) * f
        p.y += (recta - p.y) * v.suave(0.175, 0.125, abs(p.x)) * v.suave(-0.02, -0.06, p.y)
    cuerpo.data.update()


def torso(cuerpo, cuerpo_bvh, rig, tela, borde, nombre="tunica-torso", grosor=0.014, metido=0.0, puño=0.93):
    """Devuelve el torso ya abierto y la superficie entera, que sostiene los bordes."""
    objeto = cuerpo.copy()
    objeto.data = cuerpo.data.copy()
    objeto.name = nombre
    bpy.context.scene.collection.objects.link(objeto)
    bm = bmesh.new()
    bm.from_mesh(objeto.data)

    def fuera(p):
        q = Vector((abs(p.x), p.y, p.z))
        return p.z > 1.53 or (en_antebrazo(rig, q) > 1.2 if q.x > 0.25 else p.z < 0.98)

    bmesh.ops.delete(bm, geom=[f for f in bm.faces if fuera(f.calc_center_median())], context="FACES")
    bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=1, use_grid_fill=True)
    for _ in range(30):
        bmesh.ops.smooth_vert(bm, verts=[w for w in bm.verts if not w.is_boundary], factor=0.5,
                              use_axis_x=True, use_axis_y=True, use_axis_z=True)
    bm.normal_update()
    for w in bm.verts:
        # La tela rebosa un poco sobre la faja; los pliegues finos se hacen después.
        arruga = 0.011 * math.exp(-((w.co.z - 1.165) / 0.035) ** 2) * (abs(w.co.x) < 0.2)
        w.co += w.normal * (grosor + arruga)
    # Donde el alisado haya hundido la tela en el cuerpo, se saca.
    for w in bm.verts:
        pie, normal, _, _ = cuerpo_bvh.find_nearest(w.co)
        falta = grosor - 0.004 - (w.co - pie).dot(normal)
        if falta > 0:
            w.co += normal * falta
    # Puño y ribete, cortados por planos exactos.
    for lado in ("Left", "Right"):
        codo, muneca = v.hueso(rig, lado + "ForeArm"), v.hueso(rig, lado + "Hand")
        for t in (PUÑO, puño):
            bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=codo.lerp(muneca, t),
                                   plane_no=muneca - codo)
    sobra = lambda p: abs(p.x) > 0.25 and en_antebrazo(rig, p) > puño
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if sobra(f.calc_center_median())], context="FACES")
    bm.normal_update()
    entera = v.BVHTree.FromBMesh(bm)

    def abierto(p):
        if p.z > 1.448:
            return True
        if p.y > 0.0:
            return p.z > 1.445 and abs(p.x) < 0.090
        return abs(p.x) < borde_x(p.z) - entra(metido, p.z) + 0.008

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


def solapas(rig, cuerpo_bvh, superficie, tela, nombre, metido, ancho, alza, nuca, tapa=None):
    """Cuello cruzado de una túnica: una banda por cada lado que rodea la nuca y baja por el pecho.

    `nuca` es la altura de su borde por detrás; `tapa`, el metido de la túnica que va encima, si la hay."""
    n, columnas, solape = 110, 7, 0.004
    aire = 0.004 + alza
    total = ancho

    def al_cuello(giro, z):
        """Punto junto a la piel del cuello; `giro`, 0 en la nuca y pi/2 en el costado."""
        d = Vector((math.sin(giro), math.cos(giro), 0))
        eje = Vector((0, 0.0, z))
        choque = cuerpo_bvh.ray_cast(eje + d * 0.2, -d, 0.2)[0]
        return (choque or eje + d * 0.06) + d * aire

    def posado(p):
        """Baja un punto hasta el hombro."""
        choque = cuerpo_bvh.ray_cast(Vector((p.x, p.y, 1.7)), Vector((0, 0, -1)), 1)[0]
        return Vector((p.x, p.y, choque.z + aire)) if choque else p

    def linea(s, u):
        """Curva a lo largo de la banda; `u` va del borde del cuello (0) al de fuera (1)."""
        ancho = total
        puntos = []
        for giro, baja in ((0.0, 0.0), (0.55, 0.002), (1.10, 0.009), (1.50, 0.017)):
            dentro = al_cuello(giro, nuca - baja)
            d = Vector((math.sin(giro), math.cos(giro), 0))
            tumba = v.suave(0.2, 1.4, giro)  # Por detrás está de pie; en el hombro, tumbado.
            de_pie = al_cuello(giro, nuca - baja - 0.80 * ancho) + d * 0.002
            fuera = de_pie.lerp(posado(dentro + d * ancho * 0.88), tumba)
            p = dentro.lerp(fuera, u)
            puntos.append(Vector((p.x * s, p.y, p.z)))
        for z, x in reversed(BORDE[:-2]):
            if s > 0 or z >= CRUCE:
                if s < 0 and tapa is None:  # En el pecho, el de debajo asoma menos.
                    ancho = total * (1 - 0.42 * v.suave(1.38, 1.27, z))
                q = (x + ancho * u - solape - entra(metido, z)) * s
                choque = superficie.ray_cast(Vector((q, -0.6, z)), Vector((0, 1, 0)), 1)[0]
                puntos.append(choque or superficie.find_nearest(Vector((q, -0.08, z)))[0])
        return v.curva(puntos, n)

    # El lado izquierdo cruza por encima del derecho.
    for letra, s, alza_s in (("R", -1, alza), ("L", 1, alza + 0.005)):
        lineas = [linea(s, j / (columnas - 1)) for j in range(columnas)]
        largo = lineas[0][1]
        puntos = []
        for i in range(n):
            fila = []
            for j in range(columnas):
                u, p = j / (columnas - 1), lineas[j][0][i]
                grueso = -0.0035 * (2 * u - 1) ** 8
                sube = alza_s + grueso
                pie, normal, _, _ = superficie.find_nearest(p)
                if pie.y < 0:
                    filo = borde_x(pie.z)
                    if s < 0:  # Bajo el paño izquierdo, que lo cubre.
                        sube -= 0.016 * v.suave(0.004, 0.018, pie.x - filo + entra(metido, pie.z))
                    if tapa is not None:
                        sube -= 0.007 * v.suave(-0.002, 0.012, abs(pie.x) - filo + tapa)
                # En el pecho va sobre la tela; en el cuello y el hombro, sobre el cuerpo.
                piel, hacia, _, _ = cuerpo_bvh.find_nearest(p)
                suelto = p + hacia * max(aire + grueso + (alza_s - alza) * 0.3 - (p - piel).dot(hacia), grueso)
                pecho = v.suave(1.445, 1.350, p.z) * v.suave(-0.01, -0.05, p.y)
                fila.append(suelto.lerp(pie + normal * sube, pecho))
            puntos.append(fila)
        for _ in range(36):
            for i in range(1, n - 1):
                puntos[i] = [(x + 2 * y + z) / 4 for x, y, z in zip(puntos[i - 1], puntos[i], puntos[i + 1])]
        for q in puntos[0]:  # Los dos lados se tocan en la nuca.
            q.x = -0.001 * s
        vs, c, uv, ind = v.rejilla(
            puntos, lambda i, j: (i / n * largo / ancho, j / (columnas - 1)), False, lambda i, j: 0)
        v.crear(f"tunica-cuello-{nombre}-{letra}", rig, vs, c, uv, [tela], ind, [v.pesos_tronco(p) for p in vs])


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
TIRAS = ((520, 0.55, 0.34), (480, 0.62, 0.38), (440, 0.70, 0.34), (520, 0.95, 0.10), (480, 1.05, 0.12),
         (420, 1.10, 0.46), (30, 1.45, 0.34), (16, 1.75, 0.42))
TOPE = 2.4  # El color de cada mechón solo puede oscurecer: la textura va así de aclarada.
FONDO, LUZ, RAIZ, SUELTO, CLARO = (0, 1, 2), (3, 4, 5), (3, 4), (6, 7), (4, 5, 5)


def textura_mechones(azar):
    """Un mechón por tira, pelo a pelo: puntas desiguales y brillo propio."""
    ancho, alto = 4096, 1024
    hueco = ancho // len(TIRAS)
    alfa, tono, bulto = (np.zeros((alto, ancho), np.float32) for _ in range(3))
    v_ = np.linspace(0, 1, alto)
    filas = np.arange(alto)
    for m, (pelos, claridad, corte) in enumerate(TIRAS):
        # Los pelos van en hebras: cada una se junta, ondula y brilla a su manera.
        hebras = [(azar.uniform(0.08, 0.92), azar.uniform(1, 4), azar.uniform(0, 6), azar.uniform(0.91, 1.10))
                  for _ in range(max(6, min(pelos // 14, 11)))]
        for k in range(pelos):
            eje, frec, fase, luz = hebras[k % len(hebras)]
            aparte = azar.normal(0, 0.055)
            u = np.clip(eje + aparte, 0.03, 0.97)
            punta = 0.015 + corte * (azar.random() ** 1.8 + 0.5 * abs(eje - 0.5))
            junta = 0.18 + 0.82 * v_ ** 0.8  # Hacia la punta cada hebra se estrecha.
            x = eje + (u - eje) * junta + 0.018 * np.sin(v_ * frec + fase) + 0.004 * np.sin(v_ * azar.uniform(6, 14) + k)
            x = 0.5 + (x - 0.5) * (0.80 + 0.20 * v_)
            j = ((m + np.clip(x, 0.02, 0.98)) * hueco).astype(int)
            # Satinado: pelos casi iguales y algún hilo claro. Con el borde de cada hebra
            # muy oscuro parecería un cordón.
            pelo = claridad * luz * azar.uniform(0.74, 1.20) * (1 - 0.12 * min(abs(aparte) / 0.11, 1) ** 2)
            if m >= 3 and azar.random() < 0.06:
                pelo *= 1.45
            franja = pelo * (0.94 + 0.12 * np.sin(v_ * 7 + fase + azar.normal(0, 0.3)))
            raiz = np.clip((1 - v_ - 0.05 * azar.random()) / 0.02, 0, 1)  # La raíz tampoco es un corte recto.
            afila = 0.02 if corte < 0.2 else 0.09
            sale = azar.uniform(0.3, 1.0)
            for d, w in ((0, 1.0), (1, 1.0), (2, 0.9), (-1, 0.9), (3, 0.45), (-2, 0.45)) if m >= 5 else ((0, 1.0), (1, 0.9), (2, 0.45), (-1, 0.45)):
                q = np.clip(j + d, m * hueco, (m + 1) * hueco - 1)
                fuerza = raiz * np.clip((v_ - punta - afila * abs(d)) / 0.05, 0, 1)  # Acaba en aguja.
                gana = fuerza * w > alfa[filas, q] - 0.05 * (azar.random() < 0.5)
                alfa[filas[gana], q[gana]] = (fuerza * w)[gana]
                tono[filas[gana], q[gana]] = franja[gana]
                bulto[filas[gana], q[gana]] = w * sale
    # El relieve, pelo a pelo: cada uno es un hilo redondo, más alto o más hundido.
    bulto = (np.roll(bulto, 1, 1) + 2 * bulto + np.roll(bulto, -1, 1)) / 4
    pende = (np.roll(bulto, -1, 1) - np.roll(bulto, 1, 1)) * 0.9
    normal = np.dstack([-pende, np.zeros_like(pende), np.ones_like(pende)])
    normal = (normal / np.linalg.norm(normal, axis=2, keepdims=True) * 0.5 + 0.5)[::2]
    for m, (_, claridad, _) in enumerate(TIRAS):  # Lo transparente, del mismo tono: si no, ribetea.
        zona = np.s_[:, m * hueco:(m + 1) * hueco]
        tono[zona][alfa[zona] == 0] = claridad * 0.92
    tono = np.clip(tono, 0.12, 3.2)[..., None]
    # Lo oscuro tira a castaño y lo claro a ceniza.
    ceniza = np.array(CENIZA) * tono * TOPE
    gris = ceniza.mean(2, keepdims=True) * np.array([1.04, 0.98, 0.97])
    return (ceniza + (gris - ceniza) * np.clip((tono - 0.9) / 2.5, 0, 0.6)).astype(np.float32), alfa, normal.astype(np.float32)


def cabellera(cuerpo, rig, ropa, centro, casco):
    """Todo el pelo visible: cientos de tiras finas con transparencia, en capas.
    Debajo solo queda un fondo opaco para que no asome la piel."""
    azar = np.random.default_rng(4)
    rgb, alfa, normal = textura_mechones(azar)
    tiras = v.material("melena", v.imagen("melena", rgb, alfa), 0.56, alfa=True)
    # El color de cada mechón va en los vértices.
    nodos, enlaces = tiras.node_tree.nodes, tiras.node_tree.links
    mezcla, propio = nodos.new("ShaderNodeMix"), nodos.new("ShaderNodeVertexColor")
    mezcla.data_type, mezcla.blend_type, propio.layer_name = "RGBA", "MULTIPLY", "mechon"
    mezcla.inputs["Factor"].default_value = 1
    foto = next(n for n in nodos if n.type == "TEX_IMAGE")
    entradas = [e for e in mezcla.inputs if e.type == "RGBA"]
    enlaces.new(foto.outputs["Color"], entradas[0])
    enlaces.new(propio.outputs["Color"], entradas[1])
    enlaces.new(next(e for e in mezcla.outputs if e.type == "RGBA"), nodos["Principled BSDF"].inputs["Base Color"])
    relieve = bpy.data.images.new("melena-relieve", normal.shape[1], normal.shape[0])
    relieve.colorspace_settings.name = "Non-Color"
    relieve.pixels.foreach_set(np.dstack([normal, np.ones(normal.shape[:2], np.float32)]).ravel())
    relieve.pack()
    n_relieve, n_mapa = nodos.new("ShaderNodeTexImage"), nodos.new("ShaderNodeNormalMap")
    n_relieve.image = relieve
    enlaces.new(n_relieve.outputs["Color"], n_mapa.inputs["Color"])
    enlaces.new(n_mapa.outputs[0], nodos["Principled BSDF"].inputs["Normal"])
    cabeza = v.arbol(cuerpo)
    vertices, caras, uvs, pesos, colores = [], [], [], [], []

    def brillo_caido(t):
        return 0.72 + 0.28 * v.suave(0, 0.22, t) + 0.10 * math.sin(9 * t)

    def brillo_peinado(t):
        """De la raíz, en sombra, a la cresta del arco, que es donde da la luz."""
        sube = 1 - t
        return 0.66 + 0.52 * v.suave(0.02, 0.24, sube) - 0.30 * v.suave(0.34, 0.75, sube)

    def aparta(puntos):
        """Saca de la ropa las filas que la atraviesan, sin quebrar el mechón."""
        falta, hacia = [0.0] * len(puntos), []
        for i, fila in enumerate(puntos):
            medio = fila[len(fila) // 2]
            radial = Vector((medio.x, medio.y - centro.y, 0)).normalized()
            hacia.append(radial)
            for p in fila:
                if p.z < 1.52:
                    choque = ropa.ray_cast(p + radial * 0.12, -radial, 0.12 + 0.05)[0]
                    if choque:
                        falta[i] = max(falta[i], 0.009 - (p - choque).dot(radial))
        falta = [max(falta[max(i - 2, 0):i + 3]) for i in range(len(falta))]
        for _ in range(3):
            falta = [(falta[max(i - 1, 0)] + 2 * f + falta[min(i + 1, len(falta) - 1)]) / 4 for i, f in enumerate(falta)]
        return [[p + d * min(f, 0.10) for p in fila] for fila, d, f in zip(puntos, hacia, falta)]

    def brillo_nacido(t):
        """Sale de debajo del peinado con su mismo tono y se oscurece al caer."""
        return 1.24 - 0.28 * v.suave(0.05, 0.40, t) + 0.06 * math.sin(9 * t)

    def tira(puntos, m, luz=1.0, brillo=brillo_caido):
        """Añade una tira; `puntos` va por filas, de la raíz a la punta."""
        filas, columnas = len(puntos), len(puntos[0])
        for _ in range(2):
            for i in range(1, filas - 1):
                puntos[i] = [(a + 2 * b + d) / 4 for a, b, d in zip(puntos[i - 1], puntos[i], puntos[i + 1])]
        puntos = aparta(puntos)
        # Sin llegar a los bordes de la textura, que se repite.
        uv = lambda i, j: ((m + 0.02 + 0.96 * j / (columnas - 1)) / len(TIRAS), 0.994 - 0.988 * i / (filas - 1))
        vs, c, u, _ = v.rejilla(puntos, uv, False, lambda i, j: 0)
        n = len(vertices)
        vertices.extend(vs)
        caras.extend([tuple(n + k for k in cara) for cara in c])
        uvs.extend(u)
        for k, p in enumerate(vs):
            a = v.suave(1.43, 1.53, p.z)
            pesos.append({"Head": a, "Spine2": 1 - a})
            # Como en la foto: su derecha, oscura y cálida; su izquierda, clara y ceniza.
            claro = v.suave(-0.07, 0.09, p.x)
            q = luz * brillo((k // columnas) / (filas - 1)) / TOPE
            colores.append([min(q * (a_ + (b_ - a_) * claro), 1) for a_, b_ in ((0.90, 1.62), (0.82, 1.64), (0.81, 1.66))] + [1])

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

    def peinado(j0, medio, tipo, alza, levanta, abre, fase, serpea, nace=0.0, cae=0.0, onda=0.006, filas_=20, barre=1.0, luz=1.0, afina=False):
        """Un mechón desde el recogido (arriba) hasta el nacimiento del pelo. `abre`
        lo aparta del centro al subir y `levanta` lo despega nada más nacer."""
        hilos = []
        for col in range(3):
            hilo = []
            for i in range(filas_):
                t = i / (filas_ - 1)  # 1 en la frente, 0 en el recogido.
                sube = 1 - t
                desvio = abre * math.sin(math.pi * min(sube, 1) ** barre) + serpea * math.sin(6 * t + fase)
                p = en_casco((alto - 1) * sube + nace * t, j0 + desvio + medio * (col - 1) * (1 - 0.45 * t if afina else 0.55 + 0.45 * t))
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
        tira([list(f) for f in zip(*hilos)], tipo, luz, brillo_caido if cae else brillo_peinado)

    elige = lambda grupo: int(grupo[azar.integers(len(grupo))])
    # Fondo tupido y en sombra, pegado al casco.
    for k in range(170):
        peinado(vuelta * k / 170, azar.uniform(1.8, 2.8), elige(RAIZ if k % 2 and not 0.37 < k / 170 < 0.63 else FONDO), 0.0012 + 0.001 * azar.random(), 0.002,
                0, azar.random() * 6, 0.3, nace=azar.uniform(0, 1.2), cae=azar.uniform(0.10, 0.30) if 0.37 < k / 170 < 0.63 else 0)
    # El flequillo se abre desde el pico con la raya a su izquierda: casi todo barre
    # hacia su derecha, tumbado, y el resto hacia el otro lado, más corto y pegado.
    print(f"CASCO {alto} filas, {vuelta} columnas")
    raya = 0.17
    for g in range(118):
        derecha, sube_raya = g % 3 < 2, 0.0  # Dos de cada tres, hacia su derecha.
        if g < 78:  # Nacen en la frente: cuanto más lejos de la raya, más tumbados.
            q = ((g // 3 * 2 + g % 3 if derecha else g // 3) + azar.uniform(0.1, 0.9)) / (52 if derecha else 26)
            q = q ** 1.25
        else:  # Nacen a lo largo de la raya, hacia atrás, y caen a cada lado.
            q, sube_raya = 0.0, azar.uniform(1, 17)
        gira = v.suave(-0.10, 0.26, q) if g < 78 else azar.uniform(0.35, 1)
        if derecha:
            a, abre = raya - q * (1 + raya), -vuelta * azar.uniform(0.120, 0.150) * gira * (1 - 0.50 * q)
            levanta, barre, serpea = azar.uniform(0.006, 0.019) * (1 - 0.65 * q), azar.uniform(0.62, 0.78), azar.uniform(0.3, 1.0)
        else:
            a, abre = raya + q * (1 - raya), vuelta * azar.uniform(0.070, 0.105) * gira * (1 - 0.45 * q)
            levanta, barre, serpea = azar.uniform(0.004, 0.012) * (1 - 0.6 * q), azar.uniform(0.75, 0.95), azar.uniform(0.5, 1.5)
        # Junto a la raya va bajo: si no, los dos lados dejan un hueco en la coronilla.
        levanta *= 0.4 if g >= 78 else 0.5 + 0.5 * v.suave(0, 0.25, q)
        j0, fase = a * vuelta * 0.27, azar.random() * 6
        # Cada mechón, con su anchura y su tono; por debajo, uno oscuro que marca el hueco.
        grande, tono = math.exp(azar.normal(0, 0.32)), math.exp(azar.normal(0, 0.27))
        for k in range(7):
            peinado(j0 + azar.normal(0, 0.55) * grande, azar.uniform(0.9, 1.7) * grande * (1.1 if k < 2 else 1), elige(LUZ if k > 1 else FONDO), 0.0016 + 0.0007 * k,
                    levanta * (1 if k > 1 else 0.7) + azar.uniform(-0.0006, 0.0008), abre * azar.uniform(0.97, 1.03), fase + azar.normal(0, 0.1), serpea * 0.6,
                    nace=sube_raya + (azar.uniform(0, 1.0) if k < 5 else azar.uniform(1, 4)), barre=barre, luz=(tono * azar.uniform(0.90, 1.12) if k > 1 else 0.72), afina=True)
        if q < 0.55:  # Pelitos sueltos, solo arriba: en la sien parecerían púas.
            peinado(j0 + azar.normal(0, 1.5), azar.uniform(0.5, 1.0), elige(SUELTO), 0.006, levanta + azar.uniform(0, 0.004),
                    abre * azar.uniform(0.85, 1.15), azar.random() * 6, azar.uniform(0.4, 1.0), nace=sube_raya + azar.uniform(0, 5), barre=barre, luz=1.15)
    # Por detrás el mechón no acaba en el casco: sigue y cae con la melena.
    for capa in range(6):
        for k in range(44):
            j0 = vuelta * (0.285 + 0.43 * (k + azar.random()) / 44)
            peinado(j0, azar.uniform(1.2, 2.4), elige(FONDO if capa < 2 else SUELTO if capa == 5 else (5,)), 0.002 + 0.0022 * capa,
                    azar.uniform(0, 0.004), azar.normal(0, 1.2), azar.random() * 6, azar.uniform(0.2, 0.8),
                    cae=azar.uniform(0.14, 0.42), onda=azar.uniform(0.008, 0.018), filas_=16, luz=math.exp(azar.normal(0, 0.17)) * (0.75 + 0.06 * capa))

    # 2. Lo suelto: baja pegado a la cabeza y luego a la espalda.
    hilos = [caida(1.40 * (2 * j / 39 - 1), 1.24, 0.011, 0, 0) for j in range(40)]
    vs, c, u, ind = v.rejilla([list(f) for f in zip(*([q[0] for q in aparta([[p] for p in hilo])] for hilo in hilos))],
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
            # Nace hundida, en punta y a distinta altura: encima de la oreja se vería el corte.
            puntos, hasta = [], azar.uniform(0.12, 0.30)
            for i, fila in enumerate(zip(*hilos)):
                sale = v.suave(0, hasta, i / (filas - 1))
                adentro = Vector((fila[1].x, fila[1].y - centro.y, 0)).normalized() * 0.012 * (1 - sale)
                puntos.append([fila[1].lerp(p, 0.1 + 0.9 * sale) - adentro for p in fila])
            tira(puntos, elige(FONDO if capa < 2 else SUELTO if capa == 5 else (5,)), math.exp(azar.normal(0, 0.13)) * (0.78 + 0.06 * capa))

    # 3. Mechones por delante de los hombros y pelos finos junto a la cara.
    def delante(x, z):
        choque = ropa.ray_cast(Vector((x, -0.6, z)), Vector((0, 1, 0)), 1)[0]
        return choque.y if choque else -0.08

    def mechon(guia, ancho, m, s, frontal, luz=1.0):
        linea, _ = v.curva(guia, 36)
        puntos = []
        for i, p in enumerate(linea):
            t = i / 35
            lateral = Vector((0.35, -0.94, 0)).lerp(Vector((1, 0, 0)), max(v.suave(0.1, 0.45, t), frontal)).normalized()
            lateral.x *= s
            normal = Vector((0, 0, 1)).cross(lateral).normalized() * s
            nace = 0.12 + 0.88 * v.suave(0, 0.24, t)  # En punta, para salir del peinado sin corte.
            puntos.append([p + lateral * ancho * nace * (1 - 0.72 * t ** 1.6) * (c / 2 - 0.5) + normal * 0.0025 * (c == 1)
                           for c in range(3)])
        tira(puntos, m, luz, brillo_nacido)

    globos = next(o for o in bpy.data.objects if "low-poly" in o.name).data.vertices
    ojo_z = (min(w.co.z for w in globos) + max(w.co.z for w in globos)) / 2
    for s in (1, -1):
        # A su izquierda la melena cae ancha por delante; a su derecha va más recogida.
        lleno = s > 0
        cuantas, atras, ancha = (80, -0.010, 0.056) if lleno else (50, 0.006, 0.036)
        por = 10  # Tiras por mechón: se mueven juntas y dejan huecos entre uno y otro.
        grupos = cuantas // por
        for g in range(grupos):
            centro_g, tono = (g % (grupos // 2) + azar.uniform(0.2, 0.8)) / (grupos // 2), math.exp(azar.normal(0, 0.09))
            fase_g, frec, vuelo = azar.uniform(0, 6.3), azar.uniform(11, 17), azar.uniform(0.005, 0.010) * (1 if lleno else 0.7)
            fin_g, abre_g = (1.12 if lleno else 1.18) + azar.uniform(-0.06, 0.12), azar.uniform(-0.2, 0.7)
            corre_g, hondo_g = atras + ancha * centro_g, azar.uniform(0.010, 0.014) + 0.007 * (g >= grupos // 2)
            # Cuelga tirante de la sien al pecho: de lado no hace codo ni se mete donde el
            # pecho retrocede.
            alturas, cuelga, y_g = (1.545, 1.48, 1.42, 1.36, 1.30, 1.24, fin_g), {}, 1.0
            en_x = lambda c_, z: (0.108 if lleno else 0.099) + c_ * 0.9 + corre_g * 1.4 * abre_g * (1.44 - z)
            frente = min(delante(en_x(corre_g, z) * s, z) for z in (1.36, 1.30)) - hondo_g
            for z in alturas:
                y_g = min(centro.y + corre_g + (frente - centro.y - corre_g) * v.suave(1.58, 1.28, z), y_g + 0.006)
                if z < 1.47:
                    y_g = min(y_g, delante(en_x(corre_g, z) * s, z) - hondo_g)
                cuelga[z] = y_g
            for k in range(por):
                q = min(max(centro_g + azar.normal(0, 0.08), 0), 1)
                corre, fin = atras + ancha * q + azar.normal(0, 0.0012), fin_g + azar.uniform(-0.03, 0.08)
                nace = azar.uniform(-0.022, 0.006)  # Asoman a distinta altura, no en línea.
                guia = [Vector((0.050 * s, centro.y + 0.006 + corre, 1.604 + nace)), Vector((0.071 * s, centro.y + 0.002 + corre, 1.580 + nace)),
                        Vector(((0.080 + 0.004 * q) * s, cuelga[1.545] + corre - corre_g, 1.545)),
                        Vector(((0.088 + (0.012 if lleno else 0.004) * q) * s, cuelga[1.48] + 0.8 * (corre - corre_g), 1.480))]
                fase = fase_g + azar.normal(0, 0.16)
                for z in [*(z for z in (1.42, 1.36, 1.30, 1.24) if z > max(fin, fin_g) + 0.02), fin_g]:
                    baja = v.suave(1.46, 1.30, z)
                    x = en_x(corre, z) + vuelo * baja * math.sin(z * frec + fase)
                    # Las tiras de un mechón van una sobre otra, sin cruzarse: la oscura, al fondo.
                    guia.append(Vector((x * s, cuelga[z] - 0.0011 * k, fin if z == fin_g else z)))
                mechon(guia, azar.uniform(0.018, 0.026) if k == 0 else azar.uniform(0.010, 0.018), 2 if k == 0 else 6 if k >= por - 2 else 5, s, 0,
                       1.05 if k == 0 else tono * azar.uniform(0.95, 1.06))
        for k in range(16):
            # De la sien hacia atrás, por encima de la oreja, hasta la melena.
            j0 = vuelta * (0.135 + 0.0062 * k + azar.normal(0, 0.003)) * s
            raiz, antes = en_casco(2.6, j0), en_casco(azar.uniform(4.5, 7.5), j0)
            fuera = (raiz - centro).normalized()
            antes -= fuera * 0.012  # Sale de debajo del peinado, sin corte.
            y, ancho = centro.y - 0.014 + 0.0034 * k, 0.090 + azar.uniform(-0.006, -0.002)
            guia = [antes, raiz - fuera * 0.001, Vector((ancho * s, (raiz.y + y) / 2 + 0.004, raiz.z - 0.022)),
                    Vector(((ancho + 0.003) * s, y, 1.530)), Vector(((ancho + 0.002) * s, y + 0.004, 1.485)),
                    Vector(((ancho + 0.006) * s, y - 0.004, 1.440))]
            mechon(guia, azar.uniform(0.012, 0.020), 5, s, 0.5, math.exp(azar.normal(0, 0.07)))

        # Una capa peinada hacia atrás sobre la oreja, que tapa donde arranca la melena.
        for k in range(72):
            q = (k + azar.random()) / 72
            giro, alto_, fase = vuelta * (0.150 + 0.110 * q + azar.normal(0, 0.003)) * s, 3.2 + 7.0 * q + azar.normal(0, 2.2), azar.uniform(0, 6)
            baja = caida((1.62 - 0.80 * q + azar.normal(0, 0.05)) * s, 1.30 + azar.uniform(-0.05, 0.06), 0.033 + 0.0012 * (k % 4), fase, 0.010)
            sale_z = en_casco(alto_, giro).z - 0.045 - 0.020 * azar.random()
            guia = []
            for i, (fila, hunde) in enumerate(((alto_ - 0.5, -0.003), (alto_ + 0.6, 0.009), (alto_ + 1.0, azar.uniform(0.013, 0.018)))):
                p = en_casco(max(fila, 1), giro * (0.90 + 0.12 * i))
                guia.append(p + (p - centro).normalized() * hunde)
            linea, _ = v.curva(guia + [p for p in baja if p.z < sale_z][::3], 28)
            ancho, puntos = azar.uniform(0.012, 0.021), []
            for i, p in enumerate(linea):
                t = i / 27
                va = (linea[min(i + 1, 27)] - linea[max(i - 1, 0)]).normalized()
                fuera = Vector((p.x, p.y - centro.y, 0)).normalized()
                lado = va.cross(fuera).normalized() * ancho * (0.05 + 0.95 * v.suave(0.02, 0.30, t)) * (1 - 0.6 * t ** 1.6)
                puntos.append([p + lado * (c / 2 - 0.5) + fuera * 0.0015 * (c == 1) for c in range(3)])
            tira(puntos, 6 if k % 9 == 0 else 5, math.exp(azar.normal(-0.02, 0.09)), brillo_nacido)

    def nacido(s, giro):
        raiz, sigue = en_casco(3.0, vuelta * giro * s), en_casco(0.6, vuelta * giro * s)
        fuera = (raiz - centro).normalized()
        return sigue, [raiz + fuera * 0.003, raiz.lerp(sigue, 0.5) + fuera * 0.009, sigue + fuera * 0.010]

    # Su derecha: un único mechón claro que arquea desde la sien, roza la oreja y se va atrás.
    for k in range(9):
        raiz, guia = nacido(-1, 0.100 + 0.004 * (k % 3))
        m, h = azar.normal(0, 0.0014), azar.normal(0, 0.002)
        for x, y, z in ((0.080, 0.012, 0.040), (0.086, 0.022, 0.012), (0.086, 0.030, -0.010), (0.090, 0.046, -0.036), (0.097, 0.060, -0.075), (0.100, 0.058, -0.120)):
            guia.append(Vector((-x + m, raiz.y + y + h, ojo_z + z)))
        mechon(guia, azar.uniform(0.006, 0.010), 5 if k % 2 else 6, -1, 0.5, 1.75)
    # Su izquierda: varios, ondulados y a distinta altura, que se funden con la melena.
    for k in range(15):
        g = k % 5
        raiz, guia = nacido(1, 0.088 + 0.014 * g + azar.normal(0, 0.002))
        riza, largo, m = 0.006 + 0.0025 * ((g * 2) % 3), 0.15 + 0.022 * ((g * 3) % 5), azar.normal(0, 0.0015)
        for t, x, y in ((0.12, 0.078, 0.004), (0.32, 0.087, 0.010), (0.54, 0.082, 0.012), (0.76, 0.093, 0.010), (1.0, 0.090, 0.002)):
            guia.append(Vector((x + riza * math.sin(7 * t + g) + m, raiz.y + y + 0.003 * g, raiz.z - largo * t)))
        mechon(guia, azar.uniform(0.006, 0.013), 5 + k % 3 if k % 2 else 5, 1, 0.6, 1.15)
    # El fondo del casco se mete por detrás, para que su borde no asome entre las tiras.
    for w in bpy.data.objects["pelo-casco"].data.vertices:
        hondo = 0.012 * v.suave(centro.y, centro.y + 0.03, w.co.y) * v.suave(centro.z + 0.06, centro.z - 0.01, w.co.z)
        hondo += 0.007 * v.suave(0.050, 0.064, abs(w.co.x)) * v.suave(centro.z + 0.065, centro.z + 0.035, w.co.z)  # Y en la sien.
        w.co -= (w.co - centro).normalized() * hondo
    objeto = v.crear("pelo-tiras", rig, vertices, caras, uvs, [tiras], [0] * len(caras), pesos)
    capa = objeto.data.color_attributes.new("mechon", "FLOAT_COLOR", "POINT")
    capa.data.foreach_set("color", np.array(colores, np.float32).ravel())
    # La luz resbala por la melena como un volumen, no tira a tira.
    malla = bpy.data.objects["pelo-tiras"].data
    normales = []

    def afuera(p):
        """Hacia fuera de la cabeza; junto a la cara, también hacia delante."""
        d = (p - Vector((0, centro.y, min(max(p.z, 1.40), centro.z)))).normalized()
        d.y -= 0.9 * v.suave(centro.y + 0.05, centro.y - 0.01, p.y) * v.suave(0.055, 0.075, abs(p.x))
        return d.normalized()

    for cara in malla.polygons:  # Todas miran hacia fuera.
        if cara.normal.dot(afuera(cara.center)) < 0:
            cara.flip()
    malla.update()
    for w in malla.vertices:
        fuera = afuera(w.co)
        n = w.normal if w.normal.dot(fuera) > 0 else -w.normal
        normales.append((fuera * 0.78 + n * 0.22).normalized())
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


SISA = 0.36  # Dónde empieza la manga, a lo largo del brazo.
FINA = os.environ.get("TELA_FINA", "1") == "1"
CORTE = 1.15  # Hasta aquí el manto se saca del cuerpo; de aquí abajo cuelga.
ABERTURA = [(0.0, 0.128), (1.0, 0.106), (1.15, 0.102), (1.30, 0.098), (1.40, 0.094), (1.50, 0.090)]


def manto(cuerpo, cuerpo_bvh, rig, falda, tela):
    """Sobreveste abierta por delante: hombros caídos, mangas muy amplias y paño hasta el suelo.

    Devuelve los vértices de su orilla abierta."""
    eje_y = -0.03
    objeto = cuerpo.copy()
    objeto.data = cuerpo.data.copy()
    objeto.name = "tunica-manto"
    bpy.context.scene.collection.objects.link(objeto)
    tronco = {g.index for g in objeto.vertex_groups
              if g.name.replace(v.H, "") in ("Hips", "Spine", "Spine1", "Spine2", "Neck", "LeftUpLeg", "RightUpLeg")}
    bm = bmesh.new()
    bm.from_mesh(objeto.data)
    pesos = bm.verts.layers.deform.verify()

    def fuera(p):
        q = Vector((abs(p.x), p.y, p.z))
        return p.z > 1.53 or (en_antebrazo(rig, q) > 1.15 if q.x > 0.25 else p.z < 0.98)

    bmesh.ops.delete(bm, geom=[f for f in bm.faces if fuera(f.calc_center_median())], context="FACES")
    bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=1, use_grid_fill=True)
    for _ in range(45):
        bmesh.ops.smooth_vert(bm, verts=[w for w in bm.verts if not w.is_boundary], factor=0.5,
                              use_axis_x=True, use_axis_y=True, use_axis_z=True)
    bm.normal_update()
    es_tronco = lambda w: sum(p for g, p in w[pesos].items() if g in tronco) > 0.5
    for w in bm.verts:
        w.co += w.normal * 0.021
    for w in bm.verts:
        pie, normal, _, _ = cuerpo_bvh.find_nearest(w.co)
        falta = 0.019 - (w.co - pie).dot(normal)
        if falta > 0:
            w.co += normal * falta
    de_brazo = {g.index for g in objeto.vertex_groups if "Arm" in g.name or "Hand" in g.name}
    brazo = lambda w: sum(p for g, p in w[pesos].items() if g in de_brazo)
    # Sin mangas: se cosen después, ya con los brazos en su postura.
    for lado in ("Left", "Right"):
        hombro, codo = v.hueso(rig, lado + "Arm"), v.hueso(rig, lado + "ForeArm")
        corte, eje = hombro.lerp(codo, SISA), (codo - hombro).normalized()
        # Solo el brazo: el mismo plano, más abajo, cortaría también el costado.
        del_brazo = lambda f: f.calc_center_median().x * eje.x > 0 and all(brazo(w) > 0.3 for w in f.verts)
        caras = [f for f in bm.faces if del_brazo(f)]
        geom = {x for f in caras for x in (f, *f.verts, *f.edges)}
        bmesh.ops.bisect_plane(bm, geom=list(geom), plane_co=corte, plane_no=eje)
        sobra = [f for f in bm.faces if del_brazo(f) and (f.calc_center_median() - corte).dot(eje) > 0]
        bmesh.ops.delete(bm, geom=sobra, context="FACES")

    # No se ciñe: por debajo del pecho cae recto desde lo más saliente.
    pecho = {}
    for w in bm.verts:
        if es_tronco(w) and 1.27 < w.co.z < 1.33:
            k = round(math.atan2(w.co.x, -(w.co.y - eje_y)) / 0.12)
            pecho[k] = max(pecho.get(k, 0), math.hypot(w.co.x, w.co.y - eje_y))
    medio = lambda k: sum(pecho.get(k + d, 0.15) for d in (-2, -1, 0, 1, 2)) / 5
    for w in bm.verts:
        if es_tronco(w) and w.co.z < 1.32:
            r, th = math.hypot(w.co.x, w.co.y - eje_y), math.atan2(w.co.x, -(w.co.y - eje_y))
            q = th / 0.12
            a = math.floor(q)
            meta = medio(a) * (1 - q + a) + medio(a + 1) * (q - a) + 0.006
            if meta > r:
                f = r + (meta - r) * v.suave(1.32, 1.24, w.co.z)
                w.co.x, w.co.y = math.sin(th) * f, eje_y - math.cos(th) * f

    bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(0, 0, CORTE), plane_no=(0, 0, 1))
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.calc_center_median().z < CORTE and
                               sum(es_tronco(w) for w in f.verts) * 2 > len(f.verts)], context="FACES")
    abre = lambda z: float(np.interp(z, *zip(*ABERTURA)))

    def abierto(p):
        return p.z > 1.474 or (p.y > 0.02 and p.z > 1.446 and abs(p.x) < 0.088) or (p.y <= 0.02 and abs(p.x) < abre(p.z))

    bmesh.ops.delete(bm, geom=[f for f in bm.faces if abierto(f.calc_center_median())], context="FACES")

    # Solo la pieza principal: el recorte deja algún retal suelto.
    quedan, piezas = set(bm.verts), []
    while quedan:
        pila, pieza = [quedan.pop()], []
        while pila:
            w = pila.pop()
            pieza.append(w)
            for e in w.link_edges:
                o = e.other_vert(w)
                if o in quedan:
                    quedan.remove(o)
                    pila.append(o)
        piezas.append(pieza)
    piezas.sort(key=len)
    bmesh.ops.delete(bm, geom=[w for pieza in piezas[:-1] for w in pieza], context="VERTS")

    # Orilla limpia: se alisa el diente de sierra que deja el recorte.
    for _ in range(60):
        nuevas = {}
        for w in bm.verts:
            if w.is_boundary and abs(w.co.x) < 0.2 and abs(w.co.z - CORTE) > 1e-4:
                vecinos = [e.other_vert(w).co for e in w.link_edges if e.is_boundary]
                if len(vecinos) == 2:
                    nuevas[w] = (w.co * 2 + vecinos[0] + vecinos[1]) / 4
        for w, p in nuevas.items():
            w.co = p
    for w in bm.verts:  # Por delante, a plomo.
        if w.is_boundary and abs(w.co.x) < 0.17 and w.co.y < -0.03 and w.co.z < 1.42:
            w.co.x += (math.copysign(abre(w.co.z), w.co.x) - w.co.x) * v.suave(1.42, 1.36, w.co.z)

    # El paño: se alarga el corte fila a fila hasta el suelo.
    marca = bm.verts.layers.int.new("cae")
    orilla = [e for e in bm.edges if e.is_boundary and all(abs(w.co.z - CORTE) < 1e-4 and es_tronco(w) for w in e.verts)]
    marca = bm.verts.layers.int["cae"]
    pesos = bm.verts.layers.deform.verify()
    filas, bajo = 40, 0.045
    radio = {}
    for i in range(1, filas + 1):
        t = i / filas
        z = CORTE + (bajo - CORTE) * t
        nuevos = bmesh.ops.extrude_edge_only(bm, edges=orilla)["geom"]
        for w in [g for g in nuevos if isinstance(g, bmesh.types.BMVert)]:
            th = math.atan2(w.co.x, -(w.co.y - eje_y))
            r = math.hypot(w.co.x, w.co.y - eje_y)
            clave = round(th, 4)
            if i == 1:
                radio[clave] = r
            k = min(radio, key=lambda q: abs(q - th))
            d = Vector((math.sin(th), -math.cos(th), 0))
            origen = Vector((0, eje_y, z)) + d * 0.7
            choque = falda.ray_cast(origen, -d, 0.7)[0]
            pano = 0.7 - (choque - origen).length if choque else 0
            onda = math.cos(9 * th + 0.6) + 0.7 * math.cos(15 * th + 1.9) + 0.4 * math.cos(5 * th + 3)
            r = max(radio[k] + (0.075 + 0.06 * v.suave(0.3, 1, -math.cos(th))) * t ** 0.9, pano + 0.018 + 0.022 * v.suave(0.80, 0.98, z), r * 0.995)
            r += 0.0012 * onda * v.suave(0, 0.5, t)
            w.co = Vector((math.sin(th) * r, eje_y - math.cos(th) * r, z))
            w[marca] = i
        orilla = [g for g in nuevos if isinstance(g, bmesh.types.BMEdge)]
    for _ in range(6):
        bmesh.ops.smooth_vert(bm, verts=[w for w in bm.verts if not w.is_boundary and es_tronco(w) and w.co.z < 1.30], factor=0.5,
                              use_axis_x=True, use_axis_y=True, use_axis_z=True)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.normal_update()
    capa = bm.loops.layers.uv.verify()
    for cara in bm.faces:
        cara.smooth = True
        cara.material_index = 0
    bm.verts.index_update()
    caen = [(w.index, w.co.copy()) for w in bm.verts if w[marca]]
    objeto.data.materials.clear()
    objeto.data.materials.append(tela)
    bm.to_mesh(objeto.data)
    bm.free()
    for m in list(objeto.modifiers):
        if m.type != "ARMATURE":
            objeto.modifiers.remove(m)
    # Lo que cuelga sigue a la cadera y un poco a las piernas.
    grupos = {n: objeto.vertex_groups.get(v.H + n) or objeto.vertex_groups.new(name=v.H + n)
              for n in ("Spine", "Hips", "LeftUpLeg", "RightUpLeg")}
    for g in objeto.vertex_groups:
        g.remove([k for k, _ in caen])
    for k, p in caen:
        baja, izq = v.suave(CORTE, 0.95, p.z), v.suave(-0.16, 0.16, p.x)
        pierna = 0.35 * v.suave(0.9, 0.3, p.z)
        for n, peso in (("Spine", 1 - baja), ("Hips", baja * (1 - pierna)), ("LeftUpLeg", baja * pierna * izq),
                        ("RightUpLeg", baja * pierna * (1 - izq))):
            if peso > 0.001:
                grupos[n].add([k], peso, "REPLACE")

    return telas.orilla(objeto.data, bajo)


def fajin(rig, debajo, tela):
    """Tela enrollada en cuatro vueltas, cada una montada sobre la de abajo y algo torcida."""
    vueltas, por_vuelta, columnas = 4, 9, 121
    cintura = []
    for k in range(vueltas):  # Cada vuelta, ceñida a lo que tiene debajo.
        ejes = []
        for j in range(columnas - 1):
            th = 2 * math.pi * j / (columnas - 1)
            d = Vector((math.sin(th), -math.cos(th), 0))
            r = [0.3 - (q - o).length for o in (Vector((0, -0.03, 1.105 - 0.0262 * k + e)) + d * 0.3 for e in (-0.01, 0.01))
                 for a in debajo for q in (a.ray_cast(o, -d, 0.25)[0],) if q]
            ejes.append(max(r, default=0.1))
        cintura.append([sum(ejes[(j + d) % len(ejes)] for d in range(-4, 5)) / 9 for j in range(len(ejes))])
    puntos, pesos = [], []
    filas = vueltas * por_vuelta
    for i in range(filas):
        k, u = i // por_vuelta, (i % por_vuelta) / (por_vuelta - 1)
        fila = []
        for j in range(columnas):
            th = 2 * math.pi * j / (columnas - 1)
            tuerce = 0.0032 * math.sin(th + 1.9 * k) + 0.0016 * math.sin(3 * th + 2.6 * k)
            z = 1.119 - 0.0262 * k - 0.0285 * u + tuerce
            r = cintura[k][j % (columnas - 1)] + 0.006 + 0.0010 * (vueltas - k) + 0.0052 * math.sin(math.pi * u) ** 0.7
            r += 0.0010 * math.sin(7 * th + 3 * k + 2 * u) * math.sin(math.pi * u)
            fila.append(Vector((math.sin(th) * r, -0.03 - math.cos(th) * r, z)))
        puntos.append(fila)
        t = i / (filas - 1)
        pesos += [{"Hips": 0.5 + 0.5 * t, "Spine": 0.5 - 0.5 * t}] * columnas
    # Vueltas lisas con dos hilos de oro y vueltas con greca, alternas (ver bordado.py).
    largo = round(2 * math.pi * 0.135 / bordado.PERIODO)
    borda = lambda i, j: ((0.75 if i // por_vuelta % 2 else 0.5) + 0.25 * (0.03 + 0.94 * (i % por_vuelta) / (por_vuelta - 1)), largo * j / (columnas - 1))
    # Entre vuelta y vuelta hay un pliegue que no se ve: su tela va a un lado, sin dibujo.
    vs, c, uv, ind = v.rejilla(puntos, borda, False, lambda i, j: 0)
    uv = [[(0.515, y) for _, y in cara] if k // (columnas - 1) % por_vuelta == por_vuelta - 1 else cara for k, cara in enumerate(uv)]
    return v.crear("faja", rig, vs, c, uv, [tela], ind, pesos)


def lazo(rig, falda, tela):
    """Nudo de la faja, con dos lazadas cortas y dos cintas que caen hasta media pierna."""
    th0, z0 = 0.36, 1.063
    d0 = Vector((math.sin(th0), -math.cos(th0), 0))
    lado = Vector((math.cos(th0), math.sin(th0), 0))
    centro = falda.ray_cast(Vector((0, -0.03, z0)) + d0 * 0.6, -d0, 0.6)[0] + d0 * 0.030

    def cinta(nombre, guia, ancho, plano, tuerce=0.0):
        linea, largo = v.curva(guia, 44)
        puntos, pesos = [], []
        for i, p in enumerate(linea):
            sigue = (linea[min(i + 1, 43)] - linea[max(i - 1, 0)]).normalized()
            # Las cintas se retuercen un poco y enseñan el canto.
            cara = (plano + plano.cross(sigue) * tuerce * math.sin(4.5 * i / 43 + 9 * ancho * tuerce + 0.6) * v.suave(0, 0.2, i / 43)).normalized()
            a = cara.cross(sigue).normalized()
            puntos.append([p + a * ancho * (j / 4 - 0.5) + plano * 0.002 * math.cos(math.pi * (j / 4 - 0.5))
                           + sigue * (0.022 * (j / 4 - 0.5) * (i / 43) ** 8 if tuerce else 0) for j in range(5)])
            baja = 0.30 * v.suave(1.0, 0.4, p.z)
            pesos += [{"Hips": 1 - baja, "LeftUpLeg": baja}] * 5
        vs, c, uv, ind = v.rejilla(puntos, lambda i, j: (0.5 + 0.25 * (0.02 + 0.96 * j / 4), i / 43 * largo / bordado.PERIODO), False, lambda i, j: 0)
        v.crear(nombre, rig, vs, c, uv, [tela], ind, pesos)

    for n, (abre, fondo, onda) in enumerate(((-0.030, 0.42, 0.017), (0.038, 0.30, -0.020))):
        guia = [centro]
        for k in range(1, 9):
            t = k / 8
            x = centro.x + abre * t ** 0.8 + onda * math.sin(5.5 * t + 0.8 * n)
            z = z0 + (fondo - z0) * t
            choque = falda.ray_cast(Vector((x, -0.9, z)), Vector((0, 1, 0)), 1)[0]
            guia.append(Vector((x, choque.y - 0.009 - 0.004 * n - 0.014 * v.suave(0.18, 0, t), z)))
        cinta(f"faja-cinta-{n}", guia, 0.034, d0, 0.55 if n else -0.45)
    for n, (s, baja) in enumerate(((-1, 0.030), (1, 0.040))):
        punta = centro + lado * 0.082 * s + Vector((0, 0, -baja))
        cinta(f"faja-lazada-{n}", [centro + d0 * 0.004, centro + lado * 0.045 * s + d0 * 0.032 + Vector((0, 0, 0.012)),
                                  punta + d0 * 0.016, centro + lado * 0.040 * s + d0 * 0.002 + Vector((0, 0, -0.030)),
                                  centro + Vector((0, 0, -0.006))], 0.030, d0)
    anillos = [[centro + d0 * (0.006 + 0.016 * math.sin(a) * math.sin(b)) + lado * 0.021 * math.cos(a)
                + Vector((0, 0, 0.022 * math.sin(a) * math.cos(b))) for b in (2 * math.pi * k / 14 for k in range(14))]
               for a in (0.02 + (math.pi - 0.04) * i / 9 for i in range(10))]
    vs, c, uv, ind = v.rejilla(anillos, lambda i, j: (0.5 + 0.25 * (0.02 + 0.96 * i / 9), 0.6 * j / 14), True, lambda i, j: 0)
    v.crear("faja-nudo", rig, vs, c, uv, [tela], ind, [{"Hips": 1}] * len(vs))


def ocultar_mangas(rig):
    """Bajo las mangas del manto solo se ven los puños blancos: lo demás asomaría por el codo."""
    for nombre in ("tunica-torso", "tunica-interior"):
        malla = bpy.data.objects[nombre].data
        bm = bmesh.new()
        bm.from_mesh(malla)
        sobra = []
        for cara in bm.faces:
            p = cara.calc_center_median()
            lado = "Left" if p.x > 0 else "Right"
            hombro, codo, muneca = (v.hueso(rig, lado + n) for n in ("Arm", "ForeArm", "Hand"))
            arriba = (p - hombro).dot(codo - hombro) / (codo - hombro).length_squared
            abajo = (p - codo).dot(muneca - codo) / (muneca - codo).length_squared
            if abs(p.x) > 0.20 and arriba > 0.62 and (nombre == "tunica-torso" or abajo < 0.74):
                sobra.append(cara)
        print(f"MANGAS {nombre}: fuera {len(sobra)} de {len(bm.faces)}")
        bmesh.ops.delete(bm, geom=sobra, context="FACES")
        bm.to_mesh(malla)
        bm.free()


def vestir(cuerpo, rig):
    azar = np.random.default_rng(5)
    topo = lisa("seda-topo", TOPO, 0.72, azar, 0.9)
    topo_claro = lisa("seda-topo-claro", TOPO_CLARO, 0.68, azar, 0.9)
    niebla = lisa("gasa-niebla", NIEBLA, 0.66, azar, 0.6)
    niebla_clara = lisa("gasa-niebla-clara", NIEBLA_CLARA, 0.62, azar, 0.6)
    lino = lisa("lino-blanco", LINO, 0.85, azar, 0.6)
    lino_claro = lisa("lino-blanco-claro", LINO_CLARO, 0.8, azar, 0.6)
    negro = v.material("zapato", None, 0.85, v.NEGRO)
    aplanar_pecho(cuerpo, v.arbol(cuerpo))
    cuerpo_bvh = v.arbol(cuerpo)
    # Debajo, una túnica blanca entera: asoma en el cuello, los puños y el bajo.
    interior = torso(cuerpo, cuerpo_bvh, rig, lino, lino_claro, "tunica-interior", 0.007, 0.034, 1.04)
    solapas(rig, cuerpo_bvh, interior, lino_claro, "interior", 0.034, 0.056, 0.0035, 1.488, tapa=-0.012)
    # De la túnica de dentro solo se ven los puños: el resto asomaría entre los cuellos.
    dentro = bpy.data.objects["tunica-interior"].data
    bm = bmesh.new()
    bm.from_mesh(dentro)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if abs(f.calc_center_median().x) < 0.28], context="FACES")
    bm.to_mesh(dentro)
    bm.free()
    entera = torso(cuerpo, cuerpo_bvh, rig, topo, topo_claro, metido=-0.012)
    pano = v.falda(cuerpo_bvh, rig, topo, topo, vuelo=0.74)
    solapas(rig, cuerpo_bvh, entera, topo_claro, "topo", -0.012, 0.038, 0.0085, 1.474)
    falda = v.arbol(pano)
    v.zapatos(cuerpo, rig, negro)
    return manto(cuerpo, cuerpo_bvh, rig, falda, niebla)


def bulto(nombres):
    """Tronco liso y cerrado que envuelve la túnica y la faja: el manto cae sobre él."""
    arboles = [v.arbol(bpy.data.objects[n]) for n in nombres]
    eje, vueltas, filas = Vector((0, -0.03, 0)), 72, 46
    radios = np.zeros((filas, vueltas))
    alturas = [0.03 + 1.21 * i / (filas - 1) for i in range(filas)]
    for i, z in enumerate(alturas):
        for j in range(vueltas):
            th = 2 * math.pi * j / vueltas
            d = Vector((math.sin(th), -math.cos(th), 0))
            lejos = 0.23 if z > 0.85 else 0.6
            origen = eje + Vector((0, 0, z)) + d * lejos
            toca = [lejos - (q - origen).length for q in (a.ray_cast(origen, -d, lejos)[0] for a in arboles) if q]
            radios[i, j] = max(toca, default=0.13)
    alto = np.max([np.roll(radios, k, 1) for k in (-1, 0, 1)], 0)
    alto = np.maximum(alto, (np.roll(alto, 1, 1) + np.roll(alto, -1, 1)) / 2)
    alto[1:-1] = np.maximum(alto[1:-1], (alto[2:] + alto[:-2]) / 2) + 0.003
    puntos = [[eje + Vector((math.sin(2 * math.pi * j / vueltas) * r, -math.cos(2 * math.pi * j / vueltas) * r, z))
               for j, r in enumerate(fila)] for z, fila in zip(alturas, alto)]
    vs, caras, _, _ = v.rejilla(puntos, lambda i, j: (0, 0), True, lambda i, j: 0)
    malla = bpy.data.meshes.new("bulto")
    malla.from_pydata([tuple(p) for p in vs], [], caras)
    objeto = bpy.data.objects.new("bulto", malla)
    bpy.context.scene.collection.objects.link(objeto)
    return objeto


def mangas(rig, orilla):
    """Las mangas del manto, cosidas fila a fila con los brazos ya en su postura:
    ceñidas por arriba al brazo y con un saco que cuelga más y más hacia el puño.

    Devuelve cuánto se sujeta cada vértice del manto al simular la tela y en qué cara
    del saco está."""
    manto = bpy.data.objects["tunica-manto"]
    giros = telas.huesos(rig)
    en_postura = telas.matrices(manto, rig)
    grupos = {n: (manto.vertex_groups.get(v.H + n) or manto.vertex_groups.new(name=v.H + n)).index
              for lado in ("Left", "Right") for n in (lado + "Arm", lado + "ForeArm")}
    filo = set(orilla)
    bm = bmesh.new()
    bm.from_mesh(manto.data)
    bm.verts.ensure_lookup_table()
    pesos = bm.verts.layers.deform.verify()
    sujeto, saco = [], []
    for w in bm.verts:
        tronco = v.suave(1.12, 1.36, w.co.z)
        if w.index in filo:  # Los bordes de delante cuelgan rectos, sin enrollarse.
            tronco = max(tronco, 0.6 + 0.4 * v.suave(0.85, 1.0, w.co.z))
        sujeto.append(tronco)
        saco.append((0, Vector()))
    filas = 36
    for lado, s in (("Left", 1), ("Right", -1)):
        h0, c0 = v.hueso(rig, lado + "Arm"), v.hueso(rig, lado + "ForeArm")
        corte, eje0 = h0.lerp(c0, SISA), (c0 - h0).normalized()
        aristas = [e for e in bm.edges if e.is_boundary
                   and all(w.co.x * s > 0.1 and abs((w.co - corte).dot(eje0)) < 2e-4 for w in e.verts)]
        # El aro de la sisa, en orden.
        une = {}
        for e in aristas:
            a, b = e.verts
            une.setdefault(a, []).append(b)
            une.setdefault(b, []).append(a)
        primero = max(une, key=lambda w: (en_postura[w.index] @ w.co).z)
        aro, antes = [primero], None
        while True:
            sigue = [w for w in une[aro[-1]] if w is not antes]
            antes = aro[-1]
            if not sigue or sigue[0] is primero:
                break
            aro.append(sigue[0])
        inicio = [en_postura[w.index] @ w.co for w in aro]
        hombro, codo, muneca = (rig.pose.bones[v.H + lado + n].head.copy() for n in ("Arm", "ForeArm", "Hand"))
        arranque = sum(inicio, Vector()) / len(inicio)
        fin = muneca + (muneca - codo).normalized() * 0.012
        eje_manga, _ = v.curva([arranque, arranque.lerp(codo, 0.55), codo + (codo - (arranque + fin) / 2).normalized() * 0.006,
                                codo.lerp(fin, 0.5), fin], filas + 1)
        # Vuelta del aro medida desde arriba: 0 arriba, 1 abajo, con signo según el lado.
        tangente = (eje_manga[1] - eje_manga[0]).normalized()
        largos = [0.0]
        for a, b in zip(inicio, inicio[1:] + inicio[:1]):
            largos.append(largos[-1] + (b - a).length)
        vuelta = [2 * q / largos[-1] for q in largos[:-1]]
        vuelta = [q if q <= 1 else q - 2 for q in vuelta]
        lateral = None
        previa = aro
        for i in range(1, filas + 1):
            u = i / filas
            centro = eje_manga[i]
            t = (eje_manga[min(i + 1, filas)] - eje_manga[i - 1]).normalized()
            abajo = Vector((0, 0.35, -1))
            abajo = (abajo - t * abajo.dot(t)).normalized()
            lat = t.cross(abajo).normalized()
            if lateral is None:  # Que el aro no se cruce consigo mismo.
                k = min(range(len(aro)), key=lambda k: abs(vuelta[k] - 0.5))
                signo = 1 if (inicio[k] - arranque).dot(lat) > 0 else -1
            lateral = lat * signo
            alto = 0.072 - 0.010 * v.suave(0.1, 1, u)
            ancho = 0.072 - 0.008 * v.suave(0.1, 1, u)
            cae = (0.075 + 0.31 * v.suave(-0.05, 1.05, u) ** 1.25) * (1 - 0.16 * v.suave(0.80, 1, u))
            f = 0.5 + (0.24 - 0.5) * v.suave(0, 0.8, u)
            nuevos = []
            for k, giro in enumerate(vuelta):
                a, lado_s = abs(giro), 1 if giro >= 0 else -1
                if a < f:
                    x, y = ancho * math.sin(a / f * math.pi / 2), -alto * math.cos(a / f * math.pi / 2)
                else:
                    m = (a - f) / (1 - f)
                    x, y = ancho * (0.72 * (1 - m ** 1.4) + 0.28 * math.sqrt(max(1 - m ** 6, 0))), cae * m
                hondo = max(y, 0)
                p = centro + lateral * x * lado_s + abajo * y + Vector((0, 0, -0.30 * hondo * v.suave(0.2, 0.7, u) * (1 - 0.6 * v.suave(0.70, 1, u))))
                p = (inicio[k] + centro - arranque).lerp(p, v.suave(0, 0.28, u))
                # Conversión a la postura de modelado, con pesos sencillos: brazo y antebrazo.
                ante = v.suave(0.30, 0.62, u)
                w = bm.verts.new((giros[v.H + lado + "Arm"] * (1 - ante) + giros[v.H + lado + "ForeArm"] * ante).inverted() @ p)
                if ante < 0.999:
                    w[pesos][grupos[lado + "Arm"]] = 1 - ante
                if ante > 0.001:
                    w[pesos][grupos[lado + "ForeArm"]] = ante
                sujeto.append(v.suave(0.85 * f, 0.40 * f, a))
                dentro = v.suave(0.10, 0.28, u) * v.suave(0.6 * f, 1.1 * f, a) * v.suave(1.0, 0.985, a)
                saco.append((lado_s * dentro, lateral.copy()))
                nuevos.append(w)
            n = len(aro)
            for k in range(n):
                bm.faces.new((previa[k], previa[(k + 1) % n], nuevos[(k + 1) % n], nuevos[k])).smooth = True
            previa = nuevos
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.to_mesh(manto.data)
    bm.free()
    manto.data.update()
    return sujeto, saco


def arrugar(rig, entero, orilla):
    """La tela cae de verdad: primero la túnica y encima el manto."""
    o = bpy.data.objects
    falda = o["tunica-falda"]
    lino = bpy.data.materials["lino-blanco-claro"]
    manto = o["tunica-manto"]
    sujeto, saco = mangas(rig, orilla)
    if FINA:  # Cuatro veces más tela: las arrugas salen solas al caer.
        grupo = manto.vertex_groups.new(name="sujeto")
        caras_saco = [manto.vertex_groups.new(name=n) for n in ("saco-a", "saco-b")]
        hacia = kdtree.KDTree(len(saco))
        for i, (w, (_, d)) in enumerate(zip(manto.data.vertices, saco)):
            if d.length:
                hacia.insert(w.co, i)
        hacia.balance()
        lados = [d for _, d in saco]
        for i, q in enumerate(sujeto):
            grupo.add([i], q, "REPLACE")
            if saco[i][0]:
                caras_saco[saco[i][0] < 0].add([i], abs(saco[i][0]), "REPLACE")
        bm = bmesh.new()
        bm.from_mesh(manto.data)
        bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=1, use_grid_fill=True)
        bm.to_mesh(manto.data)
        bm.free()
        sujeto = [sum(g.weight for g in w.groups if g.group == grupo.index) for w in manto.data.vertices]
        pesa = lambda w, g_: sum(g.weight for g in w.groups if g.group == g_.index)
        saco = [(pesa(w, caras_saco[0]) - pesa(w, caras_saco[1]), lados[hacia.find(w.co)[1]]) for w in manto.data.vertices]
        for g in (*caras_saco[::-1], grupo):
            manto.vertex_groups.remove(g)
        orilla = telas.orilla(manto.data, 0.045)
    for n in ("tunica-manto", "tunica-torso"):
        telas.preparar(o[n])
    telas.por_rejilla(falda, 150)
    telas.marcar_reposo(falda)
    telas.simular(falda, rig, [entero], lambda p, i, q: v.suave(0.98, 1.05, p.z), pasos=35, holgura=0.02)
    for w in falda.data.vertices:
        w.co.z = max(w.co.z, 0.050)
    # El bajo blanco es la misma caída, por dentro y un poco más larga.
    filas = [[falda.data.vertices[i * 150 + j].co.copy() for j in range(150)] for i in (38, 39)]
    dentro = lambda p, f, baja: Vector((p.x * f, -0.03 + (p.y + 0.03) * f, p.z - baja))
    filas = [[dentro(p, 0.925, 0) for p in filas[0]], [dentro(p, 0.940, 0.010) for p in filas[1]],
             [dentro(p, 0.955, 0.026) for p in filas[1]]]
    vs, caras, uvs, ind = v.rejilla(filas, lambda i, j: (j, i), False, lambda i, j: 0)
    bajo = v.crear("tunica-bajo", rig, vs, caras, uvs, [lino], ind, [
        {"Hips": 0.65, "LeftUpLeg": 0.35 * v.suave(-0.16, 0.16, p.x), "RightUpLeg": 0.35 * v.suave(0.16, -0.16, p.x)} for p in vs])
    telas.por_rejilla(bajo, 150)
    superficie, seda = v.arbol(falda), bordado.material()
    faja = fajin(rig, (superficie, v.arbol(o["tunica-torso"])), seda)
    lazo(rig, superficie, seda)
    solido = bulto(("tunica-falda", "faja", "tunica-torso"))
    antes = [w.co.copy() for w in manto.data.vertices]
    telas.simular(o["tunica-manto"], rig, [solido, o["tunica-torso"]], lambda p, i, q: sujeto[i],
                  pasos=50, holgura=0.035, rigidez=0.35, debajo=[o["tunica-torso"]])
    ocultar_mangas(rig)  # Ya han hecho su papel: el manto se ha apoyado en ellas.
    # Solo la del brazo doblado: la otra cuelga abierta.
    telas.separar_mangas(o["tunica-manto"], rig, [q if w.co.x < 0 else (0, q[1]) for w, q in zip(manto.data.vertices, saco)])
    telas.estirar_esquinas(manto, antes, orilla, superficie)
    telas.alisar_bocas(manto, saco)
    telas.fruncir(o["tunica-manto"], rig)
    banda = telas.ribete(o["tunica-manto"], rig, orilla, lino, "tunica-ribete")
    telas.bordar_tira(banda, 7, seda)
    piezas = [(o["tunica-manto"], telas.MANTO, NIEBLA), (o["tunica-torso"], telas.TUNICA, TOPO),
              (falda, telas.FALDA, TOPO), (bajo, telas.BLANCO, LINO_CLARO)]
    for letra in "LR":
        for n, color in (("topo", TOPO_CLARO), ("interior", LINO_CLARO)):
            cuello = o[f"tunica-cuello-{n}-{letra}"]
            telas.por_rejilla(cuello, 7)
            piezas.append((cuello, telas.BANDA, color))
    for x in (solido, entero):
        bpy.data.objects.remove(x, do_unlink=True)
    telas.meter_bajo(o["tunica-manto"], banda)
    cuerpo = next(x for x in o if x.type == "MESH" and x.name.endswith(".body"))
    telas.podar([o["tunica-torso"], o["tunica-interior"], falda, bajo],  # El manto se ve casi entero: recortarlo solo abría rotos en la manga.
                [p for p, _, _ in piezas] + [banda, faja, cuerpo])
    telas.modelar(falda, telas.FALDA, rig, fuerza=1.5)
    telas.modelar(o["tunica-torso"], telas.TUNICA, rig, fuerza=1.6)
    telas.pintar(piezas, rig)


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
    orilla = vestir(cuerpo, rig)
    entero = cuerpo.copy()  # Para que la tela choque con el cuerpo completo.
    entero.data = cuerpo.data.copy()
    bpy.context.scene.collection.objects.link(entero)
    recortar_cuerpo(cuerpo, rig)
    # Un antebrazo recogido ante la faja, luciendo la manga, y el otro suelto.
    # Hombros caídos, como en el dibujo: sin esto quedan rectos, de percha.
    caidos = {}
    for lado, s in (("Left", 1), ("Right", -1)):
        caidos[lado + "Shoulder"] = q = animacion.girar(rig, lado + "Shoulder", (animacion.Y, 13 * s))
        rig.pose.bones[v.H + lado + "Shoulder"].rotation_mode = "QUATERNION"
        rig.pose.bones[v.H + lado + "Shoulder"].rotation_quaternion = q
    bpy.context.view_layer.update()
    postura = caidos | animacion.recoger_manos(rig, {
        "Left": ((0.245, -0.07, 0.880), animacion.Y, Vector((0.05, -0.22, -1))),
        "Right": ((-0.085, -0.225, 1.095), -animacion.Z, Vector((0.95, -0.12, -0.22))),
    }, cierre=-1.5)
    acciones = {"Reposo": animacion.accion(rig, "Reposo", 5.0, animacion.quieta(rig), postura)}
    rig.animation_data.action = acciones["Reposo"]
    bpy.context.scene.frame_set(0)
    arrugar(rig, entero, orilla)
    for o in [o for o in bpy.data.objects if o.type == "MESH" and o.name.startswith("tunica")]:
        telas.orientar(o, rig)
    # El pelo se apoya en la ropa con los hombros ya caídos, bordados incluidos.
    junta = bmesh.new()
    for o in [o for o in bpy.data.objects if o.name in ("tunica-ropa", "tunica-ribete")]:
        puesta = telas.copia_en_postura(o, "puesta")
        junta.from_mesh(puesta.data)
        bpy.data.objects.remove(puesta, do_unlink=True)
    ropa = v.BVHTree.FromBMesh(junta)
    junta.free()
    rig.data.pose_position = "REST"  # La cara se mide y se pinta de frente, sin inclinar.
    bpy.context.view_layer.update()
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
    medidas = rostro.Medidas(cuerpo)
    barba.crecer(cuerpo, rig, medidas)
    rostro.hornear(cuerpo, medidas, TONO, casco[0], (centro, MONO), np.array(CENIZA) * 0.5)
    cabellera(cuerpo, rig, ropa, centro, casco)
    rig.data.pose_position = "POSE"
    bpy.context.view_layer.update()
    # La boca está cerrada: los dientes solo asomarían por las comisuras.
    bpy.data.objects.remove(next(o for o in bpy.data.objects if "teeth" in o.name), do_unlink=True)
    for o in bpy.data.objects:  # Al unirlas, las piezas sin color propio quedarían en negro.
        if o.type == "MESH" and "mechon" not in o.data.color_attributes and o != cuerpo:
            capa = o.data.color_attributes.new("mechon", "FLOAT_COLOR", "POINT")
            capa.data.foreach_set("color", np.ones(len(o.data.vertices) * 4, np.float32))
    base.juntar("vestuario", ("tunica", "faja", "zapato", "pelo", "horquilla"))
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
