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

NEGRO = (0.013, 0.011, 0.012)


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


# --- Pelo -------------------------------------------------------------------

CRANEO = Vector((0, -0.055, 1.580))
MONO = Vector((0, 0.80, 0.60)).normalized()
# Línea de nacimiento del pelo, de la frente (0) a la nuca (pi): ángulo alrededor
# del moño y ángulo de apertura desde él.
NACIMIENTO = [
    (0.0, 1.97), (0.32, 1.95), (0.64, 1.93), (0.95, 1.95), (1.22, 2.00), (1.34, 1.88),
    (1.46, 1.73), (1.62, 1.60), (1.85, 1.56), (2.2, 1.61), (2.8, 1.70), (math.pi, 1.73),
]


def textura_pelo(azar, borde=0.035, color=(0.020, 0.0145, 0.012), retira=0.0):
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
    inicio = retira + 0.012 + 0.075 * (0.5 * ruido(300) + 0.5 * ruido(512))
    alfa = np.clip((largo - inicio[None]) / borde, 0, 1)
    return rgb.astype(np.float32), alfa.astype(np.float32)


def peinar(cuerpo, rig, CRANEO=CRANEO, hitos=NACIMIENTO, eje_mono=MONO, repite=3, rugosidad=0.42, borde=0.035, nuca=1.0, volumen_maximo=0.015,
           color=(0.020, 0.0145, 0.012), retira=0.0, craneo=None, oreja=None):
    """Pelo tirante hasta el moño. `eje_mono` apunta al moño; `hitos` siempre es relativo a MONO.
    Con `retira` el casco empieza más atrás, para que la orilla la hagan mechones sueltos.
    `craneo`: la cabeza sin orejas, para que el pelo pase por detrás de ellas; `oreja(p)`: dónde están, y ahí acaba.
    Con `nuca` < 1 el borde de atrás se difumina, para fundirse con pelo suelto."""
    azar = np.random.default_rng(8)
    rgb, alfa = textura_pelo(azar, borde, color, retira)
    pelo = material("pelo", imagen("pelo", rgb), rugosidad)
    raiz = material("pelo-raiz", imagen("pelo-raiz", rgb, alfa), rugosidad, alfa=True)
    bronce = material("bronce", None, 0.35, (0.50, 0.30, 0.12), 0.9)
    jade = bpy.data.materials.get("jade")
    cabeza = craneo or arbol(cuerpo)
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
    if oreja:
        for j in range(columnas):
            phi, a = 2 * math.pi * j / columnas, 0.8
            while a < lim[j]:
                d = eje_mono * math.cos(a) + (frente * math.cos(phi) + lado_x * math.sin(phi)) * math.sin(a)
                toca = cabeza.ray_cast(CRANEO + d * 0.3, -d, 0.3)[0]
                if toca and oreja(toca):
                    lim[j] = a + 0.03  # Se mete unos milímetros por detrás.
                    break
                a += 0.01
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
