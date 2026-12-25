"""Mechones de pelo: la textura pelo a pelo y el material que comparten las melenas."""
import bpy
import numpy as np

import vestuario as v

# Las tiras de la textura: (pelos, claridad, desde dónde empiezan las puntas).
# Las tres primeras son fondo en sombra; las siguientes, mechones con luz; las
# dos últimas, unos pocos pelos sueltos.
TIRAS = ((520, 0.55, 0.34), (480, 0.62, 0.38), (440, 0.70, 0.34), (520, 0.95, 0.10), (480, 1.05, 0.12),
         (420, 1.10, 0.46), (30, 1.45, 0.34), (16, 1.75, 0.42))
TOPE = 2.4  # El color de cada mechón solo puede oscurecer: la textura va así de aclarada.
FONDO, LUZ, RAIZ, SUELTO, CLARO = (0, 1, 2), (3, 4, 5), (3, 4), (6, 7), (4, 5, 5)


def textura_mechones(azar, color, ceniciento=0.6):
    """Un mechón por tira, pelo a pelo: puntas desiguales y brillo propio. `ceniciento`, cuánto tira a gris lo claro."""
    ancho, alto = 4096, 1024
    hueco = ancho // len(TIRAS)
    alfa, tono, bulto = (np.zeros((alto, ancho), np.float32) for _ in range(3))
    v_ = np.linspace(0, 1, alto)
    filas = np.arange(alto)
    for m, (pelos, claridad, corte) in enumerate(TIRAS):
        # Los pelos van en hebras: cada una se junta, ondula y brilla a su manera.
        hebras = [(azar.uniform(0.08, 0.92), azar.uniform(1, 4), azar.uniform(0, 6), azar.uniform(0.91, 1.10))
                  for _ in range(max(6, min(pelos // 14, 11)))]
        for k in range(pelos):
            eje, frec, fase, luz = hebras[k % len(hebras)]
            aparte = azar.normal(0, 0.055)
            u = np.clip(eje + aparte, 0.03, 0.97)
            punta = 0.015 + corte * (azar.random() ** 1.8 + 0.5 * abs(eje - 0.5))
            junta = 0.18 + 0.82 * v_ ** 0.8  # Hacia la punta cada hebra se estrecha.
            x = eje + (u - eje) * junta + 0.018 * np.sin(v_ * frec + fase) + 0.004 * np.sin(v_ * azar.uniform(6, 14) + k)
            x = 0.5 + (x - 0.5) * (0.80 + 0.20 * v_)
            j = ((m + np.clip(x, 0.02, 0.98)) * hueco).astype(int)
            # Satinado: pelos casi iguales y algún hilo claro. Con el borde de cada hebra
            # muy oscuro parecería un cordón.
            pelo = claridad * luz * azar.uniform(0.74, 1.20) * (1 - 0.12 * min(abs(aparte) / 0.11, 1) ** 2)
            if m >= 3 and azar.random() < 0.06:
                pelo *= 1.45
            franja = pelo * (0.94 + 0.12 * np.sin(v_ * 7 + fase + azar.normal(0, 0.3)))
            raiz = np.clip((1 - v_ - 0.05 * azar.random()) / 0.02, 0, 1)  # La raíz tampoco es un corte recto.
            afila = 0.02 if corte < 0.2 else 0.09
            sale = azar.uniform(0.3, 1.0)
            for d, w in ((0, 1.0), (1, 1.0), (2, 0.9), (-1, 0.9), (3, 0.45), (-2, 0.45)) if m >= 5 else ((0, 1.0), (1, 0.9), (2, 0.45), (-1, 0.45)):
                q = np.clip(j + d, m * hueco, (m + 1) * hueco - 1)
                fuerza = raiz * np.clip((v_ - punta - afila * abs(d)) / 0.05, 0, 1)  # Acaba en aguja.
                gana = fuerza * w > alfa[filas, q] - 0.05 * (azar.random() < 0.5)
                alfa[filas[gana], q[gana]] = (fuerza * w)[gana]
                tono[filas[gana], q[gana]] = franja[gana]
                bulto[filas[gana], q[gana]] = w * sale
    # El relieve, pelo a pelo: cada uno es un hilo redondo, más alto o más hundido.
    bulto = (np.roll(bulto, 1, 1) + 2 * bulto + np.roll(bulto, -1, 1)) / 4
    pende = (np.roll(bulto, -1, 1) - np.roll(bulto, 1, 1)) * 0.9
    normal = np.dstack([-pende, np.zeros_like(pende), np.ones_like(pende)])
    normal = (normal / np.linalg.norm(normal, axis=2, keepdims=True) * 0.5 + 0.5)[::2]
    for m, (_, claridad, _) in enumerate(TIRAS):  # Lo transparente, del mismo tono: si no, ribetea.
        zona = np.s_[:, m * hueco:(m + 1) * hueco]
        tono[zona][alfa[zona] == 0] = claridad * 0.92
    tono = np.clip(tono, 0.12, 3.2)[..., None]
    # Lo oscuro tira a castaño y lo claro a ceniza.
    ceniza = np.array(color) * tono * TOPE
    gris = ceniza.mean(2, keepdims=True) * np.array([1.04, 0.98, 0.97])
    return (ceniza + (gris - ceniza) * np.clip((tono - 0.9) / 2.5, 0, ceniciento)).astype(np.float32), alfa, normal.astype(np.float32)


def material_melena(rgb, alfa, normal):
    """Tiras con transparencia y relieve; el color de cada mechón va en los vértices («mechon»)."""
    tiras = v.material("melena", v.imagen("melena", rgb, alfa), 0.56, alfa=True)
    # El color de cada mechón va en los vértices.
    nodos, enlaces = tiras.node_tree.nodes, tiras.node_tree.links
    mezcla, propio = nodos.new("ShaderNodeMix"), nodos.new("ShaderNodeVertexColor")
    mezcla.data_type, mezcla.blend_type, propio.layer_name = "RGBA", "MULTIPLY", "mechon"
    mezcla.inputs["Factor"].default_value = 1
    foto = next(n for n in nodos if n.type == "TEX_IMAGE")
    entradas = [e for e in mezcla.inputs if e.type == "RGBA"]
    enlaces.new(foto.outputs["Color"], entradas[0])
    enlaces.new(propio.outputs["Color"], entradas[1])
    enlaces.new(next(e for e in mezcla.outputs if e.type == "RGBA"), nodos["Principled BSDF"].inputs["Base Color"])
    relieve = bpy.data.images.new("melena-relieve", normal.shape[1], normal.shape[0])
    relieve.colorspace_settings.name = "Non-Color"
    relieve.pixels.foreach_set(np.dstack([normal, np.ones(normal.shape[:2], np.float32)]).ravel())
    relieve.pack()
    n_relieve, n_mapa = nodos.new("ShaderNodeTexImage"), nodos.new("ShaderNodeNormalMap")
    n_relieve.image = relieve
    enlaces.new(n_relieve.outputs["Color"], n_mapa.inputs["Color"])
    enlaces.new(n_mapa.outputs[0], nodos["Principled BSDF"].inputs["Normal"])
    return tiras
