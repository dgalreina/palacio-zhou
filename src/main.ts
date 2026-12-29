import * as THREE from 'three/webgpu';
import { crearAcabado } from './acabado';
import { Ajustes } from './ajustes';
import { podarArboles } from './arboles';
import { alta, aPosta, elegirCalidad, movil, noPudo, renunciar, vigilarCalidad } from './calidad';
import { CamaraOrbital } from './camara';
import { paso } from './campo';
import { mandarFallo } from './caja';
import { Charlas } from './charla';
import { abrir, anunciar, avanzar, compatible, fallar, romper } from './carga';
import { Encuentro } from './encuentro';
import { iniciarEntrada, leerMando } from './entrada';
import { CAPA_SOL, claridadEn, crearEscena, guardarMuebles, seguirSombra, SOL_DESDE_DENTRO, SOL_FUERZA } from './escena';
import { Jugadora } from './jugadora';
import { aligerar } from './ligero';
import { lustrar } from './lustre';
import { Luces } from './luz';
import { cargarCon, soltarDescompresor } from './modelos';
import { Mozos } from './mozos';
import { Nitidez } from './nitidez';
import { Personaje } from './personaje';
import { Rayos } from './rayos';
import { anotar, contarProgramas, informe, medir, paso as acabaPaso } from './registro';
import { INICIO, personajes, piezas, porteadores, rodeo } from './plano';
import { Ronda } from './ronda';
import { Rutas } from './rutas';
import { Vida } from './vida';

vigilarCalidad();
const renderer = new THREE.WebGPURenderer({ antialias: true, powerPreference: 'high-performance', forceWebGL: compatible });
/** En alta se dibuja con más puntos de los que tiene la pantalla: pelo, tejas y hojas dejan de parpadear. Como mucho, los de un 4K. */
const PUNTOS = 8.3e6;
const sobrada = Math.min(window.devicePixelRatio * 1.5, Math.max(1, Math.sqrt(PUNTOS / (window.innerWidth * window.innerHeight))));
const nitidez = new Nitidez(renderer, alta ? sobrada : Math.min(window.devicePixelRatio, compatible ? 1 : 2));
if (alta && !aPosta) nitidez.alAhogarse = () => anunciar('Va lento · pasar a calidad normal', () => elegirCalidad('normal'), 30);
renderer.shadowMap.enabled = true;
renderer.toneMapping = THREE.ACESFilmicToneMapping;

/** Exposición al sol y bajo techo: se adapta al entrar, como el ojo. */
const EXPOSICION = { patio: 0.74, salon: 1.7 };
document.body.appendChild(renderer.domElement);
iniciarEntrada(renderer.domElement);

const alPerderse = renderer.onDeviceLost;
renderer.onDeviceLost = (info) => {
  alPerderse.call(renderer, info);
  renderer.setAnimationLoop(null);
  if (alta) renunciar();
  romper(new Error(`${info.api}: ${info.message}`), 'La tarjeta gráfica se ha parado, seguramente por falta de memoria. Vuelve a intentarlo y, si se repite, cierra otras páginas o prueba el modo compatible.');
};
const alFallar = renderer.onError;
renderer.onError = (info) => {
  alFallar.call(renderer, info);
  const { type, message } = info as unknown as { type: string; message: string };
  fallar(new Error(`${type}: ${message}`), 'La tarjeta gráfica ha dado un error.');
};
await renderer.init().catch((error) => {
  fallar(error, 'Este navegador no puede mostrar gráficos 3D. Prueba a abrir la página en Safari o Chrome.');
  throw error;
});
cargarCon(renderer);
contarProgramas((renderer.backend as unknown as { device?: GPUDevice }).device, movil ? 1 : 4);

const { escena, lista: palacio } = crearEscena();
const sol = escena.getObjectByName('sol') as THREE.DirectionalLight;
const luces = new Luces(escena);
const rutas = new Rutas([...piezas, ...rodeo]);
/** Dan está arriba, en el salón: llega cuando ya se juega. */
const dan = new Personaje(personajes[0], luces, rutas, !compatible);
const gente = [dan, ...personajes.slice(1).map((puesto) => new Personaje(puesto, luces, rutas))];
/** Los del palanquín. */
const mozos = porteadores.map((puesto) => new Personaje(puesto, luces, rutas));
const todos = [...gente, ...mozos];
for (const { grupo } of todos) escena.add(grupo);
const charlas = new Charlas();
/** En el orden de `todos`. */
const tratos = todos.map((p, i) => charlas.con([...personajes, ...porteadores][i].quien, p.grupo.position));
const vida = new Vida(gente[0], tratos[0], piezas);
/** Lo que hace cada uno, en el orden de `gente`: Dan va a su aire y Shen hace su ronda. */
const ronda = new Ronda(gente[1], tratos[1], rutas, piezas);
const vidas = [vida, ronda];
for (const p of todos) p.caminante.otros = todos.filter((q) => q !== p).map((q) => q.grupo.position);
const bloques = [...piezas, ...todos.map((p) => p.caminante.bloque)];
const jugadora = new Jugadora(bloques, luces);
jugadora.grupo.position.copy(INICIO);
jugadora.grupo.rotation.y = Math.PI;
escena.add(jugadora.grupo);
const encuentro = new Encuentro(charlas, gente[0], gente[1], vida, ronda, tratos[0], tratos[1], jugadora.grupo.position, piezas, mozos);
const palanquin = new Mozos(charlas, mozos, tratos.slice(gente.length), gente.map((persona, i) => ({ quien: personajes[i].quien, persona })), jugadora.grupo.position, piezas, ronda, tratos[1], gente[1]);
const camara = new CamaraOrbital(bloques);
const ajustes = new Ajustes(renderer, nitidez, charlas, vida, ronda, palanquin);
const rayos = new Rayos(escena);
const acabado = crearAcabado(renderer, escena, camara.camara, rayos);

function ajustarTamano() {
  renderer.setSize(window.innerWidth, window.innerHeight);
  camara.ajustarTamano(window.innerWidth, window.innerHeight);
}
window.addEventListener('resize', ajustarTamano);
ajustarTamano();

// Solo en desarrollo: permite comprobar el juego desde la consola y las pruebas.
if (import.meta.env.DEV) Object.assign(window, { juego: { jugadora, camara, renderer, piezas: bloques, gente, mozos, palanquin, charlas, charla: tratos[0], vida, ronda, encuentro, informe, listos: () => ligeros } });

/** Deja que la página se dibuje: así la barra avanza entre un paso pesado y otro. */
const respiro = () => new Promise<void>((sigue) => requestAnimationFrame(() => setTimeout(sigue)));

/** Espera a que la tarjeta gráfica acabe lo que tiene encargado: dibujar solo se lo encarga. */
async function graficaLibre() {
  const { device, gl } = renderer.backend as unknown as { device?: GPUDevice; gl?: WebGL2RenderingContext };
  if (device) return Promise.race([device.queue.onSubmittedWorkDone(), new Promise<void>((sigue) => setTimeout(sigue, 30_000))]);
  const aviso = gl?.fenceSync(gl.SYNC_GPU_COMMANDS_COMPLETE, 0);
  if (!gl || !aviso) return;
  gl.flush();
  const tope = performance.now() + 30_000;
  while (gl.clientWaitSync(aviso, 0, 0) === gl.TIMEOUT_EXPIRED && performance.now() < tope) await respiro();
  gl.deleteSync(aviso);
}

/** Cuántas cosas nuevas se dibujan de golpe durante la carga. Con WebGPU solo falta la sombra de cada una. */
const TANDA = 4;

/** Lo que se dibuja cada vez: primero nada, que ya prepara los efectos de imagen; luego lo quieto, por sitios, y al final las personas, pieza a pieza. */
function tandas() {
  const conWebGPU = !!(renderer.backend as unknown as { device?: GPUDevice }).device;
  const sitios = new Map<THREE.Object3D, THREE.Object3D[]>();
  const sueltas: THREE.Object3D[] = [];
  for (const raiz of escena.children) {
    raiz.traverseVisible((o) => {
      if (!(o instanceof THREE.Mesh)) return;
      if (!conWebGPU || o instanceof THREE.SkinnedMesh) sueltas.push(o);
      else if (!sitios.get(raiz)?.push(o)) sitios.set(raiz, [o]);
    });
  }
  const lista = [[], ...sitios.values()];
  for (let i = 0; i < sueltas.length; i += TANDA) lista.push(sueltas.slice(i, i + TANDA));
  return lista;
}

/** Dibuja una vez todo el palacio, también lo que no se ve, para que nada aparezca tarde ni dé tirones. */
async function prepararTodo() {
  await Promise.all([palacio, jugadora.lista, ...todos.map((p) => p.lista)]);
  if (!dan.ausente) soltarDescompresor();
  acabaPaso('abrir modelos', 'luces');
  const personas = [jugadora.grupo, ...todos.map((p) => p.grupo)];
  for (const p of personas) p.visible = false;
  avanzar(0.62, 'Encendiendo las lámparas');
  await respiro();
  await luces.fotografiar(renderer, respiro);
  acabaPaso('luces', 'materiales');
  avanzar(0.68, 'Tejiendo sedas y puliendo la laca');
  lustrar(escena, luces.fotos);
  for (const p of personas) p.visible = true;
  escena.traverse((o) => o.layers.enable(CAPA_SOL));
  for (const p of todos) p.grupo.traverse((o) => o.layers.disable(CAPA_SOL));
  const ocultables: THREE.Object3D[] = [];
  escena.traverse((o) => {
    if (o.frustumCulled) ocultables.push(o);
    o.frustumCulled = false;
  });
  camara.actualizar(jugadora.grupo.position, 0);
  await respiro();
  await acabado.preparar((parte) => avanzar(0.68 + 0.2 * parte));
  acabaPaso('materiales', 'sombras');
  avanzar(0.88, 'Colocando a la corte');
  ronda.recibirla(jugadora.grupo.position);
  await respiro();
  // La primera vez que se dibuja cada cosa cuesta: de pocas en pocas, la página no se queda parada.
  const lista = tandas();
  for (const m of lista.flat()) m.visible = false;
  for (const [i, tanda] of lista.entries()) {
    for (const m of tanda) m.visible = true;
    await medir('Primer dibujo, con sombras', () => acabado.render());
    await medir('Esperar a la gráfica', graficaLibre);
    avanzar(0.88 + (0.06 * (i + 1)) / lista.length);
    await respiro();
  }
  acabaPaso('sombras', 'primeros fotogramas');
  avanzar(0.94, 'Abriendo las puertas');
  await respiro();
  for (const o of ocultables) o.frustumCulled = true;
}
await prepararTodo();

/** Lo que la gráfica prepara mientras se juega. */
const enCamino = new Set<Promise<unknown>>();
/**
 * Con el juego en marcha, lo nuevo no se dibuja hasta que la gráfica tiene listo su programa, en vez de parar la imagen para
 * esperarlo. Three.js ya sabe hacerlo con los materiales; con las sombras hay que pedírselo.
 */
function sinParar() {
  const { _pipelines: programas } = renderer as unknown as { _pipelines: { getForRender(que: unknown, promesas?: Promise<unknown>[] | null): unknown } };
  const pedir = programas.getForRender;
  programas.getForRender = (que, promesas = null) => {
    if (promesas) return pedir.call(programas, que, promesas);
    const suyas: Promise<unknown>[] = [];
    const programa = pedir.call(programas, que, suyas);
    for (const p of suyas) enCamino.add(p.finally(() => enCamino.delete(p)));
    return programa;
  };
}

/** Se calculan una vez para cada uno. */
async function versionesLigeras(de: Personaje[]) {
  const listas = (renderer as unknown as { _attributes: { delete(lista: THREE.BufferAttribute): void } })._attributes;
  await medir('Versiones ligeras', () => aligerar(de.map((p) => p.grupo), (lista) => listas.delete(lista)));
}

/** El peor fotograma mientras llega Dan, y cuántos se han notado. */
let tirones: { peor: number; cuantos: number } | undefined;

async function traerADan() {
  sinParar();
  tirones = { peor: 0, cuantos: 0 };
  await medir('Traer a Dan', async () => {
    await dan.traer();
    soltarDescompresor();
    dan.grupo.visible = true;
    const materiales = acabado.preparar(() => {}, dan.grupo);
    dan.grupo.visible = false;
    await materiales;
    // Un par de fotogramas para que pida también sus sombras.
    dan.calienta = true;
    for (let i = 0; i < 3; i++) await respiro();
    dan.calienta = false;
    while (enCamino.size) await Promise.all(enCamino);
  });
  anotar(`Dan ya está · ${tirones.cuantos} tirones, el peor`, tirones.peor);
  tirones = undefined;
  danListo = true;
}
let danListo = false;
/** Ya no queda nada por traer. */
let ligeros = false;
const montes = escena.getObjectByName('montes')!;

/**
 * La pantalla de carga se queda hasta que el juego se mueve de verdad: la primera vez, la
 * tarjeta gráfica sigue preparándose después de dibujar, y se vería todo en negro.
 */
const FLUIDAS = 4;
const ESPERA_MAXIMA = 40_000;
const empieza = performance.now();
let seguidas = 0;
let ultima = empieza;
function abrirPuertas() {
  const ahora = performance.now();
  seguidas = ahora - ultima < 200 ? seguidas + 1 : 0;
  ultima = ahora;
  avanzar(0.94 + 0.015 * seguidas);
  if (seguidas < FLUIDAS && ahora - empieza < ESPERA_MAXIMA) return;
  abrir();
  // Primero las versiones ligeras de los que ya están: así va más suelto mientras llega él.
  void versionesLigeras(todos.filter((p) => p !== dan || !dan.ausente))
    .then(() => (dan.ausente ? traerADan() : undefined))
    .then(() => versionesLigeras([dan]))
    .then(() => (ligeros = true))
    .catch((error) => mandarFallo(error)); // Sin ellas, o sin él, se puede jugar.
  if (noPudo) anunciar('La calidad alta era demasiado para este aparato · vuelve la normal', () => {}, 8);
  cargando = false;
}
let cargando = true;

/** Un fotograma más largo que esto se nota, en segundos. */
const TIRON = 0.2;

const vista = new THREE.Frustum();
const proyeccion = new THREE.Matrix4();
const reloj = new THREE.Timer();
renderer.setAnimationLoop(() => {
  reloj.update();
  // Tope para que una pausa larga (pestaña oculta) no provoque un salto.
  const dt = Math.min(reloj.getDelta(), 0.1);
  if (tirones && !document.hidden) {
    tirones.peor = Math.max(tirones.peor, reloj.getDelta());
    if (reloj.getDelta() > TIRON) tirones.cuantos++;
  }
  if (danListo && dan.ausente) dan.llegar(jugadora.grupo.position);
  leerMando(dt);
  if (!cargando) {
    nitidez.medir(reloj.getDelta());
    charlas.actualizar(jugadora.grupo.position, dt, jugadora.enMarcha);
    encuentro.actualizar(dt);
    for (const v of vidas) if (v !== vida || !dan.ausente) v.actualizar(dt, jugadora);
    palanquin.actualizar(dt, jugadora);
  }
  // Mientras él anda no hay cara a cara: la cámara la sigue a ella.
  const enCara = charlas.enCara;
  const interlocutor = enCara && !todos[tratos.indexOf(enCara)].caminante.andando ? enCara.sitio : undefined;
  jugadora.actualizar(camara.giro, dt, interlocutor);
  camara.actualizar(jugadora.grupo.position, dt, interlocutor, interlocutor && charlas.corro(enCara!).filter((c) => c !== enCara).map((c) => c.sitio));
  camara.camara.updateMatrixWorld();
  proyeccion.multiplyMatrices(camara.camara.projectionMatrix, camara.camara.matrixWorldInverse);
  vista.setFromProjectionMatrix(proyeccion, camara.camara.coordinateSystem);
  todos.forEach((p, i) => {
    p.mirarDesde(camara.camara, vista);
    p.actualizar(jugadora.grupo.position, dt, vidas[i] ? vidas[i].animo() : palanquin.animo(i - vidas.length));
  });
  jugadora.iluminar(claridadEn(jugadora.grupo.position), dt);
  // Se mide donde está la cámara, que es lo que se ve.
  const sombra = THREE.MathUtils.clamp((1 - claridadEn(camara.camara.position)) / 0.55, 0, 1);
  // Si ella está bajo techo y la cámara al sol, el ojo la mira a ella. Y al norte del palacio nunca da el sol.
  const ella = 0.7 * THREE.MathUtils.clamp((1 - claridadEn(jugadora.grupo.position)) / 0.55, 0, 1);
  const umbria = 0.5 * THREE.MathUtils.smoothstep(-camara.camara.position.z, 49, 54);
  const pedida = THREE.MathUtils.lerp(EXPOSICION.patio, EXPOSICION.salon, Math.max(sombra, ella, umbria));
  renderer.toneMappingExposure = THREE.MathUtils.damp(renderer.toneMappingExposure, pedida, 2.5, dt);
  sol.intensity = THREE.MathUtils.damp(sol.intensity, THREE.MathUtils.lerp(SOL_FUERZA, SOL_DESDE_DENTRO, sombra), 2.5, dt);
  jugadora.mostrar(camara.cercania > 0.9);
  luces.actualizar(jugadora.grupo.position, claridadEn(jugadora.grupo.position), dt);
  rayos.actualizar(camara.camara.position);
  guardarMuebles(escena, camara.camara.position);
  podarArboles(escena, camara.camara.position);
  seguirSombra(sol, jugadora.grupo.position.z);
  paso.value.copy(jugadora.grupo.position);
  montes.position.set(camara.camara.position.x, camara.camara.position.y - 2, camara.camara.position.z);
  acabado.render();
  ajustes.actualizar(reloj.getDelta()); // Después de dibujar, que es cuando se sabe cuánto se ha dibujado.
  if (cargando) abrirPuertas();
});
