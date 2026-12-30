"""Escribe blender/retratos/QUIEN.json y QUIEN.webp a partir de los puntos del retrato de frente y de la cabeza sin amoldar:
  python herramientas/cara.py QUIEN retrato.png serie.png [--ojos 0.0630] [--sonrisa 0.45] [--mirar]

Antes: python herramientas/puntos.py retrato.png serie.png   (deja un .npy junto a cada una; serie.png es la de medir.py).
Si QUIEN.json ya existía, conserva lo puesto a mano (`lado`, `perfil`, `fondo`). Con --mirar no escribe: compara con lo que hay."""
import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image

ANCHO, LADO, BAJA = 0.30, 900, 0.030  # Las de medir.py.
CONTORNO = [10, 338, 297, 332, 284, 251, 389, 356, 454, 323, 361, 288, 397, 365, 379, 378, 400, 377, 152, 148, 176, 149, 150, 136, 172, 58, 132, 93, 234, 127, 162, 21, 54, 103, 67, 109]
p = argparse.ArgumentParser()
p.add_argument("quien")
p.add_argument("retrato", type=Path)
p.add_argument("serie", type=Path)
p.add_argument("--ojos", type=float, default=0.0622, help="metros entre los centros de los dos ojos: Shen y Dan 0.0622, Douzi 0.0630, Shitou y Yun 0.0605")
p.add_argument("--sonrisa", type=float, default=0.45, help="cuánto de lo torcido de la boca del retrato se conserva; lo demás sale simétrico")
p.add_argument("--mirar", action="store_true")
a = p.parse_args()

pares = json.loads(Path(__file__).with_name("pares.json").read_text())  # Cada punto con el suyo del otro lado de la cara.
foto, serie = (np.load(f.with_suffix(".npy"))[:468, :2] for f in (a.retrato, a.serie))
malla = np.stack([(serie[:, 0] - LADO / 2) / LADO * ANCHO, -(serie[:, 1] - LADO / 2) / LADO * ANCHO - BAJA], 1)
izq, der = (foto[33] + foto[133]) / 2, (foto[362] + foto[263]) / 2
largo = np.hypot(*(der - izq))
u = (der - izq) / largo  # Endereza el retrato si salió algo inclinado.
w, centro, escala = np.array([-u[1], u[0]]), (izq + der) / 2, a.ojos / largo
suya = np.stack([(foto - centro) @ u * escala, -(foto - centro) @ w * escala], 1)
simetrica = (suya + suya[pares] * [-1, 1]) / 2
boca = np.exp(-((suya[:, 0] / 0.034) ** 2) - (((suya[:, 1] + 0.063) / 0.016) ** 2))[:, None]
meta = simetrica + (suya - simetrica) * a.sonrisa * boca
datos = {"malla": malla.round(5).tolist(), "meta": meta.round(5).tolist(), "foto": foto.round(2).tolist(), "contorno": CONTORNO}

carpeta = Path(__file__).parents[1] / "blender" / "retratos"
json_, webp = carpeta / f"{a.quien}.json", carpeta / f"{a.quien}.webp"
antes = json.loads(json_.read_text()) if json_.exists() else {}
if a.mirar:
    for k in ("malla", "meta", "foto"):
        d = np.linalg.norm(np.array(antes[k]) - datos[k], axis=1) * (1 if k == "foto" else 1000)
        print(k, f"media {d.mean():.2f}, peor {d.max():.2f}", "px" if k == "foto" else "mm")
else:
    json_.write_text(json.dumps({**antes, **datos}))
    Image.open(a.retrato).convert("RGB").save(webp, quality=92)
    print("escrito", json_, "y", webp, "" if "lado" in datos | antes else "— FALTA `lado`: ver guias/PERSONAJES.md")
for n, i in {"ojos": [33, 133, 362, 263], "comisuras y labio": [61, 291, 13], "nariz": [1, 129], "barbilla": [152], "mejilla": [234]}.items():
    print(f"{n}: serie {(malla[i] * 1000).round(1).tolist()} -> retrato {(meta[i] * 1000).round(1).tolist()} mm")
