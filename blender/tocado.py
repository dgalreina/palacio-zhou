"""El peinado de Shen y su sombrero de funcionario: todo el pelo hacia un moño en lo alto, una pieza de laca negra encima,
el pasador que la sujeta y el cordón que baja por delante de las orejas y se ata bajo la barbilla."""
import math

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

import vestuario as v
from mechones import FONDO, LUZ, RAIZ, SUELTO, TIRAS, TOPE, material_melena, textura_mechones

EJE = Vector((0, 0.36, 0.93)).normalized()  # Hacia el moño.
COLOR = (0.165, 0.152, 0.140)  # El de las canas; el pelo negro es el mismo, oscurecido y entibiado mechón a mechón.
NEGRO = 0.115
TIBIO = (1.20, 1.00, 0.84)
LACA = (0.012, 0.010, 0.010)
# Nacimiento del pelo (ver vestuario.py): un pico suave en medio, entradas a los lados y patilla corta.
NACIMIENTO = [(0.0, 1.83), (0.14, 1.80), (0.32, 1.70), (0.52, 1.66), (0.78, 1.75), (1.00, 1.86), (1.18, 1.98), (1.32, 1.91),
              (1.46, 1.70), (1.62, 1.53), (1.85, 1.45), (2.2, 1.44), (2.8, 1.48), (math.pi, 1.49)]

# Contorno de la oreja, de perfil: milímetros por detrás y por encima del ojo.
OREJA = np.array([(70, -50), (74, -51), (81, -48), (87, -41), (94, -31), (99, -21), (100, -12), (98, -4), (94, 3), (89, 7), (85, 8.5), (79, 7.5),
                  (74, 3), (71, -3), (70, -10), (72, -21), (69, -33), (67, -43)]) / 1000


class Orejas:
    """Dónde están, y la cabeza sin ellas: el pelo va por detrás, no por encima."""

    def __init__(self, cuerpo, ojo):
        self.ojo = ojo
        bm = bmesh.new()
        bm.from_mesh(cuerpo.data)
        fuera = [w for w in bm.verts if self.en(w.co, 0.0025)]
        bmesh.ops.delete(bm, geom=fuera, context="VERTS")
        bordes = [a for a in bm.edges if a.is_boundary and all(self.en(w.co, 0.012) for w in a.verts)]
        bmesh.ops.triangulate(bm, faces=bmesh.ops.holes_fill(bm, edges=bordes)["faces"])
        self.craneo = BVHTree.FromBMesh(bm)
        bm.free()

    def en(self, p, margen=0.0):
        """Si cae dentro de su contorno, visto de perfil."""
        if abs(p.x) < 0.045:
            return False
        y, z = p.y - self.ojo.y, p.z - self.ojo.z
        dentro, cerca = False, 1.0
        for (y0, z0), (y1, z1) in zip(OREJA, np.roll(OREJA, -1, 0)):
            if (z0 > z) != (z1 > z) and y < (y1 - y0) * (z - z0) / (z1 - z0) + y0:
                dentro = not dentro
            t = min(max(((y - y0) * (y1 - y0) + (z - z0) * (z1 - z0)) / ((y1 - y0) ** 2 + (z1 - z0) ** 2), 0), 1)
            cerca = min(cerca, math.hypot(y - y0 - t * (y1 - y0), z - z0 - t * (z1 - z0)))
        return dentro or cerca < margen

    def es(self, p):
        """De 0 a 1, si ese punto de la piel es de la oreja y no del cráneo que tapa."""
        return v.suave(0.0006, 0.0020, self.craneo.find_nearest(p)[3]) if self.en(p, 0.003) else 0.0


def peinar(cuerpo, rig, centro, orejas):
    """El casco liso y el moño. Devuelve su base y las filas del casco, del nacimiento al moño."""
    base, casco = v.peinar(cuerpo, rig, centro, NACIMIENTO, EJE, repite=5, rugosidad=0.6, borde=0.16, volumen_maximo=0.0045,
                           color=(0.015, 0.0115, 0.009), retira=0.13, craneo=orejas.craneo, oreja=orejas.en)
    bpy.data.objects["pelo-casco"].active_material.node_tree.nodes["Principled BSDF"].inputs["Specular IOR Level"].default_value = 0.1
    bpy.data.objects.remove(bpy.data.objects["horquilla"], do_unlink=True)
    for w in bpy.data.objects["pelo-mono"].data.vertices:  # Bajo y prieto: apenas asoma bajo el sombrero.
        d = w.co - base
        sube = EJE * d.dot(EJE)
        w.co = base + (d - sube) * 0.92 + sube * 0.50 - EJE * 0.005
    return base, casco


def cabellera(rig, centro, casco, base):
    """Mechones tirantes sobre el casco, con canas en las sienes y pelitos que se escapan en el nacimiento."""
    azar = np.random.default_rng(6)
    mat = material_melena(*textura_mechones(azar, COLOR, 0.5))
    mat.node_tree.nodes["Principled BSDF"].inputs["Specular IOR Level"].default_value = 0.15
    ondas = [(k, azar.uniform(0, 6.3), azar.uniform(0.3, 1)) for k in (5, 9, 14, 23)]
    alto, vuelta = len(casco), len(casco[0])
    vertices, caras, uvs, colores = [], [], [], []

    def en_casco(i, j):
        i = min(max(i, 0), alto - 1.001)
        a, b = int(i), int(math.floor(j))
        fila = lambda k: casco[k][b % vuelta].lerp(casco[k][(b + 1) % vuelta], j - b)
        return fila(a).lerp(fila(a + 1), i - a)

    def cana(j):
        """Más en las sienes que en la frente o la nuca."""
        a = abs((j / vuelta * 2 * math.pi + math.pi) % (2 * math.pi) - math.pi)
        return 0.07 + 0.24 * v.suave(0.60, 1.0, a) * v.suave(1.75, 1.25, a)

    def hacia_atras(j):
        """Cuánto más adelante nace el pelo que donde llega: en la frente y las sienes sale peinado hacia atrás, no cuelga."""
        a = (j / vuelta * 2 * math.pi + math.pi) % (2 * math.pi) - math.pi
        return -math.copysign(1, a) * 6.0 * v.suave(0.0, 0.75, abs(a)) * v.suave(1.50, 1.05, abs(a))

    def mechon(j0, medio, tipo, alza, luz, nace=0.0, serpea=0.4, desvio=0.0, trozo=0.96, levanta=0.0, filas=0, corto=0.0):
        filas = filas or (9 if medio < 0.4 else 12)
        atras = hacia_atras(j0)
        tiras = (-1, 1) if medio < 0.11 else (-1, 0, 1)  # Los finos van planos: abultar no se les nota.
        fase, puntos = azar.uniform(0, 6.3), []
        nace += 0.55 * sum(p * (1 + math.sin(k * 2 * math.pi * j0 / vuelta + f)) for k, f, p in ondas)  # La orilla no es una línea.
        for i in range(filas):
            t = corto + (1 - corto) * i / (filas - 1)  # 0 en el moño, 1 en el nacimiento.
            fila = []
            for c in tiras:
                j = j0 + atras * t ** 2.5 + desvio * math.sin(math.pi * t) + serpea * math.sin(5 * t + fase) + medio * c * (0.5 + 0.5 * t)
                p = en_casco((alto - 1) * (1 - t) + nace * t, j)
                fuera = (p - centro).normalized()
                fila.append(p + fuera * (alza * (0.3 + 0.7 * v.suave(1, 0.9, t)) + 0.0007 * (c == 0) + levanta * v.suave(0.70, 1, t)))
            puntos.append(fila)
        dibujo = tipo
        orilla = 0.02 if trozo > 0.9 else azar.uniform(0.14, 0.86 - trozo)
        # Los cortos nacen de la piel: usan solo el centro del dibujo, sin la punta afilada.
        uv = lambda i, j: ((dibujo + orilla + trozo * j / (len(tiras) - 1)) / len(TIRAS), (0.35 + 0.30 * i / (filas - 1)) if corto else 0.994 - 0.988 * i / (filas - 1))
        vs, c, u, _ = v.rejilla(puntos, uv, False, lambda i, j: 0)
        n = len(vertices)
        vertices.extend(vs)
        caras.extend([tuple(n + k for k in cara) for cara in c])
        uvs.extend(u)
        for k in range(len(vs)):
            t = corto + (1 - corto) * (k // len(tiras)) / (filas - 1)
            q = luz * (0.80 + 0.35 * math.sin(math.pi * min(t * 1.15, 1))) / TOPE
            # Al salir de la piel el pelo es más fino y se ve más claro y castaño.
            nace_claro = v.suave(0.90, 1.0, t) if corto else 0
            colores.append(tuple(min(q * (1 + nace_claro * c) * (m if luz < 0.19 else 1), 1) for c, m in zip((1.2, 0.8, 0.6), TIBIO)) + (1,))

    elige = lambda grupo: int(grupo[azar.integers(len(grupo))])
    for k in range(150):  # Fondo tupido.
        mechon(vuelta * k / 150, azar.uniform(1.4, 2.2), elige(RAIZ if k % 2 else FONDO), 0.0010, NEGRO * azar.uniform(0.7, 0.95), azar.uniform(3.2, 5.5))
    for capa in range(4):
        for k in range(120):
            j0 = vuelta * (k + azar.random()) / 120
            gris = azar.random() < 0.20 * cana(j0)
            luz = (azar.uniform(0.20, 0.32) if gris else NEGRO * math.exp(azar.normal(0, 0.28)))
            mechon(j0, azar.uniform(0.55, 1.3), elige(LUZ), 0.0016 + 0.0008 * capa, luz, azar.uniform(2.2, 4.5 + 1.2 * capa), desvio=azar.normal(0, 1.0))
    for k in range(1100):  # Hebras finas, muchas de ellas canas.
        j0 = vuelta * azar.random()
        gris = azar.random() < 1.7 * cana(j0)
        mechon(j0, azar.uniform(0.030, 0.065), 5, 0.0048 + azar.uniform(0, 0.0010), azar.uniform(0.45, 1.35) if gris else NEGRO * azar.uniform(0.9, 1.6),
               azar.uniform(1.2, 5), azar.uniform(0.1, 0.3), azar.normal(0, 1.4), trozo=0.10)
    for k in range(6500):  # Los del nacimiento: finos, de dos o tres en dos o tres, cada vez más ralos hacia la frente.
        j0 = vuelta * azar.random()
        gris = azar.random() < 1.3 * cana(j0)
        mechon(j0, azar.uniform(0.022, 0.050), int(azar.choice((5, 6, 6, 7))), 0.0004 + azar.uniform(0, 0.0022), azar.uniform(0.30, 0.75) if gris else NEGRO * azar.uniform(0.7, 1.4),
               4.2 - 5.1 * azar.random() ** 0.9, azar.uniform(0.1, 0.3), azar.normal(0, 0.8), trozo=azar.uniform(0.08, 0.16), filas=4, corto=azar.uniform(0.50, 0.72))
    for k in range(110):  # Pelitos que no se dejan peinar.
        mechon(vuelta * azar.random(), azar.uniform(0.12, 0.35), elige(SUELTO), 0.0060, azar.uniform(0.10, 0.45), azar.uniform(0, 3), 1.0, azar.normal(0, 2.5),
               levanta=azar.uniform(0, 0.005), trozo=0.5)
    frente = Vector((1, 0, 0)).cross(EJE).normalized()
    mono = v.arbol(bpy.data.objects["pelo-mono"])
    for k in range(260):  # El moño: mechones retorcidos que dan la vuelta por debajo del sombrero.
        a0, b0, r1 = azar.uniform(0, 2 * math.pi), azar.uniform(-0.6, 2.4), 0.0145 + azar.uniform(0, 0.0012)
        largo, tuerce, ancho, tono = azar.uniform(1.2, 2.2), azar.uniform(0.2, 0.8), azar.uniform(0.0006, 0.0018), NEGRO * azar.uniform(0.6, 1.2)
        puntos, tipo, n = [], elige(LUZ), len(vertices)
        for i in range(9):
            t = i / 8
            a, b = a0 + largo * t, b0 + tuerce * t
            rumbo = frente * math.cos(a) + Vector((1, 0, 0)) * math.sin(a)
            fuera = rumbo * math.cos(b) + EJE * math.sin(b)
            cruz = (rumbo * -math.sin(b) + EJE * math.cos(b)).normalized()
            p = base + rumbo * 0.0195 + EJE * 0.0035 + fuera * (r1 + 0.010)
            q = mono.find_nearest(p)[0]
            fuera = (p - q).normalized()
            p = q + fuera * (0.0006 + 0.0012 * (k % 7) / 7)
            cruz = (cruz - fuera * cruz.dot(fuera)).normalized()
            puntos.append([p + cruz * ancho * c + fuera * (0.0005 if c == 0 else 0) for c in (-1, 0, 1)])
        vs, c, u, _ = v.rejilla(puntos, lambda i, j: ((tipo + 0.02 + 0.96 * j / 2) / len(TIRAS), 0.994 - 0.988 * i / 8), False, lambda i, j: 0)
        vertices.extend(vs)
        caras.extend([tuple(n + q for q in cara) for cara in c])
        uvs.extend(u)
        colores.extend([(min(tono / TOPE, 1),) * 3 + (1,)] * len(vs))
    objeto = v.crear("pelo-tiras", rig, vertices, caras, uvs, [mat], [0] * len(caras), [{"Head": 1}] * len(vertices))
    objeto.data.color_attributes.new("mechon", "FLOAT_COLOR", "POINT").data.foreach_set("color", np.array(colores, np.float32).ravel())
    malla = objeto.data
    for cara in malla.polygons:
        if cara.normal.dot(cara.center - centro) < 0:
            cara.flip()
    malla.update()
    normales = []
    for w in malla.vertices:
        fuera = (w.co - centro).normalized()
        n = w.normal if w.normal.dot(fuera) > 0 else -w.normal
        normales.append((fuera * 0.72 + n * 0.28).normalized())
    malla.normals_split_custom_set_from_vertices(normales)
    print(f"PELO {len(caras) * 2} triángulos")


def tubo(nombre, rig, guia, radio, mat, n=8, pasos=60, punta=False, plano=1.0, hacia=None):
    """Cordón por unos puntos. `plano` < 1 lo aplasta contra `hacia(p)`."""
    linea, _ = v.curva(guia, pasos)
    anillos = []
    for i, p in enumerate(linea):
        va = (linea[min(i + 1, pasos - 1)] - linea[max(i - 1, 0)]).normalized()
        fuera = hacia(p) if hacia else Vector((0, -1, 0.2))
        a = va.cross(fuera).normalized()
        b = a.cross(va).normalized()
        r = radio * (v.suave(1.02, 0.97, i / (pasos - 1)) if punta else 1)
        anillos.append([p + (a * math.cos(q) + b * math.sin(q) * plano) * max(r, 0.0002) for q in (2 * math.pi * k / n for k in range(n))])
    vs, c, uv, ind = v.rejilla(anillos, lambda i, j: (0, 0), True, lambda i, j: 0)
    return v.crear(nombre, rig, vs, c, uv, [mat], ind, [{"Head": 1}] * len(vs))


def sombrero(rig, base):
    """Caja pequeña de laca, más ancha por arriba y con el borde hundido en el centro, sobre un aro. Devuelve dónde se ata el cordón."""
    laca = v.material("laca", None, 0.40, LACA)
    arriba = (EJE * 0.45 + Vector((0, 0, 1)) * 0.55).normalized()
    lado = Vector((1, 0, 0))
    atras = arriba.cross(lado).normalized()  # Hacia la nuca.
    pie = base + EJE * 0.0105
    n = 64

    def anillo(h, ancho, fondo, comba):
        fila = []
        for k in range(n):
            a = 2 * math.pi * k / n
            c, s = math.cos(a), math.sin(a)
            r = (abs(c) ** 3.4 + abs(s) ** 3.4) ** (-1 / 3.4)  # Un cuadrado de esquinas redondas.
            x, y = c * r, s * r
            fila.append(pie + lado * ancho * x + atras * fondo * y + arriba * (h + comba * x * x))
        return fila

    # (altura, medio ancho, medio fondo, lo que suben los lados)
    perfil = [(-0.004, 0.0235, 0.0270, 0), (-0.004, 0.0262, 0.0297, 0), (0.0035, 0.0266, 0.0301, 0), (0.0050, 0.0258, 0.0292, 0), (0.0055, 0.0238, 0.0272, 0),
              (0.0130, 0.0243, 0.0276, 0.001), (0.0220, 0.0262, 0.0292, 0.004), (0.0290, 0.0288, 0.0312, 0.008), (0.0302, 0.0292, 0.0315, 0.009),
              (0.0308, 0.0286, 0.0309, 0.009), (0.0300, 0.0272, 0.0295, 0.009), (0.0265, 0.0262, 0.0285, 0.008), (0.0245, 0.0220, 0.0240, 0.007),
              (0.0240, 0.0110, 0.0120, 0.006), (0.0240, 0.0004, 0.0004, 0.006)]
    vs, c, uv, ind = v.rejilla([anillo(*p) for p in perfil], lambda i, j: (0, 0), True, lambda i, j: 0)
    v.crear("horquilla-sombrero", rig, vs, c, uv, [laca], ind, [{"Head": 1}] * len(vs))
    # El pasador lo cruza de lado a lado, algo por encima del aro.
    c = pie + arriba * 0.0095
    puntos = [(-0.066, 0.0003), (-0.0655, 0.0021), (-0.062, 0.0025), (0.0, 0.0024), (0.056, 0.0020), (0.0635, 0.0011), (0.0645, 0.0002)]
    anillos = [[c + lado * x + (arriba * math.cos(q) + atras * math.sin(q)) * r for q in (2 * math.pi * k / 14 for k in range(14))] for x, r in puntos]
    vs, caras, uv, ind = v.rejilla(anillos, lambda i, j: (0, 0), True, lambda i, j: 0)
    v.crear("horquilla-pasador", rig, vs, caras, uv, [laca], ind, [{"Head": 1}] * len(vs))
    return [pie + lado * 0.0262 * s + arriba * 0.0 for s in (-1, 1)]


def cordon(rig, piel, casco, centro, medidas, atados):
    """Del sombrero a la barbilla, por delante de las orejas, y un lazo de dos vueltas bajo la perilla."""
    seda = v.material("cordon", None, 0.85, (0.014, 0.012, 0.012))
    pelo = v.arbol(bpy.data.objects["pelo-casco"])
    ojo, menton = medidas.ojo.z, medidas.barbilla
    frente = medidas.fondo(0, medidas.nariz)
    nudo = Vector((0, medidas.fondo(0, menton + 0.004) + 0.017, menton - 0.0225))

    def pegado(p, desde, hueco):
        """Lo apoya en lo primero que encuentre, piel o pelo, mirando desde fuera."""
        d = (desde - p).normalized()
        q = [c for c in (a.ray_cast(p + d * 0.10, -d, 0.16)[0] for a in (piel, pelo)) if c]
        return max(q, key=lambda c: (c - p).dot(d)) + d * hueco if q else p

    for s, atado in zip((-1, 1), atados):
        guia = [atado]
        # (hacia delante desde el centro de la cabeza, altura)
        for y, z, hueco in ((0.006, ojo + 0.094, 0.0062), (0.000, ojo + 0.074, 0.0060), (-0.006, ojo + 0.050, 0.0058), (-0.0125, ojo + 0.026, 0.0054),
                            (-0.0195, ojo + 0.006, 0.0040), (-0.0235, ojo - 0.018, 0.0022), (-0.0265, ojo - 0.042, 0.0020), (-0.0330, ojo - 0.064, 0.0026)):
            p = Vector((0.045 * s, centro.y + y, z))
            guia.append(pegado(p, p + Vector((s, 0, 0.9 * v.suave(ojo + 0.03, ojo + 0.10, z))), hueco))
        # Bajo la mandíbula, por dentro de su filo y algo suelto: al hablar, la mandíbula baja.
        for t in (0.35, 0.70):
            p = guia[-1].lerp(nudo, t) if t == 0.35 else guia[-2].lerp(nudo, 0.78)
            guia.append(pegado(p + Vector((0, 0, 0.012)), p + Vector((0.35 * s, -0.1, -1)), 0.0060))
        guia.append(nudo)
        tubo(f"horquilla-cordon-{s}", rig, guia, 0.0022, seda, pasos=90, plano=0.28, hacia=lambda p: (p - Vector((0, centro.y, min(p.z, ojo + 0.03)))).normalized())
        # Vuelta del lazo y cabo suelto.
        fuera = Vector((s, -0.35, 0)).normalized()
        tubo(f"horquilla-lazada-{s}", rig, [nudo, nudo + fuera * 0.011 + Vector((0, 0, 0.001)), nudo + fuera * 0.023 + Vector((0, 0, -0.008)),
                                         nudo + fuera * 0.021 + Vector((0, 0, -0.018)), nudo + fuera * 0.010 + Vector((0, 0, -0.010)), nudo], 0.0027, seda, pasos=36, plano=0.22)
        largo = 0.050 if s > 0 else 0.043
        tubo(f"horquilla-cabo-{s}", rig, [nudo, nudo + Vector((0.004 * s, -0.004, -0.010)), nudo + Vector((0.007 * s, -0.003, -0.6 * largo)),
                                       nudo + Vector((0.010 * s, 0.002, -largo))], 0.0034, seda, pasos=26, punta=True, plano=0.18)
    bolas = [[nudo + Vector((0.0034 * math.sin(a) * math.cos(b), 0.0030 * math.sin(a) * math.sin(b) - 0.001, 0.0034 * math.cos(a))) for b in (2 * math.pi * k / 12 for k in range(12))]
             for a in (0.02 + (math.pi - 0.04) * i / 7 for i in range(8))]
    vs, c, uv, ind = v.rejilla(bolas, lambda i, j: (0, 0), True, lambda i, j: 0)
    v.crear("horquilla-nudo", rig, vs, c, uv, [seda], ind, [{"Head": 1}] * len(vs))
