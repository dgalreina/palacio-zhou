import type * as THREE from 'three/webgpu';
import type { Dicho, Frase, Mensaje, Momento, Plan, Semblante, Situacion, Turno } from '../servidor/charla';
import type { Quien } from '../servidor/personas';
import { Altavoz } from './altavoz';
import { Dictado, llano } from './dictado';
import { dondeEsta } from './estancias';
import type { Animo } from './expresion';

/** El servidor de las conversaciones. El de la web publicada está en .env.production. */
const SERVIDOR: string = import.meta.env.VITE_CHARLA ?? (import.meta.env.DEV ? '/api/charla' : '');
/** A qué distancia se puede empezar a hablar y a cuál se acaba la charla. Lo que él esté diciendo no se corta: se va oyendo menos. */
const CERCA = 2.6;
const LEJOS = 7;
/** Hasta dónde se oye la voz entera y desde dónde ya no se oye nada. */
const [SE_OYE_BIEN, SE_PIERDE] = [2, 24];
const volumen = (distancia: number) => clamp((SE_PIERDE - distancia) / (SE_PIERDE - SE_OYE_BIEN), 0, 1) ** 2;
const RECUERDOS = 40;
/** Apretar el botón más de esto, en milisegundos, es hablar con él apretado; menos, un toque. */
const MANTIENE = 350;
const CONSEJO = 'consejo-mantener';
/** Si ella viene hacia él desde menos de esto, va preparando el saludo, voz incluida. En metros y metros por segundo. */
const VIENE = { lejos: 16, alto: 2.5, rapidez: 0.4 } as const;
/** Lo que vale un saludo preparado, en segundos: si ya no está en el mismo sitio, mucho menos. Y cada cuánto puede preparar otro. */
const VALE = { aqui: 240, enOtro: 25 } as const;
const OTRO_SALUDO = 45;
/** Segundos de silencio hasta que la cámara vuelve a su sitio. */
const SOBREMESA = 9;
/** Cuánto se espera a que conteste cuando es él quien ha hablado, en segundos. */
const PENDIENTE = 25;
/** Se repasa lo hablado, para no olvidarlo, tras estos segundos sin hablar y con estas intervenciones nuevas; o ya, si son muchas. */
const REPOSO = 12;
const REPASO = 4;
const REPASO_YA = 30;
/** Con varios: lo que pueden decir seguido hasta que le toca a ella, lo que se espera a saber a quién le toca y las ganas de meter baza. */
const SEGUIDAS = 3;
/** Siendo más, se enredan más: a ella no le importa, que puede cortarlos. */
const SEGUIDAS_MUCHOS = 5;
const REPARTO = 2.5;
/** Segundos que le dura la cara después de hablar. */
const LE_DURA = 1.8;
const GANAS = 0.4;
/** A quién llama ella al empezar. Si se equivoca, el servidor lo corrige. */
const LLAMA: Record<Quien, RegExp> = {
  dan: /^\W*(?:(?:oye|mira|eh|y|hola),?\s+)?(?:dan|príncipe|alteza)(?!\p{L})/iu,
  shen: /^\W*(?:(?:oiga|mire|eh|y|hola),?\s+)?(?:shen|chen|sen|intendente)(?!\p{L})/iu,
  // El dictado los escribe como puede.
  douzi: /^\W*(?:(?:oye|mira|eh|y|hola),?\s+)?(?:d[ou]+[tcsz]+[iy]|touts|touzi)(?!\p{L})/iu,
  shitou: /^\W*(?:(?:oye|mira|eh|y|hola),?\s+)?(?:[sc]h?i+t+o+u?)(?!\p{L})/iu,
  miying: /^\W*(?:(?:oiga|mire|eh|y|hola),?\s+)?(?:mi\s?y[ií]ng|furen|fu ren)(?!\p{L})/iu,
};
const NOMBRES = { ella: 'Yun', dan: 'Dan', shen: 'Shen', douzi: 'Douzi', shitou: 'Shitou', miying: 'Mi Ying' } as const;

const pasan = (segundos: number) => new Promise<void>((sigue) => setTimeout(sigue, segundos * 1000));
/** Lo que se tarda en decir algo, para cuando no se oye. */
const LETRAS_POR_SEGUNDO = 13;
export const aTexto = (frases: readonly Frase[]) => frases.map((f) => f.texto).join(' ').trim();
const clamp = (v: number, a: number, b: number) => Math.min(b, Math.max(a, v));

type Estado = Animo['estado'];
const ROTULOS: Record<Estado, string> = { libre: 'Hablar', escucha: 'Te escucha…', piensa: '…', habla: 'Interrumpir' };

/** Dónde guarda cada uno lo suyo. Shen estrenó cajón al cambiar de oficio: con lo hablado de antes, seguía con las mismas manías. */
const CAJON: Record<Quien, string> = { dan: 'dan', shen: 'intendente', douzi: 'douzi', shitou: 'shitou', miying: 'miying' };

function recordar(memoria: string): Turno[] {
  try {
    const turnos: unknown = JSON.parse(localStorage.getItem(memoria) ?? '[]');
    return Array.isArray(turnos) ? turnos : [];
  } catch {
    return [];
  }
}

/** Lo que no olvida, en notas suyas, y cuántas intervenciones quedan por repasar. */
interface Memoria {
  notas: string[];
  nuevas: number;
}

function rememorar(donde: string, turnos: number): Memoria {
  try {
    const { notas, nuevas } = JSON.parse(localStorage.getItem(donde) ?? '{}') as Partial<Memoria>;
    if (Array.isArray(notas) && typeof nuevas === 'number') return { notas, nuevas };
  } catch {
    // Como si no hubiera nada apuntado.
  }
  return { notas: [], nuevas: turnos };
}

/** Una respuesta que se va pidiendo antes de saber si hará falta. */
interface Adelanto {
  corte: AbortController;
  respuesta: Promise<Response | undefined>;
}
interface Contestacion extends Adelanto {
  dicho: string;
  quien: Charla;
  turnos: number;
  reparto?: Promise<Reparto | undefined>;
}
interface Preparado extends Adelanto {
  momento: Momento;
  cuando: number;
  turnos: number;
  sitio: string;
  delante: string;
}
type Con = number | 'tecla' | 'mando';
interface Reparto {
  turno: Quien | 'yun';
  todos: boolean;
}

/** Lo que comparten todas las conversaciones: el botón, el micrófono y el altavoz. Solo se habla con uno a la vez: el más cercano. */
export class Charlas {
  private readonly boton = document.createElement('button');
  private readonly aviso = document.createElement('p');
  private relojAviso = 0;
  readonly dictado = new Dictado();
  readonly altavoz = new Altavoz();
  readonly todas: Charla[] = [];
  /** Con quien se puede hablar ahora mismo. */
  private actual?: Charla;
  /** Si el micrófono puede abrirse solo: después de usarlo una vez, y mientras el navegador deje. */
  oidoSolo = false;
  espera?: number;
  /** A quien estaba escuchándola cuando otro se metió por medio, para que vuelva a escucharla. */
  interrumpida?: Charla;
  /** Quiénes están en la misma charla que él: todos oyen lo que se dice y cualquiera puede contestar. */
  corro: (con: Charla) => Charla[] = (con) => [con];
  /** La hora del día y si Shen y los porteadores se han ido a dormir a la ciudad. */
  hora: () => Pick<Situacion, 'hora' | 'idos' | 'enSuCuarto' | 'furen' | 'deYun'> = () => ({});
  /** Se está contestando entre varios: entre uno y otro tampoco se cuela nadie. */
  private entreVarios = false;
  /** El botón que ella tiene apretado: con qué (un dedo, por su número, la tecla o el mando), con quién, desde cuándo y qué ha hecho al apretarlo. */
  private apretada?: { con: Con; charla: Charla; desde: number; hizo: 'abrir' | 'callarlo' | 'nada'; reloj: number };
  /** El navegador no ha dejado abrir el micrófono al apretar: se prueba al soltar. */
  alSoltar = false;
  /** Lo que contestarían si ella hubiera acabado ya de hablar. */
  private adelanto?: Contestacion;

  /** Yun duerme, o se está durmiendo: nadie le habla. */
  duerme = false;

  constructor() {
    this.boton.id = 'hablar';
    this.boton.type = 'button';
    this.aviso.id = 'aviso';
    this.aviso.setAttribute('role', 'status');
    this.boton.hidden = this.aviso.hidden = true;
    document.body.append(this.boton, this.aviso);
    if (!SERVIDOR) return;
    fetch(SERVIDOR).catch(() => {}); // Que se vaya despertando.
    this.boton.addEventListener('pointerdown', (e) => e.button === 0 && this.apretar(e.pointerId));
    // Con el teclado o un lector de pantalla no hay dedo que mantener.
    this.boton.addEventListener('click', (e) => e.detail === 0 && this.actual?.pulsar());
    this.boton.addEventListener('contextmenu', (e) => e.preventDefault());
    window.addEventListener('pointerup', (e) => this.soltar(e.pointerId));
    window.addEventListener('pointercancel', (e) => this.soltar(e.pointerId, true));
    // El iPhone a veces se calla que se ha levantado el dedo.
    window.addEventListener('touchend', (e) => ![...e.touches].some((d) => d.target === this.boton) && typeof this.apretada?.con === 'number' && this.soltar(this.apretada.con));
    window.addEventListener('keyup', (e) => e.code === 'KeyE' && this.soltar('tecla'));
    window.addEventListener('mando-soltar', () => this.soltar('mando'));
    window.addEventListener('blur', () => this.apretada && this.soltar(this.apretada.con, true));
    window.addEventListener('keydown', (e) => {
      if (e.code === 'KeyE' && !e.repeat && !e.ctrlKey && !e.metaKey && !e.altKey) this.apretar('tecla');
    });
    window.addEventListener('mando-hablar', () => this.apretar('mando'));
    window.addEventListener('gamepadconnected', (e) => {
      if (e.gamepad.mapping === 'standard') this.avisar('Mando listo. ✕ para hablar; L2 y R2, alejar y acercar.');
      else this.avisar('Este navegador no reconoce bien el mando. Prueba con Chrome o Edge.');
    });
    // El navegador solo deja sonar tras un toque: se aprovecha cualquiera, para que ellos puedan hablar los primeros.
    for (const toque of ['pointerup', 'keydown', 'mando-hablar']) {
      window.addEventListener(toque, () => !this.altavoz.listo && !this.ocupada && this.altavoz.preparar('playback'));
    }
    document.addEventListener('visibilitychange', () => {
      if (document.hidden) for (const c of this.todas) c.cortar();
    });
  }

  /** Aprieta el botón. Ya se la escucha; si estaba hablando él, se calla, y si no lo suelta enseguida, le habla ella. */
  private apretar(con: Con) {
    const charla = this.actual;
    if (!charla || this.apretada) return;
    this.alSoltar = false;
    const abrir = () => {
      this.dictado.mantenido = true;
      charla.pulsar();
      apretada.hizo = 'abrir';
    };
    const apretada = (this.apretada = { con, charla, desde: performance.now(), hizo: 'nada' as 'abrir' | 'callarlo' | 'nada', reloj: 0 });
    if (charla.estado === 'escucha') this.dictado.mantenido = true;
    else if (charla.conversando) {
      charla.cortar();
      apretada.hizo = 'callarlo';
      apretada.reloj = window.setTimeout(abrir, MANTIENE);
    } else abrir();
  }

  /** Lo suelta: si lo tenía apretado, ha acabado de hablar; si era un toque, se la sigue escuchando hasta que se calle. `sinQuerer`: se lo ha quitado el aparato. */
  private soltar(con: Con, sinQuerer = false) {
    const { apretada } = this;
    if (apretada?.con !== con) return;
    this.apretada = undefined;
    clearTimeout(apretada.reloj);
    const { charla, desde, hizo } = apretada;
    const toque = performance.now() - desde < MANTIENE;
    this.dictado.mantenido = false;
    if (this.alSoltar && charla.cerca && !charla.activa) {
      this.alSoltar = false;
      if (!sinQuerer) charla.pulsar();
      return;
    }
    // El iPhone solo deja sonar lo que se prepara al levantar el dedo.
    if (!this.altavoz.listo) this.altavoz.despertar();
    if (sinQuerer || charla.estado !== 'escucha') return;
    if (!toque || hizo === 'nada') this.dictado.acabar();
    else this.aconsejar();
  }

  /** La primera vez que da un toque, se le cuenta la otra manera. */
  private aconsejar() {
    try {
      if (localStorage.getItem(CONSEJO)) return;
      localStorage.setItem(CONSEJO, '1');
    } catch {
      return;
    }
    this.avisar('Te escucha. También puedes hablar con el botón apretado y soltarlo al acabar.');
  }

  con(quien: Quien, sitio: THREE.Vector3) {
    const charla = new Charla(this, quien, sitio);
    this.todas.push(charla);
    return charla;
  }

  /** En cada fotograma: quién tiene el botón. Manda la conversación en marcha y, si no hay, el que esté más cerca. */
  actualizar(ella: THREE.Vector3, dt: number, enMarcha: boolean) {
    if (!SERVIDOR) return;
    const lejos = (c: Charla) => ella.distanceTo(c.sitio);
    const elegida = this.todas.find((c) => c.conversando && lejos(c) < LEJOS) ?? this.enCara ?? this.todas.reduce((a, b) => (lejos(b) < lejos(a) ? b : a));
    for (const c of this.todas) c.actualizar(lejos(c), dt, enMarcha, c === elegida && !this.duerme);
    this.actual = elegida.cerca ? elegida : undefined;
    this.boton.hidden = !this.actual;
    if (!this.actual) return;
    const { estado } = this.actual;
    const manteniendo = estado === 'escucha' && this.apretada && performance.now() - this.apretada.desde > MANTIENE;
    const rotulo = manteniendo ? 'Suelta al acabar' : this.actual.rotulo;
    if (this.boton.dataset.estado !== estado) this.boton.dataset.estado = estado;
    if (this.boton.textContent !== rotulo) this.boton.textContent = rotulo;
  }

  /** Alguien está hablando, escuchando o a punto. */
  get ocupada() {
    return this.entreVarios || this.todas.some((c) => c.activa);
  }

  /** Se puede intervenir sin pisar a nadie: nadie habla y ella, si la escuchan, no ha empezado. */
  get hueco() {
    return !this.entreVarios && this.todas.every((c) => !c.activa || (c.estado === 'escucha' && !this.dictado.oyendo));
  }

  /** La conversación en que están cara a cara. */
  get enCara() {
    return this.todas.find((c) => c.interlocutor);
  }

  /**
   * Ella ha dicho algo a `primera`, o a quien esté con ellos: contesta quien toque y, si viene a cuento, después el otro.
   * Devuelve quién se queda escuchándola, si nadie se ha puesto en marcha.
   */
  async contestar(primera: Charla, dicho: string, corte: AbortController): Promise<Charla | undefined> {
    const grupo = this.corro(primera);
    for (const c of grupo) c.intervenciones++;
    if (grupo.length < 2) return (await primera.responder(corte.signal, { dicho, respuesta: this.aprovechar(primera, dicho, corte)?.respuesta })) ? undefined : primera;
    this.entreVarios = true;
    try {
      return await this.contestarVarios(grupo, primera, dicho, corte);
    } finally {
      this.entreVarios = false;
    }
  }

  /** Puede que haya acabado de hablar: se va pidiendo lo que le contestarían, sin que se note. */
  adelantar(primera: Charla, dicho: string) {
    if (this.adelanto && llano(this.adelanto.dicho) === llano(dicho)) return;
    this.olvidar();
    const grupo = this.corro(primera);
    const quien = grupo.length < 2 ? primera : this.aQuien(grupo, primera, dicho);
    const corte = new AbortController();
    this.adelanto = {
      dicho,
      quien,
      corte,
      turnos: quien.conDicho().length,
      respuesta: quien.pedir(corte.signal, quien.conDicho({ de: 'ella', texto: dicho })),
      reparto: grupo.length < 2 ? undefined : this.repartir(primera, [...primera.lineas, { quien: 'yun', texto: dicho }], grupo, false),
    };
  }

  /** No era eso lo que iba a decir. */
  olvidar() {
    this.adelanto?.corte.abort();
    this.adelanto = undefined;
  }

  /** Lo adelantado, si vale para lo que al final ha dicho y para quien le contesta. */
  private aprovechar(quien: Charla, dicho: string, corte: AbortController) {
    const { adelanto } = this;
    if (!adelanto || adelanto.quien !== quien || adelanto.turnos !== quien.conDicho().length || llano(adelanto.dicho) !== llano(dicho)) return void this.olvidar();
    this.adelanto = undefined;
    corte.signal.addEventListener('abort', () => adelanto.corte.abort(), { once: true });
    const { respuesta, reparto } = adelanto;
    // Si salió mal, se vuelve a pedir como si nada.
    return { reparto, corte: adelanto.corte, respuesta: respuesta.then((r) => (r?.ok || corte.signal.aborted ? r : quien.pedir(corte.signal, quien.conDicho({ de: 'ella', texto: dicho })))) };
  }

  /** Quién parece que le va a contestar. */
  private aQuien(grupo: readonly Charla[], primera: Charla, dicho: string) {
    const ultimo = primera.lineas.findLast((l) => l.quien !== 'yun')?.quien;
    return grupo.find((c) => LLAMA[c.quien].test(dicho)) ?? grupo.find((c) => c.quien === ultimo) ?? primera;
  }

  private async contestarVarios(grupo: Charla[], primera: Charla, dicho: string, corte: AbortController) {
    const lineas: Dicho[] = [...primera.lineas, { quien: 'yun', texto: dicho }];
    // Se pide ya la respuesta de quien parece que toca, mientras el servidor lo confirma: así no se espera dos veces.
    let quien = this.aQuien(grupo, primera, dicho);
    const adelanto = this.aprovechar(quien, dicho, corte);
    primera.salir();
    quien.entrar(corte);
    const tanteo = adelanto?.corte ?? new AbortController();
    corte.signal.addEventListener('abort', () => tanteo.abort(), { once: true });
    let respuesta = adelanto?.respuesta ?? quien.pedir(tanteo.signal, quien.conDicho({ de: 'ella', texto: dicho }));
    const reparto = (await adelanto?.reparto) ?? (await this.repartir(primera, lineas, grupo, false));
    if (corte.signal.aborted) return;
    const elegido = grupo.find((c) => c.quien === reparto?.turno);
    if (elegido && elegido !== quien) {
      tanteo.abort();
      quien.salir();
      quien = elegido;
      quien.entrar(corte);
      respuesta = quien.pedir(corte.signal, quien.conDicho({ de: 'ella', texto: dicho }));
    }
    let enMarcha = false;
    /** Los que ya han contestado a lo que ha dicho ella. */
    const yaHan = new Set<Charla>();
    for (let n = 1; ; n++) {
      const este = quien;
      const otros = grupo.filter((c) => c !== este);
      // El siguiente va pensando mientras este habla, en cuanto se sabe lo que dice.
      const sabian = new Map(otros.map((c) => [c, c.conDicho(...(n === 1 ? [{ de: 'ella', texto: dicho } as const] : []))]));
      yaHan.add(este);
      let luego: Promise<{ otro: Charla; respuesta?: Response } | undefined> | undefined;
      const alSaberlo = (texto: string) => {
        if (n >= (otros.length > 1 ? SEGUIDAS_MUCHOS : SEGUIDAS) || corte.signal.aborted) return;
        lineas.push({ quien: este.quien, texto });
        const callan = otros.filter((c) => !yaHan.has(c));
        const paraTodos = !!reparto?.todos && callan.length > 0;
        // Si les habla a los dos, contesta el otro y no hay que preguntarlo; con más, hay que ver cuál.
        const leToca =
          n === 1 && paraTodos && otros.length === 1
            ? Promise.resolve(otros[0])
            : this.repartir(primera, lineas, grupo, paraTodos || (n === 1 && Math.random() < GANAS)).then((r) => otros.find((c) => c.quien === r?.turno) ?? (n === 1 && paraTodos ? callan[0] : undefined));
        luego = leToca.then(async (otro) =>
          otro && !corte.signal.aborted ? { otro, respuesta: await otro.pedir(corte.signal, [...sabian.get(otro)!, { de: 'otro', quien: este.quien, texto }], 'baza') } : undefined,
        );
      };
      try {
        if (await este.responder(corte.signal, { dicho: n === 1 ? dicho : undefined, momento: n > 1 ? 'baza' : undefined, respuesta, alSaberlo })) {
          enMarcha = true;
          este.salir();
        }
      } catch (error) {
        if (n === 1) throw error;
        break; // Se queda con las ganas de hablar.
      }
      const siguiente = await luego;
      if (corte.signal.aborted) return;
      // Puede haberse ido mientras tanto.
      if (!siguiente?.respuesta || !this.corro(este).includes(siguiente.otro)) break;
      este.salir();
      siguiente.otro.entrar(corte);
      [quien, respuesta] = [siguiente.otro, Promise.resolve(siguiente.respuesta)];
    }
    if (!enMarcha) return quien;
    quien.salir();
  }

  /** A quién le toca hablar ahora. Si tarda o falla, no se sabe. */
  private async repartir(una: Charla, lineas: readonly Dicho[], grupo: readonly Charla[], ganas: boolean): Promise<Reparto | undefined> {
    const pedido = fetch(SERVIDOR, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ con: una.quien, reparte: { lineas: lineas.slice(-8), pueden: grupo.map((c) => c.quien), ganas } }),
    })
      .then(async (r) => (r.ok ? (JSON.parse((await r.text()).split('\n')[0]!) as Mensaje) : undefined))
      .catch(() => undefined);
    const mensaje = await Promise.race([pedido, pasan(REPARTO)]);
    return mensaje && 'turno' in mensaje ? mensaje : undefined;
  }

  /** Lo hablado y lo que recuerdan, para copiarlo: es lo único que queda, y solo está en este aparato. */
  get transcripcion() {
    return this.todas.map((c) => c.transcripcion).join('\n\n');
  }

  /** Ha dormido: hace todo ese rato que no habla con nadie, en minutos de verdad. */
  pasaLaNoche(minutos: number) {
    for (const c of this.todas) c.pasaLaNoche(minutos);
  }

  /** Corta lo que esté sonando, sea de quien sea. */
  callar() {
    for (const c of this.todas) if (c.activa) c.cortar();
  }

  /** Silba alguien, a tantos metros de ella: un silbido se oye desde muy lejos. */
  silbar(lejos: number) {
    this.altavoz.silbar(clamp(1.1 - lejos / 90, 0.15, 1));
  }

  avisar(texto: string) {
    this.aviso.textContent = texto;
    this.aviso.hidden = false;
    clearTimeout(this.relojAviso);
    this.relojAviso = window.setTimeout(() => this.callarAviso(), 5000);
  }

  callarAviso() {
    this.aviso.hidden = true;
  }
}

/** Hasta cuántos metros sabe cada uno en qué sitio está ella. */
const LA_TIENE = 13;

/** Hablar de viva voz con un personaje: se le habla por el micrófono y contesta con su voz. */
export class Charla {
  private readonly turnos: Turno[];
  private readonly recuerdos: Memoria;
  private callados = 0;
  /** Un repaso detrás de otro: cada uno parte de las notas del anterior. */
  private repaso: Promise<unknown> = Promise.resolve();
  private repasando = false;
  estado: Estado = 'libre';
  /** Está a mano para hablar con él. */
  cerca = false;
  /** Corta la conversación en marcha. */
  private corte = new AbortController();
  /** Lo que queda de charla, en segundos: se renueva mientras uno de los dos habla. */
  private queda = 0;
  /** Él ha hablado primero y espera respuesta. */
  private pendiente = 0;
  private hablada?: number;
  /** Cuántas veces ha hablado ella: así se sabe si ha contestado. */
  intervenciones = 0;
  /** Lo que él decide hacer al terminar de hablar. */
  alActuar: (hace: string) => void = () => {};
  /** Dónde está y qué hacía. */
  situacion: () => Situacion = () => ({});
  private enMarcha = false;
  private murmura = false;
  /** Habla, pero no con ella: ni cámara ni turno que contestar. */
  private aparte = false;
  /** Le toca contestarle, aunque ella estuviera hablando con otro. */
  private leToca = false;
  private preparado?: Preparado;
  private hastaPreparar = 0;
  private distancia = Infinity;
  /** La que pone mientras lo dice, y lo que le queda desde que se calla. */
  cara?: Semblante;
  private leDura = 0;
  /** Metros por segundo a los que ella se le acerca. */
  private acercandose = 0;

  constructor(
    private readonly comun: Charlas,
    readonly quien: Quien,
    readonly sitio: THREE.Vector3,
  ) {
    this.turnos = recordar(this.memoria);
    this.recuerdos = rememorar(`recuerdos-${CAJON[quien]}`, this.turnos.length);
  }

  private get memoria() {
    return `charla-${CAJON[this.quien]}`;
  }

  /** Lo que pone el botón. */
  get rotulo() {
    return this.estado === 'libre' && this.pendiente ? 'Contestar' : ROTULOS[this.aparte ? 'libre' : this.estado];
  }

  /** Hablan de verdad: ni un murmullo ni lo que le dice a otro cuentan. */
  get conversando() {
    return this.activa && !this.murmura && !this.aparte;
  }

  /** En cada fotograma. `elegida`: es con quien toca hablar, porque ya hablan o porque es el más cercano. */
  actualizar(distancia: number, dt: number, enMarcha: boolean, elegida: boolean) {
    this.enMarcha = enMarcha;
    this.hastaPreparar -= dt;
    this.leDura = this.estado === 'habla' ? LE_DURA : this.leDura - dt;
    if (this.leDura <= 0) this.cara = undefined;
    if (dt > 0 && this.distancia < Infinity) this.acercandose += ((this.distancia - distancia) / dt - this.acercandose) * Math.min(1, dt * 4);
    this.distancia = distancia;
    this.callados = this.activa ? 0 : this.callados + dt;
    const { nuevas } = this.recuerdos;
    if (!this.repasando && (nuevas >= REPASO_YA || (nuevas >= REPASO && this.callados > REPOSO))) void this.repasar();
    this.pendiente = Math.max(0, this.pendiente - dt);
    // Si echa a andar, la cámara vuelve con ella, aunque sigan hablando.
    if (enMarcha) this.queda = 0;
    else if (this.queda > 0) this.queda = this.estado === 'libre' ? this.queda - dt : SOBREMESA;
    if (this.activa) this.comun.altavoz.alejar(volumen(distancia) * (this.murmura ? 0.5 : 1));
    // Ya no se le oye: calla, pero lo que haya decidido hacer lo hace igual.
    if (this.conversando && this.estado === 'habla' && distancia > SE_PIERDE) this.comun.altavoz.callar();
    const cerca = elegida && !this.murmura && distancia < (this.estado === 'libre' && !this.pendiente ? CERCA : LEJOS);
    if (cerca === this.cerca) return;
    this.cerca = cerca;
    if (!cerca) {
      // Si ella se va mientras él le contesta, él acaba lo que decía; y en un corro, el que se calla no corta al que habla.
      if (this.estado === 'escucha') this.cortar();
      this.queda = this.pendiente = 0;
    }
    // Lo despierta ya, para que la primera respuesta no tarde más que las otras.
    else fetch(SERVIDOR).catch(() => {});
  }

  /** Con quién está cara a cara, mientras dure la charla. */
  get interlocutor() {
    return this.queda > 0 ? this.sitio : undefined;
  }

  get activa() {
    return this.estado !== 'libre';
  }

  /** Ella está con otro: no es momento de meterse. */
  get estaConOtro() {
    return this.comun.todas.some((c) => c !== this && (c.conversando || c.interlocutor));
  }

  /** Ella le está hablando (o a punto), no un murmullo ni algo que diga él por su cuenta. */
  get escuchandola() {
    return this.estado === 'escucha' || (this.leToca && this.activa);
  }

  /** Está en una charla de varios que sigue, hable quien hable: no es un silencio. */
  get enCorro() {
    const grupo = this.comun.corro(this);
    return grupo.length > 1 && grupo.some((c) => c.conversando);
  }

  /** Le llega el turno en una charla de varios, y el corte de uno es el de todos. */
  entrar(corte: AbortController) {
    this.corte = corte;
    this.estado = 'piensa';
    this.leToca = true;
    if (!this.enMarcha) this.queda = SOBREMESA;
  }

  /** Deja el turno, sin cortar a quien siga. */
  salir() {
    this.estado = 'libre';
    this.leToca = false;
  }

  /** Lo último que se ha dicho, con nombres. */
  get lineas(): Dicho[] {
    return this.turnos.slice(-7).map(({ de, texto, quien }) => ({ quien: de === 'ella' ? 'yun' : de === 'otro' ? quien! : this.quien, texto }));
  }

  conDicho(...nuevos: Turno[]): Turno[] {
    return [...this.turnos, ...nuevos];
  }

  get transcripcion() {
    const nombre = (t: Turno) => NOMBRES[t.de === 'ella' ? 'ella' : t.de === 'otro' ? t.quien! : this.quien];
    const lineas = this.turnos.map((t) => `${nombre(t)}: ${t.texto}${t.hace ? ` [${t.hace}]` : ''}`);
    return [`== Lo hablado con ${NOMBRES[this.quien]} ==`, ...lineas, `-- Lo que recuerda ${NOMBRES[this.quien]} --`, ...this.recuerdos.notas].join('\n');
  }

  /** Cómo está el personaje ahora mismo, para mover su boca y sus gestos. */
  animo(): Animo {
    // Si no habla él, lo que suena es de otro.
    return { estado: this.estado, cara: this.cara, ...(this.activa ? this.comun.altavoz.voz() : { fuerza: 0, redonda: 0 }) };
  }

  /** En qué está: si cambia, lo que tenía preparado puede no venir a cuento. */
  private get marco() {
    const { lugar, iba, presentes } = this.situacion();
    return { sitio: `${lugar} ${iba}`, delante: (presentes ?? []).map((p) => p.quien).join(' ') };
  }

  /** Ella viene hacia aquí: se le va ocurriendo qué decirle, para no hacerla esperar. Se puede llamar en cada fotograma. */
  preparar(momento: Momento, ella: THREE.Vector3) {
    if (!SERVIDOR || this.hastaPreparar > 0 || this.comun.ocupada) return;
    const viene = this.distancia < VIENE.lejos && this.acercandose > VIENE.rapidez && Math.abs(ella.y - this.sitio.y) < VIENE.alto;
    if (!viene) return;
    if (this.vale(momento)) return;
    this.hastaPreparar = OTRO_SALUDO;
    this.preparado?.corte.abort();
    const corte = new AbortController();
    const respuesta = this.pedir(corte.signal, this.turnos, momento).then((r) => {
      // Se descarga entera ya, la use o no: a medio leer, el servidor se queda esperando.
      void r?.clone().arrayBuffer().catch(() => {});
      return r;
    });
    this.preparado = { momento, corte, respuesta, cuando: performance.now(), turnos: this.turnos.length, ...this.marco };
  }

  pasaLaNoche(minutos: number) {
    this.descartar();
    if (this.hablada !== undefined) this.hablada -= minutos * 60_000;
  }

  /** Olvida lo que tenía preparado. */
  descartar() {
    this.preparado?.corte.abort();
    this.preparado = undefined;
    this.hastaPreparar = 0;
  }

  private vale(momento: Momento) {
    const p = this.preparado;
    if (!p || p.momento !== momento || p.turnos !== this.turnos.length) return false;
    const { sitio, delante } = this.marco;
    return p.delante === delante && performance.now() - p.cuando < (p.sitio === sitio ? VALE.aqui : VALE.enOtro) * 1000;
  }

  /** Lo que tenía preparado para decirle, si aún viene a cuento. */
  private sacar(momento: Momento, corte: AbortSignal) {
    const p = this.vale(momento) ? this.preparado : undefined;
    if (!p) return;
    this.preparado = undefined;
    corte.addEventListener('abort', () => p.corte.abort(), { once: true });
    return p.respuesta.then((r) => (r?.ok || corte.aborted ? r : this.pedir(corte, this.turnos, momento)));
  }

  cortar() {
    if (this.estado === 'escucha') this.comun.olvidar();
    this.corte.abort();
    // El micrófono y el altavoz pueden estar con otro.
    if (this.activa) {
      this.comun.dictado.cortar();
      this.comun.altavoz.callar();
    }
    this.pendiente = 0;
    this.murmura = this.aparte = this.leToca = false;
    this.estado = 'libre';
  }

  pulsar() {
    // Mientras escucha, pulsar es «ya he terminado»; mientras piensa o habla, callarlo.
    if (this.estado === 'escucha') return this.comun.dictado.acabar();
    if (this.estado !== 'libre' && !this.murmura && !this.aparte) return this.cortar();
    this.comun.callar();
    if (!Dictado.posible) return this.comun.avisar('Este navegador no entiende la voz. Prueba con Chrome, Edge o Safari.');
    this.comun.callarAviso();
    this.comun.interrumpida = undefined;
    this.comun.altavoz.preparar();
    this.corte = new AbortController();
    this.queda = SOBREMESA;
    void this.conversar(this.corte.signal);
  }

  private async conversar(corte: AbortSignal, solo = false): Promise<void> {
    this.estado = 'escucha';
    let sigue: Charla | undefined;
    try {
      const dicho = await this.comun.dictado.escuchar((quizas) => !corte.aborted && this.comun.adelantar(this, quizas));
      if (corte.aborted) return;
      if (dicho) {
        this.comun.oidoSolo = true;
        this.pendiente = 0;
        this.estado = 'piensa';
        this.comun.altavoz.despertar('playback');
        sigue = await this.comun.contestar(this, dicho, this.corte);
      } else if (!solo) this.comun.avisar('No te he oído. Pulsa y habla.');
    } catch (error) {
      if (corte.aborted) return;
      // Si el navegador no deja abrir el micrófono sin un toque, no se insiste: queda el botón.
      if (solo) this.comun.oidoSolo = false;
      else if (this.comun.dictado.mantenido) this.comun.alSoltar = true;
      else this.comun.avisar(error instanceof Error ? error.message : String(error));
    }
    if (corte.aborted) return;
    if (sigue?.cerca && !this.enMarcha && this.comun.oidoSolo) return sigue.escucharle(corte);
    this.salir();
    sigue?.salir();
  }

  /** Sigue la charla sin tener que volver a pulsar. */
  private escucharle(corte: AbortSignal) {
    this.comun.altavoz.despertar();
    return this.conversar(corte, true);
  }

  /** El navegador no deja sonar nada hasta que se levanta el dedo de la pantalla: si lo intentan antes, el saludo se pierde. */
  get puedeHablar() {
    return !!SERVIDOR && !this.comun.duerme && this.comun.altavoz.listo && (!!this.murmura || !this.comun.ocupada);
  }

  /** Habla él, sin que ella le haya dicho nada. Dice si ha llegado a hacerlo. */
  async tomarLaPalabra(momento: Momento): Promise<boolean> {
    if (this.murmura) this.cortar();
    if (!this.puedeHablar) return false;
    const corte = (this.corte = new AbortController()).signal;
    this.comun.interrumpida = undefined;
    this.estado = 'piensa';
    const antes = this.hablada;
    let hace: string | undefined;
    try {
      hace = await this.responder(corte, { momento, respuesta: this.sacar(momento, corte) });
    } catch {
      // Se queda con las ganas de hablar.
    }
    const hablo = this.hablada !== antes;
    if (corte.aborted) return hablo;
    if (hablo && momento !== 'se-va' && momento !== 'no-sigue' && momento !== 'a-dormir') {
      this.pendiente = PENDIENTE;
      if (!this.enMarcha) this.queda = SOBREMESA;
      if (this.comun.oidoSolo && this.cerca && !this.enMarcha && !hace) {
        void this.escucharle(corte);
        return true;
      }
    }
    this.estado = 'libre';
    return hablo;
  }

  /** Se le escapa algo en voz baja, creyéndose solo. No se recuerda: él no sabe que ella lo ha oído. */
  async murmurar(voz: string) {
    if (this.comun.ocupada || !this.comun.altavoz.listo) return;
    const corte = (this.corte = new AbortController()).signal;
    this.murmura = true;
    this.estado = 'habla';
    await this.comun.altavoz.decir(voz, () => {}, corte).catch(() => {});
    if (corte.aborted) return;
    this.murmura = false;
    this.estado = 'libre';
  }

  /** Pide lo que diría a otro, sin decirlo aún. `turnos`, si no es la charla con ella; `ademas`, lo que cambia de la situación. */
  async pensar(momento: Momento, turnos: Turno[] = this.turnos, ademas: Partial<Situacion> = {}): Promise<Frase[] | undefined> {
    if (!SERVIDOR) return;
    try {
      const respuesta = await fetch(SERVIDOR, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ con: this.quien, turnos, situacion: { ...this.ahora(), ...ademas, momento } }),
        signal: AbortSignal.timeout(20_000),
      });
      if (!respuesta.ok) return;
      const lineas = (await respuesta.text()).split('\n').filter(Boolean);
      const frases = lineas.map((l) => JSON.parse(l) as Mensaje).filter((m) => 'texto' in m);
      return frases.length ? frases : undefined;
    } catch {
      return; // Se queda con las ganas de hablar.
    }
  }

  /**
   * Dice algo que no es para ella, o no solo, cuando no pisa a nadie. Devuelve si ha llegado a decirlo entero. Con `sigueElla`,
   * quien la estuviera escuchando vuelve a escucharla después. Sin voz, solo gesticula lo que duraría.
   */
  async soltar(frases: Frase[], { alEmpezar = () => {}, sigueElla = false } = {}): Promise<boolean> {
    const { altavoz } = this.comun;
    const mudo = frases.every((f) => !f.audio);
    if (this.activa || (!mudo && !altavoz.listo)) return false;
    for (let t = 0; !mudo && !this.comun.hueco; t++) {
      if (t > 150) return false;
      await pasan(0.1);
    }
    this.comun.interrumpida = this.comun.todas.find((c) => c.estado === 'escucha') ?? this.comun.interrumpida;
    if (!mudo) {
      this.comun.callar();
      altavoz.despertar('playback');
    }
    const corte = (this.corte = new AbortController()).signal;
    this.aparte = true;
    this.estado = 'habla';
    if (mudo) {
      alEmpezar();
      for (const { texto, cara } of frases) {
        this.poner(cara);
        await pasan(1 / frases.length + texto.length / LETRAS_POR_SEGUNDO);
        if (corte.aborted) return false;
      }
    } else {
      await Promise.all(
        frases.map(({ audio, tono, cara }, i) => {
          const empieza = () => {
            if (corte.aborted) return;
            this.poner(cara);
            if (!i) alEmpezar();
          };
          return altavoz.decir(audio, empieza, corte, tono);
        }),
      ).catch(() => {});
    }
    if (corte.aborted) return false;
    this.aparte = false;
    this.estado = 'libre';
    if (sigueElla) this.comun.interrumpida?.volverAEscuchar();
    return true;
  }

  private poner(cara?: Semblante) {
    this.cara = cara;
    this.leDura = LE_DURA;
  }

  /** Piensa y dice de una vez algo que no es para ella. */
  async terciar(momento: Momento, alEmpezar?: () => void): Promise<string | undefined> {
    if (!this.comun.altavoz.listo || this.activa) return;
    const frases = await this.pensar(momento);
    return frases && (await this.soltar(frases, { alEmpezar })) ? aTexto(frases) : undefined;
  }

  /** No puede seguir porque ella está en medio: se lo pide, si no pisa a nadie, y lo recuerda. */
  async pedirPaso() {
    if (this.comun.ocupada || this.comun.duerme) return;
    const texto = await this.terciar('quita');
    if (texto) this.apuntar({ de: 'personaje', texto });
  }

  private volverAEscuchar() {
    this.comun.interrumpida = undefined;
    if (this.activa || !this.cerca || this.enMarcha || !this.comun.oidoSolo) return;
    void this.escucharle((this.corte = new AbortController()).signal);
  }

  /** Se ha dicho algo delante de ella sin que fuera su turno, o delante de él: también es parte de la charla. */
  apuntar(...turnos: Turno[]) {
    this.turnos.push(...turnos);
    this.recuerdos.nuevas += turnos.length;
    this.guardarRecuerdos();
    this.guardar();
  }

  /** Repasa lo último que ha hablado con ella y se queda con lo importante. */
  private async repasar() {
    this.repasando = true;
    const cuantas = Math.min(this.recuerdos.nuevas, this.turnos.length);
    if (await this.aprender(this.turnos.slice(-cuantas), 'yun')) {
      this.recuerdos.nuevas = Math.max(0, this.recuerdos.nuevas - cuantas);
      this.guardarRecuerdos();
    } else await pasan(60); // Más tarde lo vuelve a intentar.
    this.repasando = false;
  }

  /** Pone al día sus notas con lo que ha hablado con alguien: los turnos de «ella» son los del otro. */
  aprender(turnos: Turno[], repasa: 'yun' | Quien): Promise<boolean> {
    const este = this.repaso.then(async () => {
      if (!SERVIDOR || !turnos.length) return false;
      try {
        const respuesta = await fetch(SERVIDOR, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ con: this.quien, turnos, repasa, situacion: { recuerdos: this.recuerdos.notas } }),
          signal: AbortSignal.timeout(60_000),
        });
        if (!respuesta.ok) return false;
        const primero = JSON.parse((await respuesta.text()).split('\n')[0]!) as Mensaje;
        if (!('recuerdos' in primero)) return false;
        this.recuerdos.notas = primero.recuerdos;
        this.guardarRecuerdos();
        return true;
      } catch {
        return false;
      }
    });
    this.repaso = este;
    return este;
  }

  private guardarRecuerdos() {
    try {
      localStorage.setItem(`recuerdos-${CAJON[this.quien]}`, JSON.stringify(this.recuerdos));
    } catch {
      // Los recuerda mientras dure la partida.
    }
  }

  /** Qué hace ahora que está a solas. */
  async decidir(recientes: string[]): Promise<Plan | undefined> {
    if (!SERVIDOR) return;
    const respuesta = await fetch(SERVIDOR, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ con: this.quien, turnos: this.turnos, situacion: this.ahora(), recientes }),
      signal: AbortSignal.timeout(20_000),
    });
    if (!respuesta.ok) return;
    const primero = JSON.parse((await respuesta.text()).split('\n')[0]!) as Mensaje;
    return 'plan' in primero ? primero.plan : undefined;
  }

  private ahora(): Situacion {
    const minutos = this.hablada === undefined ? undefined : (performance.now() - this.hablada) / 60_000;
    const { deYun, ...comun } = this.comun.hora();
    // Dónde está ella solo lo sabe quien la tiene cerca.
    return { ...this.situacion(), ...comun, estancia: dondeEsta(this.sitio), deYun: this.distancia < LA_TIENE ? deYun : undefined, minutos, recuerdos: this.recuerdos.notas };
  }

  /** Pide lo que contesta a eso. */
  pedir(corte: AbortSignal, turnos: Turno[], momento?: Momento) {
    return fetch(SERVIDOR, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ con: this.quien, turnos, situacion: { ...this.ahora(), momento } }),
      signal: corte,
    }).catch(() => undefined);
  }

  /**
   * Pide su respuesta, si no venía ya pedida, y la hace sonar. La oyen todos los del corro. `alSaberlo`: ya se sabe entera,
   * aunque aún esté sonando. Devuelve lo que decide hacer, si se mueve.
   */
  async responder(
    corte: AbortSignal,
    { dicho, momento, respuesta: pidiendo, alSaberlo }: { dicho?: string; momento?: Momento; respuesta?: Promise<Response | undefined>; alSaberlo?: (texto: string) => void },
  ): Promise<string | undefined> {
    const fallo = () => new Error('Ahora no puede contestarte. Prueba otra vez.');
    const nuevos: Turno[] = dicho ? [{ de: 'ella', texto: dicho }] : [];
    // Para ella, la espera empieza cuando se calla.
    const pedida = dicho ? this.comun.dictado.callada : performance.now();
    const respuesta = await (pidiendo ?? this.pedir(corte, this.conDicho(...nuevos), momento));
    if (!respuesta?.ok || !respuesta.body) throw fallo();

    // Solo se recuerda lo que ha llegado a oírse: si lo interrumpe, el resto no se ha dicho.
    let contestado: Turno | undefined;
    const oyentes = this.comun.corro(this).filter((c) => c !== this);
    const oidos: Turno[] = [];
    const oida = (texto: string, cara?: Semblante) => {
      if (corte.aborted) return;
      this.poner(cara);
      if (!contestado) this.comun.espera = (performance.now() - pedida) / 1000;
      this.estado = 'habla';
      this.hablada = performance.now();
      if (momento && this.cerca && !this.enMarcha) this.queda = SOBREMESA;
      if (contestado) {
        for (const t of [contestado, ...oidos]) t.texto += ` ${texto}`;
        for (const c of [this, ...oyentes]) c.guardar();
        return;
      }
      this.apuntar(...nuevos, (contestado = { de: 'personaje', texto, cara }));
      for (const c of oyentes) {
        const oido: Turno = { de: 'otro', quien: this.quien, texto };
        oidos.push(oido);
        c.apuntar(...nuevos.map((t) => ({ ...t })), oido);
      }
    };
    const sonando: Promise<void>[] = [];
    let entera = false;
    let hace: string | undefined;
    let todo = '';
    const lector = respuesta.body.pipeThrough(new TextDecoderStream()).getReader();
    let resto = '';
    while (true) {
      const { done, value } = await lector.read().catch(() => ({ done: true, value: undefined }));
      if (done) break;
      const lineas = (resto + value).split('\n');
      resto = lineas.pop()!;
      for (const linea of lineas) {
        const mensaje = JSON.parse(linea) as Mensaje | { fin: true };
        if ('fin' in mensaje) entera = true;
        else if ('hace' in mensaje) hace = mensaje.hace;
        else if ('texto' in mensaje) {
          todo += ` ${mensaje.texto}`;
          sonando.push(this.comun.altavoz.decir(mensaje.audio, () => oida(mensaje.texto, mensaje.cara), corte, mensaje.tono));
        }
      }
    }
    if (entera && todo.trim()) alSaberlo?.(todo.trim());
    await Promise.all(sonando);
    if (corte.aborted) return;
    if (!entera && !contestado) throw fallo();
    if (contestado) this.hablada = performance.now();
    if (!hace || !contestado) return;
    contestado.hace = hace;
    this.guardar();
    this.alActuar(hace);
    return hace;
  }

  private guardar() {
    this.turnos.splice(0, Math.max(0, this.turnos.length - RECUERDOS));
    try {
      localStorage.setItem(this.memoria, JSON.stringify(this.turnos));
    } catch {
      // Sin sitio o en modo privado: lo recuerda solo mientras dure la partida.
    }
  }
}
