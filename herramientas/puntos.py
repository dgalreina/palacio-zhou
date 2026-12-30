"""Los puntos de una cara (MediaPipe): python herramientas/puntos.py foto.png …   Deja foto.npy al lado: 478 puntos (x, y, hondura), en píxeles.

El modelo de MediaPipe se baja solo la primera vez a herramientas/.cache/face.task."""
import sys
import urllib.request
from pathlib import Path

import mediapipe as mp
import numpy as np
from mediapipe.tasks import python as tareas
from mediapipe.tasks.python import vision

MODELO = Path(__file__).with_name(".cache") / "face.task"
URL = "https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task"
if not MODELO.exists():
    MODELO.parent.mkdir(exist_ok=True)
    urllib.request.urlretrieve(URL, MODELO)
# Leído como datos y no por su ruta: con eñes o tildes en la ruta, MediaPipe no lo abre.
busca = vision.FaceLandmarker.create_from_options(vision.FaceLandmarkerOptions(
    base_options=tareas.BaseOptions(model_asset_buffer=MODELO.read_bytes()), num_faces=1,
    min_face_detection_confidence=0.2, min_face_presence_confidence=0.2))
for f in sys.argv[1:]:
    img = mp.Image.create_from_file(f)
    caras = busca.detect(img).face_landmarks
    if not caras:
        print(f, "NO SE VE NINGUNA CARA")
        continue
    p = np.array([(q.x * img.width, q.y * img.height, q.z * img.width) for q in caras[0]])
    np.save(Path(f).with_suffix(".npy"), p)
    print(f, "ojos", p[[33, 133, 362, 263], :2].round().tolist(), "boca", p[[61, 291], :2].round().tolist(), "barbilla", p[152, :2].round().tolist())
