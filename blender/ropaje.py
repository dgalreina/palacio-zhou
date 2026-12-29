"""La ropa del joven de la corte, en una sola pieza que parecen tres prendas.

Es un paño largo cortado como el hanfu de ella (ropa.py): se pone con los brazos abiertos y se deja caer, y las
arrugas salen de ahí. Luego se divide por el dibujo del patrón: la franja de delante hace de túnica, con su cuello
cruzado, su faja y su bajo blanco; el resto hace de manto. La túnica se hunde un poco y el borde del manto da la
vuelta; por debajo de él, la túnica sigue con el mismo paño, así que ninguna capa atraviesa a otra."""
import json
import math
import os

import bmesh
import bpy
import numpy as np
from mathutils import Quaternion, Vector

import bordado
import ropa
import sedas
import telas
import vestuario as v

NIEBLA, NIEBLA_CLARA = np.array((0.315, 0.343, 0.410)), np.array((0.430, 0.460, 0.525))
TOPO, TOPO_CLARO = np.array((0.118, 0.092, 0.080)), np.array((0.165, 0.132, 0.114))
LINO = (0.70, 0.675, 0.635)
NUBES, ROMBOS = 0.42, 0.16  # Metros que cubre cada dibujo antes de repetirse.
ABRE = 0.092  # Media abertura del manto, en el patrón.
NUCA = (0.074, 0.026)  # Media abertura en los hombros y lo que baja por detrás.
CENEFA, PUNO = 0.050, 0.046  # Lo que miden de ancho los bordados de la orilla y de las mangas.
LARGO, FILAS, VUELO = 1.090, 50, 0.335  # Del talle al suelo.
FRENTE_BAJO = 0.150  # Lo que mide la franja de la túnica, en el bajo, a cada lado.
HUNDE, GROSOR = 0.017, 0.0035
SOLAPA, FORRO = 0.055, 0.024  # Lo que sigue la túnica por debajo del manto y lo que dobla la orilla de este.
FAJA_ALTA, FAJA_BAJA = 1.122, 1.008
FILO = ((0, 0.050, 1.452), (0.047, 0.036, 1.456), (0.067, -0.011, 1.445), (0.058, -0.058, 1.402), (0.034, -0.090, 1.350),
        (0.004, -0.115, 1.292), (-0.036, -0.125, 1.230), (-0.072, -0.120, 1.170), (-0.098, -0.110, 1.110))


# --- Telas ------------------------------------------------------------------


def materiales():
    azar = np.random.default_rng(8)

    def tejido(nombre, dibujo, fondo, claro, contraste, fuerza):
        n = dibujo.shape[0]
        hilo = azar.normal(1, 0.022, (n, 1)) * azar.normal(1, 0.022, (1, n)) * azar.normal(1, 0.03, (n, n))
        d = (dibujo * contraste)[..., None]
        color = ((fondo * (1 - d) + claro * d) * hilo[..., None]).astype(np.float32)
        mat = v.material(nombre, v.imagen(nombre, color), 0.6)
        rugosidad = 0.80 - 0.24 * dibujo
        bordado.capas(mat, bordado.imagen_datos(nombre + "-relieve", bordado.normales(dibujo * 0.9, fuerza)),
                      bordado.imagen_datos(nombre + "-datos", np.dstack([np.ones_like(rugosidad), rugosidad, np.zeros_like(rugosidad)]).astype(np.float32)))
        return mat

    yy, xx = np.mgrid[0:512, 0:512] / 512
    # Rombos dentro de rombos, como en las sedas tejidas de la época.
    a, b = (np.abs(((xx * 4 + s * yy * 2) % 1) - 0.5) for s in (1, -1))
    lejos = np.maximum(a, b)
    rombos = np.maximum(sedas.suave(0.445, 0.475, lejos), 0.8 * sedas.suave(0.035, 0.015, np.abs(lejos - 0.27)))
    mats = {"manto": tejido("manto", bordado.nubes(1024), NIEBLA, NIEBLA_CLARA, 0.85, 0.9),
            "tunica": tejido("tunica", rombos.astype(np.float32), TOPO, TOPO_CLARO, 0.55, 0.8),
            "lino": v.material("lino-blanco", None, 0.85, LINO),
            "liso": v.material("lino-topo", None, 0.62, tuple(float(c) for c in TOPO_CLARO)),
            "bordado": bordado.material()}
    for mat in mats.values():
        sedas.teñible(mat)
    return mats


# --- Corte ------------------------------------------------------------------


def alargar(cuerpo):
    """Devuelve la función que cose al talle el paño que cuelga hasta el suelo, con el doble de columnas."""
    eje = ropa.CENTRO_Y

    def coser(bm, vs, datos, filas, columnas, capa):
        puesto = telas.copia_en_postura(cuerpo, "puesto")
        cuerpo_bvh = v.arbol(puesto)
        bpy.data.objects.remove(puesto, do_unlink=True)
        arco = bm.verts.layers.float_vector["arco"]  # (metros desde el centro, metros desde el hombro)
        for w, (x, t) in zip(vs, datos):
            if w.is_valid:
                w[arco] = (x, abs(t) * (ropa.largo_en(abs(x)) if abs(x) > ropa.COSTADO else ropa.TALLE), 0)
        dentro = [j for j in range(columnas) if abs(datos[j * filas][0]) <= ropa.COSTADO]
        izq, der = (vs[j * filas] for j in (dentro[0] - 1, dentro[-1] + 1))
        delante, detras = [vs[j * filas] for j in dentro], [vs[j * filas + filas - 1] for j in dentro]
        aro = delante + [der] + detras[::-1] + [izq]
        n = len(aro)
        cara = [-1.0] * (len(delante) + 1) + [1.0] * len(detras) + [-1.0]
        # Adónde llega cada columna en el bajo: la franja de delante apenas abre y el vuelo va en el resto.
        medio, giro = len(delante) // 2, []
        paso = [0.0] + list(np.cumsum([(aro[k].co - aro[(k + 1) % n].co).length for k in range(n)]))
        en = lambda k: (paso[k] - paso[medio]) / paso[-1] * 2 * math.pi
        suyo = next(k for k in range(medio, n) if aro[k][capa][0] >= ABRE - 1e-4)
        limite, llega = en(suyo), FRENTE_BAJO / VUELO
        for k in range(n):
            a = (en(k) + math.pi) % (2 * math.pi) - math.pi
            q = abs(a)
            giro.append(math.copysign(q / limite * llega if q <= limite else llega + (q - limite) / (math.pi - limite) * (math.pi - llega), a))
        inicio = [(math.hypot(w.co.x, w.co.y - eje), math.atan2(w.co.x, eje - w.co.y), w.co.z, w[capa][0], c) for w, c in zip(aro, cara)]

        def punto(k, u):
            def uno(k):
                r, a, z, x, _ = inicio[k]
                w = max((u - 0.09) / 0.91, 0)
                b = a + ((giro[k] - a + math.pi) % (2 * math.pi) - math.pi) * w
                r += (VUELO - r) * w
                fuera_ = max(abs(giro[k]) - llega, 0) / (math.pi - llega)  # Nace ya ondulado: ahí caerán los pliegues.
                r += w * (0.034 * math.sin(fuera_ * math.pi * 11 + 0.5 * math.copysign(1, giro[k])) * v.suave(0, 0.08, fuera_)
                          + 0.017 * math.cos(giro[k] / llega * math.pi * 3.5 + 0.7) * v.suave(1.0, 0.8, abs(giro[k]) / llega))
                return Vector((math.sin(b) * r, eje - math.cos(b) * r, z + (0.045 - z) * u)), x
            (p, x), (q, y) = uno(int(k) % n), uno((int(k) + 1) % n)
            return (p, x) if k == int(k) else ((p + q) / 2, (x + y) / 2)

        previa = aro
        for i in range(1, FILAS + 1):
            u, fila = i / FILAS, []
            for k in range(2 * n):
                p, x = punto(k / 2, u)
                w = bm.verts.new(p)
                c = cara[(k // 2) % n] if k % 2 == 0 else (1.0 if cara[(k // 2) % n] > 0 or cara[(k // 2 + 1) % n] > 0 else -1.0)
                w[capa] = (x, c, u)
                fila.append(w)
            for tramo in (range(0, 2 * n), ):  # Metros desde el centro de cada cara, para el dibujo de la tela.
                for origen, sentidos in ((2 * medio, (1, -1)), (2 * (len(delante) + 1 + len(detras) // 2), (1, -1))):
                    for s in sentidos:
                        suma, k = 0.0, origen
                        while True:
                            w = fila[k % (2 * n)]
                            if k != origen and (w[capa][1] > 0) != (fila[origen][capa][1] > 0):
                                break
                            w[arco] = (math.copysign(suma, w[capa][0]), ropa.TALLE + LARGO * u, 0)
                            suma += (fila[(k + s) % (2 * n)].co - w.co).length
                            k += s
            borde = next(abs(w[arco].x) for w in fila if w[capa].y < 0 and abs(w[capa].x - ABRE) < 1e-4)
            for w in fila:
                w[arco].z = abs(w[arco].x) - borde
            for k in range(2 * n):
                j = (k + 1) % (2 * n)
                if i > 1:
                    bm.faces.new((previa[k], previa[j], fila[j], fila[k]))
                elif k % 2 == 0:
                    a, b = previa[k // 2], previa[(k // 2 + 1) % n]
                    bm.faces.new((a, b, fila[k + 1]))
                    bm.faces.new((a, fila[k + 1], fila[k]))
                    bm.faces.new((b, fila[(k + 2) % (2 * n)], fila[k + 1]))
            previa = fila
        # Lo que ciñe la faja nace ya pegado al talle.
        for w in bm.verts:
            x, t, u = w[capa]
            asienta = v.suave(0.34, 0.14, abs(t)) * v.suave(0.18, 0.13, abs(x)) if u == 0 else 0
            if asienta > 0:  # Y en los hombros y la nuca, ya apoyado.
                pie, normal, _, _ = cuerpo_bvh.find_nearest(w.co)
                w.co = w.co.lerp(pie + normal * 0.013, asienta)
            if sujeta(x, t, u) > 0:
                choque = cuerpo_bvh.ray_cast(Vector((w.co.x, -0.6, w.co.z)), Vector((0, 1, 0)), 1)[0]
                if choque:
                    w.co.y += (choque.y - 0.012 - w.co.y) * sujeta(x, t, u)

    return coser


def sujeta(x, t, u):
    """Lo que aprieta la faja: solo la franja de delante."""
    return v.suave(0.098, 0.070, abs(x)) * v.suave(0.93, 1.0, -t) * v.suave(0.115, 0.075, u)


# Por dónde baja la orilla del manto: altura y distancia al centro.
ORILLA = ((1.445, 0.060), (1.425, 0.0645), (1.40, 0.0695), (1.34, 0.0765), (1.28, 0.081), (1.20, 0.085), (1.12, 0.088), (1.07, 0.090))


def enderezar(malla, final, sitio):
    """La orilla del manto baja por una línea limpia aunque la tela caiga ondulada: mide desde ella, en el espacio, lo que
    hay a cada punto (`lejos`, que es por donde se corta) y le quita al pecho el entrar y salir. Devuelve los puntos."""
    arcos = [tuple(a.vector) for a in malla.attributes["arco"].data]
    lejos = np.array([fuera(*s, a) for s, a in zip(sitio, arcos)])
    P = np.array([tuple(p) for p in final])
    zs = np.linspace(ORILLA[-1][0], ORILLA[0][0], 90)
    alturas, distancias = np.array(ORILLA)[::-1].T
    xs = np.interp(zs, alturas, distancias)
    for _ in range(40):
        xs[1:-1] = (xs[:-2] + 2 * xs[1:-1] + xs[2:]) / 4
    for lado in (1, -1):
        delante = np.array([i for i, (x, t, u) in enumerate(sitio) if u == 0 and t <= 0 and 0.02 < x * lado < 0.20])
        X, Y, Z = P[delante].T
        X = X * lado
        w = np.exp(-(((X[None] - xs[:, None]) / 0.008) ** 2) - ((Z[None] - zs[:, None]) / 0.008) ** 2) + 1e-12
        ys = (w @ Y) / w.sum(1)
        # En el pecho la hondura sigue una curva suave.
        pecho = (zs > 1.11) & (zs < 1.37)
        curva = np.polyval(np.polyfit(zs[pecho], ys[pecho], 3), zs)
        mueve = np.clip(curva - ys, -0.020, 0.006) * np.array([v.suave(1.11, 1.15, z) * v.suave(1.37, 1.33, z) for z in zs])
        print("ORILLA", lado, "hondura", np.round(ys[::9] * 1000), "mueve", np.round(mueve[::9] * 1000, 1))
        ys = ys + mueve
        for _ in range(12):
            ys[1:-1] = (ys[:-2] + 2 * ys[1:-1] + ys[2:]) / 4
        C = np.column_stack([xs, ys, zs])
        T = np.gradient(C, axis=0)
        T /= np.linalg.norm(T, axis=1, keepdims=True)
        for i in delante:
            x, t, u = sitio[i]
            h = arcos[i][1]
            q = np.array([P[i][0] * lado, P[i][1], P[i][2]])
            q[1] += np.interp(q[2], zs, mueve) * v.suave(0.075, 0.025, abs(q[0] - np.interp(q[2], zs, xs)))
            P[i][1] = q[1]
            n = int(np.argmin(((C - q) ** 2).sum(1)))
            d = q - C[n]
            alto = v.suave(1.36, 1.44, C[n][2])
            normal = np.array([0.25, -1 + 0.6 * alto, 0.9 * alto])
            normal -= T[n] * normal.dot(T[n])
            normal /= np.linalg.norm(normal)
            costado = np.cross(T[n], normal)
            costado *= np.sign(costado[0])
            al_lado, hondo = d.dot(costado), d.dot(normal)
            real = math.copysign(math.hypot(al_lado, hondo * v.suave(0.005, 0.03, abs(al_lado))), al_lado)
            k = v.suave(0.0, 0.012 + 0.7 * min(abs(lejos[i]), 0.055), h) * v.suave(1.08, 1.13, q[2]) * v.suave(0.20, 0.17, abs(x))
            lejos[i] += (real - lejos[i]) * k
    # En el hombro, donde se juntan las dos medidas, sin picos.
    e = np.array([a.vertices[:] for a in malla.edges])
    cuantos = np.bincount(e.ravel(), minlength=len(P))
    blando = np.array([v.suave(0.16, 0.09, a[1]) * v.suave(0.21, 0.17, abs(s[0])) * v.suave(-0.06, -0.02, d) if s[2] == 0 else 0 for s, a, d in zip(sitio, arcos, lejos)])
    for _ in range(40):
        suma = np.bincount(e[:, 0], lejos[e[:, 1]], len(P)) + np.bincount(e[:, 1], lejos[e[:, 0]], len(P))
        lejos += 0.6 * blando * (suma / cuantos - lejos)
    malla.attributes.new("lejos", "FLOAT", "POINT").data.foreach_set("value", lejos.astype(np.float32))
    return [Vector(p) for p in P]


def fuera(x, t, u, arco):
    """Metros que hay de un punto del patrón a la orilla del manto; negativo, la túnica."""
    if t >= 0 and u == 0:
        hondo = arco[1]
        lejos, rumbo = math.hypot(x, hondo), math.atan2(hondo, abs(x))
        return lejos - 1 / math.hypot(math.cos(rumbo) / NUCA[0], math.sin(rumbo) / NUCA[1])
    if u > 0:
        if t > 0:
            return 1.0
        k = v.suave(0.0, 0.15, u)  # En el paño la orilla va siempre por la misma columna.
        return (abs(x) - ABRE) * (1 - k) + arco[2] * k
    return abs(x) - (NUCA[0] + (ABRE - NUCA[0]) * v.suave(0, 0.11, arco[1]))


def cortar(bm, valor):
    """Parte las caras por donde `valor(vértice)` cambia de signo, midiendo en el patrón y no en el espacio."""
    sitio = bm.verts.layers.float_vector["sitio3d"]
    for w in bm.verts:
        w[sitio] = w.co
        w.co = (valor(w), 0, 0)
    # Con todo el paño aplastado en una línea el corte sigue siendo un plano.
    for k, w in enumerate(bm.verts):
        w.co.y, w.co.z = w[sitio].y * 1e-3, w[sitio].z
    bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], dist=1e-5, plane_co=(0, 0, 0), plane_no=(1, 0, 0))
    lado = {w: w.co.x for w in bm.verts}
    for w in bm.verts:
        w.co = w[sitio]
    return lado


def repartir(paño, final, mats):
    """Divide el paño en túnica y manto, hunde la una y le da vuelta a la orilla del otro."""
    malla = paño.data
    bm = bmesh.new()
    bm.from_mesh(malla)
    # Todas las capas, antes de tocar nada: añadirlas después invalidaría los puntos ya cogidos.
    bm.verts.layers.float_vector.new("sitio3d")
    bm.verts.layers.int.new("llave")
    bm.faces.layers.int.new("tunica")
    bm.loops.layers.uv.verify()
    llave, marca, tejido = bm.verts.layers.int["llave"], bm.faces.layers.int["tunica"], bm.loops.layers.uv.active
    bm.verts.ensure_lookup_table()
    for w, p in zip(bm.verts, final):
        w.co = p
    capa, arco = bm.verts.layers.float_vector["patron"], bm.verts.layers.float_vector["arco"]
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
    mide = bm.verts.layers.float["lejos"]
    lejos = lambda w: w[mide]
    # Las solapas van entreteladas: sin las arrugas menudas del resto.
    plancha = [(w, 0.6 * v.suave(0.10, 0.04, abs(lejos(w))) * v.suave(1.20, 1.28, w.co.z)) for w in bm.verts]
    plancha = [(w, k, [e.other_vert(w) for e in w.link_edges]) for w, k in plancha if k > 0.01]
    for _ in range(14):
        medias = [sum((q.co for q in vecinos), Vector()) / len(vecinos) for _, _, vecinos in plancha]
        for (w, k, _), m in zip(plancha, medias):
            w.co = w.co.lerp(m, k)
    cortar(bm, lambda w: lejos(w) - CENEFA)
    cortar(bm, lambda w: abs(w[capa][0]) - (ropa.PUNO - PUNO) if w[capa][2] == 0 else -1)
    cortar(bm, lambda w: w[capa][2] - (1 - 0.020))
    for ancho in (SOLAPA, FORRO):
        cortar(bm, lambda w: lejos(w) - ancho)
    lado = cortar(bm, lejos)
    media = lambda f, q: sum(q[w] for w in f.verts) / len(f.verts)
    de_tunica = {f for f in bm.faces if media(f, lado) < 0}
    filo = [e for e in bm.edges if len(e.link_faces) == 2 and len(de_tunica.intersection(e.link_faces)) == 1]
    # El derecho, hacia fuera, mientras todo es una sola pieza.
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    sale = sum((f.calc_center_median() - Vector((0, ropa.CENTRO_Y, f.calc_center_median().z))).dot(f.normal) * f.calc_area() for f in bm.faces if abs(f.calc_center_median().x) < 0.12)
    if sale < 0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces[:])
    bm.normal_update()
    MANTO, TUNICA, BORDADO, BLANCO = range(4)
    for f in bm.faces:
        f.smooth = True
        x, t, u = (sum(w[capa][k] for w in f.verts) / len(f.verts) for k in range(3))
        atras = sum(w[capa][1] for w in f.verts if abs(w[capa][1]) < 0.999 or w[capa][2] > 0) > 0
        s = 1 if atras else -1
        orilla, puno = media(f, {w: lejos(w) for w in f.verts}), abs(x) > ropa.PUNO - PUNO and u == 0
        if f in de_tunica:
            f.material_index = BLANCO if u > 0.98 else TUNICA
        else:
            f.material_index = BORDADO if orilla < CENEFA or puno else MANTO
        for b in f.loops:
            w = b.vert
            a, hondo = w[arco][0], s * w[arco][1]
            if puno:
                b[tejido].uv = (0.5 * (0.02 + 0.96 * (abs(w[capa][0]) - ropa.PUNO + PUNO) / PUNO), hondo / bordado.PERIODO)
            elif f.material_index == BORDADO:
                largo = w[arco][1] if not atras else -math.atan2(w[arco][1], abs(a)) * 0.09
                b[tejido].uv = (0.5 * min(max(0.02 + 0.96 * lejos(w) / CENEFA, 0.02), 0.98), largo / bordado.PERIODO)
            else:
                m = ROMBOS if f in de_tunica else NUBES
                b[tejido].uv = (a / m, hondo / m)

    # La orilla se separa en dos. La túnica sigue por debajo del manto, con el mismo paño, y él dobla hacia dentro un
    # forro: como todo sale de la misma tela y solo cambia la hondura, nada se cruza ni se ve el hueco.
    bm.verts.index_update()
    pares = [tuple(e.verts) for e in filo]
    for f in de_tunica:
        f[marca] = 1
    for k, w in enumerate(bm.verts):
        w[llave] = k
    enlaces = [(a[llave], b[llave]) for a, b in pares]
    bmesh.ops.split_edges(bm, edges=filo)
    arriba, abajo = {}, {}
    for w in bm.verts:
        if w.link_faces:
            (abajo if w.link_faces[0][marca] else arriba)[w[llave]] = w
    orla = {k for par in enlaces for k in par}

    def doblar(ancho, cual, material):
        """Copia la orilla del manto hasta `ancho`. Devuelve los puntos nuevos del borde."""
        caras = [f for f in bm.faces if not f[marca] and media(f, {w: lejos(w) for w in f.verts}) < ancho]
        nuevas = [f for f in bmesh.ops.duplicate(bm, geom=caras)["geom"] if isinstance(f, bmesh.types.BMFace)]
        borde = {}
        for f in nuevas:
            f[marca], f.material_index = cual, material
            for b in f.loops:
                w = b.vert
                if w[llave] in orla and abs(lejos(w)) < 1e-3:
                    borde[w[llave]] = w
                m = ROMBOS if cual == 1 else NUBES
                b[tejido].uv = (w[arco][0] / m, math.copysign(w[arco][1], -1 if w[capa][1] < 0 else 1) / m)
        return borde, nuevas

    bajo, _ = doblar(SOLAPA, 1, TUNICA)
    vuelto, forro = doblar(FORRO, 2, MANTO)
    bm.normal_update()
    normal = {w: w.normal.copy() for w in bm.verts}
    for w in bm.verts:
        if not w.link_faces:
            continue
        p, d, cual = w.co.copy(), lejos(w), w.link_faces[0][marca]
        alto = v.suave(1.33, 1.43, p.z)
        hacia = (Vector((p.x, p.y - ropa.CENTRO_Y, 0)).normalized() * (1 - alto) + Vector((0, 0, 1)) * alto).normalized()
        if cual == 1:
            faja = v.suave(FAJA_BAJA - 0.05, FAJA_BAJA, p.z) * v.suave(FAJA_ALTA + 0.05, FAJA_ALTA, p.z)
            w.co = p - hacia * (HUNDE * (1 - 0.55 * alto) + 0.013 * faja)
        else:  # El manto cuelga algo despegado en su orilla.
            w.co = p + hacia * 0.007 * v.suave(0.045, 0.0, d) * (1 - alto)
            if cual == 2:
                w.co -= normal[w] * GROSOR * v.suave(FORRO, 0.6 * FORRO, d)
    bmesh.ops.weld_verts(bm, targetmap={bajo[k]: abajo[k] for k in orla if k in bajo and k in abajo})
    bmesh.ops.reverse_faces(bm, faces=forro)
    for a, b in enlaces:  # El canto.
        if a in vuelto and b in vuelto:
            otra = next(c for c in arriba[a].link_faces if not c[marca] and arriba[b] in c.verts)
            if next(q for q in otra.loops if q.vert == arriba[a]).link_loop_next.vert == arriba[b]:
                a, b = b, a  # Recorre la arista al revés que su vecina: así miran las dos hacia fuera.
            f = bm.faces.new((arriba[a], arriba[b], vuelto[b], vuelto[a]))
            f.smooth, f.material_index, f[marca] = True, MANTO, 2
            for bucle in f.loops:
                bucle[tejido].uv = (0.0, bucle.vert[arco][1] / NUBES)
    bm.verts.index_update()
    sitio = [tuple(w[capa]) for w in bm.verts]
    tunica = {w.index for w in bm.verts if any(f[marca] == 1 for f in w.link_faces)}
    malla.materials.clear()
    for m in ("manto", "tunica", "bordado", "lino"):
        malla.materials.append(mats[m])
    bm.to_mesh(malla)
    bm.free()
    for m in list(paño.modifiers):
        paño.modifiers.remove(m)
    ropa.colocar(paño, [w.co.copy() for w in malla.vertices], [pesos(*s) for s in sitio])
    return sitio, tunica


def pesos(x, t, u):
    """Arriba, como la túnica de ella; del talle abajo, todo de la cadera: el paso lo da el juego (src/andar.ts)."""
    if u == 0:
        # El costado, de la axila al talle, es del tronco: si no, al adelantar el brazo se iría detrás.
        costado = v.suave(0.30, 0.70, abs(t)) * v.suave(0.235, 0.190, abs(x))
        reparto = {h: p * (1 - costado) for h, p in ropa.pesos_tunica(x, t).items()}
        for h, p in ropa.pesos_tunica(0.0, t).items():
            reparto[h] = reparto.get(h, 0) + p * costado
        return reparto
    baja = v.suave(0.10, 0.30, u)  # La faja va entera con el talle: así no se dobla.
    return {"Spine": 1 - baja, "Hips": baja}


def suavizar(malla, repartos, veces=25):
    """Los pesos, sin saltos de un punto a otro: si no, el borde de un cuello saldría mordido al moverse."""
    huesos = sorted({h for q in repartos for h in q})
    p = np.array([[q.get(h, 0) for h in huesos] for q in repartos])
    e = np.array([a.vertices[:] for a in malla.edges])
    cuantos = np.bincount(e.ravel(), minlength=len(p))[:, None]
    for _ in range(veces):
        suma = np.zeros_like(p)
        np.add.at(suma, e[:, 0], p[e[:, 1]])
        np.add.at(suma, e[:, 1], p[e[:, 0]])
        p = 0.5 * p + 0.5 * suma / cuantos
    return [{h: x for h, x in zip(huesos, fila) if x > 0.004} for fila in p]


def solo(paño, elige, nombre):
    """Copia con las caras que cumplen `elige(cara)`."""
    copia = paño.copy()
    copia.data = paño.data.copy()
    copia.name = nombre
    bpy.context.scene.collection.objects.link(copia)
    bm = bmesh.new()
    bm.from_mesh(copia.data)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if not elige(f)], context="FACES")
    bm.to_mesh(copia.data)
    bm.free()
    return copia


def manguito(cuerpo, rig, nombre, mat, holgura, hasta, desde=0.62, n=28, m=16, dobla=0.0):
    """Las mangas estrechas de debajo: dos tubos por antebrazo, que van con él y no pueden cruzarse con nada.
    `dobla`: cuánto acompaña a la mano lo que pasa de la muñeca."""
    puesto = telas.copia_en_postura(cuerpo, "puesto")
    arbol = v.arbol(puesto)
    bpy.data.objects.remove(puesto, do_unlink=True)
    vs, caras, uvs, pesos_ = [], [], [], []
    for lado in ("Left", "Right"):
        a, b = (rig.pose.bones[f"{v.H}{lado}{h}"].head.copy() for h in ("ForeArm", "Hand"))
        eje = (b - a).normalized()
        p = eje.orthogonal().normalized()
        q = eje.cross(p)
        radios = np.zeros((m, n))
        for i in range(m):
            c = a.lerp(b, desde + (hasta - desde) * i / (m - 1))
            for j in range(n):
                d = p * math.cos(2 * math.pi * j / n) + q * math.sin(2 * math.pi * j / n)
                toca = arbol.ray_cast(c, d, 0.09)[0]
                radios[i, j] = (toca - c).length if toca else 0.035
        for _ in range(3):  # Holgada: no calca el brazo, pero nunca se mete en él.
            radios = np.maximum(radios, (np.roll(radios, 1, 1) + np.roll(radios, -1, 1)) / 2)
            radios[1:-1] = np.maximum(radios[1:-1], (radios[:-2] + radios[2:]) / 2)
        puntos = []
        for i in range(m + 2):  # Las dos últimas vueltas son el dobladillo, hacia dentro.
            k = min(i, m - 1)
            c = a.lerp(b, desde + (hasta - desde) * k / (m - 1) - (0.03 if i > m else 0))
            mete = 0 if i < m else 0.0028
            onda = lambda j: 0.0016 * math.sin(2.2 * k + 3 * math.sin(2 * math.pi * j / n)) * v.suave(1, 0.6, k / m)
            puntos.append([c + (p * math.cos(2 * math.pi * j / n) + q * math.sin(2 * math.pi * j / n)) * (radios[k, j] + holgura + onda(j) - mete) for j in range(n)])
        w, c, uv, _ = v.rejilla(puntos, lambda i, j: (j / n * 0.22 / ROMBOS, i / m * 0.24 / ROMBOS), True, lambda i, j: 0)
        caras += [tuple(len(vs) + k for k in cara) for cara in c]
        vs += w
        uvs += uv
        for i in range(m + 2):
            k = dobla * v.suave(0.95, 1.08, desde + (hasta - desde) * min(i, m - 1) / (m - 1)) if dobla else 0
            pesos_ += [{f"{lado}ForeArm": 1 - k, f"{lado}Hand": k} if k else {f"{lado}ForeArm": 1.0}] * n
    o = v.crear(nombre, rig, vs, caras, uvs, [mat], [0] * len(caras), pesos_)
    for mod in list(o.modifiers):
        o.modifiers.remove(mod)
    return o


def sin_brazos(cuerpo, nombre):
    """El tronco puesto en su postura: las manos, recogidas ante la faja, estorban al medir el talle."""
    brazo = {g.index for g in cuerpo.vertex_groups if "Arm" in g.name or "Hand" in g.name}
    fuera_ = {w.index for w in cuerpo.data.vertices if sum(g.weight for g in w.groups if g.group in brazo) > 0.6}
    copia = telas.copia_en_postura(cuerpo, nombre)
    bm = bmesh.new()
    bm.from_mesh(copia.data)
    bmesh.ops.delete(bm, geom=[w for w in bm.verts if w.index in fuera_], context="VERTS")
    bm.to_mesh(copia.data)
    bm.free()
    return copia


def relleno():
    """Un volumen liso bajo el paño: sin él la tela se hundiría entre las piernas."""
    n, puntos = 48, []
    for z, rx, ry in ((0.02, 0.215, 0.185), (0.45, 0.185, 0.160), (0.80, 0.168, 0.135), (0.93, 0.155, 0.118)):
        puntos.append([Vector((math.sin(2 * math.pi * j / n) * rx, ropa.CENTRO_Y - math.cos(2 * math.pi * j / n) * ry, z)) for j in range(n)])
    vs, caras, _, _ = v.rejilla(puntos, lambda i, j: (0, 0), True, lambda i, j: 0)
    malla = bpy.data.meshes.new("relleno")
    malla.from_pydata([tuple(p) for p in vs], [], caras)
    o = bpy.data.objects.new("relleno", malla)
    bpy.context.scene.collection.objects.link(o)
    return o


# --- Conjunto ---------------------------------------------------------------


def medidas(rig):
    b = rig.data.bones
    lejos = b[v.H + "LeftArm"].head_local.x + (b[v.H + "LeftForeArm"].length + b[v.H + "LeftArm"].length)
    puno = round((lejos + 0.012) / ropa.PASO) * ropa.PASO
    print(f"PATRON puño {puno:.3f}, hombro {b[v.H + 'LeftArm'].head_local.x:.3f}")
    k = puno / 0.618
    ropa.ajustar(PUNO=puno, COSTADO=0.176, CINTURA=1.100, TALLE=0.355, RECOGE=0.0, FAJA_ALTA=FAJA_ALTA, FAJA_BAJA=FAJA_BAJA, FILO=FILO, ANCHO_FILO=0.031, ENTRETELA=40, ALZA=0.0050, CANTO=0.0042, DOBLEZ=9, ALZA_DENTRO=0.0048, ENTRETELA_DENTRO=40,
                 DENTRO=tuple((x, y, z - 0.014) for x, y, z in ropa.DENTRO), ANCHO_DENTRO=0.054,
                 CUELGA=((0.176, 0.290), (0.215, 0.240), (0.27, 0.245), (0.34, 0.270), (0.42, 0.320), (0.50, 0.370), (puno, 0.390)),
                 CADENAS=tuple(c * k for c in (0.33, 0.42, 0.505, 0.590)))


def vestir(cuerpo, rig, postura, fajin, lazo):
    """`cuerpo`, entero y en su postura. `fajin` y `lazo` ponen la faja y su nudo sobre lo que se les dé."""
    medidas(rig)
    hueco = relleno()
    paño, final, sitio, otra = ropa.tunica(cuerpo, rig, postura, (50, 60), alarga=alargar(cuerpo), agarra=sujeta,
                                           obstaculos=[hueco], luego=(apoyado(rig), (45, 45)), engorda=0.013)
    bpy.data.objects.remove(hueco, do_unlink=True)
    return coser(cuerpo, rig, fajin, lazo, paño, final, sitio, otra)


def apoyado(rig, archivo="apoyado.json"):
    """La postura en que se apoya en una baranda, tal como la pone el juego (src/manos.ts): lo que gira cada hueso
    desde el modelo, visto por él. Si cambia allí, hay que volver a sacarla."""
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), archivo), encoding="utf-8") as f:
        giros = {h: Quaternion((w, x, -z, y)) for h, (w, x, y, z) in json.load(f).items()}
    postura = {}
    for h, giro in giros.items():
        hueso = rig.data.bones[v.H + h]
        padre = giros.get(hueso.parent.name[len(v.H):], Quaternion())
        reposo = hueso.matrix_local.to_quaternion()
        postura[h] = reposo.inverted() @ padre.inverted() @ giro @ reposo
    return postura


def posar(rig, postura):
    """Pone la postura y devuelve cómo dejarlo todo como estaba."""
    accion = rig.animation_data.action
    antes = {h: rig.pose.bones[v.H + h].rotation_quaternion.copy() for h in postura}
    rig.animation_data.action = None
    for h, q in postura.items():
        rig.pose.bones[v.H + h].rotation_mode = "QUATERNION"
        rig.pose.bones[v.H + h].rotation_quaternion = q
    bpy.context.view_layer.update()

    def volver():
        for h, q in antes.items():
            rig.pose.bones[v.H + h].rotation_quaternion = q
        rig.animation_data.action = accion
        bpy.context.scene.frame_set(0)
        bpy.context.view_layer.update()

    return volver


def afinar(malla, sitio, *caidas):
    """Parte en cuatro cada cuadro de las mangas: los pliegues van en diagonal y con la malla de la caída harían escalera."""
    bm = bmesh.new()
    bm.from_mesh(malla)
    for nombre in ("vuelta", *(f"caida{k}" for k in range(len(caidas)))):
        bm.verts.layers.float_vector.new(nombre)
    capa, arco = bm.verts.layers.float_vector["patron"], bm.verts.layers.float_vector["arco"]
    capas = [bm.verts.layers.float_vector[f"caida{k}"] for k in range(len(caidas))]
    vuelta = bm.verts.layers.float_vector["vuelta"]
    for i, w in enumerate(bm.verts):
        for c, puntos in zip(capas, caidas):
            w[c] = puntos[i]
    parte = [e for e in bm.edges if all(w[capa][2] == 0 and abs(w[capa][0]) > 0.12 for w in e.verts)]
    for w in bm.verts:  # Abajo, t = 1 y t = -1 son la misma costura: se parte el ángulo, no el número.
        w[vuelta] = (math.cos(math.pi * w[capa][1]), math.sin(math.pi * w[capa][1]), 0)
    viejos = len(bm.verts)
    bmesh.ops.subdivide_edges(bm, edges=parte, cuts=1, use_grid_fill=True)
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])  # Aquí, una vez para todas las caídas.
    for i, w in enumerate(bm.verts):
        x, t, u = w[capa]
        if i >= viejos and u == 0 and abs(x) > ropa.COSTADO:
            t = math.atan2(w[vuelta][1], w[vuelta][0]) / math.pi
            t = -1.0 if abs(t) > 0.9999 else t
            w[capa] = (x, t, u)
            w[arco] = (x, abs(t) * ropa.largo_en(abs(x)), 0)
    final = [[w[c].copy() for w in bm.verts] for c in capas]
    sitio = [w[capa].copy() for w in bm.verts]
    bm.to_mesh(malla)
    bm.free()
    for nombre in ("vuelta", *(f"caida{k}" for k in range(len(caidas)))):
        malla.attributes.remove(malla.attributes[nombre])
    print(f"PAÑO: {len(sitio)} puntos")
    return sitio, *final


def redondear(malla, puntos, sitio, veces=30, afilado=0.0011):
    """Abre los pliegues más finos que la malla, que se verían como una trenza; los demás no los toca."""
    p = np.array(puntos)
    e = np.array([a.vertices[:] for a in malla.edges])
    cuantos = np.bincount(e.ravel(), minlength=len(p))[:, None]
    suelto = np.array([v.suave(0.10, 0.16, abs(x)) if u == 0 else 0.6 for x, _, u in sitio])[:, None]
    for _ in range(veces):
        suma = np.zeros_like(p)
        np.add.at(suma, e[:, 0], p[e[:, 1]])
        np.add.at(suma, e[:, 1], p[e[:, 0]])
        d = suma / cuantos - p
        largo = np.linalg.norm(d, axis=1, keepdims=True)
        p += 0.6 * d * np.clip(1 - afilado / np.maximum(largo, 1e-9), 0, 1) * suelto
    return [Vector(q) for q in p]


def rematar(cuerpo, malla, final, sitio, mas=0.0, vueltas=(4, 5, 6), largo=0.0):
    """Saca las muñecas de la tela y redondea las bocas, en la postura en que esté."""
    maniqui = telas.copia_en_postura(cuerpo, "maniqui")
    piel = ropa.de_objetos(maniqui)
    bpy.data.objects.remove(maniqui, do_unlink=True)
    final = redondear(malla, ropa.alisar(malla, final, 30, 0.6), sitio)
    for ondas in vueltas:
        final = ropa.librar_munecas(malla, final, sitio, piel, mas=mas)
        ropa.redondear_puños(final, sitio, ondas, largo)
    final = ropa.librar_munecas(malla, final, sitio, piel, 0.008, mas * 1.2)
    for p, (_, _, u) in zip(final, sitio):
        if u > 0:
            p.z = max(p.z, 0.018)
    return final


def segunda_caida(paño, otro, rig, sitio, postura=None, capa_="_apoyo"):
    """Guarda en cada punto lo que cambia la manga entre su caída de siempre y la de apoyado, ya sin postura: el
    juego lo suma antes de mover los huesos (src/manos.ts)."""
    def sin_postura(o):
        o.data.update()
        return [(m.inverted_safe() @ w.co, (m.to_3x3().inverted_safe() @ w.normal).normalized())
                for w, m in zip(o.data.vertices, telas.matrices(o, rig))]

    antes = sin_postura(paño)
    volver = posar(rig, postura or apoyado(rig))
    luego = sin_postura(otro)
    volver()
    assert len(antes) == len(luego), "las dos caídas se han cortado distinto"
    cuanto = [v.suave(0.125, 0.205, abs(x)) if u == 0 else 0.0 for x, _, u in sitio]
    for nombre, i in ((capa_, 0), (capa_ + "_normal", 1)):
        capa = paño.data.attributes.new(nombre, "FLOAT_VECTOR", "POINT")
        for d, a, b, k in zip(capa.data, antes, luego, cuanto):
            q = (b[i] - a[i]) * k
            d.vector = (q.x, q.z, -q.y)  # Con los ejes del juego.


def coser(cuerpo, rig, fajin, lazo, paño, final, sitio, otra):
    """Del paño ya caído a la ropa terminada."""
    mats = materiales()
    tronco = sin_brazos(cuerpo, "tronco")
    sitio, final, otra = afinar(paño.data, sitio, final, otra)
    volver = posar(rig, apoyado(rig))
    otra = rematar(cuerpo, paño.data, otra, sitio, 0.013, (3, 2, 3), 0.10)  # Por encima de los manguitos.
    volver()
    final = rematar(cuerpo, paño.data, final, sitio)
    final = enderezar(paño.data, final, sitio)
    otro = paño.copy()
    otro.data = paño.data.copy()
    bpy.context.scene.collection.objects.link(otro)
    ropa.huesos_manga(rig, ropa.Paño([p for p, s in zip(final, sitio) if s[2] == 0], [s for s in sitio if s[2] == 0]))
    repartir(otro, otra, mats)
    sitio, tunica = repartir(paño, final, mats)
    segunda_caida(paño, otro, rig, sitio)
    bpy.data.objects.remove(otro, do_unlink=True)
    sentar(paño, tronco, tunica)

    franja = solo(paño, lambda f: f.material_index in (1, 3), "franja")
    # El tronco del paño, sin mangas, a la hondura de la túnica: por ahí pasa la faja.
    dentro = paño.copy()
    dentro.data = paño.data.copy()
    bpy.context.scene.collection.objects.link(dentro)
    for i, w in enumerate(dentro.data.vertices):
        if i not in tunica:
            d = Vector((w.co.x, w.co.y - ropa.CENTRO_Y, 0)).normalized()
            w.co -= d * (HUNDE + 0.012)
    recorte = solo(dentro, lambda f: all(sitio[w.index][2] > 0 or abs(sitio[w.index][0]) < 0.165 for w in f.verts), "dentro")
    bpy.data.objects.remove(dentro, do_unlink=True)
    dentro = recorte
    hondo = ropa.de_objetos(dentro)
    talle = [ropa.contorno(hondo, (z,), 96, 0.004) for z in np.linspace(FAJA_BAJA, FAJA_ALTA, 5)]

    def radio(j, z):
        i = min(max((z - FAJA_BAJA) / (FAJA_ALTA - FAJA_BAJA) * 4, 0), 3.999)
        a, c = int(math.floor(j)) % 96, (int(math.floor(j)) + 1) % 96
        fila = [p + (q - p) * (i % 1) for p, q in zip(talle[int(i)], talle[int(i) + 1])]
        return fila[a] * (1 - j % 1) + fila[c] * (j % 1)

    cosido = ropa.pesos_de(franja)  # Solo de la túnica: las mangas pasan cerca y se la llevarían.
    en_piel = ropa.pesos_de(tronco)

    def del_cuello(p, pega=1.0):
        """Sobre el pecho, con la túnica; alrededor del cuello, con la piel que rodea."""
        k = v.suave(1.24, 1.34, p.z) * pega
        partes = []
        for reparto in (cosido(p), en_piel(p)):
            total = sum(reparto.values()) or 1
            partes.append({h: x / total for h, x in reparto.items()})
        return {h: partes[0].get(h, 0) * (1 - k) + partes[1].get(h, 0) * k for h in {**partes[0], **partes[1]}}

    # Y la túnica, junto a su cuello, igual que él: si no, al inclinarse uno cortaría al otro.
    camino = [Vector((x * s, y, z)) for s in (-1, 1) for x, y, z in v.curva([Vector(p) for p in FILO[:7]], 60)[0]]
    nuevos = {}
    for i in tunica:
        p = paño.data.vertices[i].co
        pega = v.suave(0.075, 0.030, min((p - q).length for q in camino)) if p.z > 1.24 else 0
        if pega > 0:
            nuevos[i] = del_cuello(p, pega)
    grupos = {g.name: g for g in paño.vertex_groups}
    for i, reparto in nuevos.items():
        for g in [g.group for g in paño.data.vertices[i].groups]:
            paño.vertex_groups[g].remove([i])
        for h, x in sorted(reparto.items(), key=lambda q: -q[1])[:4]:
            grupo = grupos.get(v.H + h) or grupos.setdefault(v.H + h, paño.vertex_groups.new(name=v.H + h))
            grupo.add([i], x, "REPLACE")

    cuellos = ropa.cuello(rig, tronco, franja, radio, {"brocado": mats["lino"], "seda": mats["tunica"]}, cosido)
    prendas = [paño]
    for o in cuellos:
        if o.name.startswith("pintada"):
            bpy.data.objects.remove(o, do_unlink=True)
            continue
        if o.name == "cuello-filo-L":  # Donde se cruzan, el de encima pasa holgado.
            for w in o.data.vertices:
                w.co.y -= 0.0055 * v.suave(1.235, 1.275, w.co.z) * v.suave(1.375, 1.325, w.co.z)
        # Los dos cuellos se doblan a la vez que la túnica: si no, al inclinarse uno cortaría al otro.
        ropa.colocar(o, [w.co.copy() for w in o.data.vertices], suavizar(o.data, [del_cuello(w.co) for w in o.data.vertices]))
        if "filo" in o.name:  # Banda oscura con dos hilos de oro, como la faja.
            o.data.materials[0] = mats["bordado"]
            for b in o.data.loops:
                i, j = divmod(b.vertex_index, 9)
                o.data.uv_layers.active.data[b.index].uv = (0.5 + 0.25 * (0.03 + 0.94 * j / 8), i / 71 * 0.55 / bordado.PERIODO)
        prendas.append(o)
    faja = fajin(rig, (hondo,), mats["bordado"])
    bm = bmesh.new()
    bm.from_mesh(faja.data)
    ancho = lambda z: ABRE + 0.010
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if (lambda c: c.y > ropa.CENTRO_Y or abs(c.x) > ancho(c.z))(f.calc_center_median())], context="FACES")
    bm.to_mesh(faja.data)
    bm.free()
    antes = set(bpy.data.objects)
    lazo(rig, hondo, mats["bordado"])
    piezas = [faja, *(o for o in bpy.data.objects if o not in antes)]
    for o in piezas:  # Rígidas con el talle; las cintas, de ahí abajo, como la túnica.
        for m in list(o.modifiers):
            o.modifiers.remove(m)
        ropa.colocar(o, [w.co.copy() for w in o.data.vertices], [pesos(0.0, -1.0, max((ropa.CINTURA - w.co.z) / LARGO, 1e-3)) for w in o.data.vertices])
    ropa.abrir_escote(paño, lambda f: f.material_index == 1)
    prendas += piezas
    prendas += [manguito(cuerpo, rig, *q) for q in (("puno-blanco", mats["lino"], 0.0075, 0.985), ("puno-topo", mats["tunica"], 0.0125, 0.90))]
    sombrear(prendas, paño)
    tapar_piel(rig, prendas)
    for o in (tronco, franja, dentro):
        bpy.data.objects.remove(o, do_unlink=True)
    ropa.guardar(prendas, rig)
    for o in prendas:
        if not o.name.startswith("faja"):
            o.name = "tunica-" + o.name
    return prendas


def sombrear(prendas, paño, rayos=64, alcance=0.12):
    """Lo tapado que está cada punto. Las mangas se mueven: ni dan sombra fija a lo demás ni la llevan muy marcada."""
    azar = np.random.default_rng(4)
    rumbos = azar.normal(size=(rayos, 3))
    rumbos = [Vector(r) for r in rumbos / np.linalg.norm(rumbos, axis=1)[:, None]]
    es_manga = lambda o, w: sum(g.weight for g in w.groups if any(n in o.vertex_groups[g.group].name for n in ("Arm", "Manga")))
    mangas = {w.index for w in paño.data.vertices if es_manga(paño, w) > 0.3}
    tronco = solo(paño, lambda f: not any(w.index in mangas for w in f.verts), "tronco-manto")
    quietas = [o for o in prendas if o is not paño and "puno" not in o.name]
    arbol = ropa.de_objetos(tronco, *quietas)
    bpy.data.objects.remove(tronco, do_unlink=True)
    for o in prendas:
        luz = np.ones(len(o.data.vertices))
        for i, w in enumerate(o.data.vertices):
            manga = es_manga(o, w)
            if manga > 0.95:
                continue
            libre = 0.0
            for r in rumbos:
                r = r if r.dot(w.normal) > 0 else -r
                choque = arbol.ray_cast(w.co + w.normal * 0.004, r, alcance)
                libre += 1 if choque[0] is None else 0.8 * (choque[3] / alcance) ** 0.7
            luz[i] = 1 - 0.6 * (1 - libre / rayos) * max(1 - 3 * manga, 0)
        e = np.array([a.vertices[:] for a in o.data.edges])
        cuantos = np.bincount(e.ravel(), minlength=len(luz))
        for _ in range(5):
            suma = np.bincount(e[:, 0], luz[e[:, 1]], len(luz)) + np.bincount(e[:, 1], luz[e[:, 0]], len(luz))
            luz = 0.5 * luz + 0.5 * suma / np.maximum(cuantos, 1)
        capa = o.data.color_attributes.new("mechon", "FLOAT_COLOR", "POINT")
        capa.data.foreach_set("color", np.column_stack([luz, luz, luz, np.ones_like(luz)]).astype(np.float32).ravel())


def tapar_piel(rig, prendas):
    """Quita la piel del escote que queda del todo bajo los cuellos: al inclinarse asomaría."""
    cuerpo = next(o for o in bpy.data.objects if o.type == "MESH" and o.name.endswith(".body"))
    puesto = telas.copia_en_postura(cuerpo, "puesto")
    arbol = ropa.de_objetos(*(o for o in prendas if "cuello" in o.name))
    tapado = {w.index for w in puesto.data.vertices if 1.2 < w.co.z < 1.5 and abs(w.co.x) < 0.13
              and arbol.ray_cast(w.co - w.normal * 0.004, w.normal, 0.035)[0]}
    bpy.data.objects.remove(puesto, do_unlink=True)
    bm = bmesh.new()
    bm.from_mesh(cuerpo.data)
    dentro = {w.index for w in bm.verts if w.index in tapado and all(e.other_vert(w).index in tapado for e in w.link_edges)}  # Con un margen.
    sobra = [f for f in bm.faces if all(w.index in dentro for w in f.verts)]
    print(f"PIEL tapada: {len(sobra)} caras")
    bmesh.ops.delete(bm, geom=sobra, context="FACES")
    bm.to_mesh(cuerpo.data)
    bm.free()


def sentar(paño, tronco, tunica):
    """Junto al cuello la túnica descansa en el cuerpo."""
    arbol = ropa.de_objetos(tronco)
    camino = [arbol.find_nearest(Vector((x * s, y, z)))[0] for s in (-1, 1) for x, y, z in v.curva([Vector(p) for p in FILO[:7]], 60)[0]]
    puntos = [w.co.copy() for w in paño.data.vertices]
    for i in tunica:
        p = puntos[i]
        if p.z < 1.22 or abs(p.x) > 0.17:
            continue
        pie, normal, _, _ = arbol.find_nearest(p)
        cerca = min((pie - q).length for q in camino)
        pega = v.suave(0.070, 0.020, cerca) * v.suave(1.24, 1.34, p.z)
        sube = 0.006 - (p - pie).dot(normal)  # Y en ningún sitio se hunde en él.
        q = p.lerp(pie + normal * 0.006, pega)
        paño.data.vertices[i].co = q + normal * max(sube, 0) * (1 - pega)
    paño.data.update()
