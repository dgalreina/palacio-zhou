"""Bigote fino y perilla corta de joven: la sombra se pinta en la piel y encima van mechones finos.

Pelo a pelo no sirve: cada uno mide menos que un píxel y el conjunto sale en grano."""

import bpy
import numpy as np
from mathutils import Vector, kdtree

import vestuario as v

MECHONES = 8  # Dibujos distintos, uno al lado del otro en la textura.
TRAMOS = 5


def _suave(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


class Joven:
    """La de Dan. Para otra barba, se hereda y se cambian las medidas."""

    grueso = 1.0  # Lo ancho de cada mechón de la perilla.

    color = (0.052, 0.031, 0.022)  # El castaño de la melena, a la sombra.
    cana = 0.0  # Qué parte de los mechones sale gris.
    cuantos = (300, 170)  # Mechones del bigote y de la perilla.
    largo_bigote = (0.0046, 0.0068)
    largo_perilla = (0.010, 0.017)
    ancho_perilla = 0.009
    junta = 0.80  # Cuánto se cierra en punta.
    hondo = 1.0  # Cuánto se puede alejar de la boca hacia el cuello, en metros.
    rugosidad = 0.62
    tramos = TRAMOS  # En cuántos trozos se dobla cada pelo.
    pelos, gordo = 13, 1.0  # Cuántos pelos lleva dibujados cada mechón y lo gordos que son.
    mira_fuera = False  # Cada pelo, de cara hacia donde mira su piel: de perfil, los de canto hacían bloques negros.
    riza = 0.0  # Lo que cada pelo de la perilla va a su aire: se tuerce hacia un lado y se curva.

    @staticmethod
    def guia(W):
        """Línea del bigote por un lado: distancia al centro, alto sobre la boca y grosor. `W`, media boca."""
        xs = np.array([0.0028, 0.007, 0.55 * W, 0.80 * W, 0.96 * W, W + 0.0022])
        zs = np.array([0.0118, 0.0119, 0.0102, 0.0075, 0.0044, 0.0008])
        gordo = np.array([0.0014, 0.0025, 0.0026, 0.0021, 0.0014, 0.0007])
        return xs, zs, gordo

    @staticmethod
    def menton(A, alto, labio):
        """Densidad de la perilla: distancia al centro y altura sobre la barbilla. `labio`, a qué altura está la boca."""
        return _suave(0.0105, 0.0005, A + 0.10 * np.clip(alto, 0, 1)) * _suave(0.0175, 0.0030, alto + 0.25 * A)

    @staticmethod
    def acorta(x, alto):
        """Lo que encoge un pelo de la perilla lejos de la punta."""
        return (1 - 0.60 * min(abs(x) / 0.009, 1)) * (1 - 0.45 * float(_suave(0.002, 0.014, alto)))


def densidad(X, Z, medidas, corte=Joven):
    """Cuánto pelo nace en cada punto de la cara vista de frente: (bigote, perilla)."""
    A, D = np.abs(X), Z - medidas.boca
    xs, zs, gordo = corte.guia(medidas.semiboca)
    # Distancia a la línea del bigote, tramo a tramo.
    mejor = np.zeros(np.broadcast(A, D).shape, np.float32)
    t = np.linspace(0, len(xs) - 1, 60)
    i = np.arange(len(xs))
    for x, z, g in zip(np.interp(t, i, xs), np.interp(t, i, zs), np.interp(t, i, gordo)):
        mejor = np.maximum(mejor, _suave(1.45 * g, 0.10 * g, np.hypot(A - x, D - z)))
    alto = Z - medidas.barbilla
    return mejor, corte.menton(A, alto, medidas.boca - medidas.barbilla)


def _textura(azar, color, pelos=13, gordo=1.0):
    """Mechones de una docena de pelos, de la raíz (arriba) a la punta, que se van juntando y acaban en aguja."""
    lado, alto = 128, 512
    alfa, tono = np.zeros((alto, lado * MECHONES), np.float32), np.ones((alto, lado * MECHONES), np.float32)
    t = 1 - np.linspace(0, 1, alto)[:, None]  # 0 en la raíz: la fila 0 de Blender es la de abajo.
    x = np.arange(lado)[None, :] / lado
    for m in range(MECHONES):
        zona = np.s_[:, m * lado:(m + 1) * lado]
        for _ in range(pelos):
            nace, acaba = azar.uniform(0.14, 0.86), azar.uniform(0.62, 1.0)
            sale = azar.uniform(0, 0.14)
            eje = 0.5 + (nace - 0.5) * (1 - 0.72 * t**1.3) + azar.normal(0, 0.035) * np.sin(3 * t + azar.uniform(0, 6))
            ancho = 0.034 * gordo * azar.uniform(0.75, 1.2) * np.clip((acaba - t) / (0.65 * acaba), 0, 1) ** 0.7
            pelo = _suave(1.0, 0.25, np.abs(x - eje) / np.maximum(ancho, 1e-4)) * _suave(sale, sale + 0.12, t) * (t < acaba)
            encima = pelo > alfa[zona]
            tono[zona] = np.where(encima, azar.uniform(0.75, 1.25), tono[zona])
            alfa[zona] = np.maximum(alfa[zona], pelo)
    return np.array(color, np.float32) * tono[..., None], alfa


def crecer(cuerpo, rig, medidas, corte=Joven):
    """Mechones peinados: cada uno nace en la piel y se tumba sobre ella."""
    azar = np.random.default_rng(21)
    vertices, caras, uvs, colores, normales = [], [], [], [], []
    raices = []

    def mechon(puntos, lados, mira, ancho):
        n0, cual, tono = len(vertices), int(azar.integers(MECHONES)), azar.uniform(0.7, 1.0)
        if corte.cana and azar.random() < corte.cana:
            tono *= 4.5
        for k, (p, lado) in enumerate(zip(puntos, lados)):
            vertices.extend((p - lado * ancho / 2, p + lado * ancho / 2))
            colores.extend([(tono,) * 3 + (1,)] * 2)
            normales.extend([mira] * 2)
            raices.extend([puntos[0]] * 2)
            if k:
                a, (alto, bajo) = n0 + 2 * k, (1 - (k - 1) / corte.tramos, 1 - k / corte.tramos)
                izq, der = (cual + 0.02) / MECHONES, (cual + 0.98) / MECHONES
                caras.append((a - 2, a - 1, a + 1, a))
                uvs.append(((izq, alto), (der, alto), (der, bajo), (izq, bajo)))

    def en_piel(x, z):
        p, n = medidas.piel.ray_cast(Vector((x, -0.6, z)), Vector((0, 1, 0)), 1)[:2]
        return (None, None) if p is None else (p, n if n.y < 0 else -n)

    def sembrar(cuantos, x0, x1, z0, z1, cual, hacer):
        puestos = intentos = 0
        while puestos < cuantos and intentos < cuantos * 80:
            intentos += 1
            x, z = azar.uniform(x0, x1), azar.uniform(z0, z1)
            if azar.random() > float(densidad(np.float32(x), np.float32(z), medidas, corte)[cual]):
                continue
            p, n = en_piel(x, z)
            if p is not None and p.y < medidas.fondo(0, medidas.barbilla + 0.008) + corte.hondo:
                hacer(p, n, x, z)
                puestos += 1

    xs, zs, _ = corte.guia(medidas.semiboca)

    def de_bigote(p, n, x, z):
        """Sale hacia fuera y hacia abajo, y sigue la línea del bigote sin despegarse de la piel."""
        s, a = (1 if x > 0 else -1), abs(x)
        largo, suelto, alza = azar.uniform(*corte.largo_bigote), azar.normal(0, 0.10), azar.uniform(0.0002, 0.0007)
        puntos, lados = [], []
        for k in range(corte.tramos + 1):
            q, base = en_piel(s * a, z)
            if q is None:
                return
            puntos.append(q + base * (alza * min(1, 2 * k / corte.tramos)))
            pende = (np.interp(a + 0.002, xs, zs) - np.interp(a - 0.002, xs, zs)) / 0.004
            if corte is not Joven and a > xs[-1] - 0.003:  # En el extremo cae a plomo, sin abrirse.
                pende = -2.5
            centro = 1 - float(_suave(0.003, 0.8 * medidas.semiboca, a))
            rumbo = Vector((1, 0, float(pende) - 0.55 * centro - 0.10 + suelto)).normalized()
            lados.append(Vector((s * rumbo.x, 0, rumbo.z)).cross(base).normalized())
            a, z = a + rumbo.x * largo / corte.tramos, z + rumbo.z * largo / corte.tramos
        mechon(puntos, lados, (n + Vector((0, 0, 0.25))).normalized(), azar.uniform(0.0009, 0.0014))

    def de_perilla(p, n, x, z):
        """Cuelga y se junta en punta."""
        alto = z - medidas.barbilla
        largo = azar.uniform(*corte.largo_perilla) * corte.acorta(x, alto)
        fuera = Vector((n.x, n.y - 0.4, 0)).normalized()
        vuelo, onda = azar.uniform(0.02, 0.16), azar.normal(0, 0.0007)
        # Unos de frente y otros algo de canto: si no, de perfil no tendría cuerpo.
        gira = np.clip(azar.normal(0, 0.6), -1.2, 1.2)
        lado = Vector((-np.cos(gira), np.sin(gira), 0))
        if corte.mira_fuera:
            gira += np.arctan2(n.x, -n.y)
            lado = Vector((-np.cos(gira), -np.sin(gira), 0))
        tuerce, curva = (corte.riza * (azar.normal(0, 0.45) + 25 * x), corte.riza * azar.normal(0, 0.75)) if corte.riza else (0, 0)
        puntos = []
        for k in range(corte.tramos + 1):
            t = k / corte.tramos
            q = p + Vector((largo * (tuerce * t + curva * t * t), 0, 0)) + Vector((-corte.junta * x * t**1.2 + onda * t * t, 0, -largo * t)) + fuera * (0.0003 + largo * vuelo * t * (1.3 - t))
            # Mientras haya piel delante, por encima de ella.
            piel, base = en_piel(q.x, q.z)
            if piel is not None and piel.y < q.y + 0.0003 and piel.z > medidas.barbilla - 0.004:
                q.y = piel.y - 0.0004
            puntos.append(q)
        mechon(puntos, [lado] * len(puntos), (fuera + Vector((0.35 * np.sign(x) * min(abs(x) / 0.008, 1), 0, 0.1))).normalized(), azar.uniform(0.0012, 0.0019) * corte.grueso)

    borde, boca, menton = medidas.semiboca + 0.009, medidas.boca, medidas.barbilla
    sembrar(corte.cuantos[0], -borde, borde, boca - 0.010, boca + 0.015, 0, de_bigote)
    sembrar(corte.cuantos[1], -corte.ancho_perilla - 0.0005, corte.ancho_perilla + 0.0005, menton + 0.0008, menton + (0.015 if corte is Joven else boca - menton - 0.0055), 1, de_perilla)

    # Cada mechón se mueve con la piel de la que nace.
    arbol = kdtree.KDTree(len(cuerpo.data.vertices))
    for w in cuerpo.data.vertices:
        arbol.insert(w.co, w.index)
    arbol.balance()
    nombres = {g.index: g.name for g in cuerpo.vertex_groups if g.name.startswith(v.H)}
    pesos = []
    for r in raices:
        w = cuerpo.data.vertices[arbol.find(r)[1]]
        pesos.append({nombres[g.group][len(v.H):]: g.weight for g in w.groups if g.group in nombres and g.weight > 0.01})
    mat = v.material("barba", v.imagen("barba", *_textura(azar, corte.color, corte.pelos, corte.gordo)), corte.rugosidad, alfa=True)
    objeto = v.crear("pelo-barba", rig, vertices, caras, uvs, [mat], [0] * len(caras), pesos)
    capa = objeto.data.color_attributes.new("mechon", "FLOAT_COLOR", "POINT")
    capa.data.foreach_set("color", np.array(colores, np.float32).ravel())
    objeto.data.normals_split_custom_set_from_vertices(normales)
    print(f"BARBA {len(vertices) // (2 * corte.tramos + 2)} mechones")
