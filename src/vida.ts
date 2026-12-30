import type * as THREE from 'three/webgpu';
import type { Plan } from '../servidor/charla';
import type { Puesto } from './caminante';
import type { Charla } from './charla';
import type { Bloque } from './colisiones';
import { Compania, Escolta } from './compania';
import type { Animo } from './expresion';
import type { Jugadora } from './jugadora';
import { cercaDe, LUGARES, type Lugar } from './lugares';
import { deNoche } from './momentos';
import type { Personaje } from './personaje';
import type { Punto } from './rutas';
import { Sentidos } from './sentidos';

/** Cuánto tiene que acercarse para que la salude. */
const SALUDO = 5;
/** Y cuánto alejarse para darla por ida. */
const SE_VA = 5.5;
/** A esta distancia se conversa: si la ve más lejos, da él los pasos que faltan. */
const CONVERSA = 1.7;
/** Segundos sin tratarse para volver a saludarla. */
const REENCUENTRO = 75;
/** Sin tocar el juego este rato, deja de consultar a la IA y pasea por su cuenta. */
const AUSENTE = 10 * 60_000;
const OYE_MURMULLO = 9;

/** A cuánto se queda de ella si la sigue. */
const DETRAS = 1.7;

/** `juntos`: van a un sitio. `sigue`: va él detrás de ella. */
type Estado = 'va' | 'esta' | 'decide' | 'trato' | 'juntos' | 'sigue' | 'espera';
const lugar = (id?: string) => LUGARES.find((l) => l.id === id);

/** Lo que se guarda de él al cerrar el juego. */
export interface VidaGuardada {
  puesto: Puesto;
  estado: Estado;
  aqui: string;
  destino?: string;
  resta: number;
  recientes: string[];
  reencuentro: boolean;
}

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
  private readonly sentidos: Sentidos;
  private readonly compania: Compania;
  private readonly escolta: Escolta;
  /** Ya le ha dicho que no puede bajar de la terraza. */
  private avisada = false;
  private sinTrato = Infinity;
  /** Hace tanto que no se tratan que toca saludarse. */
  private reencuentro = true;
  /** Segundos callados, cara a cara. */
  private calla = 0;
  /** Ha hablado él primero y ella no ha contestado: cuántas veces se lo ha dicho ya. */
  private quejas = 0;
  private sinContestar = false;
  private oidas = 0;
  /** Lo que tarda la IA no debe pisar lo que haya pasado mientras. */
  private vuelta = 0;
  /** Se ha parado a saludar a alguien. */
  private pausa = false;
  private toque = performance.now();

  constructor(
    private readonly dan: Personaje,
    private readonly charla: Charla,
    bloques: readonly Bloque[],
    /** El minuto del día. */
    private readonly hora: () => number,
  ) {
    this.sentidos = new Sentidos(dan, bloques);
    this.compania = new Compania(dan);
    this.escolta = new Escolta(dan, DETRAS);
    charla.situacion = () => ({
      lugar: cercaDe(dan.grupo.position)?.id,
      hacia: this.estado === 'juntos' ? this.destino?.id : undefined,
      sigue: this.estado === 'sigue',
      pensaba: this.conElla ? undefined : this.piensa,
    });
    charla.alActuar = (hace) => this.hacer(hace);
    for (const gesto of ['pointerdown', 'keydown', 'mando']) window.addEventListener(gesto, () => (this.toque = performance.now()));
  }

  guardar(): VidaGuardada {
    const { estado, resta, recientes, reencuentro } = this;
    return { puesto: this.dan.caminante.sitio, estado, aqui: this.aqui.id, destino: this.destino?.id, resta, recientes, reencuentro };
  }

  /** Sigue con lo que hacía al cerrar el juego. */
  retomar({ puesto, estado, aqui, destino, resta, recientes, reencuentro }: VidaGuardada) {
    this.vuelta++;
    this.dan.caminante.volverA(puesto);
    this.aqui = lugar(aqui) ?? this.aqui;
    this.recientes = recientes;
    const meta = lugar(destino);
    if (estado === 'va' && meta) this.ponerse(meta, resta);
    else if (estado === 'juntos' && meta) {
      this.estado = estado;
      this.destino = meta;
      this.compania.empezar(meta);
    } else if (estado === 'sigue') {
      this.estado = estado;
      this.escolta.empezar();
    } else {
      this.estado = estado === 'trato' || estado === 'espera' ? estado : 'esta';
      this.resta = estado === 'decide' ? 0 : resta;
    }
    this.reencuentro = reencuentro;
  }

  /** Otro día: ha pasado la noche y anda ya por algún sitio de la terraza. */
  amanecer() {
    this.vuelta++;
    this.pausa = false;
    this.aqui = LUGARES[Math.floor(Math.random() * LUGARES.length)]!;
    this.dan.caminante.poner(this.aqui, this.aqui.giro);
    this.estado = 'esta';
    this.resta = 40 + 60 * Math.random();
    this.recientes = [this.aqui.id];
    this.destino = this.murmullo = undefined;
    this.piensa = '';
    this.reencuentro = true;
    this.sinTrato = Infinity;
    this.avisada = this.sinContestar = false;
    this.calla = this.quejas = 0;
  }

  /** Está tratando con Yun: hablan, callan juntos o van a algún sitio. */
  get conElla() {
    return this.estado === 'trato' || this.estado === 'juntos' || this.estado === 'sigue';
  }

  /** Sabe que ella anda por ahí. */
  get laNota() {
    return this.sentidos.presente;
  }

  /** Hay alguien jugando: si no, no se gasta en conversaciones. */
  get hayAlguien() {
    return performance.now() - this.toque < AUSENTE;
  }

  /** Parado en un sitio, a lo suyo. */
  get quieto() {
    return !this.pausa && this.estado === 'esta';
  }

  /** Se para un momento por alguien. Si está con ella o apoyado en la baranda, basta con volver la cara. */
  detener(quien: Punto) {
    if (this.conElla || this.pausa) return;
    this.pausa = true;
    if (this.dan.baranda) return;
    const { x, z } = this.dan.grupo.position;
    this.dan.caminante.parar(Math.atan2(quien.x - x, quien.z - z));
  }

  /** Y sigue con lo que hacía. */
  soltar() {
    if (!this.pausa) return;
    this.pausa = false;
    if (this.estado === 'va' && this.destino) void this.dan.caminante.ir(this.destino, this.destino.giro);
    else this.dan.caminante.mirar(this.aqui.giro);
  }

  /** Para el letrero de medir: dónde está y en qué anda. */
  get resumen() {
    const hace: Record<Estado, string> = { va: 'de camino', esta: 'a solas', decide: 'decidiendo', trato: 'contigo', juntos: 'andando contigo', sigue: 'siguiéndote', espera: 'esperándote' };
    const hacia = (this.estado === 'va' || this.estado === 'juntos') && this.destino ? `, hacia ${this.destino.nombre}` : `, en ${this.aqui.nombre}`;
    return hace[this.estado] + hacia;
  }

  /** Cómo mover su boca y sus gestos. */
  animo(): Animo {
    const animo = this.charla.animo();
    return animo.estado === 'libre' && this.estado === 'esta' && !this.sentidos.presente ? { ...animo, estado: 'piensa' } : animo;
  }

  actualizar(dt: number, jugadora: Jugadora) {
    this.dan.baranda = this.estado === 'esta' || this.estado === 'decide' || this.contempla() ? this.aqui.baranda : undefined;
    const ella = jugadora.grupo.position;
    const el = this.dan.grupo.position;
    const lejos = ella.distanceTo(el);
    const haciaElla = Math.atan2(ella.x - el.x, ella.z - el.z);
    this.sentidos.actualizar(dt, ella, jugadora.rapidez);
    const { presente } = this.sentidos;
    this.dan.atiende = presente && lejos < 9;
    if (presente && lejos < 6) this.sinTrato = 0;
    else this.sinTrato += dt;
    if (this.charla.intervenciones !== this.oidas) {
      this.oidas = this.charla.intervenciones;
      this.sinContestar = false;
      this.quejas = 0;
    }

    // Si le habla ella, deja lo que hacía; yendo juntos, se habla andando.
    if (this.charla.escuchandola && this.estado !== 'juntos' && this.estado !== 'sigue') this.atender(haciaElla);

    if (this.pausa) return;
    if (this.estado === 'va' || this.estado === 'esta' || this.estado === 'decide') this.solo(dt, ella, lejos, haciaElla, presente);
    else if (this.estado === 'trato') this.tratar(dt, lejos, haciaElla);
    else if (this.estado === 'juntos') this.acompanar(dt, lejos, haciaElla);
    else if (this.estado === 'sigue') this.seguirla(dt, jugadora);
    else {
      this.resta -= dt;
      if (presente && lejos < SALUDO) this.dan.caminante.mirar(haciaElla);
      if (this.resta <= 0) void this.decidir();
    }
  }

  /** A lo suyo, hasta que la ve acercarse. */
  private solo(dt: number, ella: THREE.Vector3, lejos: number, haciaElla: number, presente: boolean) {
    if (presente && lejos < SALUDO && this.reencuentro && this.charla.puedeHablar && !this.charla.estaConOtro) {
      this.reencuentro = false;
      this.atender(haciaElla);
      this.sinContestar = true;
      this.acercarse(ella, lejos);
      this.hablar('saludo');
      return;
    }
    if (this.sinTrato > REENCUENTRO) this.reencuentro = true;
    if (this.reencuentro && this.hayAlguien) this.charla.preparar('saludo', ella);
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
    this.pausa = false;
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

  /** Cara a cara: no tiene prisa. Se queja si no le contesta y, tras un buen rato callados, vuelve a lo suyo. */
  private tratar(dt: number, lejos: number, haciaElla: number) {
    this.dan.caminante.mirar(this.contempla() ? this.aqui.giro : haciaElla);
    if (this.charla.activa || this.charla.enCorro) {
      this.calla = 0;
      return;
    }
    this.calla += dt;
    if (lejos > SE_VA) {
      if (this.calla > 2.5) void this.decidir();
    } else if (this.sinContestar && this.quejas === 0) {
      if (this.calla < 12) return;
      this.quejas++;
      this.hablar('silencio');
    } else if (this.calla > (this.sinContestar ? 20 : 60)) {
      this.calla = -Infinity;
      this.despedirse();
    }
  }

  private despedirse() {
    const { vuelta, estado } = this;
    void this.charla.tomarLaPalabra('se-va').then(() => {
      if (vuelta === this.vuelta && this.estado === estado && !this.charla.activa) void this.decidir();
    });
  }

  /** Va detrás de ella, hasta el borde de la terraza. */
  private seguirla(dt: number, jugadora: Jugadora) {
    const pasa = this.escolta.actualizar(dt, jugadora.grupo.position, jugadora.rapidez, !this.charla.activa && !this.charla.enCorro);
    if (pasa === 'frontera' && !this.avisada && !this.charla.activa) {
      this.avisada = true;
      this.hablar('frontera');
    } else if (pasa === 'perdida' && !this.charla.activa) void this.decidir();
    else if (pasa === 'harto') {
      this.escolta.empezar();
      this.despedirse();
    }
  }

  /** Van juntos: si ella se queda atrás, la espera y se lo dice. */
  private acompanar(dt: number, lejos: number, haciaElla: number) {
    const meta = this.destino!;
    const pasa = this.compania.actualizar(dt, meta, lejos, haciaElla);
    if (pasa === 'protesta') this.hablar('no-sigue');
    else if (pasa === 'imposible') void this.decidir();
    // Se cansa de esperar y va él.
    else if (pasa === 'cansado' && !this.charla.activa) this.ponerse(meta, 60);
    else if (pasa === 'llega') {
      this.aqui = meta;
      if (this.charla.activa) return;
      this.estado = 'trato';
      this.calla = 0;
      this.sinContestar = false;
      this.dan.caminante.parar(meta.giro);
      this.hablar('llegada');
    }
  }

  private hablar(momento: 'saludo' | 'silencio' | 'no-sigue' | 'llegada' | 'frontera') {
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
    if (que === 'venir') {
      this.estado = 'sigue';
      this.avisada = false;
      this.escolta.empezar();
      return;
    }
    const meta = lugar(id);
    if (!meta) return;
    if (que === 'irse') return this.ponerse(meta, 60);
    this.estado = 'juntos';
    this.destino = meta;
    this.compania.empezar(meta);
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
    if (!this.pausa) void this.dan.caminante.ir(meta, meta.giro);
  }

  /** Piensa qué hacer ahora. Sin conexión, o sin nadie jugando, elige al azar. */
  private async decidir() {
    this.estado = 'decide';
    const vuelta = ++this.vuelta;
    let plan: Plan | undefined;
    if (this.hayAlguien) plan = await this.charla.decidir(this.recientes).catch(() => undefined);
    if (vuelta !== this.vuelta) return;
    const otros = LUGARES.filter((l) => !this.recientes.slice(-4).includes(l.id) && (l.noche || !deNoche(this.hora())));
    const meta = lugar(plan?.lugar) ?? otros[Math.floor(Math.random() * otros.length)]!;
    this.piensa = plan?.piensa ?? '';
    this.murmullo = plan?.voz;
    this.ponerse(meta, plan?.segundos ?? 45);
  }
}
