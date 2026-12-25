"""Postura y animaciones de la protagonista: Reposo, Andar y Correr."""
import math

import bpy
from mathutils import Quaternion, Vector

H = "mixamorig:"
FPS = 30
JUNTA = 4.0  # Grados que se cierra cada pierna: de serie están abiertas.
X, Y, Z = Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))


def girar(rig, hueso, *giros):
    """Gira un hueso según ejes del cuerpo; cada giro es (eje, grados)."""
    total = Quaternion()
    for eje, grados in giros:
        total = Quaternion(eje, math.radians(grados)) @ total
    reposo = rig.data.bones[H + hueso].matrix_local.to_quaternion()
    return reposo.inverted() @ total @ reposo


# Porte de corte: los codos blandos y los antebrazos adelantados, que las mangas cuelguen de ellos; las palmas hacia dentro y los dedos relajados.
MANOS_SUELTAS = {
    s: ((k * 0.275, -0.250, 0.975), Vector((k * 0.35, 0.35, -1)).normalized(), 0.18)
    for s, k in (("Left", 1), ("Right", -1))
}


def recoger_manos(rig, manos=MANOS_SUELTAS, cierre=1.0, junta=0.0, relajada=False, codos=(0.75, 0.35, 0.95)):
    """Coloca los brazos y devuelve sus giros. Por mano: posición, hacia dónde cae el meñique
    y, si se quiere fijar, hacia dónde apuntan los dedos, o cuánto se dejan caer (0 siguen al antebrazo).

    Por defecto, sueltas a los lados.
    """
    ayudas = []
    for s, lado in ((1, "Left"), (-1, "Right")):
        meta = bpy.data.objects.new("meta", None)
        meta.location = manos[lado][0]
        codo = bpy.data.objects.new("codo", None)
        codo.location = (codos[0] * s, *codos[1:])  # Hacia dónde abren.
        for o in (meta, codo):
            bpy.context.scene.collection.objects.link(o)
            ayudas.append(o)
        ik = rig.pose.bones[f"{H}{lado}ForeArm"].constraints.new("IK")
        ik.target, ik.pole_target, ik.chain_count = meta, codo, 2
        # El ángulo del polo depende de cómo esté orientado el hueso: se busca.
        mejor = None
        for grados in range(-180, 180, 10):
            ik.pole_angle = math.radians(grados)
            bpy.context.view_layer.update()
            p = rig.pose.bones[f"{H}{lado}ForeArm"].head
            coste = (p - Vector((0.27 * s, 0.0, 1.10))).length
            if mejor is None or coste < mejor[0]:
                mejor = (coste, grados)
        ik.pole_angle = math.radians(mejor[1])
    bpy.context.view_layer.update()

    postura = {}
    for s, lado in ((1, "Left"), (-1, "Right")):
        brazo, ante, mano = (rig.pose.bones[f"{H}{lado}{n}"] for n in ("Arm", "ForeArm", "Hand"))
        m_brazo, m_ante = brazo.matrix.copy(), ante.matrix.copy()
        hombro = rig.pose.bones[f"{H}{lado}Shoulder"]
        # Torsión del antebrazo: el meñique (y la caída de la manga) hacia abajo.
        eje = (m_ante.to_quaternion() @ Y).normalized()
        d = rig.data.bones
        menique = (d[f"{H}{lado}HandPinky1"].head_local - d[f"{H}{lado}HandIndex1"].head_local).normalized()
        actual = m_ante.to_quaternion() @ d[f"{H}{lado}ForeArm"].matrix_local.to_quaternion().inverted() @ menique
        plano = lambda v: (v - eje * v.dot(eje)).normalized()
        a, b = plano(actual), plano(manos[lado][1])
        angulo = math.atan2(a.cross(b).dot(eje), a.dot(b))
        # Parte de la torsión la hace el brazo y el resto la mano.
        q_ante = Quaternion(eje, angulo) @ m_ante.to_quaternion()
        rel = lambda hijo, q_hijo, padre, q_padre: (
            (padre.bone.matrix_local.to_quaternion().inverted() @ hijo.bone.matrix_local.to_quaternion()).inverted()
            @ q_padre.inverted() @ q_hijo)
        q_brazo = m_brazo.to_quaternion()
        postura[f"{lado}Arm"] = rel(brazo, q_brazo, hombro, hombro.matrix.to_quaternion())
        postura[f"{lado}ForeArm"] = rel(ante, q_ante, brazo, q_brazo)
        # La mano sigue al antebrazo, algo caída, con los dedos hacia el centro.
        dedos = (q_ante @ Y)
        meta_mano = Vector((-0.93 * s, -0.10, -0.30)).normalized()
        q_mano = dedos.rotation_difference(meta_mano).slerp(Quaternion(), 0.9) @ q_ante
        base = ante.bone.matrix_local.to_quaternion().inverted() @ mano.bone.matrix_local.to_quaternion()
        q_mano = q_mano @ base
        if len(manos[lado]) > 2:
            rumbo = manos[lado][2]
            if isinstance(rumbo, float):
                rumbo = (dedos * (1 - rumbo) - Z * rumbo).normalized()
            q_mano = (q_mano @ Y).rotation_difference(rumbo) @ q_mano
        postura[f"{lado}Hand"] = rel(mano, q_mano, ante, q_ante)
    for lado in ("Left", "Right"):
        hueso = rig.pose.bones[f"{H}{lado}ForeArm"]
        hueso.constraints.remove(hueso.constraints[0])
    for o in ayudas:
        bpy.data.objects.remove(o, do_unlink=True)
    # Dedos ligeramente cerrados.
    for s, lado in ((1, "Left"), (-1, "Right")):
        for dedo, grados in (("Index", 14), ("Middle", 18), ("Ring", 21), ("Pinky", 24)):
            for k in (1, 2, 3):
                nombre = f"{lado}Hand{dedo}{k}"
                if H + nombre in rig.pose.bones:
                    b = rig.data.bones
                    palma = (b[f"{H}{lado}HandPinky1"].head_local - b[f"{H}{lado}HandIndex1"].head_local).normalized()
                    postura[nombre] = girar(rig, nombre, (palma * s, -grados * cierre))
        if relajada:  # Cada falange, un poco más cerrada hacia el meñique, siempre del lado de la palma.
            b = rig.data.bones
            sitio = lambda d: b[f"{H}{lado}Hand{d}"].head_local
            for dedo, grados in (("Index", (6, 10, 6)), ("Middle", (10, 13, 8)), ("Ring", (14, 15, 9)), ("Pinky", (17, 17, 10))):
                eje = (sitio("Pinky1") - sitio("Index1")).normalized()
                largo = (sitio(f"{dedo}3") - sitio(f"{dedo}1")).normalized()
                hacia_palma = eje.cross(largo).dot(sitio("Thumb3") - sitio("Index1"))
                for k, g in zip((1, 2, 3), grados):
                    postura[f"{lado}Hand{dedo}{k}"] = girar(rig, f"{lado}Hand{dedo}{k}", (eje, math.copysign(g, hacia_palma)))
        if junta:  # Los dedos, en paralelo al corazón, y el pulgar recogido.
            b = rig.data.bones
            sentido = lambda d: (b[f"{H}{lado}Hand{d}3"].head_local - b[f"{H}{lado}Hand{d}1"].head_local).normalized()
            for dedo, parte in (("Index", junta), ("Ring", junta), ("Pinky", junta), ("Thumb", junta * (0.75 if relajada else 0.55))):
                nombre = f"{lado}Hand{dedo}1"
                reposo = b[H + nombre].matrix_local.to_quaternion()
                gira = Quaternion().slerp(sentido(dedo).rotation_difference(sentido("Middle")), parte)
                postura[nombre] = reposo.inverted() @ gira @ reposo @ postura.get(nombre, Quaternion())
    return postura


def accion(rig, nombre, segundos, pose_en, postura):
    act = bpy.data.actions.new(nombre)
    act.use_fake_user = True
    rig.animation_data_create().action = act
    fotogramas = round(segundos * FPS)
    for f in range(0, fotogramas + 1, 2 if segundos < 2 else 6):
        giros, cadera = pose_en(2 * math.pi * f / fotogramas)
        for hueso, q in {**postura, **giros}.items():
            pb = rig.pose.bones[H + hueso]
            pb.rotation_mode = "QUATERNION"
            pb.rotation_quaternion = q
            pb.keyframe_insert("rotation_quaternion", frame=f)
        pb = rig.pose.bones[H + "Hips"]
        pb.location = pb.bone.matrix_local.to_quaternion().inverted() @ cadera
        pb.keyframe_insert("location", frame=f)
    return act


def paso(rig, zancada, rodilla, bote, inclinacion, giro, postura, braceo, codo, cadera):
    """Ciclo de dos pasos. Delante es -Y: un giro positivo en X echa la pierna atrás.

    `braceo` es lo que se balancea cada brazo, al revés que su pierna, `codo` lo que se dobla al ir
    delante y `cadera` lo que cae la cadera del lado de la pierna que va por el aire. Cada parte
    llega un poco después que aquella de la que cuelga: a la vez, parecería una máquina."""

    def mece(hueso, *giros):
        return girar(rig, hueso, *giros) @ postura.get(hueso, Quaternion())

    def pose_en(a):
        sen, cos = math.sin(a), math.cos(a)
        tarde = lambda cuanto: math.sin(a - cuanto)
        g = {
            "Hips": girar(rig, "Hips", (X, inclinacion * 0.4), (Z, giro * sen), (Y, cadera * math.cos(a - 0.15))),
            "Spine": girar(rig, "Spine", (X, inclinacion * 0.3), (Z, -giro * 0.6 * tarde(0.1)), (Y, -cadera * 0.6 * math.cos(a - 0.25))),
            "Spine1": girar(rig, "Spine1", (X, inclinacion * 0.3 - 1), (Z, -giro * 0.7 * tarde(0.25)), (Y, -cadera * 0.7 * math.cos(a - 0.4))),
            "Spine2": girar(rig, "Spine2", (X, 0.9 * math.cos(2 * a - 0.5)), (Z, -giro * 0.4 * tarde(0.4))),
            "Neck": girar(rig, "Neck", (X, -inclinacion * 0.4 + 1), (Z, giro * 0.3 * tarde(0.5)), (Y, cadera * 0.25 * math.cos(a - 0.5))),
            "Head": girar(rig, "Head", (X, -inclinacion * 0.5 + 1 - 0.8 * math.cos(2 * a - 0.7)), (Z, giro * 0.45 * tarde(0.6)), (Y, 1.2 + cadera * 0.2 * math.cos(a - 0.7))),
        }
        for s, lado in ((1, "Left"), (-1, "Right")):
            fase = s * sen
            suyo = 1.0 if s > 0 else 0.82  # Nadie balancea igual los dos brazos.
            g[f"{lado}Shoulder"] = mece(f"{lado}Shoulder", (Z, -giro * 0.35 * tarde(0.3)), (Y, s * 0.8 * math.cos(2 * a - 0.6)))
            g[f"{lado}Arm"] = mece(f"{lado}Arm", (X, braceo * suyo * s * tarde(0.35) - 1), (Y, s * (4 + 1.5 * math.cos(2 * a - 0.4))))
            g[f"{lado}ForeArm"] = mece(f"{lado}ForeArm", (X, -codo * suyo * (0.5 - 0.5 * s * tarde(0.75))))
            g[f"{lado}Hand"] = mece(f"{lado}Hand", (X, 0.45 * braceo * s * tarde(1.25)))
            adelanta = max(0.0, s * cos)
            g[f"{lado}UpLeg"] = girar(rig, f"{lado}UpLeg", (Y, s * JUNTA - cadera * math.cos(a - 0.15)), (X, -zancada * fase - rodilla * 0.35 * adelanta))
            g[f"{lado}Leg"] = girar(rig, f"{lado}Leg", (X, 5 + rodilla * adelanta))
            g[f"{lado}Foot"] = girar(rig, f"{lado}Foot", (Y, -s * JUNTA), (X, 8 * -fase))
        return g, Vector((0.016 * cos, 0, -bote + bote * math.cos(2 * a + math.pi)))

    return pose_en


def quieta(rig, junta=0.0):
    def pose_en(a):
        r = math.sin(a)
        return {
            "Hips": girar(rig, "Hips", (Y, 0.5 * math.sin(a + 0.6))),
            "Spine": Quaternion(),
            "Spine1": girar(rig, "Spine1", (X, -0.7 * r)),
            "Spine2": girar(rig, "Spine2", (X, -0.7 * r)),
            "Neck": girar(rig, "Neck", (X, 0.8 * r)),
            "Head": girar(rig, "Head", (X, 1.5 + 0.6 * r), (Z, 1.6 * math.sin(a + 1))),
            **{f"{l}Leg": Quaternion() for l in ("Left", "Right")},
            **{f"{l}{n}": girar(rig, f"{l}{n}", (Y, (s if n == "UpLeg" else -s) * junta))
               for l, s in (("Left", 1), ("Right", -1)) for n in ("UpLeg", "Foot")},
        }, Vector((0.004 * math.sin(a + 0.6), 0, 0))

    return pose_en


def en_descanso(rig, postura):
    """De pie y a gusto: el peso en la pierna derecha, la otra suelta, los hombros caídos y la mirada viva."""

    def pose_en(a):
        # Varios ritmos a la vez, para que no se note que se repite: dos respiraciones y media vuelta de peso.
        aire, peso, mira = math.sin(3 * a), math.sin(a + 0.4), math.sin(a - 0.8) + 0.4 * math.sin(2 * a + 1.1)
        cae = 5.0 + 0.8 * peso  # Lo que cae la cadera del lado de la pierna suelta.
        mece = lambda hueso, *giros: girar(rig, hueso, *giros) @ postura.get(hueso, Quaternion())
        return {
            "Hips": girar(rig, "Hips", (Y, cae), (Z, -4)),
            "Spine": girar(rig, "Spine", (Y, -0.75 * cae), (X, -1.0), (Z, 1.5)),
            "Spine1": girar(rig, "Spine1", (Y, -0.65 * cae), (X, -0.6 - 0.7 * aire), (Z, 2)),
            "Spine2": girar(rig, "Spine2", (Y, -0.2 * cae), (X, 0.6 - 0.8 * aire), (Z, 0.5 * peso)),
            "Neck": girar(rig, "Neck", (X, 1.5 + 0.7 * aire), (Y, 1.8), (Z, 2.0 + 1.2 * mira)),
            "Head": girar(rig, "Head", (X, 1.6 + 0.5 * math.sin(2 * a)), (Y, 3.2 + 0.5 * peso), (Z, 4.0 + 2.6 * mira)),
            "LeftShoulder": mece("LeftShoulder", (Y, 3.0 - 0.8 * aire)),
            "RightShoulder": mece("RightShoulder", (Y, -2.0 + 0.8 * aire)),
            "LeftArm": mece("LeftArm", (X, 3 + 0.8 * peso), (Y, 4)),
            "RightArm": mece("RightArm", (X, -3 + 0.8 * peso), (Y, -4)),
            "LeftForeArm": mece("LeftForeArm", (X, 7 + 0.8 * aire)),
            "RightForeArm": mece("RightForeArm", (X, -7 + 1.6 * math.sin(a - 0.3)), (Z, 9)),
            "LeftHand": mece("LeftHand", (X, 2 + 1.0 * aire)),
            "RightHand": mece("RightHand", (X, 4 + 1.8 * math.sin(a - 1.0)), (Z, 4)),
            # La derecha, recta bajo el cuerpo; la izquierda, algo adelantada y con la rodilla floja.
            "RightUpLeg": girar(rig, "RightUpLeg", (Y, -JUNTA - cae + 1.4)),
            "RightLeg": Quaternion(),
            "RightFoot": girar(rig, "RightFoot", (Y, JUNTA - 1.4)),
            "LeftUpLeg": girar(rig, "LeftUpLeg", (Y, JUNTA - cae + 0.5), (X, -13), (Z, 7)),
            "LeftLeg": girar(rig, "LeftLeg", (X, 19)),
            "LeftFoot": girar(rig, "LeftFoot", (Y, -JUNTA), (X, -6)),
        }, Vector((-0.020 - 0.004 * peso, 0, -0.003))

    return pose_en


def animar(rig):
    bpy.context.scene.render.fps = FPS
    postura = recoger_manos(rig, junta=0.7, relajada=True)
    acciones = [
        accion(rig, "Andar", 1.07, paso(rig, 17, 26, 0.010, 1.5, 5, postura, 9, 8, 2.6), postura),
        accion(rig, "Correr", 0.73, paso(rig, 27, 48, 0.020, 10, 6, postura, 15, 16, 2.6), postura),
        accion(rig, "Reposo", 12.0, en_descanso(rig, postura), postura),
        # Derecha y simétrica: con ella se cose la ropa, y el juego la mira una vez para saber cómo cuelga.
        accion(rig, "Vestirse", 0.2, quieta(rig, JUNTA), postura),
    ]
    return {a.name: a for a in acciones}
