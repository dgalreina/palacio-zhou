"""La cabeza sin amoldar de un personaje hecho con blender/porteador.py, de frente y de perfil, sin perspectiva, para medirla:
  blender -b --python herramientas/medir.py -- --quien douzi --salida carpeta

Tarda unos dos minutos. Hay que tener ya puestos en su ficha los huesos (`rasgos`, `lados`) y la cara (`apertura`, `separa`, `volumenes`): si cambian después, se repite."""
import argparse
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "blender"))
os.environ.setdefault("PIEL_LADO", "512")
import bpy
import numpy as np
from mathutils import Vector

import porteador
import protagonista as base
import retrato
import rostro
import sayal

ANCHO, LADO, BAJA = 0.30, 900, 0.030  # Metros que caben en la foto, píxeles, y cuánto por debajo de los ojos queda su centro: lo mismo en cara.py.
p = argparse.ArgumentParser()
p.add_argument("--quien", required=True)
p.add_argument("--salida", required=True)
args = p.parse_args(sys.argv[sys.argv.index("--") + 1:])
quien = porteador.QUIENES[args.quien]

sayal.vestir = lambda *_: sayal.materiales()["canamo"]  # Sin ropa que calcular: aquí solo importa la cabeza.
sayal.descubrir = lambda *_: None
retrato.amoldar = lambda *_: None
cuerpo, rig, _, canamo = porteador.vestido(args.quien, quien)
rig.data.pose_position = "REST"
bpy.context.view_layer.update()
centro = porteador.poner_cara(cuerpo, rig, quien["cara"], None)
medidas = rostro.Medidas(cuerpo)
orilla, eje = [Vector((0, -0.04, 1.60))], Vector((0, 0.36, 0.93)).normalized()
if "panuelo" in quien:  # Con la frente al aire, sus puntos salen varios milímetros más arriba.
    orilla, eje = sayal.panuelo(cuerpo, rig, centro, medidas, quien["panuelo"] | {"colores": quien["ropa"]["colores"]}, canamo)
rostro.hornear(cuerpo, medidas, quien["tono"], orilla, (centro, eje), np.array((0.024, 0.019, 0.017)))
base.estudio()
escena = bpy.context.scene
camara = bpy.data.objects.new("camara", bpy.data.cameras.new("camara"))
escena.collection.objects.link(camara)
escena.camera = camara
camara.data.type, camara.data.ortho_scale = "ORTHO", ANCHO


def foto(desde, hacia, lado, nombre):
    camara.location = desde
    camara.rotation_euler = (Vector(hacia) - Vector(desde)).to_track_quat("-Z", "Y").to_euler()
    escena.render.resolution_x = escena.render.resolution_y = lado
    escena.render.filepath = os.path.join(os.path.abspath(args.salida), f"{args.quien}-{nombre}.png")
    bpy.ops.render.render(write_still=True)
    print("HECHA", escena.render.filepath)


z = medidas.ojo.z - BAJA
foto((0, -1.1, z), (0, 0, z), LADO, "serie")
# De perfil, mirando a la izquierda como el retrato, para lado.py: 1000 píxeles, con el centro 75 mm por detrás del ojo y 20 por debajo.
y, z = medidas.ojo.y + 0.075, medidas.ojo.z - 0.020
foto((1.1, y, z), (0, y, z), 1000, "serie-lado")
