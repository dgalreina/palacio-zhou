import { delDia, PUESTA, SALE_DE_CASA } from './momentos';

// La noche de Yun: cuatro horas después de oscurecer le vence el sueño, la imagen se apaga y amanece en su cama. También puede acostarse antes; si está al lado de la cama, se la ve tumbarse.

/** Cuatro horas de las del juego (diez minutos del reloj) después de que oscurezca. */
const VENCE = 51;
/** Desde que se ha ido el sol ya puede acostarse. */
const PUEDE = PUESTA + 1;
/** Lo cerca que tiene que estar de la cama. */
const CAMA = 1.7;
/** Segundos: lo que se espera a que quien habla acabe, lo que tarda en apagarse y en volver, y lo que se lee cada letrero. */
const ACABA = 14;
const DESPIDE = 14;
const APAGA = 3.5;
const ENCIENDE = 3;
const LEE = 1.8;
/** Lo que se le deja para tumbarse y para levantarse, y lo que sigue dormida cuando ya hay luz. */
const SE_ACUESTA = 16;
const SE_LEVANTA = 12;
const REMOLONEA = 0.8;

type Guion = Generator<void, void>;

interface Noche {
  /** El minuto del día. */
  hora: () => number;
  /** Lo que hay hasta su cama; si no está en su cuarto, infinito. */
  hastaLaCama: () => number;
  /** Alguien le habla o la escucha. */
  hablando: () => boolean;
  /** Si está con alguien, le da las buenas noches. Acaba cuando se calla. */
  despedir: () => Promise<unknown>;
  /** Ya no se puede mover ni hablar, o ya sí. */
  quieta: (si: boolean) => void;
  /** Se va a la cama, y si sigue en ello, si ya duerme y si aún no está de pie. */
  acostar: () => void;
  sigue: () => boolean;
  dormida: () => boolean;
  levantar: () => void;
  enLaCama: () => boolean;
  /** Todo pasa a la mañana siguiente. Lo que devuelve se hace a oscuras, una cosa en cada fotograma. */
  amanecer: () => Iterable<() => void>;
}

export class Sueno {
  private readonly telon = document.createElement('div');
  private readonly letrero = document.createElement('p');
  private readonly boton = document.createElement('button');
  private guion?: Guion;
  private dt = 0;
  /** Está todo negro: el juego no avanza. */
  aOscuras = false;

  constructor(private readonly noche: Noche) {
    this.telon.id = 'sueno';
    this.telon.hidden = true;
    this.letrero.setAttribute('role', 'status');
    this.telon.append(this.letrero);
    this.boton.id = 'acostarse';
    this.boton.type = 'button';
    this.boton.textContent = 'Acostarse';
    this.boton.hidden = true;
    document.body.append(this.telon, this.boton);
    this.boton.addEventListener('click', () => this.acostarse());
    window.addEventListener('keydown', (e) => e.code === 'KeyE' && !e.repeat && !e.ctrlKey && !e.metaKey && !e.altKey && this.acostarse());
    window.addEventListener('mando-hablar', () => this.acostarse());
  }

  /** Le ha vencido el sueño, o se está acostando. */
  get enMarcha() {
    return !!this.guion;
  }

  private acostarse() {
    if (!this.boton.hidden) this.guion ??= this.dormir();
  }

  actualizar(dt: number) {
    this.dt = dt;
    const { noche } = this;
    const hora = delDia(noche.hora());
    const deNoche = hora >= PUEDE && hora < SALE_DE_CASA;
    if (deNoche && hora >= VENCE) this.guion ??= this.dormir();
    this.boton.hidden = !!this.guion || !deNoche || noche.enLaCama() || noche.hablando() || noche.hastaLaCama() > CAMA;
    if (this.guion?.next().done) this.guion = undefined;
  }

  private *dormir(): Guion {
    const { noche, telon } = this;
    yield* this.hasta(() => !noche.hablando(), ACABA);
    let listo = false;
    void noche.despedir().finally(() => (listo = true));
    yield* this.hasta(() => listo, DESPIDE);
    if (noche.hastaLaCama() <= CAMA) {
      noche.acostar();
      yield* this.hasta(() => noche.dormida() || !noche.sigue(), SE_ACUESTA);
      // Si quien juega la ha movido, es que todavía no quiere, salvo que ya no se tenga en pie.
      if (!noche.sigue() && delDia(noche.hora()) < VENCE) return;
    }
    noche.quieta(true);
    this.letrero.textContent = 'Es hora de dormir';
    this.letrero.style.opacity = '0';
    telon.style.opacity = '0';
    telon.hidden = false;
    yield* this.pasar(APAGA, (t) => {
      telon.style.opacity = String(t);
      this.letrero.style.opacity = String(Math.min(1, t * 2));
    });
    this.aOscuras = true;
    yield* this.pasar(LEE, () => {});
    yield* this.pasar(0.8, (t) => (this.letrero.style.opacity = String(1 - t)));
    for (const tarea of noche.amanecer()) {
      tarea();
      yield;
    }
    this.letrero.textContent = 'Día siguiente';
    yield* this.pasar(0.8, (t) => (this.letrero.style.opacity = String(t)));
    yield* this.pasar(LEE, () => {});
    this.aOscuras = false;
    yield* this.pasar(ENCIENDE, (t) => (telon.style.opacity = this.letrero.style.opacity = String(1 - t)));
    telon.hidden = true;
    noche.quieta(false);
    yield* this.pasar(REMOLONEA, () => {});
    noche.levantar();
    yield* this.hasta(() => !noche.enLaCama(), SE_LEVANTA);
  }

  private *hasta(vale: () => boolean, tope: number): Guion {
    for (let t = 0; t < tope && !vale(); t += this.dt) yield;
  }

  private *pasar(segundos: number, hacer: (t: number) => void): Guion {
    for (let t = 0; t < segundos; t += this.dt) {
      const k = t / segundos;
      hacer(k * k * (3 - 2 * k));
      yield;
    }
    hacer(1);
  }
}
