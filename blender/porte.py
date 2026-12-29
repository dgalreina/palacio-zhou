"""El porte de Yun: las manos recogidas ante el vientre, una sobre otra, como en su dibujo (referencias/yun-dibujo.png), quieta y andando;
al correr, los codos doblados, el puño flojo y cada brazo al revés que su pierna. Recogidas, los brazos van con el pecho: si cada uno se meciera por su cuenta, las manos se separarían."""
import math

from mathutils import Quaternion, Vector

import animacion
from animacion import H, JUNTA, X, Y, Z, accion, girar, paso, quieta, recoger_manos

# Por mano: la muñeca, hacia dónde cae el meñique y hacia dónde van los dedos. La derecha, por encima.
RECOGIDAS = {
    "Left": ((0.100, -0.205, 0.985), Vector((0.10, -0.10, -1)), Vector((-0.66, -0.10, -0.72)).normalized()),
    "Right": ((-0.096, -0.236, 0.990), Vector((-0.10, -0.10, -1)), Vector((0.66, -0.12, -0.72)).normalized()),
}
ZANCADA, BOTE = 21, 0.012
CODOS = (0.80, 0.30, 0.95)
SUELTAS = {
    lado: ((s * 0.225, -0.170, 1.005), Vector((-s * 0.12, 0.15, -1)).normalized(), 0.04)
    for lado, s in (("Left", 1), ("Right", -1))
}


# Lo que se dobla cada falange en un puño flojo, en grados.
PUNO = {"Index": (34, 48, 26), "Middle": (42, 54, 30), "Ring": (48, 57, 32), "Pinky": (50, 57, 32)}


def cerrar(rig, postura):
    """El puño, flojo: con las manos abiertas y por delante, al correr parecía que llevaba una bandeja."""
    hecha = dict(postura)
    for lado in ("Left", "Right"):
        sitio = lambda d: rig.data.bones[f"{H}{lado}Hand{d}"].head_local
        eje = (sitio("Pinky1") - sitio("Index1")).normalized()
        for dedo, grados in PUNO.items():
            largo = (sitio(f"{dedo}3") - sitio(f"{dedo}1")).normalized()
            hacia_palma = eje.cross(largo).dot(sitio("Thumb3") - sitio("Index1"))
            for k, g in zip((1, 2, 3), grados):
                hueso = f"{lado}Hand{dedo}{k}"
                dobla = girar(rig, hueso, (eje, math.copysign(g, hacia_palma)))
                hecha[hueso] = dobla @ postura.get(hueso, Quaternion()) if k == 1 else dobla
    return hecha


def recogidas(rig):
    return recoger_manos(rig, RECOGIDAS, junta=0.75, relajada=True, codos=CODOS)


def descanso(rig, postura):
    """De pie, el peso en la pierna derecha y la mirada viva; las manos, quietas en su sitio."""
    de_serie = animacion.en_descanso(rig, postura)

    def pose_en(a):
        giros, cadera = de_serie(a)
        return {**{h: q for h, q in giros.items() if not h.endswith(("Shoulder", "Arm", "Hand"))}}, cadera

    return pose_en


def andar(rig, postura):
    """Paso corto de corte: el talle acompaña y las manos van con él."""
    # El giro, negativo: la cadera va con su pierna y los hombros al revés.
    de_serie = paso(rig, ZANCADA, 30, 0, 1.5, -3.0, postura, 0, 0, 2.2)

    def pose_en(a):
        giros, cadera = de_serie(a)
        giros = {h: q for h, q in giros.items() if not h.endswith(("Shoulder", "Arm", "Hand"))}
        # Los dos antebrazos a la vez, apenas, con el bote de cada paso.
        for lado in ("Left", "Right"):
            giros[f"{lado}Shoulder"] = girar(rig, f"{lado}Shoulder", (X, 0.8 * math.cos(2 * a - 0.8))) @ postura.get(f"{lado}Shoulder", Quaternion())
        # El cuerpo, sobre el pie que apoya, y más alto cuando pasa por encima de él.
        return giros, Vector((-0.016 * math.cos(a), 0, -BOTE + BOTE * math.cos(2 * a)))

    return pose_en


def correr(rig, postura):
    """Los codos hacia atrás y cada mano hasta la cadera: con las dos siempre por delante, parecía que llevaba asas."""
    de_serie = paso(rig, 27, 48, 0.020, 10, -6, postura, 24, 8, 2.6)

    def pose_en(a):
        giros, cadera = de_serie(a)
        for s, lado in ((1, "Left"), (-1, "Right")):
            giros[f"{lado}Arm"] = girar(rig, f"{lado}Arm", (X, 8), (Y, 2 * s)) @ giros[f"{lado}Arm"]
            apoya = max(0.0, -s * math.cos(a))  # La rodilla cede al pisar: recta, el pie se hundía en el suelo.
            giros[f"{lado}UpLeg"] = girar(rig, f"{lado}UpLeg", (X, -11 * apoya)) @ giros[f"{lado}UpLeg"]
            giros[f"{lado}Leg"] = girar(rig, f"{lado}Leg", (X, 22 * apoya)) @ giros[f"{lado}Leg"]
        return giros, Vector((-0.010 * math.cos(a), 0, cadera.z))

    return pose_en


def animar(rig):
    import bpy

    bpy.context.scene.render.fps = animacion.FPS
    juntas = recogidas(rig)
    al_coser = recoger_manos(rig, junta=0.7, relajada=True)
    sueltas = cerrar(rig, recoger_manos(rig, SUELTAS, junta=0.75, relajada=True, codos=CODOS))
    acciones = [
        accion(rig, "Andar", 0.93, andar(rig, juntas), juntas),
        accion(rig, "Correr", 0.73, correr(rig, sueltas), sueltas),
        accion(rig, "Reposo", 12.0, descanso(rig, juntas), juntas),
        # Derecha y simétrica: con ella se cose la ropa, y el juego la mira una vez para saber cómo cuelga.
        accion(rig, "Vestirse", 0.2, quieta(rig, JUNTA), al_coser),
    ]
    return {a.name: a for a in acciones}
