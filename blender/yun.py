"""Genera a Zhao Yun: su vestido y su peinado de siempre (referencias/yun-dibujo.png) con la cara y la piel de su retrato, como Dan.

Uso (Blender 5.3 con el complemento MPFB y sus paquetes de recursos):
  blender --background --python blender/yun.py -- [--blend SALIDA]
      [--glb SALIDA] [--capturas CARPETA] [--solo-cara]
"""
import os
import sys
from types import SimpleNamespace

import bpy
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ajuar
import alas
import animacion
import panos
import peinado
import principe
import protagonista as base
import retrato
import ropa
import rostro
import vestuario

TONO = (222, 184, 168)

# La cara se lleva al retrato con lo mismo que la de Dan (blender/principe.py), pero con sus medidas.
SUYO = {
    "APERTURA": (0.0131, 0.0054, 0.0037, 0.0040),
    "SEPARA": 0.0004,
    "VOLUMENES": (),
    "PAPADA": ((-0.006, 0.044), (0.0, 0.0)),
    "CUELLO_SALE": 0.0,
    "OJO_SALE": 0.0,
    "PARPADO": 0.0,
    "PERFIL_FOTO": (0.0002849, (269.9, 0.1148)),
}


TINTE_OJO = (0.80, 0.98)  # Iris y blanco.
EMPOLVA = np.array((1.56, 1.52, 1.50), np.float32)  # Va empolvada: más clara que en el retrato, que la luz del juego la oscurece.
LABIOS = np.array((1.60, 0.98, 0.92), np.float32)  # Del granate del retrato a un rojo cálido.


def piel(suyo):
    """La cara pintada, para `rostro.hornear`: la del retrato con su poro, sin las sombras del borde y con los labios más cálidos."""
    pinta = retrato.pintar(suyo, TONO, aclara=0.60, frente=0.30, pelo=True)

    def lienzo_de(medidas, base_):
        centro_z, color, *resto = pinta(medidas, base_)
        lado, media, suave = rostro.LADO, suyo.media, rostro.suave
        X = ((np.arange(lado) + 0.5) / lado - 0.5) * rostro.ANCHO
        Z = (centro_z + X)[:, None].astype(np.float32)
        A, alto = np.abs(X)[None].astype(np.float32), Z - medidas.ojo.z
        # Por encima de donde nace el pelo, piel sin restos de pelo: la tapa el peinado, menos en la raya.
        nace = np.interp(alto, (0.012, 0.016, 0.041, 0.064), (0.120, 0.055, 0.033, 0.0))
        tapa = (suave(-0.004, 0.002, A - nace) * suave(0.010, 0.016, alto))[..., None]
        color = color * (1 - tapa) + media * tapa
        color = retrato.avivar(color, media, np.random.default_rng(8), 0.35, pecas=40)
        luz = color.mean(-1)
        rojo = (color[..., 0] - color[..., 1]) / np.maximum(color[..., 0], 0.02)
        labio = suave(0.50, 0.62, rojo) * suave(medidas.semiboca + 0.006, medidas.semiboca, A) * suave(0.017, 0.013, np.abs(Z - medidas.boca))
        # La sombra que trae la foto junto a la mandíbula y en los lados: ya la pone el juego.
        rasgos = np.maximum(suave(0.056, 0.050, A) * suave(-0.026, -0.020, alto), suave(0.032, 0.026, A) * suave(medidas.boca - 0.022, medidas.boca - 0.016, Z))
        sube = np.clip(0.96 * media.mean() / np.maximum(retrato._borrar(luz, 0.005), 0.02), 1, 2.2)
        color = color * (1 + (sube - 1) * (1 - rasgos))[..., None]
        color = color * (1 + (LABIOS - 1) * labio[..., None])
        polvo = 0.45 + 0.55 * suave(0.45, 0.80, luz / media.mean())[..., None]  # Menos en las cejas y las pestañas.
        color = color * (1 + (EMPOLVA - 1) * polvo * (1 - 0.25 * labio[..., None]))
        # Un rubor leve en los pómulos y en los párpados, como en el dibujo.
        rubor = 0.55 * np.exp(-(((A - 0.043) / 0.016) ** 2 + ((alto + 0.030) / 0.014) ** 2)) + 0.5 * np.exp(-(((A - 0.036) / 0.016) ** 2 + ((alto - 0.011) / 0.0055) ** 2))
        color = color * (1 - rubor[..., None] * np.array((0.02, 0.17, 0.13)) * polvo)
        # Las cuencas y los lados de la nariz ya los oscurece la luz del juego.
        hondo = 0.20 * np.exp(-(((A - 0.018) / 0.009) ** 2 + ((alto - 0.007) / 0.007) ** 2)) + 0.12 * np.exp(-(((A - 0.013) / 0.005) ** 2 + ((alto + 0.014) / 0.014) ** 2))
        color = color * (1 + hondo[..., None] * polvo ** 2)
        # La unión de los labios, en sombra: el borde brillaba a puntitos.
        junta = np.exp(-((Z - medidas.boca - 0.0001 - 0.0008 * np.minimum(A / 0.015, 1)) / 0.0009) ** 2) * suave(medidas.semiboca + 0.001, medidas.semiboca - 0.002, A)
        color = color * (1 - 0.85 * junta)[..., None]
        resto[0] = resto[0] * (1 - junta) + 1.0 * junta
        color = nacimiento(color, A, Z)
        # Fuera del óvalo de la cara, por abajo, manda la foto de perfil: si no, el cuello salía a escalones.
        cara = SimpleNamespace(X=X[None].astype(np.float32), Z=Z)
        *resto, borde = resto
        borde = borde * np.maximum(suave(0.02, 0.45, retrato._dentro(suyo, cara, medidas, 0.30)), suave(-0.015, 0.0, alto))
        return centro_z, color.astype(np.float32), *resto, borde

    return lienzo_de


def nacimiento(color, A, Z):
    """El pelo que nace en la piel, por delante del borde de las alas: hebras cortas que se deshacen hacia la frente."""
    x, z = (np.array(k, np.float32) for k in zip(*alas.ORILLA))
    baja = np.argsort(z)
    a_lo_ancho = A - np.interp(Z, z[baja], x[baja])
    a_lo_alto = Z - np.interp(A, x, z)
    d = np.where((a_lo_ancho < 0) & (a_lo_alto < 0), -np.abs(a_lo_ancho * a_lo_alto) / np.maximum(np.hypot(a_lo_ancho, a_lo_alto), 1e-6), 0.002)
    azar = np.random.default_rng(5)
    fino = azar.uniform(0, 1, 4000)
    sitio = (A - Z + 1.2 * d + 0.0004 * np.sin(900 * (A + Z))) / 0.00022
    hebra = fino[np.floor(sitio).astype(int) % 4000] ** 1.6
    largo = 0.0022 + 0.0065 * hebra
    pelo = rostro.suave(-largo, -0.15 * largo, d) * rostro.suave(z.min() - 0.002, z.min() + 0.012, Z)
    pelo = np.where(d > 0, 1.0 * rostro.suave(z.min() - 0.002, z.min() + 0.012, Z), pelo) * 0.85
    return color * (1 - pelo[..., None]) + np.array(alas.NEGRO, np.float32) * 1.3 * pelo[..., None]


def de_lado(suyo, cuerpo, medidas):
    """La piel de lado. Lo que le toca a cada vértice se reparte entre sus vecinos: si no, en el cuello, que se ve, el borde salía en dientes de sierra."""
    color, datos, vale, sitios = retrato.de_perfil(suyo, cuerpo, medidas, 1.0, 0.35)
    luz = color.mean(-1)
    sube = suyo.media.mean() / np.maximum(retrato._borrar(luz, 0.010 * rostro.ANCHO / retrato.ANCHO_LADO), 0.02)
    color = color * (np.clip(sube, 1, 1.6) ** (0.8 * rostro.suave(2.4, 1.6, sube)))[..., None].astype(np.float32)
    color = color * EMPOLVA
    s = np.array(sitios, float)
    e = np.array([a.vertices[:] for a in cuerpo.data.edges])
    n = np.maximum(np.bincount(e.ravel(), minlength=len(s)), 1)
    cuello = np.array([rostro.suave(medidas.barbilla + 0.004, medidas.barbilla - 0.012, w.co.z) for w in cuerpo.data.vertices])
    for j in (0, 2):
        k = s[:, j].copy()
        for _ in range(40):
            suma = np.bincount(e[:, 0], k[e[:, 1]], len(s)) + np.bincount(e[:, 1], k[e[:, 0]], len(s))
            k = 0.4 * k + 0.6 * suma / n
        s[:, j] = s[:, j] * (1 - cuello) + k * cuello
    return color, datos, vale, [tuple(q) for q in s]


def humana():
    for objeto in list(bpy.data.objects):
        bpy.data.objects.remove(objeto, do_unlink=True)
    cuerpo = base.crear_humana(base.PIEL, base.CEJAS)
    base.fijar_forma(cuerpo)
    rig = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    base.arreglar_materiales()
    return cuerpo, rig


def castaña(img):
    """El iris, castaño cálido: con el de serie, el reflejo del cielo lo dejaba gris."""
    img, luz = img.copy(), img.mean(-1)
    iris = (rostro.suave(0.30, 0.18, luz) * rostro.suave(0.004, 0.012, luz))[..., None]
    return (img * (1 - iris) + img * np.array((1.45, 0.98, 0.72)) * iris).astype(np.float32)


def poner_cara(cuerpo, rig, suyo):
    """La cara, medida y pintada de frente. Devuelve el centro de la cabeza."""
    for nombre, valor in SUYO.items():
        setattr(principe, nombre, valor)
    base.quitar("eyebrow")  # Vienen en la piel del retrato.
    ojos, textura = rostro.ojos, rostro.textura_ojo
    rostro.textura_ojo = lambda *a, **k: castaña(textura(*a, **k))
    rostro.ojos = lambda *a, **k: ojos(*a, **{**k, "tinte": TINTE_OJO, "castaño": "hondo"})
    centro = principe.poner_cara(cuerpo, rig, suyo)
    rostro.ojos, rostro.textura_ojo = ojos, textura
    for _ in range(2):
        rostro.cerrar_boca(cuerpo, rostro.Medidas(cuerpo))
    return centro


def vestida():
    """Con su vestido puesto, aún con la cara de serie."""
    cuerpo, rig = humana()
    ajuar.medidas()
    ropa.vestir(cuerpo, rig)
    vestuario.recortar_cuerpo(cuerpo, rig, 0.78)
    return cuerpo, rig


def rematar(cuerpo, rig):
    """La cara, el pelo y la piel."""
    rig.data.pose_position = "REST"  # La cara se mide y se pinta de frente.
    bpy.context.view_layer.update()
    suyo = retrato.Retrato("yun")
    antes = vestuario.arbol(cuerpo)
    poner_cara(cuerpo, rig, suyo)
    for w in cuerpo.data.vertices:  # Dentro del cuello de la túnica, el suyo sigue como cuando se vistió: ensanchado con la cara, la atravesaba.
        k = rostro.suave(1.480, 1.452, w.co.z)
        if k > 0 and abs(w.co.x) < 0.16:
            w.co = w.co.lerp(antes.find_nearest(w.co)[0], float(k))
    cuerpo.data.update()
    ajuar.despegar_cuello(cuerpo)
    medidas = rostro.Medidas(cuerpo)
    alas.pegar_orejas(cuerpo, medidas.ojo)
    casco = alas.peinar(cuerpo, rig, base.NACIMIENTO)
    rostro.hornear(cuerpo, medidas, TONO, casco[0], (vestuario.CRANEO, peinado.MONO), np.array(alas.NEGRO) * 0.8, piel(suyo), fuerza_relieve=0.75,
                   hebras=0.006, sombra=0.85, fotos=lambda: (suyo.media * EMPOLVA, (de_lado(suyo, cuerpo, medidas),)))
    base.quitar("teeth")  # La boca está cerrada: los dientes los pone el juego.
    rig.data.pose_position = "POSE"
    bpy.context.view_layer.update()
    for o in bpy.data.objects:  # Al unirlas, las piezas sin color propio quedarían en negro.
        if o.type == "MESH" and "mechon" not in o.data.color_attributes and o != cuerpo:
            capa = o.data.color_attributes.new("mechon", "FLOAT_COLOR", "POINT")
            capa.data.foreach_set("color", np.ones(len(o.data.vertices) * 4, np.float32))
    for q in bpy.data.materials:  # El juego reconoce su cara por este nombre.
        q.name = q.name.replace("protagonista.", "yun.")
    base.juntar("vestuario", ("tunica", "falda", "gasa", "medallon", "forro", "cuello", "pintada", "faja", "joya", "zapato", "pelo", "horquilla"))
    acciones = animacion.animar(rig)
    panos.asentar_vestida(rig)
    m = rostro.Medidas(cuerpo)  # Para src/boca.ts.
    print(f"BOCA y {m.boca:.4f}, z {-m.fondo(0, m.boca):.4f}, comisura {m.semiboca:.4f}, nariz {m.nariz:.4f}, barbilla {m.barbilla:.4f}")
    for o in bpy.data.objects:
        if o.type == "MESH":
            print("MALLA", o.name, sum(len(p.vertices) - 2 for p in o.data.polygons), [q.name for q in o.data.materials])
    return acciones


def main():
    args = base.argumentos()
    cuerpo, rig = vestida()
    acciones = rematar(cuerpo, rig)
    altura = max(w.co.z for w in cuerpo.data.vertices)
    if args.capturas:
        base.estudio()
        base.capturar(args.capturas, "yun", altura, args.solo_cara, rig, acciones)
    if args.blend:
        bpy.ops.file.pack_all()
        bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(args.blend))
    if args.glb:
        base.exportar(args.glb, 4096, comprimir=True)


if __name__ == "__main__":
    main()
