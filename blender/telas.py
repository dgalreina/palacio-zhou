"""Pliegues de la ropa. Los grandes salen de simular la tela sobre el cuerpo en
su postura; los finos, la sombra y la luz se pintan luego en la textura."""
import math
import os

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector, kdtree

import bordado
import vestuario as v


def huesos(rig):
    """Matriz de cada hueso, de la postura de modelado a la actual."""
    return {b.name: b.matrix @ b.bone.matrix_local.inverted() for b in rig.pose.bones}


def matrices(objeto, rig):
    """Matriz que la piel virtual aplica a cada vértice."""
    por_hueso = huesos(rig)
    nombres = [g.name for g in objeto.vertex_groups]
    salida = []
    for w in objeto.data.vertices:
        m, total = Matrix(((0,) * 4,) * 4), 0
        for g in w.groups:
            if nombres[g.group] in por_hueso and g.weight > 0:
                m += por_hueso[nombres[g.group]] * g.weight
                total += g.weight
        salida.append(m * (1 / total) if total > 1e-6 else Matrix.Identity(4))
    return salida


def copia_en_postura(objeto, nombre):
    """Malla suelta con la forma que tiene el objeto en la postura actual."""
    dep = bpy.context.evaluated_depsgraph_get()
    malla = bpy.data.meshes.new_from_object(objeto.evaluated_get(dep), depsgraph=dep)
    nuevo = bpy.data.objects.new(nombre, malla)
    bpy.context.scene.collection.objects.link(nuevo)
    return nuevo


def orientar(objeto, rig):
    """Normales de la tela tal como cuelga en la postura, no con el brazo estirado.

    La tela se guarda deshaciendo la postura punto a punto; calculadas ahí, al volver a
    doblar el brazo quedarían del revés y el juego la iluminaría por detrás."""
    puesta = copia_en_postura(objeto, "orientada")
    giros = matrices(objeto, rig)
    normales = [(m.to_3x3().inverted_safe() @ w.normal).normalized() for m, w in zip(giros, puesta.data.vertices)]
    bpy.data.objects.remove(puesta, do_unlink=True)
    objeto.data.normals_split_custom_set_from_vertices(normales)


def obstaculo(objeto, grosor=0.004):
    objeto.modifiers.new("choca", "COLLISION")
    objeto.collision.thickness_outer = grosor
    objeto.collision.thickness_inner = 0.02
    objeto.collision.cloth_friction = 12


def desenganchar(malla, p, umbral=0.75, rondas=5):
    """Busca una y otra vez los dobleces bruscos que queden y los funde con la tela de alrededor."""
    n = len(p)
    a, b = np.array([e.vertices for e in malla.edges]).T
    cuantos = np.maximum(np.bincount(np.r_[a, b], minlength=n), 1)
    media = lambda x: (np.bincount(a, x[b], n) + np.bincount(b, x[a], n)) / cuantos
    bm = bmesh.new()
    bm.from_mesh(malla)
    bm.verts.ensure_lookup_table()
    borde = np.array([w.is_boundary for w in bm.verts])
    for _ in range(rondas):
        for w, q in zip(bm.verts, p):
            w.co = q
        bm.normal_update()
        mal = np.zeros(n)
        for e in bm.edges:
            if len(e.link_faces) == 2 and e.calc_face_angle(0) > umbral:
                mal[e.verts[0].index] = mal[e.verts[1].index] = 1
        for _ in range(3):
            mal = np.maximum(mal, media(mal))
        peso = (np.clip(mal, 0, 0.9) * ~borde)[:, None]
        for _ in range(25):
            p += (np.stack([media(p[:, k]) for k in range(3)], 1) - p) * peso
    print(f"DOBLECES {int((mal > 0.99).sum())} al terminar")
    bm.free()
    return p


def repasar(malla, puntos, debajo, vueltas=30):
    """Alisa los enganchones (dobleces imposibles) y saca lo que se hunde en la prenda de debajo."""
    p = np.array(puntos, np.float64)
    n = len(p)
    a, b = np.array([e.vertices for e in malla.edges]).T
    bm = bmesh.new()
    bm.from_mesh(malla)
    bm.verts.ensure_lookup_table()
    for w, q in zip(bm.verts, p):
        w.co = q
    bm.normal_update()
    mal = np.zeros(n)
    for e in bm.edges:
        if len(e.link_faces) == 2 and e.calc_face_angle(0) > (1.25 if n < 20000 else 0.9):
            for w in e.verts:
                mal[w.index] = 1
    borde = np.array([w.is_boundary for w in bm.verts])
    bm.free()
    cuantos = np.maximum(np.bincount(np.r_[a, b], minlength=n), 1)
    media = lambda x: (np.bincount(a, x[b], n) + np.bincount(b, x[a], n)) / cuantos
    for _ in range(2):  # Con algo de tela alrededor, para fundirlo.
        mal = np.maximum(mal, media(mal))
    print(f"REPASO {int((mal > 0.5).sum())} vértices enganchados de {n}")
    peso = (np.clip(mal, 0.015, 0.9) * ~borde)[:, None]
    for _ in range(vueltas):
        p += (np.stack([media(p[:, k]) for k in range(3)], 1) - p) * peso
    # Los hombros: una caída limpia del cuello a la manga, apoyada en la túnica.
    lado, z = np.abs(p[:, 0]), p[:, 2]
    hombro = suave(0.09, 0.13, lado) * suave(0.33, 0.27, lado) * suave(1.05, 1.26, z)
    peso = (0.6 * hombro * ~borde)[:, None]
    for _ in range(60 if n < 20000 else 200):
        p += (np.stack([media(p[:, k]) for k in range(3)], 1) - p) * peso
    # Y ceñidas: por arriba y por fuera, la tela descansa en el hombro y el brazo.
    for _ in range(3):
        for i in range(n):
            q = Vector(p[i])
            zona = v.suave(1.10, 1.22, q.z) * v.suave(0.07, 0.12, abs(q.x))
            if zona < 0.01 or borde[i]:
                continue
            pie, _, _, lejos = debajo.find_nearest(q)
            if lejos > 0.016:
                hacia = (q - pie) / lejos
                zona *= v.suave(-0.45, 0.10, hacia.z)
                p[i] = pie + hacia * (lejos + (0.016 + (lejos - 0.016) * 0.12 - lejos) * zona)
        for _ in range(12):
            p += (np.stack([media(p[:, k]) for k in range(3)], 1) - p) * peso
    if n > 20000:
        p = desenganchar(malla, p)
    # Las orillas, a lo largo de sí mismas.
    junto = borde[a] & borde[b]
    ao, bo = a[junto], b[junto]
    vecinas = np.bincount(np.r_[ao, bo], minlength=n)
    es = vecinas == 2
    for _ in range(6):
        m = np.stack([np.bincount(ao, p[bo, k], n) + np.bincount(bo, p[ao, k], n) for k in range(3)], 1) / 2
        p[es] += (m[es] - p[es]) * 0.5
    salida = []
    for q in p:
        q = Vector(q)
        pie, normal, _, lejos = debajo.find_nearest(q)
        if pie and lejos < 0.03 and (q - pie).dot(normal) < 0.011:
            q = pie + normal * 0.011 + (q - pie) - normal * (q - pie).dot(normal)
        salida.append(q)
    return salida


def simular(prenda, rig, obstaculos, fijo, pasos=40, holgura=0.05, rigidez=0.5, debajo=None):
    """Deja caer la prenda y guarda el resultado en su postura de modelado.

    `fijo(p, i, q)`, con el sitio de modelado y el de la postura, dice cuánto se sujeta cada vértice (1, nada se mueve). Al terminar se
    repasa contra las prendas de `debajo`."""
    escena = bpy.context.scene
    tela = copia_en_postura(prenda, "tela")
    tela.vertex_groups.clear()
    sujeta = tela.vertex_groups.new(name="sujeta")
    for i, (w, q) in enumerate(zip(prenda.data.vertices, tela.data.vertices)):
        sujeta.add([i], fijo(w.co, i, q.co), "REPLACE")
    mod = tela.modifiers.new("tela", "CLOTH")
    s = mod.settings
    s.quality, s.mass, s.air_damping = 6, 0.22, 2.0
    s.tension_stiffness = s.compression_stiffness = 14
    s.shear_stiffness, s.bending_stiffness = 4, rigidez
    s.tension_damping = s.compression_damping = 12
    s.vertex_group_mass = "sujeta"
    s.pin_stiffness = 20
    s.shrink_min = -holgura  # Tela de más: es la que forma las arrugas.
    mod.collision_settings.collision_quality = 3
    mod.collision_settings.distance_min = 0.004
    mod.collision_settings.use_self_collision = False
    mod.point_cache.frame_start, mod.point_cache.frame_end = 1, pasos
    choques = []
    for k, o in enumerate(obstaculos):
        c = copia_en_postura(o, f"choque-{k}")
        obstaculo(c)
        choques.append(c)
    accion = rig.animation_data.action
    rig.animation_data.action = None  # La postura no debe moverse mientras cae la tela.
    for f in range(1, pasos + 1):
        escena.frame_set(f)
    dep = bpy.context.evaluated_depsgraph_get()
    final = [w.co.copy() for w in tela.evaluated_get(dep).data.vertices]
    rig.animation_data.action = accion
    escena.frame_set(0)
    bpy.context.view_layer.update()

    antes = [w.co.copy() for w in prenda.data.vertices]
    if debajo:
        junta = bmesh.new()
        for pieza in debajo:
            suelta = copia_en_postura(pieza, "debajo")
            junta.from_mesh(suelta.data)
            bpy.data.objects.remove(suelta, do_unlink=True)
        final = repasar(prenda.data, final, v.BVHTree.FromBMesh(junta))
        junta.free()
    for w, m, p in zip(prenda.data.vertices, matrices(prenda, rig), final):
        w.co = m.inverted_safe() @ p
    movido = [w.co - a for w, a in zip(prenda.data.vertices, antes)]
    print(f"TELA {prenda.name}: {len(final)} vértices, mueve de media {sum(d.length for d in movido) / len(movido) * 1000:.0f} mm, "
          f"máximo {max(d.length for d in movido) * 1000:.0f}")
    prenda.data.update()
    for o in (tela, *choques):
        malla = o.data
        bpy.data.objects.remove(o, do_unlink=True)
        bpy.data.meshes.remove(malla)


# Pliegues de las mangas, vistos de lado con el brazo en su postura. Del pliegue del codo
# salen en abanico hacia el saco; en el brazo bajan en diagonal desde el hombro.
# (a lo largo del hueso, hacia abajo), ancho y hondura.
ANTEBRAZO = (
    (((-0.030, -0.030), (0.000, 0.060), (0.012, 0.170)), 0.0163, 0.0045),
    (((0.000, -0.030), (0.045, 0.060), (0.075, 0.200)), 0.0187, 0.0051),
    (((0.020, -0.035), (0.095, 0.045), (0.150, 0.180)), 0.0175, 0.0042),
    (((0.045, -0.035), (0.140, 0.015), (0.220, 0.090)), 0.0150, 0.0033),
)
BRAZO = (
    (((0.030, -0.030), (0.110, 0.000), (0.200, 0.045)), 0.0150, 0.0030),
    (((0.095, -0.045), (0.165, -0.015), (0.245, 0.030)), 0.0137, 0.0033),
    (((0.020, 0.030), (0.090, 0.055), (0.170, 0.075)), 0.0150, 0.0027),
)


def fruncir(prenda, rig):
    """Marca con volumen los pliegues de las mangas, sobre la tela ya caída."""
    giros = matrices(prenda, rig)
    copia = copia_en_postura(prenda, "fruncida")
    malla = copia.data
    p = np.array([w.co for w in malla.vertices])
    normal = np.array([w.normal for w in malla.vertices])
    bm = bmesh.new()
    bm.from_mesh(malla)
    borde = np.array([w.is_boundary for w in bm.verts])
    bm.free()
    h = np.zeros(len(p))
    for lado, s in (("Left", 1), ("Right", -1)):
        hombro, codo, muneca = (np.array(rig.pose.bones[v.H + lado + n].head) for n in ("Arm", "ForeArm", "Hand"))
        for a, b, trazos in ((hombro, codo, BRAZO), (codo, muneca, ANTEBRAZO)):
            eje = (b - a) / np.linalg.norm(b - a)
            abajo = np.array([0, 0.35, -1.0])
            abajo -= eje * abajo.dot(eje)
            abajo /= np.linalg.norm(abajo)
            r = p - a
            fuera = np.abs(r @ np.cross(eje, abajo))
            cerca = np.flatnonzero((p[:, 0] * s > 0.17) & (fuera < 0.11))
            u, w = r[cerca] @ eje, r[cerca] @ abajo
            # Por delante y por detrás no caen igual.
            corre = np.where(r[cerca] @ np.cross(eje, abajo) > 0, 0.012, -0.010) * s
            for puntos, ancho, hondo in trazos:
                h[cerca] += trazo(u + corre, -w, [(q, -c) for q, c in puntos], ancho, hondo) * suave(0.17, 0.21, p[cerca, 0] * s)
    p += normal * np.clip(h, -0.012, 0.012)[:, None] * ~borde[:, None]
    p = desenganchar(prenda.data, p, 0.85, 3)
    # Las dos capas del saco de la manga no deben cruzarse.
    a, b = np.array([e.vertices for e in malla.edges]).T
    cuantos = np.maximum(np.bincount(np.r_[a, b], minlength=len(p)), 1)
    mangas = np.flatnonzero((np.abs(p[:, 0]) > 0.19) & ~borde)
    for _ in range(3):
        for w, q in zip(malla.vertices, p):
            w.co = q
        malla.update()
        capa = v.arbol(copia)
        empuja = np.zeros(len(p))
        normales = [w.normal.copy() for w in malla.vertices]
        for i in mangas:
            q, m = Vector(p[i]), normales[i]
            for sentido in (1, -1):
                pie, otra, _, lejos = capa.ray_cast(q + m * sentido * 0.0005, m * sentido, 0.010)
                if pie and otra.dot(m) < -0.3:
                    empuja[i] = lejos / 2 + 0.004 if sentido > 0 else max(empuja[i], (0.010 - lejos) / 2)
                    break
        for _ in range(4):
            empuja = np.maximum(empuja, (np.bincount(a, empuja[b], len(p)) + np.bincount(b, empuja[a], len(p))) / cuantos)
        p += np.array(normales) * (empuja * ~borde)[:, None]
    for w, m, q in zip(prenda.data.vertices, giros, p):
        w.co = m.inverted_safe() @ Vector(q)
    prenda.data.update()
    bpy.data.objects.remove(copia, do_unlink=True)
    bpy.data.meshes.remove(malla)


# --- Orilla del manto ---------------------------------------------------------


def separar_mangas(prenda, rig, saco, hueco=0.013):
    """Las dos caras del saco de la manga no se atraviesan. `saco` dice de cada vértice a
    qué cara pertenece (de -1 a 1) y hacia dónde mira esa cara."""
    en_postura = matrices(prenda, rig)
    p = {i: en_postura[i] @ prenda.data.vertices[i].co for i, (cara, _) in enumerate(saco) if abs(cara) > 0.6}
    vecinos = {i: [] for i in p}
    for e in prenda.data.edges:
        a, b = e.vertices
        if a in p and b in p:
            vecinos[a].append(b)
            vecinos[b].append(a)
    for _ in range(16):
        arboles = {}
        for signo in (1, -1):
            suyos = [i for i in p if saco[i][0] * signo > 0]
            arbol = kdtree.KDTree(len(suyos))
            for i in suyos:
                arbol.insert(p[i], i)
            arbol.balance()
            arboles[signo] = arbol
        falta = {}
        for i, q in p.items():
            signo = 1 if saco[i][0] > 0 else -1
            otro = arboles[-signo].find(q)[0]
            if otro and (otro - q).length < 0.08:
                falta[i] = max(hueco - (q - otro).dot(saco[i][1]) * signo, 0) * 0.55
        for _ in range(3):
            falta = {i: max(f, sum(falta.get(k, 0) for k in vecinos[i]) / max(len(vecinos[i]), 1)) for i, f in falta.items()}
        for i, f in falta.items():
            p[i] += saco[i][1] * (min(f, 0.02) * (1 if saco[i][0] > 0 else -1))
    for i, q in p.items():
        prenda.data.vertices[i].co = en_postura[i].inverted_safe() @ q
    prenda.data.update()


def estirar_esquinas(prenda, antes, borde, falda, desde=0.36):
    """El bajo queda a nivel, y las esquinas del delantero, que se enroscan al caer, conservan
    la forma que tenían `antes`, llevadas a donde ha quedado el borde algo más arriba."""
    vs = prenda.data.vertices
    vecinos = {}
    for e in prenda.data.edges:
        a, b = e.vertices
        if max(antes[a].z, antes[b].z) < desde + 0.10:
            vecinos.setdefault(a, []).append(b)
            vecinos.setdefault(b, []).append(a)
    for s in (1, -1):
        lado = [i for i in borde if antes[i].x * s > 0]
        ancla = min(lado, key=lambda i: abs(antes[i].z - desde))
        salto = vs[ancla].co - antes[ancla]
        bajos = [i for i in lado if antes[i].z < desde + 0.10]
        arbol = kdtree.KDTree(len(bajos))
        for i in bajos:
            arbol.insert(antes[i], i)
        arbol.balance()
        for i in vecinos:
            q = antes[i]
            if q.x * s <= 0 and q.x != 0:
                continue
            alto = suave(desde + 0.06, desde - 0.16, q.z)
            peso = alto * suave(0.24, 0.05, arbol.find(q)[2])
            p = vs[i].co.lerp(Vector((q.x + salto.x, q.y + salto.y, vs[i].co.z)), peso)
            p.z += (q.z - p.z) * alto
            vs[i].co = p
    # Siempre por fuera de la falda, sin saltos entre un vértice y el de al lado.
    eje = lambda p: Vector((0, -0.03, p.z))
    falta = {}
    for i in vecinos:
        p = vs[i].co
        rumbo = (p - eje(p)).normalized()
        toca = [q for q in (falda.ray_cast(eje(p) + rumbo * 0.8 + Vector((0, 0, h)), -rumbo, 0.8)[0] for h in (0, 0.025)) if q]
        falta[i] = max([math.hypot(q.x, q.y + 0.03) + 0.010 - (p - eje(p)).length for q in toca] + [0]) * suave(desde + 0.10, desde, antes[i].z)
    for _ in range(12):
        falta = {i: max(f, sum(falta[k] for k in vecinos[i]) / len(vecinos[i])) for i, f in falta.items()}
    for i, f in falta.items():
        p = vs[i].co
        vs[i].co = p + (p - eje(p)).normalized() * f
    prenda.data.update()


def alisar_bocas(prenda, saco, rondas=8):
    """El canto de la boca de las mangas, sin nudos ni mordiscos."""
    bm = bmesh.new()
    bm.from_mesh(prenda.data)
    bm.verts.ensure_lookup_table()
    canto = [w for w in bm.verts if saco[w.index][1].length and abs(w.co.x) > 0.25 and any(e.is_boundary for e in w.link_edges)]
    anillo = {w for w in canto}
    for _ in range(4):
        anillo |= {e.other_vert(w) for w in anillo for e in w.link_edges}
    for _ in range(rondas):
        nuevos = {}
        for w in anillo:
            junto = [e.other_vert(w).co for e in w.link_edges if e.is_boundary or not w.is_boundary]
            nuevos[w] = w.co.lerp(sum(junto, Vector()) / len(junto), 0.5)
        for w, p in nuevos.items():
            w.co = p
    bm.to_mesh(prenda.data)
    bm.free()
    prenda.data.update()


def orilla(malla, bajo):
    """Vértices del borde abierto (delante y cuello), en orden y sin el bajo."""
    bm = bmesh.new()
    bm.from_mesh(malla)
    bm.verts.ensure_lookup_table()
    vecinos = {}
    for e in bm.edges:
        if e.is_boundary:
            a, b = (w.index for w in e.verts)
            vecinos.setdefault(a, []).append(b)
            vecinos.setdefault(b, []).append(a)
    alto = max((i for i in vecinos if abs(bm.verts[i].co.x) < 0.1), key=lambda i: bm.verts[i].co.z)
    lados = []
    for sigue in vecinos[alto]:
        antes, ahora, lado = alto, sigue, []
        while bm.verts[ahora].co.z > bajo + 1e-3 and len(lado) < 2000:
            lado.append(ahora)
            antes, ahora = ahora, next(k for k in vecinos[ahora] if k != antes)
        lado.append(ahora)
        lados.append(lado)
    bm.free()
    return lados[0][::-1] + [alto] + lados[1]


def ribete(prenda, rig, cadena, tela, nombre, ancho=0.050, pasos=220, columnas=7):
    """Banda cosida a la orilla: sigue exactamente la caída de la tela."""
    datos = prenda.data
    giros = matrices(prenda, rig)  # Se trabaja en la postura: ahí es donde debe caer recta.
    for w, m in zip(datos.vertices, giros):
        w.co = m @ w.co
    antes = np.array([datos.vertices[i].co for i in cadena])
    p = antes.copy()
    delante = suave(1.41, 1.33, p[:, 2])[:, None]  # En el cuello, solo lo justo.
    for k in range(400):
        peso = 1.0 if k < 50 else delante[1:-1]
        p[1:-1] += ((p[:-2] + p[2:]) / 2 - p[1:-1]) * 0.5 * peso
    mueve = p - antes
    for w in datos.vertices:  # La tela de al lado acompaña al borde.
        d = np.linalg.norm(antes - np.array(w.co), axis=1)
        k = int(d.argmin())
        if d[k] < 0.09:
            w.co += Vector(mueve[k]) * float(suave(0.09, 0.0, d[k]))
    datos.update()
    vecinos = {i: [] for i in cadena}
    for e in datos.edges:
        a, b = e.vertices
        if a in vecinos and b not in vecinos:
            vecinos[a].append(b)
        elif b in vecinos and a not in vecinos:
            vecinos[b].append(a)
    p = [datos.vertices[i].co.copy() for i in cadena]
    dentro = []
    for k, i in enumerate(cadena):
        eje = (p[min(k + 1, len(p) - 1)] - p[max(k - 1, 0)]).normalized()
        d = sum((datos.vertices[j].co - p[k] for j in vecinos[i]), Vector())
        dentro.append((d - eje * d.dot(eje)).normalized() if d.length > 1e-6 else Vector())
    for _ in range(80):
        dentro = [(dentro[max(k - 1, 0)] + dentro[k] * 2 + dentro[min(k + 1, len(p) - 1)]).normalized() for k in range(len(p))]
    linea, largo = v.curva(p, pasos)
    superficie = v.arbol(prenda)
    filas, cerca = [], []
    for q in linea:
        k = min(range(len(p)), key=lambda k: (p[k] - q).length_squared)
        fila = []
        for j in range(columnas):
            u = j / (columnas - 1)
            pie, normal, _, _ = superficie.find_nearest(q + dentro[k] * ancho * u)
            fila.append(pie + normal * (0.0050 - 0.0035 * abs(2 * u - 1) ** 5) - dentro[k] * (0.003 if j == 0 else 0))
            cerca.append(cadena[k])
        filas.append(fila)
    for vuelta in range(4):  # Se plancha a lo largo y se saca donde la tela la atraviese.
        for _ in range(25 if vuelta == 0 else 4):
            for i in range(1, pasos - 1):
                filas[i] = [(a + 2 * b + c) / 4 for a, b, c in zip(filas[i - 1], filas[i], filas[i + 1])]
        for fila in filas:
            for j, q in enumerate(fila):
                pie, normal, _, _ = superficie.find_nearest(q)
                falta = (0.0015 if j == columnas - 1 else 0.0045) - (q - pie).dot(normal)
                if falta > 0:
                    fila[j] = q + normal * falta
    # Último planchado. Se apoya con una separación suavizada: hacerlo fila a fila deja rayas.
    for _ in range(14):
        for i in range(1, pasos - 1):
            filas[i] = [(a + 2 * b + c) / 4 for a, b, c in zip(filas[i - 1], filas[i], filas[i + 1])]
    falta, hacia = np.zeros((pasos, columnas)), np.zeros((pasos, columnas, 3))
    for i, fila in enumerate(filas[:pasos]):
        for j, q in enumerate(fila):
            pie, normal, _, _ = superficie.find_nearest(q)
            falta[i, j] = np.clip(0.004 - (q - pie).dot(normal), 0, 0.012)
            hacia[i, j] = normal
    falta = np.max([np.roll(falta, k, 0) for k in range(-5, 6)], 0).max(1, keepdims=True)
    for _ in range(40):
        falta[1:-1] = (falta[:-2] + 2 * falta[1:-1] + falta[2:]) / 4
        hacia[1:-1] = (hacia[:-2] + 2 * hacia[1:-1] + hacia[2:]) / 4
    for i, fila in enumerate(filas[:pasos]):
        for j in range(columnas):
            fila[j] = fila[j] + Vector(hacia[i, j]) * float(falta[i, 0])
    for w, m in zip(datos.vertices, giros):
        w.co = m.inverted_safe() @ w.co
    datos.update()
    vs, caras, uvs, indices = v.rejilla(filas, lambda i, j: (i / pasos, j / columnas), False, lambda i, j: 0)
    grupos = {g.index: g.name.replace(v.H, "") for g in prenda.vertex_groups}
    pesos = [{grupos[g.group]: g.weight for g in datos.vertices[k].groups if g.weight > 0} for k in cerca]
    vs = [giros[k].inverted_safe() @ p for k, p in zip(cerca, vs)]
    objeto = v.crear(nombre, rig, vs, caras, uvs, [tela], indices, pesos)
    return objeto


# --- Arrugas pintadas -----------------------------------------------------------

NUBES = 0.42  # Metros que ocupa el dibujo de nubes antes de repetirse.
LADO = int(os.environ.get("ROPA_LADO", 2048))


def editar(objetos, *pasos):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objetos:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objetos[0]
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.select_all(action="SELECT")
    for paso in pasos:
        paso()
    bpy.ops.object.mode_set(mode="OBJECT")


def preparar(prenda):
    """Antes de arrugar: patrón sobre la tela lisa y sitio original de cada punto."""
    prenda.data.uv_layers.active.name = "UVMap"
    ajustes = bpy.context.scene.tool_settings
    ajustes.use_uv_select_sync = True

    def separar():
        """Los trozos que caen unos sobre otros en el patrón se despliegan aparte: si no, comparten pintura."""
        for angulo in (45, 25, 12):
            bpy.ops.mesh.select_mode(type="FACE")
            bpy.ops.mesh.select_all(action="DESELECT")
            bpy.ops.uv.select_overlap()
            encima = bmesh.from_edit_mesh(prenda.data)
            cuantas = sum(f.select for f in encima.faces)
            print(f"PATRON {prenda.name}: {cuantas} caras encimadas")
            if not cuantas:
                break
            bpy.ops.uv.smart_project(angle_limit=math.radians(angulo), island_margin=0.0)
            # Fuera del resto, para que la siguiente vuelta solo vea los solapes que queden entre ellas.
            capa = encima.loops.layers.uv.active
            for f in encima.faces:
                if f.select:
                    for bucle in f.loops:
                        bucle[capa].uv.x += 100 / angulo
            bmesh.update_edit_mesh(prenda.data)
        bpy.ops.mesh.select_all(action="SELECT")

    editar([prenda], lambda: bpy.ops.uv.smart_project(angle_limit=math.radians(80), island_margin=0.0), separar)
    marcar_reposo(prenda)


def marcar_reposo(prenda):
    a = prenda.data.color_attributes.new("reposo", "FLOAT_COLOR", "POINT")
    for w in prenda.data.vertices:
        a.data[w.index].color = (*(w.co * 0.25 + Vector((0.5, 0.5, 0.5))), 1)


def por_rejilla(prenda, columnas):
    """Patrón de las piezas tejidas en filas: un rectángulo."""
    capa = prenda.data.uv_layers.active
    capa.name = "UVMap"
    p = prenda.data.vertices
    prenda["columnas"] = columnas
    n = len(p)
    filas, centro = n // columnas, columnas // 2  # De media: en los extremos la pieza puede estar encogida.
    ancho = sum((p[i * columnas + 1].co - p[i * columnas].co).length for i in range(filas)) / filas
    alto = sum((p[(i + 1) * columnas + centro].co - p[i * columnas + centro].co).length for i in range(filas - 1)) / (filas - 1)
    for bucle in prenda.data.loops:
        i, j = divmod(bucle.vertex_index, columnas)
        capa.data[bucle.index].uv = (j * ancho, i * alto)


def bordar_tira(prenda, columnas, mat):
    """Viste una banda con la tira de bordado, a su tamaño real."""
    p, filas = prenda.data.vertices, len(prenda.data.vertices) // columnas
    paso = [(p[(i + 1) * columnas + columnas // 2].co - p[i * columnas + columnas // 2].co).length for i in range(filas - 1)]
    largo = np.r_[0, np.cumsum(paso)] / bordado.PERIODO
    capa = prenda.data.uv_layers.active
    for bucle in prenda.data.loops:
        i, j = divmod(bucle.vertex_index, columnas)
        capa.data[bucle.index].uv = (0.5 * (0.012 + 0.976 * j / (columnas - 1)), largo[i])
    prenda.data.materials.clear()
    prenda.data.materials.append(mat)


def ruido(x, y, semilla):
    """Ruido suave de -1 a 1."""
    tabla = np.random.default_rng(semilla).uniform(-1, 1, (256, 256)).astype(np.float32)
    a, b = np.floor(x).astype(int), np.floor(y).astype(int)
    f, g = x - a, y - b
    f, g = f * f * f * (f * (6 * f - 15) + 10), g * g * g * (g * (6 * g - 15) + 10)
    t = lambda i, j: tabla[(a + i) & 255, (b + j) & 255]
    return (t(0, 0) * (1 - f) + t(1, 0) * f) * (1 - g) + (t(0, 1) * (1 - f) + t(1, 1) * f) * g


def pliegue(x, y, semilla):
    """Lomos blandos separados por surcos finos, como dobla una tela."""
    n = 0.75 * ruido(x, y, semilla) + 0.35 * ruido(2.3 * x + 7, 1.7 * y + 3, semilla + 1)
    return np.clip(1.5 * n, -1, 1) * 0.7 - 0.75 * np.clip(1 - np.abs(n) / 0.16, 0, 1) ** 2 * (0.5 + 0.5 * ruido(3 * y + 5, x, semilla + 2))


def suave(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


# Pliegues del pecho, calcados de las líneas que marcó el usuario sobre el dibujo: por dónde
# pasan (x, z), ancho y hondura. Nacen junto a la faja, que es donde la tela se recoge y más
# se marcan, y se desvanecen al subir. Se calcaron con su ángulo real: no estirarlos a lo ancho.
TRAZOS = (
    # A su izquierda, en abanico: el primero casi tumbado y los demás cada vez más de pie.
    (((-0.027, 1.123), (0.018, 1.1255), (0.061, 1.141), (0.095, 1.166)), 0.0075, 0.0017),
    (((-0.020, 1.144), (0.004, 1.146), (0.046, 1.1675), (0.081, 1.202)), 0.0085, 0.0019),
    (((-0.018, 1.149), (0.019, 1.1745), (0.056, 1.220), (0.084, 1.258)), 0.0090, 0.0018),
    (((-0.003, 1.177), (0.009, 1.183), (0.047, 1.246), (0.076, 1.300), (0.095, 1.356)), 0.0090, 0.0016),
    (((0.037, 1.232), (0.055, 1.2655), (0.072, 1.3145), (0.086, 1.367)), 0.0080, 0.0011),
    # Frunces cortos que salen de la faja.
    (((0.074, 1.122), (0.081, 1.150), (0.084, 1.185)), 0.0060, 0.0011),
    # A su derecha, cortos y empinados, del cruce hacia arriba.
    (((-0.045, 1.215), (-0.060, 1.260), (-0.074, 1.318)), 0.0075, 0.0015),
    (((-0.060, 1.183), (-0.078, 1.232), (-0.093, 1.288)), 0.0080, 0.0017),
    (((-0.074, 1.152), (-0.095, 1.184), (-0.112, 1.216)), 0.0075, 0.0015),
)


def trazo(x, z, puntos, ancho, hondo):
    """Altura de un pliegue: surco por debajo, lomo blando por encima y puntas que se afinan."""
    linea, _ = v.curva([Vector((a, 0, b)) for a, b in puntos], 48)
    linea = np.array([(q.x, q.z) for q in linea])
    d2 = (x[:, None] - linea[:, 0]) ** 2 + (z[:, None] - linea[:, 1]) ** 2
    k = d2.argmin(1)
    tangente = np.gradient(linea, axis=0)
    tangente /= np.linalg.norm(tangente, axis=1)[:, None]
    sentido = -1 if linea[-1, 0] < linea[0, 0] else 1  # El lomo siempre queda por arriba.
    tangente *= sentido
    # El pie exacto sobre la curva, entre punto y punto: sin esto el pliegue sale a escalones.
    paso = np.linalg.norm(np.diff(linea, axis=0), axis=1).mean()
    for _ in range(2):
        i = np.clip(np.floor(k).astype(int), 0, len(linea) - 2)
        r = (k - i)[:, None]
        pie, tg = linea[i] * (1 - r) + linea[i + 1] * r, tangente[i] * (1 - r) + tangente[i + 1] * r
        avanza = ((x - pie[:, 0]) * tg[:, 0] + (z - pie[:, 1]) * tg[:, 1]) * sentido / paso
        k = np.clip(k + np.clip(avanza, -1, 1), 0, len(linea) - 1)
    i = np.clip(np.floor(k).astype(int), 0, len(linea) - 2)
    r = (k - i)[:, None]
    pie, tg = linea[i] * (1 - r) + linea[i + 1] * r, tangente[i] * (1 - r) + tangente[i + 1] * r
    t = k / (len(linea) - 1)
    rx, rz = x - pie[:, 0], z - pie[:, 1]
    lado = rz * tg[:, 0] - rx * tg[:, 1]
    fuera = rx * tg[:, 0] + rz * tg[:, 1]  # Más allá de las puntas.
    vive = suave(0, 0.10, t) * (1 - t) ** 1.2 * np.exp(-(fuera / 0.010) ** 2)
    w = ancho * (0.80 + 0.75 * t)  # Se abre al deshacerse.
    surco = np.exp(-(lado / (0.62 * w)) ** 2)
    lomo = np.exp(-((lado - 1.55 * w) / (1.25 * w)) ** 2)
    return hondo * vive * (0.80 * lomo - surco)


def alrededor(vuelta, veces, y, semilla):
    """Pliegues repartidos por la vuelta del cuerpo, sin costura en la espalda."""
    otra = vuelta - np.sign(vuelta) * 2 * np.pi
    w = 0.5 * suave(2.3, np.pi, np.abs(vuelta))
    return pliegue(vuelta * veces, y, semilla) * (1 - w) + pliegue(otra * veces, y, semilla) * w


MANTO, TUNICA, FALDA, BANDA, BLANCO, FAJA = range(6)


def arrugas(P, pieza, rig, finas=True):
    """Altura, en metros, de las arrugas finas en cada punto de la tela lisa."""
    x, y, z = P.T
    h = np.zeros(len(P), np.float32)
    vuelta = np.arctan2(x, -(y + 0.03))
    delante = suave(0.02, -0.04, y)
    manto, tunica, falda, banda, blanco = (pieza == k for k in range(5))  # El manto se arruga solo, al simularlo.
    tronco = suave(0.23, 0.17, np.abs(x)) + (z < 1.0)
    tronco = np.clip(tronco, 0, 1)
    for s, lado in ((1, "Left"), (-1, "Right")):
        hombro, codo, muneca = (np.array(v.hueso(rig, lado + n)) for n in ("Arm", "ForeArm", "Hand"))
        eje = (muneca - codo) / np.linalg.norm(muneca - codo)
        abajo = np.array([0, 0, -1.0]) + eje * eje[2]
        abajo /= np.linalg.norm(abajo)
        r = P - codo
        u, w = r @ eje, r @ abajo
        lejos, angulo = np.hypot(u, w), np.arctan2(w, u)
        manga = (1 - tronco) * (x * s > 0)
        cara = np.where(y > codo[1], 11.0, 0.0)
        # En la manga estrecha, anillos alrededor del codo y tela recogida en el puño.
        gira = np.arctan2(r @ np.cross(eje, abajo), w)
        h += tunica * manga * (0.0022 * np.exp(-(u / 0.10) ** 2) * pliegue(u * 38 + 1.2 * np.sin(gira), gira * 0.9, 40 + s)
                               + 0.0016 * suave(0.08, 0.16, u) * pliegue(u * 30 + 1.0 * np.sin(gira + 1), gira * 0.8, 44 + s))
        # De la axila, radios hacia el pecho y la espalda.
        q = P - np.array([0.165 * s, 0, 1.335])
        d, a = np.hypot(q[:, 0], q[:, 2]), np.arctan2(q[:, 2], q[:, 0] * s)
        h += tunica * (1 - delante) * 0.0022 * np.exp(-(d / 0.13) ** 2) * suave(0.01, 0.05, d) * pliegue(a * 3.4 + cara, d * 5, 50 + s)
    # El pecho de la túnica no lleva ruido: sus pliegues están dibujados uno a uno.
    pecho = np.flatnonzero(tunica & (tronco > 0.01) & (delante > 0.01))
    for puntos, ancho, hondo in TRAZOS:
        h[pecho] += (trazo(x[pecho], z[pecho], puntos, ancho, hondo) * tronco[pecho] * delante[pecho]).astype(np.float32)
    detras = 1 - delante
    h += tunica * tronco * detras * 0.0040 * np.exp(-((z - 1.15) / 0.07) ** 2) * pliegue(z * 34 + 3 * np.abs(x), x * 9, 63)
    # Faldas: fruncido bajo la faja que se funde en caídas largas.
    h += falda * (0.0024 * np.exp(-np.clip(1.05 - z, 0, 2) / 0.13) * alrededor(vuelta, 9, z * 4, 70)
                  + 0.0034 * suave(1.03, 0.75, z) * alrededor(vuelta + 0.055 * np.sin(5 * z), 4.5, z * 1.1, 72)
                  + 0.0022 * suave(0.35, 0.06, z) * alrededor(vuelta, 6, z * 7, 74))
    h += blanco * 0.0012 * alrededor(vuelta, 9, z * 14, 90) + banda * 0.0008 * pliegue(z * 13 + x * 9, x * 12, 92)
    if finas:
        h += np.where(tunica | manto, 0.00010, 0.00030) * (ruido(x * 26 + y * 17, z * 26 - y * 11, 95) + 0.5 * ruido(x * 60 - y * 41, z * 60 + y * 23, 96))
    return h


def modelar(prenda, clase, rig, banda=None, fuerza=2.2):
    """Los pliegues grandes, con volumen: malla el doble de fina y desplazada."""
    bm = bmesh.new()
    bm.from_mesh(prenda.data)
    bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=1, use_grid_fill=True)
    for _ in range(2):
        bmesh.ops.smooth_vert(bm, verts=[w for w in bm.verts if not w.is_boundary], factor=0.5,
                              use_axis_x=True, use_axis_y=True, use_axis_z=True)
    bm.normal_update()
    capa = bm.verts.layers.float_color["reposo"]
    sitio = np.array([w[capa][:3] for w in bm.verts], np.float64)
    h = arrugas((sitio - 0.5) * 4, np.full(len(sitio), clase), rig, finas=False)
    cosida = v.arbol(banda) if banda else None
    for w, alto in zip(bm.verts, h):
        libre = 0 if w.is_boundary else 1
        if cosida:  # Bajo el ribete la tela va lisa.
            libre *= v.suave(0.018, 0.055, cosida.find_nearest(w.co)[3])
        w.co += w.normal * max(float(alto) * fuerza, -0.004) * libre
    bm.to_mesh(prenda.data)
    bm.free()
    prenda.data.update()


def meter_bajo(prenda, banda):
    """Mete por dentro la tela que tapa el ribete, para que no asome a través."""
    cosida = v.arbol(banda)
    bm = bmesh.new()
    bm.from_mesh(prenda.data)
    # Bajo la banda va hundida, y pasado su filo vuelve poco a poco a su sitio.
    for w in bm.verts:
        pie, normal, _, lejos = cosida.find_nearest(w.co, 0.030)
        if pie:
            if normal.dot(pie - Vector((0, -0.03, pie.z - 0.08))) < 0:
                normal = -normal
            alto = (w.co - pie).dot(normal)
            aparte = math.sqrt(max(lejos * lejos - alto * alto, 0))
            sobra = alto + 0.0025 - 0.45 * aparte
            if sobra > 0:
                w.co -= normal * sobra
    # Los rotos pequeños (axilas) se cierran.
    bmesh.ops.holes_fill(bm, edges=[e for e in bm.edges if e.is_boundary], sides=14)
    for f in bm.faces:
        f.smooth = True
    bm.to_mesh(prenda.data)
    bm.free()


def podar(prendas, tapan, anillos=3):
    """Borra la tela que no se ve desde ningún sitio: menos polígonos, más textura para el
    resto y nada que pueda asomar a través de otra prenda."""
    junta = bmesh.new()
    copias = {o: copia_en_postura(o, "poda") for o in {*prendas, *tapan}}
    for c in copias.values():
        junta.from_mesh(c.data)
    todo = v.BVHTree.FromBMesh(junta)
    junta.free()
    # Direcciones repartidas por la esfera; desde muy abajo no mira nadie.
    miradas = []
    for k in range(150):
        z = 1 - (2 * k + 1) / 150
        r, a = math.sqrt(1 - z * z), k * math.pi * (3 - math.sqrt(5))
        if z > -0.35:
            miradas.append(Vector((r * math.cos(a), r * math.sin(a), z)))
    for o in prendas:
        malla = copias[o].data
        vistas = set()
        for cara in malla.polygons:
            n, q = cara.normal, cara.center
            for d in miradas:
                lado = d.dot(n)
                if abs(lado) > 0.08 and todo.ray_cast(q + n * math.copysign(0.0006, lado), d, 3)[0] is None:
                    vistas.add(cara.index)
                    break
        bm = bmesh.new()
        bm.from_mesh(o.data)
        bm.faces.ensure_lookup_table()
        quedan = {bm.faces[i] for i in vistas}
        for _ in range(anillos):
            quedan |= {g for f in quedan for w in f.verts for g in w.link_faces}
        antes = len(bm.faces)
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if f not in quedan], context="FACES")
        print(f"PODA {o.name}: {antes} -> {len(bm.faces)} caras")
        bm.to_mesh(o.data)
        bm.free()
        o.data.update()
    for c in copias.values():
        malla = c.data
        bpy.data.objects.remove(c, do_unlink=True)
        bpy.data.meshes.remove(malla)


def curvatura(objeto):
    """De -1 (surco) a 1 (lomo), con la tela en su postura."""
    dep = bpy.context.evaluated_depsgraph_get()
    malla = objeto.evaluated_get(dep).data
    n = len(malla.vertices)
    p, normal, aristas = np.empty(n * 3, np.float32), np.empty(n * 3, np.float32), np.empty(len(malla.edges) * 2, np.int32)
    malla.vertices.foreach_get("co", p)
    malla.vertices.foreach_get("normal", normal)
    malla.edges.foreach_get("vertices", aristas)
    p, normal, (a, b) = p.reshape(-1, 3), normal.reshape(-1, 3), aristas.reshape(-1, 2).T
    cuantos = np.maximum(np.bincount(np.r_[a, b], minlength=n), 1)
    d = p[a] - p[b]
    largo2 = np.maximum((d * d).sum(1), 1e-8)
    c = (np.bincount(a, (d * normal[a]).sum(1) / largo2, n) + np.bincount(b, (-d * normal[b]).sum(1) / largo2, n)) / cuantos
    for _ in range(3):
        c = 0.5 * c + 0.5 * (np.bincount(a, c[b], n) + np.bincount(b, c[a], n)) / cuantos
    return np.clip(c / 14, -1, 1)


def pintar(piezas, rig, nombre="tunica-ropa"):
    """Une las piezas y hornea sus dos texturas: color con luces y sombras, y relieve.

    `piezas` es una lista de (objeto, clase, color)."""
    objetos = [o for o, _, _ in piezas]
    for o in objetos:  # El derecho de la tela, hacia fuera.
        fuera = sum((c.center - Vector((0, -0.03, c.center.z))).dot(c.normal) * c.area for c in o.data.polygons)
        if fuera < 0:
            o.data.flip_normals()
    mat = v.material("ropa", None, 0.74)
    for o, clase, color in piezas:
        if "reposo" not in o.data.color_attributes:
            marcar_reposo(o)
        surco = curvatura(o)
        # Dónde cae cada punto en el dibujo tejido: por la vuelta del cuerpo o de lado en las mangas.
        mangas = {g.index for g in o.vertex_groups if "Arm" in g.name}
        dibujo = o.data.color_attributes.new("dibujo", "FLOAT_COLOR", "POINT")
        for w in o.data.vertices:
            en_manga = sum(g.weight for g in w.groups if g.group in mangas) > 0.5
            ancho = w.co.x if en_manga else math.atan2(w.co.x, -(w.co.y + 0.03)) * 0.24
            dibujo.data[w.index].color = (ancho * 0.25 + 0.5, w.co.z * 0.25 + 0.5, 0, 1)
        zona = o.data.color_attributes.new("zona", "FLOAT_COLOR", "POINT")
        tinte = o.data.color_attributes.new("tinte", "FLOAT_COLOR", "POINT")
        columnas = o.get("columnas", 0) if clase == BANDA else 0
        for i in range(len(o.data.vertices)):
            filo = 1.0 if columnas and i % columnas in (0, columnas - 1) else 0.0
            zona.data[i].color = (surco[i] * 0.5 + 0.5, clase / 8, filo, 1)
            tinte.data[i].color = (*(color[i] if isinstance(color, list) else color), 1)
        o.data.materials.clear()
        o.data.materials.append(mat)
        o.data.polygons.foreach_set("material_index", [0] * len(o.data.polygons))
    editar(objetos, bpy.ops.uv.average_islands_scale, lambda: bpy.ops.uv.pack_islands(margin=0.003, rotate=True))
    with bpy.context.temp_override(active_object=objetos[0], object=objetos[0], selected_editable_objects=objetos):
        bpy.ops.object.join()
    ropa = objetos[0]
    ropa.name = nombre
    bpy.ops.object.select_all(action="DESELECT")
    ropa.select_set(True)
    bpy.context.view_layer.objects.active = ropa

    nodos, enlaces = mat.node_tree.nodes, mat.node_tree.links
    bsdf = next(n for n in nodos if n.type == "BSDF_PRINCIPLED")
    salida = next(n for n in nodos if n.type == "OUTPUT_MATERIAL")
    emite = nodos.new("ShaderNodeEmission")
    escena = bpy.context.scene
    escena.render.engine = "CYCLES"

    def cocer(tipo, enchufe=None, muestras=1, destino=None):
        escena.cycles.samples = muestras
        img = destino or bpy.data.images.new("cocer", LADO, LADO, float_buffer=True)
        if not destino:
            img.colorspace_settings.name = "Non-Color"
        n = nodos.new("ShaderNodeTexImage")
        n.image = img
        nodos.active = n
        if enchufe:
            enlaces.new(enchufe, emite.inputs[0])
        enlaces.new((emite if enchufe else bsdf).outputs[0], salida.inputs[0])
        bpy.ops.object.bake(type=tipo, margin=12)
        if destino:
            return n
        nodos.remove(n)
        p = np.empty(LADO * LADO * 4, np.float32)
        img.pixels.foreach_get(p)
        bpy.data.images.remove(img)
        return p.reshape(LADO, LADO, 4)

    def atributo(cual):
        n = nodos.new("ShaderNodeAttribute")
        n.attribute_name = cual
        return n.outputs["Color"]

    sitio, zona, tinte, dibujo = (cocer("EMIT", atributo(n)) for n in ("reposo", "zona", "tinte", "dibujo"))
    oclusion = nodos.new("ShaderNodeAmbientOcclusion")
    oclusion.inputs["Distance"].default_value = 0.16
    oclusion.samples = 16
    sombra = cocer("EMIT", oclusion.outputs["AO"], 6)[..., 0]
    lleno = sitio[..., 3] > 0.5
    altura = np.zeros((LADO, LADO), np.float32)
    P = (sitio[lleno][:, :3] - 0.5) * 4
    altura[lleno] = arrugas(P, np.rint(zona[lleno][:, 1] * 8).astype(int), rig)

    # El color: lomos más claros, surcos fríos y oscuros, y la sombra que da una prenda a otra.
    lomo = np.clip(altura / 0.0026, -1, 1) * 0.85 + (zona[..., 0] * 2 - 1) * np.where(np.rint(zona[..., 1] * 8) == TUNICA, 0.15, 0.62)
    claro, hondo = np.clip(lomo, 0, 1)[..., None], np.clip(-lomo, 0, 1)[..., None]
    color = tinte[..., :3] * (1 + 0.20 * claro * np.array([1.05, 1.0, 0.94]))
    # En la tela oscura el surco se marca más, o no se vería.
    oscura = (np.rint(zona[..., 1] * 8) == TUNICA)[..., None]
    color *= 1 - hondo * np.where(oscura, np.array([0.46, 0.46, 0.38]), np.array([0.44, 0.42, 0.30]))
    color *= 1 - (1 - np.clip(sombra * 1.12, 0, 1))[..., None] * np.array([0.62, 0.62, 0.50])
    color *= 1 - 0.50 * suave(0.72, 0.95, zona[..., 2])[..., None]  # Filo de los cuellos.
    azar = np.random.default_rng(8)
    color *= azar.normal(1, 0.010, (LADO, 1, 1)) * azar.normal(1, 0.010, (1, LADO, 1)) * azar.normal(1, 0.035, (LADO, LADO, 1))
    # Nubes tejidas en el manto: el mismo hilo, pero más liso, y por eso brilla distinto.
    clase = np.rint(zona[..., 1] * 8)
    motivo = bordado.nubes()
    a, b = ((dibujo[..., k] - 0.5) * 4 / NUBES * motivo.shape[0] for k in (0, 1))
    nube = motivo[-b.astype(int) % motivo.shape[0], a.astype(int) % motivo.shape[1]] * ((clase == MANTO) & lleno)
    color *= 1 + 0.11 * nube[..., None]
    altura += 0.00022 * nube
    rugosidad = np.select([clase == BLANCO, clase == MANTO], [0.86, 0.66 - 0.20 * nube], 0.74) + 0.05 * hondo[..., 0] - 0.04 * claro[..., 0]
    img = v.imagen("ropa", np.clip(color, 0, 1).astype(np.float32))

    alto = bpy.data.images.new("altura", LADO, LADO, float_buffer=True)
    alto.colorspace_settings.name = "Non-Color"
    alto.pixels.foreach_set(np.dstack([altura] * 3 + [np.ones_like(altura)]).ravel())
    n_alto = nodos.new("ShaderNodeTexImage")
    n_alto.image = alto
    bulto = nodos.new("ShaderNodeBump")
    bulto.inputs["Distance"].default_value = 1.0
    enlaces.new(n_alto.outputs[0], bulto.inputs["Height"])
    enlaces.new(bulto.outputs[0], bsdf.inputs["Normal"])
    relieve = bpy.data.images.new("ropa-relieve", LADO, LADO)
    relieve.colorspace_settings.name = "Non-Color"
    n_relieve = cocer("NORMAL", None, 2, relieve)
    relieve.pack()

    enlaces.new(bsdf.outputs[0], salida.inputs[0])
    for n in list(nodos):
        if n not in (bsdf, salida, n_relieve):
            nodos.remove(n)
    n_color = nodos.new("ShaderNodeTexImage")
    n_color.image = img
    enlaces.new(n_color.outputs[0], bsdf.inputs["Base Color"])
    mapa = nodos.new("ShaderNodeNormalMap")
    enlaces.new(n_relieve.outputs[0], mapa.inputs["Color"])
    enlaces.new(mapa.outputs[0], bsdf.inputs["Normal"])
    bordado.capas(mat, None, bordado.imagen_datos("ropa-datos", np.dstack([np.ones_like(rugosidad), rugosidad, np.zeros_like(rugosidad)])))
    for n in ("reposo", "zona", "tinte", "dibujo"):
        ropa.data.color_attributes.remove(ropa.data.color_attributes[n])
    return ropa
