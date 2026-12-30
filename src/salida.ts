import * as THREE from 'three/webgpu';
import type { Momento, Situacion, Turno } from '../servidor/charla';
import { PUESTO, type Andas, type Sitio } from './andas';
import { aTexto, type Charla } from './charla';
import { RONDA } from './lugares';
import type { Mozos } from './mozos';
import type { Personaje } from './personaje';
import { deJornada, desdeElAlba, RECOGE } from './momentos';
import { PALANQUIN } from './plano';
import type { Ronda } from './ronda';
import { MURALLA, terreno } from './terreno.ts';

// Shen llega en el palanquín al salir el sol y se va en él antes de que se ponga. Lo lleva el juego, paso a paso; la IA solo pone lo que dicen.

const { x: PX, z: PZ } = PALANQUIN;
/** Donde se para a pedirlo, delante de las varas. */
const SHEN = RONDA.at(-1)!;
/** Desde dónde se sienta, en metros por delante del centro del palanquín. */
const ANTE = 0.97;
/** Por dónde salen y por dónde vuelven, siguiendo a quien va delante. Fuera se pierden entre las casas. */
const LEJOS = 168;
const SALE: Sitio[] = [[PX, PZ + PUESTO], [PX, 16], [3.9, 21], [1.6, 28], [0.2, 36], [0, 46], [0, 75], [0, 110], [0, LEJOS]].map(([x, z]) => ({ x: x!, z: z! }));
const VUELVE: Sitio[] = [[0, LEJOS], [0, 110], [0, 75], [0, 48], [0.8, 38], [5, 28], [10.4, 19], [12.8, 11], [12.2, 5], [8.8, 2.4], [5.6, 4], [PX, 7.2], [PX, 9.6], [PX, PZ + PUESTO]].map(([x, z]) => ({ x: x!, z: z! }));
/** La puerta: a cuántos metros empieza a abrirse, los que se quedan si no está abierta, los que ha de haber detrás para cerrarla y los segundos que tarda. */
const PUERTA = { avisa: 13, para: 5, pasa: 5, tarda: 4.5 } as const;
const GOZNE = THREE.MathUtils.degToRad(88);
/** Al abrir el juego ya vienen: a estos metros de la puerta, por fuera. Y lo que tardan desde ahí hasta que Shen se baja, en segundos. */
const A_LA_PUERTA = 14;
const TARDAN = 85;
/** A esta distancia de ella pueden desaparecer sin que los mire, y a esta, aunque los mire. */
const SE_PIERDE = 60;
/** Desde más lejos no se les oye: no hace falta voz. */
const SE_OYE = 14;
/** Segundos que se espera a que uno piense lo que dice, y a que lo diga. */
const PIENSA = 9;
const DICE = 16;
const NINGUNA_PARTE = -200;

const { clamp, damp, smoothstep, smootherstep } = THREE.MathUtils;
const vuelta = (a: number) => Math.atan2(Math.sin(a), Math.cos(a));
type Guion = Generator<void, void>;

/** Por dónde iba el viaje al cerrar el juego. `via`: cuál de los caminos de vuelta. */
export type ViajeGuardado = { tramo: 'pide' | 'fuera' | 'baja' } | { tramo: 'sale' | 'vuelve'; recorrido: number; puerta: number; abre: boolean; via: number };
type Marcha = Extract<ViajeGuardado, { recorrido: number }>;

export class Salida {
  private dt = 0;
  private guion?: Guion;
  /** Lo cogidas que tiene las varas cada uno, y lo dentro que está Shen, si está subiendo o ya va en él. */
  private readonly agarra: [number, number] = [0, 0];
  private dentro?: number;
  private viaje?: Situacion['viaje'];
  /** De 0 a 1, lo abierta que está la puerta del sur, y si se abre o se cierra. */
  private puerta = 0;
  private abre = false;
  private via = 0;
  private paso = '';

  constructor(
    private readonly andas: Andas,
    private readonly mozos: Mozos,
    private readonly ronda: Ronda,
    private readonly shen: Personaje,
    private readonly dos: readonly [Personaje, Personaje],
    private readonly deShen: Charla,
    private readonly suyas: readonly [Charla, Charla],
    private readonly ella: THREE.Vector3,
    /** Las hojas de la puerta: la del este y la del oeste. */
    private readonly hojas: () => readonly THREE.Object3D[],
    /** El minuto del día. */
    private readonly hora: () => number,
  ) {
    for (const charla of [deShen, ...suyas]) {
      const suya = charla.situacion;
      charla.situacion = () => (this.viaje ? { ...suya(), lugar: undefined, iba: undefined, toca: undefined, falta: undefined, guardia: undefined, viaje: this.viaje } : suya());
    }
  }

  /** Shen y los porteadores están en la ciudad. */
  get fuera() {
    return this.paso === 'fuera';
  }

  /** Otro día: la noche se la ha pasado ella durmiendo, y ya están llegando a la puerta. */
  amanecer() {
    this.puerta = 0;
    this.abre = false;
    this.girarHojas();
    this.situar(true);
  }

  /** Cada uno donde le toca a esa hora. `nueva`: la partida empieza ahora, y se los ve llegar. */
  situar(nueva: boolean) {
    const hace = desdeElAlba(this.hora()) - TARDAN;
    if (!deJornada(this.hora())) this.guion = this.jornada('fuera');
    else if (nueva || hace < 0 || hace > desdeElAlba(RECOGE)) this.guion = this.jornada('llegan');
    else this.ronda.situar(hace);
    if (!this.guion) return;
    this.ronda.ceder();
    this.mozos.encargo = 'carga';
    this.andas.retirar();
    this.esconder();
  }

  guardar(): ViajeGuardado | undefined {
    if (!this.guion) return;
    const { recorrido, llegado } = this.andas;
    if (this.fuera) return { tramo: 'fuera' };
    if (this.viaje === 'vuelve' && !llegado) return { tramo: 'vuelve', recorrido, puerta: this.puerta, abre: this.abre, via: this.via };
    if (this.viaje === 'vuelve' || this.viaje === 'llega') return { tramo: 'baja' };
    if (this.viaje === 'sale' && this.andas.alto === 1 && !llegado) return { tramo: 'sale', recorrido, puerta: this.puerta, abre: this.abre, via: 0 };
    return { tramo: 'pide' };
  }

  /** Sigue por donde iba al cerrar el juego; si se estaba subiendo o bajando, desde antes o desde después. */
  retomar(viaje: ViajeGuardado) {
    if (viaje.tramo === 'pide' || viaje.tramo === 'baja') {
      this.shen.caminante.poner(SHEN, SHEN.giro);
      this.dos.forEach((p, i) => p.caminante.poner(this.mozos.puesto(i), this.mozos.puesto(i).giro));
      if (viaje.tramo === 'baja') this.ronda.empezar();
      else this.ronda.retomar({ puesto: this.shen.caminante.sitio, estado: 'esta', parada: RONDA.length - 1, resta: 0, recoge: true, aguarda: 0, reencuentro: false });
      return;
    }
    this.ronda.ceder();
    this.mozos.encargo = 'carga';
    this.andas.retirar();
    this.esconder();
    if (!('recorrido' in viaje)) return void (this.guion = this.jornada('fuera'));
    this.puerta = viaje.puerta;
    this.abre = viaje.abre;
    this.girarHojas();
    this.guion = this.jornada(viaje.tramo === 'sale' ? 'casa' : 'llegan', viaje);
    this.actualizar(1e-4);
  }

  /** Van andando o levantándolo: la cámara no se planta a hablar con ellos. */
  get enMarcha() {
    return this.viaje === 'sale' || this.viaje === 'vuelve';
  }

  get resumen() {
    return this.paso;
  }

  actualizar(dt: number) {
    this.dt = dt;
    if (!dt) return;
    if (!this.guion && this.ronda.pidePalanquin) this.guion = this.jornada();
    if (this.guion?.next().done) this.guion = undefined;
    this.moverPuerta();
    if (!this.guion) return;
    if (this.andas.actualizar(dt, this.ella) === 'paso' && this.suyas[0].puedeHablar) void this.suyas[0].tomarLaPalabra('paso');
    this.andas.colocar();
    this.andas.llevan(dt, this.agarra);
    if (this.dentro !== undefined) this.andas.montado(this.shen, dt, this.dentro);
  }

  private moverPuerta() {
    const antes = this.puerta;
    this.puerta = clamp(this.puerta + (this.abre ? 1 : -1) * (this.dt / PUERTA.tarda), 0, 1);
    if (antes !== this.puerta) this.girarHojas();
  }

  private girarHojas() {
    const giro = GOZNE * smootherstep(this.puerta, 0, 1);
    this.hojas().forEach((hoja, i) => (hoja.rotation.y = i ? giro : -giro));
  }

  /** Se van, pasan la noche fuera y vuelven con el sol. */
  private *jornada(desde: 'casa' | 'fuera' | 'llegan' = 'casa', marcha?: Marcha): Guion {
    if (desde === 'casa') {
      if (!marcha) yield* this.pedir();
      yield* this.irse(marcha);
      this.esconder();
    }
    if (desde !== 'llegan') {
      this.paso = 'fuera';
      while (!deJornada(this.hora())) yield;
    }
    while (!(marcha && desde === 'llegan') && this.andas.delante.set(0, 0, LEJOS) && this.ella.z > MURALLA.z1 - 2) yield;
    yield* this.llegar(desde === 'llegan', desde === 'llegan' ? marcha : undefined);
  }

  /** Lo pide, y si falta uno lo llaman. */
  private *pedir(): Guion {
    this.paso = 'Shen pide el palanquín';
    this.ronda.ceder();
    this.mozos.encargo = 'viene';
    yield* this.hasta(() => !this.suyas.some((c) => c.activa) || this.mozos.ausente !== undefined, 10);
    const falta = this.mozos.ausente;
    this.viaje = 'pide';
    this.shen.caminante.mirar(SHEN.giro);
    const responde = falta === 'douzi' ? 1 : 0;
    const dicho = yield* this.decir(this.deShen, 'pide-salir', [], { entre: this.suyas[responde]!.quien, ausente: falta });
    this.dos[responde]!.reverencia(24);
    yield* this.decir(this.suyas[responde]!, 'lo-llevan', dicho, { entre: 'shen', ausente: falta });
    if (falta) {
      this.paso = `llaman a ${falta}`;
      this.mozos.llamar();
      yield* this.esperar(3);
    }
    // Quien no aparezca en minuto y medio se habrá quedado atrancado: se le trae cuando ella no mira.
    yield* this.hasta(() => this.mozos.formados, 90);
    this.mozos.formar();
    yield* this.hasta(() => this.mozos.formados, 20);
  }

  private *irse(marcha?: Marcha): Guion {
    this.mozos.encargo = 'carga';
    this.viaje = 'sale';
    if (marcha) this.enMarchaYa();
    else {
      this.paso = 'Shen se sube';
      yield* this.andar(this.shen, { x: PX, z: PZ + ANTE }, Math.PI);
      yield* this.girar(this.shen, 0);
      yield* this.subir(1);
      yield* this.cargar();
    }
    this.paso = 'camino de la puerta';
    this.andas.salir(SALE);
    if (marcha) this.andas.adelantar(marcha.recorrido);
    yield* this.cruzar(1);
    yield* this.hasta(() => this.andas.llegado || (this.puerta === 0 && (this.tapados || (this.andas.detras.z > MURALLA.z1 + 30 && this.lejos(this.dos[0]) > SE_PIERDE && !this.dos.some((p) => p.enCuadro())))), 200);
  }

  /** Desde el patio, con la puerta cerrada, la muralla tapa la cuesta de fuera; desde la terraza, no. */
  private get tapados() {
    return this.ella.y < 1.5;
  }

  /** Los tres, de golpe: Shen dentro y los otros con las varas en alto. */
  private enMarchaYa() {
    this.andas.alto = 1;
    this.andas.visible = true;
    this.agarra.fill(1);
    this.dentro = this.shen.asiento = 1;
    this.shen.echa = ERGUIDO;
    for (const p of [this.shen, ...this.dos]) p.ausente = false;
  }

  private esconder() {
    this.agarra.fill(0);
    this.dentro = this.viaje = undefined;
    this.andas.parar();
    this.andas.visible = false;
    for (const p of [this.shen, ...this.dos]) {
      p.ausente = true;
      p.carga = undefined;
      p.caminante.poner({ x: 0, y: NINGUNA_PARTE, z: 0 });
    }
  }

  /** `cerca`: ya están llegando a la puerta. */
  private *llegar(cerca: boolean, marcha?: Marcha): Guion {
    this.paso = 'vuelven';
    this.viaje = 'vuelve';
    const puerta = { x: 0, z: MURALLA.z1 + A_LA_PUERTA };
    this.via = marcha?.via ?? (!this.tapados ? 0 : cerca ? 1 : 2);
    this.andas.salir([VUELVE, [puerta, ...VUELVE.slice(2)], VUELVE.slice(1)][this.via] ?? VUELVE, true);
    if (marcha) this.andas.adelantar(marcha.recorrido);
    this.enMarchaYa();
    yield* this.cruzar(-1);
    yield* this.hasta(() => this.andas.llegado, 400);
    this.paso = 'Shen se baja';
    yield* this.cargar(false);
    // Primero se aparta el de delante, que está en medio.
    yield* this.andar(this.dos[0], this.mozos.puesto(0), this.mozos.puesto(0).giro);
    yield* this.juntos(this.andar(this.dos[1], this.mozos.puesto(1), this.mozos.puesto(1).giro), this.apearse());
    this.andas.aparcar();
    this.viaje = 'llega';
    const dicho = yield* this.decir(this.deShen, 'da-gracias', [], { entre: 'douzi' });
    this.dos[1].reverencia(32);
    this.dos[0].reverencia(26);
    yield* this.decir(this.suyas[0], 'de-nada', dicho, { entre: 'shen' });
    yield* this.esperar(0.6);
    this.viaje = this.mozos.encargo = undefined;
    this.paso = '';
    this.ronda.empezar();
  }

  /** La puerta se abre cuando llegan y se cierra cuando han pasado. `hacia`: 1, a la calle. */
  private *cruzar(hacia: 1 | -1): Guion {
    const { andas } = this;
    const falta = () => (MURALLA.z1 - andas.delante.z) * hacia;
    if ((andas.detras.z - MURALLA.z1) * hacia > PUERTA.pasa) return void (this.abre = false); // Ya la habían pasado.
    andas.tope = andas.hastaZ(MURALLA.z1 - PUERTA.para * hacia);
    yield* this.hasta(() => falta() < PUERTA.avisa, 200);
    this.paso = 'se abre la puerta';
    this.abre = true;
    yield* this.hasta(() => this.puerta > 0.9, 20);
    andas.tope = Infinity;
    yield* this.hasta(() => (andas.detras.z - MURALLA.z1) * hacia > PUERTA.pasa, 60);
    this.paso = 'se cierra la puerta';
    this.abre = false;
  }

  /** Se ponen entre las varas, se agachan, las cogen y se levantan a la vez; o al revés. */
  private *cargar(arriba = true): Guion {
    const { andas, agarra } = this;
    if (arriba) {
      this.paso = 'cargan el palanquín';
      yield* this.juntos(this.andar(this.dos[0], andas.delante, 0), this.andar(this.dos[1], andas.detras, 0));
      yield* this.pasar(1.3, (t) => agarra.fill(t));
      yield* this.esperar(0.35);
    } else yield* this.esperar(0.5);
    yield* this.pasar(arriba ? 2.1 : 2.4, (t) => (andas.alto = smootherstep(arriba ? t : 1 - t, 0, 1)));
    if (arriba) yield* this.esperar(0.5);
    else yield* this.pasar(1.2, (t) => agarra.fill(1 - t));
  }

  /** De espaldas a la puerta, se agacha, pasa la cabeza bajo el dintel y se endereza ya dentro. */
  private *subir(hacia: 1 | -1): Guion {
    const { shen } = this;
    yield* this.pasar(4.2, (t) => {
      const k = hacia > 0 ? t : 1 - t;
      shen.asiento = smoothstep(k, 0, 0.5);
      shen.echa = 58 * smoothstep(k, 0.05, 0.42) * (1 - smoothstep(k, 0.72, 1)) + ERGUIDO * smoothstep(k, 0.8, 1);
      this.dentro = smoothstep(k, 0.3, 0.82);
    });
    if (hacia > 0) return;
    this.dentro = undefined;
    shen.asiento = shen.echa = 0;
    shen.grupo.rotation.x = shen.grupo.rotation.z = 0;
  }

  private *apearse(): Guion {
    yield* this.subir(-1);
    yield* this.andar(this.shen, SHEN, SHEN.giro);
  }

  /** Anda derecho hasta ahí, por su pie, y se vuelve hacia `giro`. */
  private *andar(p: Personaje, { x, z }: Sitio, giro: number, brio = 1.05): Guion {
    let rapidez = 0;
    for (let t = 0; t < 25; t += this.dt) {
      const o = p.grupo.position;
      const falta = Math.hypot(x - o.x, z - o.z);
      const hacia = falta > 0.12 ? Math.atan2(x - o.x, z - o.z) : giro;
      const tuerce = vuelta(hacia - p.grupo.rotation.y);
      if (falta < 0.012 && Math.abs(vuelta(giro - p.grupo.rotation.y)) < 0.02) return;
      const gira = clamp(tuerce * (1 - Math.exp(-7 * this.dt)), -2.8 * this.dt, 2.8 * this.dt);
      rapidez = damp(rapidez, falta > 0.12 ? brio * Math.max(0, Math.cos(tuerce)) * smoothstep(falta, -0.1, 0.8) : falta * 4, 5, this.dt);
      const avanza = falta > 1e-4 ? Math.min(1, (rapidez * this.dt) / falta) : 0;
      const [nx, nz] = [o.x + (x - o.x) * avanza, o.z + (z - o.z) * avanza];
      p.caminante.mover(this.dt, { x: nx, y: terreno(nx, nz), z: nz }, p.grupo.rotation.y + gira);
      yield;
    }
  }

  private *girar(p: Personaje, giro: number): Guion {
    yield* this.andar(p, { x: p.grupo.position.x, z: p.grupo.position.z }, giro);
  }

  private *juntos(...todos: Guion[]): Guion {
    let quedan = todos;
    for (;;) {
      quedan = quedan.filter((g) => !g.next().done);
      if (!quedan.length) return;
      yield;
    }
  }

  private *esperar(segundos: number): Guion {
    for (let t = 0; t < segundos; t += this.dt) yield;
  }

  private *hasta(listo: () => boolean, tope: number): Guion {
    for (let t = 0; t < tope && !listo(); t += this.dt) yield;
  }

  /** Llama a `en` con lo que va de 0 a 1 en esos segundos. */
  private *pasar(segundos: number, en: (t: number) => void): Guion {
    for (let t = 0; t < segundos; t += this.dt) {
      en(t / segundos);
      yield;
    }
    en(1);
  }

  private lejos({ grupo }: Personaje) {
    return this.ella.distanceTo(grupo.position);
  }

  /** Uno le dice algo a otro, si la IA contesta a tiempo y nadie habla con ella. Devuelve lo dicho, como lo oye el otro. */
  private *decir(charla: Charla, momento: Momento, turnos: Turno[], ademas: Partial<Situacion>): Generator<void, Turno[]> {
    const persona = charla === this.deShen ? this.shen : this.dos[this.suyas.indexOf(charla)]!;
    let frases: Awaited<ReturnType<Charla['pensar']>>;
    let hecho = false;
    void charla.pensar(momento, turnos, { ...ademas, antes: undefined, presentes: undefined, mudo: this.lejos(persona) > SE_OYE }).then((f) => {
      frases = f;
      hecho = true;
    });
    yield* this.hasta(() => hecho, PIENSA);
    if (!frases || charla.activa) return [];
    let dicho = false;
    void charla.soltar(frases, { sigueElla: true }).then(() => (dicho = true));
    yield* this.hasta(() => dicho, DICE);
    return [{ de: 'ella', texto: aTexto(frases) }];
  }
}
/** Grados que se echa hacia delante, ya sentado. */
const ERGUIDO = 3;
