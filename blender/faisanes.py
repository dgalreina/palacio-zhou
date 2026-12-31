"""La ropa de Mi Ying (referencias/furen-dibujo.png): túnica de una pieza en seda verde azulada con faisanes, de mangas en bolsa honda que se
cierran en un puño estrecho; cuello interior blanco, faja rojiza anudada con dos cabos y un solo colgante de jade. Se corta y se cose como la
de Yun (ropa.py), con otro patrón: la manga acaba en un anillo sujeto al antebrazo y va fruncida, y el bajo es más corto por delante y arrastra
por detrás. Se cose ya con las manos juntas, como en el dibujo: la manga cerrada no se enreda con la falda. Las telas, blender/texturas/miying.py."""
import math
import os

import bmesh
import bpy
import numpy as np
from mathutils import Quaternion, Vector

import animacion
import panos
import porte
import ropa
import sedas
import telas
import vestuario as v
from bordado import capas, imagen_datos, normales
from rostro import suave

H = v.H
CARPETA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "texturas")
TELA = 0.55  # Metros que cubre la muestra de la seda.
FRANJAS = {"rojo": (0, 160), "cinta": (160, 360), "faja": (360, 800), "marfil": (800, 984), "ocre": (984, 1024)}
ALTO = 1024
ANILLO = 0.044  # Radio de la boca de la manga, en el patrón.
PLIEGUES = 12  # Del fruncido del puño.
# Por dónde va el canto de la túnica, del cogote a la faja (lado izquierdo, el de encima).
CANTO = ((0, 0.050, 1.470), (0.046, 0.034, 1.480), (0.055, -0.012, 1.470), (0.040, -0.060, 1.432), (0.017, -0.093, 1.386),
         (-0.012, -0.112, 1.338), (-0.046, -0.130, 1.291), (-0.081, -0.128, 1.238), (-0.106, -0.120, 1.188), (-0.119, -0.110, 1.140))
# La izquierda va por delante y se cierra sobre la derecha, como en el dibujo.
MANOS = {
    "Left": ((0.052, -0.228, 1.026), Vector((0.10, -0.10, -1)), Vector((-0.68, -0.14, -0.70)).normalized()),
    "Right": ((-0.049, -0.194, 1.022), Vector((-0.10, -0.10, -1)), Vector((0.74, -0.16, -0.62)).normalized()),
}
JUNTOS = {"Index": 17, "Middle": 5, "Ring": -7, "Pinky": -16}
CIERRA = {"Left": (10, 20, 8), "Right": (24, 36, 20)}  # Lo que se dobla de más cada falange.


def medidas():
    ropa.ajustar(CUELGA=((0.165, 0.300), (0.205, 0.270), (0.26, 0.290), (0.34, 0.345), (0.42, 0.365), (0.47, 0.335), (0.51, 0.22), (0.54, 0.08)),
                 SUBE=0.042, CINTURA=1.110, FALDA_ALTA=1.122, CADENAS=(0.29, 0.37, 0.44, 0.50), FAJA_ALTA=1.164, FAJA_BAJA=1.102,
                 FILO=CANTO, PUNO=0.545, RECOGE=0.26, pesos_tunica=pesos_tunica)
    sedas.DAMASCO = panos.DAMASCO = TELA
    ropa.PASO = 0.0085


SERIE = ropa.pesos_tunica


def pesos_tunica(x, t):
    """Los de siempre, pero la boca de la manga va cosida al puño: ahí no cuelga."""
    # Junto a la faja, el costado va con el talle: al correr, el brazo se llevaba la seda por encima de ella.
    x -= math.copysign(0.065 * v.suave(0.45, 0.80, abs(t)) * v.suave(0.26, 0.18, abs(x)) * v.suave(0.0, 0.08, abs(x)), x)
    pesos = SERIE(x, t)
    boca = v.suave(ropa.PUNO - 0.050, ropa.PUNO - 0.006, abs(x))
    if boca <= 0:
        return pesos
    lado = "Left" if x > 0 else "Right"
    pesos = {h: p * (1 - boca) for h, p in pesos.items()}
    pesos[f"{lado}ForeArm"] = pesos.get(f"{lado}ForeArm", 0) + boca
    return pesos


def erguida(rig):
    """De pie, derecha y casi inmóvil, como en su dibujo: respira, y apenas mueve la cabeza."""
    de_serie = animacion.quieta(rig, animacion.JUNTA)

    def pose_en(a):
        giros, _ = de_serie(a)
        aire, mira = math.sin(3 * a), math.sin(a - 0.8) + 0.4 * math.sin(2 * a + 1.1)
        X, Y, Z = animacion.X, animacion.Y, animacion.Z
        giros["Spine1"] = animacion.girar(rig, "Spine1", (X, -0.6 * aire))
        giros["Spine2"] = animacion.girar(rig, "Spine2", (X, -0.6 * aire))
        giros["Neck"] = animacion.girar(rig, "Neck", (X, 0.6 * aire), (Z, 0.6 * mira))
        giros["Head"] = animacion.girar(rig, "Head", (X, 0.6 * aire + 0.5 * math.sin(2 * a)), (Z, 1.6 * mira), (Y, 0.4 * math.sin(a)))
        return giros, Vector((0.003 * math.sin(a + 0.6), 0, 0))

    return pose_en


def abrazar(rig, postura):
    """Los dedos de una mano, cerrados sobre la otra."""
    b = rig.data.bones
    for lado, grados in CIERRA.items():
        sitio = lambda d: b[f"{H}{lado}Hand{d}"].head_local
        eje = (sitio("Pinky1") - sitio("Index1")).normalized()
        for dedo in ("Index", "Middle", "Ring", "Pinky"):
            largo = (sitio(f"{dedo}3") - sitio(f"{dedo}1")).normalized()
            signo = math.copysign(1, eje.cross(largo).dot(sitio("Thumb3") - sitio("Index1")))
            for k, g in zip((1, 2, 3), grados):
                nombre = f"{lado}Hand{dedo}{k}"
                postura[nombre] = postura[nombre] @ animacion.girar(rig, nombre, (eje, signo * g))
            nombre = f"{lado}Hand{dedo}1"  # Y juntos, sin abanico.
            postura[nombre] = animacion.girar(rig, nombre, (largo.cross(eje).normalized(), JUNTOS[dedo])) @ postura[nombre]
    return postura


MIRA = 4.0  # Grados que baja la cabeza.


def animar(rig):
    """Las de Yun, que son el mismo cuerpo y las mismas manos juntas, pero la ropa se cose ya con ellas así."""
    bpy.context.scene.render.fps = animacion.FPS
    juntas = abrazar(rig, animacion.recoger_manos(rig, MANOS, junta=0.75, relajada=True, codos=porte.CODOS))
    sueltas = porte.cerrar(rig, animacion.recoger_manos(rig, porte.SUELTAS, junta=0.75, relajada=True, codos=porte.CODOS))
    def baja(pose):  # La barbilla algo recogida, como en el dibujo: así el cuello no se ve largo.
        def otra(a):
            giros, sitio = pose(a)
            for n, g in (("Neck", 1.5), ("Head", MIRA)):
                giros[n] = animacion.girar(rig, n, (animacion.X, g)) @ giros[n] if n in giros else animacion.girar(rig, n, (animacion.X, g))
            return giros, sitio
        return otra
    acciones = [
        animacion.accion(rig, "Andar", 0.93, baja(porte.andar(rig, juntas)), juntas),
        animacion.accion(rig, "Correr", 0.73, porte.correr(rig, sueltas), sueltas),
        animacion.accion(rig, "Reposo", 12.0, baja(erguida(rig)), juntas),
        animacion.accion(rig, "Vestirse", 0.2, animacion.quieta(rig, animacion.JUNTA), juntas),
    ]
    return {a.name: a for a in acciones}


# --- Telas --------------------------------------------------------------------
def leer(nombre):
    """En color lineal, con la fila 0 abajo, y su transparencia."""
    img = bpy.data.images.load(os.path.join(CARPETA, nombre + ".webp"))
    ancho, alto = img.size
    p = np.empty(ancho * alto * 4, np.float32)
    img.pixels.foreach_get(p)
    bpy.data.images.remove(img)
    p = p.reshape(alto, ancho, 4)
    c = p[..., :3]
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4).astype(np.float32), p[..., 3]


SEDA_TONO, FAJA_TONO = np.array((0.95, 0.98, 1.05), np.float32), np.array((0.80, 1.05, 1.10), np.float32)
VIVA = 1.12  # Cuánto se aviva el color de la seda: al sol del juego se quedaba en gris.
MARFIL, OCRE = np.array((0.86, 0.80, 0.73)), np.array((0.105, 0.066, 0.036))


def material(nombre, color, altura, fuerza, rugosidad, alfa=None):
    mat = v.material(nombre, v.imagen(nombre, color.astype(np.float32), alfa), 0.6, alfa=alfa is not None)
    capas(mat, imagen_datos(nombre + "-relieve", normales(altura.astype(np.float32), fuerza).astype(np.float32)),
          imagen_datos(nombre + "-datos", np.dstack([np.ones_like(rugosidad), rugosidad, np.zeros_like(rugosidad)]).astype(np.float32)))
    return mat


def difuminar(a, n, veces=2):
    for _ in range(veces):
        for eje in (0, 1):
            c = np.cumsum(np.concatenate([np.repeat(a.take([0], eje), n + 1, eje), a, np.repeat(a.take([-1], eje), n, eje)], eje), eje)
            m = a.shape[eje]
            a = (c.take(np.arange(2 * n + 1, 2 * n + 1 + m), eje) - c.take(np.arange(0, m), eje)) / (2 * n + 1)
    return a


def materiales():
    salida = {}
    seda, _ = leer("miying-tela")
    h = panos.alza(seda)
    gris = seda.mean(-1, keepdims=True)
    seda = np.maximum(gris + (seda - gris) * VIVA, 0.002)
    calida = suave(1.2, 2.4, seda[..., 0] / np.maximum(seda[..., 2], 1e-4))[..., None]  # El ocre y el rojo de la muestra tiraban a amarillo y a naranja.
    seda = seda * (1 + calida * (np.array((0.86, 0.84, 0.95), np.float32) - 1))
    salida["seda"] = material("seda", np.clip(seda * SEDA_TONO, 0.003, 0.9), h * 1.2, 0.30, 0.76 - 0.08 * suave(1.0, 2.0, h))
    atlas = np.empty((ALTO, 1536, 3), np.float32)
    faja, _ = leer("miying-faja")
    atlas[:800] = faja * FAJA_TONO
    marfil = panos.encoger(leer("yun-marfil")[0], 768, 384)
    marfil = np.tile(marfil / np.median(marfil, axis=(0, 1)), (1, 2, 1))
    atlas[800:984] = MARFIL * (1 + 0.25 * (marfil[:184] - 1))
    atlas[984:] = OCRE * (1 + 1.2 * (marfil[200:240] - 1))
    h = np.ones(atlas.shape[:2], np.float32)
    for a, b in FRANJAS.values():
        h[a:b] = panos.alza(atlas[a:b])
    rug = np.full(h.shape, 0.80, np.float32)
    salida["brocado"] = material("brocado", np.clip(atlas, 0.003, 0.92), h * 1.6, 0.6, rug)
    c, alfa = leer("miying-jade")
    luz, dentro = c.mean(-1), alfa > 0.5
    piedra = suave(0.30, 0.42, luz) * suave(0.35, 0.20, (c[..., 0] - c[..., 2]) / np.maximum(c[..., 0], 0.02))
    media = [np.bincount(np.zeros(dentro.sum(), int), c[..., k][dentro])[0] / dentro.sum() for k in range(3)]
    c = np.where(dentro[..., None], c, np.array(media))
    salida["jade"] = material("jade", np.clip(c, 0.003, 0.9), difuminar(luz, 1) * 3, 0.6, 0.72 - 0.42 * piedra, alfa.astype(np.float32))
    salida["cuentas"] = v.material("cuentas", None, 0.34, (1, 1, 1))
    salida["zapato"] = v.material("zapato", None, 0.6, (1, 1, 1))
    for mat in salida.values():
        sedas.teñible(mat)
    salida["falda"], salida["lazo"] = salida["seda"].copy(), salida["brocado"].copy()
    salida["falda"].name, salida["lazo"].name = "falda", "lazo"
    return salida


def en(franja, k):
    a, b = FRANJAS[franja]
    return (a + 2 + (b - a - 4) * k) / ALTO


# --- La túnica ------------------------------------------------------------------
def patron(rig):
    """El de siempre, con la manga que acaba en un anillo alrededor del antebrazo."""
    largo, codo, muneca = ropa.PUNO, *(rig.pose.bones[f"{H}Left{n}"].head.copy() for n in ("ForeArm", "Hand"))
    puntos, caras, datos, filas, columnas = SERIE_PATRON(rig)
    for i, (x, t) in enumerate(datos):
        a, s = abs(x), 1 if x > 0 else -1
        k = v.suave(largo - 0.075, largo, a)
        if k <= 0:
            continue
        eje = codo.lerp(muneca, (a - codo.x) / (muneca.x - codo.x))
        r = ANILLO + 0.10 * (1 - k)
        meta = Vector((x, eje.y + r * math.sin(math.pi * t), eje.z + r * math.cos(math.pi * t)))
        puntos[i] = puntos[i].lerp(meta, k)
    return puntos, caras, datos, filas, columnas


SERIE_PATRON = ropa.patron
# La manga, de la sisa al puño (0 a 1), alrededor del brazo de verdad: cuánto cuelga por debajo de él y lo que se abre a los lados.
CUELGA = ((0.0, 0.0), (0.15, 0.010), (0.32, 0.026), (0.50, 0.054), (0.66, 0.076), (0.80, 0.072), (0.92, 0.038), (1.0, 0.0))
ABRE = ((0.0, 0.072), (0.15, 0.068), (0.32, 0.068), (0.50, 0.072), (0.66, 0.074), (0.80, 0.072), (0.92, 0.062), (1.0, 0.050))
BRAZO = 0.012  # Lo que se separa la tela, por arriba, de la piel del brazo en que se apoya.
NACE, HOLGADA, AIRE, TIESA, ALISA = 0.172, 0.0, 0.6, 9, 24  # Dónde empieza en el patrón, lo que le sobra de tela, el aire que lleva dentro, lo tiesa que es y las pasadas para alisarla.


def abombar(paño, final, sitio, cuerpo, puños, rig, pasos=44):
    """Al caer, la tela se quedaba en una manga corriente: se corta con la hechura de la del dibujo, pero alrededor del brazo, y se la suelta otra vez para
    que se apoye en el hombro, el brazo y el codo y cuelgue de ellos. Con la bolsa puesta a ojo, el brazo quedaba fuera y la manga parecía hueca."""
    dentro = telas.copia_en_postura(cuerpo, "brazo")
    piel = ropa.de_objetos(dentro)
    bpy.data.objects.remove(dentro, do_unlink=True)
    P = np.array(final)
    por = {}
    for i, (x, t, _) in enumerate(sitio):
        por.setdefault(round(x, 5), []).append((t, i))
    for s, lado in ((1, "Left"), (-1, "Right")):
        p = puños[lado]
        columnas = sorted((x for x in por if x * s > NACE), key=abs)
        centros = {x: P[[i for _, i in por[x]]].mean(0) for x in columnas}
        largo = ropa.PUNO - NACE
        cero, fin = Vector(centros[columnas[0]]), Vector(centros[columnas[-1]])
        hombro, codo = (rig.pose.bones[f"{H}{lado}{n}"].head.copy() for n in ("Arm", "ForeArm"))
        q = P[[i for _, i in por[columnas[0]]]] - np.array(cero)
        k = min(max((cero - hombro).dot(codo - hombro) / (codo - hombro).length_squared, 0.05), 0.5)
        camino, _ = v.curva([hombro.lerp(codo, k), hombro.lerp(codo, (1 + k) / 2), codo.lerp(hombro, 0.06), codo.lerp(p.muneca, 0.06), codo.lerp(p.muneca, 0.5), fin], 101)
        lejos = np.cumsum([0] + [(b - a).length for a, b in zip(camino, camino[1:])])
        ks = np.array([(abs(x) - NACE) / largo for x in columnas])
        C = np.array([[np.interp(q * lejos[-1], lejos, [c[e] for c in camino]) for e in range(3)] for q in ks])
        N = np.gradient(C, axis=0)
        N /= np.linalg.norm(N, axis=1, keepdims=True)
        for m, k in enumerate(ks):  # En la sisa, la vuelta de la manga mira hacia fuera.
            suyo = 1 - v.suave(0.0, 0.22, k)
            N[m] = N[m] * (1 - suyo) + np.array((s * 0.94, 0, -0.34)) * suyo
        for _ in range(12):
            N[1:-1] = (N[:-2] + 2 * N[1:-1] + N[2:]) / 4
        # Hacia dónde cae lo que sobra, y lo que abulta el brazo por el otro lado.
        E, alto = [], []
        for c, n in zip(C, N):
            n = Vector(n).normalized()
            g = Vector((0.10 * s, 0.14, -1))
            E.append((g - n * g.dot(n)).normalized())
            toca = piel.ray_cast(Vector(c), -E[-1], 0.10)[0]
            alto.append((toca - Vector(c)).length if toca else 0.040)
        for _ in range(8):
            E[1:-1] = [(a + b * 2 + c).normalized() for a, b, c in zip(E, E[1:], E[2:])]
        alto = np.convolve(np.pad(np.clip(alto, 0.020, 0.060), 3, mode="edge"), np.ones(7) / 7, "valid")
        cae = np.interp(ks, *zip(*CUELGA))
        giro = []
        ejes = []
        for x, n in zip(columnas, N):
            n = Vector(n).normalized()
            e1 = E[len(ejes)]
            e1 = (e1 - n * e1.dot(n)).normalized()
            e2 = n.cross(e1).normalized()
            ejes.append((e1, e2))
            # Hacia dónde mira el doblez de la manga: el mismo giro que traía al caer.
            q = P[[i for t, i in por[x]]] - centros[x]
            t = np.array([t for t, _ in por[x]])
            a = np.arctan2(q @ np.array(e2), q @ np.array(e1))
            giro.append([complex(np.exp(1j * (a - c * np.pi * t)).mean()) for c in (1, -1)])
        giro = np.array(giro)
        cual = int(np.abs(giro).mean(0).argmax())
        vuelve = (1, -1)[cual]
        g = np.unwrap(np.angle(giro[:, cual]))
        g = np.interp(ks, (0.05, 0.95), (np.median(g[:8]), np.median(g[-5:])))  # Repartido por igual: a saltos, la tela salía retorcida.
        print("GIRO", lado, vuelve, np.degrees(g[::8]).round(), "firme", np.abs(giro[:, cual]).min().round(2))
        r1, r2 = alto + BRAZO + cae, np.interp(ks, *zip(*ABRE))
        C = C + np.array([tuple(e) for e in E]) * cae[:, None]
        for q in (r1, r2):
            for _ in range(6):
                q[1:-1] = (q[:-2] + 2 * q[1:-1] + q[2:]) / 4
        for m, x in enumerate(columnas):
            k = v.suave(0, 0.14, ks[m]) * v.suave(1.0, 0.965, ks[m])
            e1, e2 = (np.array(e) for e in ejes[m])
            for t, i in por[x]:
                a = g[m] + np.pi * t * vuelve
                meta = C[m] + e1 * r1[m] * math.cos(a) + e2 * r2[m] * math.sin(a)
                P[i] = P[i] * (1 - k) + meta * k
    P = np.array([tuple(q) for q in ropa.alisar(paño.data, [Vector(q) for q in P], 4)])
    escena, malla = bpy.context.scene, paño.data
    for w, q in zip(malla.vertices, P):
        w.co = q
    prueba = paño.copy()
    prueba.data = malla.copy()
    prueba.parent = None
    prueba.modifiers.clear()
    prueba.vertex_groups.clear()
    escena.collection.objects.link(prueba)
    fijo, lleno = prueba.vertex_groups.new(name="fijo"), prueba.vertex_groups.new(name="lleno")
    for i, (x, _, _) in enumerate(sitio):
        a = abs(x)
        fijo.add([i], max(v.suave(0.240, 0.172, a) ** 1.5, v.suave(ropa.PUNO - 0.012, ropa.PUNO - 0.004, a)), "REPLACE")
        lleno.add([i], v.suave(0.24, 0.38, a), "REPLACE")
    maniqui = telas.copia_en_postura(cuerpo, "bulto")
    telas.obstaculo(maniqui, 0.004)
    maniqui.collision.cloth_friction = 3
    mod = prueba.modifiers.new("tela", "CLOTH")
    c = mod.settings
    c.quality, c.mass, c.air_damping = 7, 0.25, 1.5
    c.tension_stiffness = c.compression_stiffness = 20
    c.shear_stiffness, c.bending_stiffness = 12, TIESA
    c.vertex_group_mass, c.pin_stiffness = "fijo", 30
    c.vertex_group_shrink, c.shrink_min, c.shrink_max = "lleno", 0.0, -HOLGADA
    c.use_pressure, c.uniform_pressure_force, c.vertex_group_pressure = True, AIRE, "lleno"
    q = mod.collision_settings
    q.collision_quality, q.distance_min, q.use_self_collision, q.self_distance_min = 3, 0.004, True, 0.004
    mod.point_cache.frame_start, mod.point_cache.frame_end = 1, pasos
    antes = escena.frame_current
    for f in range(1, pasos + 1):
        escena.frame_set(f)
    queda = [w.co.copy() for w in prueba.evaluated_get(bpy.context.evaluated_depsgraph_get()).data.vertices]
    bpy.data.objects.remove(prueba, do_unlink=True)
    piel = ropa.de_objetos(maniqui)
    bpy.data.objects.remove(maniqui, do_unlink=True)
    escena.frame_set(antes)
    queda = np.array([tuple(q) for q in ropa.alisar(malla, queda, 8)])
    # Del hombro a la manga, en una sola curva: donde empieza la bolsa quedaba un escalón, como una hombrera.
    e = np.array([a.vertices[:] for a in malla.edges])
    cuantos = np.bincount(e.ravel(), minlength=len(queda))[:, None]
    k = np.array([v.suave(0.12, 0.165, abs(x)) * v.suave(0.36, 0.25, abs(x)) for x, _, _ in sitio])[:, None]
    baja = np.array([v.suave(0.17, 0.13, ropa.PUNO - abs(x)) * v.suave(0.015, 0.045, ropa.PUNO - abs(x)) for x, _, _ in sitio])[:, None]
    for _ in range(14):  # Y junto al puño, sin picos.
        suma = np.zeros_like(queda)
        np.add.at(suma, e[:, 0], queda[e[:, 1]])
        np.add.at(suma, e[:, 1], queda[e[:, 0]])
        queda += 0.6 * baja * (suma / cuantos - queda)
    hombro = [i for i, (x, _, _) in enumerate(sitio) if 0.06 < abs(x) < ropa.PUNO - 0.03]
    for vez in range(ALISA):
        suma = np.zeros_like(queda)
        np.add.at(suma, e[:, 0], queda[e[:, 1]])
        np.add.at(suma, e[:, 1], queda[e[:, 0]])
        queda += 0.6 * k * (suma / cuantos - queda)
        if vez % 10 == 9 or vez > ALISA - 4:
            for i in hombro:
                pie, normal, _, _ = piel.find_nearest(Vector(queda[i]))
                falta = 0.009 - (Vector(queda[i]) - pie).dot(normal)
                if 0 < falta < 0.05:
                    queda[i] += np.array(normal) * falta
    # La sangría del codo: ahí la tela se remetía en un canto vivo, que al sol salía como una boca negra.
    lejos = np.linalg.norm((queda * (np.sign(queda[:, :1]) * (1, 0, 0) + (0, 1, 1)) - (0.172, -0.105, 1.062)) / (0.050, 0.060, 0.050), axis=1)
    codo = np.exp(-lejos ** 4)[:, None]
    for _ in range(90):
        suma = np.zeros_like(queda)
        np.add.at(suma, e[:, 0], queda[e[:, 1]])
        np.add.at(suma, e[:, 1], queda[e[:, 0]])
        queda += 0.6 * codo * (suma / cuantos - queda)
    return apoyar([Vector(q) for q in enderezar(queda, sitio)], sitio, piel)


def apoyar(P, sitio, piel, holgura=0.007):
    """La manga, siempre por fuera del brazo: lo que lo roza se posa en él."""
    for vez in range(3):
        for i, (x, _, _) in enumerate(sitio):
            if 0.10 < abs(x) < ropa.PUNO - 0.012:
                pie, normal, _, _ = piel.find_nearest(P[i])
                falta = holgura - (P[i] - pie).dot(normal)
                if 0 < falta < 0.05:
                    P[i] = P[i] + normal * falta
    return P


def enderezar(P, sitio):
    """De frente, del hombro a la bolsa la manga baja derecha: donde acababa el hombro quedaba una muesca."""
    X = np.array([x for x, _, _ in sitio])
    zs = np.arange(1.06, 1.42, 0.01)
    for s in (1, -1):
        de = np.flatnonzero((X * s > 0.10) & (X * s < ropa.PUNO - 0.10))
        fuera = np.array([max((P[i, 0] * s for i in de if abs(P[i, 2] - z) < 0.012), default=0.0) for z in zs])
        recta = fuera.copy()
        for a in range(len(zs)):
            for b in range(a + 1, len(zs)):
                u = np.linspace(0, 1, b - a + 1)
                recta[a:b + 1] = np.maximum(recta[a:b + 1], fuera[a] * (1 - u) + fuera[b] * u)
        falta = np.convolve(np.pad(recta - fuera, 2, mode="edge"), np.ones(5) / 5, "valid")
        print("MUESCA", s, falta.max().round(4))
        for i in de:
            z = P[i, 2]
            if zs[0] < z < zs[-1]:
                borde = float(np.interp(z, zs, fuera))
                P[i, 0] += 0.35 * s * float(np.interp(z, zs, falta)) * v.suave(borde - 0.11, borde - 0.01, P[i, 0] * s)
    return P


def tunica(cuerpo, rig, postura, pasos=(50, 55)):
    """Como `ropa.tunica`, con la boca de la manga sujeta entera al antebrazo."""
    escena = bpy.context.scene
    guardada = rig.animation_data.action
    rig.animation_data.action = None
    cruz = ropa.pose_en_cruz(rig, postura)
    mueve = bpy.data.actions.new("vestirse")
    for nombre, q in cruz.items():
        rig.pose.bones[H + nombre].rotation_mode = "QUATERNION"
        rig.pose.bones[H + nombre].rotation_quaternion = q
    bpy.context.view_layer.update()
    muneca = rig.pose.bones[f"{H}LeftHand"].head.x
    ropa.PUNO = round(muneca - 0.078, 4)
    print("PATRON muñeca", round(muneca, 3), "boca", ropa.PUNO)
    puntos, caras, datos, filas, columnas = patron(rig)
    caras = [c for c in caras if not ropa.escote(*np.mean([datos[k] for k in c], axis=0))]
    bm = bmesh.new()
    capa = bm.verts.layers.float_vector.new("patron")
    vs = [bm.verts.new(p) for p in puntos]
    for w, (x, t) in zip(vs, datos):
        w[capa] = (x, t, 0)
    for c in caras:
        bm.faces.new([vs[k] for k in c])
    bmesh.ops.weld_verts(bm, targetmap={vs[j * filas + filas - 1]: vs[j * filas] for j in range(columnas) if abs(datos[j * filas][0]) > ropa.COSTADO})
    bmesh.ops.delete(bm, geom=[w for w in bm.verts if not w.link_faces], context="VERTS")
    malla = bpy.data.meshes.new("tunica")
    bm.to_mesh(malla)
    bm.free()
    malla.shade_smooth()
    fuera = sum((c.center - Vector((0, -0.028, 1.3))).dot(c.normal) * c.area for c in malla.polygons if abs(c.center.x) < 0.12)
    if fuera < 0:
        malla.flip_normals()
    paño = bpy.data.objects.new("tunica", malla)
    escena.collection.objects.link(paño)
    sitio = [d.vector.copy() for d in malla.attributes["patron"].data]
    grupo, huesos = paño.vertex_groups.new(name="sujeta"), {}
    for i, (x, t, _) in enumerate(sitio):
        a, lado = abs(x), "Left" if x > 0 else "Right"
        cintura = v.suave(0.94, 1.0, abs(t)) if a <= ropa.COSTADO + 0.01 else 0
        nuca = v.suave(0.080, 0.062, a) * v.suave(0.22, 0.10, abs(t))
        boca = v.suave(ropa.PUNO - 0.020, ropa.PUNO - 0.008, a)
        grupo.add([i], max(cintura, nuca, boca), "REPLACE")
        for nombre, peso in ((f"{lado}ForeArm", boca), ("Spine2", nuca), ("Spine", 1.0 - max(boca, nuca))):
            if peso > 0:
                huesos.setdefault(nombre, []).append((i, peso))
    for nombre, reparto in huesos.items():
        g = paño.vertex_groups.new(name=H + nombre)
        for i, peso in reparto:
            g.add([i], peso, "REPLACE")
    paño.parent = rig
    paño.modifiers.new("Armature", "ARMATURE").object = rig
    for w, m in zip(malla.vertices, telas.matrices(paño, rig)):
        w.co = m.inverted_safe() @ w.co
    ropa.bajar_brazos(rig, mueve, cruz, postura, pasos[0])
    maniqui = cuerpo.copy()
    maniqui.data = cuerpo.data.copy()
    escena.collection.objects.link(maniqui)
    telas.obstaculo(maniqui, 0.005)
    maniqui.collision.cloth_friction = 4
    mod = paño.modifiers.new("tela", "CLOTH")
    s = mod.settings
    s.quality, s.mass, s.air_damping = 7, 0.28, 1.0
    s.tension_stiffness = s.compression_stiffness = 18
    s.shear_stiffness, s.bending_stiffness = ropa.SESGO, 3.2
    s.tension_damping = s.compression_damping = 8
    s.vertex_group_mass, s.pin_stiffness = "sujeta", 25
    choque = mod.collision_settings
    choque.collision_quality, choque.distance_min = 3, 0.004
    choque.use_self_collision, choque.self_distance_min = True, 0.004
    fin = sum(pasos)
    mod.point_cache.frame_start, mod.point_cache.frame_end = 1, fin
    for f in range(1, fin + 1):
        escena.frame_set(f)
    dep = bpy.context.evaluated_depsgraph_get()
    final = ropa.alisar(malla, [w.co.copy() for w in paño.evaluated_get(dep).data.vertices], 3)
    bpy.data.objects.remove(maniqui, do_unlink=True)
    paño.modifiers.remove(mod)
    rig.animation_data.action = guardada
    bpy.data.actions.remove(mueve)
    escena.frame_set(0)
    bpy.context.view_layer.update()
    return paño, final, sitio


class Puño:
    """El antebrazo en su postura: `en(largo, giro, fuera)`, a `largo` metros de la muñeca hacia el codo."""

    def __init__(self, rig, piel, lado):
        codo, self.muneca = (rig.pose.bones[f"{H}{lado}{n}"].head.copy() for n in ("ForeArm", "Hand"))
        self.eje = (codo - self.muneca).normalized()
        self.a = self.eje.cross(Vector((0, 0, 1))).normalized()
        self.b = self.eje.cross(self.a).normalized()
        self.n, self.pasos = 48, np.linspace(-0.03, 0.12, 31)
        R = np.zeros((len(self.pasos), self.n))
        for i, l in enumerate(self.pasos):
            c = self.muneca + self.eje * float(l)
            for j in range(self.n):
                toca = piel.ray_cast(c, self.rumbo(j / self.n), 0.07)[0]
                R[i, j] = (toca - c).length if toca else 0.028
        f = np.fft.rfft(R, axis=1)
        f[:, 3:] = 0
        R = np.maximum(np.fft.irfft(f, self.n, axis=1), 0.015)
        for _ in range(6):
            R[1:-1] = (R[:-2] + 2 * R[1:-1] + R[2:]) / 4
        self.R = R

    def rumbo(self, u):
        return self.a * math.cos(2 * math.pi * u) + self.b * math.sin(2 * math.pi * u)

    def en(self, largo, u, fuera):
        i = float(np.interp(largo, self.pasos, range(len(self.pasos))))
        fila = self.R[int(i)] * (1 - i % 1) + self.R[min(int(i) + 1, len(self.R) - 1)] * (i % 1)
        r = float(np.interp(u % 1 * self.n, range(self.n + 1), [*fila, fila[0]]))
        return self.muneca + self.eje * largo + self.rumbo(u) * (r + fuera)

    def donde(self, p):
        q = p - self.muneca
        return q.dot(self.eje), math.atan2(q.dot(self.b), q.dot(self.a)) / (2 * math.pi) % 1


def plegar(malla, final, sitio):
    """Los pliegues largos que caen de la sisa: la tela, ya hinchada, quedaba lisa como un globo."""
    P = np.array([tuple(q) for q in final])
    por = {}
    for i, (x, t, _) in enumerate(sitio):
        por.setdefault(round(x, 5), []).append((t, i))
    azar = np.random.default_rng(21)
    for s in (1, -1):
        sitios, hondos, anchos = np.sort(azar.uniform(-1, 1, 11)), azar.uniform(0.6, 1.3, 11), azar.uniform(0.045, 0.085, 11)
        for x in [x for x in por if 0.130 < x * s < ropa.PUNO - 0.05]:
            a = abs(x)
            fuerza = 0.0085 * v.suave(0.130, 0.185, a) * (1 - 0.70 * v.suave(0.24, 0.42, a)) * v.suave(ropa.PUNO - 0.05, ropa.PUNO - 0.14, a)
            vuelta = sorted(por[x])
            ind, t = [i for _, i in vuelta], np.array([q for q, _ in vuelta])
            q = P[ind]
            if len(ind) < 8 or fuerza <= 0:
                continue
            d = np.gradient(q, axis=0)
            eje = np.cross(d, q - q.mean(0)).sum(0)
            n = np.cross(eje / np.linalg.norm(eje), d)
            n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
            if ((q - q.mean(0)) * n).sum() < 0:
                n = -n
            onda = np.zeros(len(t))
            for c, h, w in zip(sitios, hondos, anchos):  # Cada uno, un surco con el lomo a un lado, que se ladea según baja.
                u = ((t - c - 0.35 * (a - 0.2) * s * math.sin(9 * c)) + 1) % 2 - 1
                u = u / w
                onda += h * (1.5 * u * np.exp(-u * u) - 0.6 * np.exp(-(u * 1.6) ** 2))
            P[ind] = q + n * (onda * fuerza)[:, None]
    return [Vector(q) for q in P]


FIN_PUNO, HOLGURA = 0.012, 0.0125  # A cuánto de la muñeca acaba el puño, y lo que se separa de la piel.


def fruncir(malla, final, sitio, puños):
    """La boca de la manga, posada en el puño y recogida en pliegues que se abren hacia la bolsa."""
    P = np.array(final)
    xs = sorted({round(s[0], 5) for s in sitio})
    por = {}
    for i, (x, t, _) in enumerate(sitio):
        por.setdefault(round(x, 5), []).append((t, i))
    azar = np.random.default_rng(6)
    for s, lado in ((1, "Left"), (-1, "Right")):
        p = puños[lado]
        fases = np.cumsum(azar.uniform(0.6, 1.4, PLIEGUES))
        fases = fases / fases[-1]
        columnas = [x for x in xs if x * s > ropa.PUNO - 0.16]
        columnas = columnas if s > 0 else columnas[::-1]
        boca = p.donde(Vector(np.mean([P[i] for _, i in por[columnas[-1]]], axis=0)))[0]
        for x in columnas:
            falta = ropa.PUNO - abs(x)
            vuelta = sorted(por[x])
            ind = [i for _, i in vuelta]
            u = np.array([(t + 1) / 2 for t, _ in vuelta])
            k = np.interp(u, np.concatenate([[0], fases]), range(PLIEGUES + 1))
            onda = np.sin(2 * np.pi * k)
            q = P[ind]
            d = np.roll(q, -1, 0) - np.roll(q, 1, 0)
            centro = q.mean(0)
            n = np.cross(d, np.array(p.eje))
            n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
            if ((q - centro) * n).sum() < 0:
                n = -n
            fuerza = 0.0105 * v.suave(-0.004, 0.012, falta) * v.suave(0.15, 0.020, falta) + 0.0010
            q = q + n * (onda * fuerza)[:, None]
            pega = v.suave(0.026, 0.0, falta)
            if pega > 0:  # Se recoge hacia el puño.
                for m, i in enumerate(ind):
                    _, giro = p.donde(Vector(q[m]))
                    meta = p.en(boca + falta * 0.55, giro, HOLGURA - 0.0008 + 0.0016 * onda[m])
                    q[m] = q[m] * (1 - pega) + np.array(meta) * pega
            P[ind] = q
        p.boca = boca
        print("PUÑO", lado, "boca a", round(boca, 3), "de la muñeca")
    return [Vector(q) for q in np.array([tuple(q) for q in ropa.alisar(malla, [Vector(q) for q in P], 3)])]


def coser_puños(rig, puños, mats):
    piezas = []
    for lado, p in puños.items():
        pesos = lambda q, lado=lado: {f"{lado}ForeArm": 1}
        n = 48
        arriba, abajo = p.boca + 0.012, FIN_PUNO
        largo = arriba - abajo
        # El puño: un tubo de la misma tela, con su costura junto a la manga y el canto vuelto hacia dentro.
        corte = [(arriba - 0.001, HOLGURA - 0.0030), (arriba + 0.0014, HOLGURA + 0.0002), (arriba + 0.0006, HOLGURA + 0.0028)]  # El canto de arriba, doblado sobre el fruncido.
        corte += [(arriba - largo * k, HOLGURA + 0.0022 * (1 - k) + 0.0012 * math.sin(math.pi * k) + 0.0006 * math.sin(9 * k)) for k in np.linspace(0.02, 1, 12)]
        corte += [(abajo - 0.0012, HOLGURA - 0.0008), (abajo - 0.0008, HOLGURA - 0.0024), (abajo + 0.012, HOLGURA - 0.0030)]
        vuelta = 0.27
        tubo = [[p.en(l, j / n, f) for j in range(n)] for l, f in corte]
        piezas.append(ropa.puesta(f"puno-{lado}", rig, tubo, lambda i, j: (0.13 + j / n * vuelta / TELA, 0.3 - corte[i][0] / TELA), True, mats["seda"], pesos))
        # Y la manga blanca de debajo, que asoma.
        fuera, asoma = HOLGURA - 0.0046, FIN_PUNO - 0.020
        corte2 = [(abajo + 0.014, fuera), (abajo, fuera + 0.0004), (asoma + 0.007, fuera + 0.0008), (asoma, fuera + 0.0012), (asoma - 0.0010, fuera + 0.0004), (asoma - 0.0006, fuera - 0.0012), (asoma + 0.014, fuera - 0.0020)]
        blanco = [[p.en(l, j / n, f + 0.0005 * math.sin(2 * math.pi * 5 * j / n + 40 * l)) for j in range(n)] for l, f in corte2]
        piezas.append(ropa.puesta(f"puno-blanco-{lado}", rig, blanco, lambda i, j: (j / n * 0.8, en("marfil", 0.1 + 0.12 * i)), True, mats["brocado"], pesos))
    for o in piezas:
        hacia_fuera(o)
    return piezas


def hacia_fuera(o):
    """El derecho de un tubo, hacia fuera."""
    c = sum((w.co for w in o.data.vertices), Vector()) / len(o.data.vertices)
    n = len(o.data.polygons) // 3
    if sum((q.center - c).dot(q.normal) * q.area for q in list(o.data.polygons)[:n]) < 0:
        o.data.flip_normals()


# --- La falda --------------------------------------------------------------------
COLUMNAS, FILAS, NESGAS = 192, 70, 6
DELANTE, LADOS, DETRAS = 0.226, 0.385, 0.45  # Hasta dónde llega el bajo.


def falda(rig, cuerpo, maniqui, mat):
    """Cae de la cintura en tablas irregulares y abajo se abre; por delante no llega al suelo y por detrás arrastra."""
    azar = np.random.default_rng(12)
    arriba, bajo = ropa.FALDA_ALTA, 0.05
    tronco = sin_brazos(maniqui)
    arbol = ropa.de_objetos(tronco)
    bpy.data.objects.remove(tronco, do_unlink=True)
    talle = np.array(ropa.contorno(arbol, (1.055 + ropa.SUBE, 1.03 + ropa.SUBE), COLUMNAS, 0.006))
    th = 2 * np.pi * np.arange(COLUMNAS) / COLUMNAS
    cortes = np.cumsum(azar.uniform(0.55, 1.45, 19))
    cortes = np.concatenate([[0], cortes / cortes[-1] * 2 * np.pi])
    fase = np.interp(th, cortes, range(20)) * 2 * np.pi
    hondo = np.interp(th, cortes, [*(alturas := azar.uniform(0.6, 1.25, 19)), alturas[0]])
    onda = np.cos(fase) + 0.25 * np.cos(2 * fase + 0.7)
    atras = (1 - np.cos(th)) / 2
    vuelo = 0.270 + 0.045 * np.sin(th) ** 2 + 0.085 * atras ** 2
    puntos = []
    for i in range(FILAS):
        t = i / (FILAS - 1)
        r = talle + (vuelo - talle) * (0.85 * t + 0.15 * t * t)
        r = r + onda * hondo * (0.0035 + 0.021 * v.suave(0, 0.75, t))
        z = arriba - (arriba - bajo) * t
        puntos += [Vector((math.sin(a) * q, ropa.CENTRO_Y - math.cos(a) * q, z)) for a, q in zip(th, r)]
    nesga = COLUMNAS // NESGAS
    caras, uvs = [], []
    ancho = lambda i: 2 * math.pi * (0.125 + 0.22 * i / (FILAS - 1)) * 1.12 / COLUMNAS
    for i in range(FILAS - 1):
        for j in range(COLUMNAS):
            k = (j + 1) % COLUMNAS
            caras.append((i * COLUMNAS + j, i * COLUMNAS + k, (i + 1) * COLUMNAS + k, (i + 1) * COLUMNAS + j)[::-1])
            j2 = (j + nesga // 2) % COLUMNAS  # Una nesga entera, centrada, delante.
            uv = lambda i, d: (((j2 % nesga + d - nesga / 2) * ancho(i)) / TELA + 0.42 + (j2 // nesga) * 0.37, 0.93 - i * 1.07 / (FILAS - 1) / TELA)
            uvs.append((uv(i, 0), uv(i, 1), uv(i + 1, 1), uv(i + 1, 0))[::-1])
    o = v.crear("falda", rig, puntos, caras, uvs, [mat], [0] * len(caras), [{"Hips": 1}] * len(puntos))
    for m in list(o.modifiers):
        o.modifiers.remove(m)
    final = ropa.dejar_caer(o, [maniqui], [1.0 if i < 2 * COLUMNAS else 0.0 for i in range(len(puntos))], 45, bending_stiffness=6)
    final = perfilar(final)
    ropa.colocar(o, final, [ropa.pesos_falda(p) for p in final])
    return o


# Lo que se aparta la falda de su centro a cada altura: por delante, de lado y por detrás.
ANCHOS = ((0.05, 0.226, 0.290, 0.325), (0.16, 0.214, 0.280, 0.305), (0.30, 0.198, 0.250, 0.268), (0.50, 0.183, 0.215, 0.230), (0.80, 0.165, 0.190, 0.190), (0.95, 0.139, 0.152, 0.154), (1.03, 0.118, 0.131, 0.128), (1.07, 0.104, 0.113, 0.110))


# Las tablas que nacen en la faja: hacia dónde caen (grados desde delante, hacia su izquierda), lo hondas y lo anchas que son.
TABLAS = ((-124, 1.45, 8.0), (-152, 1.15, 7.0), (153, 1.15, 7.0), (123, 1.45, 8.0), (96, 1.05, 8.0), (70, 1.45, 8.5), (44, 1.15, 6.5),
          (-45, 1.15, 6.5), (-73, 1.45, 8.5), (-99, 1.05, 8.0))


def tablear(o):
    """Tablas que salen de debajo de la faja y se abren hasta la cola: sin ellas la falda era un cono liso."""
    p = np.array([w.co for w in o.data.vertices]).reshape(-1, COLUMNAS, 3)
    th = 360 * np.arange(COLUMNAS) / COLUMNAS
    dentro = np.linspace(0, 1, len(p))
    for fila, k in zip(p, dentro):
        x, y = fila[:, 0], fila[:, 1] - ropa.CENTRO_Y
        r = np.hypot(x, y)
        z = float(np.median(fila[:, 2]))
        hondo = 0.0065 * v.suave(1.112, 1.085, z) + 0.0135 * v.suave(1.06, 0.55, z) + 0.014 * v.suave(0.5, 0.1, z)
        onda = np.zeros(COLUMNAS)
        for i, (g, h, w) in enumerate(TABLAS):
            g += 3.5 * math.sin(2.2 * k + 1.7 * i)
            u = ((th - g + 180) % 360 - 180) / (w * (1 - 0.15 * k))
            lado = 1 if (g % 360) < 180 else -1  # El doblez mira hacia los costados.
            onda += h * (1.75 * lado * u * np.exp(-u * u) - 0.45 * np.exp(-(1.3 * u) ** 2))
        r2 = np.maximum(r + onda * hondo, 0.05)
        fila[:, 0], fila[:, 1] = x * r2 / r, ropa.CENTRO_Y + y * r2 / r
    for w, q in zip(o.data.vertices, p.reshape(-1, 3)):
        w.co = q
    o.data.update()


def perfilar(final):
    """Caída del todo se pegaba a las piernas y se doblaba sobre sí misma: se le devuelve la campana del dibujo, con sus tablas."""
    p = np.array([tuple(q) for q in final]).reshape(-1, COLUMNAS, 3)
    media = lambda q, n: sum(np.roll(q, k) for k in range(-n, n + 1)) / (2 * n + 1)
    zs, medidas_ = np.linspace(0, 1.12, 113), np.array(ANCHOS).T  # Sin esquinas entre una medida y otra.
    anchos = np.array([np.interp(zs, medidas_[0], q) for q in medidas_[1:]])
    for _ in range(60):
        anchos[:, 1:-1] = (anchos[:, :-2] + 2 * anchos[:, 1:-1] + anchos[:, 2:]) / 4
    th = 2 * np.pi * np.arange(COLUMNAS) / COLUMNAS
    pliegues = []
    for fila in p:
        z, x, y = fila[:, 2].mean(), fila[:, 0], fila[:, 1] - ropa.CENTRO_Y
        r = np.hypot(x, y)
        pliegues.append(media(r - media(r, 9), 1))
        f, s, d = (np.interp(z, zs, q) for q in anchos)
        meta = s * np.sin(th) ** 2 + np.where(np.cos(th) > 0, f, d) * np.cos(th) ** 2
        k = v.suave(1.085, 1.03, z)
        hondo = 0.0015 + 0.006 * v.suave(1.05, 0.45, z)  # Lo menudo, apenas: las tablas de verdad son las de `tablear`.
        nuevo = r * (1 - k) + (meta + hondo * np.tanh(1.6 * pliegues[-1] / hondo)) * k
        nuevo = np.minimum(nuevo, meta + hondo)  # En el costado, bajo la faja, hacía una esquina.
        corre = np.angle(np.exp(1j * (np.arctan2(x, -y) - th)))
        a = th + corre * (1 - k)
        fila[:, 0], fila[:, 1] = np.sin(a) * nuevo, ropa.CENTRO_Y - np.cos(a) * nuevo
        fila[:, 2] = fila[:, 2] * (1 - k) + z * k
    for _ in range(3):
        p[1:-1] = (p[:-2] + 2 * p[1:-1] + p[2:]) / 4
    return [Vector(q) for q in p.reshape(-1, 3)]


def abrir_bajo(o, desde=0.27):
    """De media pierna para abajo la falda se abre en curva y sus pliegues acaban en ondas sobre el suelo."""
    p = np.array([w.co for w in o.data.vertices]).reshape(-1, COLUMNAS, 3)
    filas = len(p)
    i0 = int(np.argmax(p[..., 2].mean(1) < desde))
    x, y = p[-1, :, 0], p[-1, :, 1] - ropa.CENTRO_Y
    r = np.hypot(x, y)
    a = 2 * np.pi * np.arange(COLUMNAS) / COLUMNAS  # Cada columna acaba en su rumbo: con el de la tela caída quedaban huecos.
    media = lambda q, n: sum(np.roll(q, k) for k in range(-n, n + 1)) / (2 * n + 1)
    pliegue = media(r, 3) - media(r, 13)
    pliegue = 0.045 * np.tanh(1.8 * pliegue / 0.045)
    lejos = lambda q: np.interp(np.abs((q + np.pi) % (2 * np.pi) - np.pi), np.radians((0, 28, 62, 90, 125, 155, 180)), (DELANTE, DELANTE + 0.02, LADOS - 0.05, LADOS + 0.01, LADOS + 0.035, DETRAS - 0.01, DETRAS))
    alcance = media(lejos(a), 6)
    delante = np.array([v.suave(0.68, 0.90, math.cos(q)) for q in a])
    fuera = np.stack([np.sin(a), -np.cos(a), np.zeros(COLUMNAS)], 1)
    fin = fuera * (alcance + pliegue * (1 - 0.5 * delante) + 0.012 * np.sin(7 * a + 0.8))[:, None] + (0, ropa.CENTRO_Y, 0)
    vuelta = 4  # Las últimas filas, el canto que se redondea y vuelve al suelo.
    grueso = 0.018 - 0.012 * delante
    fin[:, 2] = 0.034 + 0.024 * delante + 0.35 * np.maximum(pliegue + 0.010, 0) * (1 - delante)
    inicio = p[i0]
    largo = np.linalg.norm(fin - inicio, axis=1)[:, None]
    sale = p[i0] - p[i0 - 3]
    sale /= np.linalg.norm(sale, axis=1)[:, None]
    tumba = (1 - delante)[:, None]
    llega = fuera * (0.20 + 0.75 * tumba) - np.array((0, 0, 1)) * (0.98 - 0.78 * tumba)
    for i in range(i0, filas):
        u = min((i - i0) / (filas - 1 - vuelta - i0), 1)
        p[i] = ((2 * u**3 - 3 * u**2 + 1) * inicio + (u**3 - 2 * u**2 + u) * sale * largo * 1.05
                + (3 * u**2 - 2 * u**3) * fin + (u**3 - u**2) * llega * largo * (1.0 + 0.10 * tumba))
        g = max(i - (filas - 1 - vuelta), 0) / vuelta * 2.0
        p[i] += (fuera * math.sin(g) - np.array((0, 0, 1)) * (1 - math.cos(g))) * grueso[:, None]
    p[..., 2] = np.maximum(p[..., 2], 0.014)
    puntos = [Vector(q) for q in p.reshape(-1, 3)]
    ropa.colocar(o, puntos, [ropa.pesos_falda(q) for q in puntos])


def dobladillo(falda, rig, mat):
    """El canto del bajo, vuelto hacia dentro: se le ve el grueso."""
    n = len(falda.data.vertices)
    borde = [falda.data.vertices[n - COLUMNAS + j].co.copy() for j in range(COLUMNAS)]
    previa = [falda.data.vertices[n - 2 * COLUMNAS + j].co.copy() for j in range(COLUMNAS)]
    filas = []
    for k, baja in ((0, 0), (0.02, 0.0016), (0.12, 0.0030), (0.6, 0.0034), (1.4, 0.0036)):  # Por debajo de la seda, siguiéndola.
        fila = []
        for j, (b, q) in enumerate(zip(borde, previa)):
            sube = q - b
            lado = borde[(j + 1) % COLUMNAS] - borde[j - 1]
            n_ = lado.cross(sube).normalized()
            if n_.dot(Vector((b.x, b.y - ropa.CENTRO_Y, 0.2))) < 0:
                n_ = -n_
            p = b + sube * k - n_ * baja
            fila.append(Vector((p.x, p.y, max(p.z, 0.002))))
        filas.append(fila)
    o = ropa.puesta("falda-canto", rig, filas, lambda i, j: (j / COLUMNAS * 6, i * 0.01), True, mat, ropa.pesos_falda)
    if sum((c.center - Vector((0, ropa.CENTRO_Y, c.center.z))).dot(c.normal) for c in list(o.data.polygons)[:COLUMNAS]) < 0:
        o.data.flip_normals()
    return o


# --- Cuello, faja y colgante --------------------------------------------------------
def cuello(rig, maniqui, paño, radio, mats, cosido):
    """Cuello cruzado, el lado izquierdo por encima: la camisa blanca, de dos capas junto al cuello, y la banda de la misma tela con su vivo.
    `desde` y `hasta` miden lo que cada tira se aparta del canto hacia fuera, arriba y en el pecho."""
    piezas, n = [], 9
    corto = CANTO[:7]  # El lado de debajo se pierde bajo el de encima.
    tiras = []
    for lado, s, camino in (("R", -1, corto), ("L", 1, CANTO)):
        tiras += [(f"cuello-blanco-{lado}", s, camino, (-0.023, -0.015), (0.006, 0.000), 0.0016, "marfil", 7),
                  (f"cuello-filo-{lado}", s, camino, (-0.0110, -0.0085), (0.010, 0.010), 0.0032, "marfil", 6),
                  (f"cuello-banda-{lado}", s, camino, (0.0, 0.0), (0.042, 0.0465), 0.0044, None, 5),
                  (f"cuello-vivo-{lado}", s, camino, (0.0408, 0.0453), (0.0436, 0.0481), 0.0010, "ocre", 2)]
    for nombre, s, camino, desde, hasta, alza, franja, tiesa in tiras:
        debajo = ropa.de_objetos(maniqui, *([] if "blanco" in nombre else [paño]), *piezas)
        filas, columnas = 84, 9 if franja != "ocre" else 5
        if "blanco" in nombre and s > 0:
            camino = (*CANTO[:4], (0.024, -0.086, 1.398), (0.010, -0.1, 1.370))
        eje, largo = v.curva([Vector((x * s, y, z)) for x, y, z in camino], filas)
        tira, normal = [], []
        for i, p in enumerate(eje):
            t = (eje[min(i + 1, filas - 1)] - eje[max(i - 1, 0)]).normalized()
            pecho = v.suave(1.43, 1.36, p.z)
            m = (Vector((p.x, p.y + 0.012, 0)).normalized() + Vector((0, 0, 0.15 if "blanco" in nombre else 0.75))).normalized()
            m = (m * (1 - pecho) + Vector((3.0 * p.x, -1, 0.12)).normalized() * pecho).normalized()
            cruz = t.cross(m).normalized() * -s
            a, b = (d[0] + (d[1] - d[0]) * pecho for d in (desde, hasta))
            fila = []
            for k in range(columnas):
                q = p + cruz * (a + (b - a) * k / (columnas - 1))
                fila.append(debajo.ray_cast(q + m * 0.055, -m, 0.12)[0] or q)
            tira.append(fila)
            normal.append(m)
        P, N = np.array([[tuple(q) for q in fila] for fila in tira]), np.array([tuple(q) for q in normal])[:, None]
        sobre = P.copy()
        for _ in range(tiesa):
            P[1:-1] = (P[:-2] + 2 * P[1:-1] + P[2:]) / 4
            P[:, 1:-1] = (P[:, :-2] + 2 * P[:, 1:-1] + P[:, 2:]) / 4
        P += N * np.maximum(((sobre - P) * N).sum(2, keepdims=True), 0)
        for _ in range(2):
            P[1:-1] = (P[:-2] + 2 * P[1:-1] + P[2:]) / 4
        P += N * (alza - 0.0012 * np.abs(np.linspace(-1, 1, columnas)) ** 6)[None, :, None]
        if s < 0 and "blanco" not in nombre:  # El lado de debajo se hunde en cuanto pasa bajo el de encima: si no, su punta hacía un tajo a los dos lados.
            zs, xs = zip(*[(z, x) for x, _, z in CANTO[:2:-1]])
            P -= N * 0.013 * np.array([[v.suave(0.006, 0.018, q[0] - np.interp(q[2], zs, xs)) * v.suave(1.375, 1.355, q[2]) for q in fila] for fila in P])[..., None]
        for q in P.reshape(-1, 3):  # Al llegar a la faja, por dentro.
            r, suelta = math.hypot(q[0], q[1] - ropa.CENTRO_Y), max(q[2] - ropa.FAJA_ALTA + 0.006, 0)
            tope = radio((math.atan2(q[0], ropa.CENTRO_Y - q[1]) / (2 * math.pi) % 1) * 96, min(max(q[2], ropa.FAJA_BAJA), ropa.FAJA_ALTA)) - 0.0015 + 1.1 * suelta
            if q[2] < ropa.FAJA_ALTA + 0.07 and r > tope:
                q[0], q[1] = q[0] * tope / r, ropa.CENTRO_Y + (q[1] - ropa.CENTRO_Y) * tope / r
        vuelta = (np.cross(np.gradient(P, axis=1), np.gradient(P, axis=0)) * N).sum() < 0
        P = P[:, ::-1] if vuelta else P

        def uv(i, j, franja=franja, largo=largo, filas=filas, vuelta=vuelta, columnas=columnas, s=s):
            k = j / (columnas - 1)
            k = 1 - k if vuelta else k
            if franja:
                return i / filas * largo / 0.30, en(franja, 0.05 + 0.9 * k)
            return 0.31 * s + k * 0.052 * s / TELA, 0.62 - i / filas * largo / TELA

        piezas.append(ropa.puesta(nombre, rig, [[Vector(q) for q in fila] for fila in P], uv, False, mats["brocado" if franja else "seda"], ropa.pesos_talle if "blanco" in nombre else cosido))
    return piezas


def cerrar_cuello(rig):
    """Entre la camisa, que sube pegada al cuello, y el filo, que se abre, quedaba un hueco por el que se veía el interior negro de la túnica."""
    piel = ropa.de_objetos(*[o for o in bpy.data.objects if o.name.endswith(".body")])
    for q in "RL":
        filo, blanco = (bpy.data.objects[f"cuello-{n}-{q}"] for n in ("filo", "blanco"))
        # Ceñida a la piel: suelta, hacía dos copas.
        for w in blanco.data.vertices:
            pie, normal, _, _ = piel.find_nearest(w.co)
            sobra = (w.co - pie).dot(normal) - 0.0016
            if sobra > 0:
                w.co -= normal * sobra * 0.9 * v.suave(1.385, 1.415, w.co.z)
        for _ in range(10):  # Arriba, al ceñirla, le quedaban picos.
            como = [w.co.copy() for w in blanco.data.vertices]
            for i in range(9, 83 * 9):
                blanco.data.vertices[i].co = (como[i - 9] + 2 * como[i] + como[i + 9]) / 4
        blanco.data.update()
        # Y con el canto recto del cuello al pecho, como una tira que cruza: siguiendo el cuello, se curvaba hacia dentro.
        B_ = [list(blanco.data.vertices)[i:i + 9] for i in range(0, 84 * 9, 9)]
        otro = [w.co for w in filo.data.vertices]
        j0 = min((0, 8), key=lambda j: -sum(min((f[j].co - p).length for p in otro) for f in B_[:28]))
        tramo = [f for f in B_ if 1.375 < f[j0].co.z < 1.462 and f[j0].co.y < 0.0]
        if len(tramo) > 4:
            (xa, za), (xb, zb) = ((f[j0].co.x, f[j0].co.z) for f in (tramo[0], tramo[-1]))
            for f in tramo:
                k = (f[j0].co.z - za) / (zb - za)
                corre = (xa + (xb - xa) * k - f[j0].co.x) * v.suave(0, 0.12, k) * v.suave(1, 0.88, k)
                for j, w in enumerate(f):
                    w.co.x += corre * (1 - abs(j - j0) / 8)
                    toca = piel.ray_cast(Vector((w.co.x, -0.5, w.co.z)), Vector((0, 1, 0)))[0]
                    if toca and abs(corre) > 1e-4:
                        w.co.y += (toca.y - 0.0045 - w.co.y) * min(abs(corre) / 0.002, 1) * (1 - abs(j - j0) / 8)
            for _ in range(9):
                como = [[w.co.copy() for w in f] for f in tramo]
                for i in range(1, len(tramo) - 1):
                    for j, w in enumerate(tramo[i]):
                        w.co = (como[i - 1][j] + 2 * como[i][j] + como[i + 1][j]) / 4
        blanco.data.update()
        F = [w.co.copy() for w in filo.data.vertices]
        F = [F[i:i + 9] for i in range(0, len(F), 9)]
        B = [w.co.copy() for w in list(blanco.data.vertices)[: 84 * 9]]  # Sin el canto doblado, que va por dentro.
        dentro = min((0, 8), key=lambda j: sum(min((fila[j] - b).length for b in B) for fila in F[:28]))
        filas = []
        for fila in F:
            if fila[4].z < 1.365:
                break
            a, b = fila[3 if dentro == 0 else 5], fila[dentro]
            fin = min(B, key=lambda p: (p - b).length)
            tira = [a, b, b.lerp(fin, 0.5), fin]
            for i, p in enumerate(tira):  # Por debajo de las dos, sin entrar en la piel.
                pie, normal, _, _ = piel.find_nearest(p)
                tira[i] = p - normal * min(0.0012, max((p - pie).dot(normal) - 0.0008, 0))
            filas.append(tira)
        o = ropa.puesta(f"cuello-hueco-{q}", rig, filas, lambda i, j: (i / 84 * 1.6, en("marfil", 0.2 + 0.15 * j)), False, filo.data.materials[0], ropa.pesos_de(filo))
        ropa.teñir(o, [(1.0, 1.0, 1.0)] * len(o.data.vertices))


def faja(rig, radio, mats):
    n, m = 96, 11
    alto, bajo = ropa.FAJA_ALTA, ropa.FAJA_BAJA
    sitio = lambda j, z, fuera=0.0: Vector((math.sin(2 * math.pi * j / n) * (radio(j % n, z) + fuera), ropa.CENTRO_Y - math.cos(2 * math.pi * j / n) * (radio(j % n, z) + fuera), z))
    # El canto, redondeado: es una tela doblada y entretelada, no una cinta de papel.
    corte = [(alto - 0.004, -0.004), (alto + 0.0003, -0.0012), (alto - 0.0004, 0.0012)]
    corte += [(alto + (bajo - alto) * k, 0.0022 + 0.0006 * math.sin(math.pi * k)) for k in np.linspace(0.05, 0.95, m)]
    corte += [(bajo + 0.0004, 0.0012), (bajo - 0.0003, -0.0012), (bajo + 0.004, -0.004)]
    aja = lambda j, k: 0.0007 * math.sin(j * 0.55 + 2 * math.sin(j * 0.17)) * math.sin(math.pi * k)
    filas = [[sitio(j, z, f + aja(j, (alto - z) / (alto - bajo))) for j in range(n)] for z, f in corte]
    return [ropa.puesta("faja", rig, filas, lambda i, j: (0.12 + j / n * 3, en("faja", min(max((corte[i][0] - bajo) / (alto - bajo), 0), 1))), True, mats["brocado"], ropa.pesos_talle)], sitio


def cinta(nombre, rig, eje, ancho, normal, mat, pesos, franja="cinta", comba=0.0012, desde=0.0):
    """Una tira de la cinta roja a lo largo de `eje`; `normal(i)`, hacia dónde mira."""
    n, filas = 7, []
    for i, p in enumerate(eje):
        t = (eje[min(i + 1, len(eje) - 1)] - eje[max(i - 1, 0)]).normalized()
        m = normal(i)
        cruz = t.cross(m).normalized()
        m = cruz.cross(t).normalized()
        w = ancho(i / (len(eje) - 1))
        filas.append([p + cruz * w * (k / (n - 1) - 0.5) + m * comba * (1 - abs(2 * k / (n - 1) - 1) ** 3) for k in range(n)])
    largo = np.cumsum([0] + [(b - a).length for a, b in zip(eje, eje[1:])])
    o = ropa.puesta(nombre, rig, filas, lambda i, j: (desde + largo[i] / 0.29, en(franja, j / (n - 1))), False, mat, pesos)
    if sum(c.normal.dot(normal(min(int(k / 6), len(eje) - 1))) for k, c in enumerate(o.data.polygons)) < 0:
        o.data.flip_normals()
    return o


NUDO_X, NUDO_Z = 0.003, 1.126


def anudar(rig, arbol, sitio, mats, sigue):
    """La cinta que baja desde arriba, a su derecha, hasta el nudo; la gaza plana, a su izquierda; y los dos cabos."""
    talle = lambda p: {"Spine": 1 - v.suave(1.06, 1.0, p.z) * 0.6, "Hips": v.suave(1.06, 1.0, p.z) * 0.6}
    piezas = []
    # Una cinta por arriba y otra por abajo, que dan la vuelta entera.
    for nombre, z, ancho in (("ruedo-alto", ropa.FAJA_ALTA - 0.0085, 0.0165), ("ruedo-bajo", ropa.FAJA_BAJA + 0.0060, 0.0115)):
        eje = [sitio(96 * t, z, 0.0030) for t in np.linspace(0, 1, 97)]
        piezas.append(cinta(f"faja-{nombre}", rig, eje, lambda t: ancho, lambda i: (Vector((eje[i].x, eje[i].y - ropa.CENTRO_Y, 0))).normalized(), mats["brocado"], talle, desde=0.05))
    centro = Vector((0, ropa.CENTRO_Y, 0))
    mira = lambda p: (Vector((p.x, p.y, 0)) - centro).normalized()
    # Dos vueltas de cinta a su derecha, que se juntan en el nudo.
    for nombre, z0, z1, fuera, ancho in (("alta", 1.155, 1.130, 0.0058, 0.0165), ("baja", 1.131, 1.122, 0.0050, 0.0125)):
        eje = [sitio(-27 + 27.5 * t, z0 + (z1 - z0) * v.suave(0.1, 1, t), -0.001 + (fuera + 0.003 * t) * v.suave(0, 0.12, t)) for t in np.linspace(0, 1, 30)]
        piezas.append(cinta(f"faja-cinta-{nombre}", rig, eje, lambda t: ancho * (1 - 0.35 * v.suave(0.80, 1, t)), lambda i: mira(eje[i]), mats["brocado"], talle, desde=0.2 * (nombre == "alta")))
    eje2 = [sitio(0.5 + 26 * t, 1.124 + 0.024 * v.suave(0, 1, t), (0.0052 + 0.002 * (1 - t)) * v.suave(1, 0.9, t) - 0.001) for t in np.linspace(0, 1, 28)]
    piezas.append(cinta("faja-cinta-otra", rig, eje2, lambda t: 0.0125 * (0.7 + 0.3 * v.suave(0, 0.2, t)), lambda i: mira(eje2[i]), mats["brocado"], talle, desde=0.4))
    # La gaza: va y vuelve, plana.
    c = sitio(NUDO_X / 0.13 * 96 / (2 * math.pi), NUDO_Z, 0.010)
    d = mira(c)
    lado = Vector((0, 0, 1)).cross(d).normalized()
    if lado.x < 0:
        lado = -lado
    for signo, largo, baja in ((1, 0.060, 0.004), (-1, 0.024, 0.010)):
        eje3 = []
        for t in np.linspace(0, 1, 26):
            sale = largo * math.sin(math.pi * t) ** 0.75
            p = c + lado * signo * sale - Vector((0, 0, baja * math.sin(math.pi * t) + 0.004 * math.cos(math.pi * t) * -1))
            j = math.atan2(p.x, ropa.CENTRO_Y - p.y) / (2 * math.pi) * 96
            eje3.append(sitio(j, p.z, 0.0065 + 0.0042 * math.cos(math.pi * t)))
        arriba = lambda i: (mira(eje3[i]) * math.cos(math.pi * i / 25) + lado * signo * math.sin(math.pi * i / 25) * 0.6).normalized()
        piezas.append(cinta(f"faja-gaza{signo}", rig, eje3, lambda t: 0.013 + 0.007 * math.sin(math.pi * t) ** 0.6, arriba, mats["brocado"], talle, desde=0.55))
    # El nudo, redondo y arrugado como la cinta que se aprieta.
    nudo = []
    for b in np.linspace(0.02, math.pi - 0.02, 14):
        fila = []
        for a in np.linspace(0, 2 * math.pi, 25)[:-1]:
            r = 1 + 0.07 * math.sin(3 * b + 2 * a) + 0.05 * math.sin(6 * b - a)
            fila.append(c + d * 0.004 + (lado * math.cos(a) * math.sin(b) * 0.0175 + Vector((0, 0, 1)) * math.cos(b) * 0.0160 + d * math.sin(a) * math.sin(b) * 0.0120) * r)
        nudo.append(fila)
    o = ropa.puesta("faja-nudo", rig, nudo, lambda i, j: (j / 24 * 0.33, en("cinta", 0.15 + 0.7 * i / 13)), True, mats["brocado"], talle)
    hacia_fuera(o)
    piezas.append(o)
    # Los cabos, sobre la falda.
    for nombre, x0, x1, bajo, ancho, fuera in (("a", 0.010, 0.049, 0.250, 0.039, 0.0080), ("b", -0.004, -0.030, 0.315, 0.036, 0.0055)):
        eje4 = []
        for t in np.linspace(0, 1, 60):
            z = NUDO_Z - 0.010 + (bajo - NUDO_Z + 0.010) * t
            x = x0 + (x1 - x0) * v.suave(0, 0.16, t) + 0.0025 * math.sin(9 * t)
            toca = arbol.ray_cast(Vector((x, -0.8, z)), Vector((0, 1, 0)))[0]
            eje4.append(Vector((x, (toca.y if toca else -0.14) - fuera, z)))
        techo = np.array([p.y for p in eje4])
        y = techo.copy()
        for vez in range(84):  # Pegados a la falda, sin meterse en ella: sueltos, de lado se veían como un hilo en el aire.
            y[1:-1] = (y[:-2] + 2 * y[1:-1] + y[2:]) / 4
            if vez % 20 == 19:
                y = np.minimum(y, techo)
        y = y - max(0, (y - techo)[4:].max() - 0.003)
        eje4 = [Vector((p.x, float(q), p.z)) for p, q in zip(eje4, y)]
        eje4[0] = c + d * 0.002 + Vector((x0, 0, -0.006))
        for _ in range(3):
            eje4 = [eje4[0]] + [(a + 2 * b + e) / 4 for a, b, e in zip(eje4, eje4[1:], eje4[2:])] + [eje4[-1]]
        piezas.append(cinta(f"faja-cabo-{nombre}", rig, eje4, lambda t: 0.014 + (ancho - 0.014) * v.suave(0, 0.10, t), lambda i: Vector((0.06 * math.sin(i * 0.21), -1, 0)).normalized(), mats["lazo"], sigue, comba=0.0016, desde=0.1))
    return piezas


ALTO_JADE, BAJO_JADE, X_JADE = 0.936, 0.275, -0.0125


def colgante(rig, arbol, mats, sigue):
    """La sarta de jades entera, con el relieve de cada pieza sacado de su contorno, y el cordón que la une a la faja."""
    _, alfa = leer("miying-jade")
    alto, ancho = alfa.shape
    grueso = np.sqrt(np.clip(difuminar(np.pad(alfa, 12), 5), 0, 1))[12:-12, 12:-12]
    escala = (ALTO_JADE - BAJO_JADE) / alto
    filas, columnas = 190, 17
    ys, xs = np.linspace(alto - 1, 0, filas), np.linspace(0, ancho - 1, columnas)
    borla_ = alto * 0.235  # La borla de la muestra era más larga que la del dibujo.
    alza_z = lambda y: BAJO_JADE + (y if y > borla_ else borla_ - (borla_ - y) * 0.76) * escala
    delante = []
    for y in ys:
        z = alza_z(y)
        toca = [arbol.ray_cast(Vector((X_JADE + dx, -0.8, z)), Vector((0, 1, 0)))[0] for dx in np.linspace(-0.033, 0.033, 9)]
        delante.append(min(t.y for t in toca if t))
    techo = np.array(delante)
    y0 = techo.copy()
    for vez in range(240):  # Lisa y siempre por delante: un pliegue de la falda partía las piezas.
        y0[1:-1] = (y0[:-2] + 2 * y0[1:-1] + y0[2:]) / 4
        if vez % 20 == 19 and vez < 200:
            y0 = np.minimum(y0, techo)
    y0 -= max(0, (y0 - techo).max()) + 0.0045
    borla = [1 + 0.9 * v.suave(alto * 0.245, alto * 0.215, y) for y in ys]
    cara = lambda i, x: grueso[int(ys[i]), int(x)]
    P = [[Vector((X_JADE + (x - ancho / 2) * escala, y0[i] - 0.0052 * borla[i] * cara(i, x), alza_z(ys[i]))) for x in xs] for i in range(filas)]
    # Cada jade se mueve de una pieza: con el peso de cada punto de la falda, al andar se doblaban como de goma.
    llena = (difuminar(alfa.astype(np.float32), 3) > 0.3).sum(1) > ancho * 0.45
    llena[: int(borla_ * 1.05)] = False
    cortes = np.flatnonzero(np.diff(np.concatenate([[0], llena.astype(int), [0]])))
    tramos = [(a, b) for a, b in zip(cortes[::2], cortes[1::2]) if b - a > alto * 0.03]
    print("JADES", len(tramos))
    de = [alza_z(y) for a, b in tramos for y in (a, b)]
    a_ = [alza_z((a + b) / 2) for a, b in tramos for _ in (0, 1)]
    zs_, ys_ = np.array([alza_z(y) for y in ys])[::-1], y0[::-1]
    def rigido(p):
        z = float(np.interp(p.z, [BAJO_JADE, *de, ALTO_JADE], [BAJO_JADE, *a_, ALTO_JADE]))
        return sigue(Vector((X_JADE, float(np.interp(z, zs_, ys_)), z)))
    o = ropa.puesta("joya-jade", rig, P, lambda i, j: (xs[min(j, columnas - 1)] / ancho, (ys[i] + 0.5) / alto), False, mats["jade"], rigido)
    if o.data.polygons[len(o.data.polygons) // 2].normal.y > 0:
        o.data.flip_normals()
    bm = bmesh.new()
    bm.from_mesh(o.data)
    lleno = difuminar(alfa.astype(np.float32), 4)
    vacias = []
    for c in bm.faces:
        q = c.calc_center_median()
        y = (q.z - BAJO_JADE) / escala
        i, j = int(y if y > borla_ else borla_ - (borla_ - y) / 0.76), int((q.x - X_JADE) / escala + ancho / 2)
        a, b = max(i - 6, 0), i + 7
        if lleno[a:b, max(j - 8, 0):j + 9].max(initial=0) < 0.02:
            vacias.append(c)
    bmesh.ops.delete(bm, geom=vacias, context="FACES")
    bm.to_mesh(o.data)
    bm.free()
    ropa.teñir(o, [(1, 1, 1)] * len(o.data.vertices))
    # Entre la faja y la sarta, el cordón con unas cuentas, que se ve al andar entre las manos.
    HUESO, TOSTADO = (0.62, 0.55, 0.42), (0.42, 0.24, 0.10)
    sartas, z, k = [], NUDO_Z - 0.016, 0
    while z > ALTO_JADE - 0.004:
        t = (NUDO_Z - z) / (NUDO_Z - ALTO_JADE)
        x = NUDO_X + (X_JADE - NUDO_X) * t
        toca = arbol.ray_cast(Vector((x, -0.8, z)), Vector((0, 1, 0)))[0]
        r = 0.0034 if k % 6 == 5 else 0.0021
        sartas.append((Vector((x, min(toca.y - 0.006, float(y0[0]) + 0.02 * (1 - t)), z)), r, HUESO if k % 6 == 5 else TOSTADO, 1.1))
        z -= 2 * r
        k += 1
    return [o, ropa.cuentas("joya-cordon", rig, sartas, mats, sigue)]


def zapatos(cuerpo, rig, mats):
    """Suela clara que por delante sube y se vuelve, y empeine oscuro. Los pesos, de los de serie."""
    v.zapatos(cuerpo, rig, mats["zapato"])
    SUELA, EMPEINE = (0.30, 0.215, 0.125), (0.050, 0.060, 0.055)
    for lado in ("Left", "Right"):
        viejo = bpy.data.objects[f"zapato-{lado}"]
        P = np.array([tuple(w.co) for w in viejo.data.vertices])
        reparto = [{viejo.vertex_groups[g.group].name.removeprefix(H): g.weight for g in w.groups if g.weight > 0} for w in viejo.data.vertices]
        print("ZAPATO", P.min(0).round(3), P.max(0).round(3))
        medio, punta, talon = (P[:, 0].min() + P[:, 0].max()) / 2, P[:, 1].min() - 0.012, P[:, 1].max()
        bpy.data.objects.remove(viejo, do_unlink=True)
        filas, colores, n = [], [], 15
        for s in np.linspace(0, 1, 30):
            w = float(np.interp(s, (0, 0.05, 0.2, 0.5, 0.72, 0.9, 0.97, 1), (0.016, 0.025, 0.031, 0.035, 0.041, 0.038, 0.032, 0.022)))
            alto = float(np.interp(s, (0, 0.3, 0.6, 0.85, 1), (0.070, 0.062, 0.050, 0.030, 0.014)))
            sube = 0.017 * v.suave(0.74, 1.02, s) ** 1.3
            y = talon + (punta - talon) * s
            fila = []
            for a in np.linspace(0, math.pi, n):
                pico = 0.010 * v.suave(0.80, 1, s) * max(math.sin(a), 0) ** 6  # La suela asoma por delante en punta.
                fila.append((medio + w * 0.97 * math.copysign(abs(math.cos(a)) ** 0.75, math.cos(a)), y, sube + 0.0085 + pico + alto * math.sin(a) ** 0.8))
            canto = [(-1.0, 0.0085), (-1.05, 0.006), (-1.03, 0.001), (-0.6, 0.0), (0.6, 0.0), (1.03, 0.001), (1.05, 0.006), (1.0, 0.0085)]
            fila += [(medio + w * k, y - 0.003 * (abs(k) > 1), sube + z) for k, z in canto]
            filas.append([Vector(q) for q in fila])
            colores += [EMPEINE] * n + [SUELA] * len(canto)
        for s, fila in ((0, filas[0]), (1, filas[-1])):  # Los dos extremos, cerrados.
            c = sum(fila, Vector()) / len(fila)
            tapa = [c + (q - c) * 0.02 for q in fila]
            filas = [tapa, *filas] if s == 0 else [*filas, tapa]
        m = n + 8
        colores = [SUELA] * m + colores + [EMPEINE] * n + [SUELA] * 8
        pesos = lambda q: reparto[int(((P - np.array(q)) ** 2).sum(1).argmin())]
        o = ropa.puesta(f"zapato-{lado}", rig, filas, lambda i, j: (0, 0), True, mats["zapato"], pesos)
        hacia_fuera(o)
        ropa.teñir(o, colores)


def planchar(paño, maniqui):
    """El pecho, donde se cruza el cuello: la tela traía un doblez seco que asomaba junto a él."""
    malla, piel = paño.data, ropa.de_objetos(maniqui)
    P = np.array([tuple(w.co) for w in malla.vertices])
    e = np.array([a.vertices[:] for a in malla.edges])
    cuantos = np.maximum(np.bincount(e.ravel(), minlength=len(P)), 1)[:, None]
    k = np.array([v.suave(0.13, 0.09, abs(x)) * v.suave(1.22, 1.26, z) * v.suave(1.385, 1.345, z) * (y < -0.04) for x, y, z in P])[:, None]
    for _ in range(25):
        suma = np.zeros_like(P)
        np.add.at(suma, e[:, 0], P[e[:, 1]])
        np.add.at(suma, e[:, 1], P[e[:, 0]])
        P += 0.6 * k * (suma / cuantos - P)
    for w, q, m in zip(malla.vertices, P, k[:, 0]):
        if m > 0:
            q = Vector(q)
            pie, normal, _, _ = piel.find_nearest(q)
            w.co = q + normal * max(0.006 - (q - pie).dot(normal), 0) * min(3 * m, 1)
    malla.update()


def marcar_puños(prendas, puños):
    """La costura donde se recoge la manga, en sombra."""
    for o in prendas:
        if o.name != "tunica" and not o.name.startswith(("puno-Left", "puno-Right")):
            continue
        capa = o.data.color_attributes["mechon"].data
        for w in o.data.vertices:
            for p in puños.values():
                largo = p.donde(w.co)[0]
                if (w.co - p.muneca - p.eje * largo).length > 0.07:
                    continue
                cerca = largo - p.boca - 0.012
                k = 0.55 * v.suave(-0.004, 0.0, cerca) * v.suave(0.030, 0.002, cerca)
                if k > 0:
                    capa[w.index].color = [q * (1 - k) for q in capa[w.index].color[:3]] + [1]


def adelgazar(cuerpo):
    """El talle y la cadera de su dibujo son más estrechos que los del cuerpo de Yun. Debajo de la ropa no se ve."""
    zs, ancho, hondo = zip(*((0.60, 1.0, 1.0), (0.80, 0.86, 0.94), (0.95, 0.74, 0.92), (1.07, 0.80, 0.90), (1.15, 0.80, 0.90), (1.215, 0.87, 0.96), (1.30, 0.97, 1.0), (1.36, 1.0, 1.0)))
    for w in cuerpo.data.vertices:
        if abs(w.co.x) < 0.21 and zs[0] < w.co.z < zs[-1]:
            w.co.x *= float(np.interp(w.co.z, zs, ancho))
            w.co.y = ropa.CENTRO_Y + (w.co.y - ropa.CENTRO_Y) * float(np.interp(w.co.z, zs, hondo))
    cuerpo.data.update()


def sin_brazos(maniqui):
    """El cuerpo sin los brazos, para medir la cintura."""
    o = maniqui.copy()
    o.data = maniqui.data.copy()
    bpy.context.scene.collection.objects.link(o)
    brazo = {g.index for g in maniqui.vertex_groups if any(k in g.name for k in ("Arm", "Hand"))}
    bm = bmesh.new()
    bm.from_mesh(o.data)
    capa = bm.verts.layers.deform.active
    fuera = [w for w in bm.verts if sum(p for g, p in w[capa].items() if g in brazo) > 0.4]
    print("TALLE sin brazos", len(fuera), "de", len(bm.verts), "de los puntos")
    bmesh.ops.delete(bm, geom=fuera, context="VERTS")
    print("TALLE medio ancho", max(abs(w.co.x) for w in bm.verts if abs(w.co.z - 1.13) < 0.02))
    bm.to_mesh(o.data)
    bm.free()
    return o


def vestir(cuerpo, rig):
    medidas()
    adelgazar(cuerpo)
    acciones = animar(rig)
    rig.animation_data.action = acciones["Vestirse"]
    bpy.context.scene.frame_set(0)
    postura = {b.name[len(H):]: b.rotation_quaternion.copy() for b in rig.pose.bones if any(k in b.name for k in ("Shoulder", "Arm", "Hand"))}
    mats = materiales()
    paño, final, sitio = tunica(cuerpo, rig, postura)
    maniqui = telas.copia_en_postura(cuerpo, "maniqui")
    piel = ropa.de_objetos(maniqui)
    puños = {lado: Puño(rig, piel, lado) for lado in ("Left", "Right")}
    final = fruncir(paño.data, apoyar(plegar(paño.data, abombar(paño, final, sitio, cuerpo, puños, rig), sitio), sitio, piel), sitio, puños)
    busca = ropa.Paño(final, sitio)
    ropa.huesos_manga(rig, busca)
    banda, ropa.BANDA = ropa.BANDA, -1.0  # Sin brocado en la boca de la manga.
    ropa.coser_tunica(paño, rig, final, sitio, mats)
    ropa.BANDA = banda
    while len(paño.data.materials) > 1:
        paño.data.materials.pop()
    tela = falda(rig, cuerpo, maniqui, mats["falda"])
    ropa.huesos_ruedo(rig)
    abrir_bajo(tela)
    tronco = sin_brazos(maniqui)  # Con ellos, los codos ensanchaban la cintura.
    radio = ropa.talle_de(tronco)
    bpy.data.objects.remove(tronco, do_unlink=True)
    ropa.ceñir([paño, tela], radio, sitio)
    tablear(tela)
    prendas = [paño, tela, dobladillo(tela, rig, mats["falda"]), *coser_puños(rig, puños, mats)]
    ropa.entallar(paño, maniqui, sitio)
    ropa.asentar_escote(paño, maniqui)
    planchar(paño, maniqui)
    cosido = ropa.como_la_tunica(paño, sitio)
    prendas += cuello(rig, maniqui, paño, radio, mats, cosido)
    ropa.abrir_escote(paño)
    cinto, sitio_faja = faja(rig, radio, mats)
    prendas += cinto
    sigue = ropa.pesos_de(tela)
    prendas += anudar(rig, ropa.de_objetos(tela, *cinto), sitio_faja, mats, sigue)
    prendas += colgante(rig, ropa.de_objetos(tela, *prendas[-3:]), mats, sigue)
    ropa.sombrear(prendas, tiñe=False)
    marcar_puños(prendas, puños)
    bpy.data.objects.remove(maniqui, do_unlink=True)
    ropa.guardar(prendas, rig)
    rig.animation_data.action = None
    for a in acciones.values():
        bpy.data.actions.remove(a)
    for b in rig.pose.bones:
        b.matrix_basis.identity()
    bpy.context.view_layer.update()
    zapatos(cuerpo, rig, mats)
    return prendas
