"""La ropa de la protagonista: túnica de una pieza cortada como un hanfu (las mangas salen
del mismo paño que el cuerpo), puesta con los brazos abiertos y dejada caer al bajarlos."""
import math

import bmesh
import bpy
import numpy as np
from mathutils import Quaternion, Vector
from mathutils.kdtree import KDTree

import animacion
import sedas
import telas
import vestuario as v

H = v.H
MIRAR = lambda f: None  # Para ver la caída paso a paso al ajustarla.
X = Vector((1, 0, 0))

# --- El patrón, en metros, con los brazos en cruz ---------------------------
PUNO = 0.618  # Del centro a la boca de la manga.
BANDA = 0.0995  # Ancho del brocado del puño.
COSTADO = 0.165  # Hasta aquí el paño baja a la cintura; más allá es manga.
SUBE = 0.062  # La faja va alta, justo bajo el pecho: esto por encima de la cintura de verdad.
CINTURA = 1.050 + SUBE
# Cuánto cuelga el paño bajo el brazo según la distancia al centro. Casi igual de la cintura al
# puño: si a media manga cuelga más que en el puño, con el brazo bajado cae en una bolsa. En la sisa
# se estrecha: si no, la manga tira del costado y el talle queda holgado.
CUELGA = ((0.165, 0.300), (0.205, 0.235), (0.26, 0.245), (0.32, 0.275), (0.40, 0.315), (0.45, 0.335), (0.618, 0.340))
ALTO_HOMBRO, MEDIA_MANGA = 0.058, 0.055  # Lo que el paño nace por encima del hombro y separado del brazo: con un brazo grueso, si nace dentro, ahí se queda.
PASO = 0.0115
TALLE = 0.40  # Del hombro a la cintura, para repartir el dibujo de la tela.
RECOGE = 0.30  # Lo que se frunce la cintura.
SESGO, DOBLEZ, DOBLEZ_PUNO = 15, 2.5, 70


def ajustar(**medidas):
    """Cambia las medidas del patrón: con las de serie se corta para ella."""
    globals().update(medidas)


def pose_en_cruz(rig, postura):
    """Giros que ponen los brazos en cruz, algo caídos. El antebrazo se gira para que el doblez de la
    manga, que aquí queda arriba, siga arriba cuando el brazo llegue a su postura."""
    giros = {}
    for s, lado in ((1, "Left"), (-1, "Right")):
        b = rig.data.bones
        hombro = b[f"{H}{lado}Shoulder"].matrix_local.to_quaternion()
        previo = llega = hombro @ postura.get(f"{lado}Shoulder", Quaternion()) @ hombro.inverted()
        if f"{lado}Shoulder" in postura:  # Los hombros caídos, desde el principio.
            giros[f"{lado}Shoulder"] = postura[f"{lado}Shoulder"]
        for nombre in ("Arm", "ForeArm", "Hand"):
            h = b[f"{H}{lado}{nombre}"]
            d = (h.tail_local - h.head_local).normalized()
            meta = Vector((s, 0, -0.10)).normalized()
            giro = d.rotation_difference(previo.inverted() @ meta)
            local = h.matrix_local.to_quaternion()
            llega = llega @ (local @ postura[f"{lado}{nombre}"] @ local.inverted())
            if nombre == "ForeArm":
                caido = (llega @ d).normalized()
                doblez = llega.inverted() @ (Vector((0, 0, 1)) - caido * caido.z).normalized()
                plano = lambda q: (q - meta * q.dot(meta)).normalized()
                de, a = plano(previo @ giro @ doblez), plano(Vector((0, 0, 1)))
                giro = previo.inverted() @ Quaternion(meta, math.atan2(de.cross(a).dot(meta), de.dot(a))) @ previo @ giro
            reposo = h.matrix_local.to_quaternion()
            giros[f"{lado}{nombre}"] = reposo.inverted() @ giro @ reposo
            previo = previo @ giro
    return giros


def patron(rig):
    """Malla del paño ya doblado por los hombros: columnas de puño a puño y filas de delante
    a atrás. Devuelve puntos, caras, qué fila y columna es cada uno y las costuras."""
    brazo = {s: rig.pose.bones[f"{H}{l}Arm"].head.copy() for s, l in ((1, "Left"), (-1, "Right"))}
    medio_col = round(PUNO / PASO)
    xs = np.linspace(-PUNO, PUNO, 2 * medio_col + 1)
    filas = 2 * 38 + 1
    bajo_x, bajo = np.array(CUELGA).T
    puntos, datos = [], []
    for x in xs:
        a, s = abs(x), 1 if x > 0 else -1
        hombro = brazo[s]
        # Altura del doblez: cuello, hombro que cae y brazo.
        arriba = float(np.interp(a, (0, 0.05, 0.10, 0.14, 0.62), (1.462, 1.460, 1.432, hombro.z + ALTO_HOMBRO, hombro.z + ALTO_HOMBRO - 0.048)))
        for i in range(filas):
            t = 2 * i / (filas - 1) - 1  # -1 delante abajo, 0 en el doblez, 1 detrás abajo.
            q = abs(t)
            cara = -1 if t < 0 else 1
            largo = arriba - CINTURA if a <= COSTADO else float(np.interp(a, bajo_x, bajo))
            z = arriba - largo * q
            # Fondo: cuerpo holgado sobre el pecho que se recoge en la cintura; manga aplastada.
            pecho = (0.150 if cara < 0 else 0.105) * min(1, 3.2 * q) ** 0.6
            cintura = 0.122 if cara < 0 else 0.066
            medida = math.sqrt(max(1 - (a / 0.20) ** 2, 0.0)) if a < 0.20 else 0
            cuerpo = (pecho + (cintura - pecho) * v.suave(0.55, 1.0, q)) * (0.30 + 0.70 * medida)
            manga = MEDIA_MANGA * math.sin(math.pi * min(q, 1)) ** 0.7
            y = -0.028 + cara * (cuerpo + (manga - cuerpo) * v.suave(0.09, 0.27, a))
            if a > COSTADO and q == 1:
                y = -0.028
            recoge = 1 - RECOGE * v.suave(0.55, 1.0, q) * v.suave(0.30, 0.165, a)  # La cintura, fruncida.
            puntos.append(Vector((x * recoge, y, z)))
            datos.append((x, t))
    columnas = len(xs)
    caras = []
    for j in range(columnas - 1):
        for i in range(filas - 1):
            caras.append((j * filas + i, j * filas + i + 1, (j + 1) * filas + i + 1, (j + 1) * filas + i))
    return puntos, caras, datos, filas, columnas


def escote(x, t, arriba=1.462):
    """Verdadero en lo que se recorta para el cuello: redondo detrás y en pico delante."""
    a = abs(x)
    if t >= 0:
        return a < 0.058 and t < 0.055
    baja = -t * (arriba - CINTURA)
    return a < 0.060 * (1 - baja / 0.155) if baja < 0.155 else False


def tunica(cuerpo, rig, postura, pasos=(50, 45), alarga=None, agarra=None, obstaculos=(), luego=None, engorda=0.0, saca=0.0, abriga=0.0):
    """Corta, viste y deja caer la túnica. La devuelve en su postura de modelado.

    `abriga`: el bulto de la ropa de debajo en el tronco y los brazos, menos por encima de los hombros.
    `saca`: a cuánto de la piel nace, como poco; si un hombro ancho lo atraviesa al empezar, dentro se queda.
    `alarga` le cose más paño por abajo; `agarra(x, t, u)` dice entonces qué sujeta la faja. Con
    `luego`, (postura, pasos), sigue cayendo hasta otra postura y devuelve también cómo queda en ella; si es una lista,
    pasa por todas y devuelve la lista de caídas."""
    escena = bpy.context.scene
    guardada = rig.animation_data.action
    rig.animation_data.action = None
    cruz = pose_en_cruz(rig, postura)
    mueve = bpy.data.actions.new("vestirse")
    for nombre in list(cruz):
        pb = rig.pose.bones[H + nombre]
        pb.rotation_mode = "QUATERNION"
        pb.rotation_quaternion = cruz[nombre]
    bpy.context.view_layer.update()

    puntos, caras, datos, filas, columnas = patron(rig)
    if saca:
        copia = telas.copia_en_postura(cuerpo, "en-cruz")
        piel = de_objetos(copia)
        bpy.data.objects.remove(copia, do_unlink=True)
        for _ in range(3):
            for i, (x, t) in enumerate(datos):
                pie, normal, _, _ = piel.find_nearest(puntos[i])
                falta = saca - (puntos[i] - pie).dot(normal)
                if falta > 0 and 0.07 < abs(x) < PUNO - 0.10 and abs(t) < 0.8:
                    puntos[i] = puntos[i] + normal * falta
    caras = [c for c in caras if not escote(*np.mean([datos[k] for k in c], axis=0))]
    bm = bmesh.new()
    bm.verts.layers.float_vector.new("patron")
    bm.verts.layers.float_vector.new("arco")  # Para `alarga`: añadir capas después invalidaría los puntos.
    capa = bm.verts.layers.float_vector["patron"]
    vs = [bm.verts.new(p) for p in puntos]
    for w, (x, t) in zip(vs, datos):
        w[capa] = (x, t, 0)
    for c in caras:
        bm.faces.new([vs[k] for k in c])
    # Costura de abajo de la manga: delante y detrás se unen.
    unir = {}
    for j in range(columnas):
        if abs(datos[j * filas][0]) > COSTADO:
            unir[vs[j * filas + filas - 1]] = vs[j * filas]
    bmesh.ops.weld_verts(bm, targetmap=unir)
    if alarga:
        alarga(bm, vs, datos, filas, columnas, capa)
    bmesh.ops.delete(bm, geom=[w for w in bm.verts if not w.link_faces], context="VERTS")
    malla = bpy.data.meshes.new("tunica")
    bm.to_mesh(malla)
    bm.free()
    malla.shade_smooth()
    paño = bpy.data.objects.new("tunica", malla)
    escena.collection.objects.link(paño)
    sitio = [d.vector.copy() for d in malla.attributes["patron"].data]

    # Se sujeta de la cintura, del cuello y, en el puño, de la muñeca.
    grupo = paño.vertex_groups.new(name="sujeta")
    huesos = {}
    for i, (x, t, u) in enumerate(sitio):
        a, lado = abs(x), "Left" if x > 0 else "Right"
        z = malla.vertices[i].co.z
        cintura = agarra(x, t, u) if agarra else v.suave(0.94, 1.0, abs(t)) if a <= COSTADO + 0.01 else 0
        nuca = v.suave(0.080, 0.062, a) * v.suave(0.22, 0.10, abs(t))
        puno = v.suave(PUNO - 0.093, PUNO - 0.068, a) * v.suave(0.20, 0.08, abs(t))
        grupo.add([i], max(cintura, nuca, puno), "REPLACE")
        for nombre, peso in ((f"{lado}ForeArm", puno), ("Spine2", nuca), ("Spine", 1.0 - max(puno, nuca))):
            if peso > 0:
                huesos.setdefault(nombre, []).append((i, peso))
    # El puño es una banda de brocado forrada: mucho más tiesa que el resto.
    tieso = paño.vertex_groups.new(name="tieso")
    for i, (x, t, _) in enumerate(sitio):
        tieso.add([i], v.suave(PUNO - 0.108, PUNO - 0.083, abs(x)), "REPLACE")
    for nombre, reparto in huesos.items():
        g = paño.vertex_groups.new(name=H + nombre)
        for i, peso in reparto:
            g.add([i], peso, "REPLACE")
    # El paño nace ya con los brazos en cruz: la armadura solo debe añadir lo que se muevan desde ahí.
    paño.parent = rig
    paño.modifiers.new("Armature", "ARMATURE").object = rig
    for w, m in zip(malla.vertices, telas.matrices(paño, rig)):
        w.co = m.inverted_safe() @ w.co
    bajar_brazos(rig, mueve, cruz, postura, pasos[0])
    tramos, fines = (luego if isinstance(luego, list) else [luego]) if luego else [], [sum(pasos)]
    for (hasta, duran), desde in zip(tramos, [postura, *(t[0] for t in tramos)]):
        bajar_brazos(rig, mueve, desde, hasta, duran[0], fines[-1])
        fines.append(fines[-1] + sum(duran))

    # El maniquí contra el que choca: sin manos, que solo engancharían la tela.
    maniqui = cuerpo.copy()
    maniqui.data = cuerpo.data.copy()
    escena.collection.objects.link(maniqui)
    if engorda:  # Los antebrazos, con el bulto de las mangas de debajo.
        suyos = {g.index for g in maniqui.vertex_groups if g.name.endswith("ForeArm")}
        for w in maniqui.data.vertices:
            w.co += w.normal * engorda * sum(g.weight for g in w.groups if g.group in suyos)
    if abriga:
        suyos = {g.index for g in maniqui.vertex_groups if "Spine" in g.name or g.name.endswith(("LeftArm", "RightArm"))}
        bultos = [w.normal * abriga * sum(g.weight for g in w.groups if g.group in suyos) * v.suave(0.65, 0.15, w.normal.z) * v.suave(1.47, 1.42, w.co.z) for w in maniqui.data.vertices]
        for w, d in zip(maniqui.data.vertices, bultos):
            w.co += d
    telas.obstaculo(maniqui, 0.005)
    maniqui.collision.cloth_friction = 4
    for o in obstaculos:
        telas.obstaculo(o, 0.005)
        o.collision.cloth_friction = 4

    mod = paño.modifiers.new("tela", "CLOTH")
    s = mod.settings
    s.quality, s.mass, s.air_damping = 7, 0.28, 1.0
    s.tension_stiffness = s.compression_stiffness = 18
    s.shear_stiffness, s.bending_stiffness = SESGO, DOBLEZ
    s.vertex_group_bending, s.bending_stiffness_max = "tieso", DOBLEZ_PUNO
    s.vertex_group_shear_stiffness, s.shear_stiffness_max = "tieso", 40
    s.tension_damping = s.compression_damping = 8
    s.vertex_group_mass, s.pin_stiffness = "sujeta", 25
    choque = mod.collision_settings
    choque.collision_quality, choque.distance_min = 3, 0.004
    choque.use_self_collision, choque.self_distance_min = True, 0.004
    medio, fin = fines[0], fines[-1]
    mod.point_cache.frame_start, mod.point_cache.frame_end = 1, fin
    caidas = {}
    for f in range(1, fin + 1):
        escena.frame_set(f)
        MIRAR(f)
        if f in fines:
            dep = bpy.context.evaluated_depsgraph_get()
            caidas[f] = alisar(paño.data, [w.co.copy() for w in paño.evaluated_get(dep).data.vertices], 3)
            redondear_puños(caidas[f], sitio)
    bpy.data.objects.remove(maniqui, do_unlink=True)
    paño.modifiers.remove(mod)
    rig.animation_data.action = guardada
    bpy.data.actions.remove(mueve)
    escena.frame_set(0)
    bpy.context.view_layer.update()
    if isinstance(luego, list):
        return paño, caidas[medio], sitio, [caidas[f] for f in fines[1:]]
    return (paño, caidas[medio], sitio, caidas[fin]) if luego else (paño, caidas[fin], sitio)


def redondear_puños(final, sitio, ondas=3, largo=0.0):
    """El puño, forrado y tieso, abre en óvalo: de cada vuelta se quedan solo las curvas amplias."""
    vueltas = {}
    for i, (x, t, _) in enumerate(sitio):
        if abs(x) > PUNO - 0.113 - largo:
            vueltas.setdefault(round(x, 5), []).append((t, i))
    for x, vuelta in vueltas.items():
        ind = [i for _, i in sorted(vuelta)]
        p = np.array([final[i] for i in ind])
        f = np.fft.rfft(p, axis=0)
        f[ondas + 1 :] = 0
        liso, k = np.fft.irfft(f, len(p), axis=0), v.suave(PUNO - 0.113 - largo, PUNO - 0.095, abs(x))
        for i, a, b in zip(ind, p, liso):
            final[i] = Vector(a + (b - a) * k)


def alisar(malla, puntos, veces, fuerza=0.5):
    """Quita el temblor de un cuadro a otro que deja la simulación, sin encoger las arrugas de verdad."""
    p = np.array(puntos)
    e = np.array([a.vertices[:] for a in malla.edges])
    cuantos = np.bincount(e.ravel(), minlength=len(p))[:, None]
    for _ in range(veces):
        for paso in (fuerza, -fuerza * 1.04):
            suma = np.zeros_like(p)
            np.add.at(suma, e[:, 0], p[e[:, 1]])
            np.add.at(suma, e[:, 1], p[e[:, 0]])
            p = p + paso * (suma / cuantos - p)
    return [Vector(q) for q in p]


def bajar_brazos(rig, mueve, cruz, postura, pasos, empieza=1):
    rig.animation_data.action = mueve
    for nombre in {**cruz, **postura}:
        pb = rig.pose.bones.get(H + nombre)
        pb.rotation_mode = "QUATERNION"
        desde, hasta = cruz.get(nombre, Quaternion()), postura.get(nombre, Quaternion())
        if desde.dot(pb.rotation_quaternion) < 0:  # Sigue desde donde estaba: con el otro signo daría una vuelta entera.
            desde = -desde
        if desde.dot(hasta) < 0:
            hasta = -hasta
        for k in range(9):
            t = k / 8
            pb.rotation_quaternion = desde.slerp(hasta, v.suave(0, 1, t))
            pb.keyframe_insert("rotation_quaternion", frame=empieza + round(t * (pasos - 1)))


# --- Montaje ----------------------------------------------------------------
# Todo se construye en la postura de reposo, tal como se ve, y al final se deshace la postura.
CENTRO_Y = -0.03
RUEDO = 12  # Huesos en el suelo, alrededor, que mueve src/arrastre.ts.
FALDA_ALTA, FALDA_BAJA = 1.062 + SUBE, 0.0
CADENAS = (0.33, 0.42, 0.505, 0.590)  # Dónde cuelga cada cadena de huesos de la manga, en el patrón.
NUDOS = (0.14, 0.44, 0.74, 1.0)


def largo_en(a):
    return float(np.interp(a, *np.array(CUELGA).T))


class Paño:
    """La túnica ya caída, para buscar en ella cualquier punto del patrón."""

    def __init__(self, final, sitio):
        self.xs = sorted({round(s[0], 5) for s in sitio})
        self.ts = sorted({round(s[1], 5) for s in sitio} | {1.0})
        self.en = {(round(s[0], 5), round(s[1], 5)): p for p, s in zip(final, sitio)}

    def nudo(self, i, j):
        x, t = self.xs[i], self.ts[j]
        return self.en.get((x, t)) or self.en.get((x, -t))

    def __call__(self, x, t):
        i = min(max((x - self.xs[0]) / (self.xs[-1] - self.xs[0]) * (len(self.xs) - 1), 0), len(self.xs) - 1.001)
        j = min(max((t + 1) / 2 * (len(self.ts) - 1), 0), len(self.ts) - 1.001)
        a, b = int(i), int(j)
        arriba = self.nudo(a, b).lerp(self.nudo(a + 1, b), i - a)
        return arriba.lerp(self.nudo(a, b + 1).lerp(self.nudo(a + 1, b + 1), i - a), j - b)


def huesos_manga(rig, busca):
    """Cadenas que cuelgan del antebrazo; en el juego las mueve la inercia."""
    deshacer = {l: telas.huesos(rig)[f"{H}{l}ForeArm"].inverted() for l in ("Left", "Right")}
    sitios = {(l, c, i): deshacer[l] @ ((busca(s * a, -q) + busca(s * a, q)) / 2)
              for l, s in (("Left", 1), ("Right", -1)) for c, a in enumerate(CADENAS) for i, q in enumerate(NUDOS)}
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    for l in ("Left", "Right"):
        for c in range(len(CADENAS)):
            padre = rig.data.edit_bones[f"{H}{l}ForeArm"]
            for i in range(len(NUDOS) - 1):
                b = rig.data.edit_bones.new(f"{H}Manga{l}{c}_{i}")
                b.head, b.tail, b.parent = sitios[l, c, i], sitios[l, c, i + 1], padre
                padre = b
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.context.view_layer.update()


def pesos_tunica(x, t):
    a, q, lado = abs(x), abs(t), "Left" if x > 0 else "Right"
    en_brazo = v.suave(0.105, 0.225, a)
    codo = v.suave(0.325, 0.435, a)
    alto, medio = v.suave(0.55, 0.15, q), v.suave(1.0, 0.55, q)
    base = {"Spine2": (1 - en_brazo) * alto, "Spine1": (1 - en_brazo) * (1 - alto) * medio, "Spine": (1 - en_brazo) * (1 - alto) * (1 - medio),
            f"{lado}Arm": en_brazo * (1 - codo), f"{lado}ForeArm": en_brazo * codo}
    cuelga = v.suave(0.19, 0.34, a) * v.suave(0.30, 0.62, q)  # Lo que rodea el brazo va con él: si no, asomaría al moverlo.
    if cuelga <= 0:
        return base
    pesos = {k: p * (1 - cuelga) for k, p in base.items()}
    c = float(np.interp(a, CADENAS, range(len(CADENAS))))
    for n, pc in ((int(c), 1 - c % 1), (min(int(c) + 1, len(CADENAS) - 1), c % 1)):
        segundo, tercero = v.suave(0.34, 0.54, q), v.suave(0.64, 0.84, q)
        for i, pi in enumerate((1 - segundo, segundo * (1 - tercero), segundo * tercero)):
            k = f"Manga{lado}{n}_{i}"
            pesos[k] = pesos.get(k, 0) + cuelga * pc * pi
    return pesos


def pesos_falda(p):
    """De la cadera a las piernas; cerca del bajo la tela sigue más al muslo que a la espinilla."""
    t = (FALDA_ALTA - p.z) / FALDA_ALTA
    # Nunca más de cuatro huesos por punto, que es el máximo: si hay que descartar alguno, la tela da un pellizco.
    # Por eso la cadera deja de mandar antes de llegar al ruedo, y cada espinilla empieza donde acaba el otro muslo.
    pierna = 0.82 * v.suave(0.06, 0.62, t)
    pierna += (1 - pierna) * v.suave(0.56, 0.35, p.z)
    izquierda = v.suave(-0.13, 0.13, p.x)
    rodilla = 0.55 * v.suave(0.45, 0.80, t)
    tronco = v.suave(1.00, 1.10, p.z)
    zurda, diestra = (pierna * rodilla * v.suave(0.10, 0.27, lado) for lado in (p.x, -p.x))
    # El bajo roza el suelo y se queda algo atrás, sobre todo por la espalda.
    a = math.atan2(p.x, CENTRO_Y - p.y) / (2 * math.pi) % 1
    roza = v.suave(0.34, 0.03, p.z) * (0.25 + 0.45 * v.suave(0.2, 0.9, (1 - math.cos(2 * math.pi * a)) / 2))
    k = a * RUEDO
    suelo = {f"Arrastre{int(k) % RUEDO}": roza * (1 - k % 1), f"Arrastre{(int(k) + 1) % RUEDO}": roza * (k % 1)}
    pesos = {"Hips": (1 - pierna) * (1 - tronco), "Spine": (1 - pierna) * tronco,
            "LeftUpLeg": pierna * izquierda - zurda, "LeftLeg": zurda,
            "RightUpLeg": pierna * (1 - izquierda) - diestra, "RightLeg": diestra}
    return {**{h: x * (1 - roza) for h, x in pesos.items()}, **(suelo if roza > 0 else {})}


def pesos_talle(p):
    a, b = v.suave(1.02, 1.16, p.z), v.suave(1.16, 1.32, p.z)
    c = v.suave(1.40, 1.47, p.z)
    return {"Spine": 1 - a, "Spine1": a * (1 - b), "Spine2": b * (1 - c), "Neck": b * c}


def de_objetos(*objetos):
    """Árbol de búsqueda con varias mallas, tal como están puestas."""
    bm = bmesh.new()
    for o in objetos:
        bm.from_mesh(o.data)
    arbol = v.BVHTree.FromBMesh(bm)
    bm.free()
    return arbol


def contorno(arbol, alturas, n, holgura):
    """Radio de lo que haya en `arbol` alrededor de la cintura, alisado."""
    radios = []
    for j in range(n):
        d = Vector((math.sin(2 * math.pi * j / n), -math.cos(2 * math.pi * j / n), 0))
        r = [0.08]
        for z in alturas:
            choque = arbol.ray_cast(Vector((0, CENTRO_Y, z)) + d * 0.19, -d, 0.19)[0]
            if choque:
                r.append((choque - Vector((0, CENTRO_Y, z))).length)
        radios.append(max(r))
    ancho = max(n // 24, 1)
    return [sum(radios[(j + k) % n] for k in range(-ancho, ancho + 1)) / (2 * ancho + 1) + holgura for j in range(n)]


def dejar_caer(paño, obstaculos, fijo, pasos, **ajustes):
    """Simula una tela suelta sobre objetos quietos y devuelve dónde queda."""
    escena = bpy.context.scene
    g = paño.vertex_groups.new(name="sujeta")
    for i, peso in enumerate(fijo):
        g.add([i], peso, "REPLACE")
    choques = []
    for o in obstaculos:
        copia = o.copy()
        copia.data = o.data.copy()
        copia.modifiers.clear()
        copia.parent = None
        escena.collection.objects.link(copia)
        telas.obstaculo(copia, 0.004)
        copia.collision.cloth_friction = 3
        choques.append(copia)
    mod = paño.modifiers.new("tela", "CLOTH")
    s = mod.settings
    s.quality, s.mass, s.air_damping = 6, 0.25, 1.5
    s.tension_stiffness = s.compression_stiffness = 18
    s.shear_stiffness, s.bending_stiffness = 6, 3
    s.vertex_group_mass, s.pin_stiffness = "sujeta", 30
    for k, valor in ajustes.items():
        setattr(s, k, valor)
    mod.collision_settings.collision_quality, mod.collision_settings.distance_min = 3, 0.004
    mod.point_cache.frame_start, mod.point_cache.frame_end = 1, pasos
    guardado = escena.frame_current
    for f in range(1, pasos + 1):
        escena.frame_set(f)
    dep = bpy.context.evaluated_depsgraph_get()
    final = [w.co.copy() for w in paño.evaluated_get(dep).data.vertices]
    paño.modifiers.remove(mod)
    paño.vertex_groups.remove(g)
    for o in choques:
        bpy.data.objects.remove(o, do_unlink=True)
    escena.frame_set(guardado)
    return alisar(paño.data, final, 2)


def falda(nombre, rig, cuerpo, obstaculos, mat, holgura, bajo, vuelo, columnas=128, filas=52):
    """Falda de ocho nesgas: lisa en la cintura y con vuelo abajo, donde caen los pliegues."""
    talle = contorno(de_objetos(*obstaculos), (1.055 + SUBE, 1.03 + SUBE), columnas, holgura)
    largo = FALDA_ALTA - bajo
    puntos = []
    for i in range(filas):
        t = i / (filas - 1)
        for j in range(columnas):
            th = 2 * math.pi * j / columnas
            r = talle[j] + (vuelo - talle[j]) * t * (1 + 0.05 * math.cos(9 * th))
            baja = math.sqrt(max(largo ** 2 - (vuelo - 0.12) ** 2, 0.1)) * t
            puntos.append(Vector((math.sin(th) * r, CENTRO_Y - math.cos(th) * r, FALDA_ALTA - baja)))
    nesga = columnas // 8
    caras, uvs = [], []
    ancho = lambda i: 2 * math.pi * (0.115 + (vuelo - 0.115) * i / (filas - 1)) / columnas
    for i in range(filas - 1):
        for j in range(columnas):
            k = (j + 1) % columnas
            caras.append((i * columnas + j, i * columnas + k, (i + 1) * columnas + k, (i + 1) * columnas + j)[::-1])
            uv = lambda i, d: (((j % nesga + d - nesga / 2) * ancho(i)) / sedas.DAMASCO + (j // nesga) * 0.37, 1 - i * largo / (filas - 1) / sedas.DAMASCO)
            uvs.append((uv(i, 0), uv(i, 1), uv(i + 1, 1), uv(i + 1, 0))[::-1])
    o = v.crear(nombre, rig, puntos, caras, uvs, [mat], [0] * len(caras), [{"Hips": 1}] * len(puntos))
    for m in list(o.modifiers):
        o.modifiers.remove(m)
    final = dejar_caer(o, obstaculos, [1.0 if i < 2 * columnas else 0.0 for i in range(len(puntos))], 55)
    colocar(o, final, [pesos_falda(p) for p in final])
    return o


def en_orden(a, r):
    """El contorno, ordenado por su ángulo y repetido a los lados, para leerlo en cualquier rumbo."""
    a, r = np.concatenate([a - 2 * np.pi, a, a + 2 * np.pi]), np.tile(r, 3)
    k = np.argsort(a)
    return a[k], r[k]


def velo(roja, rig, mat, columnas=128, acorta=0.072):
    """La gasa: sigue los pliegues de la falda, algo separada, y se mueve punto a punto con ella, para que nunca la atraviese."""
    p = np.array([w.co for w in roja.data.vertices])
    filas = len(p) // columnas
    capa = p.reshape(filas, columnas, 3)
    # Se separa en perpendicular a la tela, no hacia fuera del cuerpo: si no, asomarían los costados de cada pliegue.
    n = np.cross(np.gradient(capa, axis=0), np.roll(capa, -1, 1) - np.roll(capa, 1, 1))
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    if (n[..., :2] * (capa[..., :2] - (0, CENTRO_Y))).sum() < 0:
        n = -n
    for _ in range(4):
        n = (np.roll(n, 1, 1) + 2 * n + np.roll(n, -1, 1)) / 4
        n[1:-1] = (n[:-2] + 2 * n[1:-1] + n[2:]) / 4
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    t = np.linspace(0, 1, filas)[:, None]
    a = np.linspace(0, 2 * np.pi, columnas, endpoint=False)[None]
    ceñida = capa + n * (0.006 + 0.004 * t)[..., None]
    # Más ligera que la seda: hacia el bajo flota por fuera de todos los pliegues, y en los lados se ve sola.
    x, y = ceñida[..., 0], ceñida[..., 1] - CENTRO_Y
    rumbo, r = np.unwrap(np.arctan2(x, -y), axis=1), np.hypot(x, y)
    # Donde la seda se dobla sobre sí misma, la gasa pasa por encima sin doblarse: tres capas juntas harían un parche blanco.
    vuelta = 2 * np.pi * np.arange(-columnas, 2 * columnas) / columnas
    seguido = np.stack([np.concatenate([q - 2 * np.pi, q, q + 2 * np.pi]) for q in rumbo * np.sign(rumbo[0, -1] - rumbo[0, 0])])
    seguido = (np.maximum.accumulate(seguido, 1) + np.minimum.accumulate(seguido[:, ::-1], 1)[:, ::-1]) / 2
    for _ in range(12):
        seguido[:, 1:-1] = (seguido[:, :-2] + 2 * seguido[:, 1:-1] + seguido[:, 2:]) / 4
    llano = (0.85 * seguido + 0.15 * (vuelta + seguido.mean(1, keepdims=True) - vuelta.mean()))[:, columnas:2 * columnas] * np.sign(rumbo[0, -1] - rumbo[0, 0])
    topes = np.zeros((filas, columnas))
    for i in range(filas):
        lejos = np.abs((llano[i][:, None] - rumbo[i][None] + np.pi) % (2 * np.pi) - np.pi)
        ancho = 0.05 + 0.17 * t[i, 0]
        tope = np.where(lejos < ancho, r[i][None], 0).max(1)
        peso = np.exp(-((lejos / ancho) ** 2) * 3)
        fuera = np.max([np.interp(llano[i] + k, *en_orden(rumbo[i], r[i])) for k in np.linspace(-0.07, 0.07, 7)], axis=0)
        topes[i] = np.maximum((peso * tope[None]).sum(1) / peso.sum(1), fuera + 0.004 + 0.008 * t[i, 0])
    # Un salto de un punto a otro haría un pellizco por el que asomaría la seda: se ensancha y se alisa.
    for lado in (0, 1):
        q = np.pad(topes, 1, mode="edge") if lado == 0 else np.pad(topes, ((0, 0), (1, 1)), mode="wrap")
        topes = np.maximum.reduce([q[:-2, 1:-1], q[1:-1, 1:-1], q[2:, 1:-1]] if lado == 0 else [q[:, :-2], q[:, 1:-1], q[:, 2:]])
    for _ in range(4):
        topes = (np.roll(topes, 1, 1) + 2 * topes + np.roll(topes, -1, 1)) / 4
        topes[1:-1] = (topes[:-2] + 2 * topes[1:-1] + topes[2:]) / 4
    topes += t**1.5 * (0.022 + 0.010 * np.sin(5 * a + 1.2 + 1.5 * t))
    suelta = np.stack([np.sin(llano) * topes, CENTRO_Y - np.cos(llano) * topes, ceñida[..., 2]], 2)
    capa = ceñida + (suelta - ceñida) * np.array([v.suave(0.12, 0.55, q) for q in t[:, 0]])[:, None, None]
    lisa = capa.copy()
    for _ in range(6):
        lisa = (np.roll(lisa, 1, 1) + 2 * lisa + np.roll(lisa, -1, 1)) / 4
        lisa[1:-1] = (lisa[:-2] + 2 * lisa[1:-1] + lisa[2:]) / 4
    capa += (lisa - capa) * np.array([v.suave(0.25, 0.60, q) for q in t[:, 0]])[:, None, None]

    puntos = []
    for i in range(filas):
        k = i * (1 - acorta)
        a0, resto = min(int(k), filas - 2), k - min(int(k), filas - 2)
        puntos += [Vector(capa[a0, j] * (1 - resto) + capa[a0 + 1, j] * resto) for j in range(columnas)]
    caras = [tuple(c.vertices) for c in roja.data.polygons]
    uvs = [[tuple(roja.data.uv_layers[0].data[b].uv) for b in c.loop_indices] for c in roja.data.polygons]
    o = v.crear("gasa", rig, puntos, caras, uvs, [mat], [0] * len(caras), [{"Hips": 1}] * len(puntos))
    for m in list(o.modifiers):
        o.modifiers.remove(m)
    # Según dónde está cada punto, igual que la roja: así ninguna adelanta a la otra al dar el paso.
    colocar(o, puntos, [pesos_falda(p) for p in puntos])
    return o


def huesos_ruedo(rig):
    """Un anillo de huesos en el suelo, alrededor de los pies: tiran del bajo de la falda, que roza."""
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    for k in range(RUEDO):
        a = 2 * math.pi * k / RUEDO
        b = rig.data.edit_bones.new(f"{H}Arrastre{k}")
        b.head = Vector((0.45 * math.sin(a), CENTRO_Y - 0.45 * math.cos(a), 0))
        b.tail = b.head + Vector((0, 0, 0.05))
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.context.view_layer.update()


def abrir_bajo(roja, columnas=128, desde=0.50):
    """De media pierna para abajo la falda se abre en curva, cada vez más, y sus pliegues acaban en ondas sobre el suelo."""
    p = np.array([w.co for w in roja.data.vertices]).reshape(-1, columnas, 3)
    filas = len(p)
    i0 = int(np.argmax(p[..., 2].mean(1) < desde))
    x, y = p[-1, :, 0], p[-1, :, 1] - CENTRO_Y
    r, a = np.hypot(x, y), np.arctan2(x, -y)
    media = lambda q, ancho: sum(np.roll(q, k) for k in range(-ancho, ancho + 1)) / (2 * ancho + 1)
    amplio = media(r, 9)
    pliegue = 0.048 * np.tanh(1.7 * (media(r, 5) - amplio) / 0.048) + 0.010 * np.sin(11 * a + 0.8)
    abre = 0.055 + 0.125 * np.array([v.suave(0.15, 1.0, q) for q in (1 - np.cos(a)) / 2])
    fuera = np.stack([np.sin(a), -np.cos(a), np.zeros(columnas)], 1)
    fin = fuera * (amplio + abre + pliegue)[:, None] + (0, CENTRO_Y, 0)
    # Las crestas de cada onda quedan un poco en el aire y los valles se posan.
    fin[:, 2] = 0.026 + 0.32 * np.maximum(pliegue + 0.02, 0)
    inicio = p[i0]
    largo = np.linalg.norm(fin - inicio, axis=1)[:, None]
    sale = p[i0] - p[i0 - 2]
    sale /= np.linalg.norm(sale, axis=1)[:, None]
    llega = fuera * 0.80 - (0, 0, 0.60)
    for i in range(i0, filas):
        u = (i - i0) / (filas - 1 - i0)
        p[i] = ((2 * u**3 - 3 * u**2 + 1) * inicio + (u**3 - 2 * u**2 + u) * sale * largo
                + (3 * u**2 - 2 * u**3) * fin + (u**3 - u**2) * llega * largo * 1.15)
    p[..., 2] = np.maximum(p[..., 2], 0.024)
    puntos = [Vector(q) for q in p.reshape(-1, 3)]
    colocar(roja, puntos, [pesos_falda(q) for q in puntos])


def pesos_de(tela):
    """Lo que va cosido o apoyado en una tela se mueve como el punto de ella que tiene más cerca."""
    arbol = KDTree(len(tela.data.vertices))
    for w in tela.data.vertices:
        arbol.insert(w.co, w.index)
    arbol.balance()

    def pesos(q):
        reparto = {}
        for _, i, d in arbol.find_n(q, 3):
            for g in tela.data.vertices[i].groups:
                h = tela.vertex_groups[g.group].name[len(H):]
                reparto[h] = reparto.get(h, 0) + g.weight / (d + 0.004)
        return reparto

    return pesos


def costuras(gasa, rig, mats, columnas=128):
    """Las costuras claras de la gasa, una por nesga, y su dobladillo."""
    p = [w.co.copy() for w in gasa.data.vertices]
    n = [w.normal.copy() for w in gasa.data.vertices]
    filas, piezas = len(p) // columnas, []
    uv = lambda i, j: (en_franja("ribete", j / 2), i * 0.1)
    copia = pesos_de(gasa)
    for g in range(8):
        tira = []
        for i in range(1, filas):
            a, lado = i * columnas + g * 16, i * columnas + (g * 16 + 1) % columnas
            de = (p[lado] - p[a]).normalized()
            tira.append([p[a] + de * 0.0022 * k + n[a] * 0.0012 for k in (-1, 0, 1)])
        piezas.append(puesta(f"gasa-costura{g}", rig, tira, uv, False, mats["hilo"], copia))
    fin = (filas - 1) * columnas
    bajo = [[p[fin + j % columnas].lerp(p[fin - columnas + j % columnas], 0.14 * k) + n[fin + j % columnas] * 0.0010 for k in range(3)] for j in range(columnas + 1)]
    return piezas + [puesta("gasa-bajo", rig, bajo, uv, False, mats["hilo"], copia)]


def cuatro(reparto):
    """Los cuatro huesos que más mandan. El quinto se descuenta de todos: si no, al cambiar cuál
    se queda fuera la tela daría un salto."""
    orden = sorted(((p, h) for h, p in reparto.items()), reverse=True)
    sobra = orden[4][0] if len(orden) > 4 else 0
    return [(p - sobra, h) for p, h in orden[:4] if p - sobra > 1e-4] or orden[:4]


def colocar(objeto, puntos, pesos):
    """Pone los puntos y reparte los pesos; sigue en postura hasta `guardar`."""
    for w, p in zip(objeto.data.vertices, puntos):
        w.co = p
    objeto.vertex_groups.clear()
    grupos = {}
    for i, reparto in enumerate(pesos):
        mayores = cuatro(reparto)
        total = sum(p for p, _ in mayores)
        for p, h in mayores:
            if h not in grupos:
                grupos[h] = objeto.vertex_groups.new(name=H + h)
            grupos[h].add([i], p / total, "REPLACE")
    objeto.data.update()


def puesta(nombre, rig, filas_de_puntos, uv, cerrada, mat, pesos_de):
    vs, c, uvs, ind = v.rejilla(filas_de_puntos, uv, cerrada, lambda i, j: 0)
    o = v.crear(nombre, rig, vs, c, uvs, [mat], ind, [{h: x for x, h in cuatro(pesos_de(p))} for p in vs])
    for m in list(o.modifiers):
        o.modifiers.remove(m)
    return o


def en_franja(franja, u):
    a, b = sedas.FRANJAS[franja]
    return a + 0.004 + (b - a - 0.008) * u


def coser_tunica(paño, rig, final, sitio, mats):
    """Pesos, coordenadas de tela en metros y brocado en los puños."""
    colocar(paño, final, [pesos_tunica(x, t) for x, t, _ in sitio])
    for m in list(paño.modifiers):
        paño.modifiers.remove(m)
    malla = paño.data
    malla.attributes.remove(malla.attributes["patron"])
    fuera = sum((c.center - Vector((0, CENTRO_Y, c.center.z))).dot(c.normal) * c.area for c in malla.polygons if abs(c.center.x) < 0.12)
    if fuera < 0:
        malla.flip_normals()
    malla.materials.clear()
    malla.materials.append(mats["seda"])
    malla.materials.append(mats["brocado"])
    capa = malla.uv_layers.new(name="UVMap")
    for c in malla.polygons:
        s = [sitio[k] for k in c.vertices]
        atras = sum(q[1] for q in s if abs(q[1]) < 0.999) > 0
        puno = min(abs(q[0]) for q in s) > PUNO - BANDA - 1e-4
        c.material_index = int(puno)
        for bucle, (x, t, _) in zip(c.loop_indices, s):
            t = abs(t) * (1 if atras else -1)  # La costura de abajo pertenece a las dos caras.
            hondo = t * (largo_en(abs(x)) if abs(x) > COSTADO else TALLE)
            capa.data[bucle].uv = (en_franja("puno", (abs(x) - PUNO + BANDA) / BANDA), hondo / sedas.BROCADO) if puno else (x / sedas.DAMASCO, hondo / sedas.DAMASCO)


def en_patron(nombre, rig, busca, puntos, uv, mat, alza):
    """Pieza cosida encima de la túnica: `puntos` son filas de sitios (x, t) del patrón."""
    filas, columnas = len(puntos), len(puntos[0])
    P = [[busca(*q) for q in fila] for fila in puntos]
    malla = []
    for i in range(filas):
        fila = []
        for j in range(columnas):
            di = P[min(i + 1, filas - 1)][j] - P[max(i - 1, 0)][j]
            dj = P[i][min(j + 1, columnas - 1)] - P[i][max(j - 1, 0)]
            fila.append((P[i][j], di.cross(dj).normalized()))
        malla.append(fila)
    vs, c, uvs, ind = v.rejilla([[p + n * alza for p, n in fila] for fila in malla], uv, False, lambda i, j: 0)
    o = v.crear(nombre, rig, vs, c, uvs, [mat], ind, [{"Hips": 1}] * len(vs))
    for m in list(o.modifiers):
        o.modifiers.remove(m)
    colocar(o, vs, [pesos_tunica(*q) for fila in puntos for q in fila])
    return o


def adornos_manga(rig, busca, mats):
    piezas = []
    for lado, s in (("Left", 1), ("Right", -1)):
        # Medallón a caballo del brazo, algo vuelto hacia delante, con la punta hacia el hombro.
        n, alto, ancho = 26, 0.27, 0.27
        def sitio(i, j, desde=0.165):
            a = desde + alto * i / n
            return s * a, (ancho * (j / n - 0.5) - 0.050) / largo_en(max(a, 0.23))
        puntos = [[sitio(i, n - j if s < 0 else j) for j in range(n + 1)] for i in range(n + 1)]
        piezas.append(en_patron(f"medallon-{lado}", rig, busca, puntos, lambda i, j: (j / n, i / n), mats["filigrana"], 0.0022))
        # Forro de brocado lila por dentro del puño.
        filas = [[(s * (PUNO - BANDA * 0.9 * k / 6), (2 * j / 48 - 1) * 0.998) for j in range(49)] for k in range(7)]
        filas = filas if s > 0 else filas[::-1]
        piezas.append(en_patron(f"forro-{lado}", rig, busca, filas, lambda i, j: (en_franja("forro", i / 6), j / 48 * 2.4), mats["brocado"], 0.0030))
    return piezas


# Por dónde va el centro del filo blanco de la túnica, del cogote a la faja (lado izquierdo, el de encima).
FILO_DEBAJO = None  # Por dónde baja el filo del otro lado, si no es el mismo camino.
FILO = ((0, 0.050, 1.448), (0.047, 0.036, 1.452), (0.067, -0.011, 1.443), (0.056, -0.058, 1.402), (0.031, -0.090, 1.352),
        (0, -0.115, 1.300), (-0.046, -0.130, 1.243), (-0.090, -0.125, 1.188), (-0.114, -0.115, 1.150))
ANCHO_FILO = 0.030
PINTADAS = True  # Las dos rayas más claras que bajan junto al filo.
DENTRO = ((0, 0.046, 1.464), (0.045, 0.032, 1.464), (0.063, -0.013, 1.452), (0.050, -0.057, 1.423),
          (0.020, -0.080, 1.386), (-0.014, -0.095, 1.346), (-0.044, -0.105, 1.312))
ANCHO_DENTRO = 0.070
ALZA_DENTRO, ENTRETELA_DENTRO = 0.0020, 6
REPASA = 0  # Veces que se alisa el cuello después de apoyarlo, para que no marque los escalones de lo de debajo.
ENTRETELA, ALZA, CANTO = 6, 0.0022, 0.0015  # Lo liso que va el filo, lo que se levanta y lo que cae en los bordes.


def como_la_tunica(paño, sitio):
    """Los pesos de la tela roja que haya debajo: lo que va cosido a ella se mueve con ella."""
    cerca = KDTree(len(sitio))
    for i, w in enumerate(paño.data.vertices):
        cerca.insert(w.co, i)
    cerca.balance()

    def pesos(p):
        reparto = {}
        for _, i, d in cerca.find_n(p, 4):
            for h, x in pesos_tunica(*sitio[i][:2]).items():
                reparto[h] = reparto.get(h, 0) + x / (d + 0.002)
        return reparto

    return pesos


def cuello(rig, maniqui, paño, radio, mats, cosido):
    """Cuello cruzado de hanfu, siempre el lado izquierdo por encima. Pegada a la piel, la túnica blanca de
    debajo; sobre ella, el filo blanco de la túnica roja, que baja en diagonal y se mete por dentro de la faja."""
    piezas, columnas = [], 9
    raya = [(x - 0.022, y, z + 0.013) for x, y, z in FILO[5:]]
    otra = ((0.004, -0.115, 1.292), (0.026, -0.13, 1.243), (0.049, -0.125, 1.188), (0.062, -0.12, 1.150))
    de_debajo = FILO_DEBAJO or (*FILO[:5], (0.003, -0.115, 1.304))
    tiras = (  # Nombre, lado, camino, ancho, lo que se alza, tela y sobre qué va.
        ("cuello-blanco-R", -1, DENTRO[:-1], ANCHO_DENTRO, ALZA_DENTRO, "cuello", False), ("cuello-blanco-L", 1, DENTRO, ANCHO_DENTRO, ALZA_DENTRO, "cuello", False),
        # Dibujadas en la seda roja: apenas se levantan de ella.
        ("pintada-R", 1, raya, 0.021, 0.0018, None, True), ("pintada-L", 1, otra, 0.022, 0.0018, None, True),
        ("cuello-filo-R", -1, de_debajo, ANCHO_FILO, ALZA, "ribete", True), ("cuello-filo-L", 1, FILO, ANCHO_FILO, ALZA, "ribete", True))
    for nombre, s, camino, ancho, alza, franja, encima in (q for q in tiras if PINTADAS or not q[0].startswith("pintada")):
        debajo = de_objetos(maniqui, *([paño] if encima else []), *piezas)
        filas = 28 if nombre.startswith("pintada") else 72
        eje, largo = v.curva([Vector((x * s, y, z)) for x, y, z in camino], filas)
        tira, normales = [], []
        for i, p in enumerate(eje):
            t = (eje[min(i + 1, filas - 1)] - eje[max(i - 1, 0)]).normalized()
            pecho = v.suave(1.43, 1.37, p.z)
            # Alrededor del cuello mira hacia fuera (y arriba, sobre el hombro); en el pecho, al frente.
            n = (Vector((p.x, p.y + 0.012, 0)).normalized() + Vector((0, 0, 0.9 if encima else 0.15))).normalized()
            n = (n * (1 - pecho) + Vector(((2.5 if franja else 6) * p.x, -1, 0.15)).normalized() * pecho).normalized()
            cruz = t.cross(n).normalized() * -s  # Hacia fuera.
            fila = []
            for k in range(columnas):
                q = p + cruz * ((k / (columnas - 1) - 0.5) * ancho)
                choque = debajo.ray_cast(q + n * 0.055, -n, 0.12)[0]
                fila.append(choque or q)
            tira.append(fila)
            normales.append(n)
        P, N = np.array([[tuple(q) for q in fila] for fila in tira]), np.array([tuple(n) for n in normales])[:, None]
        base = P.copy()
        for _ in range((ENTRETELA if encima else ENTRETELA_DENTRO) if franja else 1):  # Entretelada: no copia cada arruga de debajo.
            P[1:-1] = (P[:-2] + 2 * P[1:-1] + P[2:]) / 4
            P[:, 1:-1] = (P[:, :-2] + 2 * P[:, 1:-1] + P[:, 2:]) / 4
        P += N * np.maximum(((base - P) * N).sum(2, keepdims=True), 0)  # Pero tampoco se hunde en ella.
        for _ in range(REPASA):
            P[1:-1] = (P[:-2] + 2 * P[1:-1] + P[2:]) / 4
            P[:, 1:-1] = (P[:, :-2] + 2 * P[:, 1:-1] + P[:, 2:]) / 4
        P += N * (alza - ((CANTO if encima else 0.0015) if franja else 0.0016) * np.abs(np.linspace(-1, 1, columnas)) ** 4)[None, :, None]
        for q in P.reshape(-1, 3):  # Al llegar a la faja, por dentro.
            r, suelta = math.hypot(q[0], q[1] - CENTRO_Y), max(q[2] - FAJA_ALTA + 0.008, 0)
            tope = radio((math.atan2(q[0], CENTRO_Y - q[1]) / (2 * math.pi) % 1) * 96, min(max(q[2], FAJA_BAJA), FAJA_ALTA)) - 0.0015 + 1.1 * suelta
            if q[2] < FAJA_ALTA + 0.09 and r > tope:
                q[0], q[1] = q[0] * tope / r, CENTRO_Y + (q[1] - CENTRO_Y) * tope / r
        # El derecho de la tela, hacia fuera.
        vuelta = (np.cross(np.gradient(P, axis=1), np.gradient(P, axis=0)) * N).sum() < 0
        P = P[:, ::-1] if vuelta else P

        def uv(i, j, franja=franja, ancho=ancho, largo=largo, filas=filas, vuelta=vuelta):
            k = j / (columnas - 1)
            k = 1 - k if vuelta else k
            if not franja:
                return k * ancho / sedas.DAMASCO, i / filas * largo / sedas.DAMASCO
            blanca = franja == "cuello"  # La orilla lisa, junto a la piel; el bordado, por fuera.
            return en_franja(franja, 1 - (0.28 + 0.72 * k if blanca else k)), i / filas * largo / sedas.BROCADO / (1.6 if blanca else 1)

        piezas.append(puesta(nombre, rig, [[Vector(q) for q in fila] for fila in P], uv, False, mats["brocado" if franja else "seda"], cosido if encima else pesos_talle))
    return piezas


def entallar(paño, maniqui, sitio, n=72, m=30):
    """Ciñe la túnica al torso. Sigue su silueta alisada, y del pecho a la faja entra casi recta, sin marcar."""
    arbol = de_objetos(maniqui)
    zs = np.linspace(FAJA_ALTA, 1.42, m)
    R = np.zeros((m, n))
    for i, z in enumerate(zs):
        for j in range(n):
            d = Vector((math.sin(2 * math.pi * j / n), -math.cos(2 * math.pi * j / n), 0))
            choque = arbol.ray_cast(Vector((0, CENTRO_Y, z)), d, 0.21)[0]
            R[i, j] = (choque - Vector((0, CENTRO_Y, z))).length if choque else 0.17
    for j in range(n):  # Tensa entre lo que más sale y la faja.
        k = int(R[:, j].argmax())
        recta = np.maximum(R[: k + 1, j], np.linspace(R[0, j], R[k, j], k + 1))
        R[: k + 1, j] += (recta - R[: k + 1, j]) * 0.45
    # Antes de alisar se ensancha con lo que sale alrededor: así nunca se hunde en el cuerpo.
    R = np.max([np.roll(R, k, 1) for k in range(-2, 3)], axis=0)
    R = np.max([R[np.clip(np.arange(m) + k, 0, m - 1)] for k in range(-1, 2)], axis=0)
    for _ in range(8):
        R = (np.roll(R, 1, 1) + 2 * R + np.roll(R, -1, 1)) / 4
        R[1:-1] = (R[:-2] + 2 * R[1:-1] + R[2:]) / 4
    for w, (x, t, _) in zip(paño.data.vertices, sitio):
        p = w.co
        # Bajo la axila, también el costado: solo se suelta donde empieza la manga.
        manga = v.suave(0.190, 0.130 + 0.035 * v.suave(0.40, 0.75, abs(t)), abs(x))
        if manga == 0 or p.z < FAJA_ALTA or p.z > 1.42:
            continue
        r = math.hypot(p.x, p.y - CENTRO_Y)
        a = math.atan2(p.x, CENTRO_Y - p.y) / (2 * math.pi) % 1 * n
        i, j = min((p.z - FAJA_ALTA) / (1.42 - FAJA_ALTA) * (m - 1), m - 1.001), int(a) % n
        fila = R[int(i)] * (1 - i % 1) + R[int(i) + 1] * (i % 1)
        piel = fila[j] * (1 - a % 1) + fila[(j + 1) % n] * (a % 1) + 0.007
        if r > piel:  # De la holgura queda un poco: son las arrugas.
            k = 1 + ((piel + 0.10 * (r - piel)) / r - 1) * manga * v.suave(1.41, 1.34, p.z)
            p.x, p.y = p.x * k, CENTRO_Y + (p.y - CENTRO_Y) * k
    fuera_del_cuerpo(paño, arbol, sitio)


def fuera_del_cuerpo(paño, arbol, sitio, hueco=0.0055):
    """Lo que haya quedado dentro del cuerpo, o rozándolo, sale."""
    for w, (x, _, _) in zip(paño.data.vertices, sitio):
        if abs(x) > 0.22 or w.co.z < FAJA_ALTA:
            continue
        pie, normal, _, _ = arbol.find_nearest(w.co)
        hondo = hueco - (w.co - pie).dot(normal)
        if hondo > 0:
            w.co += normal * hondo
    paño.data.update()


def librar_munecas(malla, final, sitio, arbol, hueco=0.013, mas=0.0):
    """El puño no corta la muñeca ni la mano: lo que las roza se separa, y lo de al lado lo acompaña. `mas`, lo que se
    separa de más junto al puño."""
    final = [p.copy() for p in final]
    for vuelta in range(5):
        mueve = np.zeros((len(final), 3))
        for i, (x, t, _) in enumerate(sitio):
            if abs(x) < 0.42:
                continue
            pie, normal, _, _ = arbol.find_nearest(final[i])
            hondo = hueco + mas * v.suave(0.44, 0.57, abs(x)) - (final[i] - pie).dot(normal)
            if hondo > 0:
                # La parte de arriba de la manga va por encima del brazo: nunca sale por debajo.
                sale = (normal + Vector((0, 0, 1.2 * v.suave(0.45, 0.15, abs(t))))).normalized()
                mueve[i] = sale * hondo
        suave = alisar(malla, [Vector(q) for q in mueve], 2) if vuelta < 4 else mueve
        final = [p + Vector(q) for p, q in zip(final, suave)]
    return final


def asentar_escote(paño, maniqui):
    """Alrededor del filo la túnica roja descansa en el cuerpo: si no, tendida de hombro a pecho, se ve el hueco."""
    arbol = de_objetos(maniqui)
    camino = [arbol.find_nearest(Vector((x * s, y, z)))[0] for s in (-1, 1) for x, y, z in v.curva([Vector(p) for p in FILO[:7]], 60)[0]]
    puntos = [w.co.copy() for w in paño.data.vertices]
    for w in paño.data.vertices:
        if w.co.z < 1.24 or abs(w.co.x) > 0.17:
            continue
        pie, normal, _, _ = arbol.find_nearest(w.co)
        cerca = min((pie - q).length for q in camino)
        pega = v.suave(0.085, 0.022, cerca) * v.suave(1.26, 1.34, w.co.z)
        puntos[w.index] = w.co.lerp(pie + normal * 0.005, pega)
    for w, p in zip(paño.data.vertices, puntos):
        w.co = p
    paño.data.update()


def abrir_escote(paño, puede=lambda cara: True):
    """La túnica roja acaba en su filo: lo que queda por dentro se quita para que se vea la blanca."""
    xs, _, zs = np.array(FILO[2:6][::-1]).T
    bm = bmesh.new()
    bm.from_mesh(paño.data)
    def dentro(p):
        if p.y < -0.011:
            return p.z > zs[0] and abs(p.x) < np.interp(p.z, zs, xs)
        return p.z > 1.40 and abs(p.x) < np.interp(p.y, (-0.011, 0.036, 0.050), (0.066, 0.046, 0.006))

    sobra = [c for c in bm.faces if puede(c) and dentro(c.calc_center_median())]
    bmesh.ops.delete(bm, geom=sobra, context="FACES")
    bm.to_mesh(paño.data)
    bm.free()


PERLA, GRANA, AZUL, DORADO = (0.80, 0.76, 0.70), (0.33, 0.012, 0.022), (0.06, 0.32, 0.38), (0.62, 0.42, 0.14)


def cuentas(nombre, rig, sartas, mats, pesos):
    """`sartas`: (centro, radio, color, achatado) de cada cuenta. Todas en una malla."""
    puntos, caras, tonos = [], [], []
    for centro, r, color, alto in sartas:
        base = len(puntos)
        for i in range(5):
            b = math.pi * (i + 0.02) / 4.04
            for j in range(7):
                a = 2 * math.pi * j / 7
                puntos.append(centro + Vector((math.sin(b) * math.cos(a), math.sin(b) * math.sin(a), math.cos(b) * alto)) * r)
                tonos.append(color)
        caras += [(base + i * 7 + j, base + (i + 1) * 7 + j, base + (i + 1) * 7 + (j + 1) % 7, base + i * 7 + (j + 1) % 7) for i in range(4) for j in range(7)]
    o = v.crear(nombre, rig, puntos, caras, [[(0, 0)] * 4] * len(caras), [mats["cuentas"]], [0] * len(caras), [{h: x for x, h in cuatro(pesos(p))} for p in puntos])
    for m in list(o.modifiers):
        o.modifiers.remove(m)
    teñir(o, tonos)
    return o


def teñir(o, tonos):
    capa = o.data.color_attributes.new("mechon", "FLOAT_COLOR", "POINT")
    capa.data.foreach_set("color", [x for c in tonos for x in (*c, 1)])


def borla(nombre, rig, arriba, largo, grueso, mats, pesos, color=GRANA):
    """Flecos de seda: un haz de hebras, contadas de dos en dos por su relieve."""
    n, filas = 26, 9
    puntos, tonos = [], []
    for i in range(filas):
        t = i / (filas - 1)
        r = grueso * (0.42 + 0.58 * v.suave(0, 0.35, t)) * (1 - 0.8 * v.suave(0.10, 0.0, t))
        fila = []
        for j in range(n):
            a = 2 * math.pi * j / n
            hebra = 1 + (0.20 if j % 2 else -0.12) * v.suave(0.1, 0.3, t)
            fila.append(arriba + Vector((math.cos(a) * r * hebra, math.sin(a) * r * hebra, -largo * t * (1 + 0.03 * math.sin(j * 5.1) * t))))
            tonos.append(tuple(x * (1.15 if j % 2 else 0.55) for x in color))
        puntos.append(fila)
    o = puesta(nombre, rig, puntos, lambda i, j: (0, 0), True, mats["cuentas"], pesos)
    teñir(o, tonos)
    return o


def joyas(rig, arbol, en, mats, sigue, cosido):
    """Collar de perlas con su broche, y el colgante de la faja con borla."""
    piezas = []

    def delante(x, z, alza):
        choque = arbol.ray_cast(Vector((x, -0.7, z)), Vector((0, 1, 0)))[0]
        return Vector((x, (choque.y if choque else -0.12) - alza, z))

    sartas = []
    for s in (-1, 1):
        eje, _ = v.curva([Vector((x * s, 0, z)) for x, z in ((0.071, 1.434), (0.061, 1.397), (0.035, 1.350), (0.008, 1.312))], 200)
        eje = [delante(p.x, p.z, 0.0035) for p in eje]
        medida = np.cumsum([0] + [(b - a).length for a, b in zip(eje, eje[1:])])
        n = int(medida[-1] / 0.0062)
        for k in range(n):
            sartas.append((eje[int(np.searchsorted(medida, k / n * medida[-1]))], 0.0044 if k % 9 == 4 else 0.0030, GRANA if k % 9 == 4 else PERLA, 1))
    broche = delante(0, 1.304, 0.005)
    sartas += [(broche + Vector((0.0125 * math.cos(a), 0, 0.0085 * math.sin(a))), 0.0062, DORADO, 0.8) for a in np.linspace(0, 2 * math.pi, 9)[:-1]]
    sartas.append((broche + Vector((0, -0.003, 0)), 0.0068, PERLA, 1))
    for x in (-0.009, 0, 0.009):
        for k in range(9):
            sartas.append((delante(x * (1 + 0.05 * k), 1.289 - 0.0068 * k - 0.004 * (x == 0), 0.004), 0.0030 if k < 5 else 0.0040, PERLA if k < 5 else GRANA, 1.0 if k < 5 else 1.5))
    piezas.append(cuentas("joya-collar", rig, sartas, mats, cosido))

    j = 8  # A su izquierda: al otro lado lo taparía la manga de la mano recogida.
    x = en(j, 1.02 + SUBE).x
    sartas = [(en(j, 1.085 + SUBE - 0.0042 * k, 0.012), 0.0023, PERLA, 1.4) for k in range(17)]
    caida = lambda z, alza=0.007: delante(x, z, alza)
    z = 1.012 + SUBE
    while z > 0.945 + SUBE:
        sartas.append((caida(z), 0.0023, PERLA, 1.4))
        z -= 0.0042
    disco = caida(0.928 + SUBE, 0.011)
    sartas += [(disco + Vector((0.0125 * math.cos(a), 0, 0.0125 * math.sin(a))), 0.0052, DORADO, 1) for a in np.linspace(0, 2 * math.pi, 11)[:-1]]
    sartas += [(disco + Vector((0.006 * math.cos(a), -0.001, 0.006 * math.sin(a))), 0.0046, PERLA, 1) for a in np.linspace(0, 2 * math.pi, 6)[:-1]]
    z = 0.906 + SUBE
    for r, color in ((0.0036, PERLA), (0.0036, PERLA), (0.0062, GRANA), (0.0062, GRANA), (0.0036, PERLA), (0.0060, AZUL), (0.0036, PERLA), (0.0036, PERLA), (0.0050, DORADO), (0.0036, PERLA), (0.0066, GRANA), (0.0036, PERLA), (0.0070, DORADO)):
        z -= r
        sartas.append((caida(z, 0.012), r, color, 1.05))
        z -= r
    piezas.append(cuentas("joya-colgante", rig, sartas, mats, sigue))
    piezas.append(borla("joya-borla", rig, caida(z, 0.017), 0.150, 0.0135, mats, sigue))
    return piezas


FAJA_ALTA, FAJA_BAJA = 1.128 + SUBE, 1.012 + SUBE


def talle_de(maniqui, n=96, m=9, holgura=0.012):
    """Radio de la faja en cada rumbo y altura: ceñida al cuerpo, entra en la cintura y se remete bajo el pecho."""
    arbol = de_objetos(maniqui)
    alturas = np.linspace(FAJA_BAJA, FAJA_ALTA, m)
    R = np.array([contorno(arbol, (z,), n, holgura) for z in alturas])
    # Arriba no se abre con el pecho: como mucho, un poco más que en lo más estrecho.
    cintura = R.min(0)
    k = np.linspace(0, 1, m)[:, None]
    R = np.minimum(R, cintura + 0.008 + 0.010 * np.abs(2 * k - 1) ** 1.5)
    for _ in range(4):
        R[1:-1] = (R[:-2] + 2 * R[1:-1] + R[2:]) / 4
        R = (np.roll(R, 1, 1) + 2 * R + np.roll(R, -1, 1)) / 4

    def radio(j, z):
        i = min(max((z - FAJA_BAJA) / (FAJA_ALTA - FAJA_BAJA) * (m - 1), 0), m - 1.001)
        a, b = int(math.floor(j)) % n, (int(math.floor(j)) + 1) % n
        fila = R[int(i)] * (1 - i % 1) + R[int(i) + 1] * (i % 1)
        return float(fila[a] * (1 - j % 1) + fila[b] * (j % 1))

    return radio


def ceñir(objetos, radio, sitio, n=96):
    """Aprieta contra el cuerpo lo que cae bajo la faja; por encima la tela ablusa poco a poco."""
    for o in objetos:
        for w in o.data.vertices:
            p = w.co
            # La manga no: solo el cuerpo de la túnica.
            aprieta = v.suave(0.205, 0.160, abs(sitio[w.index][0])) if o.name == "tunica" else 1
            if aprieta == 0 or abs(p.x) > 0.20 or not FAJA_BAJA - 0.06 < p.z < FAJA_ALTA + 0.09:
                continue
            r = math.hypot(p.x, p.y - CENTRO_Y)
            j = (math.atan2(p.x, CENTRO_Y - p.y) / (2 * math.pi) % 1) * n
            suelta = max(p.z - FAJA_ALTA + 0.008, FAJA_BAJA + 0.008 - p.z, 0)
            tope = radio(j, min(max(p.z, FAJA_BAJA), FAJA_ALTA)) - (0.004 if o.name == "gasa" else 0.006 if o.name == "tunica" else 0.008) + 1.1 * suelta
            if r > tope:
                k = 1 + (tope / r - 1) * aprieta
                p.x, p.y = p.x * k, CENTRO_Y + (p.y - CENTRO_Y) * k
        if o.name != "tunica":  # Debajo de la faja la falda se abre sin escalón.
            p = [w.co.copy() for w in o.data.vertices]
            for w, liso in zip(o.data.vertices, alisar(o.data, p, 12)):
                w.co = w.co.lerp(liso, v.suave(0.90, 0.96, w.co.z - SUBE) * v.suave(1.02, 1.00, w.co.z - SUBE))
        o.data.update()


def faja(rig, radio, mats):
    n = 96
    r = [radio(j, 1.07 + SUBE) for j in range(n)]
    vuelta = 2 * math.pi * sum(r) / n
    en = lambda j, z, fuera=0.0: Vector((math.sin(2 * math.pi * j / n) * (radio(j % n, z) + fuera), CENTRO_Y - math.cos(2 * math.pi * j / n) * (radio(j % n, z) + fuera), z))
    alto, bajo = FAJA_ALTA, FAJA_BAJA
    piezas = [puesta("faja", rig, [[en(j, alto + (bajo - alto) * i / 8, 0.0025 * math.sin(math.pi * i / 8)) for j in range(n)] for i in range(9)],
                     lambda i, j: (en_franja("faja", i / 8), j / n * round(vuelta / sedas.BROCADO)), True, mats["brocado"], pesos_talle)]
    for nombre, z in (("alto", alto), ("bajo", bajo)):  # Vivos de seda en las dos orillas.
        tubo = [[en(j, z + 0.0048 * math.cos(a), 0.001 + 0.0048 * math.sin(a)) for j in range(n)] for a in (2 * math.pi * k / 6 for k in range(7))]
        piezas.append(puesta(f"faja-vivo-{nombre}", rig, tubo, lambda i, j: (j / n * 2, i * 0.01), True, mats["seda"], pesos_talle))
    # Banda de seda anudada en medio, con arrugas a lo largo.
    arruga = lambda i, j: 0.0055 + 0.0022 * math.sin(i * 1.9 + 1.3 * math.sin(j * 0.13)) + 0.0010 * math.sin(i * 3.1 + j * 0.21)
    ancho = lambda j: 0.019 + 0.003 * math.sin(j * 0.19 + 1)
    piezas.append(puesta("faja-banda", rig, [[en(j, 1.068 + SUBE + 0.004 * math.sin(j * 0.13) + ancho(j) * (1 - 2 * i / 8), 0 if i in (0, 8) else arruga(i, j)) for j in range(n)] for i in range(9)],
                         lambda i, j: (j / n * 2, i * 0.02), True, mats["seda"], pesos_talle))
    return piezas, en


GAZAS, VUELO_GAZA, NUDO = (0.085, 0.070), 0.022, (0.017, 0.021, 0.013)  # Del lazo de la faja: largo de cada gaza, lo que se despegan y el nudo.
CABO_SALE = 0.013  # Lo que se separan los cabos de la falda.


def lazo(rig, arbol, en, mats, sigue):
    """Nudo a su derecha, con dos gazas y dos cabos largos que caen sobre la falda."""
    j0 = 96 - 13
    c = en(j0, 1.066 + SUBE, 0.012)
    d = (c - Vector((0, CENTRO_Y, c.z))).normalized()
    lateral = Vector((0, 0, 1)).cross(d).normalized()
    talle = lambda p: {"Hips": 0.5, "Spine": 0.5}
    piezas = []

    def tira(nombre, eje, ancho, normal, pesos, mat="seda"):
        filas = []
        for i, p in enumerate(eje):
            t = (eje[min(i + 1, len(eje) - 1)] - eje[max(i - 1, 0)]).normalized()
            n = normal(i / (len(eje) - 1))
            cruz = t.cross(n).normalized()
            w = ancho(i / (len(eje) - 1))
            filas.append([p + cruz * w * (k / 5 - 0.5) + n * 0.0035 * math.cos(k * 1.9 + i * 0.12) for k in range(6)])
        largo = sum((b - a).length for a, b in zip(eje, eje[1:]))
        piezas.append(puesta(nombre, rig, filas, lambda i, j: (j / 5 * 0.045 / sedas.DAMASCO, i / len(eje) * largo / sedas.DAMASCO), False, mats[mat], pesos))

    for s, largo in zip((1, -1), GAZAS):
        meta = lateral * s * 0.85 + Vector((0, 0, -0.55))
        eje = [c + meta * largo * math.sin(math.pi * t) ** 0.8 + d * (0.004 + VUELO_GAZA * math.sin(2 * math.pi * t)) + Vector((0, 0, 0.012 * math.cos(math.pi * t))) for t in np.linspace(0, 1, 22)]
        tira(f"faja-gaza{s}", eje, lambda t: 0.018 + 0.026 * math.sin(math.pi * t), lambda t: (d * math.cos(math.pi * t) + meta * math.sin(math.pi * t)).normalized(), talle)
    nudo = [[c + d * 0.006 + (lateral * math.cos(a) * math.sin(b) * NUDO[0] + Vector((0, 0, 1)) * math.cos(b) * NUDO[1] + d * math.sin(a) * math.sin(b) * NUDO[2]) for a in np.linspace(0, 2 * math.pi, 13)[:-1]] for b in np.linspace(0.02, math.pi - 0.02, 9)]
    piezas.append(puesta("faja-nudo", rig, nudo, lambda i, j: (j * 0.012, i * 0.012), True, mats["seda"], talle))
    for s, bajo in ((1, 0.36), (-1, 0.25)):
        eje = []
        for t in np.linspace(0, 1, 40):
            z = c.z - 0.010 - (c.z - bajo) * t
            q = c + lateral * s * (0.006 + 0.020 * t ** 0.6)
            rumbo = Vector((q.x, q.y - CENTRO_Y, 0)).normalized()
            choque = arbol.ray_cast(Vector((0, CENTRO_Y, z)) + rumbo * 0.8, -rumbo, 0.8)[0]
            r = (choque - Vector((0, CENTRO_Y, z))).length if choque else 0.15
            eje.append(Vector((0, CENTRO_Y, z)) + rumbo * (r + CABO_SALE + 0.004 * s))
        for _ in range(10):
            eje = [eje[0]] + [(a + 2 * b + e) / 4 for a, b, e in zip(eje, eje[1:], eje[2:])] + [eje[-1]]
        tira(f"faja-cabo{s}", eje, lambda t: 0.020 + 0.026 * v.suave(0, 0.18, t), lambda t: d, sigue, "lazo")
    return piezas


def sombrear(objetos, rayos=20, alcance=0.16, tiñe=True):
    """Pinta en cada punto lo tapado que está por la ropa de alrededor y, si `tiñe`, el tono de la seda roja."""
    todo = de_objetos(*[o for o in objetos if o.name not in ("gasa", "joya-collar")])
    # Las mangas se mueven: su sombra no puede quedarse pintada en la falda ni en la faja.
    sin_mangas = de_objetos(*[o for o in objetos if o.name not in ("gasa", "joya-collar", "tunica") and not o.name.startswith(("medallon", "forro"))])
    azar = np.random.default_rng(4)
    rumbos = azar.normal(size=(rayos, 3))
    rumbos /= np.linalg.norm(rumbos, axis=1)[:, None]
    rumbos = [Vector(r) for r in rumbos]
    for o in objetos:
        if "mechon" in o.data.color_attributes:
            continue
        arbol = sin_mangas if o.name.startswith(("falda", "gasa", "faja")) else todo
        capa = o.data.color_attributes.new("mechon", "FLOAT_COLOR", "POINT")
        velo = {g.index for g in o.vertex_groups if "Arm" in g.name or "Manga" in g.name}
        de_seda = o.data.materials[0].name == "seda"
        brocada = {k for c in o.data.polygons if c.material_index for k in c.vertices}
        valores = []
        for w in o.data.vertices:
            libre = 0.0
            for r in rumbos:
                r = r if r.dot(w.normal) > 0 else -r
                choque = arbol.ray_cast(w.co + w.normal * 0.006, r, alcance)
                libre += 1 if choque[0] is None else 0.75 * (choque[3] / alcance) ** 0.7
            luz = 0.30 + 0.70 * (libre / rayos) if o.name != "gasa" else 1.0
            if o.name == "faja" or o.name.startswith("forro"):  # Lisos y a la vista: apenas se tapan.
                luz = 0.6 + 0.4 * luz
            tono = Vector((1, 1, 1))
            if de_seda and w.index not in brocada and not o.name.startswith("pintada"):
                en_manga = sum(g.weight for g in w.groups if g.group in velo)
                tono = Vector(sedas.HONDO).lerp(tono, 0.45 if o.name.startswith("faja") else 0.25 * v.suave(0.3, 1.0, en_manga))
            if o.name.startswith("faja-vivo"):  # Ribete anaranjado.
                tono = Vector((1, 1, 0.7))
            # En la seda roja la sombra se tiñe: el rojo rebota entre los pliegues.
            if not tiñe:
                valores += [luz, luz, luz, 1]
                continue
            valores += [tono.x * luz ** 0.8, tono.y * luz ** 1.15, tono.z * luz ** 1.15, 1]
        capa.data.foreach_set("color", valores)


def guardar(objetos, rig):
    """Deshace la postura: lo que se exporta es la ropa en la pose de modelado."""
    for o in objetos:
        for w, m in zip(o.data.vertices, telas.matrices(o, rig)):
            w.co = m.inverted_safe() @ w.co
        v.unir(o, rig)
    bpy.context.view_layer.update()
    for o in objetos:
        telas.orientar(o, rig)


def vestir(cuerpo, rig):
    """Viste a la protagonista. Deja el esqueleto como estaba."""
    acciones = animacion.animar(rig)
    rig.animation_data.action = acciones["Vestirse"]
    bpy.context.scene.frame_set(0)
    postura = {b.name[len(H):]: b.rotation_quaternion.copy() for b in rig.pose.bones if any(k in b.name for k in ("Shoulder", "Arm", "Hand"))}
    mats = sedas.materiales()
    paño, final, sitio = tunica(cuerpo, rig, postura)
    maniqui = telas.copia_en_postura(cuerpo, "maniqui")
    piel = de_objetos(maniqui)
    for ondas in (4, 5, 6):  # Se aparta y se redondea por turnos: apartada sin más, quedaría un pellizco.
        final = librar_munecas(paño.data, final, sitio, piel)
        redondear_puños(final, sitio, ondas)
    final = librar_munecas(paño.data, final, sitio, piel, 0.008)
    busca = Paño(final, sitio)
    huesos_manga(rig, busca)
    coser_tunica(paño, rig, final, sitio, mats)
    roja = falda("falda", rig, cuerpo, [maniqui], mats["falda"], 0.007, FALDA_BAJA, 0.47)
    huesos_ruedo(rig)
    abrir_bajo(roja)
    gasa = velo(roja, rig, mats["gasa"])
    radio = talle_de(maniqui)
    ceñir([paño, roja, gasa], radio, sitio)
    prendas = [paño, roja, gasa, *costuras(gasa, rig, mats), *adornos_manga(rig, busca, mats)]
    entallar(paño, maniqui, sitio)
    asentar_escote(paño, maniqui)
    cosido = como_la_tunica(paño, sitio)
    prendas += cuello(rig, maniqui, paño, radio, mats, cosido)
    abrir_escote(paño)
    ceñida, en = faja(rig, radio, mats)
    prendas += ceñida + lazo(rig, de_objetos(gasa), en, mats, pesos_de(gasa))
    prendas += joyas(rig, de_objetos(*prendas), en, mats, pesos_de(gasa), cosido)
    sombrear(prendas)
    bpy.data.objects.remove(maniqui, do_unlink=True)
    guardar(prendas, rig)
    rig.animation_data.action = None
    for a in acciones.values():
        bpy.data.actions.remove(a)
    for b in rig.pose.bones:
        b.matrix_basis.identity()
    bpy.context.view_layer.update()
    v.zapatos(cuerpo, rig, mats["zapato"])
    for lado in ("Left", "Right"):
        zapato = bpy.data.objects[f"zapato-{lado}"]
        teñir(zapato, [tuple(0.7 * k for k in sedas.HONDO)] * len(zapato.data.vertices))
    return prendas
