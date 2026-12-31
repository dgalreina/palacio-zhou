import { PASEO } from './andar';
import type { Puesto } from './caminante';
import type { Charla } from './charla';
import type { Bloque } from './colisiones';
import { Compania, Escolta } from './compania';
import type { Jugadora } from './jugadora';
import { cercaDe, LUGARES, RONDA, UMBRAL, type Lugar, type Parada } from './lugares';
import { deJornada, PRISA, RECOGE } from './momentos';
import type { Personaje } from './personaje';
import { enCuarto } from './plano';
import type { Punto, Rutas } from './rutas';
import { Sentidos } from './sentidos';

/** Cuánto tiene que acercarse para que la salude, y cuánto alejarse para darla por ida. */
const SALUDO = 5;
const SE_VA = 5.5;
/** Si tiene algo que decirle, la para desde más lejos. */
const AVISO = 6;
const CONFIDENCIA = 1.6;
/** Y a esta charla con otro: a un príncipe no se le arrima uno tanto. */
const DE_CHARLA = 2;
/** Segundos sin tratarse para volver a saludarla. */
const REENCUENTRO = 150;
/** Segundos callados hasta que sigue: si no le ha contestado al saludo, si le toca irse y si está de guardia. */
const CALLA = { saludo: 9, seToca: 10, guardia: 20 } as const;
/** Anda con más prisa que quien pasea. */
const BRIO = 1.12;
/** La última parada: el palanquín. */
const ULTIMA = RONDA.at(-1)!.id;
/** Lo que tarda en irse, al acabar de hablar, si ya se le ha hecho tarde. */
const TRAS_HABLAR = 4;
/** Segundos de charla con ella hasta decirle que tiene trabajo, y hasta marcharse. */
const PACIENCIA = [100, 160] as const;
/** A cuánto de donde se sienta se considera que está en su mesa. */
const A_SU_SITIO = 0.6;
/** Lo que la espera, si ella se lo pide. */
const ESPERA = 90;
/** Sentado no se gira: si ella se le pone a más de estos radianes de donde mira, se levanta. Con holgura, para que no suba y baje. */
const A_SU_ESPALDA = [1.8, 2.1] as const;
/** A cuánto se queda de ella si la sigue: un paso más atrás que Dan. */
const DETRAS = 2.3;
/** De guardia no es una estatua: cada tantos segundos mira hacia otro lado, hasta estos radianes. */
const CAMBIA = [9, 20] as const;
const OTEA = 0.6;
/** Los segundos que tarda andando de un sitio a otro, a ojo: nunca se va derecho, y en las escaleras frena. */
const tarda = (a: Punto, b: Punto) => (Math.hypot(a.x - b.x, a.z - b.z) * 1.4 + Math.abs(a.y - b.y) * 4) / (PASEO * BRIO);
/** Si es hora de irse a casa: segundos callados hasta que se despide, y de charla hasta que se le nota la prisa. */
const SE_HACE_TARDE = { calla: 4, charla: 25 } as const;

/** Lo que se guarda de él al cerrar el juego, si no va en el palanquín. */
export interface RondaGuardada {
  puesto: Puesto;
  estado: 'esta' | 'va';
  parada: number;
  venia?: number;
  /** Los nombres de esas dos paradas: si la ronda cambia, los números ya no valen. */
  sitios?: [string, string?];
  resta: number;
  recoge: boolean;
  trato?: 'cara' | 'juntos' | 'sigue';
  meta?: string;
  desvio?: string;
  aguarda: number;
  reencuentro: boolean;
}
const SITIOS = [...RONDA, ...LUGARES, UMBRAL];
const sitioDe = (id?: string) => SITIOS.find((l) => l.id === id);

/** La jornada de Shen: hace su ronda, una vuelta tras otra mientras haya sol; luego se marcha en el palanquín y vuelve por la mañana (src/salida.ts). La lleva el juego, no la IA. */
export class Ronda {
  /** `lleva`: va en el palanquín, o está en ello. */
  private estado: 'esta' | 'va' | 'lleva' = 'esta';
  private parada = 0;
  /** De dónde viene; al salir de casa, del palanquín. */
  private venia?: number;
  private resta = RONDA[0]!.segundos;
  /** Ha acabado la jornada: va a que lo lleven a casa. */
  private recoge = false;
  /** Se ha parado a hablar: por dónde seguía. */
  private pendiente?: Punto[];
  /** Está con ella, cara a cara o acompañándola a un sitio, o se ha parado un momento por otro. */
  private trato?: 'cara' | 'juntos' | 'sigue' | 'cruce';
  /** Lo que se vuelve a mirar mientras está parado por otro. */
  private aQuien?: Punto;
  /** Lo que tiene que decirle a ella en cuanto pueda, antes que saludarla. */
  encargo: () => 'aviso' | 'insiste' | undefined = () => undefined;
  private meta?: Lugar;
  /** Dónde está por acompañarla, fuera de su ronda. */
  private desvio?: Lugar;
  private readonly sentidos: Sentidos;
  private readonly compania: Compania;
  private readonly escolta: Escolta;
  /** Segundos que le queda de esperarla donde está, porque se lo ha pedido. */
  private aguarda = 0;
  /** Ella está en su cuarto, donde él no entra; y si ya le ha dicho que la espera en la puerta. */
  private enSuCuarto = false;
  private avisada = false;
  /** Ha llegado con ella a su mesa, o ella le ha pedido que se siente: se sienta aunque la tenga a la espalda. */
  private seQueda = false;
  /** Si se va nada más abrir, la saluda a la vuelta. */
  private reencuentro = true;
  private sinTrato = 0;
  private calla = 0;
  /** Segundos que lleva entretenido con ella. Se le van olvidando al seguir. */
  private entretenido = 0;
  /** Las veces que había hablado ella cuando la saludó: si no cambian, no ha contestado. */
  private saludada = -1;
  private atascado = 0;
  private otea: number = CAMBIA[1];
  /** Los caminos no cambian: cada uno se busca una sola vez, y antes de que haga falta. */
  private readonly tramos = new Map<string, Promise<Punto[] | undefined>>();
  private buscando = false;

  constructor(
    private readonly shen: Personaje,
    private readonly charla: Charla,
    private readonly rutas: Rutas,
    bloques: readonly Bloque[],
    /** El minuto del día. */
    private readonly hora: () => number,
  ) {
    this.sentidos = new Sentidos(shen, bloques);
    this.compania = new Compania(shen, undefined, (meta) => meta === UMBRAL && this.enSuCuarto);
    this.escolta = new Escolta(shen, DETRAS, true, undefined, UMBRAL);
    shen.caminante.minimo = -Infinity;
    shen.caminante.veda = enCuarto;
    shen.caminante.brio = BRIO;
    charla.situacion = () => ({ ...donde(), apunte: shen.apunte, enPie: this.enSuMesa && shen.arrodillarse === undefined, tarde: this.recoge, prisa: this.trato !== 'cara' ? 0 : this.recoge ? (this.entretenido > SE_HACE_TARDE.charla ? 2 : 1) : PACIENCIA.filter((s) => this.entretenido > s).length });
    const donde = () => {
      const { id } = RONDA[this.parada]!;
      if (this.trato === 'juntos') return { hacia: this.meta!.id, toca: id };
      const cerca = cercaDe(shen.grupo.position, SITIOS)?.id;
      if (this.trato === 'sigue') return { sigue: true, lugar: cerca, toca: id };
      if (this.desvio) return { lugar: this.desvio.id, toca: id };
      const de = { viene: this.venia === undefined ? undefined : RONDA[this.venia]!.id, luego: RONDA[this.proxima]!.id };
      return this.estado === 'va' ? { iba: id, ...de } : { lugar: id, ...de, falta: Math.max(0, Math.round(this.resta)) };
    };
    charla.alActuar = (hace) => this.hacer(hace);
  }

  /** Para el letrero de medir. */
  get resumen() {
    if (this.estado === 'lleva') return 'con el palanquín';
    const { nombre } = RONDA[this.parada]!;
    if (this.trato === 'cruce') return 'parado, con Dan cerca';
    if (this.trato) return this.trato === 'juntos' ? `contigo, hacia ${this.meta!.nombre}` : this.trato === 'sigue' ? 'siguiéndote' : 'contigo';
    return `${this.estado === 'va' ? 'hacia' : 'en'} ${nombre}`;
  }

  animo() {
    return this.charla.animo();
  }

  actualizar(dt: number, jugadora: Jugadora) {
    const ella = jugadora.grupo.position;
    if (!this.tramos.size) this.preparar();
    const { caminante, grupo } = this.shen;
    const { x, y, z } = grupo.position;
    const lejos = Math.hypot(ella.x - x, ella.y - y, ella.z - z);
    const haciaElla = Math.atan2(ella.x - x, ella.z - z);
    this.sentidos.actualizar(dt, ella, jugadora.rapidez);
    const { presente } = this.sentidos;
    this.enSuCuarto = enCuarto(ella);
    this.shen.atiende = presente && lejos < 9;
    this.shen.arrodillarse = this.sentado(haciaElla, lejos);
    if (this.estado === 'lleva') return;
    // Cuanto más lejos esté del palanquín, antes tiene que echar a andar.
    const hora = this.hora();
    if (!this.recoge && (!deJornada(hora) || (hora < RECOGE && hora > RECOGE - (tarda(grupo.position, RONDA.at(-1)!) * PRISA) / 60))) this.recoger();
    this.sinTrato = presente && lejos < 6 ? 0 : this.sinTrato + dt;
    if (this.sinTrato > REENCUENTRO) this.reencuentro = true;

    if (!this.trato && this.reencuentro) this.charla.preparar(this.encargo() ?? 'saludo', ella);
    if (this.charla.conversando && this.trato !== 'juntos' && this.trato !== 'sigue') this.atender();
    else if (!this.trato && presente && lejos < AVISO && this.charla.puedeHablar && !this.charla.estaConOtro && (this.encargo() || (this.reencuentro && lejos < SALUDO))) {
      this.reencuentro = false;
      this.atender();
      this.saludada = this.charla.intervenciones;
      const encargo = this.encargo();
      // Lo que tiene que decirle no es para decirlo a voces.
      if (encargo && lejos > CONFIDENCIA + 0.5 && !this.enSuCuarto) {
        const parte = CONFIDENCIA / lejos;
        void caminante.ir({ x: ella.x + (x - ella.x) * parte, y: ella.y, z: ella.z + (z - ella.z) * parte });
      }
      void this.charla.tomarLaPalabra(encargo ?? 'saludo');
    }
    this.entretenido = this.trato === 'cara' && this.aguarda <= 0 ? this.entretenido + dt : Math.max(0, this.entretenido - dt / 2);
    if (this.trato) {
      // El tiempo corre aunque lo entretengan: luego tendrá que irse a lo siguiente.
      if (this.estado === 'esta') this.resta = Math.max(TRAS_HABLAR, this.resta - dt);
      if (this.trato === 'cruce') {
        if (this.aQuien) caminante.mirar(Math.atan2(this.aQuien.x - x, this.aQuien.z - z));
      } else if (this.trato === 'juntos') this.acompanar(dt, lejos, haciaElla);
      else if (this.trato === 'sigue') this.seguirla(dt, jugadora);
      else this.tratar(dt, lejos, haciaElla);
      return;
    }
    const aqui = RONDA[this.parada]!;

    if (this.estado === 'va') {
      if (caminante.andando || this.buscando) return;
      if (Math.hypot(aqui.x - x, aqui.z - z) < 1.5) {
        this.estado = 'esta';
        this.resta = aqui.segundos;
        this.preparar();
      } else {
        // Algo le cerraba el paso: respira y busca otra vez.
        this.atascado += dt;
        if (this.atascado < 2) return;
        this.atascado = 0;
        void caminante.ir(aqui, aqui.giro);
      }
      return;
    }

    this.resta -= dt;
    this.otea -= dt;
    if (this.otea <= 0 && !aqui.deRodillas) {
      this.otea = CAMBIA[0] + Math.random() * (CAMBIA[1] - CAMBIA[0]);
      caminante.mirar(aqui.giro + (Math.random() * 2 - 1) * OTEA);
    }
    if (this.resta <= 0 && !this.recoge) void this.siguiente();
  }

  /** Si está en un sitio donde se sienta, hacia dónde mira: mientras no lo levante nada. */
  private sentado(haciaElla: number, lejos: number) {
    if (!this.enSuMesa) return;
    const aqui = RONDA[this.parada]!;
    const { giro } = aqui;
    const { caminante, grupo } = this.shen;
    const p = grupo.position;
    const con = this.trato === 'cruce' ? this.aQuien && Math.atan2(this.aQuien.x - p.x, this.aQuien.z - p.z) : this.trato === 'cara' && lejos < SE_VA ? haciaElla : undefined;
    const tope = A_SU_ESPALDA[this.shen.arrodillarse === undefined ? 0 : 1];
    if (!this.seQueda && con !== undefined && Math.cos(con - giro) < Math.cos(tope)) return;
    // Con ella se da por llegado a unos palmos: antes de sentarse da los pasos que le faltan, o se queda de pie.
    if (this.shen.arrodillarse === undefined && Math.hypot(p.x - aqui.x, p.z - aqui.z) > 0.1) {
      if (!caminante.andando) caminante.seguir([aqui], giro);
      return;
    }
    return giro;
  }

  /** En el sitio donde se sienta, sin nada que lo esté llevando a otro lado. */
  private get enSuMesa() {
    const { x, y, z, deRodillas } = RONDA[this.parada]!;
    const p = this.shen.grupo.position;
    if (!deRodillas || this.estado !== 'esta' || this.desvio || this.trato === 'juntos' || this.trato === 'sigue') return false;
    return Math.hypot(p.x - x, p.z - z) <= A_SU_SITIO && Math.abs(p.y - y) <= 0.5;
  }

  /** Se va la luz: deja la ronda donde esté y se va a por el palanquín, despidiéndose antes de ella si están juntos. */
  private recoger() {
    this.recoge = true;
    this.seQueda = false;
    this.venia = this.parada;
    this.parada = RONDA.length - 1;
    this.pendiente = this.desvio = undefined;
    this.atascado = this.aguarda = this.entretenido = 0;
    const estaba = this.estado;
    this.estado = 'va';
    const { caminante } = this.shen;
    this.reencuentro = false; // Al que se despide no se le saluda otra vez.
    if (this.trato === 'juntos' || this.trato === 'sigue') {
      this.trato = 'cara';
      this.calla = 0;
      this.saludada = -1;
      caminante.parar();
    } else if (!this.trato && (estaba === 'esta' || caminante.andando || this.buscando)) void this.alPalanquin();
  }

  /** Por el camino que ya tenía buscado desde su parada, si no se ha movido de ella. */
  private async alPalanquin() {
    const { caminante, grupo } = this.shen;
    const [desde, meta] = [RONDA[this.venia!]!, RONDA.at(-1)!];
    const { x, y, z } = grupo.position;
    if (Math.hypot(desde.x - x, desde.y - y, desde.z - z) > 1) return void caminante.ir(meta, meta.giro);
    this.buscando = true;
    const camino = await this.tramo(desde, meta);
    this.buscando = false;
    if (camino && !this.trato) caminante.seguir(camino.slice(1), meta.giro);
  }

  /** Lo pone donde estaría si hubiera llegado hace esos segundos. */
  situar(hace: number) {
    const vuelta = RONDA.slice(0, -1);
    let i = 0;
    while (hace > vuelta[i]!.segundos) {
      const luego = i + 1 < vuelta.length ? i + 1 : 1;
      hace -= vuelta[i]!.segundos + tarda(vuelta[i]!, vuelta[luego]!);
      this.venia = i;
      i = luego;
    }
    const aqui = vuelta[i]!;
    this.parada = i;
    this.resta = aqui.segundos - Math.max(0, hace);
    this.shen.caminante.poner(aqui, aqui.giro);
    if (aqui.deRodillas) this.shen.yaDeRodillas(aqui.giro);
  }

  guardar(): RondaGuardada | undefined {
    const { estado, parada, venia, resta, recoge, trato, aguarda, reencuentro } = this;
    if (estado === 'lleva') return;
    const sitios: [string, string?] = [RONDA[parada]!.id, venia === undefined ? undefined : RONDA[venia]!.id];
    return { puesto: this.shen.caminante.sitio, estado, parada, venia, sitios, resta, recoge, trato: trato === 'cruce' ? undefined : trato, meta: this.meta?.id, desvio: this.desvio?.id, aguarda, reencuentro };
  }

  /** Sigue con lo que hacía al cerrar el juego. */
  retomar({ puesto, estado, sitios, resta, recoge, trato, meta, desvio, aguarda, reencuentro, ...guardada }: RondaGuardada) {
    // Lo guardado antes de que hubiera despacho no traía nombres, y contaba una parada menos.
    const cual = (i: number | undefined, id?: string) => (id ? RONDA.findIndex((p) => p.id === id) : i && i + 1);
    const parada = cual(guardada.parada, sitios?.[0])!;
    const venia = cual(guardada.venia, sitios?.[1]);
    if (!RONDA[parada]) throw new RangeError('Esa parada ya no existe');
    this.shen.caminante.volverA(puesto);
    Object.assign(this, { estado, parada, venia: RONDA[venia ?? -1] && venia, resta, recoge, aguarda, reencuentro, desvio: sitioDe(desvio) });
    this.meta = sitioDe(meta);
    const aqui = RONDA[parada]!;
    const { x, z } = this.shen.grupo.position;
    if (aqui.deRodillas && estado === 'esta' && !desvio && Math.hypot(x - aqui.x, z - aqui.z) < 0.3) this.shen.yaDeRodillas(aqui.giro);
    if (trato === 'juntos' && this.meta) this.compania.empezar(this.meta);
    if (trato === 'sigue') this.escolta.empezar();
    if (trato && (trato !== 'juntos' || this.meta)) this.trato = trato;
    else this.seguir();
  }

  /** Se va a casa: no está para charlas. */
  get seVa() {
    return this.recoge;
  }

  /** Está a lo suyo, y en palacio. */
  get libre() {
    return this.estado !== 'lleva' && !this.trato;
  }

  /** Se para un momento por alguien que no es ella; sin decir quién, se queda como está. */
  detener(quien?: Punto) {
    if (this.trato === 'cruce') this.aQuien = quien;
    if (!this.libre) return;
    this.trato = 'cruce';
    this.aQuien = quien;
    this.pararse();
  }

  /** Parado por alguien, da los pasos que faltan para hablarle de cerca. */
  arrimarse(quien: Punto) {
    const { x, y, z } = this.shen.grupo.position;
    const lejos = Math.hypot(quien.x - x, quien.z - z);
    if (this.trato !== 'cruce' || lejos < DE_CHARLA + 0.4) return;
    this.pendiente = undefined; // Desde allí el camino ya es otro.
    const parte = DE_CHARLA / lejos;
    void this.shen.caminante.ir({ x: quien.x + (x - quien.x) * parte, y, z: quien.z + (z - quien.z) * parte });
  }

  soltar() {
    if (this.trato === 'cruce') this.seguir();
  }

  /** Se ha parado por otro, y ahí sigue. */
  get parado() {
    return this.trato === 'cruce';
  }

  /** Sabe que ella anda por ahí. */
  get laNota() {
    return this.sentidos.presente;
  }

  /** Parado: con ella, siguiéndola o en su puesto. Al que solo pasa de largo no se le mete en una charla. */
  get aMano() {
    return this.estado !== 'lleva' && (this.trato ? this.trato !== 'cruce' : this.estado === 'esta');
  }

  /** De guardia y sin nadie que lo entretenga. */
  get quieto() {
    return this.libre && this.estado === 'esta';
  }

  /** Lo que puede estar de charla con otro, en segundos: de camino, menos que con guardia por delante. */
  get rato() {
    return this.estado === 'esta' ? Math.min(75, Math.max(25, this.resta)) : 40;
  }

  /** La ha saludado al saludar a otro. */
  saludados() {
    this.reencuentro = false;
  }

  /** Se vuelve hacia ella. */
  private atender() {
    this.calla = 0;
    if (this.trato && this.trato !== 'cruce') return;
    const parado = this.trato === 'cruce';
    this.trato = 'cara';
    this.saludada = -1;
    this.reencuentro = false;
    if (!parado) this.pararse();
  }

  /** Sin olvidar por dónde iba. */
  private pararse() {
    const { caminante } = this.shen;
    this.pendiente = this.estado === 'va' && caminante.resto.length ? caminante.resto : undefined;
    caminante.parar();
  }

  /** Cara a cara: no insiste si no le contestan, y se despide cuando le toca irse. */
  private tratar(dt: number, lejos: number, haciaElla: number) {
    // Si se va a sentar, mira a su mesa (la cabeza sí la sigue): vuelto hacia ella no se sentaba nunca.
    this.shen.caminante.mirar(this.shen.arrodillarse ?? haciaElla);
    if (this.charla.activa || this.charla.enCorro) {
      this.calla = 0;
      return;
    }
    this.aguarda -= dt;
    if (this.aguarda > 0) return;
    this.calla += dt;
    const leToca = this.estado === 'va' || !!this.desvio || this.resta <= TRAS_HABLAR;
    if (lejos > SE_VA) {
      if (this.calla > 2) this.seguir();
    } else if (this.saludada === this.charla.intervenciones) {
      if (this.calla > CALLA.saludo) this.seguir();
    } else if (!leToca) {
      if (this.calla > CALLA.guardia) this.seguir();
    } else if (this.calla > (this.recoge ? SE_HACE_TARDE.calla : CALLA.seToca)) {
      this.calla = -Infinity;
      void this.charla.tomarLaPalabra(this.recoge ? 'anochece' : 'se-va').then(() => {
        if (this.trato === 'cara' && !this.charla.activa) this.seguir();
      });
    }
  }

  /** Va detrás de ella. La ronda puede esperar. */
  private seguirla(dt: number, jugadora: Jugadora) {
    const pasa = this.escolta.actualizar(dt, jugadora.grupo.position, jugadora.rapidez, !this.charla.activa && !this.charla.enCorro);
    if (pasa === 'sigue' && !this.enSuCuarto) this.avisada = false;
    if (pasa === 'frontera' && !this.avisada && !this.charla.activa) {
      this.avisada = true;
      void this.charla.tomarLaPalabra('frontera');
    } else if (pasa === 'perdida' && !this.enSuCuarto && !this.charla.activa) this.seguir();
    else if (pasa === 'harto' || (pasa === 'perdida' && !this.charla.activa)) {
      this.escolta.empezar();
      void this.charla.tomarLaPalabra('se-va').then(() => {
        if (this.trato === 'sigue' && !this.charla.activa) this.seguir();
      });
    }
  }

  private acompanar(dt: number, lejos: number, haciaElla: number) {
    const meta = this.meta!;
    const pasa = this.compania.actualizar(dt, meta, lejos, haciaElla);
    if (pasa === 'protesta') void this.charla.tomarLaPalabra('no-sigue');
    else if (pasa === 'imposible' || (pasa === 'cansado' && !this.charla.activa)) this.seguir();
    else if (pasa === 'llega' && !this.charla.activa) {
      this.trato = 'cara';
      this.calla = 0;
      this.saludada = -1;
      this.shen.caminante.parar(meta.giro);
      const suya = RONDA.findIndex((p) => p.id === meta.id);
      if (suya >= 0) {
        // Era uno de los sitios de su ronda: sigue desde ahí.
        this.parada = suya;
        this.estado = 'esta';
        this.resta = RONDA[suya]!.segundos;
        this.desvio = undefined;
        this.seQueda = !!RONDA[suya]!.deRodillas;
        this.preparar();
      } else this.desvio = meta;
      void this.charla.tomarLaPalabra('llegada');
    }
  }

  /** Lo que ha decidido mientras hablaban. */
  private hacer(hace: string) {
    if (this.estado === 'lleva') return;
    const [que, id] = hace.split(' ');
    if (que === 'seguir') this.seguir();
    else if (this.recoge) return; // Ya no se entretiene con nada.
    else if (que === 'sentarse') this.seQueda = true;
    else if (que === 'esperar') {
      this.resta = Math.max(this.resta, ESPERA);
      this.aguarda = ESPERA;
      if (this.trato === 'cruce') return;
      this.trato = 'cara';
      this.calla = 0;
      this.saludada = -1;
      this.shen.caminante.parar();
    } else if (que === 'venir') {
      this.trato = 'sigue';
      this.seQueda = false;
      this.avisada = this.enSuCuarto; // Se lo acaba de decir.
      this.pendiente = this.desvio = undefined;
      this.aguarda = 0;
      this.escolta.empezar();
    }
    else if (que === 'ir') {
      const meta = sitioDe(id);
      if (!meta) return;
      this.trato = 'juntos';
      this.seQueda = false;
      this.meta = meta;
      this.pendiente = undefined;
      this.compania.empezar(meta);
    }
  }

  /** Vuelve a su ronda, esté donde esté. */
  private seguir() {
    const { caminante, grupo } = this.shen;
    const aqui = RONDA[this.parada]!;
    const { pendiente } = this;
    this.trato = this.pendiente = this.desvio = undefined;
    this.seQueda = false;
    this.aguarda = 0;
    caminante.brio = BRIO;
    const movido = Math.hypot(grupo.position.x - aqui.x, grupo.position.z - aqui.z) > 0.6 || Math.abs(grupo.position.y - aqui.y) > 1;
    if (this.estado === 'va') {
      if (pendiente) caminante.seguir(pendiente, aqui.giro);
      else if (this.recoge) void this.alPalanquin();
      else if (!this.buscando) void caminante.ir(aqui, aqui.giro);
    } else if (!movido) {
      caminante.mirar(aqui.giro);
    } else {
      if (this.resta <= TRAS_HABLAR && aqui.id !== ULTIMA) this.parada = this.proxima;
      const meta = RONDA[this.parada]!;
      this.estado = 'va';
      void caminante.ir(meta, meta.giro);
    }
  }

  /** Lo que le toca después: mientras haya sol, acabada una vuelta empieza otra. */
  private get proxima() {
    const ultima = RONDA.length - 1;
    // El último puesto de una vuelta y el primero de la siguiente son el mismo sitio.
    return this.parada === ultima ? 0 : this.parada === ultima - 1 ? 1 : this.parada + 1;
  }

  private tramo(desde: Parada, hasta: Parada) {
    const clave = `${desde.id} ${hasta.id}`;
    let camino = this.tramos.get(clave);
    if (!camino) {
      const ceder = () => new Promise<void>((sigue) => requestAnimationFrame(() => sigue()));
      camino = this.rutas.buscar(desde, hasta, ceder, -Infinity);
      this.tramos.set(clave, camino);
    }
    return camino;
  }

  /** Va buscando el camino mientras está parado: así no se queda pensando. */
  private preparar() {
    const aqui = RONDA[this.parada]!;
    void this.tramo(aqui, RONDA[this.proxima]!).then(() => this.tramo(aqui, RONDA.at(-1)!)); // Y el de irse a casa, por si se le hace tarde aquí.
  }

  private async siguiente() {
    const desde = RONDA[this.parada]!;
    const cual = this.proxima;
    this.venia = desde.id === ULTIMA ? undefined : this.parada;
    this.parada = cual;
    const meta = RONDA[cual]!;
    this.estado = 'va';
    this.atascado = 0;
    this.buscando = true;
    const camino = await this.tramo(desde, meta);
    this.buscando = false;
    if (!camino || this.parada !== cual) return;
    if (this.trato === 'cara' || this.trato === 'cruce') this.pendiente = camino.slice(1);
    else if (this.trato) return;
    else this.shen.caminante.seguir(camino.slice(1), meta.giro);
  }

  /** Ha terminado, está junto al palanquín y nadie lo entretiene. */
  get pidePalanquin() {
    return this.recoge && this.estado === 'esta' && !this.trato;
  }

  /** Desde aquí lo lleva la salida. */
  ceder() {
    this.estado = 'lleva';
    this.shen.caminante.parar();
  }

  /** Ha llegado y se ha bajado: empieza la ronda. */
  empezar() {
    this.recoge = false;
    this.parada = RONDA.length - 1;
    this.sinTrato = REENCUENTRO + 1;
    void this.siguiente();
  }
}
