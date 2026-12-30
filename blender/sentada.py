"""La falda de Yun sentada sobre los talones: parte de public/modelos/yun.glb, la extiende por encima del cuerpo sentado y la deja caer con su peso.
Encima van la gasa, los cabos del lazo y las cuentas, cada punto pegado a la seda que tenía debajo de pie. No cambia el modelo: escribe
cada punto dos veces, de pie y sentado, para blender/sentada.mjs.
  blender -b --python blender/sentada.py -- --salida carpeta
"""
import argparse
import math
import os
import sys
from collections import defaultdict

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
COJIN = (0.58, 0.54, 0.12)  # Aplastado por ella.
HOLGURA = (0.04, 0.04, 0.018)  # Lo que la tela se separa de él, con sus cordones.
CADERA = (0.080, 0.232 + COJIN[2])  # Hondura y altura de la articulación, sentada. De pie, `DE_PIE`.
DE_PIE = (-0.018, 0.894)
MUSLO, CANILLA = 0.41, 0.415
CAE = 0.28  # Lo que se separa la tela del cuerpo por cada metro que cae.
ABRE = 1.3  # Lo que se abre el bajo en el suelo, en veces lo que mide.
FOTOGRAMAS = 80
SOBRE = ("gasa", "hilo", "lazo", "cuentas")
MONTA = 0.955  # Por encima de aquí todo va rígido con la cadera; hasta 5 cm más arriba, a medias.

BAJA = np.array((0.0, CADERA[0] - DE_PIE[0], CADERA[1] - DE_PIE[1]))
escena = None


def malla(nombre, puntos, caras):
    m = bpy.data.meshes.new(nombre)
    m.from_pydata([tuple(map(float, p)) for p in puntos], [], caras)
    o = bpy.data.objects.new(nombre, m)
    escena.collection.objects.link(o)
    return o


def choca(o, roce=5, fuera=0.006):
    bpy.context.view_layer.objects.active = o
    o.modifiers.new("choca", "COLLISION")
    o.collision.thickness_outer, o.collision.cloth_friction, o.collision.damping = fuera, roce, 0.6
    return o


def capsula(p, q, r0, r1):
    p, q, k = Vector(p), Vector(q), 20
    largo = (q - p).length
    perfil = [(r0 * math.cos(x), -r0 * math.sin(x)) for x in np.linspace(math.pi / 2, 0, 7)]
    perfil += [(r1 * math.cos(x), largo + r1 * math.sin(x)) for x in np.linspace(0, math.pi / 2, 7)]
    giro = (q - p).to_track_quat("Z", "Y")
    puntos = [p + giro @ Vector((max(r, 1e-4) * math.cos(a), max(r, 1e-4) * math.sin(a), z)) for r, z in perfil for a in np.linspace(0, 2 * math.pi, k, endpoint=False)]
    caras = [(a * k + b, a * k + (b + 1) % k, (a + 1) * k + (b + 1) % k, (a + 1) * k + b) for a in range(len(perfil) - 1) for b in range(k)]
    return choca(malla("cuerpo", puntos, caras))


def sentar_cuerpo():
    """Muslos, piernas, regazo, cadera y vientre, y el cojín debajo."""
    h, tobillo = np.array(CADERA), np.array((0.115, 0.045 + COJIN[2]))
    d = tobillo - h
    lejos = min(np.hypot(*d), MUSLO + CANILLA - 5e-4)
    ang = math.atan2(d[1], d[0]) - math.acos(np.clip((MUSLO**2 + lejos**2 - CANILLA**2) / (2 * lejos * MUSLO), -1, 1))
    r = h + MUSLO * np.array((math.cos(ang), math.sin(ang)))
    piezas = []
    for s in (1, -1):
        piezas += [capsula((0.078 * s, *h), (0.105 * s, *r), 0.092, 0.066), capsula((0.105 * s, *r), (0.065 * s, *tobillo), 0.060, 0.045)]
    piezas += [
        capsula((0, h[0] - 0.05, h[1] + 0.005), (0, r[0] + 0.015, r[1] - 0.004), 0.082, 0.052),  # Entre muslo y muslo la tela no se hunde.
        capsula((-0.075, h[0] + 0.01, h[1] + 0.005), (0.075, h[0] + 0.01, h[1] + 0.005), 0.098, 0.098),
        capsula((0, h[0] - 0.008, h[1] + 0.09), (0, h[0] - 0.004, h[1] + 0.21), 0.108, 0.100),
    ]
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, -0.06, (COJIN[2] + HOLGURA[2]) / 2))
    cojin = bpy.context.object
    cojin.dimensions = [a + b for a, b in zip(COJIN, HOLGURA)]
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    b = cojin.modifiers.new("canto", "BEVEL")
    b.width, b.segments, b.limit_method = 0.045, 4, "NONE"
    bpy.ops.object.modifier_apply(modifier="canto")
    piezas.append(choca(cojin, 8))
    bpy.ops.mesh.primitive_plane_add(size=6)
    choca(bpy.context.object, 12, 0.003)
    bpy.context.view_layer.update()
    return piezas


def pieza(ropa, nombre):
    """Una prenda del modelo, con los puntos repetidos en uno."""
    m = ropa.data
    cual = [x.name.split(".")[0] for x in m.materials].index(nombre)
    co = np.empty(len(m.vertices) * 3, np.float32)
    m.vertices.foreach_get("co", co)
    P = co.reshape(-1, 3).astype(float)
    caras = [tuple(p.vertices) for p in m.polygons if p.material_index == cual]
    usa = np.unique([k for f in caras for k in f])
    _, prim, inv = np.unique(np.round(P[usa] * 5000).astype(int), axis=0, return_index=True, return_inverse=True)
    de = dict(zip(usa, inv.ravel()))
    F = [t for t in ([int(de[k]) for k in f] for f in caras) if len(set(t)) == 3]
    return P[usa], inv.ravel(), P[usa][prim], F


def rumbos(Q, F):
    """El rumbo de cada punto alrededor del talle siguiendo la tela, repartido entre las dos orillas: por su sitio, en los pliegues se cruzaba."""
    ang, z = np.arctan2(Q[:, 1], Q[:, 0]), Q[:, 2]
    lados = defaultdict(int)
    for t in F:
        for i in range(3):
            lados[tuple(sorted((t[i], t[(i + 1) % 3])))] += 1
    orilla = defaultdict(list)
    for (a, b), n in lados.items():
        if n == 1:
            orilla[a].append(b)
            orilla[b].append(a)
    vueltas, vistos = [], set()
    for k in orilla:
        if k in vistos:
            continue
        v = [k]
        vistos.add(k)
        while sig := [x for x in orilla[v[-1]] if x not in vistos]:
            v.append(sig[0])
            vistos.add(sig[0])
        vueltas.append(v)
    vueltas = sorted((v for v in vueltas if len(v) > 60), key=lambda v: z[v].mean())
    bajo, cinta = vueltas[0], vueltas[-1]

    def fase(v):
        p = Q[v]
        l = np.r_[0, np.cumsum(np.linalg.norm(np.diff(np.r_[p, p[:1]], axis=0), axis=1))]
        f = 2 * math.pi * l[:-1] / l[-1]
        if np.sum(np.sin(np.diff(ang[v]))) < 0:
            f = -f
        return f + np.angle(np.exp(1j * (ang[v] - f)).mean()), l[-1]

    f_cinta, _ = fase(cinta)
    f_bajo, mide = fase(bajo)
    C = np.exp(1j * ang) * np.interp(-z, (-1.12, 0), (1, 2))
    C[cinta], C[bajo] = np.exp(1j * f_cinta), 2 * np.exp(1j * f_bajo)
    fijos = np.zeros(len(Q), bool)
    fijos[cinta] = fijos[bajo] = True
    e = np.array(list(lados))
    e = np.r_[e, e[:, ::-1]]
    n = np.maximum(np.bincount(e[:, 0], minlength=len(Q)), 1)
    antes, om, ro = C.copy(), 1.0, 0.9992  # Media de los vecinos, con la prisa de Chebyshev.
    for it in range(900):
        media = (np.bincount(e[:, 0], C[e[:, 1]].real, len(Q)) + 1j * np.bincount(e[:, 0], C[e[:, 1]].imag, len(Q))) / n
        om = 1.0 if it == 0 else 2 / (2 - ro * ro) if it == 1 else 4 / (4 - ro * ro * om)
        nueva = om * (media - antes) + antes
        nueva[fijos] = C[fijos]
        antes, C = C, nueva
    return np.angle(C), bajo, mide, e, n


def extender(Q, ang, bajo, mide, piezas, cama=None):
    """La falda ya extendida sobre ella: cada tira baja de saliente en saliente hasta el suelo y allí se abre. `cama`: la altura de otra cosa en que se posa."""
    arboles = [BVHTree.FromPolygons([o.matrix_world @ w.co for w in o.data.vertices], [tuple(p.vertices) for p in o.data.polygons]) for o in piezas]

    def alto(x, y, m=0.016):
        t = 0.004
        for dx, dy in ((0, 0), (m, 0), (-m, 0), (0, m), (0, -m)):
            for a in arboles:
                p = a.ray_cast(Vector((x + dx, y + dy, 3)), Vector((0, 0, -1)))[0]
                if p:
                    t = max(t, p.z)
        return t + 0.012

    z, rad, sitio = Q[:, 2], np.hypot(Q[:, 0], Q[:, 1]), np.arctan2(Q[:, 1], Q[:, 0])
    zs = np.linspace(1.0, 0.02, 50)
    rs = np.array([rad[abs(z - k) < 0.03].mean() for k in zs])
    largo = np.interp(-z, -zs, np.r_[0, np.cumsum(np.hypot(np.diff(zs), np.diff(rs)))]) + np.where(z < 0.045, np.maximum(0, rad - rs[-1]), 0)
    tiras, cintura, paso, piso, M = [], 1.0 + BAJA[2], 0.008, 0.012, 180
    for q in range(M):
        th = -math.pi + 2 * math.pi * q / M
        cerca = abs((sitio - th + math.pi) % (2 * math.pi) - math.pi) < 0.06
        r0 = rad[cerca & (abs(z - 1.0) < 0.03)].mean()
        R = np.arange(0, 1.1, paso)
        H = np.minimum([alto((r0 + k) * math.cos(th), (r0 + k) * math.sin(th) + BAJA[1]) for k in R], cintura - 0.004 - R * 0.05)
        H[0] = cintura
        puntos, k = [(0.0, cintura)], 0
        while True:
            saliente = max((((H[j] - puntos[-1][1]) / (R[j] - R[k]), j) for j in range(k + 1, len(R)) if H[j] > piso + 0.012), default=(-1e9, 0))
            if saliente[0] < -1 / CAE:
                fin = puntos[-1][0] + (puntos[-1][1] - piso) * CAE
                puntos += [(fin, piso), (fin + 2, piso)]
                break
            k = saliente[1]
            puntos.append((float(R[k]), float(H[k])))
        p = np.array(puntos)
        tiras.append((r0, p, np.r_[0, np.cumsum(np.hypot(*np.diff(p, axis=0).T))]))

    def aterriza(p):
        for (r, h), (_, sigue) in zip(p, p[1:]):
            if cama and h < cama + 0.035 and abs(sigue - h) < 0.03:
                return r
        return p[-2, 0]

    def en_suelo(p, l, x, k):
        c, fin = np.interp(x, l, p[:, 0]), aterriza(p)
        return float(fin + (c - fin) * k if c > fin else c)

    # En el suelo no puede abrirse más que lo que mide su bajo: lo que sobra se recoge en ondas grandes y desiguales.
    fondo, bajo_, alto_ = float(np.median(largo[bajo])), 0.02, 1.0
    for _ in range(20):
        k = (bajo_ + alto_) / 2
        r = np.array([r0 + en_suelo(p, l, fondo, k) for r0, p, l in tiras])
        a = np.linspace(-math.pi, math.pi, M, endpoint=False)
        v = np.c_[r * np.cos(a), r * np.sin(a)]
        if np.linalg.norm(np.diff(np.r_[v, v[:1]], axis=0), axis=1).sum() > mide * ABRE:
            alto_ = k
        else:
            bajo_ = k
    onda = lambda s, a: 0.02 * (1.2 + math.sin(26 * s + 2.2 * math.sin(2 * a + 0.7) + 1.3 * math.sin(5 * a)) + 0.7 * math.sin(9 * a + 3 * math.sin(2 * a)))
    ini, W = Q + BAJA, np.clip((z - MONTA) / 0.05, 0, 1)
    for i in np.nonzero(z < 1.0)[0]:
        u = (ang[i] + math.pi) / (2 * math.pi) * M
        r = h = 0.0
        for cual, peso in ((int(u) % M, 1 - u % 1), ((int(u) + 1) % M, u % 1)):
            r0, p, l = tiras[cual]
            r += peso * (r0 + en_suelo(p, l, largo[i], k))
            h += peso * (np.interp(largo[i], l, p[:, 1]) + (min(1, (largo[i] - l[-2]) / 0.05) * onda(largo[i], ang[i]) if largo[i] > l[-2] else 0))
        ini[i] = ini[i] * W[i] + np.array((r * math.cos(ang[i]), r * math.sin(ang[i]) + BAJA[1], h)) * (1 - W[i])
    return ini, W


def dejar_caer(Q, F, ini, W, fotogramas=FOTOGRAMAS):
    o = malla("falda", ini, F)
    fija = o.vertex_groups.new(name="fija")
    for i in np.nonzero(W)[0]:
        fija.add([int(i)], float(W[i]), "REPLACE")
    o.shape_key_add(name="ahora")
    base = o.shape_key_add(name="base")
    base.data.foreach_set("co", Q.astype(np.float32).ravel())
    base.value = 0
    c = o.modifiers.new("tela", "CLOTH")
    s, q = c.settings, c.collision_settings
    for k, v in dict(quality=9, mass=0.22, air_damping=4, tension_stiffness=22, compression_stiffness=22, shear_stiffness=8, bending_stiffness=3, tension_damping=8,
                     compression_damping=8, shear_damping=8, bending_damping=1.5, vertex_group_mass="fija", pin_stiffness=40, rest_shape_key=base).items():
        setattr(s, k, v)
    for k, v in dict(collision_quality=4, distance_min=0.005, use_self_collision=True, self_distance_min=0.004, self_friction=6).items():
        setattr(q, k, v)
    c.point_cache.frame_start, c.point_cache.frame_end = 1, fotogramas
    for f in range(1, fotogramas + 1):
        escena.frame_set(f)
    r = np.empty(len(Q) * 3, np.float32)
    o.evaluated_get(bpy.context.evaluated_depsgraph_get()).data.vertices.foreach_get("co", r)
    o.hide_render = True
    return r.reshape(-1, 3).astype(float)


def normales(P, F):
    F = np.array(F)
    n = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]])
    s = np.zeros_like(P)
    for k in range(3):
        np.add.at(s, F[:, k], n)
    return s / np.maximum(np.linalg.norm(s, axis=1, keepdims=True), 1e-12)


def suavizar(X, F, veces, cuanto=0.5):
    e = np.array(F)[:, [0, 1, 1, 2, 2, 0]].reshape(-1, 2)
    e = np.unique(np.r_[e, e[:, ::-1]], axis=0)
    n = np.maximum(np.bincount(e[:, 0], minlength=len(X)), 1)[:, None]
    for _ in range(veces):
        X = X + (np.c_[[np.bincount(e[:, 0], X[e[:, 1], k], len(X)) for k in range(3)]].T / n - X) * cuanto
    return X


def seguir(P, Q, F, R, minimo=None, mullida=0):
    """Cada punto de lo que va encima, sobre la misma seda que tenía debajo y a la misma distancia."""
    arbol = BVHTree.FromPolygons([Vector(q) for q in Q], F)
    nq, nr = normales(Q, F), suavizar(normales(R, F), F, mullida)
    salida = P + BAJA
    for i, p in enumerate(P):
        k = min(1.0, max(0.0, (1.005 - p[2]) / 0.05))
        if k == 0:
            continue
        q, _, cara, _ = arbol.find_nearest(Vector(p))
        t = F[cara]
        a, b, c = Q[t]
        u, v, w = b - a, c - a, np.array(q) - a
        uu, uv, vv, wu, wv = u @ u, u @ v, v @ v, w @ u, w @ v
        det = max(uu * vv - uv * uv, 1e-18)
        s, r = (vv * wu - uv * wv) / det, (uu * wv - uv * wu) / det
        pesos = np.array((1 - s - r, s, r))
        n0, n1 = pesos @ nq[t], pesos @ nr[t]
        lejos = (p - np.array(q)) @ (n0 / np.linalg.norm(n0))
        lejos = math.copysign(min(abs(lejos), 0.03), lejos)
        if minimo:  # La gasa, siempre por fuera: de pie, algún pliegue se le mete dentro y no se ve.
            lejos = max(minimo, abs(lejos))
        salida[i] = salida[i] * (1 - k) + (pesos @ R[t] + n1 / max(np.linalg.norm(n1), 1e-9) * lejos) * k
    return salida


def sacar(G, caras, R, F, aire=0.007, hondo=0.045, piso=0.010):
    """Saca la gasa de la seda allí donde la corta: entre punto y punto va recta, y en lo curvo se metía por dentro."""
    n, G, C = normales(R, F), G.copy(), np.array(caras)
    medios = np.array(F)
    P = np.r_[R, R[medios].mean(1)]  # Se mira en los puntos de la seda y en medio de sus caras.
    N = np.r_[n, n[medios].mean(1)]
    N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-9)
    mejor, menos = G, math.inf
    for vuelta in range(14):
        arbol = BVHTree.FromPolygons([Vector(g) for g in G], caras)
        empuja, cuantos, mal = np.zeros_like(G), np.zeros(len(G)), 0
        for p, d in zip(P, N):
            q, _, cara, lejos = arbol.ray_cast(Vector(p - d * hondo), Vector(d), hondo + aire)
            if q is None or lejos >= hondo + aire - 1e-5:
                continue
            falta = hondo + aire - lejos
            mal += falta > aire
            empuja[C[cara]] += d * falta
            cuantos[C[cara]] += 1
        if mal < menos:  # Entre pliegues muy juntos, a partir de cierto punto empeora.
            mejor, menos = G.copy(), mal
        G += empuja / np.maximum(cuantos, 1)[:, None]
        G[:, 2] = np.maximum(G[:, 2], piso)
        print("SACAR", vuelta, "cortes", mal) if vuelta in (0, 6, 13) else None
        if not mal and vuelta > 3:
            return G
    return mejor


def colgar(P, caras, Q, F, R):
    """Las cuentas, el jade y su borla: cada pieza va entera a su sitio sobre la seda, sin doblarse con ella."""
    padre = list(range(len(P)))

    def raiz(i):
        while padre[i] != i:
            padre[i] = padre[padre[i]]
            i = padre[i]
        return i

    for t in caras:
        for k in t[1:]:
            padre[raiz(k)] = raiz(t[0])
    grupos = defaultdict(list)
    for i in range(len(P)):
        grupos[raiz(i)].append(i)
    grupos = [np.array(g) for g in grupos.values()]
    c = np.array([P[g].mean(0) for g in grupos])
    paso = 0.015
    # De cada pieza, su centro, uno hacia abajo y otro hacia un lado: dicen cómo queda girada.
    en = [seguir(c + np.array(d), Q, F, R, 0.004) for d in ((0, 0, 0), (0, 0, -paso), (paso, 0, 0))]
    salida = P + BAJA
    for k, g in enumerate(grupos):
        if c[k, 2] > 1.0:
            continue
        baja = en[1][k] - en[0][k]
        baja /= np.linalg.norm(baja)
        lado = en[2][k] - en[0][k]
        lado -= baja * (lado @ baja)
        lado /= np.linalg.norm(lado)
        d = P[g] - c[k]
        fuera = np.cross(baja, lado)  # De pie: hacia abajo y hacia su izquierda dan hacia delante.
        salida[g] = en[0][k] + d[:, :1] * lado - d[:, 2:] * baja - d[:, 1:2] * fuera
    return salida


def vestir(ropa, todos, repite, Q, F, R, piso=0.010, plegada=False):
    """La falda ya caída, `R`, y todo lo que lleva encima: cada punto de pie, luego como ha quedado, y hacia dónde mira."""
    datos = {}
    for nombre in ("falda", *SOBRE):
        P, inv, unicos, caras = (todos, repite, Q, F) if nombre == "falda" else pieza(ropa, nombre)
        sentada = R if nombre == "falda" else colgar(unicos, caras, Q, F, R) if nombre == "cuentas" else seguir(unicos, Q, F, R, {"gasa": 0.012, "hilo": 0.013}.get(nombre))
        if nombre == "gasa" and plegada:  # En pliegues tan juntos, sacarla la llenaba de picos: va ceñida a la seda, y lisa.
            suelta = np.clip((1.0 - unicos[:, 2]) / 0.05, 0, 1)[:, None]
            cerca = seguir(unicos, Q, F, suavizar(R, F, 2), 0.013, 12)
            sentada = sentada * (1 - suelta) + suavizar(cerca, caras, 2) * suelta
            gasa = (unicos, caras, sentada)
        elif nombre == "gasa":
            suelta = unicos[:, 2] < 1.0
            sentada = np.where(suelta[:, None], sacar(sentada, caras, R, F, piso=piso), sentada)
            gasa = (unicos, caras, sentada)
        if nombre in ("hilo", "lazo"):  # Las costuras y los cabos, sobre la gasa ya en su sitio.
            sentada = seguir(unicos, *gasa, 0.001 if nombre == "hilo" else 0.018)
        datos[nombre] = np.c_[P, sentada[inv], normales(sentada, caras)[inv]].astype(np.float32)
        print("PIEZA", nombre, len(P), sentada.min(0).round(2), sentada.max(0).round(2))
    return datos


def guardar(carpeta, postura, datos):
    os.makedirs(carpeta, exist_ok=True)
    for nombre, d in datos.items():
        d.tofile(os.path.join(carpeta, f"{postura}-{nombre}.f32"))


def main():
    global escena
    ap = argparse.ArgumentParser()
    ap.add_argument("--salida", required=True)
    args = ap.parse_args(sys.argv[sys.argv.index("--") + 1:])
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=os.path.join(RAIZ, "public/modelos/yun.glb"))
    escena = bpy.context.scene
    ropa = bpy.data.objects["vestuario"]
    todos, repite, Q, F = pieza(ropa, "falda")
    piezas = sentar_cuerpo()
    ang, bajo, mide, e, n = rumbos(Q, F)
    ini, W = extender(Q, ang, bajo, mide, piezas)
    R = dejar_caer(Q, F, ini, W)
    for _ in range(2):
        media = np.c_[[np.bincount(e[:, 0], R[e[:, 1], k], len(R)) for k in range(3)]].T / n[:, None]
        R += (media - R) * 0.35 * (1 - W)[:, None]
    print("FALDA", len(Q), "caja", R.min(0).round(3), R.max(0).round(3))
    guardar(args.salida, "sentada", vestir(ropa, todos, repite, Q, F, R))


if __name__ == "__main__":
    main()
