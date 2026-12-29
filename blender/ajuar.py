"""Lo que cambia del vestido de Yun respecto al de siempre (ropa.py), según el dibujo aprobado (referencias/yun-dibujo.png): la faja, en su
cintura y un tercio más estrecha; el filo blanco, que sigue en diagonal por debajo de ella; el oro, seda ocre mate; el lazo, un nudo plano;
y un solo colgante, con un disco de jade."""
import math

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.kdtree import KDTree

import animacion
import panos
import porte
import ropa
import sedas
import vestuario as v

JADE = (0.42, 0.56, 0.42)
OCRE = (0.46, 0.29, 0.10)


def medidas():
    ropa.SUBE = 0.042
    ropa.FAJA_ALTA, ropa.FAJA_BAJA = 1.109 + ropa.SUBE, 1.031 + ropa.SUBE
    ropa.FILO = (*ropa.FILO, (-0.124, -0.108, 1.118))
    ropa.GAZAS, ropa.VUELO_GAZA, ropa.NUDO = (0.062, 0.052), 0.010, (0.015, 0.016, 0.0085)
    ropa.CABO_SALE = 0.019
    ropa.PINTADAS = False  # No están en el dibujo, y con la tela nueva parecían un fallo.
    ropa.DORADO = OCRE
    sedas.ORO, sedas.ORO_PALIDO, sedas.ORO_HONDO = np.array((0.47, 0.31, 0.12)), np.array((0.70, 0.61, 0.43)), np.array((0.27, 0.165, 0.055))
    sedas.TURQUESA, sedas.TURQUESA_HONDO = np.array((0.46, 0.32, 0.15)), np.array((0.28, 0.18, 0.07))
    sedas.VERDE, sedas.VERDE_HONDO = sedas.TURQUESA, sedas.TURQUESA_HONDO
    sedas.CREMA = np.array((0.70, 0.645, 0.575))
    sedas.METAL = 0.0
    panos.poner()
    animacion.animar = porte.animar
    ropa.joyas = joyas
    ropa.lazo = con_filo(ropa.lazo)


def con_filo(lazo):
    """El lazo de siempre y, por debajo de él, el filo blanco de la túnica, que asoma bajo la faja y se pierde tras los cabos."""

    def hace(rig, arbol, en, mats, sigue):
        eje = []
        for t in np.linspace(0, 1, 24):
            a = math.radians(p_lerp(-17, -47, t))
            z = p_lerp(ropa.FAJA_BAJA + 0.003, 0.930, t)
            rumbo = Vector((math.sin(a), -math.cos(a), 0))
            centro = Vector((0, ropa.CENTRO_Y, z))
            toca = arbol.ray_cast(centro + rumbo * 0.8, -rumbo, 0.8)[0]
            r = (toca - centro).length if toca else 0.15
            eje.append((centro + rumbo * (r - 0.009 * v.suave(0.10, 0.0, t)), rumbo))  # Nace por dentro de la faja.
        # Baja en una sola curva: siguiendo los pliegues de la gasa hacía una ese.
        lejos = np.array([math.hypot(p.x, p.y - ropa.CENTRO_Y) for p, _ in eje])
        t = np.linspace(0, 1, 24)
        curva = np.polyval(np.polyfit(t[3:], lejos[3:], 2), t)
        curva = curva + max(0, float((lejos - curva)[3:].max()) - 0.001)
        eje = [(Vector((0, ropa.CENTRO_Y, p.z)) + rumbo * float(p_lerp(l, c, v.suave(0.0, 0.2, k))), rumbo) for (p, rumbo), l, c, k in zip(eje, lejos, curva, t)]
        filas = []
        for i, (p, rumbo) in enumerate(eje):
            va = (eje[min(i + 1, 23)][0] - eje[max(i - 1, 0)][0]).normalized()
            cruz = va.cross(rumbo).normalized()
            filas.append([p + cruz * 0.030 * (k / 6 - 0.5) + rumbo * (0.0046 - 0.0022 * abs(k / 3 - 1) ** 3) for k in range(7)])
        for _ in range(4):
            filas = [filas[0]] + [[(a + b * 2 + c) / 4 for a, b, c in zip(*tres)] for tres in zip(filas, filas[1:], filas[2:])] + [filas[-1]]
        filo = ropa.puesta("faja-filo", rig, filas, lambda i, j: (ropa.en_franja("ribete", j / 6), i / 23 * 0.18 / sedas.BROCADO), False, mats["brocado"], sigue)
        return [filo, *lazo(rig, arbol, en, mats, sigue)]

    return hace


def despegar_cuello(cuerpo, aire=0.0042):
    """El cuello blanco se cosió sobre el cuello de serie, y el de su cara es más ancho: la piel asomaba por la orilla, que salía a ondas.
    Con la cara ya puesta, la orilla se separa de la piel, baja en una sola curva y se dobla hacia dentro, que se le vea el grueso."""
    piel = v.arbol(cuerpo)
    filos = ropa.de_objetos(*(bpy.data.objects[f"cuello-filo-{q}"] for q in "RL"))
    for nombre in ("cuello-blanco-R", "cuello-blanco-L"):
        o = bpy.data.objects[nombre]
        n = len(o.data.vertices) // 9
        P = np.array([tuple(w.co) for w in o.data.vertices]).reshape(n, 9, 3)
        dentro = 0 if P[: n // 3, 0, 2].mean() > P[: n // 3, 8, 2].mean() else 8  # La columna de la orilla de arriba.
        k = np.abs(np.arange(9) - dentro) / 8  # 0 en la orilla, 1 por fuera.

        def fuera(p):
            """Hacia dónde se aleja de la piel, y a cuánto está de ella."""
            pie, normal, _, _ = piel.find_nearest(Vector(p))
            return normal, (Vector(p) - pie).dot(normal)

        def alisa(A, veces):
            for _ in range(veces):
                A[1:-1] = (A[:-2] + 2 * A[1:-1] + A[2:]) / 4
            return A

        arriba = np.array([v.suave(1.385, 1.425, z) for z in P[:, dentro, 2]])[:, None]  # En el pecho ya iba bien, y al levantarlo asomaba sobre la túnica.
        liso = alisa(P.copy(), 40)
        P += (liso - P) * (arriba * np.array([v.suave(0.55, 0.0, q) for q in k]))[:, :, None]
        for _ in range(3):
            N, falta = np.zeros_like(P), np.zeros(P.shape[:2])
            for i in range(n):
                for j in range(9):
                    normal, lejos = fuera(P[i, j])
                    N[i, j] = tuple(normal)
                    falta[i, j] = max(aire * v.suave(0.75, 0.15, k[j]) - lejos, 0) if k[j] < 0.75 else 0
            falta = np.max([falta[np.clip(np.arange(n) + d, 0, n - 1)] for d in range(-3, 4)], axis=0)
            N = alisa(N, 12)
            P += N / np.linalg.norm(N, axis=2, keepdims=True) * (arriba * alisa(falta, 8))[:, :, None]
        for i in range(n):  # Por fuera se mete bajo el filo: al ras de él, se veían mordiscos.
            for j in range(9):
                fuera_de = Vector(N[i, j]).normalized()
                toca = filos.ray_cast(Vector(P[i, j]) - fuera_de * 0.012, fuera_de, 0.018)[0]
                if toca and k[j] > 0.3:
                    hunde = (Vector(P[i, j]) - toca).dot(fuera_de) + 0.0022
                    P[i, j] -= np.array(fuera_de) * max(hunde, 0)
        for w, p in zip(o.data.vertices, P.reshape(-1, 3)):
            w.co = p
        bm = bmesh.new()
        bm.from_mesh(o.data)
        bm.verts.ensure_lookup_table()
        orilla = [bm.verts[i * 9 + dentro] for i in range(n)]
        aristas = [bm.edges.get((a, b)) for a, b in zip(orilla, orilla[1:])]
        sube = [(Vector(P[i, dentro]) - Vector(P[i, dentro + (1 if dentro == 0 else -1)])).normalized() for i in range(n)]
        normal = [Vector(tuple(q)).normalized() for q in N[:, dentro]]
        fila = {w: i for i, w in enumerate(orilla)}
        for hondo, alto in ((0.0007, 0.0007), (0.0017, 0.0007), (0.0024, -0.0004), (0.0027, -0.0050), (0.0050, -0.0140)):
            hecho = bmesh.ops.extrude_edge_only(bm, edges=aristas)["geom"]
            nuevos = [q for q in hecho if isinstance(q, bmesh.types.BMVert)]
            previa = {w: i for w, i in fila.items()}
            fila = {}
            for w in nuevos:
                vecina = next(q for q in (e.other_vert(w) for e in w.link_edges) if q in previa)
                i = previa[vecina]
                w.co = Vector(P[i, dentro]) - normal[i] * hondo + sube[i] * alto
                fila[w] = i
            aristas = [e for e in hecho if isinstance(e, bmesh.types.BMEdge) and all(w in fila for w in e.verts)]
        bm.to_mesh(o.data)
        bm.free()
        o.data.shade_smooth()
        for c in o.data.color_attributes["mechon"].data:  # Se sombreó con la roja encima, y al recogerla quedaba una mancha.
            c.color = (*(max(q, 0.78) for q in c.color[:3]), 1)
    # La orilla del escote rojo, recogida bajo el filo: a trozos asomaba por dentro, entre él y la blanca.
    puntos = []
    for q in "RL":
        F = np.array([tuple(w.co) for w in bpy.data.objects[f"cuello-filo-{q}"].data.vertices]).reshape(-1, 9, 3)
        dentro = 0 if F[: len(F) // 3, 0, 2].mean() > F[: len(F) // 3, 8, 2].mean() else 8
        puntos += [(Vector(p), j == dentro, Vector(fila[3 if dentro == 0 else 5])) for fila in F for j, p in enumerate(fila)]
    cerca = KDTree(len(puntos))
    for i, (p, _, _) in enumerate(puntos):
        cerca.insert(p, i)
    cerca.balance()
    for w in bpy.data.objects["tunica"].data.vertices:
        if w.co.z > 1.33 and abs(w.co.x) < 0.12:
            _, i, lejos = cerca.find(w.co)
            if puntos[i][1] and 0.001 < lejos < 0.03:
                w.co = puntos[i][2] - piel.find_nearest(w.co)[1] * 0.0022


def p_lerp(a, b, t):
    return a + (b - a) * t


def disco(rig, centro, mats, pesos, radio=0.0185, hueco=0.0052, grueso=0.0026):
    """Un bi de jade: un disco plano con su agujero y los cantos matados."""
    corte = [(hueco, 0.4), (hueco + 0.0010, 1), (p_lerp(hueco, radio, 0.5), 1.08), (radio - 0.0012, 1), (radio, 0.35),
             (radio, -0.35), (radio - 0.0012, -1), (p_lerp(hueco, radio, 0.5), -1.08), (hueco + 0.0010, -1), (hueco, -0.4)]
    n = 32
    filas = [[centro + Vector((math.cos(a) * r, -k * grueso, math.sin(a) * r)) for a in (2 * math.pi * j / n for j in range(n))] for r, k in (*corte, corte[0])]
    o = ropa.puesta("joya-jade", rig, filas, lambda i, j: (0, 0), True, mats["cuentas"], pesos)
    azar = np.random.default_rng(4)
    vetas = [(azar.uniform(0, 6.3), azar.uniform(120, 420), azar.uniform(0, 6.3)) for _ in range(5)]
    tonos = []
    for fila in filas:
        for p in fila:
            d = p - centro
            veta = sum(math.sin((d.x * math.cos(a) + d.z * math.sin(a)) * f + g) for a, f, g in vetas) / 5
            tonos.append(tuple(c * (1 + 0.22 * veta) for c in JADE))
    ropa.teñir(o, tonos)
    return o


def joyas(rig, arbol, en, mats, sigue, cosido):
    """El collar de siempre y el colgante: perlas, el disco de jade, unas cuentas y la borla, más corta."""
    PERLA, GRANA = ropa.PERLA, ropa.GRANA
    antes, ropa.borla = ropa.borla, lambda *a, **k: None
    cuentas = ropa.cuentas

    def solo(nombre, rig, sartas, *resto):
        if nombre != "joya-collar":
            return None
        junto = lambda i: min((sartas[i][0] - sartas[k][0]).length for k in (i - 1, i + 1) if 0 <= k < len(sartas))
        return cuentas(nombre, rig, [q for i, q in enumerate(sartas) if junto(i) < 0.02], *resto)  # Alguna, en el cogote, quedaba en el aire.

    ropa.cuentas = solo
    piezas = [o for o in SERIE(rig, arbol, en, mats, sigue, cosido) if o]
    ropa.cuentas, ropa.borla = cuentas, antes

    def caida(z, alza=0.007):
        toca = arbol.ray_cast(Vector((x, -0.7, z)), Vector((0, 1, 0)))[0]
        return Vector((x, (toca.y if toca else -0.12) - alza, z))

    j = 8  # A su izquierda: al otro lado lo taparía la manga de la mano recogida.
    x = en(j, 1.02 + ropa.SUBE).x
    alto = ropa.FAJA_ALTA - 0.004
    sartas = []
    z = alto
    while z > ropa.FAJA_BAJA:
        sartas.append((en(j, z, 0.012), 0.0024, PERLA, 1.3))
        z -= 0.0046
    while z > 0.955:
        sartas.append((caida(z), 0.0024, GRANA if int(z * 1000) % 37 < 4 else PERLA, 1.3))
        z -= 0.0046
    jade = caida(z - 0.016, 0.012)
    z = jade.z - 0.019
    for r, color in ((0.0032, PERLA), (0.0050, GRANA), (0.0032, PERLA), (0.0058, OCRE), (0.0032, PERLA)):
        z -= r
        sartas.append((caida(z, 0.012), r, color, 1.05))
        z -= r
    piezas.append(cuentas("joya-colgante", rig, sartas, mats, sigue))
    piezas.append(disco(rig, jade, mats, sigue))
    piezas.append(ropa.borla("joya-borla", rig, caida(z, 0.015), 0.085, 0.0085, mats, sigue))
    return piezas


SERIE = ropa.joyas
