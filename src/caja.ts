/**
 * La caja negra: manda al servidor, sobre la marcha, por dónde va el juego. Si el móvil lo cierra de golpe, por falta de memoria,
 * ya no puede avisar de nada: lo último que mandó dice dónde fue. Solo datos técnicos, nunca lo que se habla.
 */
import { estado, sacarRenglones } from './registro';

const SERVIDOR: string = import.meta.env.VITE_CHARLA ?? (new URLSearchParams(location.search).has('registros') ? '/api/charla' : '');
/** Cada cuánto manda, en segundos: cargando, recién abierto, que es cuando se cerraba, y después. */
const CADA = { cargando: 3, estreno: 5, jugando: 60 };
const ESTRENO = 120;

const visita = Math.random().toString(36).slice(2, 10);
let n = 0;
let ultimo = 0;
let desdeAbierto = 0;
let calidad = '';
let grafica = '';
let fps = 0;

/** Lo que solo sabe el juego ya montado. */
export function contarCaja(algo: { calidad?: string; grafica?: string; fps?: number }) {
  calidad = algo.calidad ?? calidad;
  grafica = algo.grafica ?? grafica;
  fps = algo.fps ?? fps;
}

export function mandar(motivo: string) {
  if (!SERVIDOR || n > 400) return;
  ultimo = performance.now() / 1000;
  const cuerpo = {
    visita,
    n: n++,
    motivo,
    version: __VERSION__,
    ...estado(),
    renglones: sacarRenglones(),
    calidad,
    grafica,
    fps,
    // El aparato y la pantalla, una vez: no cambian.
    ...(n === 1 && { aparato: navigator.userAgent, pantalla: `${innerWidth}x${innerHeight}@${devicePixelRatio}` }),
  };
  fetch(SERVIDOR, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ registro: cuerpo }), keepalive: true }).catch(() => {});
}

/** Lo que va mal ya jugando. Un error de lectura puede llevar dentro un trozo de lo leído: de esos, solo el nombre. */
export function mandarFallo(error: unknown) {
  mandar(`fallo: ${error instanceof SyntaxError ? error.name : String(error).slice(0, 180)}`);
}

export function encenderCaja() {
  if (!SERVIDOR) return;
  mandar('abre');
  setInterval(() => {
    if (document.hidden) return;
    const t = performance.now() / 1000;
    const jugando = estado().momento === 'jugando';
    if (jugando && !desdeAbierto) {
      desdeAbierto = t;
      return mandar('ya se juega');
    }
    const cada = !jugando ? CADA.cargando : t - desdeAbierto < ESTRENO ? CADA.estreno : CADA.jugando;
    if (t - ultimo >= cada) mandar('sigue');
  }, 1000);
  document.addEventListener('visibilitychange', () => mandar(document.hidden ? 'se esconde' : 'vuelve'));
  // Si se cierra bien, se sabe: lo que acabe sin esto es que lo ha matado el aparato.
  window.addEventListener('pagehide', () => mandar('se cierra bien'));
}
