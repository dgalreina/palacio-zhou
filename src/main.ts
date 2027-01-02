import * as THREE from 'three/webgpu';
import { crearAcabado } from './acabado';
import { Ajustes } from './ajustes';
import { Andas } from './andas';
import { Salida } from './salida';
import { podarArboles } from './arboles';
import { alta, aPosta, elegirCalidad, movil, noPudo, renunciar, vigilarCalidad } from './calidad';
import { CamaraOrbital } from './camara';
import { Citara } from './citara';
import { Charlas } from './charla';
import { abrir, anunciar, avanzar, ceder, compatible, fallar, romper } from './carga';
import { Encuentro } from './encuentro';
import { dondeEsta } from './estancias';
import { aquietar, iniciarEntrada, leerMando } from './entrada';
import { Clepsidra } from './clepsidra';
import { ADORNOS_CUARTO, ADORNOS_DESPACHO, CAPA_CUARTO, CAPA_SOL, claridadEn, crearEscena, guardarMuebles, moverSol, ponerBruma, seguirSombra, sombraLejana } from './escena';
import { moverAstros } from './fondo';
import { brilla, EMPIEZA, EMPIEZA_EL_DIA, HORA, pedida, ponerHora, repasarMapas } from './hora';
import { ponerCama } from './figura';
import { Jugadora } from './jugadora';
import { lustrar } from './lustre';
import { Luces } from './luz';
import { dentro, dentroDelDespacho, dibujarSinTapar } from './maqueta';
import { cargarCon, soltarDescompresor } from './modelos';
import { Mozos } from './mozos';
import { Nitidez } from './nitidez';
import { Personaje } from './personaje';
import { Rayos } from './rayos';
import { contarProgramas, informe, medir, paso as acabaPaso } from './registro';
import { delDia, PRISA, PUESTA } from './momentos';
import { Furen } from './furen';
import { CUARTO, DESPACHO, enCuarto, escaleras, INICIO, figurantes, personajes, piezas, porteadores, rodeo } from './plano';
import { compartir, traida } from './partida';
import { apuntar, porDondeIba, type Gente } from './regreso';
import { Testigos } from './vistos';
import { Reloj } from './reloj';
import { Ronda } from './ronda';
import { Rutas } from './rutas';
import { ponerSentarse } from './sentarla';
import { Sueno } from './sueno';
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
const rutas = new Rutas([...piezas, ...rodeo], escaleras);
const gente = personajes.map((puesto) => new Personaje(puesto, luces, rutas));
/** Los del palanquín. */
const mozos = porteadores.map((puesto) => new Personaje(puesto, luces, rutas));
const todos = [...gente, ...mozos];
/** La furen, que va aparte: no hace ronda ni va con nadie (src/furen.ts). */
const quietos = figurantes.map((puesto) => new Personaje(puesto, luces, rutas));
for (const { grupo, cosas } of [...todos, ...quietos]) escena.add(grupo, cosas);
await traida; // Lo que recuerdan se lee al crearlos.
const charlas = new Charlas();
/** En el orden de `todos`. */
const tratos = todos.map((p, i) => charlas.con([...personajes, ...porteadores][i].quien, p.grupo.position));
const iba = pedida ? undefined : porDondeIba();
const reloj = new Reloj(iba?.minuto ?? EMPIEZA, charlas.altavoz);
const laHora = () => reloj.hora;
const vida = new Vida(gente[0], tratos[0], piezas, laHora);
/** Lo que hace cada uno, en el orden de `gente`: Dan va a su aire y Shen hace su ronda. */
const ronda = new Ronda(gente[1], tratos[1], rutas, piezas, laHora);
const vidas = [vida, ronda];
const furen = new Furen(quietos[0], charlas, laHora);
for (const p of todos) p.caminante.otros = [...todos.filter((q) => q !== p), ...quietos].map((q) => q.grupo.position);
const bloques = [...piezas, ...[...todos, ...quietos].map((p) => p.caminante.bloque)];
const jugadora = new Jugadora(bloques, luces);
jugadora.grupo.position.copy(INICIO);
jugadora.grupo.rotation.y = Math.PI;
escena.add(jugadora.grupo);
furen.ella = jugadora.grupo.position;
const encuentro = new Encuentro(charlas, gente[0], gente[1], vida, ronda, tratos[0], tratos[1], jugadora.grupo.position, piezas, mozos, furen, quietos[0]);
const palanquin = new Mozos(charlas, mozos, tratos.slice(gente.length), gente.map((persona, i) => ({ quien: personajes[i].quien, persona })), jugadora.grupo.position, piezas, ronda, tratos[1], gente[1]);
const andas = new Andas([mozos[0], mozos[1]]);
bloques.push(andas.bloque);
void palacio.then(() => andas.traer(escena.getObjectByName('palanquin')!));
const salida = new Salida(andas, palanquin, ronda, gente[1], [mozos[0], mozos[1]], tratos[1], [tratos[2], tratos[3]], jugadora.grupo.position, () => [0, 1].map((i) => escena.getObjectByName(`hoja-sur-${i}`)!), laHora);
/** Quién ha visto hoy a quién, y dónde (src/vistos.ts). */
const testigos = new Testigos([...todos.map((persona, i) => ({ quien: [...personajes, ...porteadores][i].quien, persona })), { quien: 'miying' as const, persona: quietos[0] }], jugadora.grupo, piezas, laHora);
if (iba?.gente?.vistos) testigos.retomar(iba.gente.vistos);
charlas.hora = (quien) => ({ hora: reloj.hora, idos: salida.fuera, enSuCuarto: enCuarto(jugadora.grupo.position), furen: furen.aLaVista(), deYun: testigos.ve(quien, 'yun') ? dondeEsta(jugadora.grupo.position) : undefined, visto: testigos.de(quien) });
const camara = new CamaraOrbital(bloques);
const ajustes = new Ajustes(renderer, nitidez, charlas, vida, ronda, palanquin);
const citara = new Citara(escena, renderer.domElement, camara.camara, charlas.altavoz);
const rayos = new Rayos(escena);
const acabado = crearAcabado(renderer, escena, camara.camara, rayos);

function ajustarTamano() {
  renderer.setSize(window.innerWidth, window.innerHeight);
  camara.ajustarTamano(window.innerWidth, window.innerHeight);
}
window.addEventListener('resize', ajustarTamano);
ajustarTamano();

// Solo en desarrollo: permite comprobar el juego desde la consola y las pruebas.
if (import.meta.env.DEV) Object.assign(window, { juego: { testigos, furen, jugadora, camara, citara, renderer, piezas: bloques, gente, quietos, mozos, palanquin, andas, salida, charlas, charla: tratos[0], vida, ronda, encuentro, reloj, informe } });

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
  const [cielo] = await Promise.all([palacio, jugadora.lista, ...[...todos, ...quietos].map((p) => p.lista)]);
  // Antes que nada: src/lustre.ts tiene que pulirla como a los demás muebles.
  const clepsidra = new Clepsidra(escena.getObjectByName('muebles')!, charlas.altavoz);
  ponerHora(reloj.minuto);
  for (const cual of ['entero', 'tibio'] as const) cielo.repintar(renderer, cual);
  soltarDescompresor();
  acabaPaso('abrir modelos', 'luces');
  avanzar(0.62, 'Encendiendo las lámparas');
  await respiro();
  await luces.fotografiar(renderer, personas, respiro);
  acabaPaso('luces', 'materiales');
  avanzar(0.68, 'Tejiendo sedas y puliendo la laca');
  lustrar(escena, luces.fotos);
  escena.traverse((o) => o.layers.enable(CAPA_SOL));
  for (const p of [...todos, ...quietos]) p.grupo.traverse((o) => o.layers.disable(CAPA_SOL));
  // Lo de dentro del cuarto de Yun está bajo techo: el sol no lo dibuja otra vez.
  for (const cual of [...ADORNOS_CUARTO, ...ADORNOS_DESPACHO]) escena.getObjectByName(cual)?.traverse((o) => o.layers.disable(CAPA_SOL));
  for (const g of personas) g.traverse((o) => o.layers.enable(CAPA_CUARTO));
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
  await respiro();
  // La primera vez que se dibuja cada cosa cuesta: de pocas en pocas, la página no se queda parada.
  const lista = tandas();
  for (const m of lista.flat()) m.visible = false;
  for (const [i, tanda] of lista.entries()) {
    for (const m of tanda) m.visible = true;
    luces.refrescar(); // Las del salón también: si no, se preparaban al llegar allí, con el juego parado.
    await medir('Primer dibujo, con sombras', () => acabado.render());
    await medir('Esperar a la gráfica', graficaLibre);
    avanzar(0.88 + (0.06 * (i + 1)) / lista.length);
    await respiro();
  }
  sombraLejana(renderer, sol, escena, camara.camara);
  acabaPaso('sombras', 'primeros fotogramas');
  avanzar(0.94, 'Abriendo las puertas');
  await respiro();
  for (const o of ocultables) o.frustumCulled = true;
  return { cielo, clepsidra };
}
const personas = [jugadora.grupo, ...[...todos, ...quietos].map((p) => p.grupo)];
const { cielo, clepsidra } = await prepararTodo();
/** Lo que se aleja la cámara en su cuarto, y desde dónde la mira al despertar: del lado por el que entra el sol, con la cama detrás. */
const EN_SU_CUARTO = 3.4;
/** El despacho de Shen es más grande. */
const EN_EL_DESPACHO = 4.4;
const DE_FRENTE = 0.5;
/** Desde dónde la mira en la cama: por delante y algo por encima, bajo el faldón del dosel. */
{
  const { x0, x1, z0, z1 } = CUARTO.muebles.find((m) => m.que === 'cama')!;
  ponerCama(x0, x1, z0, z1, CUARTO.y0 + 0.455);
}
const EN_LA_CAMA = { ojo: new THREE.Vector3(), mira: new THREE.Vector3() };
/** En una pantalla alargada no cabe entera: de la cabeza a las manos. */
function mirarLaCama() {
  const { x, z } = CUARTO.alPie;
  const alargada = window.innerWidth < window.innerHeight;
  EN_LA_CAMA.ojo.set(x + (alargada ? 0 : 0.35), CUARTO.y0 + (alargada ? 1.85 : 1.7), z + 0.75);
  EN_LA_CAMA.mira.set(x - (alargada ? 0.36 : 0.2), CUARTO.y0 + (alargada ? 0.72 : 0.62), z - 0.9);
  return EN_LA_CAMA;
}
// Después de prepararlo todo desde la entrada: así la carga es siempre la misma.
if (iba) {
  jugadora.grupo.position.set(iba.x, iba.y, iba.z);
  jugadora.grupo.rotation.y = iba.rumbo;
  camara.saltar(iba.giro);
} else despertar();
/** La partida nueva, y cada mañana, empiezan en su cuarto, dormida en su cama. */
function despertar() {
  jugadora.levantarse(true);
  jugadora.grupo.position.y = CUARTO.y0;
  jugadora.tumbar(CUARTO.alPie);
  camara.tope = EN_SU_CUARTO;
  camara.suelo = CUARTO.y0;
  camara.saltar(DE_FRENTE, mirarLaCama());
}
/** Cada uno, con lo que hacía al cerrar el juego. Si lo guardado ya no vale, donde le toque a esa hora. */
function retomar({ dan, shen, mozos, viaje }: Gente) {
  try {
    vida.retomar(dan);
    if (viaje) salida.retomar(viaje);
    else if (shen) ronda.retomar(shen);
    if (!viaje) palanquin.retomar(mozos);
    return !!(viaje || shen);
  } catch (error) {
    console.warn('No se ha podido retomar la partida', error);
    return false;
  }
}
if (!iba?.gente || !retomar(iba.gente)) salida.situar(!iba && !pedida);
if (iba?.gente?.furen) furen.retomar(iba.gente.furen);
else furen.situar();
const apunte = apuntar(() => {
  const { position: p, rotation } = jugadora.grupo;
  return { minuto: reloj.hora, x: p.x, y: p.y, z: p.z, rumbo: rotation.y, giro: camara.giro, gente: { dan: vida.guardar(), shen: ronda.guardar(), mozos: palanquin.guardar(), viaje: salida.guardar(), furen: furen.guardar(), vistos: testigos.guardar() } };
});
// Después de `apuntar`: al cerrar, primero se apunta y luego se manda.
compartir(() => {
  apunte.parar();
  renderer.setAnimationLoop(null);
  charlas.callar();
  ceder();
});

/** Lo que refleja la luz de la hora y no puede rehacerse entero en cada fotograma: un poco cada vez, por turno. Una vuelta son catorce. */
const RETOQUES = [
  () => cielo.repintar(renderer, 'entero'),
  () => cielo.repintar(renderer, 'tibio'),
  ...(['patio', 'aqui'] as const).flatMap((sitio) => [0, 1, 2, 3, 4, 5].map((cara) => () => luces.retocar(renderer, personas, sitio, cara))),
];
/** Segundos entre uno y otro: con el reloj deprisa, más a menudo. */
const CADA = PRISA > 1 ? 0.2 : 0.5;
if (import.meta.env.DEV) Object.assign((window as unknown as { juego: object }).juego, { ponerseAlDia: () => { sombraLejana(renderer, sol, escena, camara.camara); for (const r of RETOQUES) r(); } });
let retoque = 0;
let paraRetocar = 0;
/** El día avanza: mueve el sol y cambia la luz. */
function pasarHora(dt: number) {
  reloj.actualizar(dt);
  ponerHora(reloj.minuto);
  repasarMapas(escena);
  moverSol(sol);
  ponerBruma(escena);
  moverAstros(montes);
  clepsidra.actualizar(reloj.minuto, jugadora.grupo.position, dt);
  if ((paraRetocar -= dt) > 0) return;
  paraRetocar = CADA;
  // Los dos a la vez, no: cada uno en su fotograma.
  if (retoque % 2) sombraLejana(renderer, sol, escena, camara.camara);
  RETOQUES[retoque++ % RETOQUES.length]();
}
const montes = escena.getObjectByName('montes')!;

/** La cítara es de laca oscura: al acercarse a tocarla, el ojo se abre. */
const DE_CERCA = 1.9;
/** Y en la cama, a la sombra del dosel, un poco. */
const EN_PENUMBRA = 1.35;
/** A esta distancia de uno de sus cojines, el del tocador o el de la cítara, puede sentarse. */
const CERCA_DEL_COJIN = 1.3;
const elCojin = () => {
  const { x, y, z } = jugadora.grupo.position;
  if (Math.abs(y - CUARTO.y0) > 1) return undefined;
  const lejos = (a: { x: number; z: number }) => Math.hypot(x - a.x, z - a.z);
  const cerca = CUARTO.asientos.reduce((a, b) => (lejos(b) < lejos(a) ? b : a));
  return lejos(cerca) < CERCA_DEL_COJIN ? cerca : undefined;
};
const sentarse = ponerSentarse(
  () => {
    const cojin = !jugadora.enElSuelo && charlas.hueco && !sueno.enMarcha ? elCojin() : undefined;
    return cojin && (cojin.toca ? 'Tocar' : 'Sentarse');
  },
  () => jugadora.sentarse(elCojin()!),
);

const sueno = new Sueno({
  hora: laHora,
  hastaLaCama: () => {
    const { x, y, z } = jugadora.grupo.position;
    return Math.abs(y - CUARTO.y0) < 1 ? Math.hypot(x - CUARTO.cama.x, z - CUARTO.cama.z) : Infinity;
  },
  hablando: () => !charlas.hueco,
  despedir: async () => {
    const con = charlas.enCara ?? (vida.conElla ? tratos[0] : undefined);
    charlas.callar();
    if (con && con.sitio.distanceTo(jugadora.grupo.position) < 6) await con.tomarLaPalabra('a-dormir');
  },
  quieta: (si) => {
    aquietar(si);
    charlas.duerme = si;
    if (si) charlas.callar();
  },
  acostar: () => jugadora.sentarse(CUARTO.alPie),
  sigue: () => jugadora.enLoDeDormir,
  dormida: () => jugadora.dormida,
  levantar: () => jugadora.levantarse(),
  enLaCama: () => jugadora.enElSuelo,
  *amanecer() {
    yield () => {
      charlas.pasaLaNoche(reloj.amanecer(EMPIEZA_EL_DIA) / PRISA);
      despertar();
      vida.amanecer();
      salida.amanecer();
      furen.situar();
      testigos.olvidar();
      pasarHora(0);
      apunte.guardar();
    };
    // La luz de la mañana, entera antes de que se vea.
    for (const retoque of RETOQUES) yield retoque;
    yield () => sombraLejana(renderer, sol, escena, camara.camara);
  },
});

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
  if (noPudo) anunciar('La calidad alta era demasiado para este aparato · vuelve la normal', () => {}, 8);
  cargando = false;
  if (jugadora.enLoDeDormir) setTimeout(() => jugadora.levantarse(), 1500); // Que dé tiempo a verla dormida.
}
let cargando = true;

const vista = new THREE.Frustum();
const proyeccion = new THREE.Matrix4();
/** Cada cuánto le repiten que se quite, en segundos. */
const REPITE = 9;
const esperas = todos.map(() => 0);
const cronometro = new THREE.Timer();
renderer.setAnimationLoop(() => {
  cronometro.update();
  // Tope para que una pausa larga (pestaña oculta) no provoque un salto.
  const dt = Math.min(cronometro.getDelta(), 0.1);
  leerMando(dt);
  if (!cargando) {
    sueno.actualizar(dt);
    sentarse();
    charlas.actualizar(jugadora.grupo.position, dt, jugadora.enMarcha);
  }
  if (!cargando && !sueno.aOscuras) {
    nitidez.medir(cronometro.getDelta());
    encuentro.actualizar(dt);
    for (const v of vidas) v.actualizar(dt, jugadora);
    palanquin.actualizar(dt, jugadora);
    salida.actualizar(dt);
    furen.actualizar(dt);
    testigos.actualizar(dt);
    pasarHora(dt);
    apunte.seguir(dt);
  }
  // Mientras él anda no hay cara a cara: la cámara la sigue a ella.
  const enCara = charlas.enCara;
  const interlocutor = enCara && !(salida.enMarcha && enCara !== tratos[0]) && !(todos[tratos.indexOf(enCara)] ?? quietos[0]).caminante.andando ? enCara.sitio : undefined;
  jugadora.actualizar(camara.giro, dt, interlocutor);
  const enCasa = dentro(jugadora.grupo.position);
  citara.actualizar(dt, jugadora.anteLaCitara && !sueno.enMarcha);
  camara.fija = citara.tocando ? citara : jugadora.acostandose ? mirarLaCama() : undefined;
  const conShen = dentroDelDespacho(jugadora.grupo.position);
  camara.tope = enCasa ? EN_SU_CUARTO : conShen ? EN_EL_DESPACHO : Infinity;
  camara.suelo = enCasa ? CUARTO.y0 : conShen ? DESPACHO.y0 : undefined;
  camara.actualizar(jugadora.mirada, dt, interlocutor, interlocutor && charlas.corro(enCara!).filter((c) => c !== enCara).map((c) => c.sitio));
  camara.camara.updateMatrixWorld();
  proyeccion.multiplyMatrices(camara.camara.projectionMatrix, camara.camara.matrixWorldInverse);
  vista.setFromProjectionMatrix(proyeccion, camara.camara.coordinateSystem);
  todos.forEach((p, i) => {
    p.mirarDesde(camara.camara, vista);
    p.actualizar(jugadora.grupo.position, dt, vidas[i] ? vidas[i].animo() : palanquin.animo(i - vidas.length));
  });
  for (const p of quietos) {
    p.mirarDesde(camara.camara, vista);
    p.actualizar(jugadora.grupo.position, dt, furen.animo());
  }
  // A quien no puede seguir porque ella está en medio, que se lo diga.
  todos.forEach((p, i) => {
    esperas[i] = p.caminante.estorbado ? esperas[i]! - dt : 0;
    if (p.caminante.estorbado && esperas[i]! <= 0) {
      esperas[i] = REPITE;
      void tratos[i]!.pedirPaso();
    }
  });
  jugadora.iluminar(claridadEn(jugadora.grupo.position), dt);
  // Se mide donde está la cámara, que es lo que se ve.
  const sombra = THREE.MathUtils.clamp((1 - claridadEn(enCasa ? jugadora.grupo.position : camara.camara.position)) / 0.55, 0, 1);
  // Si ella está bajo techo y la cámara al sol, el ojo la mira a ella. Y al norte del palacio nunca da el sol.
  const ella = 0.7 * THREE.MathUtils.clamp((1 - claridadEn(jugadora.grupo.position)) / 0.55, 0, 1);
  const umbria = 0.5 * THREE.MathUtils.smoothstep(-camara.camara.position.z, 49, 54);
  // Exposición al sol y bajo techo: se adapta al entrar, como el ojo.
  const { patio, salon } = HORA.exposicion;
  const pedida = THREE.MathUtils.lerp(patio, salon, Math.max(sombra, ella, umbria)) * (citara.tocando ? DE_CERCA : jugadora.acostandose && delDia(laHora()) < PUESTA ? EN_PENUMBRA : 1);
  renderer.toneMappingExposure = THREE.MathUtils.damp(renderer.toneMappingExposure, pedida, 2.5, dt);
  sol.intensity = THREE.MathUtils.damp(sol.intensity, THREE.MathUtils.lerp(HORA.fuerza, HORA.dentro, sombra) * brilla, 2.5, dt);
  jugadora.mostrar(camara.cercania > 0.9 || camara.fijandose);
  luces.actualizar(jugadora.grupo.position, claridadEn(jugadora.grupo.position), dt);
  rayos.actualizar(camara.camara.position);
  guardarMuebles(escena, camara.camara.position, jugadora.grupo.position);
  podarArboles(escena, camara.camara.position);
  seguirSombra(sol, jugadora.grupo.position);
  montes.position.set(camara.camara.position.x, camara.camara.position.y - 2, camara.camara.position.z);
  dibujarSinTapar(jugadora.grupo.position, camara.camara.position, () => acabado.render());
  ajustes.actualizar(cronometro.getDelta()); // Después de dibujar, que es cuando se sabe cuánto se ha dibujado.
  if (cargando) abrirPuertas();
});
