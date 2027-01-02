import type { FurenGuardada } from './furen';
import type { MozoGuardado } from './mozos';
import type { RondaGuardada } from './ronda';
import type { ViajeGuardado } from './salida';
import type { VistosGuardados } from './vistos';
import type { VidaGuardada } from './vida';

// Al volver se sigue a la misma hora, y cada uno donde estaba y con lo que hacía. Mientras el juego está cerrado, el tiempo no pasa.

const DONDE = 'por-donde-iba';
/** Cada cuánto se apunta, en segundos, por si lo cierran sin avisar. */
const CADA = 5;

interface Sitio {
  minuto: number;
  x: number;
  y: number;
  z: number;
  /** Hacia dónde mira ella, y la cámara. */
  rumbo: number;
  giro: number;
  /** Los demás. Lo guardado antes del 29-12-2026 no lo lleva. */
  gente?: Gente;
}
export interface Gente {
  dan: VidaGuardada;
  shen?: RondaGuardada;
  mozos: MozoGuardado[];
  viaje?: ViajeGuardado;
  /** Lo guardado antes del 1-1-2027 no la lleva. */
  furen?: FurenGuardada;
  vistos?: VistosGuardados;
}

const CAMPOS = ['minuto', 'x', 'y', 'z', 'rumbo', 'giro'] as const;

/** Por dónde iba, si fue hace poco. */
export function porDondeIba(): Sitio | undefined {
  try {
    const algo = JSON.parse(localStorage.getItem(DONDE) ?? '{}') as Sitio;
    if (CAMPOS.every((c) => Number.isFinite(algo[c]))) return algo;
  } catch {
    // Sin poder leerlo, se empieza de nuevo.
  }
  return undefined;
}

/** Va apuntando por dónde va. `seguir`, en cada fotograma; `parar`, cuando la partida sigue en otro aparato. */
export function apuntar(ahora: () => Sitio) {
  let resta = CADA;
  const guardar = () => {
    resta = CADA;
    try {
      localStorage.setItem(DONDE, JSON.stringify({ ...ahora(), cuando: Date.now() }));
    } catch {
      // Sin sitio donde guardarlo, no se recuerda.
    }
  };
  let parado = false;
  document.addEventListener('visibilitychange', () => document.hidden && !parado && guardar());
  const seguir = (dt: number) => {
    if ((resta -= dt) <= 0) guardar();
  };
  return { seguir, guardar: () => !parado && guardar(), parar: () => (parado = true) };
}
