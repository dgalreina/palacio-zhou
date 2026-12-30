import { Joystick } from './joystick';
import { Mando, type Pulsador } from './mando';

// Teclado, ratón, pantalla táctil y mando de consola. El resto del juego solo lee el estado.
const PIXELES_POR_PASO_DE_ZOOM = 30;

const teclas = new Set<string>();
const joystick = new Joystick();
const mando = new Mando();
/** Punteros que están moviendo la cámara (ratón o dedos), con su última posición. */
const arrastres = new Map<number, { x: number; y: number }>();
let giroX = 0;
let giroY = 0;
let zoom = 0;

const pulsada = (...codigos: string[]) => (codigos.some((c) => teclas.has(c)) ? 1 : 0);

function separacionDedos() {
  const [a, b] = [...arrastres.values()];
  return Math.hypot(a.x - b.x, a.y - b.y);
}

function moverArrastre(e: PointerEvent) {
  const punto = arrastres.get(e.pointerId);
  if (!punto) return;
  const pellizco = arrastres.size === 2;
  const antes = pellizco ? separacionDedos() : 0;
  const dx = e.clientX - punto.x;
  const dy = e.clientY - punto.y;
  punto.x = e.clientX;
  punto.y = e.clientY;
  if (pellizco) {
    zoom += (antes - separacionDedos()) / PIXELES_POR_PASO_DE_ZOOM;
  } else {
    giroX += dx;
    giroY += dy;
  }
}

/**
 * El joystick no se fía de los avisos de «dedo levantado», que en el iPhone a veces se pierden y lo dejaban
 * pillado: cada evento táctil trae la lista de dedos que hay de verdad en la pantalla, y manda esa lista.
 */
function seguirDedos(lienzo: HTMLCanvasElement) {
  const revisar = (e: TouchEvent) => {
    // Que el navegador no se quede el gesto para ampliar o desplazar la página.
    if (e.target === lienzo && e.cancelable) e.preventDefault();
    const dedos = [...e.touches];
    if (e.type === 'touchstart' && !dedos.some((d) => joystick.esDedo(d.identifier))) {
      const pulgar = [...e.changedTouches].find((d) => d.target === lienzo && joystick.alcanza(d.clientX, d.clientY));
      if (pulgar) joystick.empezar(pulgar.identifier, pulgar.clientX, pulgar.clientY);
    }
    const pulgar = dedos.find((d) => joystick.esDedo(d.identifier));
    if (pulgar) joystick.mover(pulgar.clientX, pulgar.clientY);
    else joystick.soltar();
    // Sin dedos en la pantalla, tampoco puede quedar ninguno moviendo la cámara.
    if (!dedos.length) arrastres.clear();
  };
  for (const tipo of ['touchstart', 'touchmove', 'touchend', 'touchcancel'] as const) {
    window.addEventListener(tipo, revisar, { capture: true, passive: false });
  }
}

/** Dormida: no se mueve ni gira la cámara, toque quien juega lo que toque. */
let quieta = false;
export function aquietar(si: boolean) {
  quieta = si;
  soltarTodo();
}

function soltarTodo() {
  teclas.clear();
  arrastres.clear();
  joystick.soltar();
}

export function iniciarEntrada(lienzo: HTMLCanvasElement) {
  seguirDedos(lienzo);
  window.addEventListener('keydown', (e) => {
    if (e.ctrlKey || e.metaKey || e.altKey) return;
    teclas.add(e.code);
  });
  window.addEventListener('keyup', (e) => teclas.delete(e.code));
  window.addEventListener('blur', soltarTodo);
  document.addEventListener('visibilitychange', () => document.hidden && soltarTodo());

  lienzo.addEventListener('contextmenu', (e) => e.preventDefault());
  lienzo.addEventListener('pointerdown', (e) => {
    lienzo.setPointerCapture(e.pointerId);
    // Todo lo que no sea el joystick mueve la cámara; con dos dedos, se pellizca.
    if (e.pointerType === 'touch' && joystick.alcanza(e.clientX, e.clientY)) return;
    arrastres.set(e.pointerId, { x: e.clientX, y: e.clientY });
  });
  lienzo.addEventListener('pointermove', moverArrastre);
  // Se dispara al soltar y también si el sistema cancela el gesto.
  lienzo.addEventListener('lostpointercapture', (e) => arrastres.delete(e.pointerId));
  lienzo.addEventListener(
    'wheel',
    (e) => {
      e.preventDefault();
      zoom += Math.sign(e.deltaY);
    },
    { passive: false },
  );
}

/** Ese punto de la pantalla es del joystick. */
export const enJoystick = (x: number, y: number) => joystick.alcanza(x, y);

/** Mientras se toca la cítara, los botones del mando son sus notas. */
export function tocarConMando(pulsador?: Pulsador) {
  mando.pulsador = pulsador;
}

/** El mando no avisa de nada: hay que mirarlo en cada fotograma. */
export function leerMando(dt: number) {
  const gesto = mando.leer(dt);
  giroX += gesto.giroX;
  giroY += gesto.giroY;
  zoom += gesto.zoom;
}

/** Dirección pedida: `lado` positivo es derecha y `frente` positivo es adelante. */
export function leerMovimiento() {
  if (quieta) return { lado: 0, frente: 0, deprisa: false };
  return {
    lado: pulsada('KeyD', 'ArrowRight') - pulsada('KeyA', 'ArrowLeft') + joystick.lado + mando.lado,
    frente: pulsada('KeyW', 'ArrowUp') - pulsada('KeyS', 'ArrowDown') + joystick.frente + mando.frente,
    deprisa: pulsada('ShiftLeft', 'ShiftRight') === 1 || joystick.corre || mando.corre,
  };
}

/** Giro y zoom acumulados desde la última lectura. */
export function leerCamara() {
  const lectura = quieta ? { giroX: 0, giroY: 0, zoom: 0 } : { giroX, giroY, zoom };
  giroX = giroY = zoom = 0;
  return lectura;
}
