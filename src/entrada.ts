import { Joystick } from './joystick';

// Teclado, ratón y pantalla táctil. El resto del juego solo lee el estado.
const PIXELES_POR_PASO_DE_ZOOM = 30;

const teclas = new Set<string>();
const joystick = new Joystick();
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

export function iniciarEntrada(lienzo: HTMLCanvasElement) {
  window.addEventListener('keydown', (e) => {
    if (e.ctrlKey || e.metaKey || e.altKey) return;
    teclas.add(e.code);
  });
  window.addEventListener('keyup', (e) => teclas.delete(e.code));
  window.addEventListener('blur', () => {
    teclas.clear();
    arrastres.clear();
    joystick.soltar();
  });

  lienzo.addEventListener('contextmenu', (e) => e.preventDefault());
  lienzo.addEventListener('pointerdown', (e) => {
    lienzo.setPointerCapture(e.pointerId);
    const mitadIzquierda = e.clientX < window.innerWidth / 2;
    // Si ya hay un dedo en la cámara, el segundo sirve para pellizcar.
    if (e.pointerType === 'touch' && mitadIzquierda && joystick.libre && arrastres.size === 0) {
      joystick.empezar(e.pointerId, e.clientX, e.clientY);
    } else {
      arrastres.set(e.pointerId, { x: e.clientX, y: e.clientY });
    }
  });
  lienzo.addEventListener('pointermove', (e) => {
    if (joystick.esDedo(e.pointerId)) joystick.mover(e.clientX, e.clientY);
    else moverArrastre(e);
  });
  // Se dispara al soltar y también si el sistema cancela el gesto.
  lienzo.addEventListener('lostpointercapture', (e) => {
    if (joystick.esDedo(e.pointerId)) joystick.soltar();
    arrastres.delete(e.pointerId);
  });
  lienzo.addEventListener(
    'wheel',
    (e) => {
      e.preventDefault();
      zoom += Math.sign(e.deltaY);
    },
    { passive: false },
  );
}

/** Dirección pedida: `lado` positivo es derecha y `frente` positivo es adelante. */
export function leerMovimiento() {
  return {
    lado: pulsada('KeyD', 'ArrowRight') - pulsada('KeyA', 'ArrowLeft') + joystick.lado,
    frente: pulsada('KeyW', 'ArrowUp') - pulsada('KeyS', 'ArrowDown') + joystick.frente,
    deprisa: pulsada('ShiftLeft', 'ShiftRight') === 1 || joystick.aTope,
  };
}

/** Giro y zoom acumulados desde la última lectura. */
export function leerCamara() {
  const lectura = { giroX, giroY, zoom };
  giroX = giroY = zoom = 0;
  return lectura;
}
