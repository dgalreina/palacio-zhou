"""Junta imágenes en una lámina, una al lado de otra: python herramientas/lamina.py salida.jpg [--filas 2] [--alto 700] "Título=foto.png" …"""
import argparse

from PIL import Image, ImageDraw, ImageFont

p = argparse.ArgumentParser()
p.add_argument("salida")
p.add_argument("fotos", nargs="+")
p.add_argument("--filas", type=int, default=1)
p.add_argument("--alto", type=int, default=700)
a = p.parse_args()
letra = ImageFont.truetype("arial.ttf", 26)
fotos = []
for f in a.fotos:
    titulo, _, ruta = f.rpartition("=")
    img = Image.open(ruta).convert("RGB")
    fotos.append((titulo, img.resize((round(img.width * a.alto / img.height), a.alto), Image.LANCZOS)))
por_fila = -(-len(fotos) // a.filas)
filas = [fotos[i:i + por_fila] for i in range(0, len(fotos), por_fila)]
hoja = Image.new("RGB", (max(sum(i.width + 8 for _, i in f) for f in filas) - 8, (a.alto + 40) * len(filas)), (25, 25, 25))
dibujo = ImageDraw.Draw(hoja)
for n, fila in enumerate(filas):
    x, y = 0, n * (a.alto + 40)
    for titulo, img in fila:
        dibujo.text((x + 8, y + 5), titulo, font=letra, fill="white")
        hoja.paste(img, (x, y + 38))
        x += img.width + 8
hoja.save(a.salida, quality=92)
print(a.salida, hoja.size)
