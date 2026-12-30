"""Casa la foto de perfil con la cabeza de perfil: python herramientas/lado.py QUIEN perfil.png puntos.json

puntos.json se hace a mano, mirando las dos imágenes, las dos con la cara hacia la izquierda:
  {"pares": [[[x, y en QUIEN-serie-lado.png], [x, y en perfil.png]], …],   de diez a veinte: frente, rabillo del ojo, aleta de la nariz, comisura,
                                                                           barbilla, ángulo de la mandíbula, sien, lóbulo y borde de arriba de
                                                                           la oreja, mitad del cuello y nacimiento del cuello
   "vale": [[x, y en perfil.png], …]}                                      el contorno de la piel buena: sin ojo, labios, pelo, fondo ni ropa
Escribe `lado` en blender/retratos/QUIEN.json y la foto en QUIEN-lado.webp."""
import json
import sys
from pathlib import Path

from PIL import Image

quien, foto, puntos = sys.argv[1], Path(sys.argv[2]), json.loads(Path(sys.argv[3]).read_text())
carpeta = Path(__file__).parents[1] / "blender" / "retratos"
json_ = carpeta / f"{quien}.json"
datos = json.loads(json_.read_text())
# La toma de perfil de medir.py: 0,3 mm por píxel; en metros, hacia atrás y hacia arriba desde el ojo.
datos["lado"] = {"malla": [[round((x - 500) * 3e-4 + 0.075, 5), round((500 - y) * 3e-4 - 0.020, 5)] for (x, y), _ in puntos["pares"]],
                 "foto": [f for _, f in puntos["pares"]], "vale": puntos["vale"]}
json_.write_text(json.dumps(datos))
Image.open(foto).convert("RGB").save(carpeta / f"{quien}-lado.webp", quality=92)
print("escrito `lado` de", quien, len(puntos["pares"]), "pares")
