"""La cara de alguien medida con tres retratos (frente, perfil mirando a la izquierda y tres cuartos): escribe blender/retratos/QUIEN.json y sus .webp.
  python herramientas/tres_vistas.py ficha.json

Es lo que se hizo con Yun (ejemplos/), en un solo guion. Antes, `puntos.py` sobre las tres fotos y sobre el render de frente de la cabeza sin amoldar
(`--medir`, en blender/miying.py). La ficha lleva las rutas y lo que se pone a mano mirando las fotos: ver ejemplos/miying.json.
La altura cero es el centro del iris, no el de las comisuras: con el párpado a medio bajar no coinciden."""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.optimize import least_squares

RAIZ = Path(__file__).parents[1]
CONTORNO = [10, 338, 297, 332, 284, 251, 389, 356, 454, 323, 361, 288, 397, 365, 379, 378, 400, 377, 152, 148, 176, 149, 150, 136, 172, 58, 132, 93, 234, 127, 162, 21, 54, 103, 67, 109]
F = json.loads(Path(sys.argv[1]).read_text(encoding="utf8"))
D, fotos = F["ojos"], {k: Path(F[k]) for k in ("frente", "perfil", "tres", "serie")}
par = np.array(json.loads(Path(__file__).with_name("pares.json").read_text()))
en = {k: np.load(p.with_suffix(".npy")) for k, p in fotos.items()}
f, m, l, t = (en[k][:468, :2] for k in ("frente", "serie", "perfil", "tres"))
malla = np.stack([(m[:, 0] - 450) / 900 * 0.30, -(m[:, 1] - 450) / 900 * 0.30 - 0.030], 1)

# De frente: a lo ancho y a lo alto, casi simétrica.
izq, der = (f[33] + f[133]) / 2, (f[362] + f[263]) / 2
e = der - izq
d = np.hypot(*e)
u = e / d
w, c, k = np.array([-u[1], u[0]]), (izq + der) / 2, D / d
c = c + w * ((en["frente"][[468, 473], :2].mean(0) - c) @ w)
suya = np.stack([(f - c) @ u * k, -(f - c) @ w * k], 1)
simetrica = (suya + suya[par] * [-1, 1]) / 2
meta = simetrica + (suya - simetrica) * 0.30
print("metros por píxel, de frente", round(k, 7), "centro", c.round(1))

# La hondura de cada punto, la misma a los dos lados, y el giro de cada foto.
X, Z = meta.T
cerca = X > -0.003


def escala(p, q):
    a, b = np.linalg.lstsq(np.column_stack([p[q, 1], np.ones(q.sum())]), Z[q], rcond=None)[0]
    r = a * p[:, 1] + b - Z
    q = q & (np.abs(r) < 2 * r[q].std())
    a, b = np.linalg.lstsq(np.column_stack([p[q, 1], np.ones(q.sum())]), Z[q], rcond=None)[0]
    print("alto: metros por píxel", round(-a, 7), "se aparta", (1000 * r[q].std()).round(1), "mm")
    return -a, b


(kt, bt), (kl, bl) = escala(t, np.ones(468, bool)), escala(l, cerca)
unico, inv = np.unique(np.minimum(np.arange(468), par), return_inverse=True)
xt, xl = t[:, 0] * kt, l[:, 0] * kl
Y0 = np.bincount(inv, np.where(cerca, (l[:, 0] - l[cerca, 0].mean()) * kl, 0)) / np.maximum(np.bincount(inv, cerca), 1)
ojo = np.array([33, 133, 362, 263])


def falta(v):
    Y, (th, ph, ct, cl, st, sl, pt, pl) = v[: len(unico)][inv], v[len(unico):]
    a = st * (X * np.cos(th) + Y * np.sin(th)) + ct + pt * Z - xt
    b = sl * (X * np.cos(ph) + Y * np.sin(ph)) + cl + pl * Z - xl
    return np.r_[a * np.where(X < -0.02, 0.35, 1.0) * 1000, b[cerca] * 1000, Y[ojo].mean() * 1000, (st - 1) * 300, (sl - 1) * 300, pt * 20, pl * 20]


r = least_squares(falta, np.r_[Y0, np.radians(F.get("giro", 40)), np.radians(88), xt.mean(), xl[cerca].mean(), 1, 1, 0, 0], loss="soft_l1", f_scale=1.5)
Y, g = r.x[: len(unico)][inv], r.x[len(unico):]
q = falta(r.x)
print("giros", np.degrees(g[:2]).round(1), "escalas", g[4:6].round(3), "inclinación", g[6:].round(3), "error mm", np.sqrt((q[:468] ** 2).mean()).round(2), np.sqrt((q[468:468 + cerca.sum()] ** 2).mean()).round(2))
ancho = kl / (g[5] * np.sin(g[1]))
cero = g[3] / kl
print("perfil: los ojos, en x =", cero.round(1), "y =", round(bl / kl, 1))

# El contorno del perfil, para adelantar lo que falte en cada altura.
foto = np.asarray(Image.open(fotos["perfil"]).convert("RGB")).astype(float)
y0, y1, x0 = F["contorno"]
contorno = []
for y in range(y0, y1, 4):
    x = np.where(np.abs(foto[y] - foto[y, 5:x0 - 8].mean(0)).sum(-1) > 45)[0]
    contorno.append((bl - kl * y, (x[x > x0][0] - cero) * ancho))

destino = RAIZ / "blender" / "retratos"
antes = json.loads((destino / f"{F['quien']}.json").read_text()) if (destino / f"{F['quien']}.json").exists() else {}
de_serie = lambda x, y: [round((500 - x) * 3e-4 + 0.075, 5), round((500 - y) * 3e-4 - 0.02, 5)]
datos = {
    "malla": malla.round(5).tolist(), "meta": meta.round(5).tolist(), "foto": f.round(2).tolist(), "contorno": CONTORNO,
    "lado": {"malla": [de_serie(*a) for a, _ in F["pares"]], "foto": [b for _, b in F["pares"]], "vale": F["vale"]},
    "perfil": antes.get("perfil", [[0.1, 0], [-0.2, 0]]),
    "fondo": [[i, round(float(Y[i]), 5), *l[i].round(1).tolist()] for i in range(468) if X[i] > -0.003],
    "de_lado": [round(kl, 7), [round(float(cero), 1), round(float(bl), 4)]], "papada": [de_serie(*F["papada"][0]), F["papada"][1]],
    "giro_lado": round(float(np.degrees(g[1])), 2), "tres": [round(float(np.degrees(g[0])), 2), round(kt, 7), round(float(g[2] / kt), 1), round(float(bt), 4)], "silueta": np.round(contorno, 5).tolist(),
    "frente": [round(float(k), 7), c.round(1).tolist()],
}
(destino / f"{F['quien']}.json").write_text(json.dumps(datos, separators=(",", ":")))
for de, a in (("frente", ""), ("perfil", "-lado")):
    Image.open(fotos[de]).convert("RGB").save(destino / f"{F['quien']}{a}.webp", quality=95)
for n, i in dict(nariz=1, entrecejo=168, nasion=6, ceja=334, ojo_dentro=362, ojo_fuera=263, pomulo=330, mejilla=280, sien=251, comisura=291, menton=152, mandibula=397).items():
    print(f"{n}: x {X[i] * 1000:.1f}, z {Z[i] * 1000:.1f}, fondo {Y[i] * 1000:.1f}; de serie x {malla[i][0] * 1000:.1f}, z {malla[i][1] * 1000:.1f}")
