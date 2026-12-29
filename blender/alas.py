"""El pelo nuevo de Yun: el mismo peinado de peinado.py (raya al medio, dos alas que tapan las orejas, lazo alto con cadenita y
melena suelta), pero con el dibujo de un pelo de verdad (blender/texturas/pelo-negro.webp).

Cada ala son dos capas: la de abajo, llena, y encima otra por mechones, que deja huecos. En la orilla de la cara y en la raya se
abren en hebras: con tiras una a una y el borde liso parecía un casco."""
import math
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

import bordado
import peinado as p_
import retrato
import rostro
import vestuario as v
from mechones import SUELTO, TIRAS, TOPE, material_melena, textura_mechones

NEGRO = (0.0165, 0.0122, 0.0122)
FOTO = Path(__file__).with_name("texturas") / "pelo-negro.webp"
ALTO, ANCHO = 1536, 1024  # Píxeles de cada capa: de la raíz a la punta y de la orilla de la cara al lazo.
BORDE = -0.045  # La capa empieza fuera del ala: ahí solo hay hebras sueltas.
FILAS, COLUMNAS = 56, 64
ORILLA = []  # Por dónde va el borde del ala junto a la cara: (medio ancho, altura). Lo usa la piel para pintar el nacimiento.
COSE = 140
HUNDE = 0.0065  # Junto a la coronilla, el ala baja hasta ella: si no, quedaba un escalón.
TROZOS = 4  # Los mechones distintos que hay en el dibujo de la melena.


def foto():
    """La textura, con las raíces arriba, sin sombras grandes y en el tono de su pelo."""
    img = bpy.data.images.load(str(FOTO), check_existing=True)
    ancho, alto = img.size
    a = np.empty(ancho * alto * 4, np.float32)
    img.pixels.foreach_get(a)
    a = a.reshape(alto, ancho, 4)[..., :3]
    a = np.where(a <= 0.04045, a / 12.92, ((a + 0.055) / 1.055) ** 2.4).astype(np.float32)
    luz = a.mean(-1)
    grande = borra(luz, 160, 160)
    a = a * (np.median(luz) / np.maximum(grande, 0.005))[..., None]
    a = a / np.median(a.reshape(-1, 3), axis=0)
    luz = a.mean(-1, keepdims=True)
    a = a * 0.35 + luz * 0.65
    n, k = ancho - COSE, np.linspace(0, 1, COSE)[None, :, None]  # A lo ancho da la vuelta sin costura: en espejo, las hebras hacían uves.
    a = np.concatenate([a[:, :COSE] * k + a[:, n:] * (1 - k), a[:, COSE:n]], 1)
    return (a * np.array(NEGRO)).astype(np.float32)  # Las hebras claras de la foto, amarillentas, al sol salían verdosas.


def borra(a, ky, kx):
    """Difumina, con la imagen dando la vuelta: `ky` píxeles a lo largo del pelo y `kx` a lo ancho."""
    f = lambda k, n: np.exp(-2 * (np.pi * k * np.fft.fftfreq(n)) ** 2)
    return np.fft.ifft2(np.fft.fft2(a) * f(ky, a.shape[0])[:, None] * f(kx, a.shape[1])[None]).real


def normales(luz, fuerza=0.8):
    fino = np.clip((luz - borra(luz, 6, 6)) / np.maximum(borra(luz, 14, 14), 1e-4), -0.6, 0.6)
    n = np.dstack([-fuerza * (np.roll(fino, -1, 1) - np.roll(fino, 1, 1)), np.zeros_like(fino), np.ones_like(fino)])
    return (n / np.linalg.norm(n, axis=2, keepdims=True) * 0.5 + 0.5).astype(np.float32)


def lienzo(pelo, azar):
    """El dibujo de las dos capas, una al lado de la otra. Fila 0, la punta."""
    s = rostro.suave
    alto, ancho = pelo.shape[:2]
    u = BORDE + (1 - BORDE) * (np.arange(ANCHO) + 0.5)[None] / ANCHO
    t = 1 - (np.arange(ALTO) + 0.5)[:, None] / ALTO
    colores, alfas = [], []
    for capa in range(4):  # La tercera, la coronilla: llena, sin orilla. La cuarta, la melena, en trozos.
        # A lo ancho entra foto y media, y no en el mismo sitio en cada capa; las hebras serpean un poco.
        x = (np.arange(ANCHO)[None] * 1.35 + 377 * capa + 14 * np.sin(5 * t + 2.1 * capa) + 7 * np.sin(11 * t + 9 * u)) % ancho
        y = np.clip((1 - t) * alto, 0, alto - 1) * np.ones_like(x)
        color = retrato._leer(pelo, np.clip(x, 0, ancho - 1.01), np.clip(y, 0, alto - 1.01))
        luz = color.mean(-1)
        hebra = np.clip((borra(luz, 14, 0.6) - borra(luz, 30, 9)) / np.maximum(borra(luz, 30, 9), 1e-4), -0.5, 0.5)
        ruido = lambda largo, grueso: (lambda n: n / n.std())(borra(azar.normal(size=(ALTO, ANCHO)), largo, grueso))
        pelos, matas = ruido(150, 1.1), ruido(260, 9)
        # La orilla de la cara: cuánto se mete cada hebra. Y la raya: de dónde nace.
        sale = 0.024 * pelos + 0.010 * matas
        orilla = s(-0.012, 0.016, u - 0.006 * (1 - capa) + sale)
        nace = s(0.0, 0.012, t + 0.002 + 0.004 * ruido(4, 1.0) + 0.002 * ruido(4, 8))
        alfa = orilla * nace * s(0.99, 0.93, t + 0.030 * pelos + 0.012 * matas)
        if capa == 0:
            alfa = alfa * s(1.0, 0.95, u + 0.020 * pelos + 0.012 * matas)
        if capa == 2:
            alfa = np.broadcast_to(s(0.0, 0.06, t + 0.012 * pelos), (ALTO, ANCHO)) * s(1.0, 0.985, t)
        elif capa == 3:
            w = (np.arange(ANCHO)[None] + 0.5) / ANCHO * TROZOS % 1
            lado = np.minimum(w, 1 - w)
            corte = 0.86 + 0.045 * matas + 0.05 * pelos - 0.30 * np.abs(w - 0.5) ** 1.5
            alfa = s(0.0, 0.05, t + 0.01 * pelos) * s(0.02, 0.12, lado * (1 - 0.35 * s(0.5, 1, t)) + 0.045 * pelos + 0.02 * matas) * s(-0.03, 0.02, np.minimum(corte, 0.985) - t)
        elif capa:  # Por mechones: deja ver la de abajo entre uno y otro.
            hueco = 0.55 * matas + 0.35 * ruido(200, 24) + 0.9 * hebra + 0.25 * pelos
            alfa = alfa * s(-0.45, 0.25, hueco) * s(1.0, 0.88, u + 0.025 * pelos)
        # Cada mechón, con su tono; la capa de abajo, en sombra; junto a la raya y la orilla, donde se hunde, más oscuro.
        tono = np.exp(0.13 * ruido(400, 16) + 0.08 * ruido(400, 5)) * (0.72, 1.06, 0.95, 0.95)[capa]
        tono = tono * (0.62 + 0.38 * s(0.0, 0.10, t)) * (1 - 0.35 * s(0.80, 0.97, t))
        contraste = np.clip(luz / np.maximum(borra(luz, 30, 14), 1e-4), 0.3, 2.6)[..., None] ** (-0.45 if capa == 3 else -0.30)  # Al sol, con el contraste de la foto salía rayado.
        colores.append(color * contraste * tono[..., None])
        alfas.append(alfa)
    return np.concatenate(colores, 1).astype(np.float32), np.concatenate(alfas, 1).astype(np.float32)


def a_medias(a):
    """A la mitad de puntos: el relieve no los necesita, y en el teléfono pesan."""
    return ((a[::2, ::2] + a[1::2, ::2] + a[::2, 1::2] + a[1::2, 1::2]) / 4).astype(np.float32)


def material(pelo, azar):
    color, alfa = lienzo(pelo, azar)
    mat = v.material("pelo-capa", v.imagen("pelo-capa", np.clip(color, 0.002, 1), alfa), 0.50, alfa=True)
    bordado.capas(mat, bordado.imagen_datos("pelo-capa-relieve", a_medias(normales(color.mean(-1)))))
    mat.node_tree.nodes["Principled BSDF"].inputs["Specular IOR Level"].default_value = 0.35
    return mat


def lados(m, rig, mat, azar):
    """Las dos alas."""
    ondas = [(k, azar.uniform(0, 6.3), azar.uniform(0, 6.3), a) for k, a in ((5, 0.0006), (9, 0.0004), (15, 0.0002))]
    for s in (1, -1):
        for capa in range(2):
            hilos = []
            for j in range(COLUMNAS):
                u = BORDE + (1 - BORDE) * (j / (COLUMNAS - 1)) ** 1.25
                hilo = p_.ala(m, s, u, FILAS, 0.0)
                for i, p in enumerate(hilo):
                    t = i / (FILAS - 1)
                    d = (p - p_.CENTRO).normalized()
                    # Mechones: el ala no es lisa. En la orilla, la capa de encima se despega.
                    onda = sum(a * (1 + 0.8 * math.sin(4 * t + 2 * f)) * math.sin(k * 2 * math.pi * (u + 0.09 * math.sin(3.4 * t + f)) + g + 0.5 * s) for k, f, g, a in ondas)
                    hilo[i] = p + d * ((0.0014 if capa else 0.0) * v.suave(0, 0.12, t) * v.suave(1, 0.85, t) + onda * v.suave(0.0, 0.18, t) - HUNDE * v.suave(0.72, 1.0, u) * v.suave(0.05, 0.3, t))
                hilos.append(hilo)
            uv = lambda i, j: ((capa + (j / (COLUMNAS - 1)) ** 1.25 * 0.998 + 0.001) / 4, 1 - i / (FILAS - 1))
            vs, c, uvs, ind = v.rejilla([list(f) for f in zip(*hilos)], uv, False, lambda i, j: 0)
            o = v.crear("pelo-capa", rig, vs, c, uvs, [mat], ind, [{"Head": 1}] * len(vs))
            for cara in o.data.polygons:
                if cara.normal.dot(cara.center - p_.CENTRO) < 0:
                    cara.flip()
            o.data.update()
    radial = lambda p: (p - p_.CENTRO).normalized()
    for s in (1, -1):
        for k in range(46):  # Pelos sueltos: los más, junto a la cara; algunos cruzan el ala.
            borde = k < 30
            u0 = azar.uniform(-0.035, 0.03) if borde else azar.uniform(0.05, 0.95)
            gira = azar.normal(0, 0.03 if borde else 0.07)
            linea = p_.ala(m, s, lambda t: u0 + gira * math.sin(math.pi * t), 26, azar.uniform(0.0012, 0.0050))
            i = int(azar.integers(0, 12))
            m.tira(linea[i:i + int(azar.integers(9, 15))], azar.uniform(0.0016, 0.0045), int(azar.choice(SUELTO)), 0.75, fuera=radial, raiz=0.4, punta=0.2, comba=0.0002)
        for k in range(80):  # El nacimiento: pelitos que salen de la piel, por delante de la orilla, y entran cruzados en el ala.
            t0, u0, entra = azar.uniform(0.0, 0.42) ** 1.15, -azar.uniform(0.004, 0.055), azar.uniform(0.6, 2.2)
            n, largo = 9, azar.uniform(0.05, 0.13)
            linea = p_.ala(m, s, lambda t: u0 + entra * max(t - t0, 0) + 0.02 * math.sin(14 * t + k), 90, 0.0004)
            i = int(t0 * 89)
            trozo = linea[i:i + max(int(largo * 89), 5)]
            m.tira(trozo, azar.uniform(0.0010, 0.0024), int(azar.choice(SUELTO)), 0.62, fuera=radial, raiz=0.35, punta=0.6, comba=0.0)
        for k in range(5):  # Mechones que cruzan el ala en diagonal: con todos los surcos a la par parecía una concha.
            u0, cruza, f = azar.uniform(0.15, 0.85), azar.choice((-1, 1)) * azar.uniform(0.10, 0.22), azar.uniform(0, 6)
            for x in np.linspace(-1, 1, 5):
                linea = p_.ala(m, s, lambda t: min(max(u0 + cruza * (t - 0.5) + 0.016 * x * (1 + 0.4 * math.sin(5 * t + f)), 0.02), 0.97), 30, 0.0019 - 0.0005 * abs(x))
                m.tira(linea[3:26], azar.uniform(0.005, 0.008), int(azar.choice(SUELTO)), 0.85, fuera=radial, raiz=0.4, punta=0.4, comba=0.0004)
        for k in range(34):  # Los que se escapan de la silueta: nacen dentro, se separan y vuelven.
            u0, sale, gira = azar.uniform(0.05, 1.0), azar.uniform(0.0015, 0.0045), azar.normal(0, 0.08)
            linea = p_.ala(m, s, lambda t: u0 + gira * math.sin(math.pi * t), 40, 0.0)
            i, n = int(azar.integers(2, 14)), int(azar.integers(16, 26))
            trozo = [p + radial(p) * sale * math.sin(math.pi * min(q / (n - 1) * 0.8, 1)) for q, p in enumerate(linea[i:i + n])]
            m.tira(trozo, azar.uniform(0.0012, 0.0028), int(azar.choice(SUELTO)), 0.7, fuera=radial, raiz=0.3, punta=0.15, comba=0.0)
        for k in range(3):  # Y unos pocos que caen pegados al ala: más adelante, de lejos parecían arañazos en la mejilla.
            p = p_.ala(m, s, 0.004, 40, 0.0012)[int(azar.integers(17, 21))]
            largo, abre, riza, fase = azar.uniform(0.04, 0.08), azar.uniform(0.002, 0.007), azar.uniform(0.001, 0.004), azar.uniform(0, 6.3)
            linea = [p + Vector((s * (abre * t + riza * (math.sin(5 * t + fase) - math.sin(fase))), 0.010 * t * t - 0.003 * math.sin(math.pi * t), -largo * t)) for t in (q / 15 for q in range(16))]
            m.tira(linea, azar.uniform(0.0014, 0.0034), int(azar.choice(SUELTO)), 0.75, fuera=radial, raiz=0.5, punta=0.12, comba=0.0)


def coronilla(m, rig, mat):
    """Entre las alas y el lazo, tirante hacia arriba: sale de debajo de las alas."""
    ancho, largo = 60, 16
    for s in (1, -1):
        hilos = []
        for j in range(ancho):
            az = 13 + 162 * j / (ancho - 1)
            sube = [(az, 30 + 22 * abs(math.cos(math.radians(az)))), (az - 5 * math.sin(math.radians(az)), 56), (az - 9 * math.sin(math.radians(az)), 70), (az - 12 * math.sin(math.radians(az)), 80)]
            onda = 0.0007 * math.sin(j * 0.9) + 0.0005 * math.sin(j * 2.1 + s)
            hilos.append(m.sobre([(a * s, e) for a, e in sube], largo, lambda t: 0.0008 + onda + 0.002 * t - 0.007 * (1 - v.suave(0, 9, j))))  # El borde de delante se hunde: suelto, desde el otro lado asomaba como una astilla.
        uv = lambda i, j: ((2.001 + 0.998 * j / (ancho - 1)) / 4, 1 - 0.40 * i / (largo - 1))
        vs, c, uvs, ind = v.rejilla([list(f) for f in zip(*hilos)], uv, False, lambda i, j: 0)
        o = v.crear("pelo-capa", rig, vs, c, uvs, [mat], ind, [{"Head": 1}] * len(vs))
        for cara in o.data.polygons:
            if cara.normal.dot(cara.center - p_.CENTRO) < 0:
                cara.flip()
        o.data.update()


def mechones(pelo, azar):
    """La textura de las tiras (mechones.py) con el pelo de la foto: de cada tira se queda la forma; el dibujo es de verdad."""
    rgb, alfa, _ = textura_mechones(azar, NEGRO)
    alto, ancho = alfa.shape
    hueco = ancho // len(TIRAS)
    salida = np.empty_like(rgb)
    filas = np.linspace(0, 1, alto)[:, None]
    for k, (_, claridad, _) in enumerate(TIRAS):
        x0 = azar.uniform(0, pelo.shape[1] - 330)
        x = x0 + 300 * np.linspace(0, 1, hueco)[None] + 10 * np.sin(5 * filas + k)
        y = np.abs((filas * 0.95 + 0.02 * k) % 2 - 1) * (pelo.shape[0] - 2)
        foto_ = retrato._leer(pelo, x * np.ones_like(y), y * np.ones_like(x))
        luz = foto_.mean(-1)
        contraste = np.clip(luz / np.maximum(borra(luz, 20, 14), 1e-4), 0.3, 2.6)[..., None] ** -0.25
        salida[:, k * hueco:(k + 1) * hueco] = foto_ * contraste * min(claridad, 1.15) * TOPE
    return salida.astype(np.float32), alfa, normales(salida.mean(-1), 0.7)[::2]


def salva(p):
    """Por encima del cuello del vestido, que al andar asomaba entre los mechones."""
    return p + Vector((0, 0.010 * v.suave(1.36, 1.43, p.z) * v.suave(1.52, 1.46, p.z), 0))


def lazo(m, rig, base, azar):
    """El lazo de la coronilla, más fino que el de antes y girado: de frente se ve que es un lazo y no un moño."""
    gira = Matrix.Rotation(math.radians(GIRO), 3, "Z")
    fino, _ = v.curva([Vector((g * FINO, -f, h)) for f, h, g in LAZO], 120)

    def en(t):
        q = min(max(t, 0), 1) * 119
        i = min(int(q), 118)
        return fino[i].lerp(fino[i + 1], q - i)

    p_.tubo(m, rig, "pelo-lazo", lambda t: base + gira @ Vector((0, en(t).y, en(t).z)), lambda t: en(t).x, azar, 11, ancho=1.25, lado=gira @ Vector((1, 0, 0)))
    x = Vector((1, 0, 0))
    y = p_.MONO.cross(x).normalized()
    aro = lambda t: base + (x * math.cos(2 * math.pi * t + 1.5) * 0.026 + y * math.sin(2 * math.pi * t + 1.5) * 0.031) + p_.MONO * (0.002 + 0.006 * t)
    p_.tubo(m, rig, "pelo-vuelta", aro, lambda t: 0.0098, azar, 6, ancho=1.3, gira=2.6, filas=26, lado=p_.MONO)
    fuera = lambda p: (p - (base + Vector((0, 0, 0.04)))).normalized()
    for k in range(26):  # Pelitos que se salen del lazo.
        t0, d = azar.uniform(0.05, 0.75), azar.uniform(0.15, 0.3)
        b, sale = azar.uniform(0, 6.3), azar.uniform(0.002, 0.007)
        lado = gira @ Vector((math.cos(b), 0, 0))
        linea = []
        for i in range(12):
            t = t0 + d * i / 11
            c = base + gira @ Vector((0, en(t).y, en(t).z))
            linea.append(c + (fuera(c) * abs(math.sin(b)) + lado).normalized() * (en(t).x * 1.0 + sale * math.sin(math.pi * 0.8 * i / 11)))
        m.tira(linea, azar.uniform(0.0014, 0.0030), int(azar.choice(SUELTO)), 0.7, fuera=fuera, raiz=0.3, punta=0.15, comba=0.0)


def raya(m, rig):
    """La piel que asoma en la raya: más ancha en la frente, y nunca del todo recta."""
    piel = v.material("raya", None, 0.7, (0.42, 0.265, 0.205))
    filas, n = [], 40
    for i in range(n):
        t = i / (n - 1)
        d = p_.dir_(0.45 * math.sin(4.1 * t + 0.6) + 0.22 * math.sin(11 * t), p_.lerp(36, 70, t))
        p = p_.CENTRO + d * (m.radio(d) + 0.0010)
        ancho = 0.0009 * v.suave(-0.02, 0.10, t) * (1 - t) ** 0.7 * (1 + 0.35 * math.sin(23 * t + 1) + 0.25 * math.sin(41 * t))
        filas.append([p + Vector((ancho * j, 0, 0)) for j in (-1, 1)])
    vs, c, uv, ind = v.rejilla(filas, lambda i, j: (0, 0), False, lambda i, j: 0)
    v.crear("pelo-raya", rig, vs, c, uv, [piel], ind, [{"Head": 1}] * len(vs))


# El lazo de perfil: (hacia delante, hacia arriba, medio grosor) desde su base. Más abierto que el de peinado.py.
LAZO = [(-0.018, -0.006, 0.0150), (-0.034, 0.013, 0.0160), (-0.039, 0.036, 0.0165), (-0.030, 0.058, 0.0170), (-0.009, 0.070, 0.0180),
        (0.013, 0.066, 0.0195), (0.026, 0.049, 0.0200), (0.024, 0.029, 0.0190), (0.013, 0.012, 0.0170), (0.000, 0.000, 0.0150)]
GIRO, FINO = 38, 0.68


def melena(m, rig, mat, centros, azar):
    """Lo de detrás: cae desde debajo del lazo en mechones anchos y abombados que se solapan, cada uno con su largo. Cada uno va entero con
    una cadena de huesos: al moverse se separa de sus vecinos."""
    vertices, caras, uvs, pesos = [], [], [], []
    filas, columnas = 30, 7
    for capa, (cuantos, medio) in enumerate(((11, 0.160), (10, 0.140), (10, 0.110), (3, 0.170))):  # Los tres últimos, en medio, que se abría una rendija.
        for g in range(cuantos):
            q0 = (2 * (g + azar.uniform(0.4, 0.6)) / cuantos - 1) * (1 - 0.05 * capa if capa < 3 else 0.3)
            ancho = medio * math.exp(azar.normal(0, 0.10))
            az0, alto = 180 - 62 * q0, (1 - q0 * q0) * 42 + 18 + azar.uniform(-4, 4)
            fin = p_.LARGO + 0.05 * q0 * q0 + 0.015 * capa + azar.uniform(-0.05, 0.06)
            debajo = 0.0135 + 0.0045 * capa if abs(q0) > 0.60 else 0  # Los de los lados nacen por debajo del ala.
            x_fin, onda, fase = 0.076 * q0 + azar.normal(0, 0.004 + 0.003 * capa), azar.uniform(0.002, 0.007), azar.uniform(0, 6.3)
            trozo, espejo = int(azar.integers(TROZOS)), azar.random() < 0.5
            hilos = []
            for j in range(columnas):
                x = 2 * j / (columnas - 1) - 1
                comba = 0.0034 * math.sqrt(max(1 - x * x, 0))
                q = q0 + ancho * x
                az = 180 - 66 * q
                linea = m.sobre([(az, alto + 12), (az, alto - 8), (az, alto * 0.4), (p_.lerp(az, 180, 0.12), -22)], 9,
                                lambda t: 0.0045 - (0.010 + 0.003 * capa) * v.suave(0.16, 0.0, t) - debajo * v.suave(1.4, 0.95, t) + comba * v.suave(0, 0.3, t) + 0.0030 * capa * v.suave(0, 0.3, t) + 0.004 * v.suave(0.4, 1, t))
                linea += m.caer(linea[-1], x_fin + 0.085 * ancho * x * 0.62, fin, 0.0105 + 0.0040 * capa + comba, onda, fase + 0.35 * x)
                hilo = v.curva(linea, filas)[0]
                for _ in range(6):  # Sin quiebros en la nuca, donde el pelo pasa de la cabeza a la espalda.
                    hilo = [hilo[0]] + [(a_ + 2 * b_ + c_) / 4 for a_, b_, c_ in zip(hilo, hilo[1:], hilo[2:])] + [hilo[-1]]
                hilo = [salva(p) for p in hilo]
                hilos.append(hilo)
            n = len(vertices)
            cadena = min(centros[1 if capa else 0], key=lambda c: abs(c[0] - q0))[1]
            for i in range(filas):
                for j in range(columnas):
                    vertices.append(hilos[j][i])
                    pesos.append(p_.pesos_cadena(cadena, hilos[j][i].z))
            uv = lambda i, j: ((3 + (trozo + 0.01 + 0.98 * ((columnas - 1 - j if espejo else j) / (columnas - 1))) / TROZOS) / 4, 0.999 - 0.998 * i / (filas - 1))
            for i in range(filas - 1):
                for j in range(columnas - 1):
                    k = n + i * columnas + j
                    caras.append((k, k + 1, k + columnas + 1, k + columnas))
                    uvs.append((uv(i, j), uv(i, j + 1), uv(i + 1, j + 1), uv(i + 1, j)))
    o = v.crear("pelo-capa", rig, vertices, caras, uvs, [mat], [0] * len(caras), pesos)
    for cara in o.data.polygons:
        if cara.normal.dot(m.afuera(cara.center)) < 0:
            cara.flip()
    o.data.update()
    # La luz resbala por la melena como un volumen, no mechón a mechón.
    o.data.normals_split_custom_set_from_vertices([(m.afuera(w.co) * 0.55 + w.normal * 0.45).normalized() for w in o.data.vertices])
    for g in range(18):  # Y mechoncitos finos sueltos, que rompen el borde.
        q0 = azar.uniform(-0.78, 0.78)
        az, alto = 180 - 66 * q0, (1 - q0 * q0) * 38 + 14
        m.cadena = min(centros[1], key=lambda c: abs(c[0] - q0))[1]
        linea = m.sobre([(az, alto), (az, alto * 0.4), (p_.lerp(az, 180, 0.12), -22)], 8, lambda t: 0.012 - 0.012 * v.suave(0.4, 0, t) - (0.014 * v.suave(1.4, 0.95, t) if abs(q0) > 0.6 else 0))
        linea += m.caer(linea[-1], 0.082 * q0 + azar.normal(0, 0.006), p_.LARGO + azar.uniform(-0.02, 0.22), 0.017, azar.uniform(0.004, 0.012), azar.uniform(0, 6))
        m.tira(v.curva(linea, 18)[0], azar.uniform(0.004, 0.010), int(azar.choice(SUELTO)), 0.8, raiz=0.3, punta=0.3)


def nuca(m, rig, centros):
    """Lo que hay entre la nuca y la melena, a cada lado: pelo en sombra. Sin ello, de perfil se veía el fondo por el hueco."""
    fondo = bpy.data.objects["pelo-fondo"].data
    detras = BVHTree.FromPolygons([q.co for q in fondo.vertices], [p.vertices[:] for p in fondo.polygons])
    atras = Vector((0, -1, 0))
    for s in (1, -1):
        for x0 in (0.040, 0.026, 0.012):
            filas, pesos = [], []
            cadena = min(centros[0], key=lambda c: abs(c[0] - s * x0 / 0.08))[1]
            for i in range(14):
                z = p_.lerp(1.575, 1.385, i / 13)
                piel = m.cabeza.ray_cast(Vector((s * x0, 0.4, z)), atras, 0.6)[0]
                pelo = detras.ray_cast(Vector((s * x0, 0.4, z)), atras, 0.6)[0]
                dentro = piel.y - 0.004 if piel and z > 1.46 else (filas[-1][0].y if filas else 0.05)
                fuera = max(pelo.y + 0.002 if pelo else dentro, dentro + 0.001)
                filas.append([Vector((s * (x0 + 0.004 * math.sin(math.pi * j / 4)), p_.lerp(dentro, fuera, j / 4), z)) for j in range(5)])
                for j in range(5):
                    de_melena = p_.pesos_cadena(cadena, z)
                    k = j / 4
                    reparto = {h: w * k for h, w in de_melena.items()}
                    reparto["Head"] = reparto.get("Head", 0) + (1 - k)
                    pesos.append(reparto)
            vs, c, uv, ind = v.rejilla(filas, lambda i, j: (0.1 + 0.05 * j, 0.5), False, lambda i, j: 0)
            v.crear("pelo-nuca", rig, vs, c, uv, [bpy.data.materials["pelo"]], ind, pesos)


def pegar_orejas(cuerpo, ojo):
    """Las tapan las alas: van aplastadas contra la cabeza para que el pelo pueda ir ceñido."""
    for w in cuerpo.data.vertices:
        x = abs(w.co.x)
        k = v.suave(ojo.y + 0.060, ojo.y + 0.078, w.co.y) * v.suave(ojo.z - 0.085, ojo.z - 0.060, w.co.z) * v.suave(ojo.z + 0.045, ojo.z + 0.025, w.co.z)
        if x > 0.064 and k > 0:
            w.co.x = math.copysign(x + ((0.064 + (x - 0.064) * 0.25) - x) * k, w.co.x)
    cuerpo.data.update()


def peinar(cuerpo, rig, nacimiento):
    """Pone todo el pelo. Devuelve el casco, cuyo borde es el nacimiento."""
    azar = np.random.default_rng(11)
    p_.ALA_FUERA, p_.ALA_DENTRO = [(0.5, 36), *p_.ALA_FUERA[1:]], [(0.9, 73), (13, 69), *p_.ALA_DENTRO[2:]]  # Nacen en la misma raya: si no, asomaba el casco.
    p_.ALA_CENTRO, p_.ALA_RADIOS = Vector((0.036, -0.038, 1.577)), Vector((0.0350, 0.0695, 0.0515))
    _, casco = v.peinar(cuerpo, rig, hitos=nacimiento, eje_mono=p_.MONO, repite=5, rugosidad=0.55, borde=0.07, color=tuple(0.6 * c for c in NEGRO))
    for nombre in ("pelo-mono", "horquilla", "horquilla-remate"):
        if nombre in bpy.data.objects:
            bpy.data.objects.remove(bpy.data.objects[nombre], do_unlink=True)
    pelo = foto()
    # Lo opaco de debajo (casco, lazo y fondo de la melena), con el mismo pelo.
    liso = next(n for n in bpy.data.materials["pelo"].node_tree.nodes if n.type == "TEX_IMAGE")
    liso.image = v.imagen("pelo-liso", (pelo[:, : pelo.shape[0]] * 0.75).astype(np.float32))
    m = p_.Melena(cuerpo)
    base = p_.CENTRO + p_.MONO * (m.radio(p_.MONO) + 0.004)
    raya(m, rig)
    mat = material(pelo, azar)
    coronilla(m, rig, mat)
    lados(m, rig, mat, azar)
    m.alas = True
    centros = p_.cadenas(rig, m)
    p_.fondo(m, centros, rig)
    for w in bpy.data.objects["pelo-fondo"].data.vertices:
        w.co = salva(w.co)
    for q in bpy.data.objects["pelo-fondo"].data.uv_layers.active.data:  # Solo hebras derechas: donde asomaba, el dibujo parecía un nudo.
        q.uv = (q.uv[0] * 0.5, 0.5)
    global ORILLA
    ORILLA = [(abs(p.x), p.z) for p in p_.ala(m, 1, 0.0, 60, 0.0)[:42]]
    nuca(m, rig, centros)
    melena(m, rig, mat, centros, azar)
    m.cadena = None
    lazo(m, rig, base, azar)
    m.cerrar(rig, material_melena(*mechones(pelo, azar)))
    aparte = [o for o in bpy.data.objects if o.name.startswith(("pelo-tiras", "pelo-lazo"))]
    for o in aparte:  # La cadenita se posa en las alas, no en los pelitos sueltos ni en el lazo.
        o.name = "x-" + o.name
    p_.cadena(rig)
    for o in aparte:
        o.name = o.name[2:]
    return casco
