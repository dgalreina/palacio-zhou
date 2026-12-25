"""Herramientas para trabajar con telas ya puestas en una postura."""

import bpy
from mathutils import Matrix



def huesos(rig):
    """Matriz de cada hueso, de la postura de modelado a la actual."""
    return {b.name: b.matrix @ b.bone.matrix_local.inverted() for b in rig.pose.bones}


def matrices(objeto, rig):
    """Matriz que la piel virtual aplica a cada vértice."""
    por_hueso = huesos(rig)
    nombres = [g.name for g in objeto.vertex_groups]
    salida = []
    for w in objeto.data.vertices:
        m, total = Matrix(((0,) * 4,) * 4), 0
        for g in w.groups:
            if nombres[g.group] in por_hueso and g.weight > 0:
                m += por_hueso[nombres[g.group]] * g.weight
                total += g.weight
        salida.append(m * (1 / total) if total > 1e-6 else Matrix.Identity(4))
    return salida


def copia_en_postura(objeto, nombre):
    """Malla suelta con la forma que tiene el objeto en la postura actual."""
    dep = bpy.context.evaluated_depsgraph_get()
    malla = bpy.data.meshes.new_from_object(objeto.evaluated_get(dep), depsgraph=dep)
    nuevo = bpy.data.objects.new(nombre, malla)
    bpy.context.scene.collection.objects.link(nuevo)
    return nuevo


def orientar(objeto, rig):
    """Normales de la tela tal como cuelga en la postura, no con el brazo estirado.

    La tela se guarda deshaciendo la postura punto a punto; calculadas ahí, al volver a
    doblar el brazo quedarían del revés y el juego la iluminaría por detrás."""
    puesta = copia_en_postura(objeto, "orientada")
    giros = matrices(objeto, rig)
    normales = [(m.to_3x3().inverted_safe() @ w.normal).normalized() for m, w in zip(giros, puesta.data.vertices)]
    bpy.data.objects.remove(puesta, do_unlink=True)
    objeto.data.normals_split_custom_set_from_vertices(normales)


def obstaculo(objeto, grosor=0.004):
    objeto.modifiers.new("choca", "COLLISION")
    objeto.collision.thickness_outer = grosor
    objeto.collision.thickness_inner = 0.02
    objeto.collision.cloth_friction = 12


# --- Orilla del manto ---------------------------------------------------------


# --- Arrugas pintadas -----------------------------------------------------------


