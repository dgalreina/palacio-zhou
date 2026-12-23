"""Postura y animaciones de la protagonista: Reposo, Andar y Correr."""
import math

import bpy
from mathutils import Quaternion, Vector

H = "mixamorig:"
FPS = 30
X, Y, Z = Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))


def girar(rig, hueso, *giros):
    """Gira un hueso según ejes del cuerpo; cada giro es (eje, grados)."""
    total = Quaternion()
    for eje, grados in giros:
        total = Quaternion(eje, math.radians(grados)) @ total
    reposo = rig.data.bones[H + hueso].matrix_local.to_quaternion()
    return reposo.inverted() @ total @ reposo


MANOS_JUNTAS = {"Left": ((0.078, -0.255, 1.105), -Z), "Right": ((-0.078, -0.277, 1.105), -Z)}


def recoger_manos(rig, manos=MANOS_JUNTAS, cierre=1.0):
    """Coloca los brazos y devuelve sus giros. Por mano: posición, hacia dónde cae el meñique
    y, si se quiere fijar, hacia dónde apuntan los dedos.

    Por defecto, juntas delante de la faja, la derecha delante de la izquierda.
    """
    ayudas = []
    for s, lado in ((1, "Left"), (-1, "Right")):
        meta = bpy.data.objects.new("meta", None)
        meta.location = manos[lado][0]
        codo = bpy.data.objects.new("codo", None)
        codo.location = (0.75 * s, 0.35, 0.95)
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
            q_mano = (q_mano @ Y).rotation_difference(manos[lado][2]) @ q_mano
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


def paso(rig, zancada, rodilla, bote, inclinacion, giro):
    """Ciclo de dos pasos. Delante es -Y: un giro positivo en X echa la pierna atrás."""

    def pose_en(a):
        sen, cos = math.sin(a), math.cos(a)
        g = {
            "Hips": girar(rig, "Hips", (X, inclinacion * 0.4), (Z, giro * sen), (Y, 1.5 * cos)),
            "Spine": girar(rig, "Spine", (X, inclinacion * 0.3), (Z, -giro * 0.7 * sen)),
            "Spine1": girar(rig, "Spine1", (X, inclinacion * 0.3), (Z, -giro * 0.7 * sen), (Y, -1.2 * cos)),
            "Spine2": girar(rig, "Spine2", (X, 0.8 * math.cos(2 * a))),
            "Neck": girar(rig, "Neck", (X, -inclinacion * 0.4)),
            "Head": girar(rig, "Head", (X, -inclinacion * 0.5 - 0.6 * math.cos(2 * a)), (Z, giro * 0.4 * sen)),
        }
        for s, lado in ((1, "Left"), (-1, "Right")):
            fase = s * sen
            adelanta = max(0.0, s * cos)
            g[f"{lado}UpLeg"] = girar(rig, f"{lado}UpLeg", (X, -zancada * fase - rodilla * 0.35 * adelanta))
            g[f"{lado}Leg"] = girar(rig, f"{lado}Leg", (X, 5 + rodilla * adelanta))
            g[f"{lado}Foot"] = girar(rig, f"{lado}Foot", (X, 8 * -fase))
        return g, Vector((0.010 * cos, 0, -bote + bote * math.cos(2 * a + math.pi)))

    return pose_en


def quieta(rig):
    def pose_en(a):
        r = math.sin(a)
        return {
            "Hips": girar(rig, "Hips", (Y, 0.5 * math.sin(a + 0.6))),
            "Spine": Quaternion(),
            "Spine1": girar(rig, "Spine1", (X, -0.7 * r)),
            "Spine2": girar(rig, "Spine2", (X, -0.7 * r)),
            "Neck": girar(rig, "Neck", (X, 0.8 * r)),
            "Head": girar(rig, "Head", (X, 1.5 + 0.6 * r), (Z, 1.6 * math.sin(a + 1))),
            **{f"{l}{n}": Quaternion() for l in ("Left", "Right") for n in ("UpLeg", "Leg", "Foot")},
        }, Vector((0.004 * math.sin(a + 0.6), 0, 0))

    return pose_en


def animar(rig):
    bpy.context.scene.render.fps = FPS
    postura = recoger_manos(rig)
    acciones = [
        accion(rig, "Andar", 1.07, paso(rig, 17, 26, 0.010, 2, 4), postura),
        accion(rig, "Correr", 0.73, paso(rig, 27, 48, 0.020, 11, 6), postura),
        accion(rig, "Reposo", 5.0, quieta(rig), postura),
    ]
    return {a.name: a for a in acciones}
