# Primaveras y Otoños (repositorio: palacio-zhou)

Minijuego 3D de navegador con acabado realista, ambientado en un palacio real
de la dinastía Zhou (hay rey, no emperador). La protagonista es una mujer de la
corte, en tercera persona, que camina por un patio y dos salones, se acerca a un
personaje, pulsa E y conversa libremente escribiendo.

## Stack
- TypeScript, Vite, Three.js (WebGPURenderer).
- Backend Node que llama a la API de Claude (modelo claude-haiku-5-5), con la
  clave ANTHROPIC_API_KEY en .env y respuestas en streaming. La clave nunca
  llega al navegador.

## Personajes
La historia (otoño del 239 a. C., Zhao Yun, el príncipe Dan de Yan, el rey Zheng) está en HISTORIA.md: leerla antes de
escribir fichas o diálogos. dama.json y escriba.json son datos de prueba. El segundo personaje es Shen, funcionario (personajes/shen.json, con su aspecto en referencias/funcionario-dibujo.png): se habla con él, pero aún no se mueve de su puesto, junto al camino (src/quieto.ts). Quien todavía no tiene modelo sale como maniquí (src/maniqui.ts).
Un JSON por personaje en /personajes; los edita el usuario. Cada uno se mantiene
en su papel, no conoce nada posterior a su época y recuerda su conversación.

## Fases
1. Movimiento, colisiones y diálogo con maniquíes y cajas.
2. Arquitectura (salones de madera sobre plataformas de tierra apisonada,
   tejados de teja) y luz. Modelar con scripts de Blender.
3. Modelos y animaciones definitivos.

## Forma de trabajar
- Proponer el plan antes de programar y no pasar de fase sin visto bueno.
- No hacer commit ni push sin permiso claro del usuario. Cada permiso vale solo
  para esa subida, no para las siguientes.
- Tras cada cambio visual, hacer una captura, compararla con /referencias y
  corregir lo que más desentone.

## Estado
Fase 1 en curso. Hecho: movimiento, cámara orbital, controles táctiles y palacio
provisional con colisiones (las medidas están en src/plano.ts).
Las conversaciones van por voz, sin texto en pantalla: al acercarse al príncipe Dan sale el botón «Hablar» (o la E). src/charla.ts lleva la charla y la recuerda en el navegador; src/dictado.ts oye con el dictado del navegador; src/altavoz.ts hace sonar las frases, con eco de salón. servidor/charla.ts (sin saber quién lo sirve) pide la respuesta a Claude y la parte en frases; servidor/actor.ts les pone la voz de Gemini, que actúa con el tono que indica Haiku entre llaves, con la clave y el cupo de streetfight (unas 100 respuestas al día por modelo); cuando se acaba o falla, y en los murmullos, sigue servidor/voz.ts con el mismo locutor (Umbriel) en Chirp 3 HD; servidor/local.ts lo engancha a vite y servidor/lambda.ts lo sirve en internet (Lambda `PrimaverasStack`, en eu-west-1, montada en infra/; lee las claves de trainer en SSM). La voz y el trato de cada personaje están en servidor/personas.ts; `Charlas`, en src/charla.ts, reparte el botón, el micrófono y el altavoz: se habla con uno a la vez, el más cercano. Para añadir a alguien: su ficha, su entrada en servidor/personas.ts y en servidor/lambda.ts, y su sitio en `personajes`, en src/plano.ts. Si cambia lo que se envía al servidor, se despliega antes que la web. La ficha de Dan es personajes/dan.json y lo que sabe toda la corte, personajes/mundo.md: ahí nunca va nada del futuro. Claves en .env: ANTHROPIC_API_KEY, GOOGLE_TTS_API_KEY y GEMINI_API_KEY. La dirección del servidor está en .env.production. Tras cambiar servidor/ o personajes/ hay que volver a desplegar, con permiso del usuario:
  cd infra && npm ci && npx cdk deploy
No hay tope de gasto: el usuario prefirió no ponerlo por ahora (25-12-2026).
La boca de Dan la mueve el juego, sin tocar su modelo: src/boca.ts calcula al cargar cuánto arrastra la mandíbula a cada punto de la piel y de la barba (medidas a mano de su cara: si cambia blender/cortesano.py, revisarlas), oscurece el hueco y pone los dientes; src/expresion.ts la abre según suena su voz (`voz`, en src/altavoz.ts) y suma los gestos de manos, cabeza y cejas al reposo. Son pequeños a propósito, por la ropa.
Los dos parpadean con src/parpadeo.ts, que mide él solo los párpados de cualquier cara. Al hablar, la cámara encuadra las dos caras (`CHARLA`, en src/camara.ts) y ella se vuelve hacia él; vuelve a su sitio si ella anda o tras 9 s de silencio.
Dan tiene vida propia (src/vida.ts): a solas, la IA elige adónde va y qué piensa o murmura, según sus gustos (`gustos`, en dan.json) y lo hablado; el juego lo ejecuta. Los sitios están en src/lugares.ts, que también lee el servidor. No sale de la terraza (`SUELO_MINIMO`, en src/rutas.ts, que busca el camino). Ve con un campo de visión que tapan las paredes y oye si ella corre cerca; por la espalda y despacio no se entera, y entonces se le puede oír murmurar. Si la ve cerca, saluda él primero, se queja si no le contesta y acaba despidiéndose; en la charla puede aceptar o no ir a otro sitio, y si van juntos la espera. Sin conexión, o tras 10 minutos sin tocar el juego, pasea al azar.
Lo que decide al hablar llega como marca al final de su respuesta («[ir balcon]», «[irse sitio]», «[esperar]»); servidor/charla.ts la separa de la voz. Tras usar el micrófono una vez, se vuelve a abrir solo en cada turno, si el navegador deja; si no, queda el botón.
Su andar es del juego, no del modelo: src/andar.ts mueve los huesos y empuja la tela; src/caminante.ts lo lleva por el camino.
El usuario ha adelantado parte de la fase 3: la protagonista, con ropa, pelo y
animaciones (reposo, andar, correr), ya está en el juego. Se genera con Blender y
MPFB; tras cambiar algo en blender/*.py hay que volver a exportar:
  blender -b --python blender/protagonista.py -- --glb public/modelos/protagonista.glb
Su cara (mujer de unos 25 años) se modela por proporciones en blender/facciones.py (nariz y labios, por su perfil en milímetros) y se maquilla en blender/maquillaje.py;
la toma «foto» de protagonista.py la pone en la postura de la imagen de referencia para compararlas. Su pelo (raya al medio, dos alas que tapan las orejas, lazo alto con cadenita de oro y melena suelta) sale por mechones de blender/peinado.py; la textura de los mechones, compartida con el joven, de blender/mechones.py. La melena de atrás cuelga de 15 cadenas de huesos que src/melena.ts mueve con inercia: 8 desde la nuca («Melena0_0»…) y 7 desde debajo del lazo («Coleta0_0»…). La animación «Vestirse» es la postura en que se cose la ropa; el juego la mira una vez para saber cómo cuelga todo. Su ropa, un hanfu, se corta, se
deja caer y se cose en blender/ropa.py (túnica roja de una pieza, ceñida al torso, con un filo blanco cruzado que se mete por dentro de la faja y líneas pintadas; debajo, túnica blanca cruzada pegada a la piel; falda roja que se abre en curva y acaba en ondas sobre el suelo (`abrir_bajo`), con el bajo frenado por los huesos «Arrastre0»… de src/arrastre.ts; gasa casi invisible arriba y blanca hacia el bajo, con su transparencia en src/figura.ts; faja ceñida justo bajo el pecho; joyas), con las telas dibujadas en
blender/sedas.py; las mangas cuelgan de huesos («MangaLeft0_0»…) que mueve también src/melena.ts.
Para que las telas no se atraviesen, src/figura.ts dibuja la falda, la gasa y los cabos del lazo algo más lejos de la cámara (`DETRAS`) y oculta los zapatos por encima del bajo (`ALTO_ZAPATO`); por eso esas piezas llevan material propio.
La ropa se cose con los antebrazos adelantados (`MANOS_SUELTAS`, en blender/animacion.py) y las animaciones no se alejan mucho de ahí: con el codo muy distinto, la manga se dobla como un tubo.
En el salón principal hay un joven de la corte de unos 25 años, de melena castaña, con túnica gris cruzada sobre otra blanca, fajín y manto azul grisáceo abierto; la cara se esculpe y se pinta en blender/rostro.py (hueso de la ceja y cuenca en `CUENCAS`: sin ellos, de perfil el ojo salía como el de una rana), con las cejas sacadas de la foto en blender/cejas.png, el bigote fino y la perilla (mechones finos con transparencia sobre sombra pintada: pelo a pelo salía en grano) salen de blender/barba.py, la ropa sale de blender/ropaje.py y sus bordados de oro y nubes, de blender/bordado.py (src/personaje.ts lo anima y hace que
siga a la protagonista con la mirada; su sitio está en `personajes`, en src/plano.ts):
  blender -b --python blender/cortesano.py -- --glb public/modelos/cortesano.glb
Su ropa es un solo paño que parece tres prendas (blender/ropaje.py): se corta y se deja caer con blender/ropa.py, como el hanfu de ella, y de ahí salen las arrugas; luego la franja de delante hace de túnica, hundida, y sigue 5 cm por debajo del manto con el mismo paño (`SOLAPA`), así que nada se cruza. La orilla del manto baja por una línea limpia (`ORILLA` y `enderezar`), medida en el espacio y no en el patrón: si no, seguía las ondas de la tela. El cinto va rígido con el talle. Las prendas se juzgan de cerca, de pie y apoyado: de lejos no se ven los fallos. Se mueve toda desde la cadera, nunca desde las piernas.
src/manos.ts lleva sus manos a un punto, doblando hombro, codo y muñeca: hoy, a la baranda en que se apoya al sol cuando está a solas o callado con ella. Los sitios con `apoyado`, en src/lugares.ts, lo arriman entre dos remates. La tela cae dos veces, de pie y apoyado, y el juego pasa las mangas de una caída a la otra (`_apoyo`); si cambia la postura de src/manos.ts, hay que volver a sacar blender/apoyado.json del juego.
Su pelo es ceniza plateado (`CASTANO`, en blender/cortesano.py), como en referencias/dan-cara.jpg (las imágenes de esa carpeta no se suben a git): a su derecha cae un mechón ligero y a su izquierda, toda la melena. Lo que cae por delante no se dibuja a mano: `soltar` lo deja caer con su peso desde la oreja y se posa en el hombro. A cada mechón gordo lo acompañan mechoncitos finos con su misma onda (`pelillo`), que cogen solo un trozo del dibujo (`trozo`): entero, de lejos hacía motas. El flequillo va peinado hacia atrás y se abre a los dos lados. Cuelga de cadenas de huesos («Melena0_0»… por la espalda y «Frente0_0»… ante cada hombro) que mueve src/melena.ts (`PELO_DAN`).
Shen se genera con blender/funcionario.py: su cara de unos 50 años y su barba, en blender/veterano.py; el moño, el gorro y el pelo tirante con canas, en blender/tocado.py; la ropa y lo que lleva colgado, en blender/toga.py:
  blender -b --python blender/funcionario.py -- --glb public/modelos/funcionario.glb
Lleva las manos juntas dentro de las mangas, también cuando ande, pero puede separarlas: `brazos.separa` (src/brazos.ts) lleva los brazos de «Reposo» a la animación «Separadas» y la tela, que cae dos veces, pasa de una caída a la otra (`_apoyo`). Por eso son dos mangas de verdad, nunca una sola pieza; con las manos juntas, los antebrazos no se dibujan, y solo gesticula con ellos si están sueltos. Aún no está preparado para andar. Sus pelos del nacimiento salen de la piel, cortos y hacia atrás, sobre una sombra pintada (`sombra`, en blender/rostro.py): si las tiras acaban en punta en la frente, parece un flequillo. De lejos las canas se funden en el tono del pelo (`CANAS_LEJOS`, en src/figura.ts): si no, salen a puntitos. El pañuelo (`panuelo`, en blender/toga.py) se lee como una sola tela: dos cabos cruzados (`cabos`) y la vuelta, que los envuelve y nace justo de su filo (`unir`). Sus pliegues no se dibujan: salen de una tira de tela más ancha que su sitio (`arrugar`); dibujados, parecía cartón. El cuello negro lleva una orilla lisa por dentro y baja en una sola curva (`tensar`): si copia el cuerpo, hace una ese. Su boca se mide en `CARAS` (src/boca.ts) con la línea «BOCA» que escribe funcionario.py: sube = 1.6083 - y, adelanta = 0.1543 - z, estrecha = 0.0231 / comisura. Su piel, seca y arrugada, es `CURTIDA` (src/figura.ts). blender/rostro.py, barba.py, vestuario.py, ropa.py y animacion.py los comparte con Dan y Yun: tras tocarlos, comprobar que ellos no cambian.
El palacio copia el nº 1 de Xianyang (Qin), según los planos de excavación y la reconstrucción de Yang Hongxun: terraza en L de 4,9 m con galerías alrededor, salón principal arriba, cuartos y porches abajo, y un puente entre dos mitades. Son hipótesis los tejados, el puente y la mitad este, que es la oeste en espejo.
Las columnas se reparten a mano en `COLUMNAS` (src/plano.ts) para que ninguna caiga ante una puerta o una escalera.
En src/plano.ts las medidas van en `u` (hacia el este) y `v` (hacia el norte) desde la esquina de la terraza. Solo se modela y se ilumina la mitad oeste (`mitad`); src/escena.ts añade la otra reflejada.
El bronce, el friso de las vigas, las tejas, los ladrillos, los peldaños, la piedra y los suelos los dibuja blender/texturas/pinturas.py, y los murales del salón, blender/texturas/murales.py (cuatro escenas propias con el tema de los hallados en el palacio nº 3); las imágenes de OpenAI solo sirven de ambiente.
El salón son dos pisos, como en la sección publicada: el de abajo con la columna central y, a 8,9 m, otro abierto hasta la armadura del tejado, con balcón al sur; se sube por una rampa de 17° entre dos paredes con candiles (`rampa` y `pisoAlto`, en src/plano.ts; `armadura` y `rampa`, en blender/palacio.py).
El escenario se hace por pasos, con visto bueno entre uno y otro: 1, las dos mitades por fuera, con terraza y puente (hecho); 2, el salón por dentro: los dos pisos y la rampa con murales, muebles y lámparas (hecho, falta el visto bueno); 3, el terreno: camino hundido y suelo (hecho), árboles, campos de mijo, río y montañas (hechos, falta el visto bueno del río y las montañas). Los muebles (esteras, mesas bajas, dosel, cortinas, campanas y cítara; sin sillas) se colocan en `muebles`, en src/plano.ts, y se modelan en blender/palacio.py. Los demás cuartos están cerrados.
También están hechos el palacio con materiales y la luz (parte de la fase 2). La luz
indirecta va calculada en public/modelos/palacio-luz.webp, así que tras cambiar
src/plano.ts o blender/palacio.py hay que volver a generarlo todo:
  node blender/plano.mjs
  blender -b --python blender/palacio.py -- --salida public/modelos --muestras 160
La luz de las personas está en src/luz.ts (rebotes fotografiados en cada sitio, foco con sombra y
llamas del salón) y los efectos de imagen (sombras de contacto, resplandor, viñeta) en src/acabado.ts; cómo responden la piel y el pelo a la luz, en src/vivo.ts; los rayos de sol por las puertas y el polvo, en
src/rayos.ts; los reflejos de la laca y los metales, en src/lustre.ts;
la calidad es la misma en móvil y PC, y solo baja la resolución si va lento; src/nitidez.ts la recupera en cuanto puede (el interruptor «Medir» del botón de ajustes, src/ajustes.ts, enseña en pantalla fps, resolución, gráfica y qué voz habla; también vale `?medir`). El borde de las sombras del sol es propio (`bordeLiso`, en src/escena.ts): el de serie deja un punteado.
Los muebles del salón van en un grupo aparte (`muebles`) que solo se dibuja cerca. Sobre las escaleras de los porches no hay techo plano, se ve el tejado (`abierto`, en src/plano.ts): si no, la protagonista se quedaba atrapada arriba.
El joystick táctil (src/joystick.ts) está fijo en su esquina: poco es andar, mucho es correr, y el resto de la pantalla mueve la cámara.
La carga está en src/carga.ts (descargas a la vez con reintentos, tanto por ciento, errores en pantalla y modo
compatible, `?compatible`: WebGL y resolución 1; solo si se elige, y con un letrero en el juego); arranca en src/inicio.ts, antes de que llegue el resto del juego.
La pintura de la carga (public/intro, vertical y horizontal, de estilo Qing) la hizo OpenAI a partir de capturas; el 春秋, a pincel, también es suyo y se estampó aparte.
El juego se instala como app (public/app.webmanifest); sus iconos, en public/icono, también son de OpenAI.
El sol y MAPA_ESCALA deben valer lo mismo en blender/palacio.py y src/escena.ts.
La forma del suelo está en src/terreno.ts (camino hundido de 3,3 m con caballones y rodadas, desniveles del patio, foso al sur en vez de muro): la usan las colisiones y la cámara, el patio y el camino de blender/palacio.py, y el campo y la hierba seca que dibuja src/campo.ts. El camino va entero, sin espejo. El campo toma su luz de un punto del patio, para que no se note la junta; `TONO` y `DIBUJO` deben cuadrar con blender/palacio.py.
Al sur se sale andando por el camino, sin verja: el campo se pisa hasta el agua y hasta x = ±122 (`limitar`, en src/terreno.ts), y el mijo se aparta a su paso (`paso`, en src/campo.ts). El río Wei y los montes Qinling, que van con la cámara, están en src/fondo.ts. En el campo la sombra del sol se estira hasta el río (`seguirSombra`, en src/escena.ts).
También se juega con mando de consola, por USB o Bluetooth (src/mando.ts): palanca izquierda, andar y correr; derecha, cámara; L2 y R2, zoom; ✕, hablar; Options, los ajustes.
El joystick mira qué dedos hay de verdad en la pantalla (`seguirDedos`, en src/entrada.ts): el iPhone a veces pierde el aviso de dedo levantado y se quedaba pillado.
Los árboles (sófora, sauce y ciprés) los hace crecer blender/arboles.py; sus hojas y cortezas las dibuja antes blender/texturas/hojas.py (public/modelos/hojas.webp). Se colocan en `arboles`, en src/plano.ts, y su luz y su viento están en src/arboles.ts. El color de sus vértices no es un color: rojo, luz del cielo; verde, tono; azul, cuánto los mueve el viento. Hay dos formas de cada especie, con versión sencilla («-lejos») a más de 42 m; los corros del campo usan solo la sencilla. Las hojas acortan su normal (`HOJAS_NORMAL`, en src/acabado.ts) para que las sombras de contacto no ennegrezcan la copa. Al sur del foso, campos de mijo maduro y hierba alta en láminas (`crearMies`, en src/campo.ts, con public/modelos/mies.webp); en la orilla de este lado, matas de verdad, porque desde arriba las láminas se notan:
  blender -b --python blender/arboles.py -- --salida public/modelos
Cada push a main publica la web en https://dgalreina.github.io/palacio-zhou/.
