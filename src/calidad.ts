/**
 * La calidad de la imagen. La normal es la misma en todas partes; la alta suma rebotes de luz, reflejos en vivo, sombras
 * más finas y más resolución. En un ordenador viene puesta. En un móvil no puede con ella: siempre se entra en la normal y,
 * si se pide la alta en los ajustes, dura solo esa visita.
 */
export type Calidad = 'normal' | 'alta';

/** No es «calidad»: ahí un cierre de golpe dejaba la normal para siempre, como si se hubiera elegido. */
const ELEGIDA = 'calidad-elegida';
/** Mientras se juega en alta queda apuntado: si el aparato cierra la página de golpe, al volver se sabe. */
const EN_MARCHA = 'calidad-en-marcha';
/** Las veces seguidas que la alta ha acabado mal. Una suelta puede ser un apagón o un tirón de la gráfica. */
const FALLOS = 'calidad-fallos';
const DEMASIADOS = 3;
/** Cada cuánto se renueva la marca, en milisegundos. */
const LATIDO = 3000;

/** Un móvil o una tableta. Algunos dicen que tienen ratón (por el lápiz) y el iPad se hace pasar por un Mac: por eso no basta con mirar los dedos. */
export const movil = matchMedia('(pointer: coarse)').matches || /Android|iPhone|iPad|iPod|Mobile/i.test(navigator.userAgent) || (/Mac/.test(navigator.userAgent) && navigator.maxTouchPoints > 1);

function leer(almacen: 'local' | 'session', que: string) {
  try {
    return window[`${almacen}Storage`].getItem(que);
  } catch {
    return null; // Sin almacén, lo que toque por el aparato.
  }
}

function apuntar(almacen: 'local' | 'session', que: string, valor: string | null) {
  try {
    if (valor === null) window[`${almacen}Storage`].removeItem(que);
    else window[`${almacen}Storage`].setItem(que, valor);
  } catch {
    // Dura lo que la partida.
  }
}

let fallida = false;
/** La alta ha acabado mal: lo que queda de visita, la normal. */
export function renunciar() {
  fallida = true;
  apuntar('local', EN_MARCHA, null);
  apuntar('local', FALLOS, String(Number(leer('local', FALLOS)) + 1));
  apuntar('session', ELEGIDA, 'normal');
}

const direccion = new URLSearchParams(location.search);
const pedida = direccion.get('calidad');
/** La última vez, en alta, el aparato cerró el juego: se vuelve a la normal. */
const marca = leer('local', EN_MARCHA);
/** En un ordenador, si la marca es de ahora mismo, es que sigue abierto en otra ventana. Un móvil, en cambio, recarga la página en cuanto la cierra. */
const enOtraVentana = !movil && Math.abs(Date.now() - Number(marca)) < LATIDO * 5;
export const noPudo = marca !== null && !enOtraVentana;
if (noPudo) renunciar();
/** Lo elegido se recuerda siempre en un ordenador y solo durante la visita en un móvil. */
const elegida = pedida ?? leer('session', ELEGIDA) ?? (movil ? null : leer('local', ELEGIDA));
const puede = !movil && Number(leer('local', FALLOS)) < DEMASIADOS;
/** Si la ha elegido quien juega, no se le propone cambiarla. */
export const aPosta = elegida !== null;
export const alta = !direccion.has('compatible') && (elegida ?? (puede ? 'alta' : 'normal')) === 'alta';

/** Cambiarla obliga a cargar otra vez: cambian los materiales de todo el palacio. */
export function elegirCalidad(calidad: Calidad) {
  apuntar('session', ELEGIDA, calidad);
  if (!movil) apuntar('local', ELEGIDA, calidad);
  apuntar('local', FALLOS, null);
  apuntar('local', EN_MARCHA, null);
  direccion.delete('calidad');
  const nueva = direccion.toString();
  if (location.search.slice(1) === nueva) location.reload();
  else location.search = nueva;
}

/** Desde que empieza a cargar. Al salir o al esconder la página no hay nada que temer. */
export function vigilarCalidad() {
  if (!alta) return;
  const marcar = () => apuntar('local', EN_MARCHA, document.hidden || fallida ? null : String(Date.now()));
  marcar();
  const late = window.setInterval(marcar, LATIDO);
  document.addEventListener('visibilitychange', marcar);
  window.addEventListener('pagehide', () => {
    clearInterval(late);
    apuntar('local', EN_MARCHA, null);
    // Ha jugado un rato y se va por su pie: los fallos de antes ya no cuentan.
    if (!fallida && performance.now() > BUEN_RATO) apuntar('local', FALLOS, null);
  });
}
/** En milisegundos. */
const BUEN_RATO = 120_000;
