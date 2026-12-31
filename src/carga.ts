/**
 * La pantalla de carga: descarga todo a la vez, dice qué está haciendo y por qué tanto por
 * ciento va, y si algo falla lo enseña en vez de quedarse parada.
 */
import { alta } from './calidad';
import { encenderCaja, mandar, mandarFallo } from './caja';
import { acabar, anotar, avisarPasos, bajado, empezarA, paso as acabaPaso, porDonde } from './registro';

/** La luz de cada palacio en cada momento del día. La de la tarde no lleva apellido. */
const LUCES = (['palacio', 'palacio2', 'palacio3', 'palacio5'] as const).flatMap((cual) => [`${cual}-luz.webp`, `${cual}-luz-manana.webp`, `${cual}-luz-atardecer.webp`, `${cual}-luz-noche.webp`] as const);
/** El cuarto de Yun, lo mismo en las dos calidades, con más o menos detalle. */
export const CUARTO = alta ? 'cuarto-alta' : 'cuarto';
/** El despacho de Shen, igual. */
export const DESPACHO = alta ? 'despacho-alta' : 'despacho';
const MODELOS = ['palacio.glb', 'yun.glb', 'yun-sentada.bin', 'yun-cama.bin', 'principe.glb', 'principe-pliegues.webp', 'funcionario.glb', 'palanquin.glb', 'douzi.glb', 'shitou.glb', 'miying.glb', 'arboles.glb', 'hojas.webp', 'cielo-velo.webp', 'palacio2.glb', 'palacio3.glb', 'palacio5.glb', ...LUCES, `${CUARTO}.glb`, `${CUARTO}-luz.webp`, `${CUARTO}-luz-manana.webp`, `${CUARTO}-luz-atardecer.webp`, `${CUARTO}-luz-noche.webp`, `${DESPACHO}.glb`, `${DESPACHO}-luz.webp`, `${DESPACHO}-luz-manana.webp`, `${DESPACHO}-luz-atardecer.webp`, `${DESPACHO}-luz-noche.webp`] as const;
export type Archivo = (typeof MODELOS)[number];

/** Parte de la barra que se lleva la descarga. */
const DESCARGA = 0.6;
/** Sin recibir nada durante este tiempo, se vuelve a pedir el archivo. */
const SILENCIO = 20_000;
const INTENTOS = 3;
/** Sin avanzar durante este tiempo, se avisa y se ofrece otra salida. */
const PACIENCIA = 30_000;
/** Se apunta por dónde va la carga: si el móvil cierra la página, al volver se sabe. */
const MARCA = 'palacio-zhou:carga';
const MARCA_VALE = 10 * 60_000;

const $ = <T extends HTMLElement>(id: string) => document.getElementById(id) as T;
const pantalla = $('carga');
const barra = $<HTMLProgressElement>('barra');

const direccion = new URLSearchParams(location.search);
const cortada = leerMarca();
/** Modo compatible: con WebGL y menos resolución. Solo si se pide con su botón. */
export const compatible = direccion.has('compatible');

let paso = 'Descargando el palacio';
let abierta = false;
/** Fallo del que no se vuelve: la pantalla se queda puesta. */
let rota = false;
let vigia = 0;
/** Mientras trabaja la gráfica se apunta cada segundo por dónde va. */
let apuntando = 0;

function leerMarca(): string | null {
  try {
    const { paso, hora } = JSON.parse(localStorage.getItem(MARCA) ?? '{}');
    return paso && Date.now() - hora < MARCA_VALE ? paso : null;
  } catch {
    return null; // Navegación privada, sin almacén.
  }
}

function marcar(valor: string | null) {
  try {
    if (valor) localStorage.setItem(MARCA, JSON.stringify({ paso: valor, hora: Date.now() }));
    else localStorage.removeItem(MARCA);
  } catch {
    // Sin almacén no se apunta, y ya está.
  }
}

/** Avanza la barra, que nunca va hacia atrás, y dice qué se está haciendo. */
export function avanzar(hasta: number, texto = paso, detalle = '') {
  if (abierta || rota) return;
  if (texto !== paso) {
    // Desde aquí trabaja la gráfica: es donde un móvil justo se cierra.
    marcar(texto);
    clearInterval(apuntando);
    apuntando = window.setInterval(() => marcar(`${texto} (${porDonde()})`), 1000);
  }
  if (texto !== paso) empezarA(texto);
  paso = texto;
  barra.value = Math.max(barra.value, hasta);
  $('fase').textContent = `${paso}…`;
  $('tanto').textContent = `${Math.floor(barra.value * 100)} %`;
  $('detalle').textContent = detalle;
  vigilar();
}

function vigilar() {
  clearTimeout(vigia);
  vigia = window.setTimeout(() => {
    avisar('Está tardando más de lo normal. Puedes esperar un poco más o probar el modo compatible.', `Paso: ${paso}`);
  }, PACIENCIA);
}

function avisar(mensaje: string, tecnico: string) {
  if (abierta && !rota) return;
  $('mensaje').textContent = mensaje;
  $('tecnico').textContent = `${tecnico}\n${navigator.userAgent}`;
  $('fallo').hidden = false;
}

const visto = new Set<unknown>();
/** Enseña un error. Si aun así el juego consigue abrirse, el aviso se va con la pantalla. */
export function fallar(error: unknown, mensaje = 'Algo ha fallado al abrir el juego.') {
  if (visto.has(error) || rota) return;
  visto.add(error);
  console.error(mensaje, error);
  mandarFallo(error);
  clearTimeout(vigia);
  const causa = error instanceof Error ? `${error.name}: ${error.message}` : String(error);
  avisar(mensaje, `Paso: ${paso}\n${causa}`);
}

/** Lo mismo, pero el juego ya no puede seguir. Si estaba abierto, vuelve la pantalla con el aviso. */
export function romper(error: Error, mensaje: string) {
  if (rota) return;
  visto.add(error);
  rota = true;
  mandar('se cae la gráfica');
  clearTimeout(vigia);
  if (abierta) $('marcha').hidden = $('panel').hidden = true;
  pantalla.hidden = false;
  pantalla.classList.remove('abierta');
  avisar(mensaje, `Paso: ${abierta ? 'jugando' : paso}\n${error.message}`);
}

/** La partida se ha seguido en otro aparato: aquí se para, hasta que se quiera traerla. */
export function ceder() {
  const aviso = document.createElement('button');
  aviso.id = 'ajena';
  aviso.type = 'button';
  aviso.innerHTML = '<span>La partida sigue en otro aparato</span><b>Seguir aquí</b>';
  aviso.onclick = () => location.reload();
  document.body.append(aviso);
}

export function abrir() {
  if (rota) return;
  abierta = true;
  acabar();
  clearInterval(apuntando);
  clearTimeout(vigia);
  marcar(null);
  pantalla.classList.add('abierta');
  setTimeout(() => {
    pantalla.hidden = !rota;
    pantalla.querySelector('picture')?.remove(); // La pintura ya no hace falta, y ocupa memoria.
  }, 1600); // Cuando acaba de desvanecerse.
  if (!compatible) return;
  anunciar('Modo compatible · volver al normal', () => {
    direccion.delete('compatible');
    location.href = `${location.pathname}?${direccion}`;
  });
}

/** Un letrero arriba que hace algo al tocarlo. Con `segundos`, se va solo. */
export function anunciar(texto: string, alTocar: () => void, segundos?: number) {
  document.getElementById('modo')?.remove();
  const letrero = document.createElement('button');
  letrero.id = 'modo';
  letrero.type = 'button';
  letrero.textContent = texto;
  letrero.onclick = () => {
    letrero.remove();
    alTocar();
  };
  document.body.append(letrero);
  if (segundos) setTimeout(() => letrero.remove(), segundos * 1000);
}

// --- Descargas ----------------------------------------------------------------

const recibido = new Map<Archivo, number>();
const total = MODELOS.reduce((suma, m) => suma + __PESOS__[m], 0);
const megas = (bytes: number) => (bytes / 1e6).toFixed(1).replace('.', ',');

function contar(archivo: Archivo, bytes: number) {
  recibido.set(archivo, Math.min(bytes, __PESOS__[archivo]));
  const llevo = [...recibido.values()].reduce((a, b) => a + b, 0);
  if (paso === 'Descargando el palacio') avanzar((DESCARGA * llevo) / total, paso, `${megas(llevo)} de ${megas(total)} MB`);
  if (llevo === total && paso === 'Descargando el palacio') {
    acabaPaso('bajar', 'abrir modelos');
    avanzar(DESCARGA, 'Levantando los salones');
  }
}

const direccionDe = (archivo: Archivo) => `${import.meta.env.BASE_URL}modelos/${archivo}`;

async function intentar(archivo: Archivo): Promise<Blob> {
  const corte = new AbortController();
  let silencio = 0;
  const escuchar = () => {
    clearTimeout(silencio);
    silencio = window.setTimeout(() => corte.abort(), SILENCIO);
  };
  try {
    escuchar();
    const respuesta = await fetch(direccionDe(archivo), { signal: corte.signal });
    if (!respuesta.ok) throw new Error(`${archivo}: el servidor responde ${respuesta.status}`);
    if (!respuesta.body) return await respuesta.blob();
    const lector = respuesta.body.getReader();
    const trozos: Uint8Array<ArrayBuffer>[] = [];
    let bytes = 0;
    for (;;) {
      const { done, value } = await lector.read();
      if (done) break;
      escuchar();
      trozos.push(value);
      contar(archivo, (bytes += value.length));
    }
    return new Blob(trozos);
  } finally {
    clearTimeout(silencio);
  }
}

async function descargar(archivo: Archivo): Promise<Blob> {
  const desde = performance.now();
  for (let intento = 1; ; intento++) {
    try {
      const datos = await intentar(archivo);
      bajado(archivo, direccionDe(archivo), datos.size, desde);
      contar(archivo, __PESOS__[archivo]);
      return datos;
    } catch (error) {
      anotar(`Se ha cortado ${archivo} (intento ${intento}): ${error}`);
      if (intento === INTENTOS) {
        const final = new Error(`${archivo}: ${error}`);
        fallar(final, 'No se ha podido descargar el juego. Comprueba la conexión y vuelve a intentarlo.');
        throw final;
      }
      await new Promise((sigue) => setTimeout(sigue, 1000 * intento));
    }
  }
}

const descargas = new Map<Archivo, Promise<Blob>>();
/** El archivo, que se está bajando desde que se abrió la página. */
export const archivo = (nombre: Archivo) => descargas.get(nombre)!;

// --- Arranque -----------------------------------------------------------------

/** Empieza a cargar. Si la última vez se cortó, antes pregunta cómo seguir, y devuelve false. */
export function empezar(): boolean {
  avisarPasos(() => mandar('paso'));
  encenderCaja();
  window.addEventListener('error', (e) => e.message && fallar(e.error ?? e.message));
  window.addEventListener('unhandledrejection', (e) => fallar(e.reason));
  $('reintentar').onclick = () => {
    marcar(null);
    location.reload();
  };
  $('compatible').onclick = () => {
    marcar(null);
    direccion.set('compatible', '');
    location.search = direccion.toString();
  };
  $('compatible').hidden = compatible;
  if (cortada) {
    $('marcha').hidden = $('panel').hidden = true;
    avisar(`La última vez la carga se quedó a medias.${compatible ? '' : ' Puedes volver a intentarlo o probar el modo compatible.'}`, `Paso: ${cortada}`);
    return false;
  }
  avanzar(0);
  empezarA('Bajando los archivos');
  for (const m of MODELOS) {
    const descarga = descargar(m);
    descarga.catch(() => {}); // Ya se ha enseñado; quien lo espera también se entera.
    descargas.set(m, descarga);
  }
  return true;
}
