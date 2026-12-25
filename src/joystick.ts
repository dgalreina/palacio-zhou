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

/** De lo que se empuja la palanca (`y`, hacia abajo) a lo que anda; `corria` evita que dude entre andar y correr. */
export function empujar(x: number, y: number, corria: boolean) {
  const largo = Math.hypot(x, y);
  const paso = largo > ZONA_MUERTA ? Math.min(1, largo / PASO) / largo : 0;
  return { lado: x * paso, frente: -y * paso, corre: largo > (corria ? DEJAR_DE_CORRER : CORRER) };
}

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

  esDedo(id: number) {
    return this.dedo === id;
  }

  /** Si ese punto de la pantalla cae en el joystick. */
  alcanza(x: number, y: number) {
    const { left, top, width, height } = this.base.getBoundingClientRect();
    return width > 0 && Math.hypot(x - left - width / 2, y - top - height / 2) <= RADIO * AGARRE;
  }

  empezar(id: number, x: number, y: number) {
    const { left, top, width, height } = this.base.getBoundingClientRect();
    this.dedo = id;
    this.centroX = left + width / 2;
    this.centroY = top + height / 2;
    this.base.classList.add('activo');
    this.mover(x, y);
  }

  mover(x: number, y: number) {
    const dx = (x - this.centroX) / RADIO;
    const dy = (y - this.centroY) / RADIO;
    const largo = Math.hypot(dx, dy);
    const escala = largo > 1 ? 1 / largo : 1;
    ({ lado: this.lado, frente: this.frente, corre: this.corre } = empujar(dx, dy, this.corre));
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
