import type * as THREE from 'three/webgpu';
import type { Plan } from '../servidor/charla';
import type { Charla } from './charla';
import { distanciaLibre, type Bloque } from './colisiones';
import type { Animo } from './expresion';
import type { Jugadora } from './jugadora';
import { LUGARES, type Lugar } from './lugares';
import type { Personaje } from './personaje';
import type { Punto } from './rutas';

/** Hasta dónde la reconoce y cuánto abarca con la vista, a cada lado de la cara. */
const VISTA = 13;
const ANGULO = 1.2;
const OJOS = 1.55;
/** A qué distancia la oye correr y andar; más despacio, ni se entera. */
const OYE_CORRER = 6;
const OYE_ANDAR = 1.5;
/** Segundos que sigue sabiendo que está ahí después de perderla de vista. */
const MEMORIA = 3;
/** Cuánto tiene que acercarse para que la salude. */
const SALUDO = 4;
/** A esta distancia se conversa: si la ve más lejos, da él los pasos que faltan. */
const CONVERSA = 1.7;
/** Segundos sin tratarse para volver a saludarla. */
const REENCUENTRO = 75;
/** Con ella más lejos de lo primero, se para a esperarla; con ella a menos de lo segundo, sigue. */
const REZAGADA = 6.5;
const ALCANZADO = 3.8;
/** Sin tocar el juego este rato, deja de consultar a la IA y pasea por su cuenta. */
const AUSENTE = 10 * 60_000;
const OYE_MURMULLO = 9;

type Estado = 'va' | 'esta' | 'decide' | 'trato' | 'juntos' | 'espera';
const lugar = (id?: string) => LUGARES.find((l) => l.id === id);

/** La vida del príncipe Dan: qué hace a solas, cuándo la ve, cómo la trata y adónde van juntos. */
export class Vida {
  private estado: Estado = 'esta';
  private aqui: Lugar = lugar('salon')!;
  private destino?: Lugar;
  private piensa = '';
  /** Lo que le queda en el sitio, o de espera. */
  private resta = 20;
  private murmullo?: string;
  private recientes = ['salon'];
  /** Segundos que aún la tiene presente. */
  private nota = 0;
  private relojVista = 0;
  private sinTrato = Infinity;
  /** Hace tanto que no se tratan que toca saludarse. */
  private reencuentro = true;
  /** Segundos callados, cara a cara. */
  private calla = 0;
  /** Ha hablado él primero y ella no ha contestado: cuántas veces se lo ha dicho ya. */
  private quejas = 0;
  private sinContestar = false;
  private oidas = 0;
  private atras = 0;
  private quejado = false;
  /** Lo que tarda la IA no debe pisar lo que haya pasado mientras. */
  private vuelta = 0;
  private toque = performance.now();

  constructor(
    private readonly dan: Personaje,
    private readonly charla: Charla,
    private readonly bloques: readonly Bloque[],
  ) {
    charla.situacion = () => ({ lugar: this.aqui.id, hacia: this.estado === 'juntos' ? this.destino?.id : undefined, pensaba: this.piensa });
    charla.alActuar = (hace) => this.hacer(hace);
    for (const gesto of ['pointerdown', 'keydown', 'mando']) window.addEventListener(gesto, () => (this.toque = performance.now()));
  }

  /** Para el letrero de medir: dónde está y en qué anda. */
  get resumen() {
    const hace: Record<Estado, string> = { va: 'de camino', esta: 'a solas', decide: 'decidiendo', trato: 'contigo', juntos: 'andando contigo', espera: 'esperándote' };
    const hacia = (this.estado === 'va' || this.estado === 'juntos') && this.destino ? `, hacia ${this.destino.nombre}` : `, en ${this.aqui.nombre}`;
    return hace[this.estado] + hacia;
  }

  /** Cómo mover su boca y sus gestos. */
  animo(): Animo {
    const animo = this.charla.animo();
    return animo.estado === 'libre' && this.estado === 'esta' && this.nota <= 0 ? { ...animo, estado: 'piensa' } : animo;
  }

  actualizar(dt: number, jugadora: Jugadora) {
    this.dan.baranda = this.estado === 'esta' || this.estado === 'decide' || this.contempla() ? this.aqui.baranda : undefined;
    const ella = jugadora.grupo.position;
    const el = this.dan.grupo.position;
    const lejos = ella.distanceTo(el);
    const haciaElla = Math.atan2(ella.x - el.x, ella.z - el.z);
    this.nota -= dt;
    this.relojVista -= dt;
    if (this.relojVista <= 0) {
      this.relojVista = 0.15;
      if (this.percibe(ella, lejos, haciaElla, jugadora.rapidez)) this.nota = MEMORIA;
    }
    const presente = this.nota > 0;
    this.dan.atiende = presente && lejos < 9;
    if (presente && lejos < 6) this.sinTrato = 0;
    else this.sinTrato += dt;
    if (this.charla.intervenciones !== this.oidas) {
      this.oidas = this.charla.intervenciones;
      this.sinContestar = false;
      this.quejas = 0;
    }

    // Si le habla ella, deja lo que hacía; yendo juntos, se habla andando.
    if (this.charla.escuchandola && this.estado !== 'juntos') this.atender(haciaElla);

    if (this.estado === 'va' || this.estado === 'esta' || this.estado === 'decide') this.solo(dt, ella, lejos, haciaElla, presente);
    else if (this.estado === 'trato') this.tratar(dt, lejos, haciaElla);
    else if (this.estado === 'juntos') this.acompanar(dt, lejos, haciaElla);
    else {
      this.resta -= dt;
      if (presente && lejos < SALUDO) this.dan.caminante.mirar(haciaElla);
      if (this.resta <= 0) void this.decidir();
    }
  }

  /** ¿Se da cuenta de que está ahí? */
  private percibe(ella: THREE.Vector3, lejos: number, rumbo: number, rapidez: number) {
    if (lejos > VISTA) return false;
    if (rapidez > 3 && lejos < OYE_CORRER) return true;
    if (rapidez > 1.3 && lejos < OYE_ANDAR) return true;
    const giro = rumbo - this.dan.cara;
    if (Math.abs(Math.atan2(Math.sin(giro), Math.cos(giro))) > ANGULO) return false;
    const { x, y, z } = this.dan.grupo.position;
    const d = { x: (ella.x - x) / lejos, y: (ella.y - y) / lejos, z: (ella.z - z) / lejos };
    return distanciaLibre(this.bloques, { x, y: y + OJOS, z }, d, lejos, 0) >= lejos - 0.1;
  }

  /** A lo suyo, hasta que la ve acercarse. */
  private solo(dt: number, ella: Punto, lejos: number, haciaElla: number, presente: boolean) {
    if (presente && lejos < SALUDO && this.reencuentro) {
      this.reencuentro = false;
      this.atender(haciaElla);
      this.sinContestar = true;
      this.acercarse(ella, lejos);
      this.hablar('saludo');
      return;
    }
    if (this.sinTrato > REENCUENTRO) this.reencuentro = true;
    if (this.estado === 'va' && !this.dan.caminante.andando) {
      this.estado = 'esta';
      const llegado = this.destino && Math.hypot(this.dan.grupo.position.x - this.destino.x, this.dan.grupo.position.z - this.destino.z) < 1;
      if (llegado) this.aqui = this.destino!;
      else this.resta = 3;
    }
    if (this.estado !== 'esta') return;
    this.resta -= dt;
    if (this.murmullo && !presente && lejos < OYE_MURMULLO && this.resta < 40) {
      void this.charla.murmurar(this.murmullo);
      this.murmullo = undefined;
    }
    if (this.resta <= 0 && !this.charla.activa) void this.decidir();
  }

  /** Unos pasos hacia ella, para hablar de cerca. */
  private acercarse(ella: Punto, lejos: number) {
    if (lejos < CONVERSA + 0.5) return;
    const { x, z } = this.dan.grupo.position;
    const parte = CONVERSA / lejos;
    this.dan.caminante.brio = 1;
    void this.dan.caminante.ir({ x: ella.x + (x - ella.x) * parte, y: ella.y, z: ella.z + (z - ella.z) * parte });
  }

  /** Se para y se vuelve hacia ella. */
  private atender(haciaElla: number) {
    if (this.estado !== 'trato') {
      this.estado = 'trato';
      this.vuelta++;
      this.dan.caminante.parar(haciaElla);
      this.quejas = 0;
      this.sinContestar = false;
    }
    this.calla = 0;
  }

  /** Juntos y callados en una baranda, vuelve a apoyarse; a ella la mira volviendo la cara. */
  private contempla() {
    const { baranda, x, z } = this.aqui;
    const p = this.dan.grupo.position;
    return this.estado === 'trato' && !!baranda && !this.charla.activa && this.calla > 4 && Math.hypot(p.x - x, p.z - z) < 0.12;
  }

  /** Cara a cara: espera a que hable, se queja si no contesta y acaba volviendo a lo suyo. */
  private tratar(dt: number, lejos: number, haciaElla: number) {
    this.dan.caminante.mirar(this.contempla() ? this.aqui.giro : haciaElla);
    if (this.charla.activa) {
      this.calla = 0;
      return;
    }
    this.calla += dt;
    if (lejos > SALUDO + 1.5) {
      if (this.calla > 2.5) void this.decidir();
    } else if (this.sinContestar && this.quejas === 0) {
      if (this.calla < 8) return;
      this.quejas++;
      this.hablar('silencio');
    } else if (this.calla > (this.sinContestar ? 9 : 25)) {
      this.calla = -Infinity;
      const vuelta = this.vuelta;
      void this.charla.tomarLaPalabra('se-va').then(() => {
        if (vuelta === this.vuelta && this.estado === 'trato' && !this.charla.activa) void this.decidir();
      });
    }
  }

  /** Van juntos: si ella se queda atrás, la espera y se lo dice. */
  private acompanar(dt: number, lejos: number, haciaElla: number) {
    const { caminante } = this.dan;
    const meta = this.destino!;
    const { x, y, z } = this.dan.grupo.position;
    const llegado = Math.hypot(x - meta.x, z - meta.z) < 0.4 && Math.abs(y - meta.y) < 0.5;
    if (llegado) this.aqui = meta;
    if (lejos > REZAGADA || (this.atras > 0 && lejos > ALCANZADO)) {
      if (this.atras === 0) caminante.parar(haciaElla);
      caminante.mirar(haciaElla);
      this.atras += dt;
      if (this.atras > 5 && !this.quejado) {
        this.quejado = true;
        this.hablar('no-sigue');
      }
      // Se cansa de esperar y va él.
      if (this.atras > 30 && !this.charla.activa) this.ponerse(meta, 60);
      return;
    }
    if (llegado) {
      if (this.charla.activa) return;
      this.estado = 'trato';
      this.calla = 0;
      this.sinContestar = false;
      caminante.parar(meta.giro);
      this.hablar('llegada');
    } else if (this.atras > 0 || !caminante.andando) {
      this.atras = 0;
      this.acompanarA(meta);
    }
  }

  private hablar(momento: 'saludo' | 'silencio' | 'no-sigue' | 'llegada') {
    void this.charla.tomarLaPalabra(momento);
  }

  /** Lo que ha decidido mientras hablaban. */
  private hacer(hace: string) {
    const [que, id] = hace.split(' ');
    if (que === 'esperar' && this.estado === 'juntos') return; // De camino ya la espera él solo.
    this.vuelta++;
    if (que === 'esperar') {
      this.estado = 'espera';
      this.resta = 180;
      this.dan.caminante.parar();
      return;
    }
    const meta = lugar(id);
    if (!meta) return;
    if (que === 'irse') return this.ponerse(meta, 60);
    this.estado = 'juntos';
    this.destino = meta;
    this.atras = 0;
    this.quejado = false;
    this.acompanarA(meta);
  }

  /** Acompañado anda algo más ligero. */
  private acompanarA(meta: Lugar) {
    this.dan.caminante.brio = 1.35;
    const vuelta = this.vuelta;
    void this.dan.caminante.ir(meta, meta.giro).then((hayCamino) => {
      if (!hayCamino && vuelta === this.vuelta && this.estado === 'juntos' && this.atras === 0) void this.decidir();
    });
  }

  /** Echa a andar hacia un sitio, solo. */
  private ponerse(meta: Lugar, segundos: number) {
    this.estado = 'va';
    this.vuelta++;
    this.destino = meta;
    this.resta = segundos;
    this.recientes = [...this.recientes, meta.id].slice(-6);
    this.reencuentro = false;
    this.dan.caminante.brio = 1;
    void this.dan.caminante.ir(meta, meta.giro);
  }

  /** Piensa qué hacer ahora. Sin conexión, o sin nadie jugando, elige al azar. */
  private async decidir() {
    this.estado = 'decide';
    const vuelta = ++this.vuelta;
    let plan: Plan | undefined;
    if (performance.now() - this.toque < AUSENTE) plan = await this.charla.decidir(this.recientes).catch(() => undefined);
    if (vuelta !== this.vuelta) return;
    const otros = LUGARES.filter((l) => !this.recientes.slice(-4).includes(l.id));
    const meta = lugar(plan?.lugar) ?? otros[Math.floor(Math.random() * otros.length)]!;
    this.piensa = plan?.piensa ?? '';
    this.murmullo = plan?.voz;
    this.ponerse(meta, plan?.segundos ?? 45);
  }
}
