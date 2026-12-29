"""Las telas de Yun, de muestras planas con textura de foto (OpenAI, a partir del dibujo aprobado): seda gruesa roja con remolinos
tejidos, seda marfil y los bordados de los puños, el cuello, la faja y las mangas. Ocupan el sitio de las dibujadas en sedas.py."""
import os

import bpy
import numpy as np

import retrato
import sedas
from rostro import suave

DAMASCO = 0.24  # Metros que cubre la muestra roja: así los remolinos grandes miden seis centímetros, como en el dibujo.
ROJO, MARFIL = np.array((0.440, 0.098, 0.068)), np.array((0.70, 0.645, 0.575))
CONTRASTE = 0.50  # Lo que destacan los remolinos.
BORDADO = np.array((0.80, 0.68, 0.50))  # Lo que se apaga el bordado de las mangas, que venía casi blanco.
ANCHO, ALTO = 2048, 1024


def muestra(nombre):
    """En color lineal, con la fila 0 abajo, y su transparencia."""
    img = bpy.data.images.load(os.path.join(os.path.dirname(os.path.abspath(__file__)), "texturas", f"yun-{nombre}.webp"))
    ancho, alto = img.size
    p = np.empty(ancho * alto * 4, np.float32)
    img.pixels.foreach_get(p)
    bpy.data.images.remove(img)
    p = p.reshape(alto, ancho, 4)
    c = p[..., :3]
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4), p[..., 3]


def entonar(c, tono, contraste):
    return np.clip(tono * (1 + contraste * (c / np.median(c, axis=(0, 1)) - 1)), 0.004, 0.92)


def alza(c):
    """El relieve: lo claro, encima."""
    luz = c.mean(-1)
    return np.clip(luz / np.median(luz), 0, 2)


def rojo():
    c, _ = muestra("rojo")
    h = alza(c)
    return entonar(c, ROJO, CONTRASTE), h * 2.2, 0.86 - 0.10 * suave(0.9, 1.5, h), np.zeros_like(h)


def encoger(c, ancho, alto):
    """La muestra entera en tantos puntos, promediando para que las puntadas no salgan a dientes."""
    x, y = (np.arange(ancho) + 0.5) * c.shape[1] / ancho, (np.arange(alto) + 0.5) * c.shape[0] / alto
    pasos = [max(int(np.ceil(c.shape[k] / n)), 1) for k, n in ((1, ancho), (0, alto))]
    suma = 0
    for i in range(pasos[0]):
        for j in range(pasos[1]):
            xx = (x + ((i + 0.5) / pasos[0] - 0.5) * c.shape[1] / ancho - 0.5) % (c.shape[1] - 1.01)
            yy = (y + ((j + 0.5) / pasos[1] - 0.5) * c.shape[0] / alto - 0.5) % (c.shape[0] - 1.01)
            suma = suma + retrato._leer(c, *np.meshgrid(xx, yy))
    return suma / (pasos[0] * pasos[1])


def brocado():
    """Las franjas de siempre (`sedas.FRANJAS`), cada una con su muestra."""
    marfil, puno, cuello = (muestra(n)[0] for n in ("marfil", "puno", "cuello"))
    igual = lambda c: c / np.median(c, axis=(0, 1))
    marfil, puno, cuello = igual(marfil), igual(puno), igual(cuello)
    trozo = encoger(marfil, 640, ALTO // 2)
    lienzo = np.tile(trozo, (2, ANCHO // 640 + 1, 1))[:, :ANCHO]
    en = lambda franja: [int(q * ANCHO) for q in sedas.FRANJAS[franja]]
    a, b = en("puno")
    lienzo[:, a:b] = encoger(puno, b - a, ALTO)
    a, b = en("cuello")
    tira = encoger(cuello[:, ::-1], int((b - a) * 0.8), ALTO // 3 + 1)  # Tres veces a lo largo; la raya, del lado de la piel.
    lienzo[:, a:b] = np.roll(np.tile(tira, (3, 2, 1)), -int((b - a) * 0.10), 1)[:ALTO, :b - a]
    a, b = en("faja")  # Una fila de nubes en cada una de las dos tiras que asoman.
    fila = encoger(puno[:, 300:724], int((b - a) * 0.17), ALTO // 3 + 1)
    fila = np.tile(fila, (3, 1, 1))[:ALTO]
    for centro in (0.13, 0.87):
        x = a + int((b - a) * centro) - fila.shape[1] // 2
        k = suave(0, 6, np.minimum(np.arange(fila.shape[1]), np.arange(fila.shape[1])[::-1]))[None, :, None]
        lienzo[:, x:x + fila.shape[1]] = lienzo[:, x:x + fila.shape[1]] * (1 - k) + fila * k
    hilo = suave(0.75, 0.45, lienzo[..., 2] / np.maximum(lienzo[..., 0], 0.05))  # Donde hay oro.
    color = np.clip(MARFIL * (1 + 0.85 * (lienzo - 1)), 0.01, 0.92)
    altura = np.clip(lienzo.mean(-1), 0, 2) * (0.8 + 0.5 * hilo) + 0.9 * hilo
    return color, altura, 0.84 - 0.26 * hilo, np.zeros_like(hilo)


def manga():
    """El bordado de las mangas, sobre nada. La fila 0, la punta, que va hacia el hombro."""
    c, alfa = muestra("manga")
    c, alfa = c[::-1], alfa[::-1]
    return np.clip(c * BORDADO, 0.01, 0.92), c.mean(-1) * alfa * 2.4, 0.62 * np.ones_like(alfa), np.zeros_like(alfa), suave(0.25, 0.75, alfa)


def poner():
    sedas.DAMASCO = DAMASCO
    sedas.coral, sedas.brocado, sedas.filigrana = rojo, brocado, manga


def asentar(o, puntos, material="seda", vueltas=14, tira=70):
    """Coloca el dibujo sobre la tela ya puesta. Al caer y ceñirse, el paño se encoge en unos sitios y se estira en otros, y los
    remolinos salían aplastados y con el hilo gordo; así cada triángulo guarda su tamaño (ARAP: se gira cada uno y se reparte)."""
    malla = o.data
    mio = [k for k, m in enumerate(malla.materials) if m.name.split(".")[0] == material]
    capa = malla.uv_layers[0].data
    uv = np.empty(len(malla.loops) * 2)
    capa.foreach_get("uv", uv)
    uv = uv.reshape(-1, 2)
    esquinas = np.array([(c.loop_indices[0], c.loop_indices[k], c.loop_indices[k + 1]) for c in malla.polygons if c.material_index in mio for k in range(1, len(c.loop_indices) - 1)])
    usados = np.unique(esquinas)
    de = np.empty(len(malla.loops), int)
    malla.loops.foreach_get("vertex_index", de)
    # Un punto de la tela es un vértice con su sitio en el dibujo: en las costuras hay dos.
    clave, donde, cual = np.unique(np.c_[de[usados], np.round(uv[usados] * 2000)].astype(np.int64), axis=0, return_index=True, return_inverse=True)
    nuevo = np.zeros(len(malla.loops), int)
    nuevo[usados] = cual.ravel()
    t, n = nuevo[esquinas], len(clave)
    p = np.array(puntos)[clave[:, 0]] / DAMASCO
    q = uv[usados][donde].copy()
    e1, e2 = p[t[:, 1]] - p[t[:, 0]], p[t[:, 2]] - p[t[:, 0]]
    largo = np.maximum(np.linalg.norm(e1, axis=1), 1e-9)
    x2 = (e1 * e2).sum(1) / largo
    y2 = np.sqrt(np.maximum((e2 ** 2).sum(1) - x2 ** 2, 1e-12))
    cero = np.zeros_like(largo)
    plano = np.stack([np.stack([cero, cero], 1), np.stack([largo, cero], 1), np.stack([x2, y2], 1)], 1)
    d1, d2 = q[t[:, 1]] - q[t[:, 0]], q[t[:, 2]] - q[t[:, 0]]
    plano[..., 1] *= np.where(d1[:, 0] * d2[:, 1] - d1[:, 1] * d2[:, 0] < 0, -1, 1)[:, None]
    lados = ((0, 1), (1, 2), (2, 0))
    a, b = np.concatenate([t[:, i] for i, _ in lados]), np.concatenate([t[:, j] for _, j in lados])
    suma = lambda i, val: np.stack([np.bincount(i, val[:, k], n) for k in (0, 1)], 1)
    peso = np.bincount(a, minlength=n) + np.bincount(b, minlength=n)
    por = lambda z: peso[:, None] * z - suma(a, z[b]) - suma(b, z[a])
    estira = lambda: np.quantile(np.abs(np.log(np.linalg.norm(q[a] - q[b], axis=1).clip(1e-9) / np.concatenate([np.linalg.norm(plano[:, i] - plano[:, j], axis=1) for i, j in lados]).clip(1e-9))), (0.5, 0.9))
    antes = estira()
    for _ in range(vueltas):
        # Cuánto está girado cada triángulo respecto al suyo.
        c, s = 0, 0
        for i, j in lados:
            u, w = plano[:, j] - plano[:, i], q[t[:, j]] - q[t[:, i]]
            c, s = c + (u * w).sum(1), s + u[:, 0] * w[:, 1] - u[:, 1] * w[:, 0]
        m = np.maximum(np.hypot(c, s), 1e-12)
        c, s = c / m, s / m
        quiere = np.concatenate([(lambda u: np.stack([c * u[:, 0] - s * u[:, 1], s * u[:, 0] + c * u[:, 1]], 1))(plano[:, j] - plano[:, i]) for i, j in lados])
        r = suma(b, quiere) - suma(a, quiere) - por(q)
        d, rr = r.copy(), (r * r).sum(0)
        for _ in range(tira):  # Gradiente conjugado.
            z = por(d)
            k = rr / np.maximum((d * z).sum(0), 1e-20)
            q, r = q + k * d, r - k * z
            otro = (r * r).sum(0)
            d, rr = r + otro / np.maximum(rr, 1e-20) * d, otro
    uv[usados] = q[nuevo[usados]]
    capa.foreach_set("uv", uv.ravel())
    print("ASENTAR", n, "estirado antes", antes.round(3), "ahora", estira().round(3))


def asentar_vestida(rig):
    """Con la postura de estar de pie, que es como más se la ve."""
    antes = rig.animation_data.action
    rig.animation_data.action = bpy.data.actions["Reposo"]
    bpy.context.scene.frame_set(1)
    o = bpy.data.objects["vestuario"]
    vista = o.evaluated_get(bpy.context.evaluated_depsgraph_get())
    malla = vista.to_mesh()
    puntos = [vista.matrix_world @ w.co for w in malla.vertices]
    vista.to_mesh_clear()
    if len(puntos) != len(o.data.vertices):
        raise ValueError("la tela evaluada no tiene los mismos puntos")
    asentar(o, puntos)
    for img in bpy.data.images:  # El brillo no necesita tantos puntos, y en el teléfono pesan.
        if img.name.split(".")[0] in ("seda-datos", "brocado-datos"):
            img.scale(img.size[0] // 2, img.size[1] // 2)
    rig.animation_data.action = antes
