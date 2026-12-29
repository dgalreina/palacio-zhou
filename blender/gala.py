"""La ropa del príncipe Dan (referencias/dan-dibujo.png): una sola túnica cruzada hasta el tobillo, gris azulada con rombos
tejidos, de mangas anchas y cenefas de nubes en el cuello, las bocas y el bajo; debajo asoman otra granate y otra de seda
cruda. Cinto de cuero con placa de bronce y plata, y un dragón de jade colgado de un cordón.

Se corta y se deja caer con las herramientas de la de Shen (toga.py, ropa.py y ropaje.py). Cae dos veces, de pie y apoyado en
una baranda, y el juego pasa las mangas de una caída a la otra."""
import math
import os

import bmesh
import bpy
import numpy as np
from mathutils import Vector

import arrugas
import ropa
import ropaje
import telas
import toga
import vestuario as v

GRIS, PIZARRA = (0.138, 0.127, 0.152), (0.056, 0.057, 0.071)  # El tono medio de la túnica y el del fondo de las cenefas.
GRANATE, CRUDO = (0.115, 0.018, 0.020), (0.66, 0.60, 0.50)
CINTURA, BAJO = 1.060, 0.070
LARGO, FILAS = CINTURA - BAJO, 62
VUELO = (0.294, 0.232)
CENEFA, PUNO, SOLAPA = 0.165, 0.105, 0.076  # Ancho de las cenefas del bajo, de las mangas y del cuello.
CRUCE = 1.305  # Donde se cruzan las solapas: de ahí abajo, las de dentro no se ven.
ASOMA = (0.011, 0.034)  # Lo que sobresalen del cuello, hacia dentro, la túnica granate y la cruda.
TELA = 0.092  # Metros que cubre el tejido antes de repetirse.
LARGA = 4.32  # Lo que mide de largo el dibujo de la cenefa, en anchos.
CANTO = -0.070  # De dónde baja, en la cintura, la orilla del paño de encima: sigue una columna de la tela, que cae derecha.
FILO = ((-0.016, 0.049, 1.434), (0.053, 0.036, 1.436), (0.088, -0.012, 1.423), (0.079, -0.058, 1.388), (0.052, -0.094, 1.337),
        (0.016, -0.118, 1.270), (-0.034, -0.128, 1.190), (-0.082, -0.122, 1.120), (-0.112, -0.105, 1.050))
CAMPANA = ((-0.055, 0.150), (-0.055, 0.225), (0.085, 0.165))  # La boca de la manga, de pie, desde la muñeca: hacia el cuerpo y hacia fuera, delante y detrás, y lo que baja por detrás y, de más, por dentro.
TABLAS = (0.0065, 0.0140)  # Lo que sobresalen los pliegues de la falda: bajo el cinto, donde nacen, y en el bajo.
HOMBROS, PECHO = 0.034, 0.032  # Lo que se arrima la tela al cuerpo, a cada lado: caída sola hace bolsa.
CANTO_TELA, VUELTA = 0.0050, 0.020  # Lo gruesa que es, con su forro, y lo que el forro sube por dentro desde la orilla.
PLANCHA, REPASO = 22, 11  # Cuánto se plancha la tela del juego y cuánto la que se pinta encima (arrugas.py).
PLIEGUES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "public", "modelos", "principe-pliegues.webp")
COSAS = {"cuero": ((0.0330, 0.0205, 0.0140), 0.42, 0, 0.25), "bronce": ((0.180, 0.118, 0.060), 0.46, 0.75, 0.5), "plata": ((0.42, 0.40, 0.36), 0.34, 0.85, 0.25),
         "granate": ((0.105, 0.017, 0.018), 0.80, 0, 0.25), "jade": ((0.265, 0.345, 0.235), 0.24, 0, 0.30), "zapato": ((0.0130, 0.0105, 0.0100), 0.88, 0, 0.25),
         "pizarra": ((0.052, 0.056, 0.076), 0.92, 0, 0.30), "suela": ((0.085, 0.062, 0.045), 0.85, 0, 0.30)}


# --- Telas ------------------------------------------------------------------


def muestra(nombre):
    """Una muestra plana de la tela (OpenAI, del dibujo aprobado), en color lineal y ya cosida para que se repita."""
    img = bpy.data.images.load(os.path.join(os.path.dirname(os.path.abspath(__file__)), "texturas", nombre))
    ancho, alto = img.size
    p = np.empty(ancho * alto * 4, np.float32)
    img.pixels.foreach_get(p)
    bpy.data.images.remove(img)
    c = p.reshape(alto, ancho, 4)[..., :3]
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def entonar(c, tono, contraste):
    """Lleva su color medio al del dibujo y rebaja lo que destaca el motivo."""
    media = np.median(c, axis=(0, 1))
    return np.clip(np.array(tono) * (1 + contraste * (c / media - 1)), 0.002, 1).astype(np.float32)


def materiales():
    azar = np.random.default_rng(22)
    sube, tono = toga.trama(azar, 170, 512)
    liso = 0.45 + 0.55 * tono[..., None]
    tela, cenefa = muestra("dan-tela.webp"), muestra("dan-cenefa.webp")
    relieve = lambda c: np.clip(0.5 + 1.3 * (c.mean(2) / c.mean() - 1), 0, 2).astype(np.float32)
    return {"tunica": toga.tejido("rombos", entonar(tela, GRIS, 0.68), relieve(tela), 0.95, 2.2), "cenefa": toga.tejido("nubes", entonar(cenefa, PIZARRA, 0.62), relieve(cenefa), 0.80, 1.4), "cosas": toga.cosas(azar),
            "granate": toga.tejido("granate", np.array(GRANATE) * liso, sube, 0.62, 1.0), "crudo": toga.tejido("crudo", np.array(CRUDO) * liso, sube, 0.72, 1.0)}


# --- Corte ------------------------------------------------------------------


def relleno():
    """Un volumen liso bajo el paño: sin él la tela se hundiría entre las piernas."""
    n, puntos = 48, []
    for z, rx, ry in ((0.02, 0.215, 0.180), (0.30, 0.204, 0.170), (0.55, 0.190, 0.156), (0.80, 0.160, 0.130), (0.93, 0.142, 0.108)):
        puntos.append([Vector((math.sin(2 * math.pi * j / n) * rx, ropa.CENTRO_Y - math.cos(2 * math.pi * j / n) * ry, z)) for j in range(n)])
    vs, caras, _, _ = v.rejilla(puntos, lambda i, j: (0, 0), True, lambda i, j: 0)
    malla = bpy.data.meshes.new("relleno")
    malla.from_pydata([tuple(p) for p in vs], [], caras)
    o = bpy.data.objects.new("relleno", malla)
    bpy.context.scene.collection.objects.link(o)
    return o


def medidas(rig):
    b = rig.data.bones
    lejos = b[v.H + "LeftArm"].head_local.x + b[v.H + "LeftForeArm"].length + b[v.H + "LeftArm"].length
    puno = round((lejos + 0.012) / ropa.PASO) * ropa.PASO
    k = puno / 0.618
    toga.ajustar(CINTURA=CINTURA, BAJO=BAJO, LARGO=LARGO, FILAS=FILAS, VUELO=VUELO, PLIEGUES=(0.018, 0.034, 0.25), COSAS=COSAS)
    ropa.ajustar(PUNO=puno, COSTADO=0.176, CINTURA=CINTURA, TALLE=0.395, RECOGE=0.0, FAJA_ALTA=CINTURA + 0.026, FAJA_BAJA=CINTURA - 0.026,
                 FILO=FILO, FILO_DEBAJO=(*FILO[:6], (-0.012, -0.122, 1.226)), ENTRETELA=30, ALZA=0.0055, CANTO=0.0032, DOBLEZ=16, DOBLEZ_PUNO=70, REPASA=10,
                 ANCHO_DENTRO=0.002, ALZA_DENTRO=0.0, ENTRETELA_DENTRO=2,
                 CUELGA=((0.176, 0.290), (0.215, 0.245), (0.27, 0.255), (0.34, 0.290), (0.42, 0.385), (0.50, 0.480), (puno, 0.550)),
                 CADENAS=tuple(c * k for c in (0.33, 0.42, 0.505, 0.590)))


def planchar(malla, puntos, sitio, veces=PLANCHA):
    """Seda gruesa y tiesa: se quedan los pliegues anchos y se van las arrugas. No toca el cinto ni las orillas."""
    p, e = np.array(puntos), np.array([a.vertices[:] for a in malla.edges])
    cuantos = np.bincount(e.ravel(), minlength=len(p))[:, None]
    lados = {}
    for c in malla.polygons:
        for a in c.edge_keys:
            lados[a] = lados.get(a, 0) + 1
    suelto = np.array([0.22 * v.suave(0.03, 0.15, u) if u > 0 else v.suave(0.94, 0.80, abs(t)) if abs(x) < ropa.COSTADO else 1.0 for x, t, u in sitio])
    suelto[[i for a, n in lados.items() if n == 1 for i in a]] = 0

    # El pecho va forrado: no se hunde junto al cuello.
    pecho = suelto * [v.suave(0.23, 0.16, abs(x)) * v.suave(0.0, 0.10, -t) * (u == 0) for x, t, u in sitio]

    def alisa(q, suelto=suelto, veces=veces):
        q = q.copy()
        for _ in range(veces):
            suma = np.zeros_like(q)
            np.add.at(suma, e[:, 0], q[e[:, 1]])
            np.add.at(suma, e[:, 1], q[e[:, 0]])
            q += 0.5 * suelto[:, None] * (suma / cuantos - q)
        return q

    liso = alisa(p)
    for _ in range(1):  # Lo que ha encogido, se devuelve: los hombros y las axilas no cambian de forma.
        liso += alisa(p - liso)
    terso = alisa(liso, pecho, 90)
    liso = terso + alisa(liso - terso, pecho, 90)
    return [Vector(q) for q in liso]


def desdoblar(malla, puntos, vueltas=8):
    """Donde la tela se dobla sobre sí misma hasta pellizcarse, se estira con lo que tiene alrededor."""
    p, e = np.array(puntos), np.array([a.vertices[:] for a in malla.edges])
    cuantos = np.bincount(e.ravel(), minlength=len(p))[:, None]
    lados = {}
    for c in malla.polygons:
        for a in c.edge_keys:
            lados.setdefault(a, []).append(c.index)
    orilla = [i for a, n in lados.items() if len(n) == 1 for i in a]
    pares = np.array([(*a, *n) for a, n in lados.items() if len(n) == 2])
    caras = np.array([(c.vertices[0], c.vertices[1], c.vertices[2], c.vertices[-1]) for c in malla.polygons])
    suma = lambda q: (lambda s: (np.add.at(s, e[:, 0], q[e[:, 1]]), np.add.at(s, e[:, 1], q[e[:, 0]]), s)[-1])(np.zeros_like(q))
    for _ in range(vueltas):
        n = np.cross(p[caras[:, 2]] - p[caras[:, 0]], p[caras[:, 3]] - p[caras[:, 1]])
        n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
        mal = pares[(n[pares[:, 2]] * n[pares[:, 3]]).sum(1) < 0.35]
        if not len(mal):
            break
        cerca = np.zeros((len(p), 1))
        cerca[mal[:, :2].ravel()] = 1
        for _ in range(6):
            cerca = np.maximum(cerca, 0.9 * np.minimum(suma(cerca), 1))
        cerca[orilla] = 0
        for _ in range(12):
            p += 0.5 * cerca * (suma(p) / cuantos - p)
    print("DOBLECES", len(mal))
    return [Vector(q) for q in p]


def abrir(malla, puntos, sitio, veces=250):
    """Las mangas apoyadas, con los pliegues abiertos: cada una se plancha mucho a lo largo del brazo, sin tocar el hombro, y luego
    recupera el grueso que ha perdido cada vuelta de tela."""
    p, e = np.array(puntos), np.array([a.vertices[:] for a in malla.edges])
    x, u = np.abs([s[0] for s in sitio]), np.array([s[2] for s in sitio])
    k = np.where(u == 0, np.interp(x, (0.20, 0.30), (0, 1)), 0)[:, None]
    boca = (u == 0) & (x > ropa.PUNO - 1e-4)
    en_boca = boca[e].all(1)
    ida, vuelta = (np.where(boca[e[:, j]] & ~en_boca, 0, 1.0) for j in (0, 1))  # La boca se alisa solo a lo largo de sí misma.

    def alisa(q):
        q = q.copy()
        cuantos = np.maximum(np.bincount(e[:, 0], ida, len(q)) + np.bincount(e[:, 1], vuelta, len(q)), 1)[:, None]
        for _ in range(veces):
            suma = np.zeros_like(q)
            np.add.at(suma, e[:, 0], q[e[:, 1]] * ida[:, None])
            np.add.at(suma, e[:, 1], q[e[:, 0]] * vuelta[:, None])
            q += 0.5 * k * (suma / cuantos - q)
        return q

    liso = alisa(p)
    for _ in range(2):
        liso += alisa(p - liso)
    return [Vector(q) for q in liso]


def acampanar(rig, puntos, sitio, desde=0.24, tieso=0.45):
    """Abre las mangas, de pie, en la campana del dibujo: la boca va a un óvalo inclinado, cada punto al sitio más cercano, y lo que
    se mueve se reparte brazo arriba. Los pliegues son los de la caída; `tieso`, cuánto se estiran hacia el cono."""
    p, s = np.array(puntos), np.array(sitio)
    manga = s[:, 2] == 0
    xs = np.round(s[:, 0], 5)
    (x0, x1), (y0, y1), (baja, cuelga) = CAMPANA
    for lado, signo in (("Left", 1), ("Right", -1)):
        muneca = np.array(rig.matrix_world @ rig.pose.bones[v.H + lado + "Hand"].head)
        aro = lambda x: (lambda i: i[np.argsort(s[i, 1])])(np.nonzero(manga & (xs == x))[0])
        columnas = sorted({x for x in xs[manga] if x * signo >= desde}, key=abs)
        boca = aro(columnas[-1])
        g = np.linspace(0, 2 * math.pi, 721)
        d, dentro = np.sin(g), 0.5 - 0.5 * np.cos(g + 0.5)  # El vuelo de dentro cuelga más que el de fuera, y redondo.
        ovalo = muneca + np.stack([signo * ((x0 + x1) / 2 + (x1 - x0) / 2 * np.cos(g)), (y0 + y1) / 2 + (y1 - y0) / 2 * d, 0.025 - baja * (d + 1) / 2 - cuelga * dentro**1.5 * ((d + 1) / 2) ** 0.8], 1)
        arco = np.r_[0, np.cumsum(np.linalg.norm(np.diff(ovalo, axis=0), axis=1))]
        t = (s[boca, 1] + 1) / 2
        prueba = [(((q := np.stack([np.interp((giro * t + f) % 1 * arco[-1], arco, ovalo[:, k]) for k in range(3)], 1)) - p[boca]) ** 2).sum() for giro in (1, -1) for f in np.linspace(0, 1, 120, endpoint=False)]
        k = int(np.argmin(prueba))
        giro, f = (1, -1)[k // 120], k % 120 / 120
        meta = lambda t: np.stack([np.interp((giro * t + f) % 1 * arco[-1], arco, ovalo[:, k]) for k in range(3)], 1)
        print("CAMPANA", lado, "vuelta", round(arco[-1], 3), "tela", round(np.linalg.norm(np.diff(p[boca], axis=0), axis=1).sum(), 3), "mueve", round((min(prueba) / len(boca)) ** 0.5, 3))
        def en(anillo, valores, t):
            suyo = s[anillo, 1]
            return np.stack([np.interp(t, np.r_[suyo - 2, suyo, suyo + 2], np.tile(valores[:, k], 3)) for k in range(3)], 1)
        nace, salto = aro(columnas[0]), meta(t) - p[boca]
        origen = p[nace].copy()
        for x in columnas:
            suyos = aro(x)
            w = (abs(x) - abs(columnas[0])) / (abs(columnas[-1]) - abs(columnas[0]))
            tt = s[suyos, 1]
            movido = p[suyos] + en(boca, salto, tt) * w ** 1.25
            cono = en(nace, origen, tt) * (1 - w) + meta((tt + 1) / 2) * w
            p[suyos] = movido + (cono - movido) * tieso * v.suave(0.05, 0.6, w)
    return [Vector(q) for q in p]


def tablear(puntos, sitio, malla):
    """Los pliegues que nacen bajo el cinto, más hondos por los lados y por detrás que por delante, y que ondulan el bajo."""
    nuevo = []
    for p, (_, _, u), arco in zip(puntos, sitio, malla.attributes["arco"].data):
        if u > 0:
            a = 2 * math.pi * arco.vector.x / arco.vector.z
            onda = math.sin(17 * a + 1.7 * math.sin(2 * a + 0.6) + 0.8 * math.sin(5 * a))
            onda = 1 - 2 * (0.5 - 0.5 * onda) ** 1.6  # Lomo ancho y surco estrecho.
            fuera = Vector((p.x, p.y - ropa.CENTRO_Y, 0)).normalized()
            lados = v.suave(0.10, 0.45, abs(a) / math.pi)
            p = p + fuera * onda * (TABLAS[0] * (0.45 + 0.55 * lados) * v.suave(0.0, 0.10, u) * v.suave(0.95, 0.25, u) + TABLAS[1] * (0.60 + 0.40 * lados) * v.suave(0.30, 1.0, u))
        nuevo.append(p)
    return nuevo


def arrimar(puntos, sitio):
    """Los hombros y el pecho, a la medida del dibujo. Va por el sitio de cada punto en el patrón: vale para cualquier postura."""
    nuevo = []
    for p, (x, t, u) in zip(puntos, sitio):
        if u == 0:
            x, t = abs(x), abs(t)
            en_talle = v.suave(ropa.COSTADO + 0.10, ropa.COSTADO, x)  # La manga no llega al cinto: allí acompaña hasta el codo.
            cuanto = (HOMBROS + (PECHO - HOMBROS) * v.suave(0.1, 0.4, t)) * (1 - en_talle * v.suave(0.50, 0.97, t)) * v.suave(0.50, 0.30, x)
            p = Vector((p.x - math.copysign(cuanto * v.suave(0.07, 0.19, abs(p.x)), p.x), p.y, p.z))
        nuevo.append(p)
    return nuevo


def ensanchar(puntos, sitio, cuanto=0.45, desde=0.30):
    """Apoyado, la manga gruesa tampoco se cierra del todo: cada vuelta se abre hacia los lados, más cuanto más cerca de la boca."""
    p, s = np.array(puntos), np.array(sitio)
    xs = np.round(s[:, 0], 5)
    for x in sorted({q for q, u in zip(xs, s[:, 2]) if u == 0 and abs(q) > desde}):
        suyos = (xs == x) & (s[:, 2] == 0)
        p[suyos, 0] += (p[suyos, 0] - p[suyos, 0].mean()) * cuanto * v.suave(desde, ropa.PUNO, abs(x))
    return [Vector(q) for q in p]


def destapar(cuerpo, malla, puntos, sitio):
    """La manga, por fuera del brazo y de los manguitos, en la postura en que esté."""
    maniqui = telas.copia_en_postura(cuerpo, "maniqui")
    piel = ropa.de_objetos(maniqui)
    bpy.data.objects.remove(maniqui, do_unlink=True)
    return ropa.librar_munecas(malla, puntos, sitio, piel, 0.013, 0.004)


def forrar(malla, sitio, caidas):
    """Le da grueso a las bocas de las mangas y al bajo: la tela dobla en la orilla, hace canto y sube un poco por dentro.
    Los puntos nuevos llevan el sitio de los de su orilla. Devuelve el sitio y las caídas, con ellos."""
    n, vecino, orilla = len(sitio), {}, {}
    en_orilla = [(u == 0 and abs(x) > ropa.PUNO - 1e-4) or u > 0.9999 for x, _, u in sitio]
    for c in malla.polygons:
        q = list(c.vertices)
        for a, b in zip(q, q[1:] + q[:1]):
            if en_orilla[a] and en_orilla[b]:
                orilla[a, b] = c.material_index
            elif en_orilla[a] or en_orilla[b]:
                vecino.setdefault(a if en_orilla[a] else b, []).append(b if en_orilla[a] else a)
    puntos = sorted({i for a in orilla for i in a})
    puesto, juntos = {i: k for k, i in enumerate(puntos)}, {i: set() for i in puntos}
    for a, b in orilla:
        juntos[a].add(b)
        juntos[b].add(a)
    perfil = [(0.0014, 0.0), (0.0022, 0.3), (0.0016, 0.8), (0.0, 1.0), (-VUELTA, 1.0)]  # Cuánto sale de la orilla y cuánto se mete, en gruesos.

    def anillos(p):
        normal, p = arrugas.Tela(malla, sitio).normales(np.array(p)), np.array(p)
        N, bordes = normal[puntos], np.array([0 if sitio[i][2] > 0 else math.copysign(1, sitio[i][0]) for i in puntos])
        for k in (-1, 0, 1):  # Hacia fuera de la manga o de la falda, vaya como vaya la malla.
            q = p[puntos][bordes == k]
            N[bordes == k] *= np.sign(((q - q.mean(0)) * N[bordes == k]).sum())
        F = np.array([p[i] - np.mean([p[k] for k in vecino[i]], axis=0) for i in puntos])
        for _ in range(14):  # Sin saltos de un punto a otro.
            N, F = (q + np.array([q[[puesto[k] for k in juntos[i]]].mean(0) for i in puntos]) for q in (N, F))
            N, F = N / np.linalg.norm(N, axis=1, keepdims=True), F / np.linalg.norm(F, axis=1, keepdims=True)
        F -= N * (F * N).sum(1, keepdims=True)
        F /= np.maximum(np.linalg.norm(F, axis=1, keepdims=True), 1e-9)
        return [Vector(q) for sale, hondo in perfil for q in p[puntos] + F * sale - N * hondo * CANTO_TELA]

    nuevas = [[*p, *anillos(p)] for p in caidas]
    bm = bmesh.new()
    bm.from_mesh(malla)
    bm.verts.ensure_lookup_table()
    canto = bm.verts.layers.float.new("canto")
    patron, arco = (bm.verts.layers.float_vector[k] for k in ("patron", "arco"))
    andado = np.cumsum([0.003, 0.002, 0.003, 0.002, VUELTA])  # El tejido sigue por el canto.
    filas = [[bm.verts[i] for i in puntos]]
    for sigue in andado:
        filas.append([bm.verts.new(w.co, w) for w in filas[0]])
        for w in filas[-1]:
            w[canto] = 1
            w[arco] += Vector((0, sigue, 0)) if w[patron][2] > 0 else Vector((math.copysign(sigue, w[patron][0]), 0, 0))
    for (a, b), mat in orilla.items():
        a, b = puesto[a], puesto[b]
        for f, g in zip(filas, filas[1:]):
            cara = bm.faces.new((f[b], f[a], g[a], g[b]))
            cara.material_index, cara.smooth = mat, True
    bm.to_mesh(malla)
    bm.free()
    assert len(malla.vertices) == n + len(perfil) * len(puntos) == len(nuevas[0])
    print("CANTO", len(puntos), "puntos de orilla")
    return [*sitio, *(sitio[i] for _ in perfil for i in puntos)], *nuevas


def dibujar(paño, sitio, mats):
    """El tejido, a medida, y las cenefas del bajo y de las mangas."""
    malla = paño.data
    malla.materials.clear()
    malla.materials.append(mats["tunica"])
    malla.materials.append(mats["cenefa"])
    capa = malla.uv_layers.new(name="UVMap")
    arcos = [d.vector for d in malla.attributes["arco"].data]
    fila = math.ceil((1 - CENEFA / LARGO) * FILAS) / FILAS - 1e-4
    xs = sorted({round(abs(s[0]), 5) for s in sitio})
    borde = min(xs, key=lambda x: abs(x - (ropa.PUNO - PUNO)))
    penultima = xs[-2]
    columnas = sorted({round(s[0], 5) for s in sitio if s[2] > 0})
    k = min(range(len(columnas)), key=lambda k: abs(columnas[k] - CANTO))
    orilla = {columnas[k], columnas[k + 1]}
    for c in malla.polygons:
        p, q = [sitio[k] for k in c.vertices], [arcos[k] for k in c.vertices]
        falda, ancho = max(s[2] for s in p) > 0, [a.x for a in q]
        vuelta = max(a.z for a in q)
        if falda and max(ancho) - min(ancho) > 0.5:
            ancho = [a if a > 0 else a + vuelta for a in ancho]
        bajo, puno = min(s[2] for s in p) > fila, not falda and all(abs(s[0]) > borde - 1e-4 for s in p)
        suyas = [round(s[0], 5) for s in p]
        ribete = bajo and min(s[2] for s in p) > 1 - 1 / FILAS - 1e-4 or puno and all(abs(s[0]) > penultima - 1e-4 for s in p)  # La orilla, de la tela de la túnica.
        canto = falda and not bajo and max(s[1] for s in p) < 0 and set(suyas) <= orilla and columnas[k] in suyas  # Una orilla lisa.
        c.material_index = 1 if (bajo or puno or canto) and not ribete else 0
        c.use_smooth = True
        for b, s, a, x in zip(c.loop_indices, p, q, ancho):
            if ribete:
                uv = (x / TELA, a.y / TELA)
            elif bajo:  # Que el dibujo case al dar la vuelta.
                veces = max(round(vuelta / (LARGA * CENEFA)), 1)
                uv = (0.004 + 0.992 * (s[2] - fila) / (1 - fila), x / vuelta * veces)
            elif canto:
                uv = (0.004 + 0.045 * ((x - min(ancho)) / max(max(ancho) - min(ancho), 1e-6)), a.y / 0.5)
            elif puno:
                uv = (0.004 + 0.992 * (abs(s[0]) - borde) / (ropa.PUNO - borde), a.y * (1 if s[1] < 0 else -1) / (LARGA * PUNO))
            else:
                uv = (x / TELA, a.y / TELA)
            capa.data[b].uv = uv


# --- Cuellos ----------------------------------------------------------------


def con_el_cuello(puntos, sitio, reparto, en_piel):
    """La túnica, junto a su cuello, se mueve con el pecho y la nuca, no con el hombro: si no, al inclinarse lo tapaba a mordiscos.
    El cuello se cose luego a ella, así que van los dos a una."""
    camino = [Vector((x * s, y, z)) for s in (-1, 1) for x, y, z in v.curva([Vector(p) for p in FILO], 90)[0]]
    nuevo = []
    for p, (_, _, u), suyo in zip(puntos, sitio, reparto):
        k = 0
        if u == 0 and p.z > 1.26:
            k = v.suave(1.26, 1.36, p.z) * v.suave(SOLAPA / 2 + 0.085, SOLAPA / 2 + 0.012, min((p - q).length for q in camino))
        if k > 0:
            piel, total = en_piel(p), sum(suyo.values()) or 1
            todo = sum(piel.values()) or 1
            suyo = {h: suyo.get(h, 0) / total * (1 - k) + piel.get(h, 0) / todo * k for h in {**suyo, **piel}}
        nuevo.append(suyo)
    return nuevo


def cuellos(rig, tronco, torso, radio, mats, cosido):
    """Tres solapas, una dentro de otra: la cruda, la granate y, encima, la de nubes. Todas siguen el mismo camino."""
    capas, debajo, tronco_ = [], torso, ropa.de_objetos(tronco)
    for nombre, asoma, tela, alza, canto in (("crudo", ASOMA[1], "crudo", 0.0022, 0.0032), ("granate", ASOMA[0], "granate", 0.0024, 0.0032), ("nubes", 0, "cenefa", 0.0072, 0.0060)):
        ancho = SOLAPA + 2 * asoma
        ropa.ajustar(ANCHO_FILO=ancho, ALZA=alza, CANTO=canto)
        suyas = []
        for o in ropa.cuello(rig, tronco, debajo, radio, {"brocado": mats[tela], "seda": mats[tela]}, cosido):
            if "filo" not in o.name:
                bpy.data.objects.remove(o, do_unlink=True)
                continue
            toga.tensar(o)
            if o.name == "cuello-filo-L":  # Donde se cruzan, el de encima pasa holgado.
                for w in o.data.vertices:
                    w.co.y -= 0.0030 * v.suave(1.18, 1.23, w.co.z) * v.suave(1.36, 1.30, w.co.z)
            medio = [o.data.vertices[20 * 9 + j].co for j in (0, 8)]
            del_reves = abs(medio[0].x) > abs(medio[1].x)  # La columna 0, por fuera.
            linea = np.array([o.data.vertices[i * 9 + 4].co for i in range(72)])
            largo = np.r_[0, np.cumsum(np.linalg.norm(np.diff(linea, axis=0), axis=1))]
            uvs = o.data.uv_layers.active.data
            for cara in o.data.polygons:
                for b, k in zip(cara.loop_indices, cara.vertices):
                    i, j = divmod(k, 9)
                    q = (8 - j if del_reves else j) / 8  # 0, junto a la piel.
                    uvs[b].uv = (0.004 + 0.992 * q, largo[i] / (LARGA * SOLAPA)) if tela == "cenefa" else (q * ancho / 0.08, largo[i] / 0.08)
            ropa.colocar(o, [w.co.copy() for w in o.data.vertices], ropaje.suavizar(o.data, [cosido(w.co) for w in o.data.vertices]))
            if asoma:  # Lo que queda bajo la de encima, fuera.
                bm = bmesh.new()
                bm.from_mesh(o.data)
                sobra = []
                for cara in bm.faces:
                    q = np.mean([(8 - w.index % 9 if del_reves else w.index % 9) for w in cara.verts]) / 8 * ancho
                    medio = cara.calc_center_median()
                    if q > asoma + 0.030 or medio.z < CRUCE:
                        sobra.append(cara)
                bmesh.ops.delete(bm, geom=sobra, context="FACES")
                bm.to_mesh(o.data)
                bm.free()
            if nombre == "crudo":  # En la nuca va más baja y rodea el cuello sin meterse en él.
                for w in o.data.vertices:
                    w.co.z -= 0.021 * v.suave(-0.05, 0.02, w.co.y)
                    pie, normal, _, lejos = tronco_.find_nearest(w.co)
                    if w.co.z > 1.40 and (w.co - pie).dot(normal) < (hueco := 0.0025 + 0.0150 * v.suave(-0.07, -0.02, w.co.y)):  # Luego el cuello se ensancha hasta el del retrato.
                        w.co = pie + normal * hueco
                o.data.normals_split_custom_set([(0, 0, 0)] * len(o.data.loops))
                for cara in o.data.polygons:
                    pie, normal, *_ = tronco_.find_nearest(cara.center)
                    if cara.normal.dot(normal) < 0:
                        cara.flip()
                o.data.update()
            o.name = f"solapa-{nombre}-{'L' if o.name.endswith('L') else 'R'}"
            suyas.append(o)
        capas.append(suyas)
        debajo = ropaje.solo(debajo, lambda f: True, "debajo")  # La siguiente se apoya también en esta.
        bm = bmesh.new()
        bm.from_mesh(debajo.data)
        for o in suyas:
            bm.from_mesh(o.data)
        bm.to_mesh(debajo.data)
        bm.free()
    for _ in range(3):  # Y ninguna asoma por encima de la que la tapa.
        for k in (1, 0):
            for o in capas[k]:
                toga.asentar(o, capas[k + 1])
    return [o for c in capas for o in c]


# --- Cinto y jade -----------------------------------------------------------


def cinto(rig, talle, mat):
    """Correa ancha de cuero negro, ribeteada, con una placa de bronce embutida de plata y remaches."""
    taller, n, alto = toga.Taller(), 120, 0.0335
    pesos = ropaje.pesos(0.0, -1.0, 0.05)
    radio = np.max([np.array(ropa.contorno(talle, (CINTURA + z,), n, 0.0)) for z in (-0.032, -0.016, 0.0, 0.016, 0.032)], axis=0)
    for _ in range(4):
        radio = np.maximum(radio, (np.roll(radio, 1) + np.roll(radio, -1)) / 2)
    def punto(j, sale, z):
        a, r = 2 * math.pi * j / n, radio[int(j) % n] * (1 - j % 1) + radio[(int(j) + 1) % n] * (j % 1) + sale
        return Vector((math.sin(a) * r, ropa.CENTRO_Y - math.cos(a) * r, CINTURA + z))
    perfil = ((-0.003, -alto + 0.001), (0.0030, -alto), (0.0050, -alto + 0.0015), (0.0050, -alto + 0.0050), (0.0040, -alto + 0.0062), (0.0044, 0.0),
              (0.0040, alto - 0.0062), (0.0050, alto - 0.0050), (0.0050, alto - 0.0015), (0.0030, alto), (-0.003, alto - 0.001))
    vivo = ((-0.003, -alto - 0.0062), (0.0012, -alto - 0.0070), (0.0026, -alto - 0.0055), (0.0026, -alto + 0.003))  # Asoma por detrás una banda de paño.
    for s in (1, -1):
        taller.rejilla([[punto(j, sale, s * z) for j in range(n)] for sale, z in vivo[::s]], "pizarra", pesos)
    taller.rejilla([[punto(j, sale, z) for j in range(n)] for sale, z in perfil], "cuero", pesos, uv=lambda i, j: toga.en("cuero", abs((j / n * 6) % 2 - 1), i / 10))

    def ejes(j):
        fuera = (punto(j, 1, 0) - punto(j, 0, 0)).normalized()
        x = Vector((0, 0, 1)).cross(fuera).normalized()
        return x, fuera, fuera.cross(x)

    # La placa sigue la curva del talle.
    centro, medio, alta = 0.0, 10.0, 0.0265
    anillos = []
    for z, sale in ((-alta, 0.004), (-alta + 0.0015, 0.0080), (alta - 0.0015, 0.0080), (alta, 0.004)):
        anillos.append([punto(centro + medio * (2 * k / 24 - 1), sale, z) for k in range(25)])
    taller.rejilla(anillos, "bronce", pesos, False)
    for s in (-1, 1):
        x, y, z = ejes(centro + s * medio)
        taller.caja(punto(centro + s * medio, 0.0055, 0), (x, y, z), (0.0022, 0.0040, alta), "bronce", pesos, 0.4)
    en_placa = lambda a, h, sale=0.0084: punto(centro + medio * a, sale, h * alta)
    marco = [(-0.88, -0.78), (0.88, -0.78), (0.88, 0.78), (-0.88, 0.78), (-0.88, -0.78)]
    borde = [en_placa(a + (c - a) * t, b + (d - b) * t) for (a, b), (c, d) in zip(marco, marco[1:]) for t in np.linspace(0, 1, 10, endpoint=False)]
    taller.tubo(borde + borde[:1], 0.0011, "plata", pesos, 6)
    for s in (1, -1):  # Volutas de plata, enfrentadas, y un rombo en medio.
        for g in (1, -1):
            linea = [en_placa(s * (0.46 + 0.27 * (1 - 0.82 * t) * math.cos(8.5 * t)), g * (0.30 + 0.34 * (1 - 0.82 * t) * math.sin(8.5 * t)) * 1.0) for t in np.linspace(0, 1, 26)]
            taller.tubo(linea, lambda t: 0.0012 * (1 - 0.35 * t), "plata", pesos, 5)
    rombo = [en_placa(0.13 * a, 0.52 * b) for a, b in ((0, 1), (1, 0), (0, -1), (-1, 0), (0, 1))]
    taller.tubo([p for a, b in zip(rombo, rombo[1:]) for p in (a, (a + b) / 2)] + rombo[-1:], 0.0012, "plata", pesos, 5)
    for j in (centro + medio + 6.5, centro + medio + 15, centro - medio - 6.5, centro - medio - 15):  # Remaches.
        x, y, z = ejes(j)
        aro = lambda r, sale: [punto(j, sale, 0) + (x * math.cos(2 * math.pi * k / 14) + z * math.sin(2 * math.pi * k / 14)) * r for k in range(14)]
        taller.rejilla([aro(r, sale) for r, sale in ((0.0078, 0.0040), (0.0076, 0.0058), (0.0060, 0.0064), (0.0050, 0.0078), (0.0028, 0.0092), (0.0002, 0.0096))], "bronce", pesos)
    return taller.pieza("cinto", rig, mat)


def jade(rig, falda, mat, grados=42):
    """En su izquierda, colgado del cinto: cuenta, dragón de jade enroscado, otra cuenta y borla."""
    taller, pesos = toga.Taller(), {"Hips": 1}
    a = math.radians(grados)
    d = Vector((math.sin(a), -math.cos(a), 0))
    zs = np.linspace(CINTURA - 0.05, 0.56, 14)
    r = []
    for z in zs:  # Descansa en lo más salido de la falda, y de ahí cae a plomo o hacia fuera.
        q = [falda.ray_cast(Vector((0, ropa.CENTRO_Y, z)) + e * 0.5, -e, 0.5)[0] for e in (Vector((math.sin(a + g), -math.cos(a + g), 0)) for g in (-0.10, -0.05, 0, 0.05, 0.10))]
        r.append(max(((p - Vector((0, ropa.CENTRO_Y, z))).dot(d) for p in q if p), default=0.16))
    r = np.maximum.accumulate(r)
    for _ in range(3):
        r[1:-1] = np.maximum(r[1:-1], (r[:-2] + r[2:]) / 2)
    # Cuelga a plomo: solo sale hacia delante lo que lo empuja la falda.
    fijo = d.x * r[0]
    fondo = []
    for z in zs:
        q = [falda.ray_cast(Vector((fijo + e, -0.6, z)), Vector((0, 1, 0)), 0.6)[0] for e in (-0.036, -0.024, -0.012, 0, 0.012, 0.024, 0.036)]
        fondo.append(min((p.y for p in q if p), default=-0.15))
    fondo = np.minimum.accumulate(fondo)
    for _ in range(3):
        fondo[1:-1] = np.minimum(fondo[1:-1], (fondo[:-2] + fondo[2:]) / 2)
    en = lambda z, sale=0.0, lado=0.0: Vector((fijo, float(np.interp(-z, -zs, fondo)), z)) + d * sale + Vector((lado, -0.011, 0))
    x = Vector((0, 0, 1)).cross(d).normalized()

    def cordon(z0, z1, grueso=0.0022, lado=0.0):
        taller.tubo([en(z0 + (z1 - z0) * t, 0.002, lado) for t in np.linspace(0, 1, 18)], lambda t: grueso * (1 + 0.16 * math.sin(75 * t)), "granate", pesos, 6)

    def cuenta(z, radio, cosa, alarga=1.0):
        anillos = [[en(z, 0.004) + (x * math.cos(q) + d * math.sin(q)) * radio * max(math.sin(math.pi * t), 0.02) + Vector((0, 0, -math.cos(math.pi * t) * radio * alarga)) for q in (2 * math.pi * k / 14 for k in range(14))] for t in np.linspace(0, 1, 9)]
        taller.rejilla(anillos, cosa, pesos)

    for lado in (-0.0022, 0.0022):
        cordon(CINTURA - 0.016, 0.925, lado=lado)
    cuenta(0.918, 0.0075, "jade", 1.1)
    cordon(0.912, 0.880)
    # El dragón: un cuerpo que se enrosca en ce, con la cabeza vuelta hacia la cola.
    c, R = 0.845, 0.0295
    cuerpo, gordo = [], []
    for t in np.linspace(0, 1, 46):
        g = math.radians(118 - 318 * t)
        k = R * (1.0 + 0.05 * math.sin(3 * math.pi * t))
        cuerpo.append((k * math.cos(g), k * math.sin(g)))
        gordo.append(0.0092 * v.suave(-0.03, 0.10, t) * (1 - 0.62 * v.suave(0.70, 1.0, t)))
    def lomo(puntos, anchos, hondo, m=12):
        anillos = []
        for i, (px, pz) in enumerate(puntos):
            q0, q1 = puntos[max(i - 1, 0)], puntos[min(i + 1, len(puntos) - 1)]
            tx, tz = q1[0] - q0[0], q1[1] - q0[1]
            l = math.hypot(tx, tz) or 1
            nx, nz = -tz / l, tx / l
            anillos.append([en(c, 0.0055 + hondo * math.sin(q)) + x * (px + nx * anchos[i] * math.cos(q)) + Vector((0, 0, pz + nz * anchos[i] * math.cos(q))) for q in (2 * math.pi * k / m for k in range(m))])
        taller.rejilla(anillos, "jade", pesos)
    lomo(cuerpo, gordo, 0.0038)
    # Hocico, cuerno, garras y cresta.
    lomo([(-0.0125, 0.0215), (-0.0050, 0.0190), (0.0030, 0.0130), (0.0075, 0.0070)], [0.0085, 0.0080, 0.0058, 0.0022], 0.0040)
    lomo([(-0.0060, 0.0240), (0.0020, 0.0270), (0.0100, 0.0240), (0.0135, 0.0175)], [0.0036, 0.0034, 0.0027, 0.0008], 0.0028)
    for g, l in ((195, 0.0085), (250, 0.0095), (305, 0.0085), (150, 0.0070)):
        e = math.radians(g)
        p = np.array((math.cos(e), math.sin(e)))
        q = np.array((-p[1], p[0]))
        lomo([tuple(p * (R + 0.004)), tuple(p * (R + 0.004 + 0.7 * l) + q * 0.0035), tuple(p * (R + 0.004 + 0.75 * l) + q * 0.0100)], [0.0050, 0.0036, 0.0006], 0.0026)
    for g in range(100, -190, -24):  # Volutas grabadas en el lomo.
        e = math.radians(g)
        if g < 86:
            taller.tubo([en(c, 0.0092) + x * (R * math.cos(e) + 0.0042 * (1 - 0.7 * t) * math.cos(7 * t)) + Vector((0, 0, R * math.sin(e) + 0.0042 * (1 - 0.7 * t) * math.sin(7 * t))) for t in np.linspace(0, 1, 12)], 0.0008, "jade", pesos, 4)
    cordon(0.876, 0.866)
    cordon(0.822, 0.775)
    cuenta(0.770, 0.0062, "jade", 1.1)
    cordon(0.764, 0.735)
    cuenta(0.728, 0.0072, "granate", 1.2)
    # La borla: hilos sueltos alrededor de un haz.
    azar = np.random.default_rng(3)
    alto, bajo = 0.722, 0.612
    anillos = [[en(alto + (bajo - alto) * t, 0.006) + (x * math.cos(q) + d * math.sin(q)) * float(np.interp(t, (0, 0.08, 0.16, 0.5, 0.97, 1), (0.004, 0.0065, 0.0058, 0.0085, 0.0092, 0.0004))) * (1 + 0.10 * math.sin(9 * q)) for q in (2 * math.pi * k / 20 for k in range(20))] for t in np.linspace(0, 1, 16)]
    taller.rejilla(anillos, "granate", pesos)
    for k in range(30):
        q, largo = azar.uniform(0, 6.3), azar.uniform(0.95, 1.08)
        fuera = x * math.cos(q) + d * math.sin(q)
        taller.tubo([en(alto + (bajo - alto) * t * largo, 0.006) + fuera * (0.0055 + 0.0045 * t) for t in np.linspace(0.05, 1, 7)], 0.0007, "granate", pesos, 3)
    return taller.pieza("jade", rig, mat)


# --- Conjunto ---------------------------------------------------------------


def vestir(cuerpo, rig, postura, doblada):
    """`cuerpo`, entero y en su postura. La tela cae con los brazos colgando, con los codos doblados y apoyado en una baranda."""
    medidas(rig)
    mats, hueco, puesto = materiales(), relleno(), telas.copia_en_postura(cuerpo, "puesto")
    otras = {"_codo": doblada, "_apoyo": ropaje.apoyado(rig, "apoyado-principe.json")}
    paño, final, sitio, caidas = ropa.tunica(cuerpo, rig, postura, (55, 60), alarga=toga.alargar(cuerpo), agarra=toga.sujeta, obstaculos=[hueco],
                                             luego=[(doblada, (45, 45)), (postura, (35, 25)), (otras["_apoyo"], (60, 60))], engorda=0.013, abriga=0.014)
    caidas = [caidas[0], caidas[2]]  # Antes de apoyarse vuelve a colgar: si no, la manga se lleva los dobleces del codo.
    bpy.data.objects.remove(hueco, do_unlink=True)
    sitio, final, *caidas = ropaje.afinar(paño.data, sitio, final, *caidas)
    tela, crudas = arrugas.Tela(paño.data, sitio), dict(zip(arrugas.CAIDAS, (final, *caidas)))
    finas = {k: arrugas.finas(tela, planchar(paño.data, q, sitio, REPASO), planchar(paño.data, q, sitio), sitio, 0.44 * (k == "apoyo")) for k, q in crudas.items()}
    final, *caidas = (planchar(paño.data, q, sitio) for q in (final, *caidas))
    for k, p in enumerate(otras.values()):
        volver = ropaje.posar(rig, p)
        caidas[k] = ropaje.rematar(cuerpo, paño.data, caidas[k], sitio, 0.013, (3, 2, 3), 0.10)  # Por encima de los manguitos.
        volver()
    final = ropaje.rematar(cuerpo, paño.data, ropaje.redondear(paño.data, final, sitio, 60, 0.0007), sitio, 0.010)
    final, *caidas = (arrimar(q, sitio) for q in (final, *caidas))
    final = destapar(cuerpo, paño.data, acampanar(rig, final, sitio), sitio)
    final, *caidas = (desdoblar(paño.data, q) for q in (final, *caidas))
    final, *caidas = (tablear(q, sitio, paño.data) for q in (final, *caidas))
    volver = ropaje.posar(rig, otras["_apoyo"])
    caidas[1] = destapar(cuerpo, paño.data, ensanchar(abrir(paño.data, caidas[1], sitio), sitio), sitio)
    volver()
    cuantos = len(sitio)
    sitio, final, *caidas = forrar(paño.data, sitio, (final, *caidas))
    finas = {k: np.pad(q, ((0, len(sitio) - cuantos), (0, 0))) for k, q in finas.items()}
    dibujar(paño, sitio, mats)
    arrugas.plano(paño.data, sitio)
    arrugas.hornear(paño.data, sitio, {"pie": final, "codo": caidas[0], "apoyo": caidas[1]}, finas, PLIEGUES, cuantos)
    ropa.huesos_manga(rig, ropa.Paño([p for p, s in zip(final, sitio[:cuantos]) if s[2] == 0], [s for s in sitio[:cuantos] if s[2] == 0]))
    reparto = ropaje.suavizar(paño.data, [ropaje.pesos(*s) for s in sitio], 10)
    tronco = ropaje.sin_brazos(cuerpo, "tronco")
    reparto = con_el_cuello(final, sitio, reparto, ropa.pesos_de(tronco))
    ropa.colocar(paño, final, reparto)
    # Cada caída, en su postura: `colocar` deshace los huesos con la que esté puesta.
    for (nombre, p), caida in zip(otras.items(), caidas):
        otro = paño.copy()
        otro.data = paño.data.copy()
        bpy.context.scene.collection.objects.link(otro)
        ropa.colocar(otro, caida, reparto)
        ropaje.segunda_caida(paño, otro, rig, sitio, p, nombre)
        bpy.data.objects.remove(otro, do_unlink=True)

    torso = ropaje.solo(paño, lambda f: all(sitio[w.index][2] == 0 and abs(sitio[w.index][0]) < 0.180 for w in f.verts), "torso")
    talle = ropaje.solo(paño, lambda f: all(sitio[w.index][2] < 0.25 and abs(sitio[w.index][0]) < 0.190 for w in f.verts), "talle")
    faldon = ropaje.solo(paño, lambda f: all(sitio[w.index][2] > 0 for w in f.verts), "faldon")
    ceñido = ropa.de_objetos(talle)
    radios = ropa.contorno(ceñido, (CINTURA,), 96, 0.0)

    def radio(j, z):
        a = int(math.floor(j)) % 96
        return radios[a] * (1 - j % 1) + radios[(a + 1) % 96] * (j % 1) + 0.003

    solapas = cuellos(rig, tronco, torso, radio, mats, ropa.pesos_de(torso))
    prendas = [paño, *solapas]
    ropa.ajustar(FILO=tuple((x + 0.012 * (x > 0.02), y, z) for x, y, z in FILO))  # El corte, bien metido bajo el cuello.
    ropa.abrir_escote(paño, lambda f: f.calc_center_median().z > CINTURA and f.calc_center_median().y < 0.052)
    for _ in range(3):
        toga.asentar(paño, [o for o in solapas if "nubes" in o.name])
    prendas += toga.zapatos(rig, mats["cosas"])
    prendas.append(cinto(rig, ceñido, mats["cosas"]))
    prendas.append(jade(rig, ropa.de_objetos(faldon), mats["cosas"]))
    prendas += [ropaje.manguito(cuerpo, rig, *q, dobla=k) for *q, k in (("puno-crudo", mats["crudo"], 0.0080, 1.11, 0.7), ("puno-granate", mats["granate"], 0.0130, 1.055, 0.25))]
    ropaje.sombrear(prendas, paño)
    for o in prendas:
        if o.data.materials[0].name != "cosas" and "puno" not in o.name:
            toga.ahondar(o)
    for o in [tronco, puesto, torso, talle, faldon, *(o for o in bpy.data.objects if o.name.startswith("debajo"))]:
        bpy.data.objects.remove(o, do_unlink=True)
    ropa.guardar(prendas, rig)
    for o in prendas:
        o.name = "tunica-" + o.name
    return prendas
