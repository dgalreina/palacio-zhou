"""La ropa de Shen, el escriba: túnica de trabajo hasta la rodilla, cruzada y con cenefas de meandros, sobre otra verde
que asoma por el bajo; pañuelo de lino al cuello, pantalones recogidos en el tobillo, zapatos de punta cuadrada y cinto
de cuero con lo de escribir: cuchillo de raspar, piedra de afilar, bolsa y, en el brazo, un manojo de tablillas.

La túnica es un solo paño, cortado y dejado caer como el hanfu (ropa.py), con las manos ya juntas dentro de las mangas.
Los pantalones también caen: van más largos que la pierna y sujetos arriba y abajo, y de ahí salen sus bolsas."""
import math

import bmesh
import bpy
import numpy as np
from mathutils import Vector

import animacion
import bordado
import ropa
import ropaje
import sedas
import telas
import vestuario as v

HOLLIN, HOLLIN_CLARO = (0.022, 0.0165, 0.0155), (0.052, 0.041, 0.038)
ALMAGRE = (0.155, 0.023, 0.017)
LINO, MUSGO = (0.62, 0.56, 0.475), (0.074, 0.078, 0.040)
TELA = 0.24  # Metros que cubre el tejido antes de repetirse.
CINTURA, BAJO = 1.060, 0.405  # Del cinto y del filo de la túnica al suelo.
LARGO, FILAS = CINTURA - BAJO, 44
PLIEGUES = (0.006, 0.030, 0.5)  # Lo hondas que nacen las ondas de la falda: por delante, lo que se suma en los lados y a qué altura están enteras.
VUELO = (0.285, 0.235)  # Lo que abre el bajo, a lo ancho y a lo hondo.
CENEFA, PUNO, SOLAPA, LISA = 0.098, 0.080, 0.068, 0.017  # Ancho de los meandros del bajo, de las mangas y del cuello, que lleva una orilla negra lisa junto al pañuelo.
FILO = ((-0.016, 0.049, 1.450), (0.050, 0.036, 1.452), (0.082, -0.011, 1.437), (0.072, -0.058, 1.396), (0.048, -0.094, 1.340),
        (0.016, -0.118, 1.272), (-0.032, -0.128, 1.195), (-0.080, -0.122, 1.125), (-0.112, -0.105, 1.050))
GRECA = 0.8  # Lo que ocupa el dibujo en la imagen de los meandros; lo demás es liso.
VUELTA = 0.080  # De la cenefa de la manga a su boca: con las manos juntas, las dos bocas se pliegan una contra otra.
SEPARADAS = {"Left": ((0.165, -0.330, 1.060), Vector((-0.45, 0.10, -1)), Vector((-0.10, -1, 0.10))),
             "Right": ((-0.165, -0.330, 1.060), Vector((0.45, 0.10, -1)), Vector((0.10, -1, 0.10)))}
# Cada cosa pequeña lleva su trozo de una misma imagen: (color, rugosidad, metal, grano).
COSAS = {"cuero": ((0.030, 0.019, 0.013), 0.55, 0, 0.25), "bronce": ((0.100, 0.076, 0.046), 0.60, 0.60, 0.6), "bambu": ((0.42, 0.225, 0.085), 0.55, 0, 0.30),
         "granate": ((0.062, 0.024, 0.019), 0.88, 0, 0.30), "piedra": ((0.060, 0.044, 0.036), 0.85, 0, 0.25), "zapato": ((0.0140, 0.0105, 0.0088), 0.92, 0, 0.25),
         "suela": ((0.155, 0.105, 0.066), 0.85, 0, 0.30), "cuerda": ((0.020, 0.015, 0.013), 0.85, 0, 0.35)}


def ajustar(**medidas):
    """Cambia el talle y el largo: con los de serie se corta para Shen."""
    globals().update(medidas)


# --- Telas ------------------------------------------------------------------


def trama(azar, hilos, lado, alto=None):
    """Tejido basto, hilo a hilo: devuelve la altura y el tono, que varía de un hilo a otro y a lo largo de cada uno."""
    alto = alto or lado
    n = round(hilos * alto / lado)
    x, y = np.arange(lado) / lado * hilos, np.arange(alto) / alto * n
    a, b = x.astype(int), y.astype(int)
    ondula = lambda m, largo: np.array([np.interp(np.arange(largo) / largo * 9, np.arange(10), np.r_[q, q[:1]]) for q in azar.normal(0, 1, (m, 9))])
    urdimbre = (azar.normal(1, 0.11, hilos)[:, None] + 0.10 * ondula(hilos, alto))[a].T
    pasada = (azar.normal(1, 0.11, n)[:, None] + 0.10 * ondula(n, lado))[b]
    px, py = np.sin(np.pi * (x % 1))[None], np.sin(np.pi * (y % 1))[:, None]
    encima = ((a[None] + b[:, None]) % 2).astype(float)
    sube = np.where(encima > 0, px * (0.55 + 0.45 * py), py * (0.55 + 0.45 * px))
    tono = np.where(encima > 0, urdimbre, pasada) * (0.52 + 0.60 * sube)
    return sube.astype(np.float32), np.clip(tono, 0.2, 2.2).astype(np.float32)


def tejido(nombre, color, alza, rugosidad, fuerza=1.6):
    mat = v.material(nombre, v.imagen(nombre, color.astype(np.float32)), rugosidad)
    bordado.capas(mat, bordado.imagen_datos(nombre + "-relieve", bordado.normales(alza, fuerza)))
    mat.node_tree.nodes["Principled BSDF"].inputs["Specular IOR Level"].default_value = 0.18
    sedas.teñible(mat)
    return mat


def meandros(azar):
    """La cenefa: un meandro que se enrosca a un lado y a otro, tejido en almagre sobre el negro. u, a lo ancho."""
    celda, ancho = 32, 16 * 32
    alto = 20 * celda
    f = bordado.Lienzo(ancho, alto)
    camino = ((0, 10), (0, 0), (10, 0), (10, 8), (2, 8), (2, 2), (8, 2), (8, 6), (4, 6), (4, 4), (6, 4))  # Una espiral cuadrada, tan ancha la raya como el hueco.
    for y0, da in ((0, lambda x: x), (10, lambda x: 10 - x)):
        f.hilo([((3 + da(x)) * celda, (0.5 + y0 + y) * celda) for x, y in camino], lambda t: 0.98 * celda)
    yy = np.linspace(-20, alto + 20, 900)
    for x in (0.95, 15.05):
        f.hilo(np.stack([np.full_like(yy, x * celda), yy], 1), lambda t: 0.80 * celda)
    dibujo = np.clip((1 - f.cerca) * 9, 0, 1)
    dibujo = np.pad(dibujo, ((0, 0), (0, ancho // 4)))  # A la derecha, un quinto sin dibujo: la orilla lisa del cuello (`GRECA`).
    ancho += ancho // 4
    sube, tono = trama(azar, 110, ancho, alto)
    fondo = np.array(HOLLIN) * 1.05 * (1 - dibujo[..., None]) + np.array(ALMAGRE) * dibujo[..., None]
    return tejido("meandros", fondo * tono[..., None], sube * 0.7 + dibujo * 0.9, 0.90)


def cosas(azar):
    """Una imagen con cuero, bronce, bambú…, para que todo lo menudo se dibuje de una vez."""
    lado = 256
    nube = lambda n: np.array(bpy_ruido(azar, n, lado))
    color, datos, alza = (np.zeros((2 * lado, 4 * lado, k), np.float32) for k in (3, 3, 1))
    for k, (nombre, (rgb, rugosidad, metal, grano)) in enumerate(COSAS.items()):
        zona = np.s_[(k // 4) * lado:(k // 4 + 1) * lado, (k % 4) * lado:(k % 4 + 1) * lado]
        g = 0.6 * nube(6) + 0.4 * nube(40)
        if nombre == "bambu":  # Fibras a lo largo.
            g = 0.35 * nube(5) + np.repeat(azar.normal(0, 0.55, (1, lado)), lado, 0)
        if nombre == "bronce":  # Verdín en lo hondo.
            verdin = np.clip(nube(9) - 0.55, 0, 1)[..., None]
            base = np.array(rgb) * (1 - verdin) + np.array((0.075, 0.115, 0.080)) * verdin
        else:
            base = np.array(rgb)
        if nombre in ("granate", "zapato", "cuerda"):
            sube, tono = trama(azar, 40, lado)
            color[zona] = base * tono[..., None] * (1 + 0.5 * grano * g[..., None])
            alza[zona] = sube[..., None] * 0.7
        else:
            color[zona] = base * np.clip(1 + grano * g, 0.3, 2)[..., None]
            alza[zona] = 0.35 * g[..., None]
        datos[zona] = np.dstack([np.ones((lado, lado)), np.clip(rugosidad + 0.08 * g, 0.2, 1), np.full((lado, lado), metal)])
    mat = v.material("cosas", v.imagen("cosas", color), 0.6)
    bordado.capas(mat, bordado.imagen_datos("cosas-relieve", bordado.normales(alza[..., 0], 1.0)), bordado.imagen_datos("cosas-datos", datos))
    sedas.teñible(mat)
    return mat


def bpy_ruido(azar, n, lado):
    """Manchas suaves, de media 0, que se repiten."""
    base = azar.normal(0, 1, (n, n))
    q = np.arange(lado) / lado * n
    a, f = q.astype(int), q % 1
    f = f * f * (3 - 2 * f)
    fila = base[a % n] * (1 - f)[:, None] + base[(a + 1) % n] * f[:, None]
    return fila[:, a % n] * (1 - f) + fila[:, (a + 1) % n] * f


def en(cosa, a, b):
    """El punto (a, b), de 0 a 1, del trozo de imagen de esa cosa."""
    k = list(COSAS).index(cosa)
    cabe = lambda x: 0.03 + 0.94 * min(max(x, 0), 1)
    return (k % 4 + cabe(a)) / 4, (k // 4 + cabe(b)) / 2


def materiales():
    azar = np.random.default_rng(14)
    sube, tono = trama(azar, 200, 1024)
    mancha = 1 + 0.10 * bpy_ruido(azar, 7, 1024) + 0.05 * bpy_ruido(azar, 40, 1024)
    claro = np.clip((tono - 1.05) * 1.6, 0, 1)[..., None]
    negro = (np.array(HOLLIN) * (1 - claro) + np.array(HOLLIN_CLARO) * claro) * (tono * mancha)[..., None]
    fino, tono2 = trama(azar, 150, 512)
    return {"tunica": tejido("sayo", negro, sube, 0.94), "meandros": meandros(azar), "cosas": cosas(azar),
            "lino": tejido("panuelo", np.array(LINO) * (0.45 + 0.55 * tono2)[..., None], fino, 0.85),
            "musgo": tejido("musgo", np.array(MUSGO) * tono2[..., None], fino, 0.82)}


# --- Corte de la túnica -----------------------------------------------------


def alargar(cuerpo):
    """Cose al talle el faldón, con el doble de columnas y ya algo ondulado, y arrima el talle a la cintura."""
    eje = ropa.CENTRO_Y

    def coser(bm, vs, datos, filas, columnas, capa):
        tronco = ropaje.sin_brazos(cuerpo, "talle")
        arbol = v.arbol(tronco)
        cintura = ropa.contorno(arbol, (CINTURA - 0.01, CINTURA + 0.02), 96, 0.013)
        arco = bm.verts.layers.float_vector["arco"]  # (metros a lo ancho, metros desde el hombro, vuelta entera)
        for w, (x, t) in zip(vs, datos):
            if w.is_valid:
                w[arco] = (x, abs(t) * (ropa.largo_en(abs(x)) if abs(x) > ropa.COSTADO else ropa.TALLE), 0)
        dentro = [j for j in range(columnas) if abs(datos[j * filas][0]) <= ropa.COSTADO]
        izq, der = (vs[j * filas] for j in (dentro[0] - 1, dentro[-1] + 1))
        delante, detras = [vs[j * filas] for j in dentro], [vs[j * filas + filas - 1] for j in dentro]
        aro = delante + [der] + detras[::-1] + [izq]
        n, medio = len(aro), len(delante) // 2
        giro = [(k - medio) / n * 2 * math.pi for k in range(n)]
        en_cintura = lambda a: cintura[round(a / (2 * math.pi) * 96) % 96]
        # Las filas de encima del talle acompañan: el paño entra en la cintura en curva.
        for j in dentro:
            for lado in (0, 1):
                fin = vs[j * filas + (filas - 1) * lado]
                k = aro.index(fin)
                r = en_cintura(giro[k])
                meta = Vector((math.sin(giro[k]) * r, eje - math.cos(giro[k]) * r, CINTURA))
                salto = meta - fin.co
                for i in range(filas):
                    x, t = datos[j * filas + i]
                    if (t > 0) == bool(lado) and vs[j * filas + i].is_valid:
                        vs[j * filas + i].co += salto * v.suave(0.50, 1.0, abs(t))
        for w, k in ((der, len(delante)), (izq, n - 1)):
            r = en_cintura(giro[k]) + 0.004
            w.co = Vector((math.sin(giro[k]) * r, eje - math.cos(giro[k]) * r, CINTURA + 0.012))
        for w in bm.verts:  # En los hombros y la nuca nace ya apoyado.
            x, t, u = w[capa]
            asienta = v.suave(0.34, 0.14, abs(t)) * v.suave(0.18, 0.13, abs(x))
            if asienta > 0:
                pie, normal, _, _ = arbol.find_nearest(w.co)
                w.co = w.co.lerp(pie + normal * 0.012, asienta)
        bpy.data.objects.remove(tronco, do_unlink=True)
        inicio = [w.co.copy() for w in aro]

        def punto(k, u):
            k0, r0 = int(k) % n, inicio[int(k) % n]
            if k != int(k):
                r0 = (r0 + inicio[(k0 + 1) % n]) / 2
            a = (k - medio) / n * 2 * math.pi
            w = max((u - 0.03) / 0.97, 0)
            sen, cos = math.sin(a), math.cos(a)
            bajo = Vector((sen * VUELO[0], eje - cos * VUELO[1], 0))
            p = r0.lerp(bajo, w**0.85)
            lados = v.suave(0.25, 0.9, abs(math.sin(a)) + (0.35 if cos < 0 else 0))  # Delante, casi liso.
            onda = (PLIEGUES[0] + PLIEGUES[1] * lados) * (0.35 + math.sin(11 * a + 0.9 * math.sin(3 * a))) * v.suave(0, PLIEGUES[2], w)
            fuera = Vector((sen, -cos, 0))
            return Vector((p.x, p.y, r0.z + (BAJO - r0.z) * u)) + fuera * onda

        previa = aro
        for i in range(1, FILAS + 1):
            u, fila = i / FILAS, [bm.verts.new(punto(k / 2, i / FILAS)) for k in range(2 * n)]
            pasos = [0.0] + list(np.cumsum([(fila[k].co - fila[(k + 1) % (2 * n)].co).length for k in range(2 * n)]))
            for k, w in enumerate(fila):
                x, c = aro[k // 2][capa][0], -1.0 if k // 2 <= len(delante) or k // 2 == n - 1 else 1.0
                w[capa] = (x, c, u)
                w[arco] = (pasos[k] - pasos[2 * medio], ropa.TALLE + LARGO * u, pasos[-1])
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

    return coser


def sujeta(x, t, u):
    """El cinto, que aprieta todo alrededor."""
    if u > 0:
        return 1.0 if u < 1.5 / FILAS else 0
    return v.suave(0.93, 0.985, abs(t)) if abs(x) <= ropa.COSTADO + ropa.PASO * 1.1 else 0


def relleno():
    """Un volumen liso que envuelve las perneras: sobre ellas mismas, la túnica se engancharía al caer."""
    n, puntos = 48, []
    for z, rx, ry in ((0.30, 0.236, 0.192), (0.45, 0.226, 0.184), (0.65, 0.200, 0.165), (0.82, 0.174, 0.142), (0.93, 0.155, 0.118)):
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
    puno = round((lejos + 0.004 + VUELTA) / ropa.PASO) * ropa.PASO
    k = puno / 0.618
    ropa.ajustar(PUNO=puno, COSTADO=0.176, CINTURA=CINTURA, TALLE=0.395, RECOGE=0.0, FAJA_ALTA=CINTURA + 0.020, FAJA_BAJA=CINTURA - 0.020,
                 FILO=FILO, FILO_DEBAJO=(*FILO[:6], (-0.012, -0.122, 1.226)), ANCHO_FILO=SOLAPA, ENTRETELA=30, ALZA=0.0060, CANTO=0.0035, DOBLEZ=6, DOBLEZ_PUNO=45, ALZA_DENTRO=0.0050, ENTRETELA_DENTRO=20,
                 DENTRO=tuple((x * 1.24, y, z - 0.042 + 0.010 * min(k, 3)) for k, (x, y, z) in enumerate(ropa.DENTRO[:6])), ANCHO_DENTRO=0.104, REPASA=10,
                 CUELGA=((0.176, 0.300), (0.215, 0.262), (0.29, 0.320), (0.38, 0.395), (0.48, 0.410), (0.58, 0.370), (puno - VUELTA, 0.330), (puno, 0.310)),
                 CADENAS=tuple(c * k for c in (0.33, 0.42, 0.505, 0.590)))


# --- Costura ----------------------------------------------------------------


def dibujar(paño, sitio, mats):
    """El tejido, a medida, y las cenefas del bajo y de las mangas."""
    malla = paño.data
    malla.materials.clear()
    malla.materials.append(mats["tunica"])
    malla.materials.append(mats["meandros"])
    capa = malla.uv_layers.new(name="UVMap")
    arcos = [d.vector for d in malla.attributes["arco"].data]
    borde_bajo, periodo = 1 - CENEFA / LARGO, 20 / 16
    fila = math.ceil(borde_bajo * FILAS) / FILAS - 1e-4
    xs = sorted({round(abs(s[0]), 5) for s in sitio})
    borde_puno, fin_puno = (min(xs, key=lambda x: abs(x - (ropa.PUNO - VUELTA - q))) for q in (PUNO, 0))
    for c in malla.polygons:
        p, q = [sitio[k] for k in c.vertices], [arcos[k] for k in c.vertices]
        falda = max(s[2] for s in p) > 0
        ancho = [a.x for a in q]
        if falda and max(ancho) - min(ancho) > 0.5:
            vuelta = max(a.z for a in q)
            ancho = [a if a > 0 else a + vuelta for a in ancho]
        bajo, puno = min(s[2] for s in p) > fila, not falda and all(borde_puno - 1e-4 < abs(s[0]) < fin_puno + 1e-4 for s in p)
        c.material_index = 1 if bajo or puno else 0
        c.use_smooth = True
        for b, s, a, x in zip(c.loop_indices, p, q, ancho):
            if bajo:
                uv = (GRECA * (0.004 + 0.992 * (s[2] - fila) / (1 - fila)), x / CENEFA / periodo)
            elif puno:
                uv = (GRECA * (0.004 + 0.992 * (abs(s[0]) - borde_puno) / (fin_puno - borde_puno)), a.y * (1 if s[1] < 0 else -1) / PUNO / periodo)
            else:
                uv = (x / TELA, a.y / TELA)
            capa.data[b].uv = uv


def enfrentar(malla, final, sitio):
    """Del codo a la boca, las mangas siguen un camino trazado: las dos bocas, una frente a la otra y colgando ante el
    vientre. Al caer sueltas, la tela de abajo se queda atrás, hacia el codo. Las arrugas sí son las de la caída."""
    fin, codo = max(abs(s[0]) for s in sitio), 0.385
    ultimo = fin - VUELTA
    liso = ropa.alisar(malla, final, 1)
    p, e = np.array(liso), np.array([a.vertices[:] for a in malla.edges])
    cuantos = np.bincount(e.ravel(), minlength=len(p))[:, None]
    zona = np.array([v.suave(0.24, 0.34, abs(x)) if u == 0 else 0 for x, _, u in sitio])[:, None]
    for vuelta in range(70):
        suma = np.zeros_like(p)
        np.add.at(suma, e[:, 0], p[e[:, 1]])
        np.add.at(suma, e[:, 1], p[e[:, 0]])
        p = p + 0.6 * (suma / cuantos - p) * (zona if vuelta < 10 else 1)
        if vuelta == 9:  # Hasta aquí, solo se ha ido el rizado fino que deja el codo doblado.
            fina = p.copy()
            final = [Vector(q) for q in p]
    arruga = fina - p
    busca = ropa.Paño([Vector(q) for q, s in zip(p, sitio) if s[2] == 0], [s for s in sitio if s[2] == 0])
    cuerpo = [tuple(c.vertices) for c in malla.polygons if all(sitio[k][2] > 0 or abs(sitio[k][0]) < 0.195 for k in c.vertices)]
    fondo = v.BVHTree.FromPolygons(final, cuerpo)

    def vientre(x, z):
        toca = [q.y for dx in (-0.02, 0, 0.02) for q in (fondo.ray_cast(Vector((x + dx, -0.8, z)), Vector((0, 1, 0)), 0.9)[0],) if q]
        return min(toca, default=0.0)

    delante = min(vientre(x, z) for x in (0, 0.05, 0.1) for z in np.linspace(0.76, 1.0, 9)) - 0.007
    for i, (x, t, u) in enumerate(sitio):
        if u > 0 or abs(x) < codo:
            continue
        s, q, cara = (1 if x > 0 else -1), abs(t), (-1 if t > 0 else 1)  # Con el codo doblado, lo de detrás del patrón queda delante.
        k = min(max((abs(x) - codo) / (ultimo - codo), 0), 1)
        gordo = 0.046 * math.sin(math.pi * min(q, 1)) ** 0.48
        boca = Vector((s * (0.056 + 0.044 * q), delante - 0.060 + cara * gordo, 1.038 - 0.268 * q))
        sale = busca(s * codo, t)
        m = sale.lerp(boca, k**0.85)
        m += Vector((s * (0.020 + 0.13 * q * (1 - 0.8 * q)), -0.020 if cara < 0 else 0, -0.034 * q)) * math.sin(math.pi * k)
        m += Vector(arruga[i]) * (0.8 - 0.6 * k)
        if abs(x) > ultimo:  # La vuelta negra: se abomba y se mete en el pliegue del centro.
            j = (abs(x) - ultimo) / VUELTA
            m = Vector((s * (boca.x * s * (1 - j) ** 0.8 + 0.0035), m.y - (0 if cara < 0 else 0.018 * j), m.z - 0.022 * q**2 * v.suave(0, 0.8, j)))
        if abs(m.x) < 0.2:  # Ni dentro del cuerpo ni una cara a través de la otra.
            m.y = min(m.y, vientre(m.x, m.z) - 0.005 - (0.010 + 1.3 * gordo if cara < 0 else 0))
        final[i] = final[i].lerp(m, v.suave(codo, codo + 0.14, abs(x)))
    # Ninguna cara de la manga a través de la otra: la de delante se aparta lo que haga falta.
    en_patron = {(round(x, 5), round(t, 5)): i for i, (x, t, u) in enumerate(sitio) if u == 0 and abs(x) > 0.30}
    for vuelta in range(5):
        final = ropa.alisar(malla, final, 8)
        for (x, t), i in en_patron.items():  # Y las dos, por delante del cuerpo y del cinto.
            p = final[i]
            toca = fondo.ray_cast(Vector((p.x, -0.8, p.z)), Vector((0, 1, 0)), 0.9)[0]
            hueco = 0.012 + (0.030 * math.sin(math.pi * abs(t)) ** 0.5 if t > 0 else 0)
            if toca and toca.y - hueco < p.y < toca.y + 0.13:
                final[i] = p + Vector((0, (toca.y - hueco - p.y) * v.suave(0.31, 0.37, abs(x)), 0))
        for s in (1, -1):
            pares = [(x, t, i, en_patron.get((x, -t))) for (x, t), i in en_patron.items() if x * s > 0 and 0 < t < 1]
            pares = [p for p in pares if p[3] is not None]
            sale = Vector((0, 0, 0))
            for x, q, i, j in pares:
                if abs(x) < codo - 0.02 and 0.3 < q < 0.7:
                    sale += final[i] - final[j]
            sale.normalize()
            for x, q, i, j in pares:
                rumbo = sale.lerp(Vector((0, -1, 0)), v.suave(codo - 0.03, ultimo - 0.06, abs(x))).normalized()
                falta = 0.052 * math.sin(math.pi * q) ** 0.5 * v.suave(0.31, 0.40, abs(x)) * (1 - 0.8 * v.suave(ultimo + 0.02, fin, abs(x))) - (final[i] - final[j]).dot(rumbo)
                if falta > 0:
                    final[i] = final[i] + rumbo * falta
    final = ropaje.redondear(malla, final, sitio, 25)
    for p, (x, t, u) in zip(final, sitio):  # Cada boca, en su lado, y metida en el pliegue de en medio.
        if u == 0 and abs(x) > ultimo:
            j, q = (abs(x) - ultimo) / VUELTA, abs(t)
            if t > 0:
                surcos = math.sin(2 * math.pi * (2.3 * j + 0.35 * q + (0.1 if x > 0 else 0))) * v.suave(0, 0.25, j) * v.suave(1.0, 0.75, j)
                p.y += (0.048 * v.suave(0.60, 1.0, j) ** 1.4 - 0.010 * math.sin(math.pi * min(j / 0.85, 1)) + 0.0050 * surcos) * v.suave(0.0, 0.14, q)
            p.z -= 0.020 * v.suave(0.6, 1.0, q) * v.suave(0.2, 0.9, j)
            junta = v.suave(fin - 0.035, fin - 0.006, abs(x))
            p.x = math.copysign(max(abs(p.x) * (1 - junta) + 0.0012 * junta, 0.0012), x)
    return final


def separadas(rig):
    """La otra postura: los antebrazos hacia delante y las manos sueltas, para señalar, coger o dar algo."""
    return animacion.recoger_manos(rig, SEPARADAS, codos=(0.62, 0.22, 1.02), relajada=True, junta=0.6)


def sin_modificadores(o):
    for m in list(o.modifiers):
        o.modifiers.remove(m)
    return o


def tensar(solapa, columnas=9):
    """La solapa va tirante del hombro al pecho, en una sola curva: si copia el hueco de la clavícula, hace una ese."""
    P = np.array([w.co for w in solapa.data.vertices]).reshape(-1, columnas, 3)
    z = P[:, columnas // 2, 2]
    baja = np.arange(len(z)) > int(z.argmax())
    filas = np.where(baja & (z < 1.432) & (z > 1.235))[0]
    t = np.linspace(-1, 1, len(filas))
    peso = np.array([v.suave(1.0, 0.72, abs(x)) for x in t])[:, None]
    for k in range(columnas):
        curva = np.stack([np.polyval(np.polyfit(t, P[filas, k, e], 2), t) for e in range(3)], 1)
        P[filas, k] += (curva - P[filas, k]) * peso
    for _ in range(6):
        P[1:-1] = (P[:-2] + 2 * P[1:-1] + P[2:]) / 4
    for w, p in zip(solapa.data.vertices, P.reshape(-1, 3)):
        w.co = p
    solapa.data.update()


def asentar(paño, cuellos):
    """La túnica, siempre por debajo de su cuello: donde asomaba por encima, se hunde lo justo."""
    arbol = ropa.de_objetos(*cuellos)
    for w in paño.data.vertices:
        if w.co.z < CINTURA + 0.03 or abs(w.co.x) > 0.17:
            continue
        pie, normal, _, lejos = arbol.find_nearest(w.co)
        fuera = Vector((w.co.x, w.co.y + 0.012, 0.6 * v.suave(1.36, 1.43, w.co.z) * 0.1)).normalized()
        normal = normal if normal.dot(fuera) > 0 else -normal
        if lejos < 0.018 and (w.co - pie).dot(normal) > -0.004:
            w.co -= normal * ((w.co - pie).dot(normal) + 0.004) * v.suave(0.018, 0.011, lejos)
    paño.data.update()


def recortar_cabos(piezas, solapas):
    """Quita lo que baja más allá del cruce de las solapas: por ahí ya no se ve y asomaba al otro lado."""
    tapa = lambda x, z: solapas.ray_cast(Vector((x, -0.5, z)), Vector((0, 1, 0)), 0.5)[0]  # Solo por delante: detrás está la nuca.
    # El cruce: lo más alto que está tapado de lado a lado, mirando de frente.
    cruce = next(z for z in np.arange(1.42, 1.22, -0.001) if all(tapa(x, z) for x in np.arange(-0.02, 0.0201, 0.004)))
    print(f"CRUCE {cruce:.3f}")
    for o in piezas:
        bm = bmesh.new()
        bm.from_mesh(o.data)
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.calc_center_median().z < cruce - 0.012], context="FACES")
        bm.to_mesh(o.data)
        bm.free()


def panuelo(rig, tronco, prendas, bordes, mat):
    """El pañuelo de lino es una sola tela con los cabos: rodea el cuello, da la vuelta sobre sí misma y cae hacia fuera. Por delante
    la vuelta envuelve cada cabo de lado a lado, y el cabo sale de dentro. Lo que `prendas` suban por la nuca más que él se baja."""
    arbol = ropa.de_objetos(tronco)
    centro, arriba = Vector((0, -0.012, 0)), Vector((0, 0, 1))
    doblez = lambda a: 1.474 - 0.010 * v.suave(0.8, 1.8, abs(a))
    angulos, cuello = np.linspace(-1.8, 1.8, 61), []
    for a in angulos:
        d = Vector((math.sin(a), math.cos(a), 0))
        r = [0.12 - (q - o).length for o in (centro + d * 0.12 + arriba * (doblez(a) - k) for k in (0.024, 0.012, 0)) for q in (arbol.ray_cast(o, -d, 0.12)[0],) if q]
        cuello.append(max(r, default=0.055))
    cuello = np.maximum(cuello, cuello[::-1])
    for _ in range(8):
        cuello[1:-1] = (cuello[:-2] + 2 * cuello[1:-1] + cuello[2:]) / 4
    for o in prendas:
        for w in o.data.vertices:
            a = math.atan2(w.co.x, w.co.y - centro.y)
            tope, dentro = doblez(a) - 0.024, v.suave(2.0, 1.55, abs(a))
            if w.co.z > tope - 0.016 and dentro > 0 and math.hypot(w.co.x, w.co.y - centro.y) < 0.13:
                baja = Vector((w.co.x, w.co.y, min(w.co.z, tope)))
                r = math.hypot(baja.x, baja.y - centro.y)
                cabe = float(np.interp(a, angulos, cuello)) + 0.006
                if r > cabe:
                    q = 1 + (cabe / r - 1) * v.suave(tope - 0.016, tope, w.co.z)
                    baja = Vector((baja.x * q, centro.y + (baja.y - centro.y) * q, baja.z))
                w.co = w.co.lerp(baja, dentro)
        o.data.update()
    arbol = ropa.de_objetos(tronco, *prendas)
    # El doblez: por detrás rodea el cuello y por delante baja por la orilla del cabo que toca la garganta.
    en_cuello = lambda a: centro + Vector((math.sin(a), math.cos(a), 0)) * (float(np.interp(a, angulos, cuello)) + 0.002) + arriba * doblez(a)
    puntos, frentes = [], []
    for s in (-1, 1):
        orilla, normal = bordes[s]
        lado = [en_cuello(s * a) for a in (0, 0.45, 0.9, 1.3)] + [Vector(orilla[i]) + Vector(normal[i]) * 0.004 for i in VUELVE]
        puntos = lado[::-1] + puntos if s < 0 else puntos + lado[1:]
        frentes.append(Vector(normal[VUELVE[-1]]))
    n, m = 132, 48
    eje, _ = v.curva(puntos, n)
    P, rumbo, sube, dentro = np.zeros((n, m, 3)), np.zeros((n, m, 3)), np.zeros((n, m)), 14
    for j, p in enumerate(eje):
        x = 2 * j / (n - 1) - 1
        s, lado = (1 if x > 0 else -1), abs(x)
        delante = v.suave(0.45, 0.85, lado)
        va = (eje[min(j + 1, n - 1)] - eje[max(j - 1, 0)]).normalized()
        radial = Vector((p.x, p.y - centro.y, 0)).normalized()
        fuera = (radial * 0.72 + arriba * 0.69).lerp(frentes[0 if s < 0 else 1], delante)
        fuera = (fuera - va * fuera.dot(va)).normalized()
        cae = va.cross(fuera).normalized()
        cae = cae if cae.z < 0 else -cae
        fin = max((lado - 0.955) / 0.045, 0)
        largo = 0.056 + 0.014 * v.suave(0.35, 0, lado) + 0.003 * delante - 0.008 * fin ** 2
        cierra = 1 - math.sqrt(1 - min(fin, 1) ** 2)  # La orilla que cruza el cabo es un doblez gordo y redondo.
        for i in range(m):
            if i < dentro:  # Por dentro: pegado al cuello y, por delante, entre la vuelta y el cabo.
                q = 1 - i / dentro
                w = (p - arriba * 0.045 * q - radial * 0.001).lerp(p + cae * 0.80 * largo * q + fuera * 0.002, delante)
                alza = 0
            else:
                q = (i - dentro) / (m - 1 - dentro)
                w_ = min(q / 0.94, 1)
                redondo = math.sin(math.pi / 2 * min(w_ / 0.16, 1))
                vuelve = max(q - 0.94, 0) / 0.06
                alza = 0.0095 * redondo * (1 - 0.62 * vuelve) * (1 - 0.95 * cierra)
                w = p + cae * (largo * w_ - 0.006 * (1 - redondo) * redondo - 0.004 * vuelve) + fuera * alza
                toca = arbol.ray_cast(w + fuera * 0.030, -fuera, 0.08)[0]
                sube[j, i] = max((toca - w).dot(fuera) + alza, 0) if toca else 0
            P[j, i], rumbo[j, i] = w, fuera
    ancho = np.pad(sube, ((4, 4), (0, 0)), mode="edge")  # Lo que hay que levantarlo se reparte: si no, la orilla de la solapa le sacaría una punta.
    sube = np.max([ancho[k:k + n] for k in range(9)], axis=0)
    for _ in range(40):
        ancho = np.pad(sube, 1, mode="edge")
        sube = (ancho[:-2, 1:-1] + 2 * ancho[1:-1, 1:-1] + ancho[2:, 1:-1]) / 4
        ancho = np.pad(sube, 1, mode="edge")
        sube = (ancho[1:-1, :-2] + 2 * ancho[1:-1, 1:-1] + ancho[1:-1, 2:]) / 4
    sube[:, :dentro] *= np.linspace(0, 1, dentro)
    P += rumbo * sube[..., None]
    for _ in range(10):
        P[1:-1] = (P[:-2] + 2 * P[1:-1] + P[2:]) / 4
        rumbo[1:-1] = (rumbo[:-2] + 2 * rumbo[1:-1] + rumbo[2:]) / 4
    rumbo /= np.linalg.norm(rumbo, axis=2, keepdims=True)
    P = encima(P, rumbo, dentro, arbol)  # Alisado, vuelve a quedar por encima de todo.
    P, rumbo, pega = unir(arrugar(P, rumbo, dentro), rumbo, dentro, {s: ropa.de_objetos(o) for s in (-1, 1) for o in prendas if o.name == f"cabo-{'L' if s > 0 else 'R'}"}, bordes, arbol)
    aplastar([o for o in prendas if "filo" in o.name], P[:, dentro:], rumbo[:, dentro:])
    return lino("panuelo", rig, forrar(P, rumbo, pega), mat)


LARGA, ANCHA, TIESA, SIEMBRA, PESO = 1.01, 1.30, 0.9, 0.013, 0.00003  # Del pañuelo: la tela que sobra a lo largo y a lo ancho, su rigidez, por dónde empieza a plegarse y lo que pesa.


def arrugar(P, rumbo, dentro):
    """Las arrugas del pañuelo no se dibujan: la tela es algo más larga y más ancha que su sitio (`P`) y, como no estira ni encoge,
    se levanta en pliegues, que descansan unos en otros y en lo de debajo. `rumbo`: hacia dónde queda libre en cada punto."""
    n, m = P.shape[:2]
    largo, ancho, tieso, siembra, peso = LARGA, ANCHA, TIESA, SIEMBRA, PESO
    paso = np.linalg.norm(np.diff(P, axis=0), axis=2)
    lado = np.abs(np.linspace(-1, 1, n))
    signo = np.sign(np.linspace(-1, 1, n))
    libre = np.clip((np.arange(m) - dentro * 0.7) / (dentro * 0.5), 0, 1)[None] * np.ones((n, 1))
    punta = np.minimum(np.arange(n), np.arange(n)[::-1])[:, None]  # Cuántas vueltas faltan para la orilla que cruza el cabo.
    # Del patrón: cada hilo a lo largo mide casi lo mismo, así que sobra tela donde la vuelta es más corta, junto al cuello.
    tira = np.percentile(paso[:, dentro:], 65, axis=1)[:, None]
    du = paso * (1 - libre[1:]) + (0.5 * paso + 0.5 * np.maximum(tira, paso)) * largo * libre[1:]
    dv = np.linalg.norm(np.diff(P, axis=1), axis=2)
    dv = dv * (1 + (ancho - 1) * libre[:, 1:])
    w = np.clip((np.arange(m) - dentro) / (m - 1 - dentro), 0, 1)[None]
    x = lado[:, None]
    delante = np.clip((x - 0.42) / 0.35, 0, 1)
    fase = (2.6 - 1.9 * delante) * w + 7.0 * np.maximum(x - 0.42, 0) * delante + 0.5 * np.sin(3.1 * x + 0.65 + 0.35 * signo[:, None]) + 0.22 * np.sin(9 * x + 5 * w + signo[:, None])
    cerca = np.clip(1 - punta / 9, 0, 1)
    alto = 0.022 * (1 - cerca ** 2 * (0.70 + 0.25 * np.clip(1 - w / 0.3, 0, 1)))  # Sobre el cabo aprieta, y más junto al cuello.
    hebras = np.zeros((n, m))
    azar = np.random.default_rng(5)
    for _ in range(26):
        a, b = azar.uniform(-1, 1, 2)
        hebras += np.sin(np.arange(n)[:, None] * a * 0.55 + np.arange(m)[None] * b * 0.55 + azar.uniform(0, 6.3))
    Q = P + rumbo * (libre * siembra * (0.5 + 0.5 * np.sin(2 * np.pi * fase) + 0.12 * hebras).clip(0))[..., None]
    # Hilos: (salto a lo largo, salto a lo ancho, cuánto miden, cuánto dejan encoger). Los de salto largo hacen de rigidez.
    U = np.concatenate([np.zeros((1, m)), np.cumsum(du, 0)])
    V = np.concatenate([np.zeros((n, 1)), np.cumsum(dv, 1)], 1)
    hilos = []
    for a, b, cede, fuerza in ((1, 0, 0.98, 1), (0, 1, 0.98, 1), (1, 1, 0.94, 0.5), (1, -1, 0.94, 0.5), (3, 0, 0.90, tieso), (0, 3, 0.90, tieso), (6, 0, 0.80, tieso), (0, 6, 0.80, tieso), (10, 0, 0.72, tieso), (0, 10, 0.72, tieso)):
        A = np.s_[:n - a, max(-b, 0):m - max(b, 0)]
        B = np.s_[a:, max(b, 0):m - max(-b, 0)]
        largos = U[a:] - U[:n - a]  # Por tramos: cada hilo, con los de su altura y los de su columna.
        anchos = V[:, abs(b):] - V[:, :m - abs(b)]
        hilos.append((A, B, np.hypot((largos[:, :m - abs(b)] + largos[:, abs(b):]) / 2, (anchos[:n - a] + anchos[a:]) / 2), cede, fuerza))
    ata = np.maximum(0.05 + 0.25 * np.clip((w - 0.80) / 0.2, 0, 1) ** 2, 0.4 * np.clip(1 - punta / 4, 0, 1))[..., None]  # El bajo no se escurre: lo que sobra tiene que levantarse.
    antes = Q.copy()
    for vuelta in range(500):
        Q, antes = Q + (Q - antes) * 0.80, Q.copy()
        Q += (np.array((0, 0, -0.35)) - rumbo * 0.65) * (peso * libre)[..., None]
        suelto = P - Q
        Q += (suelto - rumbo * (suelto * rumbo).sum(2, keepdims=True)) * ata
        for _ in range(3):
            mueve, cuantos = np.zeros_like(Q), np.full((n, m), 1e-6)
            for A, B, mide, cede, fuerza in hilos:
                d = Q[B] - Q[A]
                l = np.maximum(np.linalg.norm(d, axis=2), 1e-9)
                falta = l - np.clip(l, mide * cede, mide)
                c = d * (0.5 * fuerza * falta / l)[..., None]
                mueve[A] += c
                mueve[B] -= c
                cuantos[A] += fuerza
                cuantos[B] += fuerza
            Q += mueve * (1.7 * libre / cuantos)[..., None]
            hondo = ((Q - P) * rumbo).sum(2)
            Q += rumbo * (np.clip(hondo, 0.001, alto) - hondo)[..., None]
    for _ in range(2):
        Q[1:-1, 1:-1] = Q[1:-1, 1:-1] / 2 + (Q[:-2, 1:-1] + Q[2:, 1:-1] + Q[1:-1, :-2] + Q[1:-1, 2:]) / 8
    return Q


def aplastar(cuellos, P, rumbo):
    """La orilla de las solapas negras que asoma por encima del pañuelo se hunde bajo él."""
    puntos, normales = P.reshape(-1, 3), rumbo.reshape(-1, 3)
    for o in cuellos:
        p = np.array([w.co[:] for w in o.data.vertices])
        baja = np.zeros_like(p)
        for k, q in enumerate(p):
            d = q - puntos
            alto = (d * normales).sum(1)
            lado = np.linalg.norm(d - alto[:, None] * normales, axis=1)
            i = np.where(np.abs(alto) < 0.030, lado, 9).argmin()
            if lado[i] < 0.017 and alto[i] > -0.008:
                baja[k] = -normales[i] * (alto[i] + 0.010) * v.suave(0.017, 0.008, lado[i])
        baja = baja.reshape(-1, 9, 3)
        for _ in range(16):  # Repartido a lo largo: si no, la greca ondula.
            baja[1:-1] = (baja[:-2] + 2 * baja[1:-1] + baja[2:]) / 4
            baja[:, 1:-1] = (baja[:, :-2] + 2 * baja[:, 1:-1] + baja[:, 2:]) / 4
        for w, d in zip(o.data.vertices, baja.reshape(-1, 3)):
            w.co += Vector(d)
        o.data.update()


def encima(P, rumbo, dentro, arbol, hueco=0.003):
    """Levanta la solapa, con suavidad, donde se hunde en lo de debajo."""
    n, m = P.shape[:2]
    for _ in range(4):
        falta = np.zeros((n, m))
        for j in range(n):
            for i in range(dentro, m):
                q, d = Vector(P[j, i]), Vector(rumbo[j, i])
                toca = arbol.ray_cast(q + d * 0.030, -d, 0.05)[0]
                falta[j, i] = max((toca - q).dot(d) + (hueco if np.isscalar(hueco) else hueco[j, i]), 0) if toca else 0
        ancho = np.pad(falta, 2, mode="edge")
        falta = np.max([ancho[a:a + n, b:b + m] for a in range(5) for b in range(5)], axis=0) if np.isscalar(hueco) else falta
        ancho = np.pad(falta, 1, mode="edge")
        alisada = sum(ancho[a:a + n, b:b + m] for a in range(3) for b in range(3)) / 9
        falta = alisada if np.isscalar(hueco) else np.maximum(alisada, falta)
        falta[:, :dentro] *= np.linspace(0, 1, dentro) ** 2
        P = P + rumbo * falta[..., None]
    return P


def unir(P, rumbo, dentro, cabos, bordes, arbol):
    """El doblez de cada solapa acaba en la misma orilla del cabo, a ras: así se ve una sola tela que se da la vuelta."""
    n, m = P.shape[:2]
    pega = np.zeros((n, m))
    fila = np.arange(0, 30, 0.1)
    filos = {s: np.stack([np.interp(fila, np.arange(len(b)), b[:, e]) for e in range(3)], 1) for s, (b, _) in bordes.items()}
    corre = np.zeros((n, 3))
    for j in range(n):  # El doblez, justo en el filo del cabo.
        filo = filos[-1 if j < n / 2 else 1]
        asoma = P[j, dentro] - P[j, dentro + 6]  # Un pelo más afuera, para taparlo.
        corre[j] = (filo[np.linalg.norm(filo - P[j, dentro], axis=1).argmin()] - P[j, dentro] + asoma / np.linalg.norm(asoma) * 0.0018) * v.suave(56, 36, min(j, n - 1 - j))
    for _ in range(4):
        corre[1:-1] = (corre[:-2] + 2 * corre[1:-1] + corre[2:]) / 4
    P += corre[:, None] * np.clip(1 - (np.arange(m) - dentro) / (m - 1 - dentro), 0, 1)[None, :, None]
    for j in range(n):
        punta = min(j, n - 1 - j)
        lejos = v.suave(26, 5, punta)
        for i in [*range(dentro, m), *range(dentro)]:
            w = (i - dentro) / (m - 1 - dentro)
            if w < 0:  # Lo de detrás del doblez se recoge en él: ahí ya está el cabo.
                hacia = P[j, dentro + 6] - P[j, dentro]
                P[j, i] += (P[j, dentro] + rumbo[j, dentro] * 0.012 * w - hacia / np.linalg.norm(hacia) * 0.030 * w - P[j, i]) * lejos
                pega[j, i] = lejos
                continue
            pega[j, i] = lejos * v.suave(0.42, 0.06, w)
            if pega[j, i] > 0:
                r = Vector(rumbo[j, i])
                q = cabos[-1 if j < n / 2 else 1].find_nearest(Vector(P[j, i]))[0]
                P[j, i] = Vector(P[j, i]).lerp(q + r * 0.0010, pega[j, i])
    orilla = np.clip(1 - np.minimum(np.arange(n), np.arange(n)[::-1]) / 9, 0, 1)[:, None, None]
    for _ in range(12):  # La orilla que cruza el cabo, sin dientes.
        P[:, 1:-1] += ((P[:, :-2] + P[:, 2:]) / 2 - P[:, 1:-1]) * 0.5 * orilla
        P[1:-1, -8:] += ((P[:-2, -8:] + P[2:, -8:]) / 2 - P[1:-1, -8:]) * 0.5 * orilla[1:-1]
        for a, b in ((0, 1), (-1, -2)):
            P[a, -1] += ((P[b, -1] + P[a, -2]) / 2 - P[a, -1]) * 0.6
    return encima(P, rumbo, dentro, arbol, 0.0008 + 0.0022 * (1 - pega)), rumbo, pega


def forrar(P, rumbo, pega, vuelta=4, grueso=0.005):
    """La orilla de fuera y las dos puntas se meten por debajo: la tela acaba en un doblez redondo, no en un filo."""
    for eje in (1, 0):
        if eje == 0:  # Las puntas bajan hasta el cabo, para que el rollo no se vea hueco.
            vuelta, grueso = 5, 0.012
        hunde = [grueso * math.sin(math.pi / 2 * min((k + 1) / (vuelta - 1), 1)) for k in range(vuelta)]
        coge = lambda A, k: np.take(A, [k], axis=eje)
        fuera = [coge(P, -2 - k) - coge(rumbo, -2 - k) * hunde[k] * (1 - 0.8 * coge(pega, -2 - k)[..., None]) for k in range(vuelta)]
        antes = [coge(P, 1 + k) - coge(rumbo, 1 + k) * hunde[k] * (1 - 0.8 * coge(pega, 1 + k)[..., None]) for k in range(vuelta)][::-1] if eje == 0 else []
        P = np.concatenate([*antes, P, *fuera], axis=eje)
        rumbo = np.concatenate([rumbo, *[coge(rumbo, -1)] * vuelta], axis=eje)
        pega = np.concatenate([pega, *[coge(pega, -1)] * vuelta], axis=eje)
    return P


def lino(nombre, rig, P, mat):
    alto, ancho = len(P), len(P[0])
    vs, c, uv, ind = v.rejilla([[Vector(p) for p in f] for f in P], lambda i, j: (i / alto * 0.40 / 0.17, j / ancho * 0.20 / 0.17), False, lambda i, j: 0)
    pesos = [{"Neck": 0.55 * v.suave(1.40, 1.46, p.z), "Spine2": 1 - 0.55 * v.suave(1.40, 1.46, p.z)} for p in vs]
    return sin_modificadores(v.crear(nombre, rig, vs, c, uv, [mat], ind, pesos))


CABO = ((0.066, -0.021, 1.447), (0.061, -0.055, 1.436), (0.040, -0.085, 1.396), (0.008, -0.105, 1.350), (-0.014, -0.114, 1.318), (-0.026, -0.118, 1.298))


VUELVE = (8, 14, 20)  # Las filas de cada cabo por las que baja el doblez del pañuelo, hasta donde lo envuelve.


def cabos(rig, piel, mat):
    """Los dos cabos del pañuelo bajan y se cruzan en el pecho, por dentro de la túnica. Entre ellos se ve la garganta.
    Devuelve también la orilla de cada uno que toca la garganta, por donde el pañuelo da la vuelta."""
    piezas, filas, n, bordes = [], 60, 33, {}
    for s in (-1, 1):
        debajo = ropa.de_objetos(piel, *piezas)
        eje, _ = v.curva([Vector((x * s, y, z)) for x, y, z in CABO], filas)
        P, N = np.zeros((filas, n, 3)), np.zeros((filas, 1, 3))
        for i, p in enumerate(eje):
            t = (eje[min(i + 1, filas - 1)] - eje[max(i - 1, 0)]).normalized()
            fuera = (Vector((p.x, p.y + 0.012, 0)).normalized() * v.suave(1.36, 1.45, p.z) + Vector((2.0 * p.x, -1, 0.25)).normalized() * v.suave(1.45, 1.36, p.z)).normalized()
            cruz = t.cross(fuera).normalized()
            ancho = 0.052 + 0.010 * v.suave(0.2, 0.8, i / filas)
            for k in range(n):
                f = k / (n - 1) if s < 0 else 1 - k / (n - 1)  # De la garganta hacia fuera, donde sigue por debajo de la solapa.
                q = p + cruz * (-s * (f * (ancho + 0.068) - 0.5 * ancho))
                P[i, k] = debajo.ray_cast(q + fuera * 0.06, -fuera, 0.13)[0] or q
            N[i, 0] = fuera
        base = P.copy()
        for _ in range(30):
            P[1:-1] = (P[:-2] + 2 * P[1:-1] + P[2:]) / 4
            P[:, 1:-1] = (P[:, :-2] + 2 * P[:, 1:-1] + P[:, 2:]) / 4
        P += N * np.maximum(((base - P) * N).sum(2, keepdims=True), 0)
        for _ in range(14):  # Lo de debajo no se marca a bultos.
            P[1:-1] = (P[:-2] + 2 * P[1:-1] + P[2:]) / 4
            P[:, 1:-1] = (P[:, :-2] + 2 * P[:, 1:-1] + P[:, 2:]) / 4
        k, i = np.linspace(0, 1, n)[None], np.linspace(0, 1, filas)[:, None]
        surco = np.abs(np.sin(np.pi * (5.2 * k + 0.35 * np.sin(4 * i + s) + 0.12 * np.sin(11 * i)))) ** 0.45
        canto = np.minimum(1, 9 * np.minimum(k, 1 - k)) ** 0.5
        hunde = np.array([v.suave(0.80, 0.93, r / filas) for r in range(filas)])[:, None]  # La punta se mete bajo las dos solapas.
        P += N * ((0.0015 + 0.0085 * surco) * canto * (1 - hunde) - 0.007 * hunde)[..., None]
        bordes[s] = P[:, 0 if s < 0 else -1].copy(), N[:, 0].copy()
        piezas.append(lino(f"cabo-{'L' if s > 0 else 'R'}", rig, P if s < 0 else P[:, ::-1], mat))
    return piezas, bordes


def enagua(paño, sitio, rig, mat):
    """La túnica verde de debajo: copia los pliegues del bajo de la negra, algo más adentro, y asoma por él."""
    anillos = {}
    for i, (_, _, u) in enumerate(sitio):
        if u > 0:
            anillos.setdefault(round(u * FILAS), []).append(i)
    fin = [paño.data.vertices[i].co for i in anillos[FILAS]]
    alta = [paño.data.vertices[i].co for i in anillos[FILAS - 6]]
    n, m = len(fin), 12
    eje, puntos = Vector((0, ropa.CENTRO_Y, 0)), []
    baja, filo = 6 * LARGO / FILAS, sum(p.z for p in fin) / len(fin)
    for i in range(m):
        z, fila = filo + 0.05 - i * 0.0118, []
        for j in range(n):
            a, b = fin[j], alta[j]
            p = b.lerp(a, min((a.z + baja - z) / baja, 1)) if z > a.z else a + (a - b) * ((a.z - z) / baja) * 0.4
            d = Vector((p.x, p.y - eje.y, 0))
            cerca = min(Vector((q.x, q.y - eje.y, 0)).length for f in (fin, alta) for q in (f[(j + e) % n] for e in (-3, -2, -1, 0, 1, 2, 3)))
            p = eje + d.normalized() * (min(cerca, d.length) - 0.012 + (0.3 + 0.7 * i / m) * 0.016 * math.sin(j * 2 * math.pi / n * 12 + 1.3 * math.sin(j * 2 * math.pi / n * 3)))
            p.z = z + 0.004 * math.sin(j * 2 * math.pi / n * 5 + 1)
            fila.append(p)
        puntos.append(fila)
    P = np.array([[tuple(p) for p in f] for f in puntos])
    for _ in range(3):
        P = (np.roll(P, 1, 1) + 2 * P + np.roll(P, -1, 1)) / 4
    giro = np.arange(n) / n * 2 * np.pi  # Y en el bajo, sus propias ondas.
    fuera = np.stack([P[-1, :, 0], P[-1, :, 1] - ropa.CENTRO_Y, np.zeros(n)], 1)
    fuera /= np.linalg.norm(fuera, axis=1)[:, None]
    onda = 0.55 * np.sin(17 * giro + 2.1 * np.sin(2 * giro)) + 0.45 * np.sin(29 * giro + 1.5 * np.sin(3 * giro + 1))
    P += (np.linspace(-0.6, 1, m).clip(0)[:, None] * (0.011 * onda - 0.004))[..., None] * fuera
    vs, c, uv, ind = v.rejilla([[Vector(p) for p in f] for f in P], lambda i, j: (j / n * 1.45 / 0.17, i * 0.0118 / 0.17), True, lambda i, j: 0)
    return sin_modificadores(v.crear("enagua", rig, vs, c, uv, [mat], ind, [{"Hips": 1}] * len(vs)))


def pantalon(rig, puesto, mat):
    """Dos perneras de más largo que la pierna: al caer hacen bolsa sobre el tobillo, donde van atadas."""
    piezas, n, m = [], 56, 64
    for lado, s in (("Left", 1), ("Right", -1)):
        hueso = lambda h: rig.pose.bones[f"{v.H}{lado}{h}"].head.copy()
        cadera, rodilla, pie = hueso("UpLeg"), hueso("Leg"), hueso("Foot")
        eje, _ = v.curva([cadera + Vector((0, 0, -0.20)), rodilla + Vector((0, 0.004, 0)), Vector((pie.x, pie.y + 0.010, 0.088))], m)
        puntos = []
        for i, c in enumerate(eje):
            t = i / (m - 1)
            r = 0.089 + 0.003 * math.sin(math.pi * t) - 0.027 * v.suave(0.70, 0.90, t)
            puntos.append([c + Vector((math.sin(a) * r, -math.cos(a) * r, 0)) * (1 + 0.04 * math.sin(5 * a + 6 * t)) for a in (2 * math.pi * j / n for j in range(n))])
        vs, c, uv, ind = v.rejilla(puntos, lambda i, j: (j / n * 0.52 / TELA, i / m * 0.62 / TELA), True, lambda i, j: 0)
        o = sin_modificadores(v.crear(f"pantalon-{lado}", rig, vs, c, uv, [mat], ind, [{"Hips": 1}] * len(vs)))
        fijo = [1.0 if i < 2 * n or i >= (m - 6) * n else 0.0 for i in range(len(vs))]
        o.parent = None
        final = ropa.dejar_caer(o, [puesto], fijo, 60, shrink_min=-0.13, bending_stiffness=3.0)
        final = ropa.alisar(o.data, final, 12)
        for p in final:  # La tela que sobra se amontona sobre el puño en tres o cuatro arrugas.
            a, sube = math.atan2(p.x - pie.x, -(p.y - pie.y)), p.z - 0.135
            honda = v.suave(0.0, 0.03, sube) * v.suave(0.19, 0.08, sube)
            surco = abs(math.sin(math.pi * (sube / 0.040 + 0.35 * math.sin(a + s) + 0.18 * math.sin(3 * a + 1)))) ** 0.6 - 0.6
            fuera = Vector((p.x - pie.x, p.y - pie.y, 0)).normalized()
            p += fuera * 0.0085 * honda * surco * (0.75 + 0.5 * math.sin(2 * a + 1.7 * s))
        reparto = []
        for p in final:
            k = v.suave(rodilla.z + 0.09, rodilla.z - 0.07, p.z)
            reparto.append({f"{lado}UpLeg": 1 - k, f"{lado}Leg": k})
        o.parent = rig
        ropa.colocar(o, final, reparto)
        piezas.append(o)
    return piezas


def zapatos(rig, mat):
    """De tela negra y punta cuadrada, algo respingona, sobre una suela clara."""
    piezas = []
    for lado, s in (("Left", 1), ("Right", -1)):
        pie = rig.pose.bones[f"{v.H}{lado}Foot"].head
        x0 = pie.x
        ys = [0.070, 0.067, 0.058, 0.040, 0.020, 0.0, -0.020, -0.040, -0.060, -0.085, -0.110, -0.135, -0.160, -0.182, -0.196, -0.203, -0.206]
        medio = np.interp(ys, [-0.206, -0.196, -0.15, -0.09, -0.02, 0.04, 0.058, 0.067, 0.070], [0.054, 0.0575, 0.058, 0.053, 0.042, 0.037, 0.031, 0.018, 0.006])
        alto = np.interp(ys, [-0.206, -0.200, -0.16, -0.10, -0.06, -0.015, 0.04, 0.062, 0.070], [0.026, 0.046, 0.050, 0.058, 0.080, 0.122, 0.118, 0.085, 0.050])
        dentro = np.interp(ys, [-0.206, -0.09, 0.07], [0.006, 0.006, 0.0]) * -s  # La horma mira un poco hacia dentro.
        punta = np.interp(ys, [-0.206, -0.16, -0.10], [0.010, 0.003, 0.0])
        n, puntos = 25, []
        for y, w, h, d, q in zip(ys, medio, alto, dentro, punta):
            fila = []
            for j in range(n):
                b = math.pi * j / (n - 1)
                c, e = math.cos(b), math.sin(b)
                dura = 2.0 + 3.2 * v.suave(-0.05, -0.17, y)  # De redonda, en el empeine, a casi un cajón en la punta.
                fila.append(Vector((x0 + d + w * math.copysign(abs(c) ** (2 / dura), c), y, 0.013 + q + (h - 0.013) * e ** (2 / dura))))
            puntos.append(fila)
        for k, y in ((-1, -0.2068), (0, 0.0708)):  # Puntera y talón, cerrados hasta la suela.
            tapa = [Vector((p.x, y, puntos[k][0].z)) for p in puntos[k]]
            puntos.insert(0 if k == 0 else len(puntos), tapa)
        vs, caras, uv, _ = v.rejilla(puntos, lambda i, j: en("zapato", j / (n - 1), i / len(puntos)), False, lambda i, j: 0)
        # Suela: la planta, un poco más ancha.
        planta = [Vector((x0 + d + s2 * (w + 0.0030), y - (0.004 if y < -0.2 else 0), q)) for s2 in (1, -1) for y, w, d, q in list(zip(ys, medio, dentro, punta))[::s2]]
        base, k = len(vs), len(planta)
        for alza, mete in ((0.0155, 0.006), (0.0150, 0.0), (0.002, 0.0), (0.0, 0.003)):
            c = Vector((x0, -0.07, 0))
            vs += [Vector((p.x, p.y, 0)) + (c - Vector((p.x, p.y, 0))).normalized() * mete + Vector((0, 0, p.z + alza)) for p in planta]
        for i in range(3):
            for j in range(k):
                j2 = (j + 1) % k
                caras.append((base + i * k + j, base + i * k + j2, base + (i + 1) * k + j2, base + (i + 1) * k + j))
                uv.append(tuple(en("suela", (j + dj) / k, (i + di) / 3) for di, dj in ((0, 0), (0, 1), (1, 1), (1, 0))))
        abre = math.radians(15) * s
        gira = lambda p: Vector((x0 + (p.x - x0) * math.cos(abre) - p.y * math.sin(abre), (p.x - x0) * math.sin(abre) + p.y * math.cos(abre), p.z))
        vs = [gira(p) for p in vs]
        pesos = [{lado + "ToeBase": v.suave(-0.11, -0.16, p.y), lado + "Foot": 1 - v.suave(-0.11, -0.16, p.y)} for p in vs]
        o = sin_modificadores(v.crear(f"zapato-{lado}", rig, vs, caras, uv, [mat], [0] * len(caras), pesos))
        hacia_fuera(o)
        piezas.append(o)
    return piezas


def hacia_fuera(o):
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(o.data)
    bm.free()


def luz_abierta(paño, abierto):
    """La sombra que da a la manga la propia tela con las manos separadas."""
    ropa.sombrear([abierto], tiñe=False)
    luz = np.empty(len(paño.data.vertices) * 4, np.float32)
    abierto.data.color_attributes["mechon"].data.foreach_get("color", luz)
    paño.data.attributes.new("abierta", "FLOAT", "POINT").data.foreach_set("value", luz[::4])


def mezclar_luz(paño):
    """Del codo a la boca la manga cambia de sitio: se queda con la luz de las dos posturas, sin manchas de ninguna."""
    capa, luz = paño.data.color_attributes["mechon"].data, paño.data.attributes["abierta"]
    for c, a, s in zip(capa, luz.data, paño.data.attributes["patron"].data):
        k = v.suave(0.30, 0.42, abs(s.vector[0])) if s.vector[2] == 0 else 0
        x = c.color[0] * (1 - 0.6 * k) + a.value * 0.6 * k
        c.color = (x, x, x, 1)
    paño.data.attributes.remove(luz)


def alisar_luz(o):
    """El lino es una malla muy fina y claro: el grano de su sombra se vería como manchas pardas."""
    luz = np.empty(len(o.data.vertices) * 4, np.float32)
    capa = o.data.color_attributes["mechon"].data
    capa.foreach_get("color", luz)
    luz = luz[::4].astype(float)
    e = np.array([a.vertices[:] for a in o.data.edges])
    cuantos = np.maximum(np.bincount(e.ravel(), minlength=len(luz)), 1)
    for _ in range(90):
        luz = 0.5 * luz + 0.5 * (np.bincount(e[:, 0], luz[e[:, 1]], len(luz)) + np.bincount(e[:, 1], luz[e[:, 0]], len(luz))) / cuantos
    luz = 1 - 0.7 * (1 - luz)
    capa.foreach_set("color", np.column_stack([luz, luz, luz, np.ones_like(luz)]).astype(np.float32).ravel())


def ahondar(o, hondo=0.0045):
    """Oscurece el fondo de cada arruga y aclara su lomo: la luz del juego, tan suave, sola no los dibuja."""
    p = np.array([w.co[:] for w in o.data.vertices])
    n = np.array([w.normal[:] for w in o.data.vertices])
    e = np.array([a.vertices[:] for a in o.data.edges])
    cuantos = np.bincount(e.ravel(), minlength=len(p))[:, None]
    liso = p.copy()
    for _ in range(14):
        suma = np.zeros_like(p)
        np.add.at(suma, e[:, 0], liso[e[:, 1]])
        np.add.at(suma, e[:, 1], liso[e[:, 0]])
        liso = 0.5 * liso + 0.5 * suma / np.maximum(cuantos, 1)
    d = np.clip(((p - liso) * n).sum(1) / hondo, -1, 1)
    if "canto" in o.data.attributes:  # La orilla forrada (gala.py) dobla, pero no es un hoyo.
        forro = np.array([q.value for q in o.data.attributes["canto"].data]) > 0
        toca = forro[e].any(1)
        d[forro] = d[e[toca].ravel()] = 0
    c = np.empty(len(p) * 4, np.float32)
    capa = o.data.color_attributes["mechon"].data
    capa.foreach_get("color", c)
    c = c.reshape(-1, 4)
    c[:, :3] *= (0.90 + np.where(d > 0, 0.10, 0.42) * d)[:, None]
    capa.foreach_set("color", c.ravel())


# --- El cinto y lo que cuelga -----------------------------------------------


class Taller:
    """Junta piezas sueltas (cajas, tubos, bolsas) en una sola malla."""

    def __init__(self):
        self.vs, self.caras, self.uvs, self.pesos = [], [], [], []

    def rejilla(self, puntos, cosa, pesos, cerrada=True, uv=None):
        m, n = len(puntos), len(puntos[0])
        vs, c, u, _ = v.rejilla(puntos, uv or (lambda i, j: en(cosa, j / n, i / (m - 1))), cerrada, lambda i, j: 0)
        self.caras += [tuple(len(self.vs) + k for k in cara) for cara in c]
        self.vs += [Vector(p) for p in vs]
        self.uvs += u
        self.pesos += [pesos(p) if callable(pesos) else pesos for p in vs]

    def tubo(self, linea, radio, cosa, pesos, n=8):
        anillos = []
        for i, p in enumerate(linea):
            t = (linea[min(i + 1, len(linea) - 1)] - linea[max(i - 1, 0)]).normalized()
            a = t.orthogonal().normalized() if i == 0 else (a - t * a.dot(t)).normalized()
            b = t.cross(a)
            r = radio(i / (len(linea) - 1)) if callable(radio) else radio
            anillos.append([p + (a * math.cos(q) + b * math.sin(q)) * r for q in (2 * math.pi * k / n for k in range(n))])
        self.rejilla(anillos, cosa, pesos)

    def caja(self, centro, ejes, medio, cosa, pesos, chaflan=0.12, sesgo=0.0):
        """`ejes`, tres vectores unidad; `medio`, sus medias medidas. `sesgo` corta en diagonal el extremo de abajo."""
        x, y, z = ejes
        a, b, c = medio
        k = chaflan * min(medio)
        planta = [(a - k, b), (-a + k, b), (-a, b - k), (-a, -b + k), (-a + k, -b), (a - k, -b), (a, -b + k), (a, b - k)]
        filas = []
        for alto, mete in ((c, 1), (c, k), (c - k, 0), (-c + k, 0), (-c, k), (-c, 1)):
            f = 1 - mete / max(a, b) if mete < 1 else 0.001
            filas.append([centro + x * p * f + y * q * f + z * (alto + (sesgo * p / a if alto < 0 else 0)) for p, q in planta])
        self.rejilla(filas, cosa, pesos)

    def pieza(self, nombre, rig, mat):
        o = sin_modificadores(v.crear(nombre, rig, self.vs, self.caras, self.uvs, [mat], [0] * len(self.caras), self.pesos))
        hacia_fuera(o)
        return o


def cinto(rig, talle, mat):
    """Correa de cuero, ciñendo lo que haya, y su hebilla de bronce."""
    taller, n = Taller(), 120
    pesos = ropaje.pesos(0.0, -1.0, 0.05)
    alto = 0.0165
    radio = np.max([np.array(ropa.contorno(talle, (CINTURA + z,), n, 0.0)) for z in (-0.014, -0.005, 0.005, 0.014)], axis=0)
    for _ in range(3):
        radio = np.maximum(radio, (np.roll(radio, 1) + np.roll(radio, -1)) / 2)
    punto = lambda j, sale, z: Vector((math.sin(2 * math.pi * j / n) * (radio[j % n] + sale), ropa.CENTRO_Y - math.cos(2 * math.pi * j / n) * (radio[j % n] + sale), CINTURA + z))
    perfil = ((-0.002, -alto + 0.001), (0.0030, -alto), (0.0044, -alto + 0.0016), (0.0044, -0.010), (0.0036, -0.0088), (0.0036, 0.0088), (0.0044, 0.010), (0.0044, alto - 0.0016), (0.0030, alto), (-0.002, alto - 0.001))
    taller.rejilla([[punto(j, sale, z) for j in range(n)] for sale, z in perfil], "cuero", pesos, uv=lambda i, j: en("cuero", abs((j / n * 6) % 2 - 1), i / 9))
    frente = punto(1, 0.0052, 0)
    fuera = Vector((0.03, -1, 0.04)).normalized()
    x = Vector((0, 0, 1)).cross(fuera).normalized()
    z = fuera.cross(x)
    taller.caja(frente, (x, fuera, z), (0.0250, 0.0030, 0.0195), "bronce", pesos, 0.5)
    marco, volutas = [], []
    for k in range(41):  # Marco y dos volutas en relieve.
        a = 2 * math.pi * k / 40
        c, e = math.cos(a), math.sin(a)
        r = (abs(c) ** 5 + abs(e) ** 5) ** -0.2
        marco.append(frente + fuera * 0.0032 + x * 0.0215 * c * r + z * 0.0160 * e * r)
    taller.tubo(marco, 0.0014, "bronce", pesos, 6)
    for s in (1, -1):
        volutas = [frente + fuera * 0.0034 + x * (s * 0.0095 + 0.0075 * (1 - 0.8 * t) * math.cos(s * 9 * t)) + z * (s * 0.0095 * (1 - 0.8 * t) * math.sin(9 * t)) for t in np.linspace(0, 1, 28)]
        taller.tubo(volutas, lambda t: 0.0015 * (1 - 0.4 * t), "bronce", pesos, 6)
    return taller.pieza("cinto", rig, mat)


def colgantes(rig, falda, mat):
    """En la cadera derecha: el cuchillo de raspar, colgado de su anilla; la piedra de afilar y la bolsa."""
    taller, pesos = Taller(), {"Hips": 1}

    def sitio(grados, z):
        a = math.radians(grados)
        d = Vector((math.sin(a), -math.cos(a), 0))
        q = falda.ray_cast(Vector((0, ropa.CENTRO_Y, z)) + d * 0.45, -d, 0.45)[0]
        return q or Vector((0, ropa.CENTRO_Y, z)) + d * 0.16

    def cuelga(grados, arriba, abajo):
        """Lo más salido de la falda en su columna, y sus ejes: a lo ancho, hacia fuera y hacia arriba."""
        zs = np.linspace(arriba, abajo, 7)
        ps = [sitio(grados + g, z) for z in zs for g in (-3, 0, 3)]
        d = Vector((math.sin(math.radians(grados)), -math.cos(math.radians(grados)), 0))
        r = [(p - Vector((0, ropa.CENTRO_Y, p.z))).dot(d) for p in ps]
        alto, bajo = max(r[:12]), max(r[9:])
        en_ = lambda z, sale=0.0: Vector((0, ropa.CENTRO_Y, z)) + d * (alto + (bajo - alto) * (arriba - z) / (arriba - abajo) + sale)
        z_ = (en_(arriba) - en_(abajo)).normalized()
        x = z_.cross(-d).normalized()
        return en_, (x, x.cross(z_).normalized(), z_)

    def cordel(en_, z, grados, r=0.0022):
        arriba = sitio(grados, CINTURA - 0.012)
        d = Vector((arriba.x, arriba.y - ropa.CENTRO_Y, 0)).normalized()
        linea, _ = v.curva([arriba + d * 0.005, sitio(grados, (CINTURA + z) / 2) + d * 0.006, en_(z, 0.006)], 14)
        taller.tubo(linea, lambda t: r * (1 + 0.18 * math.sin(60 * t)), "granate", pesos, 6)

    def anillo(c, ejes, radio, grueso, cosa):
        x, y, z = ejes
        taller.tubo([c + (x * math.cos(q) + z * math.sin(q)) * radio for q in np.linspace(0, 2 * math.pi, 25)], grueso, cosa, pesos, 8)

    # Cuchillo.
    en_, ejes = cuelga(-52, 0.86, 0.60)
    x, y, z = ejes
    y = y if y.dot(en_(0.7, 1) - en_(0.7)) > 0 else -y
    ejes = (x, y, z)
    cordel(en_, 0.842, -52, 0.0028)
    anillo(en_(0.826, 0.008), ejes, 0.0140, 0.0030, "bronce")
    taller.caja(en_(0.783, 0.008), ejes, (0.0095, 0.0036, 0.030), "bronce", pesos, 0.4)
    for z0 in (0.800, 0.766):  # Los remaches del mango.
        taller.caja(en_(z0, 0.0125), (x, z, y), (0.0028, 0.0028, 0.0010), "bronce", pesos, 0.9)
    taller.caja(en_(0.750, 0.008), ejes, (0.0135, 0.0052, 0.0038), "bronce", pesos, 0.4)
    taller.caja(en_(0.683, 0.008), ejes, (0.0150, 0.0022, 0.0640), "bronce", pesos, 0.6, sesgo=0.013)
    # Piedra de afilar.
    en_, ejes = cuelga(-41, 0.80, 0.70)
    cordel(en_, 0.782, -41)
    taller.caja(en_(0.750, 0.007), ejes, (0.0090, 0.0036, 0.0300), "piedra", pesos, 0.5)
    anillo(en_(0.778, 0.007), ejes, 0.0030, 0.0011, "cuerda")
    # Bolsa: fruncida arriba y con peso abajo.
    en_, (x, y, z) = cuelga(-33, 0.78, 0.66)
    y = y if y.dot(en_(0.7, 1) - en_(0.7)) > 0 else -y
    cordel(en_, 0.742, -33)
    anillos = []
    for t in np.linspace(0, 1, 26):
        ancho = np.interp(t, (0, 0.05, 0.13, 0.20, 0.27, 0.45, 0.68, 0.86, 0.96, 1), (0.0170, 0.0200, 0.0150, 0.0100, 0.0150, 0.0270, 0.0330, 0.0320, 0.0220, 0.0003))
        frunce = 0.16 * v.suave(0.55, 0.2, t)
        anillos.append([en_(0.752 - 0.098 * t, 0.0165) + (x * math.cos(q) + y * math.sin(q) * 0.52) * ancho * (1 + frunce * math.cos(11 * q)) for q in (2 * math.pi * k / 44 for k in range(44))])
    taller.rejilla(anillos, "granate", pesos, uv=lambda i, j: en("granate", abs(j / 22 - 1), i / 25))
    for dz in (0, 0.0030):
        taller.tubo([en_(0.7335 - dz, 0.0165) + (x * math.cos(q) + y * math.sin(q) * 0.6) * 0.0112 for q in np.linspace(0, 2 * math.pi, 21)], 0.0014, "cuerda", pesos, 6)
    return taller.pieza("colgantes", rig, mat)


def tablillas(rig, pecho, mat):
    """Un manojo de tablillas de bambú enrollado y atado, en el hueco del brazo izquierdo."""
    taller, azar = Taller(), np.random.default_rng(9)
    pesos = {"Spine1": 0.7, "Spine2": 0.3}

    def fondo(x, z):
        q = [p.y for dx in (-0.022, 0, 0.022) for p in (pecho.ray_cast(Vector((x + dx, -0.5, z)), Vector((0, 1, 0)), 0.6)[0],) if p]
        return min(q, default=-0.14)

    abajo, arriba = Vector((0.106, 0, 1.048)), Vector((0.148, 0, 1.262))
    for p in (abajo, arriba):
        p.y = fondo(p.x, p.z) - 0.028
    medio_y = fondo(0.13, 1.11) - 0.028
    hunde = min(0, medio_y - (abajo.y + arriba.y) / 2)
    abajo.y, arriba.y = abajo.y + hunde, arriba.y + hunde
    z = (arriba - abajo).normalized()
    x = Vector((0, 1, 0)).cross(z).normalized()
    y = z.cross(x)
    centro, medio = (abajo + arriba) / 2, (arriba - abajo).length / 2
    for cuantas, r in ((15, 0.0240), (9, 0.0160), (4, 0.0075)):
        for k in range(cuantas):
            a = 2 * math.pi * (k + 0.3 * r * 100) / cuantas + azar.normal(0, 0.05)
            d = x * math.cos(a) + y * math.sin(a)
            taller.caja(centro + d * (r + azar.normal(0, 0.0006)) + z * azar.normal(0, 0.0022), (z.cross(d), d, z), (0.0049, 0.0016, medio), "bambu", pesos, 0.3)
    for t in (-0.45, 0.42):
        for dz in (0, 0.0030):
            c = centro + z * (medio * t + dz)
            taller.tubo([c + (x * math.cos(q) + y * math.sin(q)) * 0.0268 for q in np.linspace(0, 2 * math.pi, 41)], 0.0016, "cuerda", pesos, 6)
    nudo = centro + z * medio * 0.42 - y * 0.028 if y.y > 0 else centro + z * medio * 0.42 + y * 0.028
    taller.tubo([nudo, nudo + Vector((0.004, -0.004, -0.012)), nudo + Vector((0.006, -0.001, -0.030))], 0.0013, "cuerda", pesos, 5)
    return taller.pieza("tablillas", rig, mat)


# --- Conjunto ---------------------------------------------------------------


def vestir(cuerpo, rig, postura):
    """`cuerpo`, entero y en su postura."""
    medidas(rig)
    mats, hueco, puesto = materiales(), relleno(), telas.copia_en_postura(cuerpo, "puesto")
    perneras = pantalon(rig, puesto, mats["tunica"])
    otra_postura = separadas(rig)
    # La tercera: escribiendo sentado, con la postura sacada del juego (src/escribir.ts). Si cambia allí, hay que volver a sacarla.
    escribe = {**postura, **ropaje.apoyado(rig, "escribiendo.json")}
    paño, final, sitio, caidas = ropa.tunica(cuerpo, rig, postura, (60, 60), alarga=alargar(cuerpo), agarra=sujeta, obstaculos=[hueco],
                                             luego=[(otra_postura, (40, 50)), (postura, (35, 25)), (escribe, (60, 60))], engorda=0.012)
    bpy.data.objects.remove(hueco, do_unlink=True)
    # Antes de escribir vuelve a colgar: si no, la manga se lleva los dobleces de la segunda.
    sitio, final, otra, escrita = ropaje.afinar(paño.data, sitio, final, caidas[0], caidas[2])
    volver = ropaje.posar(rig, otra_postura)
    otra = ropaje.rematar(cuerpo, paño.data, otra, sitio, 0.004, (4, 3, 4), 0.06)
    volver()
    volver = ropaje.posar(rig, escribe)
    escrita = ropaje.rematar(cuerpo, paño.data, escrita, sitio, 0.004, (4, 3, 4), 0.06)
    volver()
    final = ropaje.rematar(cuerpo, paño.data, final, sitio)
    final = enfrentar(paño.data, final, sitio)
    dibujar(paño, sitio, mats)
    ropa.huesos_manga(rig, ropa.Paño([p for p, s in zip(final, sitio) if s[2] == 0], [s for s in sitio if s[2] == 0]))
    reparto = ropaje.suavizar(paño.data, [ropaje.pesos(*s) for s in sitio], 6)
    abierto = paño.copy()
    abierto.data = paño.data.copy()
    bpy.context.scene.collection.objects.link(abierto)
    escribiendo = abierto.copy()
    escribiendo.data = abierto.data.copy()
    bpy.context.scene.collection.objects.link(escribiendo)
    ropa.colocar(abierto, otra, reparto)
    ropa.colocar(escribiendo, escrita, reparto)
    ropa.colocar(paño, final, reparto)
    ropaje.segunda_caida(paño, abierto, rig, sitio, otra_postura)
    ropaje.segunda_caida(paño, escribiendo, rig, sitio, escribe, "_escribe")
    bpy.data.objects.remove(escribiendo, do_unlink=True)
    luz_abierta(paño, abierto)
    bpy.data.objects.remove(abierto, do_unlink=True)

    tronco = ropaje.sin_brazos(cuerpo, "tronco")
    es_torso = lambda f: all(sitio[w.index][2] == 0 and abs(sitio[w.index][0]) < 0.180 for w in f.verts)
    torso = ropaje.solo(paño, es_torso, "torso")
    talle = ropaje.solo(paño, lambda f: all(sitio[w.index][2] < 0.25 and abs(sitio[w.index][0]) < 0.190 for w in f.verts), "talle")
    faldon = ropaje.solo(paño, lambda f: all(sitio[w.index][2] > 0 for w in f.verts), "faldon")
    ceñido = ropa.de_objetos(talle)
    radios = ropa.contorno(ceñido, (CINTURA,), 96, 0.0)

    def radio(j, z):
        a = int(math.floor(j)) % 96
        return radios[a] * (1 - j % 1) + radios[(a + 1) % 96] * (j % 1) + 0.003

    cosido, en_piel = ropa.pesos_de(torso), ropa.pesos_de(tronco)

    def del_cuello(p):
        k = v.suave(1.26, 1.36, p.z)
        partes = []
        for reparto in (cosido(p), en_piel(p)):
            total = sum(reparto.values()) or 1
            partes.append({h: x / total for h, x in reparto.items()})
        return {h: partes[0].get(h, 0) * (1 - k) + partes[1].get(h, 0) * k for h in {**partes[0], **partes[1]}}

    piezas, bordes = cabos(rig, tronco, mats["lino"])
    prendas = [paño, *piezas]
    for o in ropa.cuello(rig, tronco, torso, radio, {"brocado": mats["meandros"], "seda": mats["lino"]}, cosido):
        if o.name.startswith("pintada") or "blanco" in o.name:
            bpy.data.objects.remove(o, do_unlink=True)
            continue
        tensar(o)
        if o.name == "cuello-filo-L":  # Donde se cruzan, el de encima pasa holgado.
            for w in o.data.vertices:
                w.co.y -= 0.0050 * v.suave(1.18, 1.23, w.co.z) * v.suave(1.36, 1.30, w.co.z)
        ropa.colocar(o, [w.co.copy() for w in o.data.vertices], ropaje.suavizar(o.data, [del_cuello(w.co) for w in o.data.vertices]))
        largo = 0.55
        medio = [o.data.vertices[20 * 9 + j].co for j in (0, 8)]
        del_reves = abs(medio[0].x) > abs(medio[1].x)
        for cara in o.data.polygons:
            sitios = [divmod(k, 9) for k in cara.vertices]
            sitios = [(i, (8 - j if del_reves else j) / 8 * SOLAPA) for i, j in sitios]
            lisa = max(q for _, q in sitios) < LISA + 1e-4  # La orilla de dentro.
            for b, (i, q) in zip(cara.loop_indices, sitios):
                k = (q - LISA) / (SOLAPA - LISA)
                o.data.uv_layers.active.data[b].uv = (GRECA + 0.004 + q / LISA * (0.992 - GRECA) if lisa else GRECA * (0.004 + 0.992 * (1 - k if del_reves else k)), i / 71 * largo / (SOLAPA - LISA) / (20 / 16))
        prendas.append(o)
    ropa.ajustar(FILO=tuple((x + 0.012 * (x > 0.02), y, z) for x, y, z in FILO))  # El corte, bien metido bajo el cuello.
    ropa.abrir_escote(paño, lambda f: f.calc_center_median().z > CINTURA and f.calc_center_median().y < 0.052)
    sitio = [d.vector.copy() for d in paño.data.attributes["patron"].data]  # Al recortar cambian los números.
    for _ in range(3):
        asentar(paño, [o for o in prendas if "filo" in o.name])
    recortar_cabos([o for o in prendas if "cabo" in o.name], ropa.de_objetos(*(o for o in prendas if "filo" in o.name)))
    prendas.append(panuelo(rig, tronco, prendas, bordes, mats["lino"]))
    prendas.append(enagua(paño, sitio, rig, mats["musgo"]))
    prendas += perneras
    prendas += zapatos(rig, mats["cosas"])
    prendas.append(cinto(rig, ceñido, mats["cosas"]))
    prendas.append(colgantes(rig, ropa.de_objetos(faldon), mats["cosas"]))
    prendas.append(tablillas(rig, ropa.de_objetos(torso, *(o for o in prendas if "filo" in o.name)), mats["cosas"]))
    ropaje.sombrear(prendas, paño)
    for o in prendas:
        if o.name.startswith(("cabo", "panuelo")):
            alisar_luz(o)
        if o.data.materials[0].name != "cosas":
            ahondar(o)
    mezclar_luz(paño)
    for o in (tronco, puesto, torso, talle, faldon):
        bpy.data.objects.remove(o, do_unlink=True)
    ropa.guardar(prendas, rig)
    for o in prendas:
        o.name = "tunica-" + o.name
    return prendas
