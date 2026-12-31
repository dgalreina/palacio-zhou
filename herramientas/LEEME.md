# Herramientas

Para medir caras, pedir imágenes y mirar el juego. No forman parte de él ni se publican en la web. Se lanzan desde la raíz del repositorio.

## Preparar (ya está hecho en este ordenador)

    cd herramientas && npm i
    python -m venv herramientas/.venv
    herramientas/.venv/Scripts/pip install -r herramientas/requirements.txt

En lo que sigue, `python` es `herramientas/.venv/Scripts/python` y `blender`, `"C:/Program Files/Blender Foundation/Blender 5.3/blender.exe"`, con el complemento MPFB.

Para las fotos hace falta el juego en marcha y Edge instalado: `npx vite --port 5187 --strictPort`. Usar ese puerto y no el 5173 ni el 5287, que son del usuario, y
cerrar solo lo que se haya abierto. Si se añade un archivo a public/modelos hay que reiniciar vite.

## Qué hay

| Herramienta | Para qué |
|---|---|
| `imagen.mjs` | Pide una imagen a OpenAI con un encargo de guias/encargos y sus referencias |
| `medir.py` | (Blender) La cabeza sin amoldar, de frente y de perfil. Vale para la gente de `blender/porteador.py`; para otra, copiarla cambiando de módulo |
| `puntos.py` | Los puntos de una cara en una foto |
| `cara.py` | Con los puntos del retrato y los de la cabeza, escribe `blender/retratos/QUIEN.json`. Con `--mirar`, solo compara |
| `lado.py` | Añade la foto de perfil, con los puntos puestos a mano |
| `tres_vistas.py` | Mide una cara con tres fotos: frente, tres cuartos y perfil. Ejemplo, `ejemplos/miying.json` (sus rutas son de la carpeta temporal: cambiarlas) |
| `topografia.py` | (Blender) La cabeza en arcilla y en alambre desde cinco sitios, para ver si es una cara humana antes de mirar la piel |
| `ejemplos/` | Cómo se midió a Yun con tres fotos |
| `fotos.mjs` | Un personaje en el juego: cara, cuerpo y espalda, en gris o en su sitio, quieto o andando |
| `sitio.mjs` | Un sitio del juego a cualquier hora y, con `--mide`, fps y programas |
| `cuerdas.py` | El sonido de la cítara de Yun, a partir de un guzheng grabado |
| `lamina.py` | Junta fotos en una lámina, para comparar o enseñar |

Comparar un retrato con su 3D:

    node herramientas/fotos.mjs shitou carpeta --gris
    python herramientas/lamina.py lamina.jpg "Retrato=blender/retratos/shitou.webp" "3D=carpeta/shitou-cara-frente.png" "Retrato=blender/retratos/shitou-lado.webp" "3D=carpeta/shitou-cara-lado.png"

## Al probar el juego

- En calidad normal, salvo que se pruebe justo la alta: el usuario usa el ordenador a la vez. Como mucho, dos navegadores o dos Blender a la vez.
- **No abrir la web publicada con un navegador de pruebas**: hay una sola partida, la del usuario, y la quitaría. En local no se toca, salvo con `?partida`, que es de mentira.
- `window.juego` da acceso a todo en desarrollo. Direcciones útiles: `?hora=noche`, `?calidad=normal`, `?medir`, `?sincomprimir`.
- Vídeo: `recordVideo` de Playwright y `ffmpeg` para pasarlo a mp4.
- Las capturas no lo dicen todo: el sonido, el tacto y el iPhone solo los puede juzgar el usuario. Decirle siempre qué no se ha podido probar.
