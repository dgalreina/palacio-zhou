const RADIO = 55;
/** Zona central sin efecto, en proporción al radio. */
const ZONA_MUERTA = 0.12;

/** Joystick táctil: aparece donde se apoya el pulgar. */
export class Joystick {
  /** Desplazamiento de -1 a 1; `frente` positivo es hacia arriba. */
  lado = 0;
  frente = 0;
  /** El pulgar ha llegado al borde. */
  aTope = false;
  private dedo: number | null = null;
  private centroX = 0;
  private centroY = 0;
  private readonly base = document.createElement('div');
  private readonly mando = document.createElement('div');

  constructor() {
    this.base.className = 'joystick';
    this.base.appendChild(this.mando);
    document.body.appendChild(this.base);
  }

  get libre() {
    return this.dedo === null;
  }

  esDedo(id: number) {
    return this.dedo === id;
  }

  empezar(id: number, x: number, y: number) {
    this.dedo = id;
    this.centroX = x;
    this.centroY = y;
    this.base.style.left = `${x}px`;
    this.base.style.top = `${y}px`;
    this.base.classList.add('activo');
  }

  mover(x: number, y: number) {
    const dx = (x - this.centroX) / RADIO;
    const dy = (y - this.centroY) / RADIO;
    const largo = Math.hypot(dx, dy);
    const escala = largo > 1 ? 1 / largo : 1;
    const activo = largo > ZONA_MUERTA;
    this.lado = activo ? dx * escala : 0;
    this.frente = activo ? -dy * escala : 0;
    this.aTope = largo >= 1;
    this.mando.style.transform = `translate(${dx * escala * RADIO}px, ${dy * escala * RADIO}px)`;
  }

  soltar() {
    this.dedo = null;
    this.lado = this.frente = 0;
    this.aTope = false;
    this.mando.style.transform = '';
    this.base.style.left = this.base.style.top = '';
    this.base.classList.remove('activo');
  }
}
