"""El pelo del príncipe Dan: castaño ceniza, peinado hacia atrás con volumen, un moño bajo el guan de laca con pasador de bronce
y el resto por la espalda. Las orejas, el cuello y los hombros quedan a la vista.

Lo peinado es una capa sobre el casco con el pelo de su propio retrato, de frente y de perfil (`capa`): pelo a pelo con tiras
salía a cintas. Encima, hebras sueltas que rompen el contorno. Lo que cae por la espalda sí son tiras, y cuelga de cadenas de
huesos («Melena0_0»…) que mueve src/melena.ts."""
import math

import bpy
import numpy as np
from mathutils import Vector

import bordado
import retrato
import rostro
import vestuario as v
from mechones import FONDO, LUZ, RAIZ as BASTOS, SUELTO, TIRAS, TOPE, material_melena, textura_mechones

EJE = Vector((0, 0.40, 0.92)).normalized()  # Hacia el moño.
CENIZA = (0.126, 0.083, 0.068)
RAIZ = tuple(0.66 * c for c in CENIZA)  # El que se pinta en la piel.
LACA, BRONCE = (0.013, 0.011, 0.011), (0.30, 0.185, 0.085)
# Hasta dónde llega el casco (ver vestuario.py): por la frente y las sienes pasa del nacimiento, que lo dibuja el retrato.
NACIMIENTO = [(0.0, 2.06), (0.12, 2.05), (0.30, 2.03), (0.50, 2.04), (0.70, 2.06), (1.00, 2.12), (1.18, 2.16), (1.32, 2.18),
              (1.46, 2.08), (1.62, 1.93), (1.85, 1.77), (2.2, 1.64), (2.8, 1.54), (math.pi, 1.52)]
VOLUMEN = 0.0015  # Casi nada: el volumen lo da `capa`, que sabe dónde nace el pelo.
TUPE = 0.011  # Lo que sale el pelo por delante de la frente, nada más nacer.
BAJA = 0.0002  # Lo que se corrige el nacimiento de la foto de frente, medido con las dos imágenes igualadas por los ojos.
NUCA = 1.605  # Por debajo, el pelo que baja del moño ya no va pegado a la cabeza.
ALTO, BAJO, TRAMOS, CADENAS, MEDIA = 1.47, 1.08, 5, 7, 0.105  # De dónde a dónde cuelgan las cadenas, cuántas son y lo que abarcan.


def peinar(cuerpo, rig, centro, orejas):
    """El casco que hay debajo de los mechones: sus filas, del nacimiento al moño."""
    base, casco = v.peinar(cuerpo, rig, centro, NACIMIENTO, EJE, repite=5, rugosidad=0.6, borde=0.16, volumen_maximo=VOLUMEN, color=RAIZ, retira=0.13,
                           craneo=orejas.craneo)  # Pasa por debajo de la oreja: rodearla lo retorcía. `capa` lo borra ahí.
    bpy.data.objects["pelo-casco"].active_material.node_tree.nodes["Principled BSDF"].inputs["Specular IOR Level"].default_value = 0.15
    for n in ("horquilla", "horquilla-remate", "pelo-mono"):
        if n in bpy.data.objects:
            bpy.data.objects.remove(bpy.data.objects[n], do_unlink=True)
    return casco


def pesos(p):
    """Arriba, de la cabeza; lo que cae, entre las dos cadenas más cercanas."""
    cabeza = v.suave(1.43, 1.51, p.z)
    q = (min(max(p.x / MEDIA, -1), 1) + 1) / 2 * (CADENAS - 1)
    c = min(int(q), CADENAS - 2)
    t = min(max((ALTO - p.z) / (ALTO - BAJO) * TRAMOS - 0.5, 0), TRAMOS - 1)
    i = min(int(t), TRAMOS - 2)
    reparto = {"Head": cabeza}
    for cadena, k in ((c, 1 - q + c), (c + 1, q - c)):
        for tramo, w in ((i, 1 - t + i), (i + 1, t - i)):
            reparto[f"Melena{cadena}_{tramo}"] = k * w * (1 - cabeza)
    mayores = dict(sorted(reparto.items(), key=lambda r: -r[1])[:4])
    total = sum(mayores.values())
    return {k: w / total for k, w in mayores.items() if w > 0.002}


def cadenas(rig, tras):
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    huesos = rig.data.edit_bones
    for k in range(CADENAS):
        x, padre = MEDIA * (2 * k / (CADENAS - 1) - 1), huesos[v.H + "Spine2"]
        puntos = [Vector((x, tras(x, z) + 0.018, z)) for z in (ALTO + (BAJO - ALTO) * i / TRAMOS for i in range(TRAMOS + 1))]
        for i in range(TRAMOS):
            b = huesos.new(f"{v.H}Melena{k}_{i}")
            b.head, b.tail, b.parent, b.use_deform = puntos[i], puntos[i + 1], padre, True
            padre = b
    bpy.ops.object.mode_set(mode="OBJECT")


def volumen(a, t):
    """Lo que se levanta el peinado sobre el casco: sobre la frente, antes de ir hacia atrás. `a`, 0 en medio de la frente; `t`, 0 en el nacimiento."""
    return (0.0095 + 0.0065 * v.suave(0.35, 0.80, abs(a)) * v.suave(2.1, 1.6, abs(a))) * v.suave(0, 0.30, t) + 0.0060 * v.suave(1.15, 0.30, abs(a)) * v.suave(0, 0.12, t) * v.suave(0.75, 0.15, t)


def enfoques(suyo):
    """Las dos fotos del retrato: la imagen, la función que lleva a sus píxeles un punto (contado desde los ojos) y en qué lado manda."""
    A = np.column_stack([suyo.meta, np.ones(len(suyo.meta))])
    afin, *_ = np.linalg.lstsq(A, suyo.foto, rcond=None)
    falta = retrato.campo(suyo.meta, suyo.foto - A @ afin, (0.018, 0.008, 0.004))
    lejos = lambda z: 1 - rostro.suave(0.040, 0.062, z)[:, None]  # Por encima de la frente ya no hay puntos: manda la semejanza.
    semeja, en = retrato.semejanza(suyo.lado)

    def frente(x, y, z):
        q = np.column_stack([x, z + BAJA * rostro.suave(0.030, 0.060, z)])
        return np.column_stack([q, np.ones(len(q))]) @ afin + falta(q) * lejos(z)

    def lado(x, y, z):  # El mismo a los dos lados.
        q = np.column_stack([y, z])
        return semeja(q) + en(q)

    de_lado = suyo.imagen(suyo.archivo.with_name(suyo.archivo.stem + "-lado.webp"))
    return (suyo.imagen(), frente, lambda a: a < 1.12), (de_lado, lado, lambda a: 1.12 <= a < 2.3)


def nacimiento(centro, casco, suyo, medidas, craneo, filas=56, columnas=176):
    """La malla de `capa`, aún pegada a la piel; hacia dónde se levanta cada punto; y dónde nace el pelo en cada columna, según las fotos."""
    m, n = len(casco), len(casco[0])
    C = np.array([[tuple(p) for p in fila] for fila in casco])
    # Sale un poco por delante del nacimiento: ahí el retrato dice qué es pelo y qué es piel.
    ts = np.linspace(0, 1, filas) ** 1.15
    P = np.zeros((filas, columnas, 3))
    F = np.zeros((filas, columnas, 3))  # Hacia dónde se levanta.
    c0 = np.array(centro)
    for i, t in enumerate(ts):
        q = min(t * (m - 1), m - 1.001)
        a = int(q)
        for j in range(columnas):
            r = j / columnas * n
            b = int(r)
            fila = lambda k: C[k, b % n] * (1 - r + b) + C[k, (b + 1) % n] * (r - b)
            p = fila(a) * (1 - q + a) + fila(a + 1) * (q - a)
            d = (p - c0) / np.linalg.norm(p - c0)
            toca = craneo.ray_cast(centro + Vector(d) * 0.3, -Vector(d), 0.3)[0]
            P[i, j], F[i, j] = np.array(toca or Vector(p)) + d * 0.0011, d
    giro = [(j / columnas * 2 * math.pi + math.pi) % (2 * math.pi) - math.pi for j in range(columnas)]
    ojo, piel = medidas.ojo, tono_piel(suyo).mean()
    nace = np.zeros(columnas)
    for archivo, en, vale in enfoques(suyo):
        px = en(P[..., 0].ravel(), P[..., 1].ravel() - ojo.y, P[..., 2].ravel() - ojo.z).reshape(filas, columnas, 2)
        luz = retrato._leer(archivo, px[..., 0], px[..., 1]).mean(-1) / piel
        luz = np.where((P[..., 1] - ojo.y < 0.030) & (P[..., 2] - ojo.z < 0.044), 1.0, luz)  # Las cejas no son pelo de la cabeza.
        for j, a in enumerate(giro):
            if vale(abs(a)):
                # La primera fila oscura con más pelo detrás: un brillo entre mechones no la mueve.
                seguido = [luz[i : i + 5, j].mean() < 0.50 and luz[i, j] < 0.60 for i in range(filas * 3 // 4)]
                nace[j] = ts[seguido.index(True)] if True in seguido else 0
    nace = np.median([np.roll(nace, k) for k in range(-3, 4)], axis=0)
    for _ in range(12):
        nace = (np.roll(nace, 1) + 2 * nace + np.roll(nace, -1)) / 4
    P -= F * (0.0006 * np.clip((nace[None] + 0.04 - ts[:, None]) / 0.04, 0, 1))[..., None]  # Sobre la piel, pegada: si no, su canto hacía una raya.
    print("NACE", [(round(giro[j], 2), round(float(nace[j]), 3)) for j in range(0, columnas // 2, 5)])
    return P, F, ts, giro, nace


def raices(malla, dentro=0.08):
    """El nacimiento, un poco por dentro del de las fotos: de ahí hacia arriba, el cuero cabelludo va pintado y lo tapa la capa."""
    P, _, ts, giro, nace = malla
    mas = [0.09 * v.suave(0.35, 0.60, abs(a)) * v.suave(1.25, 1.0, abs(a)) for a in giro]  # En las esquinas de la frente, más: se asomaban.
    return [Vector([np.interp(t + dentro + m, ts, P[:, j, k]) for k in range(3)]) for j, (t, m) in enumerate(zip(nace, mas))]


def tono_piel(suyo):
    """El color de la piel en el retrato, por las mejillas."""
    _, en, _ = enfoques(suyo)[0]
    x, z = (c.ravel() for c in np.meshgrid(np.linspace(-0.035, 0.035, 60), np.linspace(-0.045, -0.015, 40)))
    px = en(x, x * 0, z)
    return np.median(retrato._leer(suyo.imagen(), px[:, 0], px[:, 1]).reshape(-1, 3), axis=0)


def capa(rig, centro, suyo, medidas, malla, orejas, ancho=2048, alto=1024):
    """El pelo peinado, con el dibujo del retrato: de frente y de perfil. En la orilla es transparente entre pelo y pelo."""
    P, F, ts, giro, nace = malla
    P, (filas, columnas), c0 = P.copy(), P.shape[:2], np.array(centro)
    hacia = P - c0  # Hacia dónde mira el casco, sin el tupé: si no, por debajo de él mandaba la foto de lado.
    hacia /= np.linalg.norm(hacia, axis=2, keepdims=True)
    ojo, media, s = medidas.ojo, tono_piel(suyo), rostro.suave
    piel = media.mean()
    for i, t in enumerate(ts):  # Hasta donde nace va pegado a la piel.
        for j, a in enumerate(giro):
            q = max(t - nace[j] - 0.01, 0) / (0.99 - nace[j])
            P[i, j] += F[i, j] * volumen(a, q)
            P[i, j, 1] -= TUPE * v.suave(1.1, 0.35, abs(a)) * v.suave(-0.02, 0.09, q) * v.suave(0.45, 0.06, q)
    for _ in range(2):
        P[1:-1] = (P[:-2] + 2 * P[1:-1] + P[2:]) / 4
    N = np.cross(np.roll(P, -1, 1) - np.roll(P, 1, 1), np.gradient(P, axis=0))
    N /= np.maximum(np.linalg.norm(N, axis=2, keepdims=True), 1e-9)
    N *= np.sign((N * (P - c0)).sum(2, keepdims=True))

    def amplia(A):
        """Del dibujo de la malla al de la imagen; a lo ancho da la vuelta."""
        x = (np.arange(ancho) + 0.5) / ancho * columnas
        y = (np.arange(alto) + 0.5) / alto * (filas - 1)
        a, b = x.astype(int), np.minimum(y.astype(int), filas - 2)
        fx, fy = (x - a)[None, :, None], (y - b)[:, None, None]
        fila = lambda k: A[k][:, a % columnas] * (1 - fx) + A[k][:, (a + 1) % columnas] * fx
        return fila(b) * (1 - fy) + fila(b + 1) * fy

    fotos = []
    for foto, en, _ in enfoques(suyo):
        px = amplia(en(P[..., 0].ravel(), P[..., 1].ravel() - ojo.y, P[..., 2].ravel() - ojo.z).reshape(filas, columnas, 2))
        fotos.append(retrato._leer(foto, px[..., 0], px[..., 1]))
    frente, lado = fotos
    Nf, Pf, Hf = amplia(N), amplia(P), amplia(hacia)
    de_frente = s(0.25, 0.72, -Nf[..., 1] - 0.55 * np.abs(Nf[..., 0]) + 0.35 * np.clip(Nf[..., 2], 0, 1))
    de_frente = np.maximum(de_frente, s(0.42, 0.24, np.abs(Hf[..., 0])) * s(0.45, 0.65, -Hf[..., 1]))
    # En la esquina de la frente, la de lado ve piel donde la de frente ve pelo, y es esta la que vale.
    esquina = s(0.84, 0.66, np.abs(Hf[..., 0])) * s(0.02, 0.22, -Hf[..., 1])
    de_frente = np.maximum(de_frente, esquina * s(0.32, 0.46, lado.mean(-1) / piel))
    color = lado * (1 - de_frente[..., None]) + frente * de_frente[..., None]
    claro_frente = frente.mean(-1) / piel * s(0.0, 0.08, de_frente)  # En las esquinas, si de frente se ve piel, es piel.
    luz = color.mean(-1)
    t = (np.arange(alto) + 0.5)[:, None] / alto
    # Solo la orilla deja ver la piel; más adentro, si la foto trae piel u oreja, se rellena con pelo.
    f = lambda k, L: np.exp(-2 * (np.pi * k * np.fft.fftfreq(L)) ** 2)
    borra = lambda a, k: np.fft.ifft2(np.fft.fft2(a) * f(k, alto)[:, None] * f(k * 1.6, ancho)[None]).real
    es_piel = np.maximum(s(0.42, 0.86, luz / piel), s(0.46, 0.86, claro_frente))
    entra = t - amplia(np.repeat(nace[None, :, None], filas, 0))[..., 0]  # Pasado el nacimiento, todo es pelo.
    es_piel = es_piel * s(0.075, 0.030, entra)
    entra = s(0.075, 0.030, entra)
    ajeno = np.maximum(s(0.52, 0.68, borra(luz, 5) / piel), s(0.36, 0.22, (color[..., 0] - color[..., 2]) / np.maximum(luz, 0.01)))  # Y el fondo gris y el guan.
    atras = s(0.30, 0.42, np.abs((np.arange(ancho) / ancho + 0.5) % 1 - 0.5))[None]  # La nuca, que se funde poco a poco.
    orilla = s(0.66, 0.56, t) * s(0.015, 0.10, borra(es_piel, 14))  # Un brillo entre mechones no es piel.
    orilla = orilla * entra  # Lo que traiga de piel la foto más adentro se rellena con pelo.
    alfa = np.clip(1 - es_piel * orilla, 0, 1) * (s(0.01, 0.17, t) * (1 - atras) + s(0.02, 0.16, t) * atras)
    alfa = alfa * np.maximum(s(0.026, 0.032, Pf[..., 1] - ojo.y), s(0.038, 0.046, Pf[..., 2] - ojo.z))  # La cola de la ceja no es pelo.
    tapa = np.array([[float(orejas.en(Vector(q), 0.0015)) for q in fila] for fila in P])  # Bajo la oreja no se ve, y asomaba por ella.
    # Delante de la oreja se deshace en hebras: con la orilla lisa hacía un pico recto sobre la piel.
    hebra = np.clip((luz - borra(luz, 4)) / np.maximum(borra(luz, 12), 0.02), -0.6, 0.6)
    tapada = borra(amplia(tapa[..., None])[..., 0], 9)
    alfa = alfa * s(0.66, 0.06, tapada - 0.55 * hebra * s(0.0, 0.15, tapada))
    # Nada más nacer, el pelo deja ver la piel entre hebra y hebra, y se cierra poco a poco: si no, la orilla parecía recortada.
    dentro_ = (t - amplia(np.repeat(nace[None, :, None], filas, 0))[..., 0]) / 0.055
    al_azar = np.random.default_rng(5).normal(size=(alto, ancho))
    al_azar = np.fft.ifft2(np.fft.fft2(al_azar) * f(7, alto)[:, None] * f(1.1, ancho)[None]).real
    umbral = np.clip(0.30 + 0.9 * hebra + 0.20 * al_azar / al_azar.std(), 0, 0.92)
    delante = s(1.30, 1.10, np.abs((np.arange(ancho) / ancho + 0.5) % 1 - 0.5) * 2 * np.pi)[None]
    alfa = alfa * (1 - delante * (1 - s(-0.16, 0.16, dentro_ - umbral)))
    # Entre pelo y piel, la foto trae los dos mezclados: se le quita la piel. Donde no hay pelo, el tono del más cercano.
    solo = np.clip((color - (1 - alfa[..., None]) * media * 0.92) / np.maximum(alfa, 0.3)[..., None], 0.01, 1)
    color = color * (1 - orilla[..., None]) + solo * orilla[..., None]
    # Lo que aún salga anaranjado, de la piel de debajo, al tono del pelo.
    luz, pelo = color.mean(-1), np.median(color[(ajeno < 0.05) & (orilla < 0.05)], axis=0)
    tibio = s(1.12, 1.45, (color[..., 0] - color[..., 2]) / np.maximum(luz, 0.01) / ((pelo[0] - pelo[2]) / pelo.mean()))[..., None]
    color = color * (1 - tibio) + 0.85 * luz[..., None] * pelo / pelo.mean() * tibio
    hay = (1 - ajeno * (1 - orilla)) * s(0.08, 0.35, alfa)
    pelo = np.median(color[hay > 0.9], axis=0)
    cerca = np.dstack([(borra(color[..., k] * hay, 22) + 1e-3 * pelo[k]) / (np.maximum(borra(hay, 22), 0) + 1e-3) for k in range(3)])
    color = color * hay[..., None] + cerca * (1 - hay[..., None])
    # Junto a la piel, el pelo sigue siendo ceniza y nace algo más oscuro: la foto lo trae teñido de ella.
    raiz = (s(0.66, 0.56, t) * s(0.01, 0.10, borra(es_piel, 20)))[..., None]
    luz = color.mean(-1, keepdims=True)
    color = color * (1 - raiz) + pelo / pelo.mean() * np.where(luz > pelo.mean(), pelo.mean() + 0.6 * (luz - pelo.mean()), luz) * 0.84 * raiz
    # Las sombras grandes de la foto, a medias: la luz la pone el juego.
    luz = color.mean(-1)
    grande = borra(luz, 60)
    color = np.clip(color * ((np.median(luz) / np.clip(grande, 0.02, 1)) ** (0.45 * (1 - 0.8 * raiz[..., 0])))[..., None], 0.004, 1).astype(np.float32)
    # Lo que mira al suelo, bajo el tupé y en la nuca, el juego ya lo oscurece: con la sombra de la foto encima salía casi negro.
    color = np.clip(color * (1 + 0.55 * s(0.30, -0.45, Nf[..., 2]))[..., None], 0.004, 1).astype(np.float32)
    fino = np.clip((luz - borra(luz, 3)) / np.maximum(borra(luz, 12), 0.02), -0.6, 0.6)
    pende = (np.roll(fino, -1, 1) - np.roll(fino, 1, 1), np.roll(fino, -1, 0) - np.roll(fino, 1, 0))
    normal = np.dstack([-0.9 * pende[0], -0.9 * pende[1], np.ones_like(fino)])
    normal = normal / np.linalg.norm(normal, axis=2, keepdims=True) * 0.5 + 0.5
    mat = v.material("pelo-capa", v.imagen("pelo-capa", color, alfa.astype(np.float32)), 0.52, alfa=True)
    bordado.capas(mat, bordado.imagen_datos("pelo-capa-relieve", normal.astype(np.float32)))
    mat.node_tree.nodes["Principled BSDF"].inputs["Specular IOR Level"].default_value = 0.30
    vs = [Vector(p) for p in P.reshape(-1, 3)]
    caras, uvs = [], []
    for i in range(filas - 1):
        for j in range(columnas):
            k = (j + 1) % columnas
            caras.append((i * columnas + j, i * columnas + k, (i + 1) * columnas + k, (i + 1) * columnas + j))
            uvs.append(tuple(((j + dj) / columnas, (i + di) / (filas - 1)) for di, dj in ((0, 0), (0, 1), (1, 1), (1, 0))))
    o = v.crear("pelo-capa", rig, vs, caras, uvs, [mat], [0] * len(caras), [{"Head": 1}] * len(vs))
    for cara in o.data.polygons:
        if cara.normal.dot(cara.center - centro) < 0:
            cara.flip()
    o.data.update()
    o["nace"] = [float(max(t, 0) ** (1 / 1.15) * (filas - 1)) for t in nace]  # En qué fila nace el pelo, para `cabellera`.
    bpy.data.objects.remove(bpy.data.objects["pelo-casco"], do_unlink=True)  # Ya no hace falta: debajo, el cuero cabelludo va pintado.
    return [[Vector(p) for p in fila] for fila in P]


def cabellera(rig, centro, casco, orejas, tras, suyo, ojo):
    """`tras(x, z)`: por dónde va la espalda, ya vestida."""
    azar = np.random.default_rng(11)
    rgb, alfa, relieve = textura_mechones(azar, CENIZA, 0.10)
    # Hebras claras y oscuras, como en lo peinado: con todas iguales la coleta parecía de otro pelo, liso y rojizo.
    claro = rgb.mean(2, keepdims=True)
    medio = np.concatenate([np.full((1, claro.shape[1] // len(TIRAS), 1), claro[:, k * claro.shape[1] // len(TIRAS):(k + 1) * claro.shape[1] // len(TIRAS)].mean()) for k in range(len(TIRAS))], 1)
    rgb = (rgb * np.clip(claro / medio, 0.3, 2.2) ** 1.1).astype(np.float32)
    mat = material_melena(rgb, alfa, relieve)
    mat.node_tree.nodes["Principled BSDF"].inputs["Specular IOR Level"].default_value = 0.30
    alto, vuelta = len(casco), len(casco[0])
    vertices, caras, uvs, colores, reparto, normales = [], [], [], [], [], []
    ondas = [(k, azar.uniform(0, 6.3), azar.uniform(0.3, 1)) for k in (5, 9, 14, 23)]
    elige = lambda grupo: int(grupo[azar.integers(len(grupo))])

    def en_casco(i, j):
        i = min(max(i, 0), alto - 1.001)
        a, b = int(i), int(math.floor(j))
        fila = lambda k: casco[k][b % vuelta].lerp(casco[k][(b + 1) % vuelta], j - b)
        return fila(a).lerp(fila(a + 1), i - a)

    def afuera(p):
        return (p - Vector((0, centro.y, min(max(p.z, 1.44), centro.z)))).normalized()

    def tira(guia, ancho, dibujo, luz, brillo, trozo=0.96, corto=False, abulta=0.0006):
        """Una tira por esos puntos, de la raíz a la punta. `ancho(t)`, medio ancho."""
        n, filas = len(vertices), len(guia)
        columnas = (-1, 1) if ancho(0.4) < 0.0036 else (-1, 0, 1)
        orilla = 0.02 if trozo > 0.9 else azar.uniform(0.14, 0.86 - trozo)
        for i, p in enumerate(guia):
            t = i / (filas - 1)
            va = guia[min(i + 1, filas - 1)] - guia[max(i - 1, 0)]
            fuera = afuera(p)
            lado = va.cross(fuera).normalized()
            for c in columnas:
                vertices.append(p + lado * ancho(t) * c + fuera * (abulta if c == 0 else 0))
                q = min(luz * brillo(t) / TOPE, 1)
                colores.append((q, q, q, 1))
                reparto.append(pesos(p))
                cara = va.cross(lado).normalized()
                normales.append((fuera * 0.62 + (cara if cara.dot(fuera) > 0 else -cara) * 0.38).normalized())
        m = len(columnas)
        uv = lambda i, j: ((dibujo + orilla + trozo * j / (m - 1)) / len(TIRAS), (0.65 - 0.30 * i / (filas - 1)) if corto else 0.994 - 0.988 * i / (filas - 1))
        for i in range(filas - 1):
            for j in range(m - 1):
                a = n + i * m + j
                caras.append((a, a + 1, a + m + 1, a + m))
                uvs.append((uv(i, j), uv(i, j + 1), uv(i + 1, j + 1), uv(i + 1, j)))

    # --- 1. De la frente y las sienes al moño.
    def angulo(j):
        return (j / vuelta * 2 * math.pi + math.pi) % (2 * math.pi) - math.pi

    def recogido(j0, medio, dibujo, alza, luz, nace=0.0, serpea=0.4, desvio=0.0, trozo=0.96, filas=13, hasta=1.0, suelto=0.0, ondea=True):
        a0, fase = angulo(j0), azar.uniform(0, 6.3)
        if abs(a0) > 1.9:  # Por detrás lo tapa lo que cae.
            return
        atras = math.copysign(1, a0) * 9.0 * v.suave(0.05, 0.75, abs(a0)) * v.suave(1.7, 1.15, abs(a0))
        nace += ondea * 0.55 * sum(p * (1 + math.sin(k * 2 * math.pi * j0 / vuelta + f)) for k, f, p in ondas)
        guia = []
        for i in range(filas):
            t = hasta * i / (filas - 1)
            j = j0 + atras * (1 - (1 - t) ** 2.5) - atras * t + desvio * math.sin(math.pi * t) + serpea * math.sin(5 * t + fase) * v.suave(0, 0.2, t)
            p = en_casco(nace + (alto - 1 - nace) * t ** 1.15, j)
            guia.append(p + (p - centro).normalized() * (alza * (0.15 + 0.85 * v.suave(0, 0.10, t)) + suelto * math.sin(math.pi * t)))
        paso = 2 * math.pi * 0.10 / vuelta
        tira(guia, lambda t: medio * paso * (1 - 0.45 * t), dibujo, luz, lambda t: 0.66 + 0.42 * math.sin(math.pi * min(0.10 + t * 1.05, 1)), trozo, hasta < 0.6)

    tono = lambda s=0.22: math.exp(azar.normal(0, s))
    for k in range(240):  # Hebras finas, unas más claras que otras.
        recogido(vuelta * azar.random(), azar.uniform(0.022, 0.040), 5, 0.0006 + azar.uniform(0, 0.0008), azar.uniform(0.75, 1.5), azar.uniform(26, 40), azar.uniform(0.1, 0.4), azar.normal(0, 1.6), 0.12)
    for k in range(14):  # Alguno se escapa.
        recogido(vuelta * azar.random(), azar.uniform(0.022, 0.040), 5, 0.0016, azar.uniform(0.8, 1.4), azar.uniform(26, 36), 1.0, azar.normal(0, 3.0), 0.12, suelto=azar.uniform(0.0008, 0.0020))

    # Pelitos finos que salen de la piel un poco por delante del nacimiento: sin ellos era una orilla recortada.
    capa_ = bpy.data.objects["pelo-capa"]
    filas_nace = list(capa_["nace"])
    del capa_["nace"]
    puestos = 0
    while puestos < 420:
        a = azar.uniform(-1.22, 1.22)
        j = (a % (2 * math.pi)) / (2 * math.pi) * vuelta
        sale = filas_nace[int(j) % len(filas_nace)] - 1.5 * azar.random() ** 1.6 + 1.6 * azar.random()
        if sale > 0.3:
            recogido(j, azar.uniform(0.024, 0.044), 5, azar.uniform(0.0002, 0.0009), azar.uniform(0.55, 0.95), sale, azar.uniform(0.1, 0.5), math.copysign(1.6, a) * v.suave(0.03, 0.35, abs(a)) + azar.normal(0, 0.8), 0.12, 9, azar.uniform(0.22, 0.45), azar.uniform(0, 0.0010), False)
        puestos += 1

    # La patilla, pelo a pelo donde la foto de lado la tiene: solo pintada salía borrosa.
    foto, en, _ = enfoques(suyo)[1]
    claro = tono_piel(suyo).mean()
    hechos = 0
    for _ in range(9000):
        if hechos >= 520:
            break
        s, y, z = azar.choice((-1, 1)), azar.uniform(0.035, 0.068), azar.uniform(-0.056, 0.012)  # Más atrás, lo oscuro es la sombra del lóbulo.
        px = en(np.zeros(1), np.array([y]), np.array([z]))
        if retrato._leer(foto, px[:, 0], px[:, 1]).mean() > 0.42 * claro:
            continue
        largo, cae, guia = azar.uniform(0.006, 0.012), azar.normal(0.10, 0.16), []
        curva = azar.normal(0, 0.42)
        for i in range(6):
            t = i / 5
            toca = orejas.craneo.ray_cast(Vector((s * 0.2, ojo.y + y + largo * (cae * t + curva * t * t), ojo.z + z - largo * t)), Vector((-s, 0, 0)), 0.2)
            if not toca[0] or orejas.en(toca[0], 0.002) > 0.05:
                break
            guia.append(toca[0] + toca[1].normalized() * (1 if toca[1].x * s > 0 else -1) * (0.0002 + 0.0006 * t))
        if len(guia) == 6:
            tira(guia, lambda t: 0.00028 * (1 - 0.5 * t), 5, azar.uniform(0.60, 1.25), lambda t: 1.0, 0.12, True, 0)
            hechos += 1
    print("PATILLA", hechos)

    # --- 2 y 3. Lo que cae por la espalda.
    cadenas(rig, tras)
    debajo = v.arbol(bpy.data.objects["pelo-capa"])

    def cabeza_en(x, z):
        """Lo más atrás que llega la cabeza ahí."""
        q = [c.y for c in (a.ray_cast(Vector((x, centro.y + 0.3, z)), Vector((0, -1, 0)), 0.3)[0] for a in (orejas.craneo, debajo)) if c]
        return max(q, default=-1.0)

    def colgar(guia, fin, separa, fase, onda, filas):
        """Sigue la guía hacia abajo: se aparta de la cabeza sin meterse en ella y descansa en la espalda."""
        p, abre = guia[-1], max(min(guia[-1].x / 0.050, 1), -1)
        for i in range(1, filas + 1):
            z = p.z + (fin - p.z) * i / filas
            k = min(max((p.z - z) / (p.z - 1.39), 0), 1)
            x = p.x + (abre * 0.122 * (1 - 0.25 * v.suave(1.38, 1.05, z)) - p.x) * k + onda * math.sin(16 * (p.z - z) + fase) * v.suave(1.52, 1.36, z)
            y = p.y + (tras(x, min(z, 1.43)) + 0.007 + separa - p.y) * k + 0.4 * onda * math.cos(19 * (p.z - z) + fase) * k
            guia.append(Vector((x, max(y, cabeza_en(x, z) + 0.004 + separa * 0.6) if z > 1.50 else y, z)))
        return guia

    def alisa(guia, n, veces=6):
        """La misma línea en `n` puntos seguidos y sin quiebros."""
        q = np.array(v.curva(guia, 60)[0])
        for _ in range(veces):
            q[1:-1] = (q[:-2] + 2 * q[1:-1] + q[2:]) / 4
        s = np.linspace(0, 59, n)
        return [Vector([np.interp(k, range(60), q[:, c]) for c in range(3)]) for k in s]

    def desde_mono(j, fin, separa, onda, baja=0.0, n=21):
        """Nace bajo el guan, baja pegado a la cabeza y, donde esta se mete hacia la nuca, cuelga."""
        guia, fase = [], azar.uniform(0, 6.3)
        for i in range(12):
            p = en_casco((alto - 1) * (1 - baja) * (1 - i / 16), j)
            if i > 3 and p.z < NUCA:
                break
            guia.append(p + (p - centro).normalized() * (0.0008 + separa * v.suave(0, 0.35, i / 11)))
        return alisa(colgar(guia, fin, separa, fase, onda, 16), n)

    caida = lambda t: 0.80 + 0.22 * v.suave(0, 0.12, t) - 0.10 * v.suave(0.18, 0.34, t) + 0.04 * math.sin(9 * t)
    fina = lambda gordo: (lambda t: gordo * (0.5 + 0.5 * v.suave(0, 0.15, t)) * (1 - 0.6 * v.suave(0.45, 1, t)))
    abanico = lambda k: vuelta * (0.5 + 0.120 * k)
    # La capa de dentro es la que se ve de frente, a los lados del cuello: con el tono de fondo salía negra.
    for capa, (cuantas, separa) in enumerate(((70, 0.0005), (96, 0.0025), (110, 0.0045), (110, 0.0065), (100, 0.0085))):
        for k in range(cuantas):
            q = 2 * (k + azar.uniform(0.1, 0.9)) / cuantas - 1
            guia = desde_mono(abanico(q), 1.085 + azar.uniform(-0.04, 0.05) + 0.05 * q * q, separa * (1 - 0.75 * abs(q) ** 3) + azar.uniform(-0.0004, 0.001), azar.uniform(0.001, 0.004), 0.45 * abs(q) ** 2 * azar.random())
            tira(guia, fina(azar.uniform(0.0050, 0.0075) if capa < 1 else azar.uniform(0.0020, 0.0042)), elige(FONDO if capa < 1 else (4, 5, 5)), (1.45 if capa < 1 else 0.90 + 0.03 * capa) * tono(0.17), caida, 0.96 if capa < 1 else azar.uniform(0.28, 0.45))
    for k in range(1150):  # Hebras finas por encima, unas claras y otras oscuras: son las que se ven.
        q = azar.uniform(-1, 1)
        guia = desde_mono(abanico(q), azar.uniform(1.04, 1.30), azar.uniform(0.0085, 0.0115), azar.uniform(0.001, 0.006), azar.uniform(0, 0.25), 14)
        tira(guia, fina(azar.uniform(0.0005, 0.0012)), 5, 0.98 * tono(0.36), caida, 0.12)

    objeto = v.crear("pelo-tiras", rig, vertices, caras, uvs, [mat], [0] * len(caras), reparto)
    objeto.data.color_attributes.new("mechon", "FLOAT_COLOR", "POINT").data.foreach_set("color", np.array(colores, np.float32).ravel())
    malla = objeto.data
    for cara in malla.polygons:
        if cara.normal.dot(afuera(cara.center)) < 0:
            cara.flip()
    malla.update()
    malla.normals_split_custom_set_from_vertices(normales)
    print(f"PELO {len(caras) * 2} triángulos")
    guan(rig, casco, suyo)


def labrar(suyo):
    """La laca con su dibujo en relieve, sacado del retrato y vuelto como en un espejo para que dé la vuelta."""
    foto = suyo.imagen()[50:98, 432:578]
    foto = foto / np.maximum(foto.mean(0, keepdims=True).mean(2, keepdims=True), 1e-3) * foto.mean()  # Sin la sombra de los lados.
    foto = np.concatenate([foto, foto[:, ::-1]], 1)[::-1]
    y, x = np.meshgrid(np.linspace(0, foto.shape[0] - 1.01, 256), np.linspace(0, foto.shape[1] - 1.01, 1024), indexing="ij")
    foto = retrato._leer(foto, x, y)
    luz = foto.mean(-1)
    mat = v.material("laca-labrada", v.imagen("laca-labrada", np.clip(foto * 0.8, 0.002, 1).astype(np.float32)), 0.50)
    mat.node_tree.nodes["Principled BSDF"].inputs["Specular IOR Level"].default_value = 0.2
    bordado.capas(mat, bordado.imagen_datos("laca-relieve", bordado.normales(np.clip(luz / luz.mean(), 0, 2.5).astype(np.float32), 0.7)))
    return mat


def guan(rig, casco, suyo):
    """Tocado cilíndrico de laca, algo más ancho por arriba, con dos filetes de bronce y un pasador que lo cruza."""
    base = sum((p for p in casco[-1]), Vector()) / len(casco[-1])
    laca = v.material("laca", None, 0.34, LACA)
    labrada = labrar(suyo)
    bronce = v.material("bronce-guan", None, 0.38, BRONCE, 0.85)
    arriba = (EJE * 0.55 + Vector((0, 0, 1)) * 0.45).normalized()
    lado = Vector((1, 0, 0))
    atras = arriba.cross(lado).normalized()
    pie, n = base - arriba * 0.006, 56

    def torno(nombre, perfil, mat):
        anillos = [[pie + (lado * math.cos(a) + atras * math.sin(a) * 0.92) * r * 1.1 + arriba * (h + 0.0035 * (r / 0.03) * math.cos(a) ** 2 * v.suave(0.01, 0.04, h)) for a in (2 * math.pi * k / n for k in range(n))] for h, r in perfil]
        vs, c, uv, ind = v.rejilla(anillos, lambda i, j: (0, 0), True, lambda i, j: 0)
        v.crear(nombre, rig, vs, c, uv, [mat], ind, [{"Head": 1}] * len(vs))

    torno("horquilla-guan", [(-0.004, 0.0290), (0.000, 0.0302), (0.004, 0.0300), (0.0055, 0.0288), (0.012, 0.0284), (0.024, 0.0290), (0.033, 0.0303), (0.0345, 0.0316), (0.0385, 0.0320),
                             (0.0400, 0.0312), (0.0400, 0.0290), (0.0370, 0.0275), (0.0355, 0.0150), (0.0352, 0.0004)], laca)
    pared = [[pie + (lado * math.cos(a) + atras * math.sin(a) * 0.92) * (r + 0.0003) * 1.1 + arriba * (h + 0.0035 * (r / 0.03) * math.cos(a) ** 2 * v.suave(0.01, 0.04, h)) for a in (2 * math.pi * k / n for k in range(n))] for h, r in ((0.0066, 0.0288), (0.012, 0.0284), (0.024, 0.0290), (0.0322, 0.0302))]
    vs, c, uv, ind = v.rejilla(pared, lambda i, j: (j / n * 2, i / 3), True, lambda i, j: 0)
    v.crear("horquilla-labrada", rig, vs, c, uv, [labrada], ind, [{"Head": 1}] * len(vs))
    for k, (h, r) in enumerate(((0.0058, 0.0291), (0.0330, 0.0306))):
        torno(f"horquilla-filete-{k}", [(h - 0.0009, r - 0.0004), (h - 0.0005, r + 0.0006), (h + 0.0005, r + 0.0006), (h + 0.0009, r - 0.0004)], bronce)
    c = pie + arriba * 0.0165
    puntos = [(-0.066, 0.0004), (-0.064, 0.0012), (-0.040, 0.0021), (0.040, 0.0024), (0.052, 0.0025), (0.0525, 0.0033), (0.0545, 0.0033), (0.055, 0.0026), (0.057, 0.0026), (0.0575, 0.0035), (0.066, 0.0036), (0.0675, 0.0028), (0.068, 0.0004)]
    anillos = [[c - lado * x + (arriba * math.cos(q) + atras * math.sin(q)) * r for q in (2 * math.pi * k / 14 for k in range(14))] for x, r in puntos]
    vs, caras, uv, ind = v.rejilla(anillos, lambda i, j: (0, 0), True, lambda i, j: 0)
    v.crear("horquilla-pasador", rig, vs, caras, uv, [bronce], ind, [{"Head": 1}] * len(vs))
