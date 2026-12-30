# Cómo se hace el escenario

Palacios, cuartos, muebles, terreno y luz. CLAUDE.md cuenta qué hay hecho y qué es hallado o inventado; aquí está el camino para hacer más.

## Reglas que no se saltan

- **Todo con su fuente**: excavación, pintura o texto anterior o de la época, y decirle al usuario qué es hallado, qué es hipótesis y qué inventado. Lo inventado
  que chirría se quita (los calderos de la entrada).
- Nada posterior: ni sillas, ni mesas altas, ni papel, ni farolillos, ni porcelana, ni aleros curvados, ni ladrillo almenado, ni tejas vidriadas.
- **Dos calidades**: la alta, espectacular, para el ordenador; la normal, con los mismos objetos, para el móvil. Lo de la alta no toca la normal ni le hace descargar nada.
- Por pasos, con visto bueno entre uno y otro, y cada paso probado por el usuario en su iPhone.
- Los tirones son lo que menos soporta: todo se prepara en la pantalla de carga, y la carga no se alarga.

## Cómo está montado

1. **Las medidas** están en TypeScript, porque también son los choques: `src/plano.ts` (palacio nº 1 y muebles), `src/palacio2.ts`, `palacio3.ts`, `palacio5.ts`, `src/cuarto.ts` y
   `src/terreno.ts` (la forma del suelo). Se escriben con piezas sueltas de `src/trazado.ts` (columna, viga, alero, fachada, escalinata, muro…) y `src/salones.ts`.
2. **`node blender/plano.mjs`** las pasa a JSON.
3. **Blender construye y hornea**: `blender/palacio.py`, `blender/cuarto.py`, `blender/arboles.py`, `blender/palanquin.py`. Salen un .glb y los mapas de luz indirecta.
4. **El juego** los carga (`src/carga.ts`), pone el sol, el cielo y las sombras (`src/escena.ts`, `src/hora.ts`, `src/luz.ts`) y dibuja él mismo lo lejano (campo, muralla, ciudad, montes).

Medidas del palacio nº 1: `u` hacia el este y `v` hacia el norte desde la esquina de la terraza. Solo se modela la mitad oeste; la otra es su reflejo.

## Un edificio nuevo

1. **Investigar**: plano de excavación, medidas, reconstrucciones. Guardar los planos en referencias/ y apuntarlos en LEEME.txt.
2. **Una vista** con OpenAI sobre una captura del juego y un mapa a escala, si ayuda a decidir (`encargos/escenario/alrededores.txt`). Visto bueno del usuario.
3. **Copiar el más parecido**: `palacio5.ts` es el más sencillo, una casa con patio; `palacio2.ts`, dos cuerpos en alto; `palacio3.ts`, terraza con galerías.
   Usar sus mismos materiales: cada material nuevo es un programa más, cerca de un segundo de carga en el iPhone.
4. **El suelo**: su solar en `SOLARES` y su senda en `SENDAS` (`src/terreno.ts`); lo que no se pise, en `VEDADOS` (`src/lugares.ts`); escaleras, en `escaleras` (`src/plano.ts`).
5. **Construir y hornear**, primero con pocas muestras para mirar y al final con 160:

       node blender/plano.mjs
       blender -b --python blender/palacio.py -- --salida public/modelos --otro 5 --muestras 24

   Un palacio nuevo hay que añadirlo a `blender/plano.mjs`, a los que admite `--otro`, a `MODELOS` (`src/carga.ts`), donde se cargan los otros y donde se juntan (`vecinos`, en `src/plano.ts`).
6. Pasearlo entero: columnas ante puertas, escaleras sin enganche, techo bajo, la cámara contra las paredes y de noche.

## Un cuarto por dentro

El modelo es el de Yun: `src/cuarto.ts`, `blender/cuarto.py`, `blender/texturas/cuarto.py`.

1. **Dibujo** del cuarto (`encargos/cuarto/1-dibujo-*`): decir la medida, desde dónde se mira, cada mueble, los motivos, la paleta y **todo lo que no puede salir**. Dos paletas para que elija.
2. **Telas y superficies** del dibujo, una a una, planas y sin luz (`encargos/cuarto/tela-*`).
3. **Medidas y choques**, en `src/cuarto.ts`. El hueco se abre en el macizo del palacio (`relleno`, `aparte`).
4. **Modelar**, bisel a los cantos, y las telas, calculadas: `--solo cama|delante|lateral|percha` las deja caer por separado y las guarda.
   Las dos caras de un paño van casi pegadas y cada una se ve por su lado; si no, se cruzan en los pliegues.
5. **Mirar** con `--ver foto.png --hora noche` antes de hornear.
6. **Hornear las dos versiones** (`--calidad alta` y `normal`). Cada paño, en una sola pieza del mapa de luz (`desplegar`): a trozos salen motas negras.
7. En un cuarto pequeño, la cámara atraviesa paredes y techo (`src/maqueta.ts`).

Un segundo cuarto no se copia entero: `blender/despacho.py` importa `cuarto.py`, le cambia las medidas (`c.PLANO`, `c.OX`…) y usa sus piezas. El orden de `--ojo` y `--mira` es a, alto, b.

## Texturas

- Fotos de telas y superficies: OpenAI o Poly Haven (CC0), apuntadas en `blender/texturas/LEEME.md`.
- Dibujos propios (bronces, frisos, tejas, suelos): `blender/texturas/pinturas.py`. Murales: `murales.py`. Hojas y cortezas: `hojas.py`.
- Al pedir una: «scan», vista plana, luz pareja, sin sombras, llena la imagen, se repite por los bordes, cuántos dibujos caben, y sin texto. Comprobar la junta repitiéndola 2 × 2.

## Luz

- Los momentos del día están en `src/horas.json` y los leen el juego y Blender. Nada que dependa de la hora va escrito fijo en un material: se usa `U` (`src/hora.ts`).
- Se hornean cuatro horas; `--horas noche` hornea solo una y la geometría sale idéntica.
- **Qué hay que rehacer**: si cambia una medida, el modelo y su luz, los de todos los que la vean; si solo cambia un color del cielo o la fuerza del sol en el juego, nada.
- Cuidado en los programas de la gráfica (TSL): `a.mix(b, t)` encadenado es `mix(b, t, a)`.

## Que el móvil lo aguante

- Triángulos: lo de dentro de la muralla, bien; lo de fuera, fondo barato con el color en cada punto.
- Mallas grandes, en trozos (`src/trocear.ts`); muebles, solo cerca; lo que no se ve, sin sombra.
- Medir antes y después con `herramientas/sitio.mjs --mide`: fps, dibujados y, sobre todo, programas. Lo que cambia entre materiales va como dato (`uniform`), no como número en el programa.
- Mirar lo que suma a la descarga: `ls -la public/modelos`.
- Que el usuario lo abra en el iPhone; el informe de «La carga · Copiar», en los ajustes, dice qué tardó.

## Al acabar

Captura junto a la referencia, de día y de noche; vídeo al usuario; `npm run build`; actualizar CLAUDE.md con lo hallado y lo inventado; subir solo con su permiso.
