"""Bigote fino y perilla corta de joven: la sombra se pinta en la piel y encima va pelo de verdad."""

import bpy
import numpy as np
from mathutils import Vector, kdtree

import vestuario as v

COLOR = (0.092, 0.060, 0.050)  # El castaño oscuro de las cejas.
GROSOR = 0.00024


def _suave(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def _guia(medidas):
    """Línea del bigote por un lado: alto sobre la boca según se aleja del centro, y su grosor."""
    W = medidas.semiboca
    xs = np.array([0.0028, 0.007, 0.55 * W, 0.80 * W, 0.96 * W, W + 0.0022])
    zs = np.array([0.0118, 0.0119, 0.0102, 0.0075, 0.0044, 0.0008])
    gordo = np.array([0.0014, 0.0025, 0.0026, 0.0021, 0.0014, 0.0007])
    return xs, zs, gordo


def densidad(X, Z, medidas):
    """Cuánto pelo nace en cada punto de la cara vista de frente: (bigote, perilla)."""
    A, D = np.abs(X), Z - medidas.boca
    xs, zs, gordo = _guia(medidas)
    # Distancia a la línea del bigote, tramo a tramo.
    mejor = np.zeros(np.broadcast(A, D).shape, np.float32)
    t = np.linspace(0, len(xs) - 1, 60)
    i = np.arange(len(xs))
    for x, z, g in zip(np.interp(t, i, xs), np.interp(t, i, zs), np.interp(t, i, gordo)):
        mejor = np.maximum(mejor, _suave(1.45 * g, 0.10 * g, np.hypot(A - x, D - z)))
    alto = Z - medidas.barbilla
    menton = _suave(0.0125, 0.0005, A + 0.10 * np.clip(alto, 0, 1)) * _suave(0.0175, 0.0030, alto + 0.25 * A)
    return mejor, menton


def crecer(cuerpo, rig, medidas):
    """Pelo a pelo: cada uno es una aguja plana que nace en la piel y sigue su caída."""
    azar = np.random.default_rng(21)
    vertices, caras, uvs, colores, normales = [], [], [], [], []
    raices = []

    def pelo(raiz, fuera, rumbo, largo, despega, curva):
        rumbo = (rumbo - fuera * rumbo.dot(fuera)).normalized()
        lado = rumbo.cross(fuera).normalized()
        n0, tono = len(vertices), float(np.exp(azar.normal(0, 0.38)))
        # Cada pelo coge la luz a su manera: si no, el conjunto sale liso.
        mira = (fuera + lado * azar.normal(0, 0.55) - rumbo * azar.uniform(0, 0.4)).normalized()
        for t in (0.0, 0.4, 0.75):
            p = raiz + rumbo * largo * t + fuera * (largo * despega * t - 0.0002) + lado * curva * t * t
            ancho = GROSOR * (1 - 0.6 * t) / 2
            vertices.extend((p - lado * ancho, p + lado * ancho))
        vertices.append(raiz + rumbo * largo + fuera * largo * despega * 0.9 + lado * curva)
        caras.extend(((n0, n0 + 1, n0 + 3, n0 + 2), (n0 + 2, n0 + 3, n0 + 5, n0 + 4), (n0 + 4, n0 + 5, n0 + 6)))
        uvs.extend((((0.5, 0.5),) * 4, ((0.5, 0.5),) * 4, ((0.5, 0.5),) * 3))
        for claro in (0.45, 0.45, 0.8, 0.8, 1.15, 1.15, 1.4):  # La raíz, en sombra.
            colores.append((min(tono * claro, 2.2) / 2.2,) * 3 + (1,))
        normales.extend([mira] * 7)
        raices.extend([raiz] * 7)

    def sembrar(cuantos, x0, x1, z0, z1, cual, hacer):
        puestos = intentos = 0
        while puestos < cuantos and intentos < cuantos * 80:
            intentos += 1
            x, z = azar.uniform(x0, x1), azar.uniform(z0, z1)
            if azar.random() > float(densidad(np.float32(x), np.float32(z), medidas)[cual]):
                continue
            p, n = medidas.piel.ray_cast(Vector((x, -0.6, z)), Vector((0, 1, 0)), 1)[:2]
            if p is None:
                continue
            hacer(p, n if n.y < 0 else -n, x, z)
            puestos += 1

    xs, zs, _ = _guia(medidas)

    def de_bigote(p, n, x, z):
        s, a = (1 if x > 0 else -1), abs(x)
        pende = (np.interp(a + 0.002, xs, zs) - np.interp(a - 0.002, xs, zs)) / 0.004
        q = float(_suave(0.004, medidas.semiboca, a))
        rumbo = Vector((s, 0, float(pende) - 0.70 * (1 - q) - 0.12)) + Vector((azar.normal(0, 0.14), 0, azar.normal(0, 0.14)))
        pelo(p, n, rumbo, azar.uniform(0.0026, 0.0046), azar.uniform(0.08, 0.22), azar.normal(0, 0.0004))

    def de_perilla(p, n, x, z):
        alto = z - medidas.barbilla
        # Corto arriba y a los lados, y más largo en el centro de abajo.
        largo = azar.uniform(0.006, 0.014) * (1 - 0.60 * min(abs(x) / 0.009, 1)) * (1 - 0.65 * float(_suave(0.002, 0.013, alto)))
        rumbo = Vector((-40 * x + azar.normal(0, 0.12), -0.15, -1))
        n = Vector((n.x, n.y - 0.5, 0)).normalized()  # Cuelga en vez de pegarse por debajo.
        pelo(p, n, rumbo, largo, azar.uniform(0.02, 0.16), azar.normal(0, 0.0010))

    borde, boca, menton = medidas.semiboca + 0.009, medidas.boca, medidas.barbilla
    sembrar(720, -borde, borde, boca - 0.010, boca + 0.015, 0, de_bigote)
    sembrar(430, -0.012, 0.012, menton + 0.0008, menton + 0.015, 1, de_perilla)

    # Cada pelo se mueve con la piel de la que nace.
    arbol = kdtree.KDTree(len(cuerpo.data.vertices))
    for w in cuerpo.data.vertices:
        arbol.insert(w.co, w.index)
    arbol.balance()
    nombres = {g.index: g.name for g in cuerpo.vertex_groups if g.name.startswith(v.H)}
    pesos = []
    for r in raices:
        w = cuerpo.data.vertices[arbol.find(r)[1]]
        pesos.append({nombres[g.group][len(v.H):]: g.weight for g in w.groups if g.group in nombres and g.weight > 0.01})
    mat = v.material("barba", None, 0.6)
    nodos, enlaces = mat.node_tree.nodes, mat.node_tree.links
    tono = nodos.new("ShaderNodeVertexColor")
    tono.layer_name = "mechon"
    mezcla = nodos.new("ShaderNodeMix")
    mezcla.data_type, mezcla.blend_type = "RGBA", "MULTIPLY"
    mezcla.inputs[0].default_value = 1
    mezcla.inputs[6].default_value = (*(2.2 * c for c in COLOR), 1)  # El tono se guarda entre 0 y 1.
    enlaces.new(tono.outputs["Color"], mezcla.inputs[7])
    enlaces.new(mezcla.outputs[2], nodos["Principled BSDF"].inputs["Base Color"])
    objeto = v.crear("pelo-barba", rig, vertices, caras, uvs, [mat], [0] * len(caras), pesos)
    capa = objeto.data.color_attributes.new("mechon", "FLOAT_COLOR", "POINT")
    capa.data.foreach_set("color", np.array(colores, np.float32).ravel())
    objeto.data.normals_split_custom_set_from_vertices(normales)
    print(f"BARBA {len(vertices) // 7} pelos")
