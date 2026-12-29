import type * as THREE from 'three/webgpu';
import type { Charla } from './charla';
import type { Bloque } from './colisiones';
import { Compania, Escolta } from './compania';
import type { Jugadora } from './jugadora';
import { cercaDe, LUGARES, RONDA, type Lugar, type Parada } from './lugares';
import type { Personaje } from './personaje';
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
/** Lo que la espera, si ella se lo pide. */
const ESPERA = 90;
/** A cuánto se queda de ella si la sigue: un paso más atrás que Dan. */
const DETRAS = 2.3;
/** De guardia no es una estatua: cada tantos segundos mira hacia otro lado, hasta estos radianes. */
const CAMBIA = [9, 20] as const;
const OTEA = 0.6;

/** Provisional, para verlo: nada más abrir el juego se va en el palanquín y vuelve enseguida. Con `false`, empieza la ronda en su puesto. */
export const AL_ABRIR = true;

/** La jornada de Shen: hace su ronda, acaba junto al palanquín, se marcha en él y vuelve (src/salida.ts). La lleva el juego, no la IA. */
export class Ronda {
  /** `lleva`: va en el palanquín, o está en ello. */
  private estado: 'esta' | 'va' | 'lleva' = AL_ABRIR ? 'va' : 'esta';
  private parada = AL_ABRIR ? RONDA.length - 1 : 0;
  private resta = AL_ABRIR ? 0 : RONDA[0]!.segundos;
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
  /** Si se va nada más abrir, la saluda a la vuelta. */
  private reencuentro = !AL_ABRIR;
  private sinTrato = 0;
  private calla = 0;
  /** Segundos que lleva entretenido con ella. Se le van olvidando al seguir. */
  private entretenido = 0;
  /** Las veces que había hablado ella cuando la saludó: si no cambian, no ha contestado. */
  private saludada = -1;
  private atascado = AL_ABRIR ? 2 : 0;
  private otea: number = CAMBIA[1];
  /** Los caminos no cambian: cada uno se busca una sola vez, y antes de que haga falta. */
  private readonly tramos = new Map<string, Promise<Punto[] | undefined>>();
  private buscando = false;

  constructor(
    private readonly shen: Personaje,
    private readonly charla: Charla,
    private readonly rutas: Rutas,
    bloques: readonly Bloque[],
  ) {
    this.sentidos = new Sentidos(shen, bloques);
    this.compania = new Compania(shen);
    this.escolta = new Escolta(shen, DETRAS, true);
    shen.caminante.minimo = -Infinity;
    shen.caminante.brio = BRIO;
    charla.situacion = () => ({ ...donde(), prisa: this.trato === 'cara' ? PACIENCIA.filter((s) => this.entretenido > s).length : 0 });
    const donde = () => {
      const { id } = RONDA[this.parada]!;
      if (this.trato === 'juntos') return { hacia: this.meta!.id, toca: id };
      const cerca = cercaDe(shen.grupo.position, [...RONDA, ...LUGARES])?.id;
      if (this.trato === 'sigue') return { sigue: true, lugar: cerca, toca: id };
      if (this.desvio) return { lugar: this.desvio.id, toca: id };
      return this.estado === 'va' ? { iba: id } : { lugar: id, falta: Math.max(0, Math.round(this.resta)) };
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
    this.shen.atiende = presente && lejos < 9;
    if (this.estado === 'lleva') return;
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
      if (encargo && lejos > CONFIDENCIA + 0.5) {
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
    if (this.otea <= 0) {
      this.otea = CAMBIA[0] + Math.random() * (CAMBIA[1] - CAMBIA[0]);
      caminante.mirar(aqui.giro + (Math.random() * 2 - 1) * OTEA);
    }
    if (this.resta <= 0 && aqui.id !== ULTIMA) void this.siguiente();
  }

  /** Ella empieza la partida casi delante de él: el primer saludo se piensa mientras carga el juego. */
  recibirla(ella: THREE.Vector3) {
    if (AL_ABRIR) return;
    this.charla.preparar(this.encargo() ?? 'saludo', ella, true);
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
    this.shen.caminante.mirar(haciaElla);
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
    } else if (this.calla > CALLA.seToca) {
      this.calla = -Infinity;
      void this.charla.tomarLaPalabra('se-va').then(() => {
        if (this.trato === 'cara' && !this.charla.activa) this.seguir();
      });
    }
  }

  /** Va detrás de ella. La ronda puede esperar. */
  private seguirla(dt: number, jugadora: Jugadora) {
    const pasa = this.escolta.actualizar(dt, jugadora.grupo.position, jugadora.rapidez, !this.charla.activa && !this.charla.enCorro);
    if (pasa === 'perdida' && !this.charla.activa) this.seguir();
    else if (pasa === 'harto') {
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
      this.pendiente = this.desvio = undefined;
      this.aguarda = 0;
      this.escolta.empezar();
    }
    else if (que === 'ir') {
      const meta = [...RONDA, ...LUGARES].find((l) => l.id === id);
      if (!meta) return;
      this.trato = 'juntos';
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
    this.aguarda = 0;
    caminante.brio = BRIO;
    const movido = Math.hypot(grupo.position.x - aqui.x, grupo.position.z - aqui.z) > 0.6 || Math.abs(grupo.position.y - aqui.y) > 1;
    if (this.estado === 'va') {
      if (pendiente) caminante.seguir(pendiente, aqui.giro);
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

  private get proxima() {
    return (this.parada + 1) % RONDA.length;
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
    void this.tramo(aqui, RONDA[this.proxima]!);
  }

  private async siguiente() {
    const desde = RONDA[this.parada]!;
    this.parada = this.proxima;
    const meta = RONDA[this.parada]!;
    this.estado = 'va';
    this.atascado = 0;
    this.buscando = true;
    const camino = await this.tramo(desde, meta);
    this.buscando = false;
    if (!camino) return;
    if (this.trato === 'cara' || this.trato === 'cruce') this.pendiente = camino.slice(1);
    else if (this.trato) return;
    else this.shen.caminante.seguir(camino.slice(1), meta.giro);
  }

  /** Ha terminado, está junto al palanquín y nadie lo entretiene. */
  get pidePalanquin() {
    return this.estado === 'esta' && !this.trato && RONDA[this.parada]!.id === ULTIMA;
  }

  /** Desde aquí lo lleva la salida. */
  ceder() {
    this.estado = 'lleva';
    this.shen.caminante.parar();
  }

  /** Ha vuelto y se ha bajado: empieza otra vez la ronda. */
  empezar() {
    this.parada = RONDA.length - 1;
    this.sinTrato = REENCUENTRO + 1;
    void this.siguiente();
  }
}
