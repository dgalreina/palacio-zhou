"""Las tablillas escritas y la cestería del despacho de Shen, de dos imágenes de OpenAI (guias/encargos/despacho).

  blender -b --python blender/texturas/despacho.py -- referencias/originales/despacho
"""
import os
import runpy
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
t = runpy.run_path(os.path.join(AQUI, "cuarto.py"), run_name="taller")

donde = sys.argv[sys.argv.index("--") + 1]
dibujo = lambda n: t["leer"](os.path.join(donde, "tela-" + n + ".png"))
cesta = t["casar"](t["casar"](dibujo("cesta"), 1, 0.5, 0.92), 0, 0.5, 0.92)
for nombre, a, fuerza in (("tablillas", t["escalar"](dibujo("tablillas"), 1024, 1024) ** 1.7, 2.0), ("cesta", t["escalar"](cesta, 512, 512) ** 1.35, 6.0)):
    t["guardar"](f"despacho-{nombre}-color.webp", a)
    t["guardar"](f"despacho-{nombre}-normal.webp", t["relieve"](a, fuerza), 88, True)


def canto_de_rollo(n=256):
    """El extremo de un atado visto de frente: las tablillas de canto, en espiral."""
    import math
    import numpy as np

    azar = np.random.default_rng(5)
    a = np.zeros((n, n, 3), np.float32) + np.array([0.10, 0.055, 0.025], np.float32)
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32)
    q, g, paso = 0.02, 0.0, 0.085
    while q < 0.95:
        cx, cy = n / 2 * (1 + q * math.cos(g)), n / 2 * (1 + q * math.sin(g))
        # Cada tablilla: un rectángulo fino, a lo largo de la espiral.
        u = (xx - cx) * -math.sin(g) + (yy - cy) * math.cos(g)
        v = (xx - cx) * math.cos(g) + (yy - cy) * math.sin(g)
        dentro = (np.abs(u) < n * paso * 0.23) & (np.abs(v) < n * paso * 0.155)
        a[dentro] = np.array([0.72, 0.54, 0.29], np.float32) * azar.uniform(0.72, 1.12)
        g += paso * 0.98 / q
        q += paso * paso * 0.74 / (q * 6.283)
    return a * (0.93 + azar.random((n, n, 1)).astype(np.float32) * 0.14)


rollo = canto_de_rollo()
t["guardar"]("despacho-canto-color.webp", rollo)
t["guardar"]("despacho-canto-normal.webp", t["relieve"](rollo, 3.0), 88, True)
