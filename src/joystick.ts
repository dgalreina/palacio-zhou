const RADIO = 55;
/** Zona central sin efecto, en proporción al radio. */
const ZONA_MUERTA = 0.12;
/** Hasta dónde se puede agarrar: un poco más que el círculo, que el pulgar no es fino. */
const AGARRE = 1.3;
/** Desde aquí se anda a paso normal; más cerca del centro, más despacio. */
const PASO = 0.45;
/** Al pasar de aquí echa a correr, y deja de correr al volver de aquí: así no duda entre los dos. */
const CORRER = 0.75;
const DEJAR_DE_CORRER = 0.62;

/** Joystick táctil, fijo en su esquina: moverlo poco es andar y moverlo mucho, correr. */
export class Joystick {
  /** Desplazamiento de -1 a 1; `frente` positivo es hacia arriba. */
  lado = 0;
  frente = 0;
  /** El pulgar se ha ido lejos del centro. */
  corre = false;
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

  /** Lo agarra si el dedo se ha apoyado encima; si no, no hace nada. */
  agarrar(id: number, x: number, y: number) {
    const { left, top, width, height } = this.base.getBoundingClientRect();
    const centroX = left + width / 2;
    const centroY = top + height / 2;
    if (!this.libre || !width || Math.hypot(x - centroX, y - centroY) > RADIO * AGARRE) return false;
    this.dedo = id;
    this.centroX = centroX;
    this.centroY = centroY;
    this.base.classList.add('activo');
    this.mover(x, y);
    return true;
  }

  mover(x: number, y: number) {
    const dx = (x - this.centroX) / RADIO;
    const dy = (y - this.centroY) / RADIO;
    const largo = Math.hypot(dx, dy);
    const escala = largo > 1 ? 1 / largo : 1;
    const activo = largo > ZONA_MUERTA;
    this.corre = largo > (this.corre ? DEJAR_DE_CORRER : CORRER);
    const paso = activo ? Math.min(1, largo / PASO) / largo : 0;
    this.lado = dx * paso;
    this.frente = -dy * paso;
    this.mando.style.transform = `translate(${dx * escala * RADIO}px, ${dy * escala * RADIO}px)`;
  }

  soltar() {
    this.dedo = null;
    this.lado = this.frente = 0;
    this.corre = false;
    this.mando.style.transform = '';
    this.base.classList.remove('activo');
  }
}
