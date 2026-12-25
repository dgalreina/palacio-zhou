"""Genera al joven de la corte que espera en el salón: un adulto de unos 25
años, de melena larga medio recogida y túnica gris cruzada bajo un manto azul niebla. Comparte con la
protagonista las herramientas (cuerpo, falda, peinado y movimiento).

Uso (Blender 5.3 con el complemento MPFB y sus paquetes de recursos):
  blender --background --python blender/cortesano.py -- [--blend SALIDA]
      [--glb SALIDA] [--capturas CARPETA] [--solo-cara]
"""
import math
import os
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import animacion
import barba
import bordado
import protagonista as base
import ropaje
import rostro
import telas
import vestuario as v
from mechones import FONDO, LUZ, RAIZ, SUELTO, TIRAS, TOPE, material_melena, textura_mechones

# --- Aspecto ----------------------------------------------------------------

FENOTIPO = {
    "gender": 1.0,
    "age": 0.53,
    "muscle": 0.40,
    "weight": 0.42,
    "proportions": 0.9,
    "height": 0.62,
    "cupsize": 0.5,
    "firmness": 0.5,
    "race": {"asian": 0.8, "caucasian": 0.2, "african": 0.0},
}
RASGOS = {
    "head-oval": 0.45,
    "head-invertedtriangular": 0.35,
    "head-fat-decr": 0.6,
    "head-scale-horiz-decr": 0.6,
    "nose-scale-horiz-decr": 0.25,
    "nose-width1-decr": 0.3,
    "nose-width2-decr": 0.35,
    "nose-width3-incr": 0.15,
    "nose-point-width-decr": 0.35,
    "nose-greek-incr": 0.2,
    "nose-point-up": 0.35,
    "nose-base-up": 0.2,
    "chin-triangle": 0.15,
    "chin-width-decr": 0.35,
    "mouth-scale-vert-decr": 0.7,
    "mouth-cupidsbow-incr": 0.4,
    "mouth-angles-up": 0.5,
    "neck-scale-horiz-decr": 0.15,
    "torso-scale-horiz-decr": 0.65,
    "torso-scale-depth-decr": 0.35,
    "torso-muscle-pectoral-decr": 1.0,
    "torso-muscle-dorsi-decr": 0.7,
}
LADOS = {"eye-scale-incr": 1.0, "eye-height2-decr": 0.1, "eye-corner2-up": 0.15, "cheek-bones-incr": 0.3, "cheek-volume-decr": 0.05,
         "upperarm-scale-horiz-decr": 0.6, "upperarm-scale-depth-decr": 0.4, "upperarm-shoulder-muscle-decr": 1.0}
TONO = (237, 199, 195)  # Piel clara.
PIEL = "young_asian_male"
CEJAS = "eyebrow012"
ALTURA = 1.80

# La ropa se diseñó sobre el cuerpo de ella: él se viste con el cuello a la
# misma altura y al final se lleva a su estatura.
ALTURA_CUELLO = 1.424

CASTANO = (0.108, 0.088, 0.085)  # Ceniza plateado, como en referencias/dan-cara.jpg: frío de más, porque la luz del palacio es cálida.
# La melena cuelga de cadenas de huesos que el juego mueve con inercia (src/melena.ts): las de la espalda y,
# a cada lado, una para lo que cae por delante del hombro. (altura de la que cuelgan, hasta dónde llegan, tramos)
CADENAS = {"Melena": (1.47, 1.06, 5), "Frente": (1.45, 1.16, 4)}
MEDIA_ESPALDA, CUANTAS_CADENAS = 0.115, 7

# Recogido pequeño por detrás de la coronilla: de frente solo se ve el volumen.
MONO = Vector((0, 0.80, 0.60)).normalized()
# Nacimiento del pelo, con pico en el centro de la frente y entradas a los lados
# (ver vestuario.py). Por detrás solo se recoge la mitad de arriba.
NACIMIENTO = [(0.0, 1.99), (0.16, 1.90), (0.38, 1.80), (0.62, 1.79), (0.85, 1.85), (1.10, 1.92), (1.30, 1.72),
              (1.46, 1.52), (1.70, 1.32), (2.2, 1.20), (math.pi, 1.14)]

# Borde del cuello: (altura, distancia al centro). El lado izquierdo cruza sobre
# el derecho y muere en la faja; el derecho acaba debajo de él.
BORDE = [(1.06, -0.092), (1.12, -0.070), (1.19, -0.042), (1.26, -0.012), (1.32, 0.016), (1.37, 0.038), (1.41, 0.056), (1.45, 0.070)]

# ---------------------------------------------------------------------------


def borde_x(z):
    for (z0, x0), (z1, x1) in zip(BORDE, BORDE[1:]):
        if z <= z1:
            return x0 + (x1 - x0) * max((z - z0) / (z1 - z0), 0)
    return BORDE[-1][1]


def escalar(factor):
    m = Matrix.Scale(factor, 4)
    for datos in {o.data for o in bpy.data.objects if o.type in ("MESH", "ARMATURE")}:
        datos.transform(m)


def aplanar_pecho(cuerpo, cuerpo_bvh):
    """Lo que tapa la ropa: del cuello a la faja, en línea recta, para que la tela caiga a plomo."""
    alto, bajo = 1.395, 1.10

    def frente(x, z):
        ys = [q.y for q in (cuerpo_bvh.ray_cast(Vector((x + d, -0.6, z)), Vector((0, 1, 0)), 1)[0] for d in (-0.02, 0, 0.02)) if q]
        return sum(ys) / len(ys) if ys else None

    lineas = {k: (frente(k * 0.01, alto), frente(k * 0.01, bajo)) for k in range(-19, 20)}
    for w in cuerpo.data.vertices:
        p = w.co
        if not (bajo < p.z < alto and abs(p.x) < 0.18 and p.y < -0.02):
            continue
        k = math.floor(p.x / 0.01)
        a, b = lineas[k], lineas[k + 1]
        if None in a + b:
            continue
        t, f = (p.z - bajo) / (alto - bajo), p.x / 0.01 - k
        recta = (a[1] + (a[0] - a[1]) * t) * (1 - f) + (b[1] + (b[0] - b[1]) * t) * f
        p.y += (recta - p.y) * v.suave(0.175, 0.125, abs(p.x)) * v.suave(-0.02, -0.06, p.y)
    cuerpo.data.update()


def retocar(objeto, cambio):
    """Aplica `cambio` a los píxeles (n, 4) de la textura de un objeto."""
    for nodo in objeto.data.materials[0].node_tree.nodes:
        if nodo.type == "TEX_IMAGE" and nodo.image:
            pixeles = np.empty(len(nodo.image.pixels), np.float32)
            nodo.image.pixels.foreach_get(pixeles)
            nodo.image.pixels.foreach_set(cambio(pixeles.reshape(-1, 4)).ravel())
            nodo.image.pack()


def arreglar_mirada():
    """Pestañas oscuras; ojos y cejas propios (rostro.py)."""

    def pestañas(p):
        p[:, :3] *= 0.15
        p[:, 3] = np.clip(p[:, 3], 0, 1) * 0.55
        return p

    retocar(next(o for o in bpy.data.objects if "eyelash" in o.name), pestañas)
    # Las cejas van pintadas en la piel (rostro.py).
    bpy.data.objects.remove(next(o for o in bpy.data.objects if "eyebrow" in o.name), do_unlink=True)


def en_antebrazo(rig, p):
    """Posición a lo largo del antebrazo: 0 en el codo y 1 en la muñeca."""
    codo, muneca = v.hueso(rig, "LeftForeArm"), v.hueso(rig, "LeftHand")
    eje = muneca - codo
    return (Vector((abs(p.x), p.y, p.z)) - codo).dot(eje) / eje.length_squared


# --- Melena -----------------------------------------------------------------


def tramo(nombre, z):
    """En qué hueso de su cadena cae la altura `z`, y cuánto del siguiente."""
    alto, bajo, tramos = CADENAS[nombre]
    t = min(max((alto - z) / (alto - bajo) * tramos - 0.5, 0), tramos - 1)
    i = min(int(t), tramos - 2)
    return ((i, 1 - t + i), (i + 1, t - i))


def pesos_melena(p, frente=0):
    """Arriba, de la cabeza; lo que cae, entre las dos cadenas de la espalda más cercanas, o de la de delante de ese lado."""
    cabeza = v.suave(1.42, 1.52, p.z)
    q = (min(max(p.x / MEDIA_ESPALDA, -1), 1) + 1) / 2 * (CUANTAS_CADENAS - 1)
    c = min(int(q), CUANTAS_CADENAS - 2)
    atras = 0 if frente else 1
    reparto = {"Head": cabeza}
    for nombre, numero, cuanto in (("Melena", c, (1 - q + c) * atras), ("Melena", c + 1, (q - c) * atras), ("Frente", int(frente > 0), 1 - atras)):
        for i, w in tramo(nombre, p.z):
            if cuanto * w * (1 - cabeza) > 0.002:
                reparto[f"{nombre}{numero}_{i}"] = cuanto * w * (1 - cabeza)
    mayores = dict(sorted(reparto.items(), key=lambda r: -r[1])[:4])
    total = sum(mayores.values())
    return {k: w / total for k, w in mayores.items() if w > 0}


def cadenas_melena(rig, tras, delante):
    """Los huesos de la melena, por la espalda y por delante de cada hombro."""
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    huesos = rig.data.edit_bones
    lineas = [(f"Melena{k}", "Melena", MEDIA_ESPALDA * (2 * k / (CUANTAS_CADENAS - 1) - 1), lambda x, z: tras(x, z) + 0.02) for k in range(CUANTAS_CADENAS)]
    lineas += [(f"Frente{int(s > 0)}", "Frente", 0.115 * s, None) for s in (-1, 1)]
    for cadena, tipo, x, fondo in lineas:
        alto, bajo, tramos = CADENAS[tipo]
        padre, puntos = huesos[v.H + "Spine2"], []
        for i in range(tramos + 1):
            z = alto + (bajo - alto) * i / tramos
            y = fondo(x, z) if fondo else min(delante(x, 1.36), delante(x, 1.30)) - 0.012
            puntos.append(Vector((x, y, z)))
        for i in range(tramos):
            b = huesos.new(f"{v.H}{cadena}_{i}")
            b.head, b.tail, b.parent, b.use_deform = puntos[i], puntos[i + 1], padre, True
            padre = b
    bpy.ops.object.mode_set(mode="OBJECT")


def cabellera(cuerpo, rig, ropa, centro, casco):
    """Todo el pelo visible: cientos de tiras finas con transparencia, en capas.
    Debajo solo queda un fondo opaco para que no asome la piel."""
    azar = np.random.default_rng(4)
    rgb, alfa, normal = textura_mechones(azar, CASTANO, 0.65)
    tiras = material_melena(rgb, alfa, normal)
    cabeza = v.arbol(cuerpo)
    vertices, caras, uvs, pesos, colores = [], [], [], [], []

    def brillo_caido(t):
        return 0.72 + 0.28 * v.suave(0, 0.22, t) + 0.10 * math.sin(9 * t)

    def brillo_peinado(t):
        """De la raíz, en sombra, a la cresta del arco, que es donde da la luz."""
        sube = 1 - t
        return 0.66 + 0.52 * v.suave(0.02, 0.24, sube) - 0.30 * v.suave(0.34, 0.75, sube)

    def aparta(puntos):
        """Saca de la ropa las filas que la atraviesan, sin quebrar el mechón."""
        falta, hacia = [0.0] * len(puntos), []
        for i, fila in enumerate(puntos):
            medio = fila[len(fila) // 2]
            radial = Vector((medio.x, medio.y - centro.y, 0)).normalized()
            hacia.append(radial)
            for p in fila:
                if p.z < 1.52:
                    choque = ropa.ray_cast(p + radial * 0.12, -radial, 0.12 + 0.05)[0]
                    if choque:
                        falta[i] = max(falta[i], 0.009 - (p - choque).dot(radial))
        falta = [max(falta[max(i - 2, 0):i + 3]) for i in range(len(falta))]
        for _ in range(3):
            falta = [(falta[max(i - 1, 0)] + 2 * f + falta[min(i + 1, len(falta) - 1)]) / 4 for i, f in enumerate(falta)]
        return [[p + d * min(f, 0.10) for p in fila] for fila, d, f in zip(puntos, hacia, falta)]

    def tras(x, z):
        choque = ropa.ray_cast(Vector((x, 0.6, z)), Vector((0, -1, 0)), 1)[0]
        return choque.y if choque else 0.05

    def delante(x, z):
        choque = ropa.ray_cast(Vector((x, -0.6, z)), Vector((0, 1, 0)), 1)[0]
        return choque.y if choque else -0.08

    pecho_y = (delante(0.10, 1.34) + tras(0.10, 1.34)) / 2

    def posar(p, grosor=0.003):
        """Saca un punto de la ropa, hacia arriba en el hombro y hacia delante en el pecho."""
        if p.z > 1.54:
            return p
        d = (p - Vector((0.6 * p.x, pecho_y, min(p.z, 1.34)))).normalized()
        choque = ropa.ray_cast(p + d * 0.08, -d, 0.16)[0]
        falta = grosor - (p - choque).dot(d) if choque else 0
        return p + d * falta if falta > 0 else p

    def soltar(hilos, grosores, pasos=260):
        """Deja caer unos mechones: pesan, no se estiran, chocan con la cabeza y se posan en los hombros.
        Los cuatro primeros puntos de cada uno están sujetos al peinado."""
        X = np.array([[tuple(p) for p in hilo] for hilo in hilos])
        largo = np.linalg.norm(np.diff(X, axis=1), axis=2)
        antes, sujeto = X.copy(), X[:, :4].copy()
        for paso in range(pasos):
            vuela = (X - antes) * 0.93
            antes = X.copy()
            X = X + vuela + np.array([0, 0, -0.0005])
            for _ in range(3):
                X[:, 1:-1] += 0.10 * ((X[:, :-2] + X[:, 2:]) / 2 - X[:, 1:-1])  # El pelo tira a recto.
                X[:, :4] = sujeto
                for i in range(3, X.shape[1] - 1):
                    d = X[:, i + 1] - X[:, i]
                    X[:, i + 1] = X[:, i] + d * (largo[:, i] / np.maximum(np.linalg.norm(d, axis=1), 1e-6))[:, None]
            for k, grosor in enumerate(grosores):
                for i in range(4, X.shape[1]):
                    q = Vector(X[k, i])
                    if q.z > 1.45:
                        eje = Vector((0, centro.y, q.z))
                        d = (q - eje).normalized()
                        choque = cabeza.ray_cast(eje + d * 0.2, -d, 0.2)[0]
                        if choque and (q - choque).dot(d) < grosor and (choque - eje).length < 0.13:
                            q = choque + d * grosor
                    fuera = posar(q, grosor)
                    if fuera != Vector(X[k, i]):
                        X[k, i] = fuera
                        antes[k, i] += (X[k, i] - antes[k, i]) * 0.6  # Roza con la tela: no resbala del todo.
        return [[Vector(q) for q in hilo] for hilo in X]

    def brillo_nacido(t):
        """Sale de debajo del peinado con su mismo tono y se oscurece al caer."""
        return (0.72 + 0.28 * v.suave(0, 0.16, t)) * (1.24 - 0.28 * v.suave(0.05, 0.40, t)) + 0.06 * math.sin(9 * t)

    def tira(puntos, m, luz=1.0, brillo=brillo_caido, frente=0, posada=False, trozo=0.96):
        """Añade una tira; `puntos` va por filas, de la raíz a la punta. `trozo`, cuánto del dibujo coge a lo ancho: si a
        una muy fina se le da entero, de lejos sus pelos se deshacen en motas."""
        filas, columnas = len(puntos), len(puntos[0])
        for _ in range(2):
            for i in range(1, filas - 1):
                puntos[i] = [(a + 2 * b + d) / 4 for a, b, d in zip(puntos[i - 1], puntos[i], puntos[i + 1])]
        puntos = [[posar(p) for p in fila] for fila in puntos] if posada else aparta(puntos)
        # Sin llegar a los bordes de la textura, que se repite.
        orilla = 0.02 if trozo > 0.9 else azar.uniform(0.14, 0.86 - trozo)
        uv = lambda i, j: ((m + orilla + trozo * j / (columnas - 1)) / len(TIRAS), 0.994 - 0.988 * i / (filas - 1))
        vs, c, u, _ = v.rejilla(puntos, uv, False, lambda i, j: 0)
        n = len(vertices)
        vertices.extend(vs)
        caras.extend([tuple(n + k for k in cara) for cara in c])
        uvs.extend(u)
        for k, p in enumerate(vs):
            pesos.append(pesos_melena(p, frente))
            # Su izquierda, algo más clara.
            claro = v.suave(-0.07, 0.09, p.x)
            q = luz * brillo((k // columnas) / (filas - 1)) / TOPE
            colores.append([min(q * (a_ + (b_ - a_) * claro), 1) for a_, b_ in ((0.98, 1.20), (0.96, 1.18), (0.95, 1.16))] + [1])

    # 1. Lo recogido: del moño al nacimiento, siguiendo el casco y cruzándose.
    alto, vuelta = len(casco), len(casco[0])

    def en_casco(i, j):
        i = min(max(i, 0), alto - 1.001)
        a, b = int(i), int(math.floor(j))
        fi, fj = i - a, j - b
        fila = lambda k: casco[k][b % vuelta].lerp(casco[k][(b + 1) % vuelta], fj)
        return fila(a).lerp(fila(a + 1), fi)

    cadenas_melena(rig, tras, delante)
    filas, arranque = 30, centro.z + 0.070

    def caida(th, fin, separa, fase, onda):
        radio, hilo = 0.0, []
        for i in range(filas):
            t = i / (filas - 1)
            z = arranque + (fin - arranque) * t
            d = Vector((math.sin(th), math.cos(th), 0))
            eje = Vector((0, centro.y, z))
            choque = cabeza.ray_cast(eje + d * 0.3, -d, 0.3)[0] if z > 1.47 else None
            radio = max(radio * 0.984, (choque - eje).length if choque else 0)
            fuera = 0.004 + separa * v.suave(0.05, 0.35, t)
            arriba = eje + d * (radio + fuera)
            x = arriba.x * (1.12 - 0.20 * v.suave(0.5, 1, t)) + onda * math.sin(5 * t + fase) * v.suave(0.25, 0.8, t)
            abajo = Vector((x, tras(x, z) + fuera + 0.4 * onda * math.cos(6 * t + fase), z))
            hilo.append(arriba.lerp(abajo, v.suave(1.49, 1.39, z)))
        return hilo

    def peinado(j0, medio, tipo, alza, levanta, abre, fase, serpea, nace=0.0, cae=0.0, onda=0.006, filas_=20, barre=1.0, luz=1.0, afina=False):
        """Un mechón desde el recogido (arriba) hasta el nacimiento del pelo. `abre`
        lo aparta del centro al subir y `levanta` lo despega nada más nacer."""
        hilos = []
        for col in range(3):
            hilo = []
            for i in range(filas_):
                t = i / (filas_ - 1)  # 1 en la frente, 0 en el recogido.
                sube = 1 - t
                desvio = abre * math.sin(math.pi * min(sube, 1) ** barre) + serpea * math.sin(6 * t + fase)
                p = en_casco((alto - 1) * sube + nace * t, j0 + desvio + medio * (col - 1) * (1 - 0.45 * t if afina else 0.55 + 0.45 * t))
                bulto = v.suave(0, 0.20, sube) * (1 - 0.75 * v.suave(0.35, 1, sube))
                if cae:
                    bulto = 0.4 + 0.6 * math.sin(math.pi * min(sube, 1))
                hilo.append(p + (p - centro).normalized() * (alza * (0.25 + 0.75 * v.suave(0, 0.1, sube)) + levanta * bulto
                                                             + 0.0010 * (col == 1)))
            if cae:
                # Deja el casco donde más sobresale, no donde ya se mete hacia la nuca.
                corte = max(range(filas_ // 2, filas_), key=lambda i: math.hypot(hilo[i].x, hilo[i].y - centro.y))
                hilo = hilo[:corte + 1]
                p = hilo[-1]
                th = max(-1.75, min(1.75, math.atan2(p.x, p.y - centro.y)))
                resto = caida(th, p.z - cae, 0.014 + alza, fase, onda)
                # Sale del casco a su misma altura y se va posando en la melena.
                salto = p - min(resto, key=lambda q: abs(q.z - p.z))
                salto.z = 0
                resto = [q + salto * v.suave(0.20, 0, p.z - q.z) for q in resto if q.z < p.z - 0.022]
                hilo, _ = v.curva(hilo[:-1] + resto[::2], 30)
            hilos.append(hilo)
        tira([list(f) for f in zip(*hilos)], tipo, luz, brillo_caido if cae else brillo_peinado)

    elige = lambda grupo: int(grupo[azar.integers(len(grupo))])
    # Fondo tupido y en sombra, pegado al casco.
    for k in range(170):
        peinado(vuelta * k / 170, azar.uniform(1.8, 2.8), elige(RAIZ if k % 2 and not 0.37 < k / 170 < 0.63 else FONDO), 0.0012 + 0.001 * azar.random(), 0.002,
                0, azar.random() * 6, 0.3, nace=azar.uniform(0, 1.2), cae=azar.uniform(0.10, 0.30) if 0.37 < k / 170 < 0.63 else 0)
    # El flequillo se abre desde el pico con la raya a su izquierda: casi todo barre
    # hacia su derecha, tumbado, y el resto hacia el otro lado, más corto y pegado.
    print(f"CASCO {alto} filas, {vuelta} columnas")
    raya = 0.17
    for g in range(118):
        derecha, sube_raya = g % 3 < 2, 0.0  # Dos de cada tres, hacia su derecha.
        if g < 78:  # Nacen en la frente: cuanto más lejos de la raya, más tumbados.
            q = ((g // 3 * 2 + g % 3 if derecha else g // 3) + azar.uniform(0.1, 0.9)) / (52 if derecha else 26)
            q = q ** 1.25
        else:  # Nacen a lo largo de la raya, hacia atrás, y caen a cada lado.
            q, sube_raya = 0.0, azar.uniform(1, 17)
        gira = v.suave(-0.10, 0.26, q) if g < 78 else azar.uniform(0.35, 1)
        if derecha:
            a, abre = raya - q * (1 + raya), -vuelta * azar.uniform(0.120, 0.150) * gira * (1 - 0.50 * q)
            levanta, barre, serpea = azar.uniform(0.006, 0.019) * (1 - 0.65 * q), azar.uniform(0.62, 0.78), azar.uniform(0.3, 1.0)
        else:
            a, abre = raya + q * (1 - raya), vuelta * azar.uniform(0.070, 0.105) * gira * (1 - 0.45 * q)
            levanta, barre, serpea = azar.uniform(0.004, 0.012) * (1 - 0.6 * q), azar.uniform(0.75, 0.95), azar.uniform(0.5, 1.5)
        # Junto a la raya va bajo: si no, los dos lados dejan un hueco en la coronilla.
        levanta *= 0.4 if g >= 78 else 0.5 + 0.5 * v.suave(0, 0.25, q)
        j0, fase = a * vuelta * 0.27, azar.random() * 6
        # Cada mechón, con su anchura y su tono; por debajo, uno oscuro que marca el hueco.
        grande, tono = math.exp(azar.normal(0, 0.32)), math.exp(azar.normal(0, 0.27))
        for k in range(7):
            peinado(j0 + azar.normal(0, 0.55) * grande, azar.uniform(0.9, 1.7) * grande * (1.1 if k < 2 else 1), elige(LUZ if k > 1 else FONDO), 0.0016 + 0.0007 * k,
                    levanta * (1 if k > 1 else 0.7) + azar.uniform(-0.0006, 0.0008), abre * azar.uniform(0.97, 1.03), fase + azar.normal(0, 0.1), serpea * 0.6,
                    nace=sube_raya + (azar.uniform(0, 1.0) if k < 5 else azar.uniform(1, 4)), barre=barre, luz=(tono * azar.uniform(0.90, 1.12) if k > 1 else 0.72), afina=True)
        if q < 0.55:  # Pelitos sueltos, solo arriba: en la sien parecerían púas.
            peinado(j0 + azar.normal(0, 1.5), azar.uniform(0.5, 1.0), elige(SUELTO), 0.006, levanta + azar.uniform(0, 0.004),
                    abre * azar.uniform(0.85, 1.15), azar.random() * 6, azar.uniform(0.4, 1.0), nace=sube_raya + azar.uniform(0, 5), barre=barre, luz=1.15)
    # Por detrás el mechón no acaba en el casco: sigue y cae con la melena.
    for capa in range(6):
        for k in range(44):
            j0 = vuelta * (0.285 + 0.43 * (k + azar.random()) / 44)
            peinado(j0, azar.uniform(1.2, 2.4), elige(FONDO if capa < 2 else SUELTO if capa == 5 else (5,)), 0.002 + 0.0022 * capa,
                    azar.uniform(0, 0.004), azar.normal(0, 1.2), azar.random() * 6, azar.uniform(0.2, 0.8),
                    cae=azar.uniform(0.14, 0.42), onda=azar.uniform(0.008, 0.018), filas_=16, luz=math.exp(azar.normal(0, 0.17)) * (0.75 + 0.06 * capa))

    # 2. Lo suelto: baja pegado a la cabeza y luego a la espalda.
    hilos = [caida(1.40 * (2 * j / 39 - 1), 1.24, 0.011, 0, 0) for j in range(40)]
    vs, c, u, ind = v.rejilla([list(f) for f in zip(*([q[0] for q in aparta([[p] for p in hilo])] for hilo in hilos))],
                              lambda i, j: (j / 40 * 5, 0.95 - 0.6 * i / filas), False, lambda i, j: 0)
    v.crear("pelo-fondo", rig, vs, c, u, [bpy.data.materials["pelo"]], ind,
            [pesos_melena(p) for p in vs])
    for capa, (cuantas, fin, separa, abre) in enumerate(
            ((50, 1.06, 0.012, 1.78), (50, 1.07, 0.015, 1.74), (46, 1.09, 0.018, 1.68), (42, 1.12, 0.021, 1.60),
             (38, 1.15, 0.024, 1.54), (30, 1.09, 0.029, 1.62))):
        for k in range(cuantas):
            th = abre * (2 * (k + 0.5) / cuantas - 1) + azar.normal(0, 0.04)
            medio = azar.uniform(0.05, 0.12)
            final = fin + azar.uniform(-0.04, 0.08) + 0.06 * (th / abre) ** 2
            fase, sube, onda = azar.random() * 6, azar.uniform(-0.002, 0.003), azar.uniform(0.010, 0.022)
            hilos = [caida(th + medio * j, final, separa + sube + 0.003 * (j == 0), fase, onda) for j in (-1, 0, 1)]
            # Nace hundida, en punta y a distinta altura: encima de la oreja se vería el corte.
            puntos, hasta = [], azar.uniform(0.12, 0.30)
            for i, fila in enumerate(zip(*hilos)):
                sale = v.suave(0, hasta, i / (filas - 1))
                adentro = Vector((fila[1].x, fila[1].y - centro.y, 0)).normalized() * 0.012 * (1 - sale)
                puntos.append([fila[1].lerp(p, 0.1 + 0.9 * sale) - adentro for p in fila])
            tira(puntos, elige(FONDO if capa < 2 else SUELTO if capa == 5 else (5,)), math.exp(azar.normal(0, 0.13)) * (0.78 + 0.06 * capa))

    # 3. Mechones por delante de los hombros y pelos finos junto a la cara.
    def mechon(guia, ancho, m, s, frontal, luz=1.0, frente=0, pasos=22, posada=False):
        linea, _ = v.curva(guia, pasos)
        puntos = []
        for i, p in enumerate(linea):
            t = i / (pasos - 1)
            lateral = Vector((0.35, -0.94, 0)).lerp(Vector((1, 0, 0)), max(v.suave(0.1, 0.45, t), frontal)).normalized()
            lateral.x *= s
            normal = Vector((0, 0, 1)).cross(lateral).normalized() * s
            nace = 0.12 + 0.88 * v.suave(0, 0.24, t)  # En punta, para salir del peinado sin corte.
            puntos.append([p + lateral * ancho * nace * (1 - 0.72 * t ** 1.6) * (c / 2 - 0.5) + normal * 0.0025 * (c == 1)
                           for c in range(3)])
        fina = m == 5 and ancho < 0.010
        tira(puntos, m, luz, brillo_nacido, frente, posada, max(0.25, ancho / 0.016) if fina else 0.96)

    def pelillo(guia, ancho, luz, s, pasos=18, posada=False, brillo=brillo_nacido):
        """Un mechoncito muy fino que mira siempre hacia fuera, vaya hacia donde vaya, y acaba en punta."""
        linea, _ = v.curva(guia, pasos)
        puntos = []
        for i, p in enumerate(linea):
            t = i / (pasos - 1)
            va = (linea[min(i + 1, pasos - 1)] - linea[max(i - 1, 0)]).normalized()
            fuera = (p - centro if p.z > 1.56 else Vector((0.5 * p.x, p.y - centro.y, 0.02))).normalized()
            lado = va.cross(fuera).normalized() * ancho * (0.3 + 0.7 * v.suave(0, 0.2, t)) * (1 - 0.75 * t ** 1.5)
            puntos.append([p - lado / 2, p + fuera * 0.0004, p + lado / 2])
        tira(puntos, 5, luz, brillo, s, posada, 0.16)

    globos = next(o for o in bpy.data.objects if "low-poly" in o.name).data.vertices
    ojo_z = (min(w.co.z for w in globos) + max(w.co.z for w in globos)) / 2
    for s in (1, -1):
        for k in range(16):
            # De la sien hacia atrás, por encima de la oreja, hasta la melena.
            j0 = vuelta * (0.135 + 0.0062 * k + azar.normal(0, 0.003)) * s
            raiz, antes = en_casco(2.6, j0), en_casco(azar.uniform(4.5, 7.5), j0)
            fuera = (raiz - centro).normalized()
            antes -= fuera * 0.012  # Sale de debajo del peinado, sin corte.
            y, ancho = centro.y - 0.014 + 0.0034 * k, 0.090 + azar.uniform(-0.006, -0.002)
            guia = [antes, raiz - fuera * 0.001, Vector((ancho * s, (raiz.y + y) / 2 + 0.004, raiz.z - 0.022)),
                    Vector(((ancho + 0.003) * s, y, 1.530)), Vector(((ancho + 0.002) * s, y + 0.004, 1.485)),
                    Vector(((ancho + 0.006) * s, y - 0.004, 1.440))]
            mechon(guia, azar.uniform(0.012, 0.020), 5, s, 0.5, math.exp(azar.normal(0, 0.07)))

        # Una capa peinada hacia atrás sobre la oreja, que tapa donde arranca la melena.
        for k in range(72):
            q = (k + azar.random()) / 72
            giro, alto_, fase = vuelta * (0.150 + 0.110 * q + azar.normal(0, 0.003)) * s, 3.2 + 7.0 * q + azar.normal(0, 2.2), azar.uniform(0, 6)
            baja = caida((1.62 - 0.80 * q + azar.normal(0, 0.05)) * s, 1.30 + azar.uniform(-0.05, 0.06), 0.033 + 0.0012 * (k % 4), fase, 0.010)
            sale_z = en_casco(alto_, giro).z - 0.045 - 0.020 * azar.random()
            guia = []
            for i, (fila, hunde) in enumerate(((alto_ - 0.5, -0.003), (alto_ + 0.6, 0.009), (alto_ + 1.0, azar.uniform(0.013, 0.018)))):
                p = en_casco(max(fila, 1), giro * (0.90 + 0.12 * i))
                guia.append(p + (p - centro).normalized() * hunde)
            linea, _ = v.curva(guia + [p for p in baja if p.z < sale_z][::3], 28)
            ancho, puntos = azar.uniform(0.012, 0.021), []
            for i, p in enumerate(linea):
                t = i / 27
                va = (linea[min(i + 1, 27)] - linea[max(i - 1, 0)]).normalized()
                fuera = Vector((p.x, p.y - centro.y, 0)).normalized()
                lado = va.cross(fuera).normalized() * ancho * (0.05 + 0.95 * v.suave(0.02, 0.30, t)) * (1 - 0.6 * t ** 1.6)
                puntos.append([p + lado * (c / 2 - 0.5) + fuera * 0.0015 * (c == 1) for c in range(3)])
            tira(puntos, 6 if k % 9 == 0 else 5, math.exp(azar.normal(-0.02, 0.09)), brillo_nacido)

    def nacido(s, giro):
        raiz, sigue = en_casco(3.0, vuelta * giro * s), en_casco(0.6, vuelta * giro * s)
        fuera = (raiz - centro).normalized()
        return sigue, [raiz + fuera * 0.003, raiz.lerp(sigue, 0.5) + fuera * 0.009, sigue + fuera * 0.010]

    def hebras(guia, cuantas, junto, abre, ancho, s, luz, frente=0, riza=0.0, vuelo=(0, 0, 0)):
        """Un mechón ligero: muchas hebras finas que nacen juntas y se van abriendo, cada una con su largo y su tono."""
        guia, _ = v.curva(guia, 14)
        for k in range(cuantas):
            suelta, fase = Vector((azar.normal(0, 1), azar.normal(0, 0.6), 0)), azar.uniform(0, 6.3)
            acaba = azar.uniform(0.62, 1.0)
            hilo, hunde = [], azar.uniform(0.006, 0.018)  # No nacen todas a la misma altura: se vería una banda.
            for i, p in enumerate(guia):
                t = i / 13
                hilo.append(p + suelta * (junto + abre * t ** 1.5) + Vector(vuelo) * (t ** 2 * azar.uniform(0.9, 1.1))
                            + Vector((riza * math.sin(5.5 * t + 0.35 * fase), 0, 0)) * v.suave(0.1, 0.5, t)
                            - (p - centro).normalized() * hunde * v.suave(0.22, 0, t))
            hilo = hilo[:max(6, round(14 * acaba))]
            mechon(hilo, ancho * azar.uniform(0.7, 1.3), 5, s, 0.55, luz * math.exp(azar.normal(0, 0.20)), frente)

    # Su derecha: un mechón ligero que arquea desde la sien, roza la oreja y se va atrás.
    raiz, guia = nacido(-1, 0.102)
    for x, y, z in ((0.080, 0.010, 0.040), (0.087, 0.018, 0.010), (0.088, 0.026, -0.014), (0.092, 0.040, -0.040), (0.099, 0.052, -0.080), (0.104, 0.050, -0.130)):
        guia.append(Vector((-x, raiz.y + y, ojo_z + z)))
    hebras(guia, 24, 0.0024, 0.0040, 0.0055, -1, 1.12)
    # Su izquierda: hebras claras y sueltas junto a la mejilla, que ondulan y se unen a la melena.
    for g, (x_, largo) in enumerate(((0.000, 0.20), (0.004, 0.26), (0.008, 0.31))):
        raiz, guia = nacido(1, 0.092 + 0.012 * g)
        for t, x, y in ((0.14, 0.081, 0.006), (0.34, 0.089, 0.018), (0.56, 0.088, 0.022), (0.78, 0.099, 0.012), (1.0, 0.104 + x_, 0.000)):
            guia.append(Vector((x + 0.4 * x_, raiz.y + y + 0.004 * g, raiz.z - largo * t)))
        guia[0] = guia[0] - (guia[0] - centro).normalized() * 0.006  # Sale de debajo del peinado.
        hebras(guia, 7, 0.0030, 0.0085, 0.0038, 1, 0.92, frente=1, riza=0.009)
    # La melena que cae por delante: a su izquierda, casi toda; a su derecha, unos mechones ligeros.
    # Lo que nace en la sien baja junto al cuello y lo de detrás de la oreja, por lo ancho del hombro.
    guias, datos = [], []
    for s, capas, por_capa in ((1, 4, 8), (-1, 1, 5)):
        for capa in range(capas):
            for g in range(por_capa):
                q = (g + azar.uniform(0.2, 0.8)) / por_capa
                giro = (0.105 + 0.110 * q if s > 0 else 0.150 + 0.060 * q) * vuelta * s
                nace = 3.6 + 1.5 * capa + azar.uniform(-0.5, 0.5)
                raiz, sigue = en_casco(nace, giro), en_casco(max(nace - 2.4, 0.5), giro * 1.12)
                fuera = (raiz - centro).normalized()
                # Peinado hacia atrás hasta la oreja; de ahí para abajo ya cuelga.
                oreja = Vector(((0.093 + 0.0022 * capa + 0.004 * q) * s, centro.y - 0.022 + 0.044 * q, 1.540 - 0.006 * capa))
                hilo = [raiz - fuera * 0.013, sigue + fuera * (0.001 + 0.002 * capa)]
                hilo += [hilo[1].lerp(oreja, 0.5) + Vector((0.004 * s, 0.004, 0)), oreja]
                hombro = Vector(((0.108 + (0.080 if s > 0 else 0.030) * q) * s, pecho_y - 0.022 + 0.022 * q, 1.480 + 0.006 * capa))
                cae = Vector((0.16 * s * q, -0.72, -0.68)).normalized()
                mide = azar.uniform(0.36, 0.47) if s > 0 else azar.uniform(0.27, 0.38)
                linea, _ = v.curva([oreja, oreja.lerp(hombro, 0.5) + Vector((0.004 * s, 0, 0)), hombro, hombro + cae * 0.12, hombro + cae * 0.5], 200)
                # Puntos cada tanto, hasta su largo.
                paso, andado, ultimo = mide / 30, 0.0, linea[0]
                for p_ in linea[1:]:
                    andado += (p_ - ultimo).length
                    ultimo = p_
                    if andado >= paso * (len(hilo) - 3) and len(hilo) < 33:
                        hilo.append(p_.copy())
                while len(hilo) < 33:
                    hilo.append(hilo[-1] + cae * paso)
                guias.append(hilo)
                datos.append((s, capa, q))
    caidos = soltar(guias, [0.005 + 0.0045 * capa + 0.002 * (g % 2) for g, (s, capa, q) in enumerate(datos)])
    print("CAIDA", [tuple(round(c, 3) for c in h[k]) for h in caidos[:8:3] for k in (12, 20, 32)])
    for hilo, (s, capa, q) in zip(caidos, datos):
        lleno = s > 0
        # Los mechones vecinos ondulan casi a la vez, como una melena y no como hilos sueltos.
        fase, frec, tono = 2.2 * q + 0.7 * capa + azar.normal(0, 0.35), azar.uniform(8.5, 10.5), math.exp(azar.normal(0, 0.17)) * (0.80 + 0.07 * capa)
        riza, grueso = azar.uniform(0.010, 0.017), azar.uniform(0.0060, 0.0100) * (1 if lleno else 0.7)
        cuantas = 17 if lleno else 12
        for k in range(cuantas):
            # Las hebras de un mechón ondulan juntas, se abren a media altura y se juntan en la punta.
            a, propia, acaba = azar.normal(0, 1), azar.normal(0, 0.25), 1 if k < 4 else azar.uniform(0.72, 1.0)
            suelta = 2.1 if k % 8 == 7 else 1.0  # Alguna va por libre.
            guia = []
            for i, p in enumerate(hilo[:round(33 * acaba)]):
                t = i / 32
                va = (hilo[min(i + 1, 32)] - hilo[max(i - 1, 0)]).normalized()
                lado = va.cross(Vector((0, -1, 0.35))).normalized()
                junta = (0.35 + 0.65 * v.suave(0, 0.35, t)) * (1 - 0.70 * v.suave(0.55, 1, t))
                onda = riza * v.suave(0.15, 0.6, t) * (math.sin(frec * t + fase + propia) + 0.22 * math.sin(2.1 * frec * t + 2 * fase + propia))
                guia.append(p + lado * (a * grueso * junta * suelta + onda) + Vector((0, -0.0004 * (k % 6), 0.0002 * (k % 6))))
            guia = guia[:4] + guia[4::2]
            fondo = k < 3 and lleno
            mechon(guia, azar.uniform(0.012, 0.017) if fondo else azar.uniform(0.004, 0.008), 2 if fondo else 6 + k % 2 if k % 3 == 0 else 5, s, 0.55,
                   0.74 if fondo else tono * azar.uniform(0.75, 1.05) * (1.3 if k % 3 == 0 else 1), frente=s, pasos=24, posada=True)
        # Mechoncitos finos que acompañan al gordo con su misma onda, unos a cada lado: sin ellos parecería una tira.
        for m in range(4 if lleno else 5):
            aparte = (1 if m % 2 else -1) * azar.uniform(0.7, 2.3) * grueso + azar.normal(0, 0.003)
            alza_, corto, luz_ = azar.uniform(0.002, 0.009), azar.uniform(0.55, 1.0), tono * azar.uniform(0.95, 1.45)
            sale, desfase = azar.uniform(0.10, 0.35), azar.normal(0, 0.35)
            for h in range(3):
                roza, fin, guia = azar.normal(0, 0.0016), corto * azar.uniform(0.85, 1.0), []
                for i, p in enumerate(hilo[:max(round(33 * fin), 12)]):
                    t = i / 32
                    va = (hilo[min(i + 1, 32)] - hilo[max(i - 1, 0)]).normalized()
                    lado = va.cross(Vector((0, -1, 0.35))).normalized()
                    onda = riza * 1.15 * v.suave(0.15, 0.6, t) * math.sin(frec * t + fase + desfase)
                    guia.append(p + lado * ((aparte + roza * (1 + 2 * t)) * v.suave(sale - 0.1, sale + 0.35, t) + onda) + Vector((0.3 * s, -0.8, 0.3)) * alza_ * v.suave(0.05, 0.4, t))
                pelillo(guia[:4] + guia[4::2], azar.uniform(0.0022, 0.0042), luz_ * azar.uniform(0.9, 1.1), s, 20, True)
    # Del flequillo salen otros, peinados hacia atrás como los gordos: suben de la frente y se abren a un lado y a otro.
    for g in range(84):
        a = azar.uniform(-1, 1)
        lado = -1 if a < raya - 0.12 else 1 if a > raya + 0.12 else (-1 if g % 2 else 1)
        lejos_ = min(abs(a - raya), 1)
        abre = lado * vuelta * azar.uniform(0.075, 0.150) * (1 - 0.45 * lejos_) * v.suave(-0.1, 0.25, lejos_)
        barre, fase, serpea = azar.uniform(0.62, 0.92), azar.uniform(0, 6.3), azar.uniform(0.3, 1.1)
        sube_, nace, llega = azar.uniform(0.004, 0.017) * (1 - 0.55 * lejos_), azar.uniform(0, 1.6), azar.uniform(0.55, 0.95)
        luz_ = azar.uniform(0.95, 1.35)
        for h in range(3):
            junto, abre_, fin, guia = azar.normal(0, 0.35), abre * azar.uniform(0.95, 1.05), llega * azar.uniform(0.85, 1.0), []
            for i in range(16):
                q = fin * (1 - i / 15)  # De la coronilla a la frente.
                p = en_casco((alto - 1) * q + nace * (1 - q), a * vuelta * 0.27 + junto * (1 + q) + abre_ * math.sin(math.pi * q) ** barre + serpea * math.sin(6 * q + fase) * q)
                bulto = v.suave(0, 0.20, q) * (1 - 0.75 * v.suave(0.35, 1, q))
                guia.append(p + (p - centro).normalized() * (0.0068 * v.suave(0, 0.08, q) + sube_ * bulto))
            pelillo(guia, azar.uniform(0.0014, 0.0028), luz_ * azar.uniform(0.92, 1.08), 0, 18, brillo=brillo_peinado)
    # Y en la coronilla, unos pocos que no se dejan peinar.
    for k in range(36):
        peinado(vuelta * 0.27 * azar.uniform(-1, 1), azar.uniform(0.3, 0.7), 7, 0.005, azar.uniform(0.004, 0.012), azar.normal(0, 3.5),
                azar.random() * 6, azar.uniform(0.5, 1.6), nace=azar.uniform(2, 14), luz=azar.uniform(1.0, 1.4))
    # El fondo del casco se mete por detrás, para que su borde no asome entre las tiras.
    for w in bpy.data.objects["pelo-casco"].data.vertices:
        hondo = 0.012 * v.suave(centro.y, centro.y + 0.03, w.co.y) * v.suave(centro.z + 0.06, centro.z - 0.01, w.co.z)
        hondo += 0.007 * v.suave(0.050, 0.064, abs(w.co.x)) * v.suave(centro.z + 0.065, centro.z + 0.035, w.co.z)  # Y en la sien.
        w.co -= (w.co - centro).normalized() * hondo
    objeto = v.crear("pelo-tiras", rig, vertices, caras, uvs, [tiras], [0] * len(caras), pesos)
    capa = objeto.data.color_attributes.new("mechon", "FLOAT_COLOR", "POINT")
    capa.data.foreach_set("color", np.array(colores, np.float32).ravel())
    # La luz resbala por la melena como un volumen, no tira a tira.
    malla = bpy.data.objects["pelo-tiras"].data
    normales = []

    def afuera(p):
        """Hacia fuera de la cabeza; junto a la cara, también hacia delante."""
        d = (p - Vector((0, centro.y, min(max(p.z, 1.40), centro.z)))).normalized()
        d.y -= 0.9 * v.suave(centro.y + 0.05, centro.y - 0.01, p.y) * v.suave(0.055, 0.075, abs(p.x))
        return d.normalized()

    for cara in malla.polygons:  # Todas miran hacia fuera.
        if cara.normal.dot(afuera(cara.center)) < 0:
            cara.flip()
    malla.update()
    for w in malla.vertices:
        fuera = afuera(w.co)
        n = w.normal if w.normal.dot(fuera) > 0 else -w.normal
        normales.append((fuera * 0.78 + n * 0.22).normalized())
    malla.normals_split_custom_set_from_vertices(normales)
    print(f"PELO {len(caras) * 2} triángulos")


def recogido(rig, base):
    """Moño alto y prieto, sujeto con un aro de bronce."""
    bpy.data.objects.remove(bpy.data.objects["pelo-mono"], do_unlink=True)
    sube = MONO * 0.010  # Lo que levanta el volumen del pelo.
    base = base + sube
    talla = 0.78
    bpy.data.objects["horquilla"].data.transform(Matrix.Translation(sube))
    lado = Vector((1, 0, 0))
    frente = lado.cross(MONO).normalized()

    def torno(nombre, perfil, mat, pliegue=0.0, uv=lambda i, j: (0, 0), n=48):
        aro = []
        for h, r in perfil:
            aro.append([base + MONO * h * talla + (lado * math.cos(a) + frente * math.sin(a)) * r * talla
                        * (1 + pliegue * (math.sin(9 * a + 60 * h) + 0.6 * math.sin(17 * a + 90 * h)))
                        for a in (2 * math.pi * k / n for k in range(n))])
        vs, c, uvs, ind = v.rejilla(aro, uv, True, lambda i, j: 0)
        v.crear(nombre, rig, vs, c, uvs, [mat], ind, [{"Head": 1}] * len(vs))

    perfil = [(-0.022, 0.044), (-0.008, 0.026), (0.004, 0.0205), (0.014, 0.0215), (0.024, 0.0275), (0.034, 0.0315),
              (0.044, 0.0315), (0.052, 0.0275), (0.058, 0.0195), (0.061, 0.010), (0.062, 0.0005)]
    fino, _ = v.curva([Vector((h, r, 0)) for h, r in perfil], 40)
    torno("pelo-mono", [(p.x, max(p.y, 0.0004)) for p in fino], bpy.data.materials["pelo"], 0.022,
          lambda i, j: (j / 48 * 2, 0.2 + 0.75 * i / 40))
    torno("horquilla-aro", [(-0.004, 0.0235), (-0.004, 0.0262), (0.000, 0.0275), (0.012, 0.0268), (0.020, 0.0300),
                            (0.023, 0.0318), (0.023, 0.0285)], bpy.data.materials["bronce"])


# --- Conjunto ---------------------------------------------------------------


def recortar_cuerpo(cuerpo, rig):
    """Deja solo la piel que se ve: cabeza, cuello, escote y manos."""
    bm = bmesh.new()
    bm.from_mesh(cuerpo.data)

    def visible(p):
        if p.z > 1.40 and abs(p.x) < 0.11:
            return True
        if p.z > 1.28 and p.y < 0 and abs(p.x) < max(borde_x(p.z), 0) + 0.02:
            return True
        return abs(p.x) > 0.25 and en_antebrazo(rig, p) > 0.6

    bmesh.ops.delete(bm, geom=[f for f in bm.faces if not visible(f.calc_center_median())], context="FACES")
    for f in bm.faces:
        f.material_index = 0
    bm.to_mesh(cuerpo.data)
    bm.free()
    while len(cuerpo.data.materials) > 1:
        cuerpo.data.materials.pop()


def fajin(rig, debajo, tela):
    """Tela enrollada en cuatro vueltas, cada una montada sobre la de abajo y algo torcida."""
    vueltas, por_vuelta, columnas = 4, 9, 121
    cintura = []
    for k in range(vueltas):  # Cada vuelta, ceñida a lo que tiene debajo.
        ejes = []
        for j in range(columnas - 1):
            th = 2 * math.pi * j / (columnas - 1)
            d = Vector((math.sin(th), -math.cos(th), 0))
            r = [0.3 - (q - o).length for o in (Vector((0, -0.03, 1.105 - 0.0262 * k + e)) + d * 0.3 for e in (-0.01, 0.01))
                 for a in debajo for q in (a.ray_cast(o, -d, 0.25)[0],) if q]
            ejes.append(max(r, default=0.1))
        cintura.append([sum(ejes[(j + d) % len(ejes)] for d in range(-4, 5)) / 9 for j in range(len(ejes))])
    puntos, pesos = [], []
    filas = vueltas * por_vuelta
    for i in range(filas):
        k, u = i // por_vuelta, (i % por_vuelta) / (por_vuelta - 1)
        fila = []
        for j in range(columnas):
            th = 2 * math.pi * j / (columnas - 1)
            tuerce = 0.0032 * math.sin(th + 1.9 * k) + 0.0016 * math.sin(3 * th + 2.6 * k)
            z = 1.119 - 0.0262 * k - 0.0285 * u + tuerce
            r = cintura[k][j % (columnas - 1)] + 0.006 + 0.0010 * (vueltas - k) + 0.0052 * math.sin(math.pi * u) ** 0.7
            r += 0.0010 * math.sin(7 * th + 3 * k + 2 * u) * math.sin(math.pi * u)
            fila.append(Vector((math.sin(th) * r, -0.03 - math.cos(th) * r, z)))
        puntos.append(fila)
        t = i / (filas - 1)
        pesos += [{"Hips": 0.5 + 0.5 * t, "Spine": 0.5 - 0.5 * t}] * columnas
    # Vueltas lisas con dos hilos de oro y vueltas con greca, alternas (ver bordado.py).
    largo = round(2 * math.pi * 0.135 / bordado.PERIODO)
    borda = lambda i, j: ((0.75 if i // por_vuelta % 2 else 0.5) + 0.25 * (0.03 + 0.94 * (i % por_vuelta) / (por_vuelta - 1)), largo * j / (columnas - 1))
    # Entre vuelta y vuelta hay un pliegue que no se ve: su tela va a un lado, sin dibujo.
    vs, c, uv, ind = v.rejilla(puntos, borda, False, lambda i, j: 0)
    uv = [[(0.515, y) for _, y in cara] if k // (columnas - 1) % por_vuelta == por_vuelta - 1 else cara for k, cara in enumerate(uv)]
    return v.crear("faja", rig, vs, c, uv, [tela], ind, pesos)


def lazo(rig, falda, tela):
    """Nudo de la faja, con dos lazadas cortas y dos cintas que caen hasta media pierna."""
    th0, z0 = 0.22, 1.063
    d0 = Vector((math.sin(th0), -math.cos(th0), 0))
    lado = Vector((math.cos(th0), math.sin(th0), 0))
    centro = falda.ray_cast(Vector((0, -0.03, z0)) + d0 * 0.6, -d0, 0.6)[0] + d0 * 0.030

    def cinta(nombre, guia, ancho, plano, tuerce=0.0):
        linea, largo = v.curva(guia, 44)
        puntos, pesos = [], []
        for i, p in enumerate(linea):
            sigue = (linea[min(i + 1, 43)] - linea[max(i - 1, 0)]).normalized()
            # Las cintas se retuercen un poco y enseñan el canto.
            cara = (plano + plano.cross(sigue) * tuerce * math.sin(4.5 * i / 43 + 9 * ancho * tuerce + 0.6) * v.suave(0, 0.2, i / 43)).normalized()
            a = cara.cross(sigue).normalized()
            puntos.append([p + a * ancho * (j / 4 - 0.5) + plano * 0.002 * math.cos(math.pi * (j / 4 - 0.5))
                           + sigue * (0.022 * (j / 4 - 0.5) * (i / 43) ** 8 if tuerce else 0) for j in range(5)])
            baja = 0.30 * v.suave(1.0, 0.4, p.z)
            pesos += [{"Hips": 1 - baja, "LeftUpLeg": baja}] * 5
        vs, c, uv, ind = v.rejilla(puntos, lambda i, j: (0.5 + 0.25 * (0.02 + 0.96 * j / 4), i / 43 * largo / bordado.PERIODO), False, lambda i, j: 0)
        v.crear(nombre, rig, vs, c, uv, [tela], ind, pesos)

    for n, (abre, fondo, onda) in enumerate(((-0.030, 0.42, 0.017), (0.038, 0.30, -0.020))):
        guia = [centro]
        for k in range(1, 9):
            t = k / 8
            x = centro.x + abre * t ** 0.8 + onda * math.sin(5.5 * t + 0.8 * n)
            z = z0 + (fondo - z0) * t
            choque = falda.ray_cast(Vector((x, -0.9, z)), Vector((0, 1, 0)), 1)[0]
            guia.append(Vector((x, choque.y - 0.009 - 0.004 * n - 0.014 * v.suave(0.18, 0, t), z)))
        cinta(f"faja-cinta-{n}", guia, 0.034, d0, 0.55 if n else -0.45)
    for n, (s, baja) in enumerate(((-1, 0.030), (1, 0.040))):
        punta = centro + lado * 0.082 * s + Vector((0, 0, -baja))
        cinta(f"faja-lazada-{n}", [centro + d0 * 0.004, centro + lado * 0.045 * s + d0 * 0.032 + Vector((0, 0, 0.012)),
                                  punta + d0 * 0.016, centro + lado * 0.040 * s + d0 * 0.002 + Vector((0, 0, -0.030)),
                                  centro + Vector((0, 0, -0.006))], 0.030, d0)
    anillos = [[centro + d0 * (0.006 + 0.016 * math.sin(a) * math.sin(b)) + lado * 0.021 * math.cos(a)
                + Vector((0, 0, 0.022 * math.sin(a) * math.cos(b))) for b in (2 * math.pi * k / 14 for k in range(14))]
               for a in (0.02 + (math.pi - 0.04) * i / 9 for i in range(10))]
    vs, c, uv, ind = v.rejilla(anillos, lambda i, j: (0.5 + 0.25 * (0.02 + 0.96 * i / 9), 0.6 * j / 14), True, lambda i, j: 0)
    v.crear("faja-nudo", rig, vs, c, uv, [tela], ind, [{"Hips": 1}] * len(vs))


def bulto(nombres):
    """Tronco liso y cerrado que envuelve la túnica y la faja: el manto cae sobre él."""
    arboles = [v.arbol(bpy.data.objects[n]) for n in nombres]
    eje, vueltas, filas = Vector((0, -0.03, 0)), 72, 46
    radios = np.zeros((filas, vueltas))
    alturas = [0.03 + 1.21 * i / (filas - 1) for i in range(filas)]
    for i, z in enumerate(alturas):
        for j in range(vueltas):
            th = 2 * math.pi * j / vueltas
            d = Vector((math.sin(th), -math.cos(th), 0))
            lejos = 0.23 if z > 0.85 else 0.6
            origen = eje + Vector((0, 0, z)) + d * lejos
            toca = [lejos - (q - origen).length for q in (a.ray_cast(origen, -d, lejos)[0] for a in arboles) if q]
            radios[i, j] = max(toca, default=0.13)
    alto = np.max([np.roll(radios, k, 1) for k in (-1, 0, 1)], 0)
    alto = np.maximum(alto, (np.roll(alto, 1, 1) + np.roll(alto, -1, 1)) / 2)
    alto[1:-1] = np.maximum(alto[1:-1], (alto[2:] + alto[:-2]) / 2) + 0.003
    puntos = [[eje + Vector((math.sin(2 * math.pi * j / vueltas) * r, -math.cos(2 * math.pi * j / vueltas) * r, z))
               for j, r in enumerate(fila)] for z, fila in zip(alturas, alto)]
    vs, caras, _, _ = v.rejilla(puntos, lambda i, j: (0, 0), True, lambda i, j: 0)
    malla = bpy.data.meshes.new("bulto")
    malla.from_pydata([tuple(p) for p in vs], [], caras)
    objeto = bpy.data.objects.new("bulto", malla)
    bpy.context.scene.collection.objects.link(objeto)
    return objeto


def craneo(cuerpo):
    """Centro de la cabeza, colocado como en la protagonista."""
    alto = max(w.co.z for w in cuerpo.data.vertices)
    ys = [w.co.y for w in cuerpo.data.vertices if w.co.z > alto - 0.13]
    return Vector((0, (min(ys) + max(ys)) / 2, alto - 0.104 * (max(ys) - min(ys)) / 0.183))


def vestido(args):
    """El cuerpo, en su postura y con la ropa ya caída y cosida; la cara y el pelo van después."""
    for objeto in list(bpy.data.objects):
        bpy.data.objects.remove(objeto, do_unlink=True)
    piel = PIEL if args.piel == base.PIEL else args.piel
    cejas = CEJAS if args.cejas == base.CEJAS else args.cejas
    cuerpo = base.crear_humana(piel, cejas, "cortesano", FENOTIPO, RASGOS, LADOS)
    base.fijar_forma(cuerpo)
    rig = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    escalar(ALTURA_CUELLO / v.hueso(rig, "Neck").z)
    bpy.context.view_layer.update()
    base.arreglar_materiales()
    arreglar_mirada()
    aplanar_pecho(cuerpo, v.arbol(cuerpo))
    v.zapatos(cuerpo, rig, v.material("zapato", None, 0.85, v.NEGRO))
    entero = cuerpo.copy()  # Para que la tela choque con el cuerpo completo.
    entero.data = cuerpo.data.copy()
    bpy.context.scene.collection.objects.link(entero)
    recortar_cuerpo(cuerpo, rig)
    # Un antebrazo recogido ante la faja, luciendo la manga, y el otro suelto.
    # Hombros caídos, como en el dibujo: sin esto quedan rectos, de percha.
    caidos = {}
    for lado, s in (("Left", 1), ("Right", -1)):
        caidos[lado + "Shoulder"] = q = animacion.girar(rig, lado + "Shoulder", (animacion.Y, 13 * s))
        rig.pose.bones[v.H + lado + "Shoulder"].rotation_mode = "QUATERNION"
        rig.pose.bones[v.H + lado + "Shoulder"].rotation_quaternion = q
    bpy.context.view_layer.update()
    postura = caidos | animacion.recoger_manos(rig, {
        "Left": ((0.245, -0.07, 0.880), animacion.Y, Vector((0.05, -0.22, -1))),
        "Right": ((-0.085, -0.225, 1.095), -animacion.Z, Vector((0.95, -0.12, -0.22))),
    }, cierre=-1.5)
    acciones = {"Reposo": animacion.accion(rig, "Reposo", 5.0, animacion.quieta(rig), postura)}
    rig.animation_data.action = acciones["Reposo"]
    bpy.context.scene.frame_set(0)
    prendas = ropaje.vestir(entero, rig, postura, fajin, lazo)
    bpy.data.objects.remove(entero, do_unlink=True)
    return cuerpo, rig, acciones, prendas


def main():
    args = base.argumentos()
    cuerpo, rig, acciones, prendas = vestido(args)
    # El pelo se apoya en la ropa con los hombros ya caídos, bordados incluidos.
    junta = bmesh.new()
    for o in prendas:
        puesta = telas.copia_en_postura(o, "puesta")
        junta.from_mesh(puesta.data)
        bpy.data.objects.remove(puesta, do_unlink=True)
    ropa = v.BVHTree.FromBMesh(junta)
    junta.free()
    rig.data.pose_position = "REST"  # La cara se mide y se pinta de frente, sin inclinar.
    bpy.context.view_layer.update()
    rostro.afinar_malla(cuerpo)
    rostro.perfilar(cuerpo, rostro.Medidas(cuerpo))
    pestañas = next(o for o in bpy.data.objects if "eyelash" in o.name)
    rostro.encuencar([cuerpo, pestañas], rostro.Medidas(cuerpo))
    parpados = rostro.Medidas(cuerpo).parpados()
    rostro.ojos(rig, tinte=(1, 0.88), hunde=rostro.HUNDE_OJO, castaño=True)
    rostro.rasgar_ojos([cuerpo, pestañas], rostro.Medidas(cuerpo), parpados)
    rostro.esconder_pestañas(pestañas, rostro.Medidas(cuerpo))
    rostro.esculpir(cuerpo, rostro.Medidas(cuerpo))
    for _ in range(2):
        rostro.cerrar_boca(cuerpo, rostro.Medidas(cuerpo))
    centro = craneo(cuerpo)
    base_mono, casco = v.peinar(cuerpo, rig, centro, NACIMIENTO, MONO, repite=5, rugosidad=0.6, borde=0.07, nuca=0.3,
                                volumen_maximo=0.013, color=tuple(0.55 * c for c in CASTANO))
    recogido(rig, base_mono)
    # Antes que la melena, que tiene muchas más caras.
    medidas = rostro.Medidas(cuerpo)
    barba.crecer(cuerpo, rig, medidas)
    rostro.hornear(cuerpo, medidas, TONO, casco[0], (centro, MONO), np.array(CASTANO) * 0.5)
    cabellera(cuerpo, rig, ropa, centro, casco)
    rig.data.pose_position = "POSE"
    bpy.context.view_layer.update()
    # La boca está cerrada: los dientes solo asomarían por las comisuras.
    bpy.data.objects.remove(next(o for o in bpy.data.objects if "teeth" in o.name), do_unlink=True)
    for o in bpy.data.objects:  # Al unirlas, las piezas sin color propio quedarían en negro.
        if o.type == "MESH" and "mechon" not in o.data.color_attributes and o != cuerpo:
            capa = o.data.color_attributes.new("mechon", "FLOAT_COLOR", "POINT")
            capa.data.foreach_set("color", np.ones(len(o.data.vertices) * 4, np.float32))
    base.juntar("vestuario", ("tunica", "faja", "zapato", "pelo", "horquilla"))
    altura = max(w.co.z for w in cuerpo.data.vertices)
    print(f"ALTURA {altura:.3f} m, hombros {v.hueso(rig, 'LeftArm')}, craneo {craneo(cuerpo)}")
    if args.capturas:
        base.estudio()
        base.capturar(args.capturas, "el", altura, args.solo_cara, rig, acciones)
    for objeto in bpy.data.objects:
        if not objeto.parent and objeto.type in ("MESH", "ARMATURE"):
            objeto.scale *= ALTURA / altura
    if args.blend:
        bpy.ops.file.pack_all()
        bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(args.blend))
    if args.glb:
        base.exportar(args.glb, 4096, comprimir=True)


if __name__ == "__main__":
    main()
