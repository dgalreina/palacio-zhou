import { CAJONES, type Cajones, type RespuestaPartida } from '../servidor/partida.ts';

// La partida es la misma en todos los aparatos: al abrir se trae la última, y mientras se juega se va mandando lo que cambia.

/** En desarrollo, solo con `?partida`: si no, las pruebas se seguirían unas a otras. */
const SERVIDOR: string = import.meta.env.VITE_CHARLA ?? (new URLSearchParams(location.search).has('partida') ? '/api/charla' : '');
/** La última sesión de este aparato: si es también la última de la partida, nadie más ha jugado desde entonces. */
const MIA = 'partida-sesion';
/** Lo que había aquí antes de traer la primera vez la de otro aparato, por si acaso. */
const DE_ANTES = 'partida-de-antes';
/** Segundos entre un envío y otro. */
const CADA = 12;
/** Milisegundos que se espera al abrir; sin conexión, se sigue con lo de este aparato. */
const ESPERA = 6000;
/** Lo más que deja mandar el navegador cuando la página se está cerrando. */
const AL_CERRAR = 55_000;

const sesion = crypto.randomUUID();
let estado: 'sola' | 'mia' | 'ajena' = 'sola';
/** Lo último que ya tiene el servidor. */
let subido: Cajones = {};
let mandando = false;
let alPerderla = () => {};

async function pedir(partida: object, signal?: AbortSignal, keepalive = false): Promise<RespuestaPartida> {
  const respuesta = await fetch(SERVIDOR, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ partida }), signal, keepalive });
  if (!respuesta.ok) throw new Error(`Partida: ${respuesta.status}`);
  return JSON.parse((await respuesta.text()).split('\n')[0]!) as RespuestaPartida;
}

function perder() {
  if (estado === 'ajena') return;
  estado = 'ajena';
  alPerderla();
}

/** Lo que ha cambiado desde el último envío. */
function cambios() {
  const nuevos: Cajones = {};
  for (const cajon of CAJONES) {
    const valor = localStorage.getItem(cajon);
    if (valor !== null && valor !== subido[cajon]) nuevos[cajon] = valor;
  }
  return nuevos;
}

/** Trae la partida antes de que nadie lea lo guardado. Nunca falla: si no se puede, se juega con lo de aquí. */
async function abrir() {
  if (!SERVIDOR) return;
  try {
    const mia = localStorage.getItem(MIA);
    const llega = await pedir({ abre: sesion }, AbortSignal.timeout(ESPERA));
    if (!('cajones' in llega)) return;
    const { antes, cajones } = llega;
    subido = cajones;
    // Si nadie ha jugado en otro sitio, lo de aquí es lo último, también lo que no llegó a mandarse.
    if (antes && antes !== mia) {
      if (!mia) localStorage.setItem(DE_ANTES, JSON.stringify(cambios()));
      for (const cajon of CAJONES) {
        if (cajones[cajon] === undefined) localStorage.removeItem(cajon);
        else localStorage.setItem(cajon, cajones[cajon]);
      }
    }
    localStorage.setItem(MIA, sesion);
    estado = 'mia';
  } catch {
    // Sin conexión o sin almacén: ya se intentará.
  }
}

/** Sin conexión al abrir: la toma ahora, pero solo si nadie ha jugado en otro aparato. */
async function reintentar(): Promise<boolean> {
  const llega = await pedir({ abre: sesion, si: localStorage.getItem(MIA) ?? '' });
  if (!('cajones' in llega)) {
    perder();
    return false;
  }
  subido = llega.cajones;
  localStorage.setItem(MIA, sesion);
  estado = 'mia';
  return true;
}

async function mandar(cerrando = false) {
  if (!SERVIDOR || estado === 'ajena' || (mandando && !cerrando)) return;
  mandando = true;
  try {
    if (estado === 'sola') {
      if (cerrando || !(await reintentar())) return;
    }
    let guarda = cambios();
    if (cerrando && JSON.stringify(guarda).length > AL_CERRAR) guarda = Object.fromEntries(Object.entries(guarda).filter(([cajon]) => cajon === 'por-donde-iba'));
    const llega = await pedir({ sesion, guarda }, undefined, cerrando);
    if ('ajena' in llega) perder();
    else subido = { ...subido, ...guarda };
  } catch {
    // Se queda aquí guardado, y se manda a la próxima.
  } finally {
    mandando = false;
  }
}

/** Se pide nada más empezar a cargar: el juego la espera antes de colocar a nadie. */
export const traida = abrir();

/** `alAbrirseEnOtro`: la partida sigue en otro aparato, y aquí ya no se puede guardar. */
export function compartir(alAbrirseEnOtro: () => void) {
  alPerderla = alAbrirseEnOtro;
  if (!SERVIDOR) return;
  setInterval(() => !document.hidden && void mandar(), CADA * 1000);
  // Al volver, lo primero es saber si se ha seguido en otro aparato.
  document.addEventListener('visibilitychange', () => void mandar(document.hidden));
}
