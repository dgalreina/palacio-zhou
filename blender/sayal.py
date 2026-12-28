"""La ropa de los porteadores, Douzi y Shitou: chaqueta de cáñamo cruzada hasta medio muslo, con las mangas remangadas, ceñida
con una faja de tela; pantalón abombado, vendas en las piernas, sandalias de cuerda y un pañuelo que les tapa todo el pelo.

La chaqueta es un solo paño, cortado y dejado caer como la túnica de Shen (toga.py). Todo lo de tela comparte un mismo
tejido claro, y el color de cada prenda, sus manchas y su polvo van en los vértices: así pesa poco y sirve para los dos."""
import math
import os

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector, kdtree, noise

import bordado
import ropa
import ropaje
import sedas
import telas
import toga
import vestuario as v

TELA = 0.22  # Metros que cubre el tejido antes de repetirse.
CINTURA, BAJO = 1.035, 0.700  # De la faja y del filo de la chaqueta al suelo.
LARGO, FILAS = CINTURA - BAJO, 24
VUELO = (0.222, 0.182)
SOLAPA = 0.062
VUELTA = 0.052  # Lo que mide la manga remangada.
ALZADOS = {"Arm": (0.45, 0.62, 0.64), "ForeArm": (0.05, 0.90, 0.35)}  # Hacia dónde van los brazos en alto: fuera, arriba y delante.
ALZADO = (("_alzado", 0), ("_alzado_normal", 1))
RODILLA = 0.345  # Hasta aquí baja el pantalón.
FILO = ((-0.016, 0.049, 1.450), (0.050, 0.036, 1.452), (0.084, -0.011, 1.436), (0.074, -0.058, 1.394), (0.052, -0.094, 1.338),
        (0.018, -0.118, 1.268), (-0.030, -0.128, 1.190), (-0.076, -0.122, 1.115), (-0.108, -0.105, 1.030))
MANDIL = -0.034  # Por aquí baja la orilla de la chaqueta, de la faja al filo.


def ruido(p, escala, semilla=0.0):
    return noise.noise(Vector((p[0] * escala + semilla, p[1] * escala, p[2] * escala)))


# --- Telas ------------------------------------------------------------------


def materiales():
    azar = np.random.default_rng(23)
    # Cáñamo hilado a mano, de una foto (OpenAI) cosida para que se repita sin junta; el color lo ponen los vértices.
    foto = bpy.data.images.load(os.path.join(os.path.dirname(os.path.abspath(__file__)), "texturas", "canamo.webp"))
    lado = foto.size[0]
    pixeles = np.empty(lado * lado * 4, np.float32)
    foto.pixels.foreach_get(pixeles)
    bpy.data.images.remove(foto)
    foto = pixeles.reshape(lado, lado, 4)[..., :3]
    luz = foto.mean(2)
    contraste = 1 + 1.25 * (luz / luz.mean() - 1)
    tinte = 1 + 0.5 * (foto / luz[..., None] / (foto / luz[..., None]).mean((0, 1)) - 1)
    color = np.clip(0.50 * contraste[..., None] * tinte, 0, 1)
    canamo = toga.tejido("canamo", color, np.clip(0.5 + 2.2 * (luz - luz.mean()), 0, 1), 0.95, 2.2)

    # Cuerda de paja: cabos torcidos en diagonal. u, a lo largo; v, alrededor.
    n = 256
    x, y = np.meshgrid(np.arange(n) / n, np.arange(n) / n)
    fase = (x * 2 + y * 2) % 1
    cabo = np.sin(np.pi * fase) ** 0.55
    fibra = np.sin(2 * np.pi * ((x * 2 + y * 2) * 9 + (x - y))) * 0.5 + 0.5
    pajas = azar.normal(1, 0.10, (16, 16))[(y * 16).astype(int), (x * 16).astype(int)]
    paja = np.array((0.33, 0.245, 0.120)) * (0.28 + 0.72 * cabo[..., None]) * (0.80 + 0.25 * fibra[..., None]) * pajas[..., None]
    esparto = toga.tejido("esparto", paja, (cabo * 5 + fibra * 0.5).astype(np.float32), 0.9, 1.2)
    return {"canamo": canamo, "esparto": esparto}


# --- Corte de la chaqueta ---------------------------------------------------


def medidas(rig, ancho=0.0):
    """`ancho`: lo que se le da de más a la manga, para un brazo fuerte."""
    b = rig.data.bones
    codo = b[v.H + "LeftArm"].head_local.x + b[v.H + "LeftArm"].length
    puno = round((codo + 0.050) / ropa.PASO) * ropa.PASO
    toga.ajustar(CINTURA=CINTURA, BAJO=BAJO, LARGO=LARGO, FILAS=FILAS, VUELO=VUELO)
    ropa.ajustar(PUNO=puno, COSTADO=0.176, CINTURA=CINTURA, TALLE=0.42, RECOGE=0.0, FAJA_ALTA=CINTURA + 0.022, FAJA_BAJA=CINTURA - 0.022,
                 FILO=FILO, FILO_DEBAJO=(*FILO[:6], (-0.012, -0.122, 1.222)), ANCHO_FILO=SOLAPA, ENTRETELA=30, ALZA=0.0050, CANTO=0.0030, DOBLEZ=5, DOBLEZ_PUNO=40,
                 ALZA_DENTRO=0.0040, ENTRETELA_DENTRO=20, ANCHO_DENTRO=0.050, DENTRO=tuple((x * 1.20, y, z - 0.026) for x, y, z in ropa.DENTRO), REPASA=10,
                 ALTO_HOMBRO=0.058 + ancho, MEDIA_MANGA=0.055 + ancho,
                 CUELGA=((0.176, 0.270 + ancho), (0.215, 0.215 + 1.6 * ancho), (0.28, 0.200 + 1.6 * ancho), (0.36, 0.180 + 1.2 * ancho), (puno, 0.158 + 0.5 * ancho)))
    return codo


def pesos_chaqueta(codo):
    def pesos(x, t, u):
        if u > 0:
            baja = v.suave(0.05, 0.22, u)
            return {"Spine": 1 - baja, "Hips": baja}
        a, q, lado = abs(x), abs(t), "Left" if x > 0 else "Right"
        brazo = v.suave(0.105, 0.225, a) * (1 - v.suave(0.30, 0.70, q) * v.suave(0.235, 0.190, a))
        ante = v.suave(codo - 0.090, codo - 0.008, a)  # La manga se dobla justo por encima del rollo.
        alto, medio = v.suave(0.55, 0.15, q), v.suave(1.0, 0.55, q)
        return {"Spine2": (1 - brazo) * alto, "Spine1": (1 - brazo) * (1 - alto) * medio, "Spine": (1 - brazo) * (1 - alto) * (1 - medio),
                f"{lado}Arm": brazo * (1 - ante), f"{lado}ForeArm": brazo * ante}

    return pesos


def alzados(rig, postura):
    """La otra postura: los dos brazos en alto, a medio camino entre hacer visera, secarse la frente y estirarse. Como en
    src/gestos.ts, cada hueso gira lo justo desde el reposo."""
    volver, nueva = ropaje.posar(rig, postura), dict(postura)
    for lado, s in (("Left", 1), ("Right", -1)):
        for hueso, (fuera, arriba, delante) in ALZADOS.items():
            pb = rig.pose.bones[f"{v.H}{lado}{hueso}"]
            giro = pb.matrix.to_quaternion()
            hacia = Vector((fuera * s, -delante, arriba)).normalized()
            pb.matrix = Matrix.Translation(pb.matrix.translation) @ ((giro @ Vector((0, 1, 0))).rotation_difference(hacia) @ giro).to_matrix().to_4x4()
            bpy.context.view_layer.update()
            nueva[lado + hueso] = pb.rotation_quaternion.copy()
    volver()
    return nueva


def caida_alzada(paño, alto, rig, sitio, postura):
    """Lo que cambia cada punto de la manga de una caída a la otra, ya sin postura; el juego lo suma según sube cada
    brazo (src/mangas.ts). El rollo va fijo al antebrazo: ahí las dos caídas coinciden."""
    def sin_postura(o):
        o.data.update()
        return [(m.inverted_safe() @ w.co, (m.to_3x3().inverted_safe() @ w.normal).normalized()) for w, m in zip(o.data.vertices, telas.matrices(o, rig))]

    antes = sin_postura(paño)
    volver = ropaje.posar(rig, postura)
    luego = sin_postura(alto)
    volver()
    boca = ropa.PUNO - VUELTA
    cuanto = [v.suave(0.095, 0.165, abs(x)) * v.suave(boca - 0.004, boca - 0.060, abs(x)) * v.suave(1.0, 0.86, abs(t) if abs(x) < ropa.COSTADO + 0.02 else 0) if u == 0 else 0.0 for x, t, u in sitio]
    for nombre, i in ALZADO:
        capa = paño.data.attributes.new(nombre, "FLOAT_VECTOR", "POINT")
        for d, a, b, k in zip(capa.data, antes, luego, cuanto):
            q = (b[i] - a[i]) * k
            d.vector = (q.x, q.z, -q.y)  # Con los ejes del juego.


def seguir_caida(paño, piezas):
    """Lo cosido encima de la manga cambia de caída con ella."""
    arbol = kdtree.KDTree(len(paño.data.vertices))
    for w in paño.data.vertices:
        arbol.insert(w.co, w.index)
    arbol.balance()
    for o in piezas:
        cerca = [arbol.find_n(w.co, 4) for w in o.data.vertices]
        for nombre, _ in ALZADO:
            de, capa = paño.data.attributes[nombre].data, o.data.attributes.new(nombre, "FLOAT_VECTOR", "POINT")
            for d, vecinos in zip(capa.data, cerca):
                pesos = [1 / (lejos + 1e-4) for _, _, lejos in vecinos]
                d.vector = sum((de[i].vector * p for (_, i, _), p in zip(vecinos, pesos)), Vector()) / sum(pesos)


def relleno():
    """Un volumen liso en lugar de las perneras, para que la chaqueta no se enganche en ellas al caer."""
    n, puntos = 48, []
    for z, rx, ry in ((0.62, 0.196, 0.142), (0.74, 0.190, 0.140), (0.86, 0.172, 0.130), (0.95, 0.150, 0.114)):
        puntos.append([Vector((math.sin(2 * math.pi * j / n) * rx, ropa.CENTRO_Y - math.cos(2 * math.pi * j / n) * ry, z)) for j in range(n)])
    vs, caras, _, _ = v.rejilla(puntos, lambda i, j: (0, 0), True, lambda i, j: 0)
    malla = bpy.data.meshes.new("relleno")
    malla.from_pydata([tuple(p) for p in vs], [], caras)
    o = bpy.data.objects.new("relleno", malla)
    bpy.context.scene.collection.objects.link(o)
    return o


def dibujar(paño, sitio, mat):
    malla = paño.data
    malla.materials.clear()
    malla.materials.append(mat)
    capa = malla.uv_layers.new(name="UVMap")
    arcos = [d.vector for d in malla.attributes["arco"].data]
    for c in malla.polygons:
        q = [arcos[k] for k in c.vertices]
        ancho = [a.x for a in q]
        if max(sitio[k][2] for k in c.vertices) > 0 and max(ancho) - min(ancho) > 0.5:
            vuelta = max(a.z for a in q)
            ancho = [a if a > 0 else a + vuelta for a in ancho]
        c.material_index, c.use_smooth = 0, True
        for b, a, x in zip(c.loop_indices, q, ancho):
            capa.data[b].uv = (x / TELA, a.y / TELA)


# --- Piezas de tela sueltas -------------------------------------------------


def tela(nombre, rig, filas, mat, pesos, cerrada=False, ancho=None, largo=None):
    """Una rejilla de puntos con el tejido a su medida."""
    P = [[Vector(p) for p in f] for f in filas]
    m, n = len(P), len(P[0])
    medio = P[m // 2]
    ancho = ancho or sum((medio[(j + 1) % n] - medio[j]).length for j in range(n if cerrada else n - 1))
    largo = largo or sum((P[i + 1][n // 2] - P[i][n // 2]).length for i in range(m - 1))
    vs, c, uv, ind = v.rejilla(P, lambda i, j: (j / n * ancho / TELA, i / m * largo / TELA), cerrada, lambda i, j: 0)
    reparto = [pesos(p) if callable(pesos) else pesos for p in vs]
    return toga.sin_modificadores(v.crear(nombre, rig, vs, c, uv, [mat], ind, reparto))


def cinta(nombre, rig, eje, fuera, medio, mat, pesos, pliegues=2.5, hondo=0.003, grueso=0.0028, filas=26, n=11, semilla=0.0, punta=0.0):
    """Un cabo de tela: sigue `eje`, mira hacia `fuera` y mide `medio(t)` a cada lado. Lleva pliegues a lo largo y las dos caras."""
    linea, _ = v.curva(eje, filas)
    anillos = []
    for i, p in enumerate(linea):
        t = i / (filas - 1)
        d = (linea[min(i + 1, filas - 1)] - linea[max(i - 1, 0)]).normalized()
        f = fuera(t) if callable(fuera) else fuera
        f = (f - d * f.dot(d)).normalized()
        lado = d.cross(f).normalized()
        delante, detras = [], []
        for k in range(n):
            s = 2 * k / (n - 1) - 1
            onda = hondo * math.sin(math.pi * pliegues * s + 1.7 * t + semilla) * (0.5 + 0.5 * t)
            q = p + lado * (medio(t) * s) + f * (onda + 0.004 * ruido((s, t * 2, semilla), 1.3)) + d * (punta * abs(s) ** 1.5 * v.suave(0.7, 1.0, t))
            canto = grueso * (1 - abs(s) ** 6)
            delante.append(q + f * canto)
            detras.append(q - f * canto)
        anillos.append(delante + detras[::-1])
    for i, cierra in ((0, anillos[0]), (-1, anillos[-1])):  # Los extremos, cerrados.
        centro = sum((Vector(q) for q in cierra), Vector()) / len(cierra)
        tapa = [q.lerp(centro, 0.02) if False else (q + cierra[len(cierra) - 1 - k]) / 2 for k, q in enumerate(cierra)]
        anillos.insert(0 if i == 0 else len(anillos), tapa)
    o = tela(nombre, rig, anillos, mat, pesos, True)
    toga.hacia_fuera(o)
    return o


def bulto(nombre, rig, centro, ejes, medio, mat, pesos, vueltas=2.0, semilla=0.0):
    """El nudo: una bola aplastada con las vueltas de la tela marcadas."""
    z, y, x = ejes  # Los polos de la bola, a los lados: de frente se les vería el remolino.
    c, b, a = medio
    y, x, b, a = x, y, a, b
    filas = []
    for i in range(13):
        f = math.pi * i / 12
        fila = []
        for j in range(22):
            q = 2 * math.pi * j / 22
            r = 1 + 0.13 * math.sin(vueltas * q + 3.2 * math.cos(f) + semilla) + 0.05 * math.sin(5 * q - 4 * f + semilla)
            s = max(math.sin(f), 0.02) ** 0.8
            fila.append(centro + x * (a * r * s * math.cos(q)) + y * (b * r * s * math.sin(q)) + z * (c * math.cos(f) * (0.94 + 0.06 * r)))
        filas.append(fila)
    o = tela(nombre, rig, filas, mat, pesos, True)
    toga.hacia_fuera(o)
    return o


def remangado(rig, paño, sitio, mat):
    """La manga, vuelta dos veces sobre sí misma: un rollo de forro claro alrededor de la boca."""
    piezas = []
    malla = paño.data
    puntos = {(round(s[0], 5), round(s[1], 5)): malla.vertices[i].co.copy() for i, s in enumerate(sitio) if s[2] == 0}
    for lado, s in (("L", 1), ("R", -1)):
        xs = sorted({x for x, _ in puntos if x * s > 0}, key=abs)
        fin = abs(xs[-1])
        def anillo(a):
            x = min(xs, key=lambda q: abs(abs(q) - a))
            ts = sorted(t for q, t in puntos if q == x)
            ts = ts[:-1] if ts[-1] > 0.9999 and ts[0] < -0.9999 else ts
            P = np.array([puntos[x, t] for t in ts])
            k, m = np.linspace(0, len(P), 40, endpoint=False), len(P)
            i, f = k.astype(int), (k % 1)[:, None]
            P = P[i % m] * (1 - f) + P[(i + 1) % m] * f
            F = np.fft.rfft(P, axis=0)
            F[5:] = 0
            F[2:] *= 0.45  # Más redonda que la manga: el rollo es tieso.
            return np.fft.irfft(F, 40, axis=0)
        boca, dentro = anillo(fin), anillo(fin - VUELTA)
        eje = boca.mean(0) - dentro.mean(0)
        filas = []
        # (a lo largo de la vuelta, cuánto sale): por fuera dos capas y, en la boca, el doblez hacia dentro.
        perfil = [(-0.05, 0.0010), (0.0, 0.0066), (0.10, 0.0088), (0.24, 0.0092), (0.36, 0.0080), (0.43, 0.0056), (0.48, 0.0084), (0.58, 0.0118), (0.76, 0.0126), (0.92, 0.0110), (1.02, 0.0070), (1.05, 0.0015), (1.02, -0.0035), (0.90, -0.0050)]
        for k, sale in perfil:
            base = dentro + (boca - dentro) * k
            centro = base.mean(0)
            r = base - centro
            r -= np.outer(r @ eje, eje) / (eje @ eje)
            n = r / np.linalg.norm(r, axis=1, keepdims=True)
            a = np.arange(40) / 40 * 2 * np.pi
            onda = 0.0016 * np.sin(5 * a + 3 * k + s) + 0.0012 * np.sin(9 * a - 5 * k + 2 * s)
            corre = 0.0035 * np.sin(2 * a + s + (2 if k > 0.5 else 0)) + 0.0020 * np.sin(5 * a + 4 * s)
            nuevo = base + n * (sale + onda * (sale > 0.002))[:, None] + np.outer(corre * (1 if k < 1 else 0.6), eje / np.linalg.norm(eje))
            filas.append(nuevo)
        o = tela(f"puno-{lado}", rig, filas, mat, {("Left" if s > 0 else "Right") + "ForeArm": 1}, True)
        toga.hacia_fuera(o)
        piezas.append(o)
    return piezas


def quitar_boca(paño):
    """Lo de debajo del rollo no se ve y asomaba entre sus arrugas."""
    patron = [d.vector.copy() for d in paño.data.attributes["patron"].data]
    fin = max(abs(s[0]) for s in patron) - VUELTA + 0.004
    bm = bmesh.new()
    bm.from_mesh(paño.data)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if all(patron[w.index][2] == 0 and abs(patron[w.index][0]) > fin for w in f.verts)], context="FACES")
    bm.to_mesh(paño.data)
    bm.free()


def ceñir_hombros(final, sitio, puesto):
    """Por encima del brazo la tela descansa en él y se va soltando poco a poco hacia el puño; por debajo, cuelga."""
    piel = ropa.de_objetos(puesto)
    salida = []
    for p, (x, t, u) in zip(final, sitio):
        k = v.suave(0.10, 0.16, abs(x)) * v.suave(ropa.PUNO - 0.05, ropa.PUNO - 0.14, abs(x)) * v.suave(0.80, 0.35, abs(t)) if u == 0 else 0
        if k > 0:
            pie, normal, _, _ = piel.find_nearest(p)
            sale = (p - pie).dot(normal)
            tope = 0.010 + 0.030 * v.suave(0.10, 0.70, abs(t)) + 0.020 * v.suave(0.20, ropa.PUNO - 0.08, abs(x))
            if sale > tope:
                p = p - normal * (sale - tope) * k
        salida.append(p)
    return salida


def planchar(malla, final, sitio, veces=30, hombro=False):
    """`hombro`: también ahí, si ha quedado un pellizco. Junto al rollo, que es tieso, la tela se apelotona en el hueco del codo: ahí se quedan solo las arrugas amplias."""
    p = np.array(final)
    e = np.array([a.vertices[:] for a in malla.edges])
    cuantos = np.bincount(e.ravel(), minlength=len(p))[:, None]
    k = np.array([v.suave(ropa.PUNO - 0.26, ropa.PUNO - 0.17, abs(x)) * (u == 0) for x, _, u in sitio])[:, None]
    if hombro:
        k = np.maximum(k, np.array([v.suave(0.12, 0.17, abs(x)) * v.suave(0.46, 0.38, abs(x)) * v.suave(0.95, 0.70, abs(t)) * (u == 0) for x, t, u in sitio])[:, None])
    for _ in range(veces):
        for paso in (0.6, -0.61):
            suma = np.zeros_like(p)
            np.add.at(suma, e[:, 0], p[e[:, 1]])
            np.add.at(suma, e[:, 1], p[e[:, 0]])
            p = p + paso * k * (suma / cuantos - p)
    return [Vector(q) for q in p]


def descubrir(cuerpo, *prendas):
    """Quita la piel de los hombros que queda por fuera de la ropa o tapada por ella. La del cuello no: por el hueco se ve, y si falta, se ve el vacío."""
    tela_ = ropa.de_objetos(*prendas)
    bm = bmesh.new()
    bm.from_mesh(cuerpo.data)
    bm.normal_update()

    def sobra(c):
        p = c.calc_center_median()
        if not (1.28 < p.z < 1.50 and abs(p.x) > 0.088):
            return False
        return any(tela_.ray_cast(p + c.normal * 0.0005 * s, c.normal * s, 0.035)[0] is not None for s in (1, -1))

    bmesh.ops.delete(bm, geom=[c for c in bm.faces if sobra(c)], context="FACES")
    bm.to_mesh(cuerpo.data)
    bm.free()


def meter(perneras, paño):
    """El pantalón, siempre por dentro de la chaqueta."""
    arbol = v.arbol(paño)
    for o in perneras:
        for w in o.data.vertices:
            k = v.suave(BAJO - 0.075, BAJO - 0.005, w.co.z)
            if k == 0:
                continue
            c = Vector((0, ropa.CENTRO_Y, max(w.co.z, BAJO + 0.006)))
            d = Vector((w.co.x, w.co.y - c.y, 0))
            toca = arbol.ray_cast(c + d.normalized() * 0.5, -d.normalized(), 0.5)[0]
            for alto in (0.02, 0.045):  # El faldón se mueve: que no roce tampoco lo de alrededor.
                otro = arbol.ray_cast(c + Vector((0, 0, alto)) + d.normalized() * 0.5, -d.normalized(), 0.5)[0]
                toca = otro if otro and toca and (otro - c).xy.length < (toca - c).xy.length else toca
            if toca:
                sobra = d.length - ((toca - c).xy.length - 0.014)
                if sobra > 0:
                    w.co -= d.normalized() * sobra * k
        o.data.update()


def aligerar(o, parte):
    """Quita caras donde no se notan."""
    mod = o.modifiers.new("menos", "DECIMATE")
    mod.ratio = parte
    with bpy.context.temp_override(object=o, active_object=o):
        while o.modifiers[0] != mod:
            bpy.ops.object.modifier_move_up(modifier="menos")
        bpy.ops.object.modifier_apply(modifier="menos")


def faja(rig, talle, mat):
    """Una tira de tela con dos vueltas flojas, anudada delante, a su izquierda, con los cabos colgando."""
    n, piezas = 110, []
    pesos = ropaje.pesos(0.0, -1.0, 0.05)
    zs = (-0.020, -0.010, 0.0, 0.010, 0.020)
    radio = np.max([np.array(ropa.contorno(talle, (CINTURA + z,), n, 0.0)) for z in zs], axis=0)
    for _ in range(4):
        radio = np.maximum(radio, (np.roll(radio, 1) + np.roll(radio, -1)) / 2)

    def punto(j, sale, z):
        a = 2 * math.pi * j / n
        return Vector((math.sin(a) * (radio[j % n] + sale), ropa.CENTRO_Y - math.cos(a) * (radio[j % n] + sale), CINTURA + z))

    nudo_j = 6
    filas = []
    for k in range(17):
        q = k / 16 * 2 - 1
        fila = []
        for j in range(n):
            a = 2 * math.pi * j / n
            junto = math.exp(-((min(abs(j - nudo_j), n - abs(j - nudo_j)) / 5) ** 2))  # Junto al nudo se estrecha.
            alto = 0.0225 * (1 - 0.42 * junto)
            pliegue = abs(math.sin(math.pi * (1.5 * q + 0.22 * math.sin(3 * a + 1) + 0.12 * math.sin(7 * a)))) ** 0.6
            canto = 1 - abs(q) ** 5
            fila.append(punto(j, 0.0015 + (0.0030 + 0.0055 * pliegue + 0.004 * junto) * canto - 0.002 * (1 - canto), q * alto + 0.0030 * math.sin(2 * a + 0.5) + 0.0016 * math.sin(5 * a)))
        filas.append(fila)
    piezas.append(tela("faja", rig, filas, mat, pesos, True))
    toga.hacia_fuera(piezas[0])
    centro = punto(nudo_j, 0.013, 0.0)
    fuera = Vector((centro.x, centro.y - ropa.CENTRO_Y, 0)).normalized()
    alto = Vector((0, 0, 1))
    lado = alto.cross(fuera).normalized()
    piezas.append(bulto("faja-nudo", rig, centro, ((lado * 0.8 + alto * 0.6).normalized(), (alto * 0.8 - lado * 0.6).normalized(), fuera), (0.0215, 0.0175, 0.0140), mat, pesos, 2, 0.6))
    return piezas, centro, fuera, lado


def cabos_faja(rig, centro, fuera, lado, falda, mat):
    """Los dos cabos, por encima de la chaqueta."""
    piezas = []
    for k, (corre, largo, medio) in enumerate(((0.010, 0.215, 0.0185), (-0.012, 0.165, 0.0170))):
        eje = []
        for t in np.linspace(0, 1, 6):
            p = centro + lado * (corre * (0.3 + 0.9 * t)) - Vector((0, 0, 1)) * (0.006 + largo * t)
            toca = falda.ray_cast(Vector((p.x, -0.6, p.z)), Vector((0, 1, 0)), 0.8)[0]
            if toca:
                p.y = min(toca.y - 0.0065 - 0.0050 * (1 - k), centro.y + 0.010 * t)
            eje.append(p)
        piezas.append(cinta(f"faja-cabo-{k}", rig, eje, fuera, lambda t: medio * (0.55 + 0.45 * v.suave(0, 0.45, t)), mat, {"Hips": 1}, 2.4, 0.0036, 0.0016, 22, 11, 2.1 * k, 0.006 * (1 - 2 * k)))
    return piezas


def orilla(rig, paño, mat, pesos):
    """La orilla de la hoja de encima: baja desde la faja, vuelta y cosida, y le da su canto."""
    arbol = v.arbol(paño)
    filas = []
    for i in range(30):
        t = i / 29
        z = CINTURA - 0.004 - (LARGO - 0.003) * t
        fila = []
        for x, sale in ((0.000, -0.003), (0.0, 0.0045), (0.003, 0.0062), (0.010, 0.0058), (0.022, 0.0050), (0.033, 0.0042), (0.036, 0.0022), (0.040, -0.002)):
            q = MANDIL + 0.006 * t + x
            toca = arbol.ray_cast(Vector((q, -0.6, z)), Vector((0, 1, 0)), 0.8)
            if toca[0] is None:
                toca = arbol.find_nearest(Vector((q, -0.2, z)))
            fila.append(toca[0] + Vector((0, -1, 0)) * sale)
        filas.append(fila)
    P = np.array(filas)
    for _ in range(4):
        P[1:-1] = (P[:-2] + 2 * P[1:-1] + P[2:]) / 4
    o = tela("orilla", rig, P, mat, pesos)
    if sum(c.normal.y for c in o.data.polygons) > 0:
        for c in o.data.polygons:
            c.flip()
    return o


def remiendo(nombre, rig, arbol, centro, mira, giro, medio, mat, pesos, hilo):
    """Un retal cosido encima con puntadas a la vista."""
    mira = mira.normalized()
    if (centro - Vector((centro.x * 0.55, ropa.CENTRO_Y, centro.z))).dot(mira) < 0:  # Hacia fuera del cuerpo.
        mira = -mira
    x = Vector((0, 0, 1)).cross(-mira).normalized()
    x = x * math.cos(giro) + mira.cross(x) * math.sin(giro)
    y = mira.cross(x).normalized()

    def en(a, b, sale):
        p = centro + x * a + y * b
        toca, n = arbol.ray_cast(p + mira * 0.08, -mira, 0.20)[:2]
        if toca is None:
            toca, n = arbol.find_nearest(p)[:2]
        n = n if n.dot(mira) > 0 else -n
        return toca + n * sale

    m, filas = 9, []
    for i in range(m):
        b = 2 * i / (m - 1) - 1
        fila = []
        for j in range(m):
            a = 2 * j / (m - 1) - 1
            borde = max(abs(a), abs(b))
            tuerce = 0.10 * ruido((a * 1.4, b * 1.4, centro.x * 40), 1.0)
            fila.append(en(medio[0] * (a + tuerce * borde), medio[1] * (b + tuerce * borde), 0.0004 if borde > 0.99 else 0.0024))
        filas.append(fila)
    o = tela(nombre, rig, filas, mat, pesos)
    if sum(c.normal.dot(mira) for c in o.data.polygons) < 0:
        for c in o.data.polygons:
            c.flip()
    puntos, caras = [], []
    vuelta = [(-1 + 2 * k / 7, -1, 0, -1) for k in range(7)] + [(1, -1 + 2 * k / 7, 1, 0) for k in range(7)] + [(1 - 2 * k / 7, 1, 0, 1) for k in range(7)] + [(-1, 1 - 2 * k / 7, -1, 0) for k in range(7)]
    for a, b, da, db in vuelta:
        a, b = a + (0.14 if db else 0), b + (0.14 if da else 0)
        p, q = en(medio[0] * a - da * 0.0050, medio[1] * b - db * 0.0050, 0.0034), en(medio[0] * a + da * 0.0034 + 0.001 * db, medio[1] * b + db * 0.0034, 0.0016)
        s = (q - p).normalized().cross(mira).normalized() * 0.00085
        k = len(puntos)
        puntos += [p - s, p + s, q + s, q - s]
        caras.append((k, k + 1, k + 2, k + 3) if (s.cross(q - p)).dot(mira) > 0 else (k + 3, k + 2, k + 1, k))
    h = toga.sin_modificadores(v.crear(f"{nombre}-hilo", rig, puntos, caras, [[(0, 0), (0.01, 0), (0.01, 0.04), (0, 0.04)]] * len(caras), [mat], [0] * len(caras), [pesos(p) for p in puntos]))
    return [o, h]


def hombrera(rig, arbol, x0, medio, mat, pesos):
    """Un paño doblado en varias capas sobre el hombro, donde apoya la vara: cae un poco por delante y por detrás."""
    filas_, n, capas = 44, 40, 3
    alto = max(arbol.ray_cast(Vector((x0, y, 1.9)), Vector((0, 0, -1)))[0].z for y in (-0.02, 0.0, 0.02, 0.04))
    eje = Vector((0, 0.022, alto - 0.105))
    angulos = np.linspace(math.radians(-58), math.radians(54), filas_)
    anchos = np.linspace(-1, 1, 21)
    R = np.zeros((filas_, len(anchos)))
    for i, a in enumerate(angulos):
        for j, s in enumerate(anchos):
            o, d = eje + Vector((x0 + s * medio, 0, 0)), Vector((0, math.sin(a), math.cos(a)))
            toca = arbol.ray_cast(o + d * 0.35, -d, 0.35)[0]
            R[i, j] = (toca - o).length if toca else 0.0
    debajo = R.copy()
    for _ in range(14):  # Es gordo: no copia cada arruga de debajo.
        m = R.copy()
        m[1:-1] = (R[:-2] + 2 * R[1:-1] + R[2:]) / 4
        m[:, 1:-1] = (m[:, :-2] + 2 * m[:, 1:-1] + m[:, 2:]) / 4
        R = np.maximum(m, debajo - 0.0010)
    grueso, anillos, centros = 0.0190, [], []
    for i, a in enumerate(angulos):
        t = i / (filas_ - 1)
        d = Vector((0, math.sin(a), math.cos(a)))
        punta = v.suave(0.0, 0.05, t) * v.suave(1.0, 0.95, t)
        anillo = []
        for k in range(2 * n):
            arriba = k < n
            q = (k % n) / (n - 1)
            s = (2 * q - 1) if arriba else (1 - 2 * q)
            canto = max(0.0, 1 - abs(s) ** 10) ** 0.5
            h = grueso * (0.5 + 0.5 * canto if arriba else 0.5 - 0.5 * canto)
            # En el canto se ven las capas, cada una con su lomo.
            lomo = abs(math.sin(math.pi * capas * h / grueso)) ** 0.5
            fuera = medio * s * (1 + 0.05 * ruido((t * 3, h * 90, 2.0), 1.0)) + math.copysign(0.0045 * lomo, s) * v.suave(0.90, 1.0, abs(s))
            r = float(np.interp(s, anchos, R[i])) + 0.0010 + h * (0.55 + 0.45 * punta) + (0.0030 * ruido((s * 1.6, t * 4, 5.0), 1.0) if arriba else 0)
            anillo.append(eje + Vector((x0 + fuera + 0.010 * math.sin(2.4 * t), 0, 0)) + d * r)
        anillos.append(anillo)
    for i in (0, -1):
        c = anillos[i]
        tapa = [(p + c[2 * n - 1 - k]) / 2 for k, p in enumerate(c)]
        anillos.insert(0 if i == 0 else len(anillos), tapa)
    o = tela("hombrera", rig, anillos, mat, pesos, True)
    toga.hacia_fuera(o)
    # Los flecos de los dos extremos.
    puntos, caras, azar = [], [], np.random.default_rng(4)
    for anillo, sigue in ((anillos[1], anillos[3]), (anillos[-2], anillos[-4])):
        for _ in range(70):
            k = int(azar.integers(1, 2 * n - 1))
            p, d = anillo[k], (anillo[k] - sigue[k]).normalized()
            w = Vector((1, 0, 0)) * 0.0006
            p2 = p + d * float(azar.uniform(0.004, 0.011)) + Vector(azar.normal(0, 0.0018, 3))
            q = len(puntos)
            puntos += [p - w, p + w, p2 + w * 0.4, p2 - w * 0.4]
            caras += [(q, q + 1, q + 2, q + 3)]
    f = toga.sin_modificadores(v.crear("hombrera-flecos", rig, puntos, caras, [[(0, 0), (0.01, 0), (0.01, 0.04), (0, 0.04)]] * len(caras), [mat], [0] * len(caras), [pesos(p) for p in puntos]))
    return [o, f]


# --- Piernas ----------------------------------------------------------------


def pantalon(rig, puesto, mat):
    """Dos perneras anchas y más largas que su sitio: al caer hacen bolsa bajo la rodilla, donde van atadas."""
    piezas, n, m = [], 56, 46
    for lado, s in (("Left", 1), ("Right", -1)):
        hueso = lambda h: rig.pose.bones[f"{v.H}{lado}{h}"].head.copy()
        cadera, rodilla, pie = hueso("UpLeg"), hueso("Leg"), hueso("Foot")
        fin = rodilla.lerp(pie, (rodilla.z - RODILLA) / (rodilla.z - pie.z))
        fin.y += 0.012
        eje, _ = v.curva([Vector((cadera.x * 0.92, cadera.y, 0.850)), (cadera + rodilla) / 2 + Vector((0.004 * s, 0, 0)), rodilla + Vector((0, 0.004, 0)), fin], m)
        puntos = []
        for i, c in enumerate(eje):
            t = i / (m - 1)
            r = 0.094 + 0.006 * math.sin(math.pi * t) - 0.036 * v.suave(0.86, 0.99, t)
            puntos.append([c + Vector((math.sin(a) * r, -math.cos(a) * r, 0)) * (1 + 0.04 * math.sin(5 * a + 6 * t)) for a in (2 * math.pi * j / n for j in range(n))])
        vs, c, uv, ind = v.rejilla(puntos, lambda i, j: (j / n * 0.62 / TELA, i / m * 0.58 / TELA), True, lambda i, j: 0)
        o = toga.sin_modificadores(v.crear(f"pantalon-{lado}", rig, vs, c, uv, [mat], ind, [{"Hips": 1}] * len(vs)))
        fijo = [1.0 if i < 2 * n or i >= (m - 2) * n else 0.0 for i in range(len(vs))]
        o.parent = None
        final = ropa.dejar_caer(o, [puesto], fijo, 70, shrink_min=-0.17, bending_stiffness=2.0)
        final = ropa.alisar(o.data, final, 6)
        min_z = min(p.z for p in final)
        for k, p in enumerate(final):  # Los frunces que salen de la atadura.
            a, sube = 2 * math.pi * (k % n) / n, p.z - RODILLA
            honda = v.suave(-0.005, 0.012, sube) * v.suave(0.105, 0.020, sube)
            fuera = Vector((p.x - fin.x, p.y - fin.y, 0)).normalized()
            p += fuera * 0.0055 * honda * math.sin(14 * a + 1.6 * math.sin(3 * a + s) + 9 * sube)
            r = Vector((p.x - fin.x, p.y - fin.y, 0))  # Y la bolsa se remete en redondo hacia la venda.
            q = min(max((p.z - min_z) / 0.050, 0), 1)
            meta = 0.050 + max(r.length - 0.050, 0) * math.sqrt(1 - (1 - q) ** 2)
            p.x, p.y = fin.x + r.x * meta / r.length, fin.y + r.y * meta / r.length
        for k, p in enumerate(final):  # Y el dobladillo, atado: un aro limpio que se mete bajo la bolsa.
            falta = m - 1 - k // n
            if falta < 6:
                a = 2 * math.pi * (k % n) / n
                r = 0.047 + 0.0016 * math.sin(14 * a) + 0.0045 * falta
                q = Vector((fin.x + math.sin(a) * r, fin.y - math.cos(a) * r, min_z + 0.003 + 0.0022 * (5 - falta)))
                final[k] = p.lerp(q, 1 - falta / 6)
        reparto = []
        for p in final:
            k = v.suave(rodilla.z + 0.08, rodilla.z - 0.06, p.z)
            reparto.append({f"{lado}UpLeg": 1 - k, f"{lado}Leg": k})
        o.parent = rig
        ropa.colocar(o, final, reparto)
        piezas.append(o)
    return piezas


VENDA = 0.026  # Lo que asoma de cada vuelta de la venda.


def vendas(rig, puesto, mat):
    """Una venda que sube en espiral, cada vuelta pisando a la anterior, y encima dos tiras que la sujetan y se cruzan."""
    piel, piezas = v.arbol(puesto), []
    n, m, abajo, arriba = 40, 78, 0.090, RODILLA + 0.022
    for lado, s in (("Left", 1), ("Right", -1)):
        rodilla, pie = (rig.pose.bones[f"{v.H}{lado}{h}"].head.copy() for h in ("Leg", "Foot"))

        def eje(z):
            c = rodilla.lerp(pie, (rodilla.z - z) / (rodilla.z - pie.z))
            return Vector((c.x, c.y + 0.012, z))

        rumbo = lambda a: Vector((math.sin(a), -math.cos(a), 0))
        zs, R = np.linspace(arriba, abajo, m), np.zeros((m, n))
        for i, z in enumerate(zs):
            for j in range(n):
                d = rumbo(2 * math.pi * j / n)
                toca = piel.ray_cast(eje(z) + d * 0.095, -d, 0.095)[0]
                R[i, j] = (toca - eje(z)).length if toca else 0.03
        pierna = R.copy()
        for _ in range(5):  # Aprietan y alisan la pierna.
            R = (np.roll(R, 1, 1) + 2 * R + np.roll(R, -1, 1)) / 4
            R[1:-1] = (R[:-2] + 2 * R[1:-1] + R[2:]) / 4
        R = np.maximum(R, np.minimum(pierna - 0.0010, R + 0.008))  # Sin que asome el empeine.
        filas, tono = [], []
        for i, z in enumerate(zs):
            fila = []
            for j in range(n):
                a = 2 * math.pi * j / n
                q = (z + s * a / (2 * math.pi) * VENDA + 0.0022 * math.sin(2 * a + 60 * z)) / VENDA
                k, q = math.floor(q), q % 1  # 0, el borde de abajo de la vuelta, que monta sobre la siguiente.
                fila.append(eje(z) + rumbo(a) * (R[i, j] + 0.0022 + 0.0036 * (1 - q) * v.suave(0, 0.10, q)))
                tono.append((0.50 + 0.62 * v.suave(1.0, 0.62, q)) * (0.6 + 0.4 * v.suave(0, 0.08, q)) * (1 + 0.10 * math.sin(k * 4.1)))
            filas.append(fila)
        pesos = lambda p, lado=lado: {lado + "Leg": 1 - 0.6 * v.suave(0.105, 0.070, p.z), lado + "Foot": 0.6 * v.suave(0.105, 0.070, p.z)}

        def anotar(o, tono):
            o.data.attributes.new("tono", "FLOAT", "POINT").data.foreach_set("value", np.array(tono, np.float32))
            medio = eje((arriba + abajo) / 2)
            if sum(c.normal.dot(Vector((c.center.x - medio.x, c.center.y - medio.y, 0))) for c in o.data.polygons) < 0:
                for c in o.data.polygons:
                    c.flip()
            piezas.append(o)

        anotar(tela(f"venda-{lado}", rig, filas, mat, pesos, True), tono)

        def radio(a, z):
            i, j = min(max((arriba - z) / (arriba - abajo), 0), 1) * (m - 1), (a / (2 * math.pi) % 1) * n
            i0, j0 = min(int(i), m - 2), int(j) % n
            fila = lambda i: R[i, j0] * (1 - j % 1) + R[i, (j0 + 1) % n] * (j % 1)
            return fila(i0) * (1 - (i - i0)) + fila(i0 + 1) * (i - i0)

        for signo in (1, -1):  # Se cruzan delante y detrás.
            filas, tono = [], []
            for k in range(133):
                t = k / 132
                a, z = signo * (2 * math.pi * 3 * t), arriba - 0.030 - (arriba - abajo - 0.046) * t
                fila = []
                for w in range(7):
                    q = w / 3 - 1
                    z_ = z + 0.0074 * q * (1 + 0.12 * math.sin(23 * t + signo))
                    a_ = a + signo * 0.10 * q
                    sale = 0.0062 + (0.0010 if signo > 0 else 0.0026 * max(math.cos(a) ** 8, 0)) + 0.0026 * (1 - abs(q) ** 3) + 0.0008 * math.sin(5 * q + 9 * t)
                    fila.append(eje(z_) + rumbo(a_) * (radio(a_, z_) + (sale if abs(q) < 0.99 else 0.0030)))
                    tono.append(1.30 - 0.55 * abs(q) ** 4)
                filas.append(fila)
            anotar(tela(f"venda-tira-{lado}{signo}", rig, filas, mat, pesos), tono)
    return piezas


SUELA = 0.012


def levantar_pies(*cuerpos):
    """El pie se apoya sobre la suela: su planta sube y el tobillo se queda donde estaba."""
    for o in cuerpos:
        for w in o.data.vertices:
            if w.co.z < 0.075:
                w.co.z = SUELA + max(w.co.z, 0) * (0.075 - SUELA) / 0.075


def sandalias(rig, puesto, mat):
    """Suela de cuerda trenzada y cordeles cruzados sobre el empeine, con los dedos al aire."""
    piel, piezas = v.arbol(puesto), []
    for lado, s in (("Left", 1), ("Right", -1)):
        taller = toga.Taller()
        punta = f"{v.H}{lado}ToeBase"
        doblez = rig.pose.bones[punta].head.copy()
        planta = [w.co for w in puesto.data.vertices if w.co.x * s > 0 and w.co.z < 0.045]
        rumbo = Vector((0, -1, 0))
        ys = sorted(p.y for p in planta)
        talon, dedos = ys[-1], ys[0]
        # El contorno de la huella, a tramos, un poco más ancho que el pie.
        izq, der, n = [], [], 22
        for k in range(n):
            y = talon + (dedos - talon) * k / (n - 1)
            cerca = [p.x for p in planta if abs(p.y - y) < 0.009]
            a, b = (min(cerca), max(cerca)) if cerca else (izq[-1], der[-1])
            izq.append(a), der.append(b)
        suaviza = lambda q: np.convolve(np.pad(q, 2, "edge"), np.ones(5) / 5, "valid")
        izq, der = suaviza(np.array(izq)) - 0.004, suaviza(np.array(der)) + 0.004
        largo = [talon + 0.006 + (dedos - talon - 0.013) * k / (n - 1) for k in range(n)]
        centro = [(a + b) / 2 for a, b in zip(izq, der)]
        cierra = [min(1, 0.55 + 3.2 * (min(k, n - 1 - k) / (n - 1)) ** 0.8) for k in range(n)]
        izq = [c + (a - c) * q for a, c, q in zip(izq, centro, cierra)]
        der = [c + (b - c) * q for b, c, q in zip(der, centro, cierra)]
        pesos = lambda p: {lado + "ToeBase": v.suave(doblez.y + 0.012, doblez.y - 0.012, p.y), lado + "Foot": 1 - v.suave(doblez.y + 0.012, doblez.y - 0.012, p.y)}
        # Trenzas de lado a lado y, alrededor, un cordón más gordo.
        filas = []
        for k in range((n - 1) * 3 + 1):
            t = k / 3
            i, f = min(int(t), n - 2), t - min(int(t), n - 2)
            a, b, y = (q[i] * (1 - f) + q[i + 1] * f for q in (izq, der, largo))
            z = SUELA - 0.0030 + 0.0026 * abs(math.sin(math.pi * k / 2))
            filas.append([Vector((a + (b - a) * j / 8, y, z)) for j in range(9)])
        taller.rejilla(filas, "x", pesos, False, uv=lambda i, j: (j / 8 * 2.6, i / 2 * 0.5))
        vuelta = [Vector((x, y, SUELA * 0.55)) for x, y in zip(izq, largo)] + [Vector((x, y, SUELA * 0.55)) for x, y in zip(der[::-1], largo[::-1])]
        linea, metros = v.curva([*vuelta, vuelta[0]], 90)

        def cuerda(linea, radio, metros, lados=7):
            m = len(linea)
            taller_puntos, a = [], None
            for i, p in enumerate(linea):
                t = (linea[min(i + 1, m - 1)] - linea[max(i - 1, 0)]).normalized()
                a = t.orthogonal().normalized() if a is None else (a - t * a.dot(t)).normalized()
                b = t.cross(a)
                taller_puntos.append([p + (a * math.cos(q) + b * math.sin(q)) * radio for q in (2 * math.pi * k / lados for k in range(lados))])
            taller.rejilla(taller_puntos, "x", pesos, True, uv=lambda i, j: (i / (m - 1) * metros / (radio * 9), j / lados))

        cuerda(linea, SUELA * 0.56, metros, 8)

        def sobre(u, k, radio):
            """El punto del empeine a la altura `k` de la huella (0 talón, 1 punta) y `u` de un lado (-1) a otro (1)."""
            i = min(max(k, 0), 0.999) * (n - 1)
            f, i = i % 1, int(i)
            a, b, y = (q[i] * (1 - f) + q[min(i + 1, n - 1)] * f for q in (izq, der, largo))
            q = math.pi * (1 - u) / 2
            c = Vector(((a + b) / 2, y, SUELA))
            d = Vector((math.cos(q), 0, math.sin(q)))
            medio = (b - a) / 2
            toca = piel.ray_cast(c + d * 0.16, -d, 0.158)[0]
            p = toca if toca else c + d * medio
            if abs(u) > 0.93:
                p = Vector((c.x + math.copysign(medio, u), y, SUELA + 0.001))
            return p + d * (radio * 0.8)

        def correa(tramos, radio, pasos=20):
            puntos = [sobre(u, k, radio) for u, k in tramos]
            linea, metros = v.curva(puntos, pasos)
            limpia = []
            for p in linea:  # Pegada a la piel también entre punto y punto.
                q, normal, _, _ = piel.find_nearest(p)
                hondo = radio * 0.75 - (p - q).dot(normal)
                limpia.append(p + normal * hondo if hondo > 0 or (p - q).length < 0.012 else p)
            for _ in range(2):
                limpia = [limpia[0], *((a + b * 2 + c) / 4 for a, b, c in zip(limpia, limpia[1:], limpia[2:])), limpia[-1]]
            cuerda(limpia, radio, metros, 6)

        r = 0.0032
        cruza = lambda k0, k1: [(-1 + 2 * t, k0 + (k1 - k0) * t) for t in np.linspace(0, 1, 9)]
        for k0, k1 in ((0.76, 0.76), (0.72, 0.52), (0.52, 0.72), (0.56, 0.38), (0.38, 0.56)):
            correa(cruza(k0, k1), r)
        correa([(0.12 * s * (1 - t) - 0.05 * s, 0.76 - 0.20 * t) for t in np.linspace(0, 1, 8)], r)  # El cordel que baja por el medio.
        # Y la que abraza el talón y el tobillo.
        aro = []
        for q in np.linspace(0, 2 * math.pi, 26):
            y0 = largo[0] + (largo[-1] - largo[0]) * 0.20
            c = Vector((centro[4], y0, 0.050 + 0.016 * math.cos(q)))
            d = Vector((math.sin(q), -math.cos(q), 0))
            toca = piel.ray_cast(c + d * 0.14, -d, 0.14)[0]
            aro.append((toca or c + d * 0.04) + d * r * 0.8)
        cuerda(aro, r, 0.26, 6)
        o = taller.pieza(f"sandalia-{lado}", rig, mat)
        o.data.materials[0] = mat
        piezas.append(o)
    return piezas


# --- Color ------------------------------------------------------------------


def teñir(o, color, polvo=0.0, manchas=0.16):
    """El color de la prenda, con sus manchas, lo gastado de los lomos y el polvo de abajo, sobre la sombra ya puesta."""
    capa = o.data.color_attributes["mechon"].data
    luz = np.empty(len(o.data.vertices) * 4, np.float32)
    capa.foreach_get("color", luz)
    luz = luz.reshape(-1, 4)
    if "tono" in o.data.attributes:
        t = np.empty(len(luz), np.float32)
        o.data.attributes["tono"].data.foreach_get("value", t)
        luz[:, :3] *= t[:, None]
        o.data.attributes.remove(o.data.attributes["tono"])
    luz[:, :3] = 1 - 0.72 * (1 - luz[:, :3])
    color, tierra = np.array(color), np.array((0.42, 0.31, 0.205))
    for q, w in zip(luz, o.data.vertices):
        p = w.co
        m = 1 + manchas * (ruido(p, 9, 3) + 0.7 * ruido(p, 27, 8))
        c = color * m
        k = polvo * min(max(v.suave(0.95, 0.10, p.z) * 0.75 + 0.55 * ruido(p, 14, 20), 0), 1)
        q[:3] *= c * (1 - k) + tierra * k
    capa.foreach_set("color", luz.astype(np.float32).ravel())


def sombrear(prendas, chaqueta):
    ropaje.sombrear(prendas, chaqueta)
    for o in prendas:
        if o.data.materials[0].name == "canamo" and "hilo" not in o.name and not o.name.startswith("venda"):
            capa = o.data.color_attributes["mechon"].data
            antes, luego = np.empty((2, len(capa) * 4), np.float32)
            capa.foreach_get("color", antes)
            toga.ahondar(o, 0.0050)
            if o is chaqueta:  # El hueco del codo no es una arruga: con toda la sombra salían manchas negras.
                capa.foreach_get("color", luego)
                k = np.repeat([v.suave(ropa.PUNO - 0.25, ropa.PUNO - 0.17, abs(d.vector.x)) for d in o.data.attributes["patron"].data], 4)
                capa.foreach_set("color", (luego + (np.maximum(luego, antes * 0.86) - luego) * k).astype(np.float32))


# --- Conjunto ---------------------------------------------------------------


def vestir(cuerpo, rig, postura, quien):
    """`cuerpo`, entero y en su postura. `quien` trae los colores y lo propio de cada uno."""
    codo = medidas(rig, quien.get("manga", 0.0))
    mats = materiales()
    canamo = mats["canamo"]
    puesto = telas.copia_en_postura(cuerpo, "puesto")
    perneras = pantalon(rig, puesto, canamo)
    hueco = relleno()
    en_alto = alzados(rig, postura)
    paño, final, sitio, alto = ropa.tunica(cuerpo, rig, postura, (60, 60), alarga=toga.alargar(cuerpo), agarra=toga.sujeta, obstaculos=[hueco],
                                           saca=quien.get("saca", 0.0), luego=(en_alto, (50, 45)))
    bpy.data.objects.remove(hueco, do_unlink=True)
    sitio, final, alto = ropaje.afinar(paño.data, sitio, final, alto)

    def repasar(puntos, piel):
        puntos = ropaje.redondear(paño.data, ropa.alisar(paño.data, puntos, 26, 0.6), sitio)
        puntos = ropa.alisar(paño.data, ceñir_hombros(puntos, sitio, piel), 14)
        return planchar(paño.data, puntos, sitio, 260 if "manga" in quien else 120, "manga" in quien)

    final = repasar(final, puesto)
    volver = ropaje.posar(rig, en_alto)
    subido = telas.copia_en_postura(cuerpo, "subido")
    alto = repasar(alto, subido)
    volver()
    bpy.data.objects.remove(subido, do_unlink=True)
    dibujar(paño, sitio, canamo)
    pesos = pesos_chaqueta(codo)
    reparto = ropaje.suavizar(paño.data, [pesos(*s) for s in sitio], 6)
    otro = paño.copy()
    otro.data = paño.data.copy()
    bpy.context.scene.collection.objects.link(otro)
    ropa.colocar(otro, alto, reparto)
    ropa.colocar(paño, final, reparto)
    caida_alzada(paño, otro, rig, sitio, en_alto)
    bpy.data.objects.remove(otro, do_unlink=True)

    tronco = ropaje.sin_brazos(cuerpo, "tronco")
    torso = ropaje.solo(paño, lambda f: all(sitio[w.index][2] == 0 and abs(sitio[w.index][0]) < 0.180 for w in f.verts), "torso")
    talle = ropaje.solo(paño, lambda f: all(sitio[w.index][2] < 0.25 and abs(sitio[w.index][0]) < 0.190 for w in f.verts), "talle")
    ceñido = ropa.de_objetos(talle)
    radios = ropa.contorno(ceñido, (CINTURA,), 96, 0.0)
    radio = lambda j, z: radios[int(math.floor(j)) % 96] * (1 - j % 1) + radios[(int(math.floor(j)) + 1) % 96] * (j % 1) + 0.003
    cosido = ropa.pesos_de(paño)

    prendas = {"chaqueta": [paño], "cuello": [], "forro": [], "pantalon": perneras, "faja": [], "vendas": [], "cuerda": [], "retal": [], "hilo": [], "hombrera": []}
    for o in ropa.cuello(rig, tronco, torso, radio, {"brocado": canamo, "seda": canamo}, cosido):
        if o.name.startswith("pintada"):
            bpy.data.objects.remove(o, do_unlink=True)
            continue
        blanco = "blanco" in o.name
        if not blanco:
            toga.tensar(o)
        if o.name == "cuello-filo-L":
            for w in o.data.vertices:
                w.co.y -= 0.0040 * v.suave(1.16, 1.22, w.co.z) * v.suave(1.36, 1.30, w.co.z)
        for cara in o.data.polygons:
            for b, k in zip(cara.loop_indices, cara.vertices):
                i, j = divmod(k, 9)
                o.data.uv_layers.active.data[b].uv = (j / 8 * SOLAPA / TELA, i / 71 * 0.55 / TELA)
        ropa.colocar(o, [w.co.copy() for w in o.data.vertices], ropaje.suavizar(o.data, [cosido(w.co) if not blanco else ropa.pesos_talle(w.co) for w in o.data.vertices]))
        prendas["forro" if blanco else "cuello"].append(o)
    ropa.ajustar(FILO=tuple((x + 0.012 * (x > 0.02), y, z) for x, y, z in FILO))
    prendas["forro"] += remangado(rig, paño, sitio, canamo)
    quitar_boca(paño)
    cosido = ropa.pesos_de(paño)  # Al quitar caras cambian los números.
    sitio = [d.vector.copy() for d in paño.data.attributes["patron"].data]
    meter(perneras, paño)
    prendas["cuello"].append(orilla(rig, paño, canamo, cosido))
    cuerpo_entero = ropa.de_objetos(paño)
    for k, (x, t, u, giro, medio) in enumerate(quien.get("remiendos", ())):
        i = min(range(len(sitio)), key=lambda i: (sitio[i][0] - x) ** 2 + (0.2 * (sitio[i][1] - t)) ** 2 + (0.35 * (sitio[i][2] - u)) ** 2)
        c, n = paño.data.vertices[i].co.copy(), paño.data.vertices[i].normal.copy()
        retal, hilo = remiendo(f"retal-{k}", rig, cuerpo_entero, c, n, giro, medio, canamo, cosido, None)
        prendas["retal"].append(retal)
        prendas["hilo"].append(hilo)
    ropa.abrir_escote(paño, lambda f: f.calc_center_median().z > (1.430 if f.calc_center_median().y > 0.015 else CINTURA) and f.calc_center_median().y < 0.052)
    for _ in range(3):
        toga.asentar(paño, [o for o in prendas["cuello"] if "filo" in o.name])
    if "hombrera" in quien:
        prendas["hombrera"] = hombrera(rig, ropa.de_objetos(paño, *prendas["cuello"]), *quien["hombrera"], canamo, cosido)
    partes, centro, fuera, lado = faja(rig, ceñido, canamo)
    prendas["faja"] = partes + cabos_faja(rig, centro, fuera, lado, ropa.de_objetos(paño, *prendas["cuello"]), canamo)
    prendas["vendas"] = vendas(rig, puesto, canamo)
    prendas["cuerda"] = sandalias(rig, puesto, mats["esparto"])

    todas = [o for grupo in prendas.values() for o in grupo]
    sombrear(todas, paño)
    for nombre, grupo in prendas.items():
        for o in grupo:
            teñir(o, *quien["colores"][nombre])
    seguir_caida(paño, prendas["retal"] + prendas["hilo"] + prendas["hombrera"])
    aligerar(paño, 0.55)
    for o in (tronco, puesto, torso, talle):
        bpy.data.objects.remove(o, do_unlink=True)
    ropa.guardar(todas, rig)
    for o in todas:
        o.name = "tunica-" + o.name
    return canamo


# --- Pañuelo de la cabeza ---------------------------------------------------


def panuelo(cuerpo, rig, centro, medidas_, quien, mat):
    """El pañuelo que tapa todo el pelo. Devuelve su orilla, para pintar en la piel la sombra del pelo que asoma."""
    v_suave = lambda a, b, x: np.clip((x - a) / (b - a), 0, 1) ** 2 * (3 - 2 * np.clip((x - a) / (b - a), 0, 1))
    piel = v.arbol(cuerpo)
    eje = Vector((0, 0.30, 0.95)).normalized()
    delante = (Vector((0, -1, 0)) - eje * Vector((0, -1, 0)).dot(eje)).normalized()
    lado = delante.cross(eje).normalized()
    lado = lado if lado.x > 0 else -lado
    ojo = medidas_.ojo.z
    n, m = 100, 48
    # Altura de la orilla sobre el ojo, de la frente a la nuca.
    grados = np.radians([0, 25, 50, 68, 80, 92, 108, 130, 155, 180])
    alturas = np.array(quien["orilla"])
    filas = np.zeros((m, n, 3))
    rumbo = lambda j: delante * math.cos(2 * math.pi * j / n) + lado * math.sin(2 * math.pi * j / n)
    altura = lambda j: ojo + float(np.interp(2 * math.pi * min(j, n - j) / n, grados, alturas))
    orilla_, bordes = [], []
    for j in range(n):
        d, alto = rumbo(j), altura(j)
        # El ángulo, desde el eje, en que la piel está a esa altura.
        mejor = None
        for k in range(20, 150):
            th = math.radians(k)
            q = d * math.sin(th) + eje * math.cos(th)
            toca = piel.ray_cast(centro + q * 0.25, -q, 0.24)[0]
            if toca and (mejor is None or abs(toca.z - alto) < mejor[0]):
                mejor = (abs(toca.z - alto), th)
        bordes.append(mejor[1])
    # Tras la oreja, algún rayo se cuela hasta el cuello y la tela bajaba en pico: manda lo que hacen los de al lado.
    cerca = np.stack([np.roll(bordes, k) for k in range(-3, 4)])
    bordes = np.where(np.abs(bordes - np.median(cerca, 0)) > 0.10, np.median(cerca, 0), bordes)
    bordes = (np.roll(bordes, 1) + 2 * bordes + np.roll(bordes, -1)) / 4
    for j, borde in enumerate(bordes):
        a, d, alto = 2 * math.pi * j / n, rumbo(j), altura(j)
        abs_a = min(a, 2 * math.pi - a)
        # El pelo que asoma, corto y pintado: patillas y nuca.
        baja = 0.004 + 0.016 * v.suave(math.radians(118), math.radians(150), abs_a)
        for th in np.linspace(borde, borde + 0.5, 40):
            q = d * math.sin(th) + eje * math.cos(th)
            toca = piel.ray_cast(centro + q * 0.25, -q, 0.24)[0]
            if toca and toca.z <= alto - baja:
                break
        orilla_.append(toca or centro + d * 0.08)
        for i in range(m):
            th = borde * (1 - i / (m - 1)) + 0.0008
            q = d * math.sin(th) + eje * math.cos(th)
            toca = piel.ray_cast(centro + q * 0.25, -q, 0.24)[0]
            filas[i, j] = (*(q * ((toca - centro).length if toca else 0.09)),)
    R = np.linalg.norm(filas, axis=2)
    N = filas / R[..., None]
    liso = R.copy()
    for _ in range(10):  # Tirante: salva las orejas y los huecos del cráneo.
        liso = np.maximum(R, (np.roll(liso, 1, 1) + np.roll(liso, -1, 1) + 2 * liso) / 4)
        liso[1:-1] = np.maximum(R[1:-1], (liso[:-2] + 2 * liso[1:-1] + liso[2:]) / 4)
    for _ in range(3):
        liso = (np.roll(liso, 1, 1) + 2 * liso + np.roll(liso, -1, 1)) / 4
        liso[1:-1] = (liso[:-2] + 2 * liso[1:-1] + liso[2:]) / 4
    t = np.linspace(0, 1, m)[:, None]
    liso = R + (liso - R) * (0.25 + 0.75 * np.clip(t / 0.22, 0, 1))  # La orilla, ceñida a la frente.
    ata = quien["nudo"]  # Hacia dónde se recogen los pliegues: 0, delante; pi, detrás.
    a = (np.arange(n) / n * 2 * np.pi)[None]
    lejos = (1 - np.cos(a - ata)) / 2
    # Las vueltas salen del nudo muy juntas y se abren en abanico hacia el otro lado: unas gruesas, otras finas.
    s = (t - quien["recoge"]) / (0.11 + 0.40 * lejos**0.8) + 0.16 * np.sin(a + 0.6) + 0.10 * np.sin(2 * a - 1) + 0.03 * np.sin(5 * a)
    fase = 2.1 * s + 0.35 * np.sin(2.6 * s + 1)
    vuelta = np.floor(fase)
    q = fase - vuelta
    # Cada vuelta monta sobre la de abajo: sube despacio y cae de golpe.
    pliegue = (0.15 + 0.85 * q**0.8) * v_suave(1.0, 0.80, q) * (0.70 + 0.30 * np.sin(2.3 * vuelta + 1))
    abanico = v_suave(-0.75, -0.35, s) * v_suave(1.35, 0.85, s)
    finas = 0.0011 * np.sin(np.pi * 7.3 * s + 2 * np.sin(3 * a)) * (0.5 + 0.5 * np.sin(2 * a + 1))
    arrugas = 0.0024 * np.abs(np.sin(4.5 * a + 3 * np.sin(2 * a) + 6 * t)) ** 0.8 * (1 - abanico) * v_suave(0.30, 0.55, t) * np.clip((1 - t) * 2.2, 0, 1)
    ancho = 0.0065 * np.sin(a) ** 2 * v_suave(0.02, 0.25, t) * v_suave(0.85, 0.45, t)  # Abulta por los lados.
    grueso = 0.0042 + abanico * (0.0115 * pliegue * (0.45 + 0.55 * lejos**0.5) + finas) + arrugas + ancho + 0.0030 * v_suave(0.3, 0.6, t)
    grueso *= np.clip(0.18 + t / 0.045, 0, 1)
    P = (liso + grueso)[..., None] * N
    for _ in range(1):
        P = (np.roll(P, 1, 1) + 6 * P + np.roll(P, -1, 1)) / 8
    base = np.array(centro)
    dentro = (R[0] - 0.002)[:, None] * N[0]  # El canto se mete hasta la piel.
    P = np.concatenate([dentro[None], P]) + base
    # La tapa de la coronilla: la última fila ya es casi un punto.
    cabeza = {"Head": 1}
    piezas = [tela("pelo-panuelo", rig, P, mat, cabeza, True, 0.92, 0.32)]
    # La luz del juego es tan suave que las vueltas no se verían: el fondo va más oscuro.
    hondo = 1.12 - 0.62 * abanico * (1 - np.clip(pliegue / 0.55, 0, 1)) ** 1.3
    piezas[0].data.attributes.new("tono", "FLOAT", "POINT").data.foreach_set("value", np.vstack([hondo[:1], hondo]).astype(np.float32).ravel())
    toga.hacia_fuera(piezas[0])
    arbol = v.arbol(piezas[0])
    d = delante * math.cos(ata) + lado * math.sin(ata)
    th = bordes[round(ata / (2 * math.pi) * n) % n] * (1 - quien["recoge"])
    q = d * math.sin(th) + eje * math.cos(th)
    toca, normal = arbol.ray_cast(centro + q * 0.3, -q, 0.3)[:2]
    normal = normal if normal.dot(q) > 0 else -normal
    x = Vector((0, 0, 1)).cross(normal)
    x = x.normalized() if x.length > 0.1 else lado.copy()
    x = x if x.x > 0 else -x
    y = normal.cross(x).normalized()
    y = y if y.z > 0 else -y
    piezas.append(bulto("pelo-nudo", rig, toca + normal * 0.0085, ((x * 0.9 + y * 0.4).normalized(), (y * 0.9 - x * 0.4).normalized(), normal), quien["bulto"], mat, cabeza, 2, 1.2))
    for k, (puntos, medio, mira) in enumerate(quien["cabos"]):
        eje_ = [toca + x * p[0] + y * p[1] + normal * p[2] for p in puntos]
        f = (x * mira[0] + y * mira[1] + normal * mira[2]).normalized()
        ancho = lambda t, medio=medio: float(np.interp(t, np.linspace(0, 1, len(medio)), medio))
        piezas.append(cinta(f"pelo-cabo-{k}", rig, eje_, f, ancho, mat, cabeza, 1.8, 0.0028, 0.0018, 18, 9, 1.3 * k))
    ropa.sombrear(piezas, rayos=32, alcance=0.05, tiñe=False)
    for o in piezas:
        toga.ahondar(o, 0.0030)
        teñir(o, *quien["colores"]["panuelo"])
        v.unir(o, rig)  # Al juntarlo con la ropa manda el primero: sin esto, nada seguiría a los huesos.
    return orilla_, eje
