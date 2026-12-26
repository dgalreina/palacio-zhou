/**
 * La calidad de la imagen. La normal es la misma en todas partes; la alta suma rebotes de luz, reflejos en vivo, sombras
 * más finas y más resolución. En un ordenador viene puesta y en un móvil no, pero se puede cambiar en los ajustes.
 */
export type Calidad = 'normal' | 'alta';

const ELEGIDA = 'calidad';
/** Mientras se juega en alta queda apuntado: si el móvil cierra la página de golpe, al volver se sabe. */
const EN_MARCHA = 'calidad-en-marcha';

function leer(que: string) {
  try {
    return localStorage.getItem(que);
  } catch {
    return null; // Sin almacén, lo que toque por el aparato.
  }
}

function apuntar(que: string, valor: string | null) {
  try {
    if (valor === null) localStorage.removeItem(que);
    else localStorage.setItem(que, valor);
  } catch {
    // Dura lo que la partida.
  }
}

/** Un móvil o una tableta: solo dedos, sin ratón. */
const soloDedos = matchMedia('(pointer: coarse)').matches && !matchMedia('(any-pointer: fine)').matches;
const direccion = new URLSearchParams(location.search);
const pedida = direccion.get('calidad');
/** La última vez, en alta, el aparato cerró el juego: se vuelve a la normal. */
export const noPudo = leer(EN_MARCHA) !== null;
if (noPudo) {
  apuntar(EN_MARCHA, null);
  apuntar(ELEGIDA, 'normal');
}
const elegida = pedida ?? leer(ELEGIDA);
/** Si la ha elegido quien juega, no se le propone cambiarla. */
export const aPosta = elegida !== null;
export const alta = !direccion.has('compatible') && (elegida ?? (soloDedos ? 'normal' : 'alta')) === 'alta';

/** Cambiarla obliga a cargar otra vez: cambian los materiales de todo el palacio. */
export function elegirCalidad(calidad: Calidad) {
  apuntar(ELEGIDA, calidad);
  direccion.delete('calidad');
  const nueva = direccion.toString();
  if (location.search.slice(1) === nueva) location.reload();
  else location.search = nueva;
}

/** La gráfica se ha parado: a la próxima, la normal. */
export const renunciar = () => apuntar(ELEGIDA, 'normal');

/** Desde que empieza a cargar. Al salir o al esconder la página no hay nada que temer. */
export function vigilarCalidad() {
  if (!alta) return;
  const marcar = () => apuntar(EN_MARCHA, document.hidden ? null : '1');
  marcar();
  document.addEventListener('visibilitychange', marcar);
  window.addEventListener('pagehide', () => apuntar(EN_MARCHA, null));
}
