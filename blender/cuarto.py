"""El cuarto de Yun: la caja con su puerta y sus ventanas, los muebles, las telas (se dejan caer de verdad) y su luz.
Las medidas y el sitio de cada cosa vienen de src/cuarto.ts, por blender/plano-cuarto.json (node blender/plano.mjs).

  blender -b --python blender/cuarto.py -- --salida public/modelos --calidad alta
  blender -b --python blender/cuarto.py -- --salida public/modelos --calidad normal

Son los mismos objetos en las dos: la normal, la del móvil, lleva las texturas y el mapa de luz a menos resolución y menos caras en lo redondo
y en las telas. Con `--ver ruta.png`, además, un retrato rápido desde `--ojo` hacia `--mira` (medidas del cuarto: a, alto, b).
"""
import argparse
import hashlib
import json
import math
import os
import random
import sys
import tempfile
import time

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.kdtree import KDTree

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import palacio as p  # noqa: E402

with open(os.path.join(AQUI, "plano-cuarto.json"), encoding="utf-8") as _f:
    PLANO = json.load(_f)
SUELO, TECHO = PLANO["y0"], PLANO["y1"]
ALTO = TECHO - SUELO
OX, OZ = PLANO["puerta"]["x"], PLANO["puerta"]["z"]
A0, A1, FONDO = PLANO["x0"] - OX, PLANO["x1"] - OX, OZ - PLANO["z0"]
FUERA = -0.25  # Cara de la fachada.
TELAS = os.path.join(tempfile.gettempdir(), "cuarto-telas")
FINO = 1.0  # Con cuántas caras se redondea: 1, la alta.

# Las que solo hay aquí: metros que cubre su dibujo (ancho, alto) y rugosidad.
PROPIAS = {
    "c-seda": ("cuarto-seda", (0.46, 0.40), 0.5), "c-jin": ("cuarto-jin", (0.52, 0.20), 0.6), "c-marfil": ("cuarto-marfil", (0.46, 0.40), 0.6),
    "c-carmin": ("yun-rojo", (0.55, 0.55), 0.55), "c-mural": ("cuarto-mural", (1, 1), 0.92), "c-biombo": ("cuarto-biombo", (1, 1), 0.3),
    "c-bandas": ("cuarto-bandas", (1, 1), 0.35),
}
LISAS = {"c-jade": ((0.42, 0.60, 0.47), 0.28, 0), "c-espejo": ((0.62, 0.50, 0.30), 0.12, 1), "c-ceniza": ((0.09, 0.08, 0.075), 0.95, 0), "c-cuerda": ((0.20, 0.145, 0.085), 0.7, 0)}
DRAGONES, NUBES, ROMBOS, ESES, ESCALONES, PEINE = range(6)

tramo = lambda a, b: (min(a, b), max(a, b))


class Taller(p.Obra):
    """Una obra en medidas del cuarto: x, hacia el este desde el eje de la puerta; y, desde su suelo; z, hacia el sur, así que el fondo es negativo."""

    def __init__(self, nombre):
        super().__init__(nombre)
        self.pila = [Matrix.Translation((OX, SUELO, OZ))]
        self.cartas = []  # Para el mapa de luz: el sitio, en su patrón, de cada cuadro de tela.

    def en(self, x=0, y=0, z=0, giro=0, inclina=0):
        """Lo que se haga dentro del `with` va en ese sitio, girado sobre su pie."""
        return _Sitio(self, Matrix.Translation((x, y, z)) @ Matrix.Rotation(giro, 4, "Y") @ Matrix.Rotation(inclina, 4, "X"))

    def cara(self, material, puntos, uvs, lisa=False, carta=None):
        self.cartas.append(carta)
        m = self.pila[-1]
        super().cara(material, [tuple(m @ Vector(q)) for q in puntos], uvs, lisa)

    def antes_de_unir(self, malla):
        if not any(self.cartas):
            return
        malla.uv_layers.new(name="Luz").data.foreach_set("uv", [c for cara, uvs in zip(self.cartas, self.uvs) for uv in cara or [(0, 0)] * len(uvs) for c in uv])
        malla.attributes.new("tela", "INT", "FACE").data.foreach_set("value", [int(c is not None) for c in self.cartas])
        malla.uv_layers.active_index = 0

    def torno(self, material, centro, perfil, lados=24, desde=0.0, chafa=1.0):
        super().torno(material, centro, perfil, max(6, round(lados * FINO)), desde, chafa)


class _Sitio:
    def __init__(self, obra, m):
        self.obra, self.m = obra, m

    def __enter__(self):
        self.obra.pila.append(self.obra.pila[-1] @ self.m)

    def __exit__(self, *_):
        self.obra.pila.pop()


def materiales():
    mats = p.crear_materiales()
    for nombre, (archivo, _, rugoso) in PROPIAS.items():
        color = os.path.join(AQUI, "texturas", archivo + ("-color" if archivo.startswith(("cuarto", "despacho")) else "") + ".webp")
        relieve = os.path.join(AQUI, "texturas", (archivo if archivo.startswith(("cuarto", "despacho")) else "canamo") + "-normal.webp")
        if not os.path.exists(relieve):
            relieve = os.path.join(AQUI, "texturas", "seda-normal.jpg")
        mat = bpy.data.materials.new(nombre)
        mat.use_nodes = True
        n, e = mat.node_tree.nodes, mat.node_tree.links
        b = n["Principled BSDF"]
        t, r, m = n.new("ShaderNodeTexImage"), n.new("ShaderNodeTexImage"), n.new("ShaderNodeNormalMap")
        t.image = bpy.data.images.load(color, check_existing=True)
        r.image = bpy.data.images.load(relieve, check_existing=True)
        r.image.colorspace_settings.name = "Non-Color"
        e.new(t.outputs["Color"], b.inputs["Base Color"])
        e.new(r.outputs["Color"], m.inputs["Color"])
        e.new(m.outputs["Normal"], b.inputs["Normal"])
        b.inputs["Roughness"].default_value, b.inputs["Metallic"].default_value = rugoso, 0
        mats[nombre] = mat
    for nombre, (color, rugoso, metal) in LISAS.items():
        mat = bpy.data.materials.new(nombre)
        mat.use_nodes = True
        b = mat.node_tree.nodes["Principled BSDF"]
        b.inputs["Base Color"].default_value = (*color, 1)
        b.inputs["Roughness"].default_value, b.inputs["Metallic"].default_value = rugoso, metal
        mats[nombre] = mat
    p.TEXTURAS.update({n: (medida[0], r) for n, (_, medida, r) in PROPIAS.items()})
    return mats


# --- Piezas sueltas ---------------------------------------------------------------


def canto(obra, material, x, y, z, r=0.006):
    """Caja con los cantos redondeados: la laca brilla justo ahí."""
    if FINO < 0.7 and r < 0.008:
        return obra.caja(material, x, y, z)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1)
    for w in bm.verts:
        w.co = Vector([(e[0] + e[1]) / 2 + c * (e[1] - e[0]) for c, e in zip(w.co, (x, y, z))])
    r = min(r, *((e[1] - e[0]) * 0.45 for e in (x, y, z)))
    bmesh.ops.bevel(bm, geom=bm.edges[:], offset=r, segments=2 if FINO > 0.7 else 1, profile=0.5, affect="EDGES")
    paso = p.TEXTURAS.get(material, (1, 1))[0]
    lados = [e[1] - e[0] for e in (x, y, z)]
    largo = lados.index(max(lados))
    bm.normal_update()
    grande = sorted((f.calc_area() for f in bm.faces), reverse=True)[5]
    for f in bm.faces:
        n = max(range(3), key=lambda k: abs(f.normal[k]))
        u, w = [k for k in range(3) if k != n]
        if largo == u:
            u, w = w, u  # La veta sigue el lado largo.
        obra.cara(material, [tuple(q.co) for q in f.verts], [(q.co[u] / paso, q.co[w] / paso) for q in f.verts], f.calc_area() < grande * 0.999)
    bm.free()


def cuadro(obra, material, centro, ancho, alto, mira, uv=(0, 0, 1, 1), sube=(0, 1, 0)):
    """Rectángulo que mira hacia `mira`; `uv`, qué trozo del dibujo lleva, de izquierda a derecha para quien lo ve de frente."""
    c, n, arriba = Vector(centro), Vector(mira).normalized(), Vector(sube).normalized()
    der = arriba.cross(n).normalized()
    pts = [c + der * s * ancho / 2 + arriba * t * alto / 2 for s, t in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    u0, v0, u1, v1 = uv
    obra.cara(material, [tuple(q) for q in pts], [(u0, v0), (u1, v0), (u1, v1), (u0, v1)])


def franja(obra, cual, centro, largo, alto, mira, sube=(0, 1, 0), corre=0.0):
    """Una de las seis cenefas de laca; el dibujo se repite a lo largo."""
    v1 = 1 - cual / 6 - 0.004
    cuadro(obra, "c-bandas", centro, largo, alto, mira, (corre, v1 - 1 / 6 + 0.008, corre + largo / (alto * 11.5), v1), sube)


def curva(puntos, n):
    """Pasa suave por los puntos (Catmull-Rom)."""
    q = [Vector(a) for a in puntos]
    q = [2 * q[0] - q[1], *q, 2 * q[-1] - q[-2]]
    sale = []
    for i in range(1, len(q) - 2):
        for k in range(n):
            t = k / n
            a, b, c, d = q[i - 1 : i + 3]
            sale.append(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t**3))
    return [*sale, q[-2]]


def tubo(obra, material, puntos, radio, lados=10, n=6, tapas=True, estira=1.0):
    """Caño que sigue una curva. `radio`, un número o uno por punto dado."""
    n = max(2, round(n * FINO))
    lados = max(5, round(lados * FINO))
    c = curva(puntos, n)
    radios = [radio] * len(c) if isinstance(radio, (int, float)) else np.interp(np.linspace(0, len(puntos) - 1, len(c)), range(len(puntos)), radio)
    d = (c[1] - c[0]).normalized()
    lado = d.orthogonal().normalized()
    aros, largo = [], 0.0
    paso = p.TEXTURAS.get(material, (1, 1))[0]
    for i, q in enumerate(c):
        d = (c[min(i + 1, len(c) - 1)] - c[max(i - 1, 0)]).normalized()
        lado = (lado - d * lado.dot(d)).normalized()
        otro = d.cross(lado)
        largo += (q - c[i - 1]).length if i else 0
        aros.append(([q + (lado * math.cos(g) + otro * math.sin(g) * estira) * radios[i] for g in (2 * math.pi * k / lados for k in range(lados))], largo / paso))
    for (a, la), (b, lb) in zip(aros, aros[1:]):
        for k in range(lados):
            j = (k + 1) % lados
            obra.cara(material, [tuple(a[k]), tuple(a[j]), tuple(b[j]), tuple(b[k])], [(k / lados * 0.2, la), ((k + 1) / lados * 0.2, la), ((k + 1) / lados * 0.2, lb), (k / lados * 0.2, lb)], True)
    if tapas:
        for aro, orden in ((aros[0][0], -1), (aros[-1][0], 1)):
            obra.cara(material, [tuple(q) for q in aro[::orden]], [(0, 0)] * lados)


def malla(obra, material, puntos, caras, uvs=None, lisa=True):
    for c in caras:
        obra.cara(material, [tuple(puntos[i]) for i in c], [tuple(uvs[i]) for i in c] if uvs is not None else [(puntos[i][0] * 3, puntos[i][1] * 3) for i in c], lisa)


def bulto(partes, fino=0.006):
    """Figura modelada fundiendo bolas: (centro, medidas, giro en el plano de perfil). Devuelve puntos y caras; mira hacia +x."""
    datos = bpy.data.metaballs.new("bulto")
    datos.resolution = fino / (FINO**0.5)
    datos.threshold = 0.6
    for (x, y, z), (a, b, c), giro in partes:
        e = datos.elements.new(type="ELLIPSOID")
        # Una bola suelta de este tipo sale a 0,76 de su medida, más o menos.
        e.radius, e.stiffness = 2.0, 2.0
        e.co = (x, -z, y)
        e.size_x, e.size_y, e.size_z = (q * 1.0 for q in (a, c, b))
        e.rotation = Matrix.Rotation(-giro, 3, "Y").to_quaternion()
        e.radius = 1.32
    o = bpy.data.objects.new("bulto", datos)
    bpy.context.scene.collection.objects.link(o)
    bpy.context.view_layer.update()
    m = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    pts = [(w.co.x, w.co.z, -w.co.y) for w in m.vertices]
    caras = [tuple(f.vertices) for f in m.polygons]
    bpy.data.objects.remove(o)
    bpy.data.meshes.remove(m)
    return pts, caras


# --- Telas --------------------------------------------------------------------------


def rejilla(nc, nf):
    return [(f * nc + c, f * nc + c + 1, (f + 1) * nc + c + 1, (f + 1) * nc + c) for f in range(nf - 1) for c in range(nc - 1)]


def caer(puntos, caras, sujetos, choques, fotogramas, destino=None, tarda=40, masa=0.22, dobla=0.9, choca=True):
    """Deja caer un paño. `sujetos`: puntos que no se sueltan; con `destino`, los lleva hasta allí en `tarda` fotogramas."""
    # Tarda, y las dos calidades llevan las mismas telas: lo ya caído se guarda y solo se repite si algo cambia.
    todo = [np.round(np.asarray(q, float), 4).tobytes() for q in (puntos, sujetos, puntos if destino is None else destino, *(c[0] for c in choques))]
    clave = hashlib.sha1(b"".join(todo) + repr((fotogramas, tarda, masa, dobla, choca, len(caras))).encode()).hexdigest()[:16]
    guardada = os.path.join(TELAS, clave + ".npy")
    if os.path.exists(guardada):
        return np.load(guardada)
    empieza = time.time()
    a_blender = lambda q: (q[0], -q[2], q[1])
    escena = bpy.context.scene
    m = bpy.data.meshes.new("tela")
    m.from_pydata([a_blender(q) for q in puntos], [], caras)
    o = bpy.data.objects.new("tela", m)
    escena.collection.objects.link(o)
    g = o.vertex_groups.new(name="sujeta")
    g.add([int(i) for i in sujetos], 1.0, "REPLACE")
    if destino is not None:
        o.shape_key_add(name="base")
        k = o.shape_key_add(name="lleva")
        k.data.foreach_set("co", np.array([a_blender(q) for q in destino], np.float32).ravel())
        k.value = 0
        k.keyframe_insert("value", frame=1)
        k.value = 1
        k.keyframe_insert("value", frame=tarda)
    obst = []
    for q, c in choques:
        w = bpy.data.meshes.new("choque")
        w.from_pydata([a_blender(v) for v in q], [], c)
        w.validate()
        b = bpy.data.objects.new("choque", w)
        escena.collection.objects.link(b)
        b.modifiers.new("choca", "COLLISION")
        b.collision.thickness_outer, b.collision.cloth_friction = 0.006, 12
        obst.append(b)
    mod = o.modifiers.new("tela", "CLOTH")
    s = mod.settings
    s.quality, s.mass, s.air_damping = 8, masa, 1.5
    s.tension_stiffness = s.compression_stiffness = 22
    s.shear_stiffness, s.bending_stiffness = 6, dobla
    s.tension_damping = s.compression_damping = 12
    s.vertex_group_mass, s.pin_stiffness = "sujeta", 30
    c = mod.collision_settings
    c.collision_quality, c.distance_min = 3, 0.006
    c.use_self_collision, c.self_distance_min = choca, 0.005
    mod.point_cache.frame_start, mod.point_cache.frame_end = 1, fotogramas
    for f in range(1, fotogramas + 1):
        escena.frame_set(f)
    ev = o.evaluated_get(bpy.context.evaluated_depsgraph_get())
    q = np.empty(len(m.vertices) * 3, np.float32)
    ev.data.vertices.foreach_get("co", q)
    q = q.reshape(-1, 3)
    for b in (o, *obst):
        bpy.data.objects.remove(b)
    escena.frame_set(1)
    q = np.stack([q[:, 0], q[:, 2], -q[:, 1]], 1)
    os.makedirs(TELAS, exist_ok=True)
    np.save(guardada, q)
    print("TELA", clave, len(q), "puntos", round(time.time() - empieza), "s")
    return q


def bloque(x, y, z):
    """Una caja, para que la tela choque con ella."""
    v = [(a, b, c) for a in x for b in y for c in z]
    return v, [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]


def normales(q, caras):
    q, c = np.asarray(q, float), np.array(caras)
    n = np.cross(q[c[:, 2]] - q[c[:, 0]], q[c[:, 3]] - q[c[:, 1]])
    s = np.zeros_like(q)
    for k in range(4):
        np.add.at(s, c[:, k], n)
    return s / np.maximum(np.linalg.norm(s, axis=1, keepdims=True), 1e-9)


def encima(q, suelo, caras, hueco):
    """Saca de la tela de abajo lo que se haya metido en ella."""
    q, suelo = np.array(q, float), np.asarray(suelo, float)
    n = normales(suelo, caras)
    n *= np.sign(n[len(n) // 2][1])  # Hacia arriba, venga como venga la rejilla.
    arbol_ = KDTree(len(suelo))
    for k, w in enumerate(suelo):
        arbol_.insert(w, k)
    arbol_.balance()
    for k, w in enumerate(q):
        _, i, lejos = arbol_.find(w)
        falta = hueco - (w - suelo[i]) @ n[i]
        if lejos < 0.12 and falta > 0:
            q[k] = w + n[i] * falta
    return q


def ralear(nc, nf, de=1):
    """En el móvil, un hilo de cada dos: qué filas y columnas de la rejilla se quedan."""
    cada = de if FINO > 0.7 else de * 2
    corta = lambda n: sorted({*range(0, n, cada), n - 1})
    return corta(nc), corta(nf)


FINA = 0.0008  # El grueso de una seda.


def coser(obra, q, nc, nf, uv, material, reves=None, grueso=0.004):
    """Pone un paño ya caído, con sus dos caras: cada una solo se ve por su lado. `material(c, f)` dice de qué tela es cada cuadro."""
    q = np.asarray(q, float)
    n = normales(q, rejilla(nc, nf))
    if n[:, 1].mean() < -0.3:  # Tendida, el derecho va hacia arriba.
        q = q.reshape(nf, nc, 3)[:, ::-1].reshape(-1, 3)
        uv = [uv[f * nc + nc - 1 - c] for f in range(nf) for c in range(nc)]
        n, suyo = normales(q, rejilla(nc, nf)), material
        material = lambda u, v: suyo(1 - u, v)
    una = grueso == FINA and FINO < 1  # En la normal, una sola hoja, que mira hacia fuera.
    if una and n[:, 2].mean() < -0.1:
        q = q.reshape(nf, nc, 3)[:, ::-1].reshape(-1, 3)
        uv = [uv[f * nc + nc - 1 - c] for f in range(nf) for c in range(nc)]
        n, otro = normales(q, rejilla(nc, nf)), material
        material = lambda u, v: otro(1 - u, v)
    cs, fs = ralear(nc, nf)
    i = lambda c, f: f * nc + c
    for lado in (1,) if una else (1, -1):
        w = q + n * grueso / 2 * lado
        for f0, f1 in zip(fs, fs[1:]):
            for c0, c1 in zip(cs, cs[1:]):
                ind = [i(c0, f0), i(c1, f0), i(c1, f1), i(c0, f1)]
                mat = material(c0 / (nc - 1), f0 / (nf - 1))
                if mat is None:
                    continue  # Ahí no hay paño.
                mat = mat if lado > 0 or reves is None else reves
                medida = PROPIAS[mat][1] if mat in PROPIAS else (p.TEXTURAS[mat][0],) * 2
                ind = ind if lado > 0 else ind[::-1]
                obra.cara(mat, [tuple(w[k]) for k in ind], [(uv[k][0] / medida[0], uv[k][1] / medida[1]) for k in ind], True, [uv[k] for k in ind])


def tira(obra, q, nc, nf, camino, ancho, material, sale):
    """Una banda cosida encima de un paño ya caído: sigue sus pliegues. `camino`, en partes del paño, de 0 a 1."""
    q = np.asarray(q, float).reshape(nf, nc, 3)
    n = normales(q.reshape(-1, 3), rejilla(nc, nf)).reshape(nf, nc, 3)
    n *= np.sign(n[..., 2].mean())  # Por fuera, que aquí es hacia z.
    def en(m, u, v):
        x, y = min(max(u, 0), 1) * (nc - 1.001), min(max(v, 0), 1) * (nf - 1.001)
        i, j = int(x), int(y)
        a, b = x - i, y - j
        return (m[j, i] * (1 - a) + m[j, i + 1] * a) * (1 - b) + (m[j + 1, i] * (1 - a) + m[j + 1, i + 1] * a) * b
    c = curva([(u, v, 0) for u, v in camino], round(14 * FINO))
    # El paño no mide lo mismo a lo ancho que a lo alto: el través se saca en metros.
    ax, ay = (np.linalg.norm(q[0, -1] - q[0, 0]), np.linalg.norm(q[-1, nc // 2] - q[0, nc // 2]))
    filas, largo = [], 0.0
    for k, w in enumerate(c):
        d = c[min(k + 1, len(c) - 1)] - c[max(k - 1, 0)]
        d = Vector((d.x * ax, d.y * ay)).normalized()
        largo += math.hypot((w.x - c[k - 1].x) * ax, (w.y - c[k - 1].y) * ay) if k else 0
        fila = []
        for t in (-0.5, -0.25, 0, 0.25, 0.5):
            u, v = w.x + d.y * t * ancho / ax, w.y - d.x * t * ancho / ay
            m = en(n, u, v)
            fila.append((en(q, u, v) + m / max(np.linalg.norm(m), 1e-6) * (sale * (1 - (2 * abs(t)) ** 4 * 0.4)), t * ancho, largo))
        filas.append(fila)
    medida = PROPIAS[material][1]
    for a, b in zip(filas, filas[1:]):
        for k in range(4):
            trozo = [a[k], a[k + 1], b[k + 1], b[k]]
            pts = [tuple(z[0]) for z in trozo]
            uv = [(z[1] / medida[0], z[2] / medida[1]) for z in trozo]
            nn = np.cross(np.subtract(pts[1], pts[0]), np.subtract(pts[3], pts[0]))
            if nn @ en(n, 0.5, 0.3) < 0:
                pts, uv = pts[::-1], uv[::-1]
            obra.cara(material, pts, uv, True)


def cortina(largo, alto, lazo, semilla, pliegues=9, vuelo=1.9):
    """Un paño que cuelga de una vara a lo largo de +x y se recoge en un cordón junto al poste, en x = 0. Mira hacia +z. Devuelve lo que pide `coser`."""
    nc, nf = 79, 91
    r = random.Random(semilla)
    fases = [r.uniform(-0.5, 0.5) for _ in range(4)]
    base, meta, uv = [], [], []
    sujetos = []
    cae = alto - lazo
    for f in range(nf):
        t = f / (nf - 1)
        for c in range(nc):
            u = c / (nc - 1)
            honda = 0.034 * math.sin(u * pliegues * 2 * math.pi + fases[0] + 0.6 * math.sin(3 * u + fases[1]))
            hasta = math.hypot(u * largo, cae) * 1.035  # Lo que hay de tela hasta el cordón.
            total = hasta + lazo + 0.05 + 0.10 * u
            baja = t * total
            base.append((0.03 + u * largo, alto - baja, honda))
            uv.append((u * largo * vuelo, -baja))
            nudo = nf - 1 if total <= 0 else hasta / total
            cerca = abs(t - nudo) * total
            g = u * 2 * math.pi * 2.5 + fases[2]
            if f == 0:
                sujetos.append(len(base) - 1)
                meta.append(base[-1])
            elif cerca < 0.022:
                sujetos.append(len(base) - 1)
                # En el nudo, los pliegues quedan apretados alrededor del poste, por fuera.
                meta.append((0.055 + 0.06 * u + 0.012 * math.cos(g), lazo - (t - nudo) * total, 0.052 + 0.026 * math.sin(g)))
            else:
                meta.append(base[-1])
    # La tela es más ancha que el hueco: el largo de más está en los pliegues.
    q = caer(base, rejilla(nc, nf), sujetos, [bloque((-2, 3), (-0.06, 0.0), (-1.5, 1.5)), bloque((-0.03, 0.03), (0, alto), (-0.03, 0.03))], 105, meta, 48)
    return q, nc, nf, uv


# --- La caja ------------------------------------------------------------------------


def paredes(obra, metal):
    e = 0.012
    # Encalado: fondo y lados. La cara de dentro.
    obra.caja("revoque", (A0, A1), (0, ALTO), (-FONDO - 0.05, -FONDO), sin=("x-", "x+", "y-", "y+", "z-"))
    obra.caja("revoque", (A0 - 0.05, A0), (0, ALTO), (-FONDO, 0), sin=("x-", "y-", "y+", "z-", "z+"))
    obra.caja("revoque", (A1, A1 + 0.05), (0, ALTO), (-FONDO, 0), sin=("x+", "y-", "y+", "z-", "z+"))
    zoc, bajo, friso = 0.30, (0.74, 0.90), (ALTO - 0.62, ALTO - 0.30)
    hueco = (bajo[1] + 0.02, friso[0] - 0.02)
    hm = hueco[1] - hueco[0]
    # Cada pared: por dónde corre, dónde está su cara, hacia dónde mira y sus postes.
    m = FONDO / 2
    lados = [
        ("x", -FONDO, (0, 0, 1), [A0, -1.45, 1.45, A1]),
        ("z", A0, (1, 0, 0), [-FONDO, -m, 0]),
        ("z", A1, (-1, 0, 0), [-FONDO, -m, 0]),
    ]
    for eje, cara, mira, postes in lados:
        s = mira[2] if eje == "x" else mira[0]
        def punto(largo, alto, sale):
            return (largo, alto, cara + s * sale) if eje == "x" else (cara + s * sale, alto, largo)
        def pieza(mat, l, y, sale, r=0.006):
            g = tramo(cara, cara + s * sale)
            canto(obra, mat, *((l, y, g) if eje == "x" else (g, y, l)), r)
        fin = (postes[0], postes[-1])
        medio, largo = sum(fin) / 2, fin[1] - fin[0]
        pieza("negro", fin, (0, zoc), 0.035, 0.008)
        franja(obra, ESES, punto(medio, zoc - 0.05, 0.0365), largo, 0.075, mira)
        pieza("laca", fin, bajo, 0.05, 0.008)
        franja(obra, ROMBOS, punto(medio, sum(bajo) / 2, 0.0515), largo, 0.105, mira)
        pieza("negro", fin, friso, 0.07, 0.008)
        franja(obra, DRAGONES, punto(medio, sum(friso) / 2, 0.0715), largo, 0.25, mira)
        pieza("laca", fin, (friso[1], ALTO), 0.10, 0.01)
        for q in postes:
            borde = 0.0 if q in fin else 0.10
            l = (q - 0.10, q + 0.10) if borde else tramo(q, q + (0.13 if q == fin[0] else -0.13))
            pieza("laca", l, (0, ALTO), 0.085, 0.012)
            c = sum(l) / 2
            for y in ((bajo[0] - 0.02, bajo[1] + 0.02), (friso[0] - 0.03, friso[1] + 0.03)):
                g = tramo(cara, cara + s * 0.092)
                eje_l = (c - (l[1] - l[0]) / 2 - 0.008, c + (l[1] - l[0]) / 2 + 0.008)
                caja_metal = (eje_l, y, g) if eje == "x" else (g, y, eje_l)
                canto(metal, "herraje", *caja_metal, 0.006)
        for a, b in zip(postes, postes[1:]):
            q0, q1 = a + (0.10 if a != fin[0] else 0.13), b - (0.10 if b != fin[1] else 0.13)
            w = q1 - q0
            trozo = min(1.0, w / (hm * 1.5))
            corre = 0 if a < medio else 1 - trozo
            if eje == "z":
                corre = 0
            v0 = 0.0
            derecha = q0 if (eje == "x") else q0
            uv = (corre, v0, corre + trozo, 1)
            if s < 0 and eje == "z":
                uv = (uv[2], uv[1], uv[0], uv[3])
            cuadro(obra, "c-mural", punto((q0 + q1) / 2, sum(hueco) / 2, 0.003), w, hm, mira, uv)
    return bajo, friso


def suelo_y_techo(obra, metal):
    # Tablas lacadas, casi negras, muy pulidas.
    ancho = 0.31
    n = round((A1 - A0) / ancho)
    for k in range(n):
        x = (A0 + (A1 - A0) * k / n + 0.0015, A0 + (A1 - A0) * (k + 1) / n - 0.0015)
        obra.caja("c-tabla", x, (-0.02, 0), (-FONDO, 0), sin=("x-", "x+", "y-", "z-", "z+"))
    obra.caja("negro", (A0, A1), (-0.03, -0.004), (-FONDO, 0), sin=("x-", "x+", "y-", "z-", "z+"))
    # Umbral.
    canto(obra, "laca", (-0.92, 0.92), (-0.02, 0.05), (0.0, -FUERA + 0.02), 0.012)
    # Techo de tablas, viguetas y vigas pintadas.
    obra.caja("madera", (A0, A1), (ALTO - 0.02, ALTO), (-FONDO, 0), sin=("x-", "x+", "y+", "z-", "z+"))
    for z in p.reparte(-FONDO + 0.12, -0.12, 0.36):
        canto(obra, "laca", (A0, A1), (ALTO - 0.10, ALTO - 0.015), (z - 0.035, z + 0.035), 0.008)
    baja = ALTO - 0.36
    for x in (-1.45, 1.45):
        canto(obra, "negro", (x - 0.11, x + 0.11), (baja, ALTO - 0.09), (-FONDO, 0), 0.012)
        for s in (-1, 1):
            franja(obra, NUBES, (x + s * 0.1115, (baja + ALTO - 0.09) / 2, -FONDO / 2), FONDO, 0.19, (s, 0, 0))
        franja(obra, ESCALONES, (x, baja - 0.0015, -FONDO / 2), FONDO, 0.17, (0, -1, 0), (1, 0, 0))
        for z in (-0.16, -FONDO / 2, -FONDO + 0.16):
            canto(metal, "herraje", (x - 0.122, x + 0.122), (baja - 0.012, ALTO - 0.08), (z - 0.10, z + 0.10), 0.01)
            for s in (-1, 1):
                for k in range(3):  # Los dientes de los forros de viga de Yongcheng.
                    y0 = baja + (ALTO - 0.09 - baja) * k / 3
                    y1 = baja + (ALTO - 0.09 - baja) * (k + 1) / 3
                    for l in (-1, 1):
                        pts = [(x + l * 0.1155, y0, z + s * 0.10), (x + l * 0.1155, y1, z + s * 0.10), (x + l * 0.1155, (y0 + y1) / 2, z + s * 0.17)]
                        n_ = (Vector(pts[1]) - Vector(pts[0])).cross(Vector(pts[2]) - Vector(pts[0]))
                        metal.cara("herraje", pts if n_.x * l > 0 else pts[::-1], [(0, 0), (0, 0.2), (0.2, 0.1)])


def rejas(obra, x, y, z, cada=0.128):
    """Celosía de cuadros, como las de las casas de bronce de la época: marco, travesaños recios y, entre ellos, otros finos."""
    m = (z[0] + z[1]) / 2
    for a in x:
        s = 1 if a == x[0] else -1
        canto(obra, "laca", tramo(a, a + s * 0.055), y, z, 0.006)
    for h in y:
        s = 1 if h == y[0] else -1
        canto(obra, "laca", (x[0] + 0.05, x[1] - 0.05), tramo(h, h + s * 0.055), z, 0.006)
    ancho, alto = x[1] - x[0] - 0.11, y[1] - y[0] - 0.11
    for largo, eje in ((ancho, 0), (alto, 1)):
        n = max(2, round(largo / cada))
        for k in range(1, n):
            c = (x, y)[eje][0] + 0.055 + largo * k / n
            g, f = (0.013, 0.017) if k % 2 == 0 else (0.0075, 0.012)
            trozo = ((c - g, c + g), (y[0] + 0.05, y[1] - 0.05)) if eje == 0 else ((x[0] + 0.05, x[1] - 0.05), (c - g, c + g))
            f += 0.001 * eje
            obra.caja("laca", *trozo, (m - f, m + f), sin=("y-", "y+") if eje == 0 else ("x-", "x+"))


def fachada(obra, madera, metal):
    """La pared del sur, con su puerta y sus ventanas; por fuera sigue los postes y el friso de la del palacio."""
    fuera, dentro = -FUERA, 0.0
    arriba = 4.5 - SUELO
    vanos = sorted(PLANO["vanos"], key=lambda v: v["centro"])
    cortes = [A0 - 0.075, *(q for v in vanos for q in (v["centro"] - v["medio"], v["centro"] + v["medio"])), A1 + 0.075]
    for a, b in zip(cortes[::2], cortes[1::2]):
        obra.caja("revoque", (a, b), (0, arriba), (dentro, fuera + 0.05), sin=("y-", "y+"))
    for v in vanos:
        x = (v["centro"] - v["medio"], v["centro"] + v["medio"])
        for y in ((0, v["y0"]), (v["y1"], arriba)):
            if y[1] - y[0] > 0.01:
                obra.caja("revoque", x, y, (dentro, fuera + 0.05), sin=("x-", "x+", *(("y+",) if y[1] == arriba else ("y-",))))
        # Marco recio.
        for s in (0, 1):
            canto(obra, "laca", (x[s] - 0.07, x[s] + 0.07), (max(0, v["y0"] - 0.07), v["y1"] + 0.07), (dentro - 0.03, fuera + 0.16), 0.01)
        for y in {v["y0"], v["y1"]} - {0}:
            canto(obra, "laca", (x[0] - 0.12, x[1] + 0.12), (y - 0.07, y + 0.07), (dentro - 0.035, fuera + 0.165), 0.01)
            franja(obra, ROMBOS, (v["centro"], y, dentro - 0.0365), x[1] - x[0], 0.08, (0, 0, -1))
        if v["que"] == "ventana":
            m = v["centro"]
            canto(madera, "laca", (m - 0.04, m + 0.04), (v["y0"] + 0.05, v["y1"] - 0.05), (0.10, 0.17), 0.006)
            for a, b in ((x[0] + 0.06, m - 0.03), (m + 0.03, x[1] - 0.06)):
                rejas(madera, (a, b), (v["y0"] + 0.06, v["y1"] - 0.06), (0.11, 0.16))
    # Por dentro: zócalo, banda y friso, como las otras tres paredes.
    friso = (ALTO - 0.62, ALTO - 0.30)
    canto(obra, "negro", (A0, A1), friso, (-0.07, 0), 0.008)
    franja(obra, DRAGONES, ((A0 + A1) / 2, sum(friso) / 2, -0.0715), A1 - A0, 0.25, (0, 0, -1))
    canto(obra, "laca", (A0, A1), (friso[1], ALTO), (-0.10, 0), 0.01)
    for a, b in zip(cortes[::2], cortes[1::2]):
        canto(obra, "negro", (max(a, A0) + 0.0, min(b, A1)), (0, 0.30), (-0.035, 0), 0.008)
    # Por fuera: zócalo, postes y friso.
    for a, b in ((A0 - 0.075, vanos[1]["centro"] - 0.92), (vanos[1]["centro"] + 0.92, A1 + 0.075)):
        obra.caja("madera", (a, b), (0, 0.22), (fuera, fuera + 0.09), sin=("y-", "z-"))
    for c in (-1.2, 1.2):
        obra.caja("laca", (c - 0.09, c + 0.09), (0, arriba), (fuera, fuera + 0.13), sin=("y-", "y+", "z-"))
    y = (arriba - 0.48, arriba - 0.18)
    madera.caja("madera", (A0 - 0.075, A1 + 0.075), y, (fuera, fuera + 0.15), sin=("z-",))
    p.cinta(madera, "x", (A0 - 0.075, A1 + 0.075), y, fuera + 0.154, 1)
    # Las dos hojas, abiertas hacia dentro: tablero pintado abajo y celosía arriba.
    for s in (-1, 1):
        with obra.en(s * 0.855, 0, 0.0, s * math.radians(-93)), madera.en(s * 0.855, 0, 0.0, s * math.radians(-93)), metal.en(s * 0.855, 0, 0.0, s * math.radians(-93)):
            x = tramo(0, -s * 0.80)
            canto(obra, "laca", x, (0.06, 0.98), (-0.022, 0.022), 0.006)
            for g in (-1, 1):
                cuadro(obra, "c-biombo", (sum(x) / 2, 0.50, g * 0.0235), 0.66, 0.70, (0, 0, g), (0.03, 0.03, 0.5, 0.97))
            rejas(madera, x, (0.97, 2.46), (-0.022, 0.022))
            # Llamador: cabeza de fiera con su anilla.
            for g in (-1, 1):
                metal.torno("bronce", (-s * 0.70, 1.02 - 0.0, g * 0.024), [(0.0, -0.03), (0.030, 0.0), (0.0, 0.03)], 14, chafa=0.45)
                p.aro(metal, "bronce", (-s * 0.70, 0.985, g * 0.034), 0.035, 0.0055, "z", 20, 8)


# --- Los muebles -----------------------------------------------------------------------


def sitio(que):
    m = next(q for q in PLANO["muebles"] if q["que"] == que)
    return tramo(m["x0"] - OX, m["x1"] - OX), tramo(m["z0"] - OZ, m["z1"] - OZ)


def centro(que):
    x, z = sitio(que)
    return sum(x) / 2, sum(z) / 2


def cama(obra, metal, telas):
    """Baja, de laca negra pintada, con baranda calada en tres lados. Encima, el dosel de varas con uniones de bronce."""
    x, z = sitio("cama")
    for a in (x[0] + 0.10, sum(x) / 2, x[1] - 0.10):
        for c in (z[0] + 0.10, z[1] - 0.10):
            # Pies en voluta: dos eses.
            canto(obra, "negro", (a - 0.085, a + 0.085), (0, 0.035), (c - 0.05, c + 0.05), 0.012)
            canto(obra, "laca", (a - 0.05, a + 0.05), (0.03, 0.12), (c - 0.035, c + 0.035), 0.018)
    alto = (0.11, 0.30)
    canto(obra, "negro", x, alto, z, 0.012)
    cx, cz = sum(x) / 2, sum(z) / 2
    w, d = x[1] - x[0], z[1] - z[0]
    franja(obra, ESES, (cx, 0.205, z[1] + 0.0015), w - 0.16, 0.13, (0, 0, 1))
    for s, a in ((-1, x[0]), (1, x[1])):
        franja(obra, ESES, (a + s * 0.0015, 0.205, cz), d - 0.16, 0.13, (s, 0, 0))
    for a in x:
        for c in z:
            sa, sc = (1 if a == x[0] else -1), (1 if c == z[0] else -1)
            canto(metal, "oro", tramo(a - sa * 0.006, a + sa * 0.075), (0.105, 0.306), tramo(c - sc * 0.006, c + sc * 0.075), 0.008)
    # Baranda: al fondo y a los lados; delante queda abierta.
    tramos = [((x[0] + 0.03, z[0] + 0.03), (x[1] - 0.03, z[0] + 0.03)), ((x[0] + 0.03, z[0] + 0.03), (x[0] + 0.03, z[1] - 0.03)), ((x[1] - 0.03, z[0] + 0.03), (x[1] - 0.03, z[1] - 0.03))]
    for (a0, c0), (a1, c1) in tramos:
        en_x = c0 == c1
        def pieza(mat, l, y, g, r=0.004):
            m = c0 if en_x else a0
            canto(obra, mat, *((l, y, (m - g, m + g)) if en_x else ((m - g, m + g), y, l)), r)
        l0, l1 = (a0, a1) if en_x else (c0, c1)
        for y in (0.335, 0.455, 0.575):
            pieza("negro", (l0 - 0.022, l1 + 0.022), (y - 0.013, y + 0.013), 0.017)
        n = max(3, round((l1 - l0) / 0.155))
        for k in range(n + 1):
            q = l0 + (l1 - l0) * k / n
            pieza("negro", (q - 0.013, q + 0.013), (0.30, 0.575), 0.015)
            if k < n:
                m = q + (l1 - l0) / n / 2
                # Meandro en rojo entre barra y barra, alternando arriba y abajo.
                y0, y1 = (0.348, 0.442) if k % 2 else (0.468, 0.562)
                pieza("laca", (m - 0.009, m + 0.009), (y0, y1), 0.010, 0.002)
                o0, o1 = (0.468, 0.562) if k % 2 else (0.348, 0.442)
                pieza("laca", (q + 0.013, q + (l1 - l0) / n - 0.013), ((o0 + o1) / 2 - 0.009, (o0 + o1) / 2 + 0.009), 0.010, 0.002)
    for a in x:
        for c in z:
            sa, sc = (1 if a == x[0] else -1), (1 if c == z[0] else -1)
            metal.torno("oro", (a + sa * 0.03, 0.30, c + sc * 0.03), [(0.026, 0.0), (0.026, 0.28), (0.032, 0.29), (0.030, 0.315), (0.0, 0.335)], 16)
    # Colchón de esteras y guata, y la ropa.
    alto_c = 0.43
    canto(telas, "c-marfil", (x[0] + 0.07, x[1] - 0.07), (0.30, alto_c), (z[0] + 0.07, z[1] - 0.05), 0.035)
    colchon = bloque((x[0] + 0.055, x[1] - 0.055), (0.0, alto_c + 0.004), (z[0] + 0.055, z[1] - 0.03))
    marco = bloque((x[0], x[1]), (0.0, 0.302), (z[0], z[1]))
    lados = [bloque(tramo(a + s * 0.005, a + s * 0.055), (0.28, 0.60), z) for a, s in ((x[0], 1), (x[1], -1))]
    fondo = bloque(x, (0.28, 0.60), (z[0] + 0.005, z[0] + 0.055))
    # La colcha: de brocado, con el centro de seda verde bordada. Cuelga por delante.
    nc, nf = 91, 81
    qx, qz = (x[0] + 0.50, x[1] - 0.075), (z[0] + 0.09, z[1] + 0.17)
    r = random.Random(4)
    base = [(qx[0] + (qx[1] - qx[0]) * c / (nc - 1), alto_c + 0.05 + sum(h * math.sin(c * i + f * j + k) for h, i, j, k in ((0.020, 0.31, 0.12, 0.4), (0.016, -0.17, 0.27, 1.9), (0.010, 0.46, -0.21, 3.1))) + r.uniform(0, 0.004), qz[0] + (qz[1] - qz[0]) * f / (nf - 1)) for f in range(nf) for c in range(nc)]
    # Algo fruncida al empezar: así se posa con arrugas y no como una tabla.
    patron = [(qx[0] + (b[0] - qx[0]) * 1.0, b[1], b[2]) for b in base]
    q = caer(patron, rejilla(nc, nf), [], [colchon, marco, *lados, fondo], 60, masa=0.4, dobla=1.6)
    uv = [((qx[1] - qx[0]) * c / (nc - 1), -(qz[1] - qz[0]) * f / (nf - 1)) for f in range(nf) for c in range(nc)]
    borde = lambda u, v: "c-jin" if min(u, 1 - u) < 0.11 or v > 0.86 or v < 0.10 else "c-seda"
    coser(telas, q, nc, nf, uv, borde, "c-marfil", 0.016)
    colcha = (q + np.array([0, 0.012, 0]), rejilla(nc, nf))
    # A los pies, otra de seda roja doblada en una tira.
    nc, nf = 31, 85
    tx = (x[1] - 0.62, x[1] - 0.16)
    base = [(tx[0] + (tx[1] - tx[0]) * c / (nc - 1), alto_c + 0.115 + 0.012 * math.sin(f * 0.37 + c * 0.2), z[0] + 0.12 + (z[1] + 0.30 - z[0] - 0.12) * f / (nf - 1)) for f in range(nf) for c in range(nc)]
    q = caer(base, rejilla(nc, nf), [], [colcha, colchon, marco], 60, masa=0.4, dobla=4)
    q = encima(q, *colcha, 0.024)
    uv = [((tx[1] - tx[0]) * c / (nc - 1), -1.8 * f / (nf - 1)) for f in range(nf) for c in range(nc)]
    coser(telas, q, nc, nf, uv, lambda u, v: "c-jin" if v > 0.90 or v < 0.05 else "c-carmin", "c-marfil", 0.018)
    # Almohadones de rollo y una almohada baja de caja.
    for k, (mat, cxx, czz, giro, largo) in enumerate((("c-jin", x[0] + 0.22, cz - 0.30, 0.04, 0.62), ("c-seda", x[0] + 0.24, cz + 0.36, -0.06, 0.58), ("c-carmin", x[0] + 0.41, cz + 0.02, 0.1, 0.52))):
        rollo(telas, metal, mat, (cxx, alto_c + 0.092, czz), largo, 0.092 - 0.008 * k, giro)


def rollo(obra, metal, material, c, largo, r, giro):
    """Almohadón de rollo, tumbado a lo largo de z, algo hundido y con las puntas fruncidas."""
    n, m = max(10, round(22 * FINO)), max(12, round(30 * FINO))
    pts, uv = [], []
    for i in range(n + 1):
        t = i / n * 2 - 1
        q = r * (1 - abs(t) ** 9) ** 0.5 * (1 + 0.03 * math.cos(t * 2.4)) if abs(t) < 1 else 0.012
        for k in range(m + 1):
            g = 2 * math.pi * k / m
            arruga = 1 + 0.05 * abs(t) ** 6 * math.sin(g * 11)
            pts.append((q * math.cos(g) * arruga * 1.06, max(-r * 0.93, q * math.sin(g) * arruga * 0.93), t * largo / 2))
            uv.append((g * r / PROPIAS[material][1][0], t * largo / 2 / PROPIAS[material][1][1]))
    caras = [(i * (m + 1) + k, i * (m + 1) + k + 1, (i + 1) * (m + 1) + k + 1, (i + 1) * (m + 1) + k) for i in range(n) for k in range(m)]
    with obra.en(*c, giro), metal.en(*c, giro):
        malla(obra, material, pts, caras, uv)
        for s in (-1, 1):
            obra.torno("c-carmin", (0, -0.014, s * (largo / 2 - 0.002)), [(0.0, 0.0), (0.016, 0.004), (0.02, 0.014), (0.016, 0.024), (0.0, 0.028)], 14)


def dosel(obra, metal, telas):
    x, z = sitio("cama")
    x, z = (x[0] - 0.085, x[1] + 0.085), (z[0] - 0.05, z[1] + 0.085)
    alto, r = 2.36, 0.030
    for a in x:
        for c in z:
            obra.torno("negro", (a, 0, c), [(r, 0.05), (r, alto - 0.05)], 18)
            metal.torno("oro", (a, 0, c), [(0.0, 0.0), (0.062, 0.0), (0.064, 0.02), (0.052, 0.045), (0.037, 0.06), (0.036, 0.16), (0.031, 0.165)], 20)
            for h in (0.62, 0.98, 1.36, 1.74):
                metal.torno("oro", (a, h, c), [(r, 0.0), (r + 0.006, 0.004), (r + 0.006, 0.034), (r, 0.038)], 18)
            # La unión: un cubo con tres manguitos, como las de las tiendas de bronce.
            canto(metal, "oro", (a - 0.045, a + 0.045), (alto - 0.045, alto + 0.045), (c - 0.045, c + 0.045), 0.012)
            metal.torno("oro", (a, alto - 0.17, c), [(r, 0.0), (r + 0.009, 0.006), (r + 0.009, 0.125)], 18)
            metal.torno("oro", (a, alto + 0.043, c), [(0.034, 0.0), (0.022, 0.012), (0.030, 0.03), (0.036, 0.05), (0.024, 0.078), (0.0, 0.094)], 18)
            sa, sc = (1 if a == x[0] else -1), (1 if c == z[0] else -1)
            tubo(metal, "oro", [(a + sa * 0.04, alto, c), (a + sa * 0.10, alto, c), (a + sa * 0.16, alto, c)], r + 0.008, 16, 2)
            tubo(metal, "oro", [(a, alto, c + sc * 0.04), (a, alto, c + sc * 0.10), (a, alto, c + sc * 0.16)], r + 0.008, 16, 2)
    for c in z:
        tubo(obra, "negro", [(x[0], alto, c), (sum(x) / 2, alto, c), (x[1], alto, c)], r - 0.002, 16, 2)
        for q in p.reparte(x[0], x[1], 0.42)[1:-1]:
            tubo(metal, "oro", [(q - 0.022, alto, c), (q, alto, c), (q + 0.022, alto, c)], r + 0.004, 16, 2)
    for a in x:
        tubo(obra, "negro", [(a, alto, z[0]), (a, alto, sum(z) / 2), (a, alto, z[1])], r - 0.002, 16, 2)
        for q in p.reparte(z[0], z[1], 0.42)[1:-1]:
            tubo(metal, "oro", [(a, alto, q - 0.022), (a, alto, q), (a, alto, q + 0.022)], r + 0.004, 16, 2)
    # El cielo, de seda clara: hace comba entre vara y vara.
    nc = 25
    q = [(x[0] + (x[1] - x[0]) * c / (nc - 1), alto + 0.02 - 0.07 * math.sin(math.pi * c / (nc - 1)) * math.sin(math.pi * f / (nc - 1)), z[0] + (z[1] - z[0]) * f / (nc - 1)) for f in range(nc) for c in range(nc)]
    coser(telas, q, nc, nc, [(k[0], k[2]) for k in q], lambda u, v: "c-marfil", "c-seda", 0.006)
    # Faldón todo alrededor, en ondas.
    esquinas = [(x[0], z[1]), (x[0], z[0]), (x[1], z[0]), (x[1], z[1]), (x[0], z[1])]
    for lado, ((a0, c0), (a1, c1)) in enumerate(zip(esquinas, esquinas[1:])):
        fuera = 0.082  # Por delante de varas y cortinas; en las esquinas, los paños se juntan.
        largo = math.hypot(a1 - a0, c1 - c0)
        d = Vector((a1 - a0, 0, c1 - c0)) / largo
        a0, c0, largo = a0 - d.x * fuera, c0 - d.z * fuera, largo + 2 * fuera
        n = Vector((-d.z, 0, d.x)) * -1
        nc, nf = round(largo / 0.018) | 1, 17
        q, uv = [], []
        for f in range(nf):
            t = f / (nf - 1)
            for c in range(nc):
                s = largo * c / (nc - 1)
                honda = (0.004 + 0.020 * t) * math.sin(s * 21 + 0.8 * math.sin(s * 3.1 + lado)) + 0.006 * t * math.sin(s * 47 + lado)
                w = Vector((a0, 0, c0)) + d * s + n * (fuera + honda)
                q.append((w.x, alto + 0.034 - 0.40 * t - 0.012 * (1 - t) ** 6 + 0.006 * math.sin(s * 21) * t, w.z))
                uv.append((s * 1.12, -0.40 * t))
        coser(telas, q, nc, nf, uv, lambda u, v: "c-jin" if v > 0.80 else "c-seda", "c-marfil", 0.005)
    # Las cortinas: dos delante y una a cada lado, recogidas en los postes; al fondo, un paño liso de seda clara.
    ancho, hondo = x[1] - x[0], z[1] - z[0]
    dos = lambda u, v: "c-seda" if u < 0.56 else "c-marfil"
    delante, lateral = CORTINAS["delante"](), CORTINAS["lateral"]()
    for q_, a, c, espejo, giro in (
        (delante, x[0], z[1], 1, 0), (delante, x[1], z[1], -1, 0),
        (lateral, x[0], z[1], -1, -math.pi / 2), (lateral, x[1], z[1], 1, math.pi / 2),
        (lateral, x[0], z[0], 1, -math.pi / 2), (lateral, x[1], z[0], -1, math.pi / 2),
    ):
        colgar(telas, metal, obra, q_, a, c, espejo, giro, dos)
    nc, nf = 141, 13
    q, uv = [], []
    for f in range(nf):
        t = f / (nf - 1)
        for c in range(nc):
            s = ancho * c / (nc - 1)
            q.append((x[0] + s, alto - 0.02 - (alto - 0.03) * t, z[0] + 0.035 + (0.012 + 0.012 * t) * math.sin(s * 38 + 1.2 * math.sin(s * 5))))
            uv.append((s * 1.4, -alto * t))
    coser(telas, q, nc, nf, uv, lambda u, v: "c-seda" if min(u, 1 - u) < 0.0 else "c-marfil", None, FINA)


CORTINAS = {"delante": lambda: cortina(1.09, 2.33, 1.02, 1), "lateral": lambda: cortina(0.88, 2.33, 1.02, 2, 8)}


def colgar(telas, metal, obra, paño, a, c, espejo, giro, material):
    q, nc, nf, uv = paño
    q = np.array(q) * np.array([espejo, 1, 1])
    if espejo < 0:  # Del revés, las caras mirarían al otro lado.
        q = q.reshape(nf, nc, 3)[:, ::-1].reshape(-1, 3)
        uv = [uv[f * nc + nc - 1 - k] for f in range(nf) for k in range(nc)]
        suyo = lambda u, v: material(1 - u, v)
    else:
        suyo = material
    with telas.en(a, 0, c, giro), metal.en(a, 0, c, giro), obra.en(a, 0, c, giro):
        coser(telas, q, nc, nf, uv, suyo, None, FINA)  # Con más grueso, en los pliegues hondos las dos caras se cruzaban y salían motas.
        # El cordón, con su colgante de jade.
        s = espejo
        vuelta = [(s * (0.075 + 0.082 * math.cos(g)), 1.02 + 0.012 * math.sin(g), 0.05 + 0.062 * math.sin(g)) for g in np.linspace(0, 2 * math.pi, 13)]
        for y in (0, 0.017):
            tubo(telas, "c-carmin", [(u, v + y, w) for u, v, w in vuelta], 0.008, 8, 3, False)
        colgante(telas, (s * 0.075, 1.02, 0.122), 1)


def colgante(obra, c, talla=1.0):
    """Jades ensartados en un cordón rojo: un disco, una cuenta y una gota."""
    x, y, z = c
    t = talla
    tubo(obra, "c-carmin", [(x, y, z - 0.008), (x, y - 0.10 * t, z + 0.004), (x, y - 0.34 * t, z + 0.004)], 0.0028, 6, 3)
    p.aro(obra, "c-jade", (x, y - 0.115 * t, z + 0.004), 0.021 * t, 0.0095 * t, "z", max(12, round(26 * FINO)), 8)
    obra.torno("c-jade", (x, y - 0.185 * t, z + 0.004), [(0.0, 0.0), (0.009 * t, 0.006 * t), (0.011 * t, 0.018 * t), (0.007 * t, 0.032 * t), (0.0, 0.036 * t)], 14)
    obra.torno("c-carmin", (x, y - 0.205 * t, z + 0.004), [(0.0, 0.0), (0.008 * t, 0.004 * t), (0.008 * t, 0.012 * t), (0.0, 0.016 * t)], 12)
    obra.torno("c-jade", (x, y - 0.335 * t, z + 0.004), [(0.0, 0.0), (0.014 * t, 0.012 * t), (0.017 * t, 0.034 * t), (0.012 * t, 0.075 * t), (0.005 * t, 0.112 * t), (0.0, 0.118 * t)], 16, chafa=0.5)


def biombo(obra, metal):
    x, z = sitio("biombo")
    with obra.en(sum(x) / 2, 0, sum(z) / 2, math.radians(-28)), metal.en(sum(x) / 2, 0, sum(z) / 2, math.radians(-28)):
        w, y = 0.70, (0.14, 1.12)
        canto(obra, "negro", (-w, w), y, (-0.014, 0.014), 0.004)
        for g in (-1, 1):
            cuadro(obra, "c-biombo", (0, sum(y) / 2, g * 0.0152), 2 * w - 0.10, y[1] - y[0] - 0.08, (0, 0, g))
        for a in (-w, w):
            canto(obra, "laca", (a - 0.03, a + 0.03), (0.05, y[1] + 0.03), (-0.027, 0.027), 0.009)
        for h in (y[0], y[1]):
            canto(obra, "laca", (-w, w), (h - 0.03, h + 0.03), (-0.027, 0.027), 0.009)
        for a in (-w, w):
            for h in (y[0], y[1]):
                canto(metal, "oro", (a - 0.036, a + 0.036), (h - 0.05, h + 0.05), (-0.033, 0.033), 0.008)
        # Pies: una fiera echada bajo cada extremo.
        pts, caras = FIERA
        for a in (-w, w):
            q = [(k[2] * 1.7 + a, k[1] * 1.7, -k[0] * 1.7) for k in pts]
            malla(metal, "bronce", q, caras)


def percha(obra, metal, telas):
    x, z = sitio("percha")
    cx, cz = sum(x) / 2, sum(z) / 2
    # Va a lo largo de la pared del este: la vara, de norte a sur.
    with obra.en(cx, 0, cz, -math.pi / 2), metal.en(cx, 0, cz, -math.pi / 2), telas.en(cx, 0, cz, -math.pi / 2):
        medio, alto = 0.66, 1.62
        for a in (-medio, medio):
            obra.torno("negro", (a, 0.05, 0), [(0.026, 0.0), (0.024, alto - 0.02)], 16)
            canto(obra, "negro", (a - 0.032, a + 0.032), (0.0, 0.06), (-0.20, 0.20), 0.016)
            for s in (-1, 1):
                metal.torno("oro", (a, 0, s * 0.17), [(0.0, 0.0), (0.04, 0.0), (0.043, 0.03), (0.036, 0.066), (0.0, 0.072)], 16)
            for h in (0.10, 0.55, 1.10):
                metal.torno("oro", (a, h, 0), [(0.026, 0.0), (0.032, 0.005), (0.032, 0.04), (0.026, 0.045)], 16)
        for h, r in ((0.42, 0.012), (1.62, 0.021)):
            tubo(obra, "negro", [(-medio - (0.02 if h < 1 else 0.10), h, 0), (0, h, 0), (medio + (0.02 if h < 1 else 0.10), h, 0)], r, 14, 2)
        for s in (-1, 1):  # Remates en cabeza de ave, vueltos hacia arriba.
            a = s * (medio + 0.09)
            tubo(metal, "oro", [(a, alto, 0), (a + s * 0.06, alto + 0.005, 0), (a + s * 0.105, alto + 0.05, 0), (a + s * 0.10, alto + 0.10, 0), (a + s * 0.125, alto + 0.125, 0)], [0.024, 0.026, 0.021, 0.022, 0.005], 14, 5)
        # La túnica: dos paños en te, colgados de la vara por los hombros y las mangas.
        nc, nf = 101, 81
        largo_m, cuerpo, baja, manga = 0.62, 0.31, 1.42, 0.54
        for lado in (1, -1):
            base, uv, fuera = [], [], set()
            for f in range(nf):
                t = f / (nf - 1)
                for c in range(nc):
                    u = c / (nc - 1) * 2 - 1
                    s = u * largo_m
                    # Un hilo de más en cada pliegue: entre sujeción y sujeción, la tela hace onda.
                    base.append((s, alto + 0.024 - t * baja, lado * (0.026 + 0.016 * math.sin(s * 24 + lado) * min(1, t * 8))))
                    uv.append((s, -t * baja))
            suj = [c for c in range(nc)]
            meta = [(b[0] * 0.94, b[1], b[2]) for b in base]
            # Las mangas cuelgan medio metro; el cuerpo llega casi al suelo.
            hay = lambda c, f: abs((c + 0.5) / (nc - 1) * 2 - 1) * largo_m < cuerpo or (f + 0.5) / (nf - 1) * baja < manga
            q = caer(base, [g for k, g in enumerate(rejilla(nc, nf)) if hay(k % (nc - 1), k // (nc - 1))], suj, [bloque((-0.9, 0.9), (0.40, 0.44), (-0.012, 0.012)), bloque((-0.9, 0.9), (-0.1, 0.0), (-0.5, 0.5))], 80, meta, 30, masa=0.3, dobla=1.2)
            def tela(u, v, lado=lado):
                s = abs(u * 2 - 1) * largo_m
                if not hay(min(nc - 2, round(u * (nc - 1))), round(v * (nf - 1))):
                    return None
                if s > largo_m - 0.11:
                    return "c-jin"  # Puño.
                if v > 0.93 and s < cuerpo:
                    return "c-jin"  # Bajo.
                return "c-carmin"
            if lado < 0:
                q = np.array(q).reshape(nf, nc, 3)[:, ::-1].reshape(-1, 3)
                uv = [uv[f * nc + nc - 1 - c] for f in range(nf) for c in range(nc)]
            coser(telas, q, nc, nf, uv, tela, None, 0.004)
            if lado > 0:  # El cuello cruzado, en marfil, y la solapa de brocado que lo sigue.
                h = lambda s: (s / largo_m + 1) / 2
                for mat, cae, sale in (("c-jin", 0.030, 0.007), ("c-marfil", 0.0, 0.010)):
                    tira(telas, q, nc, nf, [(h(0.10 - cae), 0.0), (h(0.04 - cae), 0.13), (h(-0.005 - cae), 0.21)], 0.055, mat, sale)
                    tira(telas, q, nc, nf, [(h(-0.10 + cae), 0.0), (h(-0.03 + cae), 0.14), (h(0.09 + cae), 0.34), (h(0.21 + cae * 0.5), 0.56), (h(0.262), 0.80), (h(0.262), 0.985)], 0.055, mat, sale + 0.004)
        # El doblez sobre la vara.
        n = 9
        q = [(s * 0.94, alto + 0.024 * math.sin(math.pi * k / (n - 1)) + 0.012, 0.024 * math.cos(math.pi * k / (n - 1))) for k in range(n) for s in np.linspace(-largo_m, largo_m, nc)]
        coser(telas, q[::-1], nc, n, [(k[0], k[2]) for k in q], lambda u, v: "c-jin" if abs(u * 2 - 1) > 0.82 else "c-carmin", None, FINA)


def p_suave(a, b, x):
    t = min(1, max(0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)


def tocador(obra, metal, telas):
    x, z = sitio("tocador")
    cx, cz, h = sum(x) / 2, sum(z) / 2, 0.36
    mesa_baja(obra, metal, x, z, h)
    # Se sienta al norte, de cara a la luz: el espejo mira hacia el norte.
    # La caja de afeites abierta, con dos varillas que sujetan el espejo.
    y = h
    with obra.en(cx + 0.02, y, cz + 0.10, 0.0), metal.en(cx + 0.02, y, cz + 0.10, 0.0), telas.en(cx + 0.02, y, cz + 0.10, 0.0):
        canto(obra, "negro", (-0.19, 0.19), (0, 0.05), (-0.075, 0.075), 0.008)
        franja(obra, NUBES, (0, 0.025, -0.0765), 0.36, 0.035, (0, 0, -1))
        franja(obra, NUBES, (0, 0.025, 0.0765), 0.36, 0.035, (0, 0, 1))
        with metal.en(0, 0.045, -0.02, 0, math.radians(17)), telas.en(0, 0.045, -0.02, 0, math.radians(17)), obra.en(0, 0.045, -0.02, 0, math.radians(17)):
            r = 0.148
            disco(metal, "c-espejo", (0, r + 0.006, -0.006), r - 0.012, -1)
            disco(metal, "bronce", (0, r + 0.006, 0.006), r, 1)
            p.aro(metal, "bronce", (0, r + 0.006, 0.0), r - 0.005, 0.0085, "z", round(56 * FINO), 10)
            for q, g in ((0.105, 0.0042), (0.062, 0.0036), (0.022, 0.009)):
                p.aro(metal, "bronce", (0, r + 0.006, 0.006), q, g, "z", round(40 * FINO), 8)
            tubo(telas, "c-carmin", [(0.0, r + 0.02, 0.012), (0.03, r - 0.02, 0.02), (0.045, r - 0.09, 0.018), (0.05, r - 0.15, 0.03)], 0.0035, 7, 5)
            for s in (-1, 1):
                tubo(obra, "laca", [(s * 0.09, 0.0, 0.055), (s * 0.075, 0.08, 0.03), (s * 0.06, 0.155, 0.010)], 0.0055, 8, 3)
    # Cajas redondas de afeites, encajadas por tamaños.
    for dx, dz, r, a, b in ((-0.47, 0.02, 0.105, 0.105, ESES), (0.43, 0.06, 0.092, 0.085, DRAGONES), (-0.29, -0.10, 0.055, 0.055, ROMBOS), (0.29, -0.11, 0.046, 0.042, NUBES)):
        redonda(obra, metal, (cx + dx, h, cz + dz), r, a, b)
    # Peine, horquilla de jade, y un cuenco con el polvo de la cara.
    peine(obra, (cx + 0.10, h + 0.004, cz - 0.155), 0.5)
    with telas.en(cx - 0.08, h + 0.007, cz - 0.17, 0.35):
        tubo(telas, "c-jade", [(-0.09, 0, 0), (0, 0.001, 0), (0.085, 0, 0)], [0.0022, 0.0045, 0.0055], 10, 4)
        telas.torno("c-jade", (0.10, -0.006, 0), [(0.0, 0.0), (0.012, 0.002), (0.016, 0.009), (0.010, 0.017), (0.0, 0.019)], 14)
    p.copa(obra, cx + 0.48, h, cz - 0.13)
    disco_llano(telas, "c-marfil", (cx + 0.48, h + 0.024, cz - 0.13), 0.040, 0.66)
    x, z = sitio("cojin")
    cojin(telas, metal, (sum(x) / 2, 0, sum(z) / 2), 0.58, 0.54, 0.13, "c-jin", "c-carmin", 0.05)


def disco(obra, material, c, r, mira):
    n = max(24, round(64 * FINO))
    pts = [(c[0] + r * math.cos(g), c[1] + r * math.sin(g), c[2]) for g in (2 * math.pi * k / n for k in range(n))]
    obra.cara(material, pts if mira > 0 else pts[::-1], [(q[0], q[1]) for q in (pts if mira > 0 else pts[::-1])])


def disco_llano(obra, material, c, r, chafa=1.0):
    n = max(12, round(30 * FINO))
    pts = [(c[0] + r * math.cos(g), c[1], c[2] - r * math.sin(g) * chafa) for g in (2 * math.pi * k / n for k in range(n))]
    obra.cara(material, pts, [(q[0], q[2]) for q in pts])


def redonda(obra, metal, c, r, alto, banda):
    """Caja redonda de laca, con su tapa: negra, con una cenefa alrededor y aros de bronce."""
    x, y, z = c
    n = max(20, round(52 * FINO))
    obra.torno("negro", c, [(0.0, 0.0), (r * 0.9, 0.0), (r * 0.97, 0.004), (r * 0.97, alto * 0.42)], round(52))
    obra.torno("laca", c, [(r, alto * 0.36), (r, alto * 0.93), (r * 0.965, alto), (r * 0.80, alto + r * 0.05), (r * 0.45, alto + r * 0.09), (0.0, alto + r * 0.10)], round(52))
    v1 = 1 - banda / 6 - 0.004
    y0, y1 = y + alto * 0.42, y + alto * 0.88
    vueltas = max(1, round(2 * math.pi * r / ((y1 - y0) * 11.5)))
    for k in range(n):
        a, b = 2 * math.pi * k / n, 2 * math.pi * (k + 1) / n
        q = r * 1.006
        pts = [(x + q * math.cos(g), h, z + q * math.sin(g)) for g, h in ((b, y0), (a, y0), (a, y1), (b, y1))]
        u = [1 - (k + 1) / n, 1 - k / n]
        obra.cara("c-bandas", pts, [(u[0] * vueltas, v1 - 1 / 6 + 0.008), (u[1] * vueltas, v1 - 1 / 6 + 0.008), (u[1] * vueltas, v1), (u[0] * vueltas, v1)], True)
    for h in (alto * 0.38, alto * 0.93):
        metal.torno("oro", (x, y + h, z), [(r * 0.98, -0.0022), (r * 1.022, -0.0016), (r * 1.022, 0.0016), (r * 0.98, 0.0022)], 52)
    # La tapa, pintada: anillos rojos y dorados sobre negro.
    for q, m in ((0.62, "oro"), (0.34, "oro")):
        metal.torno(m, (x, y + alto + r * (0.10 - 0.10 * q**2) - 0.001, z), [(r * q - 0.0016, 0.0), (r * q, 0.0022), (r * q + 0.0016, 0.0)], 44)


def peine(obra, c, giro):
    """Peine de madera, de lomo en arco."""
    with obra.en(*c, giro):
        g, w = 0.004, 0.030
        n = 12
        arco = [(w * math.cos(a), 0.038 + 0.026 * math.sin(a)) for a in (math.pi * k / n for k in range(n + 1))]
        for y, orden in ((g, 1), (0, -1)):
            pts = [(q, y, -h) for q, h in arco][::orden]
            obra.cara("madera", pts, [(q[0] * 3, q[2] * 3) for q in pts])
        for (a, h), (b, k) in zip(arco, arco[1:]):
            obra.cara("madera", [(a, 0, -h), (b, 0, -k), (b, g, -k), (a, g, -h)][::-1], [(0, 0), (0.05, 0), (0.05, 0.02), (0, 0.02)])
        for k in range(17):
            q = -w + 0.0015 + (2 * w - 0.003) * k / 16
            obra.caja("madera", (q - 0.0011, q + 0.0011), (0.0004, g - 0.0004), (-0.038, 0.0), sin=("z-",))


def mesa_baja(obra, metal, x, z, h):
    """Mesa baja de laca negra: tablero de cantos levantados, cenefa y patas curvas."""
    cx, cz = sum(x) / 2, sum(z) / 2
    w, d = x[1] - x[0], z[1] - z[0]
    canto(obra, "negro", x, (h - 0.034, h - 0.004), z, 0.008)
    canto(obra, "negro", (x[0] + 0.03, x[1] - 0.03), (h - 0.105, h - 0.03), (z[0] + 0.03, z[1] - 0.03), 0.006)
    for s, c in ((-1, z[0] + 0.03), (1, z[1] - 0.03)):
        franja(obra, DRAGONES, (cx, h - 0.068, c + s * 0.0015), w - 0.08, 0.062, (0, 0, s))
    for s, a in ((-1, x[0] + 0.03), (1, x[1] - 0.03)):
        franja(obra, DRAGONES, (a + s * 0.0015, h - 0.068, cz), d - 0.08, 0.062, (s, 0, 0))
    # En el tablero, una cenefa pegada al borde.
    y = h - 0.0025
    for s, c in ((-1, z[0] + 0.045), (1, z[1] - 0.045)):
        franja(obra, NUBES, (cx, y, c), w - 0.03, 0.05, (0, 1, 0), (0, 0, -s))
    for s, a in ((-1, x[0] + 0.045), (1, x[1] - 0.045)):
        franja(obra, NUBES, (a, y, cz), d - 0.14, 0.05, (0, 1, 0), (-s, 0, 0))
    for c in z:
        s = 1 if c == z[0] else -1
        canto(obra, "laca", x, (h - 0.01, h + 0.004), tramo(c, c + s * 0.012), 0.004)
    for a in x:
        s = 1 if a == x[0] else -1
        canto(obra, "laca", tramo(a, a + s * 0.012), (h - 0.01, h + 0.004), z, 0.004)
    for a in x:
        for c in z:
            sa, sc = (1 if a == x[0] else -1), (1 if c == z[0] else -1)
            q, k = a + sa * 0.075, c + sc * 0.065
            tubo(obra, "negro", [(q, h - 0.10, k), (q - sa * 0.012, h - 0.18, k - sc * 0.008), (q + sa * 0.012, 0.09, k + sc * 0.006), (q - sa * 0.006, 0.0, k - sc * 0.004)], [0.034, 0.030, 0.019, 0.026], 14, 5)
            metal.torno("oro", (q - sa * 0.005, 0, k - sc * 0.004), [(0.0, 0.0), (0.030, 0.0), (0.031, 0.022), (0.024, 0.032)], 16)


def cojin(obra, metal, c, a, b, alto, arriba, canto_, giro=0.0):
    n = max(12, round(30 * FINO))
    with obra.en(*c, giro):
        for s in (1, -1):
            pts, uv = [], []
            for j in range(n + 1):
                for i in range(n + 1):
                    u, v = i / n * 2 - 1, j / n * 2 - 1
                    # Las esquinas tiran y los lados se meten un poco.
                    mete = 1 - 0.045 * (1 - v * v) * abs(u) ** 3, 1 - 0.045 * (1 - u * u) * abs(v) ** 3
                    gordo = ((1 - abs(u) ** 3.4) * (1 - abs(v) ** 3.4)) ** 0.5
                    hunde = 1 - 0.16 * math.exp(-(u * u + v * v) * 4) if s > 0 else 1
                    pliegue = 0.004 * math.sin(math.atan2(v, u) * 16) * (1 - gordo) * (abs(u * v)) ** 0.5
                    pts.append((u * a / 2 * mete[0], alto * 0.42 + s * alto * (0.58 if s > 0 else 0.42) * gordo * hunde + pliegue, v * b / 2 * mete[1]))
                    uv.append((u * a / 2 / PROPIAS[arriba][1][0], -v * b / 2 / PROPIAS[arriba][1][1]))
            caras = [(j * (n + 1) + i, j * (n + 1) + i + 1, (j + 1) * (n + 1) + i + 1, (j + 1) * (n + 1) + i) for j in range(n) for i in range(n)]
            malla(obra, arriba, pts, [f[::-1] for f in caras] if s > 0 else caras, uv)
        borde = [(u, v) for u, v in [(-1 + 2 * k / 8, -1) for k in range(8)] + [(1, -1 + 2 * k / 8) for k in range(8)] + [(1 - 2 * k / 8, 1) for k in range(8)] + [(-1, 1 - 2 * k / 8) for k in range(9)]]
        tubo(obra, canto_, [(u * a / 2 * (1 - 0.045 * (1 - v * v) * abs(u) ** 3), alto * 0.42, v * b / 2 * (1 - 0.045 * (1 - u * u) * abs(v) ** 3)) for u, v in borde], 0.008, 8, 2, False)


def citara(obra, metal, telas):
    x, z = sitio("citara")
    estera(obra, telas, (x[0] - 0.12, x[1] + 0.12), (z[0] - 0.12, z[1] + 0.12), 0.012, "c-carmin")
    q = {"x0": x[0], "x1": x[1], "y0": 0.012, "y1": 0.27, "z0": z[0] + 0.02, "z1": z[1] - 0.02}
    p.citara(obra, metal, q, cuerdas=False)
    # Sus veinticinco cuerdas, de seda torcida, y un puente de madera por cuerda, en diagonal.
    for k in range(25):
        c = q["z0"] + 0.045 + (q["z1"] - q["z0"] - 0.09) * k / 24
        a, h = x[0] + 0.42 + 0.80 * k / 24, q["y1"]
        tubo(telas, "c-cuerda", [(x[0] + 0.12, h + 0.013, c), (a, h + 0.026, c), (x[1] - 0.12, h + 0.013, c)], 0.0011, 6, 2, False)
        canto(obra, "negro", (a - 0.005, a + 0.005), (h - 0.012, h + 0.025), (c - 0.005, c + 0.005), 0.002)
    for s, c in ((-1, q["z0"]), (1, q["z1"])):
        franja(obra, ESES, (sum(x) / 2, 0.186, c + s * 0.0015), x[1] - x[0] - 0.02, 0.075, (0, 0, s))
    # Clavijas de bronce en un extremo, donde se anudan las cuerdas.
    for k in range(4):
        c = q["z0"] + 0.06 + (q["z1"] - q["z0"] - 0.12) * k / 3
        metal.torno("oro", (x[1] - 0.05, 0.262, c), [(0.011, 0.0), (0.012, 0.012), (0.018, 0.02), (0.018, 0.028), (0.008, 0.036), (0.0, 0.037)], 14)


def cojin_citara(metal, telas):
    """Donde se sienta quien la toca: igual que el del tocador, porque la falda de ella cayó sobre uno así (blender/sentada.py)."""
    x, z = sitio("cojin-citara")
    cojin(telas, metal, (sum(x) / 2, 0, sum(z) / 2), 0.58, 0.54, 0.13, "c-jin", "c-carmin", -0.04)


def estera(obra, telas, x, z, alto, ribete="c-jin", ancho=0.085):
    """Junco trenzado, con ribete de seda."""
    obra.caja("estera", (x[0] + ancho, x[1] - ancho), (0, alto), (z[0] + ancho, z[1] - ancho), sin=("y-", "x-", "x+", "z-", "z+"))
    for c in (z[0], z[1] - ancho):
        canto(telas, ribete, x, (0, alto + 0.003), (c, c + ancho), 0.003)
    for a in (x[0], x[1] - ancho):
        canto(telas, ribete, (a, a + ancho), (0, alto + 0.003), (z[0] + ancho, z[1] - ancho), 0.003)


def arcon(obra, metal):
    """Arca de ropa, de laca negra y tapa abombada, como las del marqués Yi de Zeng."""
    x, z = sitio("arcon")
    y0, y1 = 0.06, 0.44
    cx, cz = sum(x) / 2, sum(z) / 2
    canto(obra, "negro", x, (y0, y1), z, 0.012)
    for a in x:
        for c in z:
            sa, sc = (1 if a == x[0] else -1), (1 if c == z[0] else -1)
            canto(obra, "laca", tramo(a + sa * 0.01, a + sa * 0.08), (0, y0 + 0.01), tramo(c + sc * 0.01, c + sc * 0.08), 0.01)
            canto(metal, "oro", tramo(a - sa * 0.005, a + sa * 0.05), (y0 - 0.004, y0 + 0.07), tramo(c - sc * 0.005, c + sc * 0.05), 0.006)
    cuadro(obra, "c-biombo", (x[1] + 0.0015, (y0 + y1) / 2 - 0.01, cz), z[1] - z[0] - 0.04, y1 - y0 - 0.05, (1, 0, 0), (0.0, 0.05, 1.0, 0.95))
    for s, c in ((-1, z[0]), (1, z[1])):
        cuadro(obra, "c-biombo", (cx, (y0 + y1) / 2 - 0.01, c + s * 0.0015), x[1] - x[0] - 0.04, y1 - y0 - 0.05, (0, 0, s), (0.02, 0.05, 0.5, 0.95))
    # Tapa: media caña.
    n = max(10, round(26 * FINO))
    w, h = (x[1] - x[0]) / 2 + 0.012, 0.235
    arco = [(cx + w * math.cos(g), y1 + 0.03 + h * math.sin(g)) for g in (math.pi * k / n for k in range(n + 1))]
    canto(obra, "laca", (x[0] - 0.014, x[1] + 0.014), (y1 - 0.005, y1 + 0.034), (z[0] - 0.014, z[1] + 0.014), 0.008)
    zz = (z[0] - 0.012, z[1] + 0.012)
    for k, ((a, h0), (b, h1)) in enumerate(zip(arco, arco[1:])):
        obra.cara("c-biombo", [(a, h0, zz[1]), (a, h0, zz[0]), (b, h1, zz[0]), (b, h1, zz[1])], [(0.98, 0.02 + 0.96 * k / n), (0.02, 0.02 + 0.96 * k / n), (0.02, 0.02 + 0.96 * (k + 1) / n), (0.98, 0.02 + 0.96 * (k + 1) / n)][::1], True)
    for c, orden in ((zz[1], 1), (zz[0], -1)):
        obra.cara("negro", [(a, b, c) for a, b in arco[::orden]], [(0, 0)] * (n + 1))
    # Asas: cuatro salientes, para atarla con cuerdas.
    for c in (z[0] + 0.16, z[1] - 0.16):
        p.aro(metal, "bronce", (x[1] + 0.022, y1 - 0.05, c), 0.036, 0.0065, "x", 20, 8)
        metal.torno("bronce", (x[1] + 0.004, y1 - 0.03, c), [(0.0, 0.0), (0.018, 0.004), (0.02, 0.018), (0.0, 0.028)], 12)


def brasero(obra, metal):
    x, z = sitio("brasero")
    cx, cz, r = sum(x) / 2, sum(z) / 2, 0.265
    metal.torno("bronce", (cx, 0, cz), [(0.0, 0.10), (0.16, 0.105), (r * 0.86, 0.14), (r, 0.20), (r * 1.02, 0.25), (r * 0.97, 0.275), (r * 1.05, 0.295), (r * 1.06, 0.31), (r * 0.97, 0.312), (r * 0.93, 0.29), (r * 0.9, 0.24), (0.0, 0.225)], 56)
    metal.torno("oro", (cx, 0, cz), [(r * 1.012, 0.205), (r * 1.032, 0.212), (r * 1.034, 0.243), (r * 1.015, 0.25)], 56)
    disco_llano(obra, "c-ceniza", (cx, 0.262, cz), r * 0.92)
    azar = random.Random(8)
    for k in range(26):  # Carbones entre la ceniza.
        g, q = azar.uniform(0, 6.28), 0.17 * azar.random() ** 0.5
        with obra.en(cx + q * math.cos(g), 0.268, cz + q * math.sin(g), azar.uniform(0, 3), azar.uniform(-0.3, 0.3)):
            s = azar.uniform(0.018, 0.034)
            canto(obra, "negro" if k % 4 else "c-ceniza", (-s, s), (-0.012, 0.018), (-s * 0.5, s * 0.5), 0.006)
    for k in range(3):
        g = 2 * math.pi * k / 3 + 0.5
        q = (cx + math.cos(g) * r * 0.80, cz + math.sin(g) * r * 0.80)
        d = (math.cos(g), math.sin(g))
        tubo(metal, "bronce", [(q[0] - d[0] * 0.02, 0.17, q[1] - d[1] * 0.02), (q[0] + d[0] * 0.05, 0.13, q[1] + d[1] * 0.05), (q[0] + d[0] * 0.035, 0.05, q[1] + d[1] * 0.035), (q[0] + d[0] * 0.065, 0.0, q[1] + d[1] * 0.065)], [0.045, 0.038, 0.020, 0.030], 14, 6)
    for s in (-1, 1):
        metal.torno("bronce", (cx + s * r * 1.02, 0.235, cz), [(0.0, -0.028), (0.026, 0.0), (0.0, 0.028)], 14)
        p.aro(metal, "bronce", (cx + s * (r * 1.06 + 0.012), 0.195, cz), 0.046, 0.0075, "x", 26, 8)


def llama(metal, c, talla=1.0):
    metal.torno("llama", c, [(0.0195 * talla * (math.sin(math.pi * t ** 0.62) ** 0.8 if 0 < t < 1 else 0), 0.115 * talla * t) for t in np.linspace(0, 1, round(8 + 8 * FINO))], 16)


def arbol(obra, metal):
    """Lámpara de bronce en forma de árbol, como la de quince luces del rey de Zhongshan: aquí, de siete."""
    x, z = sitio("arbol")
    cx, cz = sum(x) / 2, sum(z) / 2
    with metal.en(cx, 0, cz, 0.4):
        metal.torno("bronce", (0, 0, 0), [(0.0, 0.045), (0.165, 0.045), (0.19, 0.055), (0.192, 0.075), (0.16, 0.092), (0.08, 0.11), (0.045, 0.15), (0.032, 0.20)], 44)
        metal.torno("oro", (0, 0, 0), [(0.186, 0.056), (0.197, 0.060), (0.197, 0.070), (0.186, 0.075)], 44)
        pts, caras = FIERA
        for k in range(3):  # Tres tigres sostienen el pie.
            g = 2 * math.pi * k / 3
            with metal.en(0.135 * math.cos(g), 0, -0.135 * math.sin(g), g):
                malla(metal, "bronce", [(a * 0.85, b * 0.85, c * 0.85) for a, b, c in pts], caras)
        tubo(metal, "bronce", [(0, 0.18, 0), (0.012, 0.45, 0.006), (-0.012, 0.8, -0.006), (0.008, 1.12, 0.004), (0, 1.40, 0)], [0.032, 0.026, 0.022, 0.018, 0.014], 16, 8)
        ramas = [(0.42, 0.1, 0.36, 0.17), (0.62, 2.2, 0.35, 0.2), (0.80, 4.2, 0.34, 0.18), (0.96, 1.1, 0.28, 0.2), (1.08, 3.2, 0.27, 0.19), (1.18, 5.3, 0.22, 0.18)]
        platos = [(0, 1.40, 0)]
        for h, g, largo, sube in ramas:
            d = (math.cos(g), math.sin(g))
            f = lambda q, y: (d[0] * q, y, d[1] * q)
            tubo(metal, "bronce", [f(0.008, h), f(largo * 0.35, h - 0.035), f(largo * 0.78, h + 0.015), f(largo * 1.0, h + sube * 0.55), f(largo * 0.97, h + sube)], [0.016, 0.013, 0.011, 0.010, 0.010], 12, 6)
            # Un brote que se enrosca a media rama.
            tubo(metal, "bronce", [f(largo * 0.5, h - 0.012), f(largo * 0.62, h + 0.05), f(largo * 0.50, h + 0.085), f(largo * 0.43, h + 0.05), f(largo * 0.49, h + 0.035)], [0.007, 0.006, 0.005, 0.004, 0.003], 8, 5)
            platos.append(f(largo * 0.97, h + sube))
        for a, y, c in platos:
            metal.torno("bronce", (a, y, c), [(0.0, -0.006), (0.018, 0.0), (0.050, 0.012), (0.062, 0.030), (0.064, 0.044), (0.058, 0.045), (0.050, 0.026), (0.0, 0.017)], 30)
            metal.torno("oro", (a, y, c), [(0.0615, 0.028), (0.0655, 0.031), (0.0660, 0.040), (0.063, 0.043)], 30)
            metal.torno("bronce", (a, y + 0.016, c), [(0.006, 0.0), (0.0035, 0.018), (0.0, 0.026)], 8)
            llama(metal, (a, y + 0.034, c))
        # Un pájaro posado en una rama.
        pts, caras = AVE
        h, g, largo, sube = ramas[1]
        with metal.en(math.cos(g) * largo * 0.62, h + 0.004, math.sin(g) * largo * 0.62, -g + 0.5):
            malla(metal, "oro", [(a * 0.5, b * 0.5, c * 0.5) for a, b, c in pts], caras)


def candil(metal):
    """Lámpara de pie bajo, de un solo plato."""
    x, z = sitio("candil")
    c = (sum(x) / 2, 0, sum(z) / 2)
    metal.torno("bronce", c, [(0.0, 0.0), (0.10, 0.0), (0.10, 0.012), (0.075, 0.028), (0.03, 0.05), (0.017, 0.09), (0.016, 0.28), (0.027, 0.30), (0.027, 0.325), (0.016, 0.345), (0.017, 0.50), (0.04, 0.53), (0.10, 0.55), (0.112, 0.575), (0.113, 0.60), (0.105, 0.60), (0.098, 0.575), (0.0, 0.565)], 36)
    metal.torno("oro", c, [(0.1105, 0.578), (0.1145, 0.581), (0.1145, 0.594), (0.112, 0.597)], 36)
    llama(metal, (c[0], 0.575, c[2]), 1.15)


def incensario(obra, metal):
    """El ave con la anilla en el pico, sobre una bola calada y un pie cuadrado: como el de Yong, la capital anterior de Qin."""
    x, z = sitio("incensario")
    cx, cz = sum(x) / 2, sum(z) / 2
    canto(obra, "negro", (cx - 0.17, cx + 0.17), (0.17, 0.20), (cz - 0.17, cz + 0.17), 0.008)
    for s in (-1, 1):
        for t in (-1, 1):
            canto(obra, "laca", (cx + s * 0.13 - 0.017, cx + s * 0.13 + 0.017), (0, 0.175), (cz + t * 0.13 - 0.017, cz + t * 0.13 + 0.017), 0.006)
        franja(obra, NUBES, (cx, 0.184, cz + s * 0.1715), 0.33, 0.026, (0, 0, s))
        franja(obra, NUBES, (cx + s * 0.1715, 0.184, cz), 0.33, 0.026, (s, 0, 0))
    with metal.en(cx, 0.20, cz, 0.6):
        # Pie en tronco de pirámide, calado: aristas y travesaños.
        a, b, h = 0.092, 0.052, 0.10
        for s, t in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            tubo(metal, "bronce", [(s * a, 0, t * a), (s * (a + b) / 2, h / 2, t * (a + b) / 2), (s * b, h, t * b)], 0.0065, 8, 2)
        for q, y in ((a, 0.004), ((a + b) / 2, h / 2), (b, h)):
            for s in (-1, 1):
                canto(metal, "bronce", (-q, q), (y - 0.005, y + 0.005), (s * q - 0.005, s * q + 0.005), 0.002)
                canto(metal, "bronce", (s * q - 0.005, s * q + 0.005), (y - 0.005, y + 0.005), (-q, q), 0.002)
        for lado in range(4):
            with metal.en(0, 0, 0, lado * math.pi / 2):
                for k in range(-2, 3):
                    tubo(metal, "bronce", [(k * 0.034, 0.004, a), (k * 0.026 + 0.012, h / 2, (a + b) / 2), (k * 0.019, h, b)], 0.0032, 6, 4)
        metal.torno("bronce", (0, h, 0), [(0.056, 0.0), (0.018, 0.012), (0.011, 0.03), (0.017, 0.045), (0.024, 0.052)], 20)
        # La bola: dentro el fuego, y alrededor una red de ondas.
        r, y = 0.062, h + 0.105
        metal.torno("negro", (0, y, 0), [(0.0, -r * 0.88), (r * 0.62, -r * 0.62), (r * 0.88, 0.0), (r * 0.62, r * 0.62), (0.0, r * 0.88)], 20)
        for k in range(9):
            for s in (-1, 1):
                pts = []
                for q in np.linspace(-1.32, 1.32, 8):
                    g = 2 * math.pi * k / 9 + s * q * 0.75
                    pts.append((r * math.cos(q) * math.cos(g), y + r * math.sin(q), r * math.cos(q) * math.sin(g)))
                tubo(metal, "bronce", pts, 0.0032, 6, 2)
        for q in (-0.0, ):
            metal.torno("oro", (0, y, 0), [(r * 0.98, -0.005), (r * 1.05, -0.0035), (r * 1.05, 0.0035), (r * 0.98, 0.005)], 40)
        with metal.en(0, y + r * 0.92, 0):
            pts, caras = AVE
            malla(metal, "oro", pts, caras)
            p.aro(metal, "bronce", (0.090, 0.075, 0), 0.013, 0.0024, "z", 18, 6)


def apoyo(obra, metal, telas):
    """El apoyabrazos de quien se sienta en el suelo: un tablero curvo sobre dos pies, en hache."""
    x, z = sitio("apoyo")
    cx = sum(x) / 2
    n = max(8, round(18 * FINO))
    c = np.linspace(z[0], z[1], n + 1)
    y = [0.315 - 0.028 * math.sin(math.pi * k / n) for k in range(n + 1)]
    a, b, g = cx - 0.095, cx + 0.095, 0.022
    for (c0, y0), (c1, y1) in zip(zip(c, y), zip(c[1:], y[1:])):
        obra.cara("laca", [(a, y0, c0), (a, y1, c1), (b, y1, c1), (b, y0, c0)], [(0, c0), (0, c1), (0.16, c1), (0.16, c0)], True)
        obra.cara("negro", [(a, y0 - g, c0), (b, y0 - g, c0), (b, y1 - g, c1), (a, y1 - g, c1)], [(0, 0)] * 4, True)
        for q, s in ((a, -1), (b, 1)):
            pts = [(q, y0 - g, c0), (q, y1 - g, c1), (q, y1, c1), (q, y0, c0)]
            obra.cara("negro", pts if s < 0 else pts[::-1], [(0, 0)] * 4)
    for k, q in enumerate(z):
        s = 1 if k == 0 else -1
        canto(obra, "negro", (cx - 0.115, cx + 0.115), (0.0, 0.335), tramo(q, q + s * 0.026), 0.01)
        cuadro(obra, "c-bandas", (cx, 0.17, q - s * 0.0015), 0.20, 0.26, (0, 0, -s), (0.0, 1 - 1 / 6 + 0.006, 0.13, 0.994))
        canto(metal, "oro", (cx - 0.12, cx + 0.12), (0.0, 0.03), tramo(q - s * 0.004, q + s * 0.03), 0.008)
    x, z = sitio("asiento")
    estera(obra, telas, (cx - 0.22, x[1] + 0.14), (z[0] - 0.28, z[1] + 0.28), 0.013, "c-seda")
    cojin(telas, metal, (sum(x) / 2, 0.013, sum(z) / 2), 0.60, 0.60, 0.12, "c-seda", "c-carmin", -0.06)


def esteras(obra, metal, telas):
    """Las grandes cubren el suelo; encima, otra más fina con ribete ancho de brocado, sujeta por cuatro fieras de bronce."""
    x, z = sitio("estera")
    estera(obra, telas, x, z, 0.014, "c-jin", 0.13)
    pts, caras = FIERA
    for a, g in ((x[0] + 0.10, 0.5), (x[1] - 0.10, math.pi - 0.5)):
        for c, s in ((z[0] + 0.10, -1), (z[1] - 0.10, 1)):
            with metal.en(a, 0.016, c, g * s):
                malla(metal, "oro", pts, caras)


def figuras():
    """Las dos figuras que se repiten: una fiera echada, con la cabeza vuelta, y un ave de cola larga."""
    global FIERA, AVE
    cm = 0.01
    k = lambda *t: ((t[0] * cm, t[1] * cm, t[2] * cm), (t[3] * cm, t[4] * cm, t[5] * cm), t[6] if len(t) > 6 else 0)
    FIERA = bulto([
        k(-1.6, 2.0, 0, 3.4, 2.1, 2.2), k(1.8, 2.1, 0, 3.0, 2.2, 2.0), k(-3.6, 1.9, 0.4, 2.2, 2.2, 2.3), k(3.6, 3.4, 0.2, 1.7, 2.1, 1.5, -0.5),
        k(4.3, 5.0, 0.5, 1.75, 1.45, 1.5), k(5.6, 4.6, 0.8, 1.25, 0.85, 0.95), k(3.7, 6.3, 1.4, 0.55, 0.8, 0.4), k(3.7, 6.3, -0.5, 0.55, 0.8, 0.4),
        k(3.4, 0.7, 1.7, 2.4, 0.75, 0.75), k(3.4, 0.7, -1.7, 2.4, 0.75, 0.75), k(-2.6, 0.9, 2.2, 2.2, 0.9, 0.9), k(-2.6, 0.9, -2.2, 2.2, 0.9, 0.9),
        k(-5.4, 1.0, 1.2, 1.1, 0.6, 0.9), k(-4.6, 0.9, 2.6, 1.3, 0.55, 0.55),
    ], 0.0042)
    AVE = bulto([
        k(0, 4.2, 0, 3.2, 1.9, 1.7, 0.35), k(1.9, 5.6, 0, 1.3, 1.8, 1.0, -0.3), k(3.0, 7.4, 0, 0.9, 1.7, 0.8, -0.35), k(4.0, 9.0, 0, 1.25, 1.0, 0.9),
        k(5.4, 8.8, 0, 1.2, 0.4, 0.4, -0.15), k(3.0, 10.2, 0, 1.0, 0.45, 0.3, -0.6), k(2.0, 10.4, 0, 1.0, 0.35, 0.3, -0.2),
        k(-2.8, 5.2, 0, 2.6, 0.9, 0.9, -0.5), k(-5.0, 7.0, 0, 2.2, 0.7, 0.8, -0.8), k(-6.0, 9.2, 0, 1.4, 0.65, 0.9, -1.2), k(-5.0, 10.6, 0, 1.2, 0.6, 0.7, 0.4),
        k(-1.0, 5.0, 1.7, 2.6, 1.2, 0.45, -0.35), k(-1.0, 5.0, -1.7, 2.6, 1.2, 0.45, -0.35), k(-3.0, 6.0, 1.9, 1.7, 0.7, 0.35, -0.5), k(-3.0, 6.0, -1.9, 1.7, 0.7, 0.35, -0.5),
        k(0.4, 1.8, 0.7, 0.45, 1.9, 0.45), k(0.4, 1.8, -0.7, 0.45, 1.9, 0.45), k(0.9, 0.3, 0.7, 0.9, 0.35, 0.5), k(0.9, 0.3, -0.7, 0.9, 0.35, 0.5),
    ], 0.0038)
    print("FIERA", len(FIERA[1]), np.ptp(np.array(FIERA[0]), 0).round(3), "AVE", len(AVE[1]), np.ptp(np.array(AVE[0]), 0).round(3))


# --- Todo junto --------------------------------------------------------------------------


def construir(sin_telas=False):
    figuras()
    caja, celosias, cosas, telas, metal = (Taller(n) for n in ("cuarto", "celosia-cuarto", "cosas-cuarto", "telas-cuarto", "metal-cuarto"))
    paredes(caja, metal)
    suelo_y_techo(caja, metal)
    fachada(caja, celosias, metal)
    esteras(cosas, metal, telas)
    if sin_telas:
        global caer
        caer = lambda puntos, *_, **__: np.array(puntos)
    cama(cosas, metal, telas)
    dosel(cosas, metal, telas)
    biombo(cosas, metal)
    percha(cosas, metal, telas)
    tocador(cosas, metal, telas)
    citara(cosas, metal, telas)
    cojin_citara(metal, telas)
    arcon(cosas, metal)
    brasero(cosas, metal)
    arbol(cosas, metal)
    candil(metal)
    incensario(cosas, metal)
    apoyo(cosas, metal, telas)
    return caja, celosias, cosas, telas, metal


# Desde dónde entra la luz: como en src/luz.ts, el sol nunca entra ni rasante ni a plomo.
def por_donde(sol):
    x, y, z = Vector(sol).normalized()
    rumbo = max(-0.8, min(0.8, math.atan2(x, z)))
    alto = max(math.radians(20), min(math.radians(36), math.asin(y)))
    return [math.sin(rumbo) * math.cos(alto), math.sin(alto), math.cos(rumbo) * math.cos(alto)]


def alrededores(mats):
    """Lo de fuera que da luz: el suelo del porche y el patio. El porche no lleva techo: el juego hace como si entrara el sol."""
    obra = p.Obra("fuera")
    z = OZ - FUERA
    obra.caja("ladrillo", (OX - 12, OX + 12), (SUELO - 0.02, SUELO), (z, z + 2.5), sin=("y-",))
    obra.caja("tierra", (OX - 60, OX + 60), (-0.02, 0), (z + 2.5, z + 70), sin=("y-",))
    # Por los lados y por arriba, macizo: que no se cuele el cielo.
    obra.caja("tapial", (OX + A0 - 3, OX + A1 + 3), (4.5, 4.9), (OZ - FONDO - 1, z))
    for x in ((OX + A0 - 3, OX + A0 - 0.08), (OX + A1 + 0.08, OX + A1 + 3)):
        obra.caja("tapial", x, (0, 4.9), (OZ - FONDO - 1, z))
    obra.caja("tapial", (OX + A0 - 3, OX + A1 + 3), (0, 4.9), (OZ - FONDO - 2, OZ - FONDO - 0.06))
    obra.caja("tapial", (OX + A0 - 3, OX + A1 + 3), (0, SUELO - 0.04), (OZ - FONDO - 1, z))
    return obra.objeto(mats)


def desplegar(objetos):
    """Como en el palacio, pero cada cara de un paño va en una sola pieza: troceado por sus pliegues, los trozos menores que un punto salían negros."""
    bpy.ops.object.select_all(action="DESELECT")
    for o in objetos:
        capa = o.data.uv_layers.get("Luz") or o.data.uv_layers.new(name="Luz")
        o.data.uv_layers.active = capa
        o.select_set(True)
        tela = o.data.attributes.get("tela")
        # También puntos y aristas: si no, al entrar a editar volvía a elegir los paños y los troceaba.
        o.data.vertices.foreach_set("select", [False] * len(o.data.vertices))
        o.data.edges.foreach_set("select", [False] * len(o.data.edges))
        o.data.polygons.foreach_set("select", [not (tela and tela.data[k].value) for k in range(len(o.data.polygons))])
    bpy.context.scene.tool_settings.mesh_select_mode = (False, False, True)
    bpy.context.view_layer.objects.active = objetos[0]
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_mode(type="FACE")
    bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=0.0, scale_to_bounds=False)
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.average_islands_scale()
    bpy.ops.uv.pack_islands(rotate=True, margin_method="FRACTION", margin=0.0012)
    bpy.ops.object.mode_set(mode="OBJECT")
    sitios = []
    for o in objetos:
        if tela := o.data.attributes.get("tela"):
            suya = np.empty(len(o.data.polygons), np.int32)
            tela.data.foreach_get("value", suya)
            cuantas = np.empty(len(o.data.polygons), np.int32)
            o.data.polygons.foreach_get("loop_total", cuantas)
            uv = np.empty(len(o.data.loops) * 2, np.float32)
            o.data.uv_layers["Luz"].data.foreach_get("uv", uv)
            sitios.append(uv.reshape(-1, 2)[np.repeat(suya, cuantas) > 0])
            o.data.attributes.remove(o.data.attributes["tela"])
    return np.concatenate(sitios)


def limpiar(luz, sitios):
    """Quita las motas negras de los paños: puntos que caen justo donde un pliegue toca a otro."""
    lado = len(luz)
    pano = np.zeros((lado, lado), bool)
    x, y = (np.clip((sitios[:, k] * lado).astype(int), 0, lado - 1) for k in (0, 1))
    pano[y, x] = True
    junto = lambda m: sum(np.roll(m, (i, j), (0, 1)).astype(np.float32) for i in (-1, 0, 1) for j in (-1, 0, 1))
    pano = junto(pano) > 0
    for _ in range(3):
        gris = luz.mean(2)
        vale = pano & (gris > 0)
        suma, peso = luz * vale[..., None], vale.astype(np.float32)
        for eje in (0, 1):
            suma, peso = (sum(np.roll(m, k, eje) for k in range(-4, 5)) for m in (suma, peso))
        media = suma / np.maximum(peso, 1)[..., None]
        mota = pano & (peso > 8) & (gris < 0.62 * media.mean(2))
        luz = np.where(mota[..., None], media, luz)
    return luz


def reducir(nombres, lado):
    for img in bpy.data.images:
        if img.name.split(".")[0] in nombres and max(img.size) > lado:
            k = lado / max(img.size)
            img.scale(round(img.size[0] * k), round(img.size[1] * k))


def retrato(ruta, ojo, mira, hora, mats):
    """Una foto rápida con Cycles, para juzgar formas y materiales sin abrir el juego."""
    escena = bpy.context.scene
    escena.render.engine = "CYCLES"
    p.usar_gpu(escena)
    escena.cycles.samples, escena.cycles.use_denoising = 96, True
    escena.render.resolution_x, escena.render.resolution_y = 1280, 853
    mundo = bpy.data.worlds.new("v")
    escena.world = mundo
    mundo.use_nodes = True
    mundo.node_tree.nodes["Background"].inputs["Color"].default_value = (0.75, 0.85, 1, 1)
    mundo.node_tree.nodes["Background"].inputs["Strength"].default_value = 1.6
    sol = bpy.data.lights.new("s", "SUN")
    sol.energy, sol.color, sol.angle = 9, hora["color"], 0.012
    o = bpy.data.objects.new("s", sol)
    d = Vector(por_donde(hora["sol"]))
    o.rotation_euler = Vector((d.x, -d.z, d.y)).to_track_quat("Z", "Y").to_euler()
    escena.collection.objects.link(o)
    for q in PLANO["llamas"]:
        l = bpy.data.lights.new("l", "POINT")
        l.energy, l.color, l.shadow_soft_size = 25, (1, 0.5, 0.18), 0.05
        w = bpy.data.objects.new("l", l)
        w.location = (q["x"], -q["z"], q["y"] + 0.2)
        escena.collection.objects.link(w)
    cam = bpy.data.cameras.new("c")
    cam.lens_unit, cam.angle, cam.clip_start = "FOV", math.radians(68), 0.02
    c = bpy.data.objects.new("c", cam)
    a = lambda q: Vector((OX + q[0], -(OZ - q[2]), SUELO + q[1]))
    c.location = a(ojo)
    c.rotation_euler = (a(mira) - a(ojo)).to_track_quat("-Z", "Y").to_euler()
    escena.collection.objects.link(c)
    escena.camera = c
    escena.view_settings.view_transform = "AgX"
    escena.view_settings.exposure = 0.9
    escena.render.filepath = os.path.abspath(ruta)
    bpy.ops.render.render(write_still=True)


def main():
    global FINO
    a = argparse.ArgumentParser()
    a.add_argument("--salida")
    a.add_argument("--calidad", choices=("alta", "normal"), default="alta")
    a.add_argument("--muestras", type=int, default=256)
    a.add_argument("--horas", nargs="+", default=[k for k, v in p.HORAS.items() if v["hornea"]])
    a.add_argument("--sin-telas", action="store_true")
    a.add_argument("--solo", choices=("cama", "delante", "lateral", "percha"), help="Deja caer solo esas telas y las guarda: así van varias a la vez.")
    a.add_argument("--ver")
    a.add_argument("--ojo", type=float, nargs=3, default=(-3.0, 1.62, 0.5))
    a.add_argument("--mira", type=float, nargs=3, default=(0.9, 0.85, 4.2))
    a.add_argument("--hora", default="manana")
    a.add_argument("--guarda")
    a.add_argument("--abre")
    args = a.parse_args(sys.argv[sys.argv.index("--") + 1 :])
    alta = args.calidad == "alta"
    FINO = 1.0 if alta else 0.5
    if args.abre:
        bpy.ops.wm.open_mainfile(filepath=os.path.abspath(args.abre))
        return retrato(args.ver, args.ojo, args.mira, p.HORAS[args.hora], None)
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    if args.solo:
        t = Taller("nada")
        return CORTINAS[args.solo]() if args.solo in CORTINAS else (figuras(), cama(t, t, t) if args.solo == "cama" else percha(t, t, t))
    mats = materiales()
    # Las tablas del suelo: la madera del palacio, lacada en oscuro.
    tabla = mats["madera"].copy()
    tabla.name = "c-tabla"
    mats["c-tabla"] = tabla
    p.TEXTURAS["estera"] = (0.3, 0.9)  # De cerca, la trama fina.
    p.TEXTURAS["c-tabla"] = p.TEXTURAS["madera"]
    objetos = [o.objeto(mats) for o in construir(args.sin_telas)]
    fuera = alrededores(mats)
    for o in objetos:
        print("MALLA", o.name, sum(len(f.vertices) - 2 for f in o.data.polygons))
    if args.guarda:
        bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(args.guarda))
    if args.ver:
        retrato(args.ver, args.ojo, args.mira, p.HORAS[args.hora], mats)
    if not args.salida:
        return
    os.makedirs(args.salida, exist_ok=True)
    caja, celosias, cosas, telas, metal = objetos
    con_mapa = [caja, cosas, telas]
    paños = desplegar(con_mapa)
    revelar = p.revelar
    p.revelar = lambda luz, tinte: revelar(limpiar(luz, paños), tinte)
    nombre = "cuarto-alta" if alta else "cuarto"
    args.mapa = 2048 if alta else 1024
    lamparas = [(q["x"], q["y"] + 0.12 - 1.5, q["z"], 0.55 if k == 0 else 0.25) for k, q in enumerate(PLANO["llamas"])]
    for h in args.horas:
        # De día, el ojo se hace a la penumbra: más claridad de fuera y las llamas, en poco.
        dia = h != "noche"
        hora = p.HORAS[h]
        p.HORAS[h] = {**hora, "sol": por_donde(hora["sol"]), "fuerza": hora["fuerza"] * (3 if dia else 1.5), "cielo": hora["cielo"] * (3 if dia else 1), "mapa": hora["mapa"] / (1.6 if dia else 1.15)}
        p.hornear_hora(h, con_mapa, [(*q, f * (0.4 if dia else 1)) for *q, f in lamparas], args, f"{nombre}-luz", bpy.app.tempdir)
    bpy.data.objects.remove(fuera)
    # El juego ya tiene los materiales del palacio: aquí viajan solo sus nombres, y con dibujo, los propios.
    for n, mat in mats.items():
        if n not in PROPIAS:
            for nodo in [q for q in mat.node_tree.nodes if q.type == "TEX_IMAGE"]:
                mat.node_tree.nodes.remove(nodo)
    if not alta:
        for img in bpy.data.images:
            if max(img.size) > 512:
                k = 512 / max(img.size)
                img.scale(round(img.size[0] * k), round(img.size[1] * k))
    p.exportar(objetos, os.path.join(args.salida, nombre + ".glb"))


if __name__ == "__main__":
    main()
