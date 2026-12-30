# Cómo se hace un personaje

Receta completa, de la idea a tenerlo andando y hablando en el juego. CLAUDE.md cuenta cómo es cada personaje que ya existe; aquí está el camino.
Las herramientas se explican en [herramientas/LEEME.md](../herramientas/LEEME.md) y los encargos a OpenAI, tal como se mandaron, están en
[encargos/](encargos/).

## Reglas que no se saltan

- **El usuario da el visto bueno** al dibujo antes de modelar, al modelo antes de animar y a todo antes de subir. Un permiso para subir vale una vez.
- **La vara de medir:** el retrato y el 3D lado a lado, con el mismo encuadre y la misma luz, y que no se distingan. Si algo se nota, se dice.
- **Época:** otoño del 239 a. C., corte de Qin. Cada prenda, peinado y objeto, con su hallazgo o su texto; lo que se inventa se dice. Nada posterior.
- **Nadie real.** Las caras se inventan. Las fotos de mujeres reales de referencias/ (`yun-cara-y-maquillaje`, `yun-pelo`, `yun-ropa`) solo sirven para
  mirar: no se copian ni se mandan para sacar una cara. `dan-cara.jpg` la hizo el usuario con IA y sí se puede usar.
- **Con dignidad:** gente vestida, sin sexualizar. Nada de nariz aguileña en Yun, y cuidado con los ojos: demasiado grandes o brillantes parecen de extraterrestre.
- **Ningún personaje promete ni prohíbe nada que el juego no haga de verdad.**
- Lo que ya está bonito no se rehace entero: se cambia lo mínimo.
- OpenAI: una imagen por intento, se mira antes de pedir otra y se le dice al usuario cuántas van.

## De quién partir

| Si se parece a… | Partir de | Qué trae |
|---|---|---|
| Gente humilde, brazos y piernas a la vista | `blender/porteador.py` + `sayal.py` | El más limpio y fácil de copiar: una ficha por persona (`DOUZI`, `SHITOU`) |
| Funcionario, criado de palacio, hombre mayor | `funcionario.py` + `veterano.py` + `tocado.py` + `toga.py` | Arrugas, canas, moño con gorro, manos dentro de las mangas |
| Noble | `principe.py` + `gala.py` + `coleta.py` + `arrugas.py` | Túnica larga de mangas anchas, pelo largo suelto, arrugas horneadas |
| Dama | `yun.py` + `ropa.py` + `ajuar.py` + `alas.py` + `porte.py` | Falda larga hasta el suelo, gasa, melena, manos recogidas |

Todos salen de un cuerpo de MPFB (el complemento de Blender que hace personas) con `crear_humana`, en `protagonista.py`. **Los archivos
compartidos** (`rostro.py`, `retrato.py`, `barba.py`, `vestuario.py`, `ropa.py`, `animacion.py`) los usan varios: tras tocarlos, comprobar que los demás no cambian.
Lo propio de alguien nuevo va en su archivo o en su ficha, no en los compartidos.

## Los pasos

### 1. Quién es
Hablarlo con el usuario: oficio, edad, carácter, qué quiere, qué calla, cómo trata a Yun, qué hace durante el día. Tiene que cuadrar con HISTORIA.md.
Buscar cómo vestía y se peinaba alguien así: hallazgos, pinturas y figuras de la época, con su fuente. **El pelo se saca de pinturas, nunca de
estatuas de barro:** allí sale en bloques. Guardar las referencias en referencias/, con nombre claro, y apuntarlas en su LEEME.txt.

Si hay dudas sobre la ropa, pedir antes una crítica de época (`encargos/dan/0-critica.txt`, `encargos/yun/0-critica.txt`). El resultado se comprueba: a veces inventa.

### 2. El dibujo
Una hoja con el cuerpo entero y la cara de cerca, con el mismo estilo que los demás. Como referencia de estilo se pasa el dibujo de otro personaje ya
aprobado (`referencias/funcionario-dibujo.png`), diciendo que solo se copie el estilo.

| Encargo | Imágenes que llevaba |
|---|---|
| `porteadores/1-dibujo` | Shen (estilo) y el palanquín |
| `shen/1-dibujo` | dos estatuas de funcionarios; `2-dibujo-pelo`: el dibujo anterior y dos pinturas de época |
| `dan/1-dibujo` | su cara, el modelo de entonces, su ropa y el dibujo de Shen; `2-dibujo-barba`: solo el dibujo anterior |
| `yun/1-dibujo` | dos capturas de su modelo y un dibujo del mismo estilo; `2-dibujo-pelo`: el dibujo anterior y las dos capturas |

**Parar aquí hasta que el usuario lo apruebe.** Copiar el aprobado a referencias/QUIEN-dibujo.png.

### 3. Los retratos para la cara y la piel
A partir del dibujo aprobado, fotos «de escáner»: luz plana, sin brillos ni sombras, fondo gris, sin perspectiva.
- **De frente** (`…frente`), pelo recogido y orejas a la vista. En los hombres, la barba recortada a 3 mm: así se ve el contorno de los labios.
- **De perfil exacto, mirando a la izquierda** (`…perfil`), con la de frente como referencia.
- **De tres cuartos** (`yun/5-tres-cuartos`), con las dos anteriores. Hace falta en caras finas: con solo dos, la de Yun, girada, parecía de extraterrestre,
  porque la foto «de perfil» nunca lo es del todo.
- **Manos:** hay un dorso y una palma ya hechos (`blender/retratos/mano.webp`, `palma.webp`). Para otra piel, se editan pidiendo que el contorno
  no se mueva ni un píxel (`dan/6-mano`, `dan/7-palma`); las medidas de `mano.json` siguen valiendo.

Guardar los originales en referencias/originales/QUIEN/.

### 4. El cuerpo y la cabeza
Copiar la ficha más parecida y cambiarla: `altura`, `tono` (piel, RGB), `fenotipo` (edad, músculo, peso, proporciones), `rasgos` y `lados` (los mandos de MPFB) y
`cara`: `apertura` y `separa` (los ojos), `oreja` y `volumenes` (bultos y huecos: desde dónde se mide —`o` ojos, `n` nariz, `b` boca, `m` barbilla—, distancia
al centro, altura, radios y cuánto sale). Los mandos no hacen el parecido: solo acercan. El parecido lo da el retrato.

Orden de la cara (`poner_cara`, en `porteador.py`): afinar la malla, hundir las cuencas, poner los ojos, rasgar los párpados, `modelar` los volúmenes,
`esculpir`, cerrar la boca y, al final, `amoldar`, que la lleva a su retrato.

### 5. Medir la cara contra el retrato
    blender -b --python herramientas/medir.py -- --quien NUEVO --salida carpeta
    python herramientas/puntos.py frente.png carpeta/NUEVO-serie.png
    python herramientas/cara.py NUEVO frente.png carpeta/NUEVO-serie.png --ojos 0.0622
    python herramientas/lado.py NUEVO perfil.png puntos.json

`cara.py` escribe `blender/retratos/NUEVO.json`: `malla`, dónde tiene el modelo cada uno de los 468 puntos de la cara; `meta`, dónde le tocan; `foto`, en qué píxel están.
`lado.py` añade los puntos de perfil, que se ponen a mano mirando las dos imágenes. **Si después se tocan los huesos o los ojos de la ficha, hay que volver a medir**
con `medir.py`, `puntos.py` y `cara.py` (`lado` se conserva).

Para una cara fina, además, la hondura de cada punto con las tres fotos (`fondo`) y lo que hay que adelantar por alturas (`perfil`): ver
[herramientas/ejemplos](../herramientas/ejemplos/LEEME.md). Lo aplican `adelantar` y `ahondar`, en `principe.py`, y `poner_cara`, en `yun.py`.

La piel la hornea `rostro.hornear` con `retrato.pintar` (frente), `de_perfil` y `de_manos`, igualadas de tono. `avivar` le devuelve poros, rojeces y pecas si queda de cera.

### 6. El pelo
Es lo que antes delata que es 3D.
- Mechones anchos con pelo de foto (`blender/texturas/pelo-negro.webp`) o dibujado, y pelitos sueltos encima. No ahorrar aquí.
- **El nacimiento no puede tener un borde limpio:** parece una peluca. Se pinta en la piel, deshecho en hebras, y encima van pelitos que cruzan la orilla.
- Los pelitos, cortos y hacia atrás: en punta sobre la frente parecen un flequillo; sueltos por la mejilla, de lejos parecen arañazos.
- La oreja no se pinta de pelo (`Orejas`, en `tocado.py`).
- Melena larga: cadenas de huesos con inercia (`src/melena.ts`). Barba y bigote: mechones finos con transparencia sobre sombra pintada; pelo a pelo sale en grano.
- Si no aporta, un pañuelo o un gorro ahorra mucho.

### 7. La ropa
**La tela se calcula, no se modela:** se corta un patrón, se pone con los brazos en cruz y se deja caer sobre el cuerpo (`ropa.tunica`, `ropa.dejar_caer`). De ahí salen las
arrugas; no se pintan pliegues encima.
- Capas: un solo paño que parezca varias prendas da menos cruces que varias telas.
- Si un hombro atraviesa el paño al empezar la caída, dentro se queda: subirlo o separarlo (`saca`, `ALTO_HOMBRO`).
- La postura en que se cose es la de reposo, y las animaciones no se alejan mucho. Si una sí (brazos en alto, apoyado, sentada), se deja caer otra vez y el juego pasa de una
  caída a la otra (`_apoyo`, `src/mangas.ts`, `src/sentada.ts`).
- Cuello, puños y pañuelo se juzgan **de cerca**: ahí se ven los cruces y el cartón. Una orilla copiada del cuerpo hace una ese: que baje en una sola curva.
- Las telas, de una muestra con textura de foto (`encargos/telas`): vista plana, luz pareja, que se repita. Con poca escala o contraste quedan de plástico.
- Quitar el cuerpo que no se ve (`recortar_cuerpo`), aligerar al final y dejar la cara entera.
- Las manchas negras que salgan en las capturas de Blender pueden ser del visor: mirar en el juego.

### 8. Sacar el modelo y mirarlo
    blender -b --python blender/NUEVO.py -- --glb public/modelos/NUEVO.glb --capturas carpeta     (en los porteadores, además, --quien)
    node herramientas/fotos.mjs …  y  python herramientas/lamina.py …

`--solo-cara` ahorra tiempo mientras se ajusta la cara, donde lo haya. Apuntar la línea `BOCA` que escribe: hace falta en el paso 9.
Si de lado o desde arriba los labios hacen pico, `blender/redondear.mjs` con sus medidas en `PERSONAS` (Yun y Dan lo necesitan siempre).

Qué mirar, siempre de cerca y por este orden: ojos, boca, nacimiento del pelo, orejas, cuello, puños, manos, bajo y espalda. A contraluz y de noche también.
Enseñar al usuario una lámina con el retrato y el modelo, de frente y de lado, y decirle lo que aún se distingue.

### 9. Ponerlo en el juego
Mientras no tenga modelo puede salir como maniquí (`src/maniqui.ts`): así se prueban antes la voz y la conversación.

| Archivo | Qué se añade |
|---|---|
| `src/carga.ts` | su .glb, en `MODELOS` (reiniciar vite: el peso se calcula al arrancar) |
| `src/plano.ts` | su sitio, en `personajes`: `quien`, `modelo`, posición y giro |
| `src/boca.ts` | su boca, en `CARAS`: `sube` = 1,6083 − y, `estrecha` = 0,0231 / comisura, `adelanta` a mano (si se queda corto, la barbilla sale teñida de rojo) |
| `src/personaje.ts` | cuánto se le nota en la cara, en `EXPRESIVO`, y su manera de andar |
| `src/semblante.ts` | medidas propias solo si sus cejas nacen raras (como `CARAS_DAN`) |
| `src/paso.ts` | si enseña los pies: su aire, en `AIRES`, y su postura, en `porte`. Con túnica hasta el suelo, `src/andar.ts` |
| `src/figura.ts` | cómo es su piel o su tela, si no vale lo que hay |

Andar: derecho, los hombros al revés que la cadera, la rodilla casi recta al pisar y unos 55° al pasar el pie, y el pie clavado donde pisa. Las manos se llevan a
un sitio (`alza`, en `src/gestos.ts`), no con ángulos a ojo. Codos poco doblados, o la manga se dobla como un tubo.

### 10. Que hable y viva
1. **Ficha:** `personajes/NUEVO.json`, con los campos de `douzi.json`. Lo que sabe toda la corte está en `personajes/mundo.md`; ahí nunca va nada del futuro.
2. **Servidor:** voz (Chirp 3 HD de Google) y trato en `servidor/personas.ts`; importar la ficha en `servidor/lambda.ts`; nombres y caras que sabe poner en
   `servidor/charla.ts` (`NOMBRES`, `CORTO`, `PAREJA`, `SUS_CARAS` y, si hace falta, `SEÑAS`); y sus cajones en `CAJONES`, de `servidor/partida.ts`.
3. **Juego:** en `src/charla.ts`, cómo lo llama ella (el dictado se equivoca con los nombres), `NOMBRES` y `CAJON`.
4. **Voz:** mandar al usuario tres muestras y que elija. Una sola voz por personaje: nunca mezclar dos.
5. **Vida:** su rutina, sus horas y sus sitios (`src/lugares.ts`). Ejemplos: `src/vida.ts` (elige la IA), `src/ronda.ts` (la lleva el juego) y `src/mozos.ts` (dos juntos).
   Pensar qué pasa de noche, al volver a una partida (`guardar` y `retomar`, en `src/regreso.ts`) y cuando se cruza con cada uno de los otros (`src/encuentro.ts`).
6. Añadirlo a lo que saben de él los demás, en sus fichas.

Tras buscar su nombre con `grep -rn "shitou" src servidor`, no debería quedar ningún sitio sin su equivalente.

### 11. Comprobar y subir
- `npm run build`, y las comprobaciones de [herramientas/LEEME.md](../herramientas/LEEME.md): fps, programas de la gráfica (cada uno cuesta cerca de un segundo en el iPhone) y megas.
- Verlo de día y de noche, quieto, andando, hablando y girándose; con Yun cerca y con dos o tres más.
- Vídeo al usuario.
- Con su permiso, **primero el servidor** (`cd infra && npm ci && npx cdk deploy`) y luego la web: al revés, el juego nuevo hablaría con un servidor que no lo conoce.
- Actualizar CLAUDE.md, y esta guía si se ha aprendido algo.
