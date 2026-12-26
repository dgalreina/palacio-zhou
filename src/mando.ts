import { empujar } from './joystick';

/** Lo que gira la cámara con la palanca a fondo y lo que acercan los gatillos, por segundo. */
const GIRO = { x: 520, y: 320 };
const ZOOM = 7;
/** Botones del mando normalizado del navegador; en el de PlayStation, ✕, ○, L2, R2, Options y la cruceta. */
const [EQUIS, CIRCULO, L2, R2, OPTIONS, ARRIBA, ABAJO, IZQUIERDA, DERECHA] = [0, 1, 6, 7, 9, 12, 13, 14, 15];
const MUERTA = 0.12;

/** La palanca de la cámara: fina cerca del centro y rápida al fondo. */
const curva = (v: number) => {
  const largo = Math.max(0, Math.abs(v) - MUERTA) / (1 - MUERTA);
  return Math.sign(v) * largo ** 1.7;
};

/**
 * Mando de consola, por USB o Bluetooth. Palanca izquierda, andar y correr; derecha, la cámara; gatillos, el zoom;
 * ✕, hablar, con un toque o manteniéndolo; Options, los ajustes, donde ✕ cambia el interruptor y ○ cierra. Lo avisa con sucesos de la ventana; «mando», al tocarlo.
 */
export class Mando {
  lado = 0;
  frente = 0;
  corre = false;
  private antes: number[] = [];

  constructor() {
    // Manda lo último que se toca: con el mando en uso se esconde el joystick de la pantalla.
    for (const otro of ['pointerdown', 'keydown']) window.addEventListener(otro, () => delete document.body.dataset.mando);
  }

  /** En cada fotograma. Devuelve lo que mueve la cámara en este rato. */
  leer(dt: number) {
    const mandos = document.hasFocus() ? navigator.getGamepads?.() ?? [] : [];
    // Si hay varios, el que se esté tocando.
    const listos = [...mandos].filter((m): m is Gamepad => !!m?.connected && m.mapping === 'standard');
    const tocado = (m: Gamepad) => m.buttons.some((b) => b.value > MUERTA) || m.axes.slice(0, 4).some((e) => Math.abs(e) > 2 * MUERTA);
    const mando = listos.find(tocado) ?? listos[0];
    if (!mando) {
      this.lado = this.frente = 0;
      this.corre = false;
      if (this.antes.includes(EQUIS)) window.dispatchEvent(new Event('mando-soltar'));
      this.antes = [];
      return { giroX: 0, giroY: 0, zoom: 0 };
    }
    const boton = (n: number) => mando.buttons[n]?.value ?? 0;
    const [x = 0, y = 0, camaraX = 0, camaraY = 0] = mando.axes;
    if (tocado(mando)) {
      document.body.dataset.mando = '';
      window.dispatchEvent(new Event('mando'));
    }
    const apretados = [EQUIS, CIRCULO, OPTIONS].filter((b) => boton(b) > 0.5);
    const recien = (b: number) => apretados.includes(b) && !this.antes.includes(b);
    const enAjustes = !!document.querySelector('.ajustes.visible');
    if (recien(EQUIS)) window.dispatchEvent(new Event(enAjustes ? 'mando-marcar' : 'mando-hablar'));
    if (this.antes.includes(EQUIS) && !apretados.includes(EQUIS)) window.dispatchEvent(new Event('mando-soltar'));
    if (recien(OPTIONS) || (enAjustes && recien(CIRCULO))) window.dispatchEvent(new Event('mando-ajustes'));
    this.antes = apretados;

    const paso = empujar(x, y, this.corre);
    this.corre = paso.corre;
    this.lado = paso.lado + boton(DERECHA) - boton(IZQUIERDA);
    this.frente = paso.frente + boton(ARRIBA) - boton(ABAJO);
    return {
      giroX: curva(camaraX) * GIRO.x * dt,
      giroY: curva(camaraY) * GIRO.y * dt,
      zoom: (boton(L2) - boton(R2)) * ZOOM * dt,
    };
  }
}
