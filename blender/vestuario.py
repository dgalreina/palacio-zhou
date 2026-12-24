"""Ropa y pelo de la protagonista, modelados a partir de su cuerpo.

Convenio: metros, Z arriba, mira hacia -Y y su izquierda es +X.
"""
import math

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

H = "mixamorig:"

# Colores (lineales) de la ropa.
ROJO = (0.105, 0.010, 0.011)
ROJO_DIBUJO = (0.150, 0.019, 0.015)
NEGRO = (0.013, 0.011, 0.012)
OCRE = (0.30, 0.17, 0.055)
LINO = (0.66, 0.60, 0.49)


def suave(a, b, x):
    t = min(max((x - a) / (b - a), 0.0), 1.0)
    return t * t * (3 - 2 * t)


# --- Texturas y materiales --------------------------------------------------


def imagen(nombre, rgb, alfa=None):
    """Crea una imagen sRGB a partir de colores lineales (alto, ancho, 3)."""
    alto, ancho, _ = rgb.shape
    srgb = np.where(rgb <= 0.0031308, rgb * 12.92, 1.055 * np.clip(rgb, 0, 1) ** (1 / 2.4) - 0.055)
    pixeles = np.ones((alto, ancho, 4), np.float32)
    pixeles[..., :3] = srgb
    if alfa is not None:
        pixeles[..., 3] = alfa
    img = bpy.data.images.new(nombre, ancho, alto, alpha=alfa is not None)
    img.pixels.foreach_set(pixeles.ravel())
    img.pack()
    return img


def rombos(n, repeticiones, grosor):
    """Dibujo de rombos concéntricos, frecuente en las sedas de la época."""
    y, x = np.mgrid[0:n, 0:n] / n * repeticiones
    d = np.abs((x % 1) - 0.5) + np.abs((y % 1) - 0.5)
    trazo = lambda r: np.clip(1.5 - np.abs(d - r) / grosor, 0, 1)
    return np.maximum.reduce([trazo(0.44), trazo(0.29) * 0.8, np.clip((0.10 - d) / 0.03, 0, 1)])


def trama(n, azar):
    fila = azar.normal(1, 0.05, (n, 1)) * azar.normal(1, 0.05, (1, n))
    return (fila * azar.normal(1, 0.04, (n, n)))[..., None]


def tela(nombre, fondo, dibujo, repeticiones, grosor, rugosidad, azar):
    n = 512
    mezcla = rombos(n, repeticiones, grosor)[..., None]
    rgb = (np.array(fondo) * (1 - mezcla) + np.array(dibujo) * mezcla) * trama(n, azar)
    return material(nombre, imagen(nombre, rgb), rugosidad)


def material(nombre, img=None, rugosidad=0.8, color=None, metal=0.0, alfa=False):
    mat = bpy.data.materials.new(nombre)
    mat.use_nodes = True
    mat.use_backface_culling = False
    nodos, enlaces = mat.node_tree.nodes, mat.node_tree.links
    bsdf = nodos["Principled BSDF"]
    bsdf.inputs["Roughness"].default_value = rugosidad
    bsdf.inputs["Metallic"].default_value = metal
    if color:
        bsdf.inputs["Base Color"].default_value = (*color, 1)
    if img:
        tex = nodos.new("ShaderNodeTexImage")
        tex.image = img
        enlaces.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
        if alfa:
            enlaces.new(tex.outputs["Alpha"], bsdf.inputs["Alpha"])
    return mat


# --- Mallas -----------------------------------------------------------------


def crear(nombre, rig, vertices, caras, uvs, materiales, indices, pesos):
    """`uvs` va por cara y esquina; `pesos` es un dict {hueso: peso} por vértice."""
    malla = bpy.data.meshes.new(nombre)
    malla.from_pydata([tuple(v) for v in vertices], [], caras)
    capa = malla.uv_layers.new(name="UVMap")
    for poli, uv, indice in zip(malla.polygons, uvs, indices):
        poli.material_index = indice
        poli.use_smooth = True
        for bucle, coord in zip(poli.loop_indices, uv):
            capa.data[bucle].uv = coord
    for mat in materiales:
        malla.materials.append(mat)
    objeto = bpy.data.objects.new(nombre, malla)
    bpy.context.scene.collection.objects.link(objeto)
    grupos = {}
    for i, reparto in enumerate(pesos):
        total = sum(reparto.values())
        for hueso, peso in reparto.items():
            if peso <= 0.001:
                continue
            if hueso not in grupos:
                grupos[hueso] = objeto.vertex_groups.new(name=H + hueso)
            grupos[hueso].add([i], peso / total, "REPLACE")
    unir(objeto, rig)
    return objeto


def unir(objeto, rig):
    objeto.parent = rig
    if not any(m.type == "ARMATURE" for m in objeto.modifiers):
        objeto.modifiers.new("Armature", "ARMATURE").object = rig


def rejilla(puntos, uv, cerrada, material_de):
    """Caras de una malla de filas×columnas; `uv(i, j)` admite j = columnas."""
    filas, columnas = len(puntos), len(puntos[0])
    vertices = [p for fila in puntos for p in fila]
    caras, uvs, indices = [], [], []
    for i in range(filas - 1):
        for j in range(columnas if cerrada else columnas - 1):
            k = (j + 1) % columnas
            caras.append((i * columnas + j, i * columnas + k, (i + 1) * columnas + k, (i + 1) * columnas + j))
            uvs.append((uv(i, j), uv(i, j + 1), uv(i + 1, j + 1), uv(i + 1, j)))
            indices.append(material_de(i, j))
    return vertices, caras, uvs, indices


def arbol(objeto):
    bm = bmesh.new()
    bm.from_mesh(objeto.data)
    resultado = BVHTree.FromBMesh(bm)
    bm.free()
    return resultado


def hueso(rig, nombre, cola=False):
    b = rig.data.bones[H + nombre]
    return (b.tail_local if cola else b.head_local).copy()


def curva(puntos, n):
    """Catmull-Rom por los puntos dados, remuestreada en n pasos iguales."""
    p = [2 * puntos[0] - puntos[1], *puntos, 2 * puntos[-1] - puntos[-2]]
    fina = []
    for i in range(1, len(p) - 2):
        for k in range(40):
            t = k / 40
            a, b, c, d = p[i - 1 : i + 3]
            fina.append(
                0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t**2 + (3 * b - a - 3 * c + d) * t**3)
            )
    fina.append(p[-2])
    largos = [0.0]
    for a, b in zip(fina, fina[1:]):
        largos.append(largos[-1] + (b - a).length)
    salida, k = [], 0
    for i in range(n):
        meta = largos[-1] * i / (n - 1)
        while k < len(fina) - 2 and largos[k + 1] < meta:
            k += 1
        tramo = largos[k + 1] - largos[k]
        salida.append(fina[k].lerp(fina[k + 1], (meta - largos[k]) / tramo if tramo else 0))
    return salida, largos[-1]


# --- Ropa -------------------------------------------------------------------

CUELLO = [(0.0, 1.325), (0.025, 1.352), (0.05, 1.392), (0.066, 1.44)]


def alto_escote(x):
    """Altura del borde del escote a una distancia x del centro."""
    for (x0, z0), (x1, z1) in zip(CUELLO, CUELLO[1:]):
        if x <= x1:
            return z0 + (z1 - z0) * (x - x0) / (x1 - x0)
    return 9.0


def torso(cuerpo, rig, tela_roja):
    objeto = cuerpo.copy()
    objeto.data = cuerpo.data.copy()
    objeto.name = "tunica-torso"
    bpy.context.scene.collection.objects.link(objeto)
    hombro, codo = hueso(rig, "LeftArm"), hueso(rig, "LeftForeArm")
    eje = codo - hombro
    bm = bmesh.new()
    bm.from_mesh(objeto.data)

    def sobra(p):
        q = Vector((abs(p.x), p.y, p.z))
        if p.z < 0.98 or p.z > 1.47:
            return True
        if (q - hombro).dot(eje) / eje.length_squared > 0.5:
            return True
        if q.x < 0.07 and p.z > (alto_escote(q.x) if p.y < -0.03 else 1.445):
            return True
        return q.x > 0.2 and p.z < 1.12

    bmesh.ops.delete(bm, geom=[f for f in bm.faces if sobra(f.calc_center_median())], context="FACES")
    for _ in range(14):
        bmesh.ops.smooth_vert(bm, verts=[v for v in bm.verts if not v.is_boundary], factor=0.5,
                              use_axis_x=True, use_axis_y=True, use_axis_z=True)
    bm.normal_update()
    for v in bm.verts:
        v.co += v.normal * 0.013
    capa = bm.loops.layers.uv.verify()
    for cara in bm.faces:
        cara.smooth = True
        cara.material_index = 0
        centro = cara.calc_center_median()
        for bucle in cara.loops:
            p = bucle.vert.co
            ancho = p.y if abs(cara.normal.x) > 0.75 else p.x
            bucle[capa].uv = (ancho / 0.12, p.z / 0.12)
    bm.to_mesh(objeto.data)
    bm.free()
    objeto.data.materials.clear()
    objeto.data.materials.append(tela_roja)
    for m in list(objeto.modifiers):
        if m.type != "ARMATURE":
            objeto.modifiers.remove(m)
    return objeto


def manga(rig, lado, tela_roja, borde, grosor=1.0, vuelo=0.17, alcance=0.125):
    s = 1 if lado == "Left" else -1
    hombro, codo, muneca = (hueso(rig, lado + n) for n in ("Arm", "ForeArm", "Hand"))
    menique, indice = hueso(rig, lado + "HandPinky1"), hueso(rig, lado + "HandIndex1")
    # Cubre las manos, como pedía el decoro en la corte.
    fin = muneca + (muneca - codo).normalized() * alcance
    inicio = hombro.lerp(codo, 0.12)
    filas, columnas = 44, 40
    centros, largo = curva([inicio, hombro.lerp(codo, 0.6), codo, codo.lerp(muneca, 0.6), fin], filas)
    corte = (codo - inicio).length / largo
    puntos, pesos = [], []
    for i, centro in enumerate(centros):
        t = i / (filas - 1)
        tangente = (centros[min(i + 1, filas - 1)] - centros[max(i - 1, 0)]).normalized()
        abajo = Vector((0, 0, -1)).lerp((menique - indice).normalized(), 0.55 * suave(0.4, 1, t))
        abajo = (abajo - tangente * abajo.dot(tangente)).normalized()
        lateral = tangente.cross(abajo) * s
        arriba = 0.064 - 0.014 * suave(0, 0.6, t)
        caida = 0.07 + 0.04 * suave(0.1, 0.55, t) + vuelo * suave(0.35, 1, t)
        medio = 0.068 - 0.012 * suave(0, 0.5, t)
        # Nace dentro del hombro y sale poco a poco, como una costura.
        ajuste = grosor * (0.55 + 0.45 * suave(0, 0.2, t))
        arriba, caida, medio = arriba * ajuste, caida * ajuste, medio * ajuste
        fila = []
        for j in range(columnas):
            a = 2 * math.pi * j / columnas
            c, sn = math.cos(a), math.sin(a)
            hondo = caida * c if c > 0 else arriba * c
            # Los pliegues crecen hacia la parte que cuelga.
            pliegue = 0.010 * suave(0.05, 1, c) * suave(0.2, 0.9, t) * math.sin(9 * t + 5 * c + s)
            ancho = medio * sn * (1 - 0.45 * max(c, 0) ** 2)
            fila.append(centro + abajo * hondo + lateral * (ancho + pliegue))
        puntos.append(fila)
        antebrazo = suave(corte - 0.13, corte + 0.13, t)
        clavicula = 0.35 * (1 - suave(0, 0.2, t))
        reparto = {lado + "Arm": (1 - antebrazo) * (1 - clavicula), lado + "Shoulder": clavicula,
                   lado + "ForeArm": antebrazo}
        pesos += [reparto] * columnas
    v, c, uv, ind = rejilla(
        puntos, lambda i, j: (j / columnas * 4, i / filas * largo / 0.12), True,
        lambda i, j: 1 if i >= filas - 5 else 0)
    return crear(f"tunica-manga-{lado}", rig, v, c, uv, [tela_roja, borde], ind, pesos)


CINTURA, BAJO = 1.085, 0.018


def falda(cuerpo_bvh, rig, tela_roja, borde, fondo=BAJO, vuelo=1.0):
    """Paño envolvente: cruza por delante y termina en su costado derecho."""
    filas, columnas = 40, 150
    vuelta = 2 * math.pi + 0.75
    eje_y = -0.03

    def radio_cuerpo(th, z):
        d = Vector((math.sin(th), -math.cos(th), 0))
        origen = Vector((0, eje_y, z)) + d * 0.24
        choque = cuerpo_bvh.ray_cast(origen, -d, 0.24)[0]
        return 0.24 - (choque - origen).length if choque else 0.1

    columnas_r = []
    alturas = [CINTURA + (0.80 - CINTURA) * k / 9 for k in range(10)]
    for j in range(columnas):
        th = 2 * math.pi + 0.1 - vuelta * j / (columnas - 1)
        maximo, perfil = 0, []
        for z in alturas:
            maximo = max(maximo, radio_cuerpo(th, z))
            perfil.append(maximo)
        columnas_r.append((th, perfil))
    # Se alisa alrededor para que la tela no copie la forma de las piernas.
    lisos = []
    for j in range(columnas):
        vecinos = [columnas_r[min(max(j + d, 0), columnas - 1)][1] for d in range(-7, 8)]
        lisos.append([sum(v[k] for v in vecinos) / len(vecinos) for k in range(10)])

    puntos, pesos = [], []
    for i in range(filas):
        t = i / (filas - 1)
        z = CINTURA + (fondo - CINTURA) * t
        fila = []
        for j in range(columnas):
            th = columnas_r[j][0]
            k = min(max((CINTURA - z) / (CINTURA - 0.80) * 9, 0), 9)
            a = int(min(k, 8))
            cadera = lisos[j][a] + (lisos[j][a + 1] - lisos[j][a]) * (k - a)
            detras = suave(0.2, 1, -math.cos(th))
            hx, hy = 0.335 * vuelo, (0.285 + 0.075 * detras) * vuelo
            bajo = hx * hy / math.hypot(hy * math.sin(th), hx * math.cos(th))
            abre = suave(0.18, 1.15, t) ** 1.0
            r = cadera + 0.014 + (bajo - cadera) * abre
            onda = (math.cos(11 * th + 0.8) + 0.6 * math.cos(17 * th + 2.1) + 0.5 * math.cos(6 * th + 4)) / 2.1
            r += 0.034 * onda * suave(0.12, 1, t) * (0.55 + 0.45 * detras)
            r += 0.014 * j / (columnas - 1)
            fila.append(Vector((math.sin(th) * r, eje_y - math.cos(th) * r, z)))
            izquierda = suave(-0.16, 0.16, fila[-1].x)
            pierna = 0.5 * suave(0.12, 0.75, t)
            rodilla = suave(0.45, 0.75, t)
            pesos.append({
                "Hips": 1 - pierna,
                "LeftUpLeg": pierna * izquierda * (1 - rodilla),
                "LeftLeg": pierna * izquierda * rodilla,
                "RightUpLeg": pierna * (1 - izquierda) * (1 - rodilla),
                "RightLeg": pierna * (1 - izquierda) * rodilla,
            })
        puntos.append(fila)
    largo = CINTURA - fondo
    v, c, uv, ind = rejilla(
        puntos, lambda i, j: (j / columnas * 16, i / filas * largo / 0.12), False,
        lambda i, j: 1 if i >= filas - 4 or j >= columnas - 5 else 0)
    return crear("tunica-falda", rig, v, c, uv, [tela_roja, borde], ind, pesos)




def cinta(nombre, rig, superficie, guia, ancho, alza, mat, pesos_de, n=60, columnas=6, tile=None):
    """Tira de tela apoyada en `superficie`, a lo largo de la curva `guia`."""
    centros, largo = curva(guia, n)
    apoyados = []
    for p in centros:
        q, normal, _, _ = superficie.find_nearest(p)
        apoyados.append((q, normal))
    puntos = []
    for i, (q, _) in enumerate(apoyados):
        cerca = [apoyados[min(max(i + d, 0), n - 1)][1] for d in range(-4, 5)]
        normal = sum(cerca, Vector()).normalized()
        tangente = (apoyados[min(i + 2, n - 1)][0] - apoyados[max(i - 2, 0)][0]).normalized()
        cruz = tangente.cross(normal).normalized()
        fila = []
        for j in range(columnas):
            u = j / (columnas - 1) - 0.5
            p = q + cruz * u * ancho
            pie, n2, _, _ = superficie.find_nearest(p)
            altura = alza - 0.003 * (2 * u) ** 4
            # Fuera del borde de la tela no hay donde apoyar: sigue recta.
            fila.append(pie + n2 * altura if (pie - p).length < 0.012 else p + normal * altura)
        puntos.append(fila)
    for _ in range(3):
        for i in range(1, n - 1):
            for j in range(columnas):
                puntos[i][j] = (puntos[i - 1][j] + 2 * puntos[i][j] + puntos[i + 1][j]) / 4
    tile = tile or ancho
    v, c, uv, ind = rejilla(
        puntos, lambda i, j: (i / n * largo / tile, j / (columnas - 1)), False, lambda i, j: 0)
    return crear(nombre, rig, v, c, uv, [mat], ind, [pesos_de(p) for p in v])


def pesos_tronco(p):
    a = suave(1.06, 1.14, p.z)
    b = suave(1.18, 1.30, p.z)
    c = suave(1.41, 1.47, p.z)
    return {"Spine": 1 - a, "Spine1": a * (1 - b), "Spine2": b * (1 - c), "Neck": b * c}


def cuello(rig, superficie, borde, lino):
    piezas = []

    def guia(s, dentro):
        d = dentro
        puntos = [Vector(p) for p in (
            (0, 0.045 - d, 1.452 + d * 0.5), (0.05 * s, 0.022 - d * 0.5, 1.452 + d * 0.4),
            ((0.071 - d) * s, -0.02, 1.436 + d * 0.3), ((0.056 - d * 0.8) * s, -0.075, 1.395 + d * 0.6),
            (0.0, -0.118, 1.318 + d * 1.2), (-0.055 * s, -0.150, 1.232 + d * 1.2), (-0.105 * s, -0.12, 1.10 + d),
        )]
        # Solo se ve entera la solapa izquierda; las demás acaban debajo de ella.
        return puntos if s > 0 and not d else [*puntos[:5], Vector((-0.012 * s, -0.122, 1.300 + d * 1.2))]

    # De dentro afuera: lino y seda; el lado izquierdo cruza por encima del derecho.
    for nombre, s, dentro, alza, ancho, mat in (
        ("lino-R", -1, 0.017, 0.002, 0.034, lino), ("lino-L", 1, 0.017, 0.004, 0.034, lino),
        ("seda-R", -1, 0.0, 0.007, 0.044, borde), ("seda-L", 1, 0.0, 0.012, 0.044, borde),
    ):
        piezas.append(cinta(f"tunica-cuello-{nombre}", rig, superficie, guia(s, dentro), ancho, alza, mat, pesos_tronco))
    return piezas


def faja(rig, falda_bvh, tela_faja, jade=None):
    filas, columnas = 7, 72
    puntos, pesos = [], []
    base = []
    for j in range(columnas):
        th = 2 * math.pi * j / columnas
        d = Vector((math.sin(th), -math.cos(th), 0))
        r = []
        for z in (1.045, 1.075):
            origen = Vector((0, -0.03, z)) + d * 0.3
            choque = falda_bvh.ray_cast(origen, -d, 0.3)[0]
            r.append(0.3 - (choque - origen).length)
        base.append(max(r))
    liso = [sum(base[(j + d) % columnas] for d in range(-3, 4)) / 7 for j in range(columnas)]
    for i in range(filas):
        t = i / (filas - 1)
        z = 1.115 - 0.10 * t
        fila = []
        for j in range(columnas):
            th = 2 * math.pi * j / columnas
            r = liso[j] + 0.008 + 0.005 * math.sin(math.pi * t) + 0.006 * t
            fila.append(Vector((math.sin(th) * r, -0.03 - math.cos(th) * r, z)))
        puntos.append(fila)
        pesos += [{"Hips": 0.5 + 0.5 * t, "Spine": 0.5 - 0.5 * t}] * columnas
    v, c, uv, ind = rejilla(puntos, lambda i, j: (j / columnas * 9, i / (filas - 1)), True, lambda i, j: 0)
    piezas = [crear("faja", rig, v, c, uv, [tela_faja], ind, pesos)]
    if not jade:
        return piezas

    # Colgantes de la faja y disco de jade, a su derecha.
    def colgante(nombre, th, largo, ancho):
        d = Vector((math.sin(th), -math.cos(th), 0))
        lateral = Vector((math.cos(th), math.sin(th), 0))
        filas_c = 24
        puntos_c, pesos_c = [], []
        for i in range(filas_c):
            t = i / (filas_c - 1)
            z = 1.05 - largo * t
            origen = Vector((0, -0.03, z)) + d * 0.6
            choque = falda_bvh.ray_cast(origen, -d, 0.6)[0]
            centro = choque + d * (0.012 + 0.012 * suave(0.12, 0, t))
            puntos_c.append([centro + lateral * ancho * (j / 3 - 0.5) + d * 0.002 * math.sin(7 * t + j) for j in range(4)])
            pesos_c += [{"Hips": 1 - 0.3 * t, "RightUpLeg" if th < 0 else "LeftUpLeg": 0.3 * t}] * 4
        for _ in range(4):
            for i in range(1, filas_c - 1):
                puntos_c[i] = [(a + 2 * b + c) / 4 for a, b, c in zip(puntos_c[i - 1], puntos_c[i], puntos_c[i + 1])]
        v, c, uv, ind = rejilla(puntos_c, lambda i, j: (i / filas_c * largo / 0.1, j / 3), False, lambda i, j: 0)
        piezas.append(crear(nombre, rig, v, c, uv, [tela_faja], ind, pesos_c))
        return puntos_c

    colgante("faja-caida-1", 0.10, 0.50, 0.042)
    colgante("faja-caida-2", 0.27, 0.40, 0.042)
    cordon = colgante("faja-cordon", -0.42, 0.17, 0.008)
    centro = sum(cordon[-1], Vector()) / 4
    d = Vector((math.sin(-0.42), -math.cos(-0.42), 0))
    lateral = Vector((math.cos(-0.42), math.sin(-0.42), 0))
    centro += Vector((0, 0, -0.024)) + d * 0.004
    anillo = []
    for i in range(33):
        a = 2 * math.pi * i / 32
        radial = lateral * math.sin(a) + Vector((0, 0, math.cos(a)))
        anillo.append([centro + radial * (0.0175 + 0.0095 * math.cos(b)) + d * 0.003 * math.sin(b)
                       for b in (2 * math.pi * k / 10 for k in range(10))])
    v, c, uv, ind = rejilla(anillo, lambda i, j: (0, 0), True, lambda i, j: 0)
    piezas.append(crear("colgante-jade", rig, v, c, uv, [jade], ind, [{"Hips": 0.72, "RightUpLeg": 0.28}] * len(v)))
    return piezas


def zapatos(cuerpo, rig, mat):
    for s, lado in ((1, "Left"), (-1, "Right")):
        bm = bmesh.new()
        for v in cuerpo.data.vertices:
            if v.co.x * s > 0 and v.co.z < 0.085:
                bm.verts.new(v.co)
        bmesh.ops.convex_hull(bm, input=bm.verts)
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
        bmesh.ops.subdivide_edges(bm, edges=[e for e in bm.edges if e.calc_length() > 0.03], cuts=2)
        bmesh.ops.triangulate(bm, faces=bm.faces)
        for _ in range(3):
            bmesh.ops.smooth_vert(bm, verts=bm.verts, factor=0.5, use_axis_x=True, use_axis_y=True, use_axis_z=True)
        bm.normal_update()
        for v in bm.verts:
            v.co += v.normal * 0.007
            v.co.z = max(v.co.z, 0.0)
        bm.verts.index_update()
        vertices = [v.co.copy() for v in bm.verts]
        caras = [[v.index for v in f.verts] for f in bm.faces]
        bm.free()
        pesos = [{lado + "ToeBase": suave(-0.12, -0.17, v.y) if v.y < -0.12 else 0,
                  lado + "Foot": 1 - (suave(-0.12, -0.17, v.y) if v.y < -0.12 else 0)} for v in vertices]
        crear(f"zapato-{lado}", rig, vertices, caras, [[(0, 0)] * len(c) for c in caras], [mat], [0] * len(caras), pesos)


def recortar_cuerpo(cuerpo, rig, antebrazo=0.56):
    """Deja solo la piel que se ve: cabeza, cuello, escote y manos, desde esa parte del antebrazo."""
    codo, muneca = hueso(rig, "LeftForeArm"), hueso(rig, "LeftHand")
    eje = muneca - codo
    bm = bmesh.new()
    bm.from_mesh(cuerpo.data)

    def visible(p):
        q = Vector((abs(p.x), p.y, p.z))
        if p.z > 1.40 and q.x < 0.10:
            return True
        if p.z > 1.29 and q.x < 0.075 and p.y < -0.04:
            return True
        return q.x > 0.25 and (q - codo).dot(eje) / eje.length_squared > antebrazo  # Con más, atraviesa la manga al girar corriendo; con menos, se ve el corte por el puño.

    bmesh.ops.delete(bm, geom=[f for f in bm.faces if not visible(f.calc_center_median())], context="FACES")
    for f in bm.faces:
        f.material_index = 0
    bm.to_mesh(cuerpo.data)
    bm.free()
    while len(cuerpo.data.materials) > 1:
        cuerpo.data.materials.pop()


def vestir(cuerpo, rig):
    azar = np.random.default_rng(3)
    roja = tela("seda-roja", ROJO, ROJO_DIBUJO, 3, 0.035, 0.74, azar)
    borde = tela("seda-negra", NEGRO, OCRE, 2, 0.022, 0.58, azar)
    tela_faja = tela("seda-faja", (0.035, 0.026, 0.022), OCRE, 2, 0.03, 0.6, azar)
    lino = material("lino-cuello", None, 0.9, LINO)
    negro = material("zapato", None, 0.85, NEGRO)
    jade = material("jade", None, 0.25, (0.30, 0.42, 0.27))

    cuerpo_bvh = arbol(cuerpo)
    pecho = torso(cuerpo, rig, roja)
    pecho_bvh = arbol(pecho)
    for lado in ("Left", "Right"):
        manga(rig, lado, roja, borde)
    pano = falda(cuerpo_bvh, rig, roja, borde)
    cuello(rig, pecho_bvh, borde, lino)
    faja(rig, arbol(pano), tela_faja, jade)
    zapatos(cuerpo, rig, negro)


# --- Pelo -------------------------------------------------------------------

CRANEO = Vector((0, -0.055, 1.580))
MONO = Vector((0, 0.80, 0.60)).normalized()
# Línea de nacimiento del pelo, de la frente (0) a la nuca (pi): ángulo alrededor
# del moño y ángulo de apertura desde él.
NACIMIENTO = [
    (0.0, 1.97), (0.32, 1.95), (0.64, 1.93), (0.95, 1.95), (1.22, 2.00), (1.34, 1.88),
    (1.46, 1.73), (1.62, 1.60), (1.85, 1.56), (2.2, 1.61), (2.8, 1.70), (math.pi, 1.73),
]


def textura_pelo(azar, borde=0.035, color=(0.020, 0.0145, 0.012)):
    ancho, alto = 1024, 512
    def ruido(n):
        base = azar.random(n)
        x = np.arange(ancho) / ancho * n
        a = x.astype(int)
        f = x - a
        return base[a % n] * (1 - f) + base[(a + 1) % n] * f
    mechones = 0.40 * ruido(40) + 0.35 * ruido(150) + 0.45 * ruido(512)
    largo = np.linspace(0, 1, alto)[:, None]
    onda = 0.9 + 0.1 * np.sin(largo * 9 + ruido(60)[None] * 12)
    brillo = (0.35 + 1.5 * (mechones[None] - 0.25)) * onda
    rgb = np.clip(brillo, 0.12, 2)[..., None] * np.array(color)
    # v = 0 en el nacimiento: ahí cada mechón empieza a distinta altura.
    inicio = 0.012 + 0.075 * (0.5 * ruido(300) + 0.5 * ruido(512))
    alfa = np.clip((largo - inicio[None]) / borde, 0, 1)
    return rgb.astype(np.float32), alfa.astype(np.float32)


def peinar(cuerpo, rig, CRANEO=CRANEO, hitos=NACIMIENTO, eje_mono=MONO, repite=3, rugosidad=0.42, borde=0.035, nuca=1.0, volumen_maximo=0.015,
           color=(0.020, 0.0145, 0.012)):
    """Pelo tirante hasta el moño. `eje_mono` apunta al moño; `hitos` siempre es relativo a MONO.
    Con `nuca` < 1 el borde de atrás se difumina, para fundirse con pelo suelto."""
    azar = np.random.default_rng(8)
    rgb, alfa = textura_pelo(azar, borde, color)
    pelo = material("pelo", imagen("pelo", rgb), rugosidad)
    raiz = material("pelo-raiz", imagen("pelo-raiz", rgb, alfa), rugosidad, alfa=True)
    bronce = material("bronce", None, 0.35, (0.50, 0.30, 0.12), 0.9)
    jade = bpy.data.materials.get("jade")
    cabeza = arbol(cuerpo)
    lado_x = Vector((1, 0, 0))
    frente = lado_x.cross(eje_mono).normalized()
    if frente.y > 0:
        frente = -frente

    def limite(phi):
        phi = abs((phi + math.pi) % (2 * math.pi) - math.pi)
        for (p0, a0), (p1, a1) in zip(hitos, hitos[1:]):
            if phi <= p1:
                return a0 + (a1 - a0) * suave(0, 1, (phi - p0) / max(p1 - p0, 1e-6))
        return hitos[-1][1]

    filas, columnas = 34, 128

    def estira(j):
        phi = abs((2 * math.pi * j / columnas + math.pi) % (2 * math.pi) - math.pi)
        return 1 - (1 - nuca) * suave(1.25, 1.7, phi)

    grano = [azar.normal(0, 1) for _ in range(columnas)]
    grano = [(grano[j - 1] + 2 * grano[j] + grano[(j + 1) % columnas]) / 4 for j in range(columnas)]
    frente_ref = lado_x.cross(MONO).normalized()
    if frente_ref.y > 0:
        frente_ref = -frente_ref

    def hasta(phi):
        """Ángulo desde el moño al que se llega al nacimiento del pelo."""
        for k in range(20, 280):
            a = k / 100
            d = eje_mono * math.cos(a) + (frente * math.cos(phi) + lado_x * math.sin(phi)) * math.sin(a)
            if math.acos(max(-1, min(1, d.dot(MONO)))) >= limite(math.atan2(d.dot(lado_x), d.dot(frente_ref))):
                return a
        return 2.8

    lim = [hasta(2 * math.pi * j / columnas) for j in range(columnas)]
    for _ in range(2):
        lim = [(lim[j - 1] + 2 * lim[j] + lim[(j + 1) % columnas]) / 4 for j in range(columnas)]
    radios = []
    for i in range(filas):
        v = (i / (filas - 1)) ** 1.25
        fila = []
        for j in range(columnas):
            phi = 2 * math.pi * j / columnas
            alfa_p = lim[j] * (1 - v) + 0.10 * v
            d = eje_mono * math.cos(alfa_p) + (frente * math.cos(phi) + lado_x * math.sin(phi)) * math.sin(alfa_p)
            choque = cabeza.ray_cast(CRANEO + d * 0.3, -d, 0.3)[0]
            fila.append([d, (choque - CRANEO).length if choque else 0.1, v])
        radios.append(fila)
    puntos = []
    for i, fila in enumerate(radios):
        nueva = []
        for j, (d, r, v) in enumerate(fila):
            volumen = 0.0015 + volumen_maximo * suave(0, 0.35, v) + 0.012 * (1 - estira(j)) * suave(0.35, 0, v)
            nueva.append(CRANEO + d * (r + volumen + 0.0011 * grano[j] * suave(0.05, 0.3, v)))
        puntos.append(nueva)
    for _ in range(3):
        for i in range(2, filas - 1):
            puntos[i] = [(puntos[i - 1][j] + 2 * puntos[i][j] + puntos[i + 1][j]) / 4 for j in range(columnas)]
    v, c, uv, ind = rejilla(
        puntos, lambda i, j: (j / columnas * repite, 0.006 + 0.988 * (i / (filas - 1)) ** 1.25 * estira(j)), True,
        lambda i, j: 1 if i < (9 if nuca == 1 else 20) else 0)
    casco = [list(fila) for fila in puntos]
    crear("pelo-casco", rig, v, c, uv, [pelo, raiz], ind, [{"Head": 1}] * len(v))

    # Moño: un mechón grueso enrollado en espiral sobre la coronilla.
    base = cabeza.ray_cast(CRANEO + eje_mono * 0.3, -eje_mono, 0.3)[0] + eje_mono * 0.016
    pasos, lados = 110, 18
    tubo = []
    camino = []
    for i in range(pasos):
        t = i / (pasos - 1)
        a = 2 * math.pi * 2.3 * t
        r = 0.031 * (1 - t) ** 0.6 + 0.002
        camino.append(base + (frente * math.cos(a) + lado_x * math.sin(a)) * r + eje_mono * (0.004 + 0.040 * t))
    for i, p in enumerate(camino):
        t = i / (pasos - 1)
        tangente = (camino[min(i + 1, pasos - 1)] - camino[max(i - 1, 0)]).normalized()
        n1 = (eje_mono - tangente * eje_mono.dot(tangente)).normalized()
        n2 = tangente.cross(n1)
        grueso = 0.0185 * (1 - 0.35 * t) * (0.25 + 0.75 * suave(0, 0.08, t)) * (0.1 + 0.9 * suave(1, 0.93, t))
        tubo.append([p + (n1 * math.cos(b) + n2 * math.sin(b)) * grueso * (1 + 0.05 * math.sin(5 * b + 14 * t))
                     for b in (2 * math.pi * k / lados for k in range(lados))])
    v, c, uv, ind = rejilla(tubo, lambda i, j: (j / lados * 0.5, 0.3 + i / pasos * 0.65), True, lambda i, j: 0)
    crear("pelo-mono", rig, v, c, uv, [pelo], ind, [{"Head": 1}] * len(v))

    # Horquilla que atraviesa el moño, con remate de jade.
    centro = base + eje_mono * 0.026
    pasador = (lado_x + Vector((0, 0, 0.16))).normalized()
    p1 = pasador.cross(eje_mono).normalized()
    p2 = pasador.cross(p1)

    def torneado(nombre, perfil, mat):
        anillos = [[centro + pasador * x + (p1 * math.cos(b) + p2 * math.sin(b)) * r
                    for b in (2 * math.pi * k / 12 for k in range(12))] for x, r in perfil]
        v, c, uv, ind = rejilla(anillos, lambda i, j: (0, 0), True, lambda i, j: 0)
        crear(nombre, rig, v, c, uv, [mat], ind, [{"Head": 1}] * len(v))

    torneado("horquilla", [(-0.085, 0.0003), (-0.078, 0.0016), (0.0, 0.0026), (0.074, 0.0030), (0.075, 0.0003)], bronce)
    if jade:
        torneado("horquilla-remate", [(0.072, 0.0005), (0.073, 0.0045), (0.078, 0.0070), (0.084, 0.0074),
                                      (0.090, 0.0055), (0.096, 0.0030), (0.101, 0.0003)], jade)
    return base, casco
