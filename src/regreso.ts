// Si el móvil cierra el juego mientras se está en otra aplicación, al volver se sigue a la misma hora y en el mismo sitio.

const DONDE = 'por-donde-iba';
/** Pasado este rato, en milisegundos, se empieza de nuevo por la mañana. */
const CADUCA = 30 * 60_000;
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
}

const CAMPOS = ['minuto', 'x', 'y', 'z', 'rumbo', 'giro'] as const;

/** Por dónde iba, si fue hace poco. */
export function porDondeIba(): Sitio | undefined {
  try {
    const algo = JSON.parse(localStorage.getItem(DONDE) ?? '{}') as Sitio & { cuando: number };
    const hace = Date.now() - algo.cuando;
    if (hace >= 0 && hace < CADUCA && CAMPOS.every((c) => Number.isFinite(algo[c]))) return algo;
  } catch {
    // Sin poder leerlo, se empieza de nuevo.
  }
  return undefined;
}

/** Va apuntando por dónde va. Devuelve lo que hay que llamar en cada fotograma. */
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
  document.addEventListener('visibilitychange', () => document.hidden && guardar());
  return (dt: number) => {
    if ((resta -= dt) <= 0) guardar();
  };
}
