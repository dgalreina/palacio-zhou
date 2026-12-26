import type * as THREE from 'three/webgpu';
import type { Frase, Mensaje, Momento, Plan, Situacion, Turno } from '../servidor/charla';
import type { Quien } from '../servidor/personas';
import { Altavoz } from './altavoz';
import { Dictado } from './dictado';
import type { Animo } from './expresion';

/** El servidor de las conversaciones. El de la web publicada está en .env.production. */
const SERVIDOR: string = import.meta.env.VITE_CHARLA ?? (import.meta.env.DEV ? '/api/charla' : '');
/** A qué distancia se puede empezar a hablar y a cuál se corta la charla. */
const CERCA = 2.6;
const LEJOS = 7;
const RECUERDOS = 40;
/** Segundos de silencio hasta que la cámara vuelve a su sitio. */
const SOBREMESA = 9;
/** Cuánto se espera a que conteste cuando es él quien ha hablado, en segundos. */
const PENDIENTE = 25;
/** Se repasa lo hablado, para no olvidarlo, tras estos segundos sin hablar y con estas intervenciones nuevas; o ya, si son muchas. */
const REPOSO = 12;
const REPASO = 4;
const REPASO_YA = 30;
const CUENTA = 'gemini-hoy';
/** El cupo de Google se renueva a medianoche de California. */
const hoy = () => new Date().toLocaleDateString('en-CA', { timeZone: 'America/Los_Angeles' });
/** Gemini manda WAV y la voz de reserva, MP3: por ahí se sabe quién habla. */
const esGemini = (audio: string) => audio.startsWith('UklG');

const pasan = (segundos: number) => new Promise<void>((sigue) => setTimeout(sigue, segundos * 1000));
/** Lo que se tarda en decir algo, para cuando no se oye. */
const LETRAS_POR_SEGUNDO = 13;
export const aTexto = (frases: readonly Frase[]) => frases.map((f) => f.texto).join(' ').trim();
const clamp = (v: number, a: number, b: number) => Math.min(b, Math.max(a, v));

type Estado = Animo['estado'];
const ROTULOS: Record<Estado, string> = { libre: 'Hablar', escucha: 'Te escucha…', piensa: '…', habla: 'Interrumpir' };

/** Dónde guarda cada uno lo suyo. Shen estrenó cajón al cambiar de oficio: con lo hablado de antes, seguía con las mismas manías. */
const CAJON: Record<Quien, string> = { dan: 'dan', shen: 'intendente' };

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
  private voz?: string;
  espera?: number;
  /** A quien estaba escuchándola cuando otro se metió por medio, para que vuelva a escucharla. */
  interrumpida?: Charla;

  constructor() {
    this.boton.id = 'hablar';
    this.boton.type = 'button';
    this.aviso.id = 'aviso';
    this.aviso.setAttribute('role', 'status');
    this.boton.hidden = this.aviso.hidden = true;
    document.body.append(this.boton, this.aviso);
    if (!SERVIDOR) return;
    this.boton.addEventListener('click', () => this.actual?.pulsar());
    window.addEventListener('keydown', (e) => {
      if (e.code === 'KeyE' && !e.repeat && !e.ctrlKey && !e.metaKey && !e.altKey) this.actual?.pulsar();
    });
    window.addEventListener('mando-hablar', () => this.actual?.pulsar());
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

  con(quien: Quien, sitio: THREE.Vector3) {
    const charla = new Charla(this, quien, sitio);
    this.todas.push(charla);
    return charla;
  }

  /** En cada fotograma: quién tiene el botón. Manda la conversación en marcha y, si no hay, el que esté más cerca. */
  actualizar(ella: THREE.Vector3, dt: number, enMarcha: boolean) {
    if (!SERVIDOR) return;
    const lejos = (c: Charla) => ella.distanceTo(c.sitio);
    const elegida = this.todas.find((c) => c.conversando) ?? this.todas.reduce((a, b) => (lejos(b) < lejos(a) ? b : a));
    for (const c of this.todas) c.actualizar(lejos(c), dt, enMarcha, c === elegida);
    this.actual = elegida.cerca ? elegida : undefined;
    this.boton.hidden = !this.actual;
    if (!this.actual) return;
    const { estado, rotulo } = this.actual;
    if (this.boton.dataset.estado !== estado) this.boton.dataset.estado = estado;
    if (this.boton.textContent !== rotulo) this.boton.textContent = rotulo;
  }

  /** Alguien está hablando, escuchando o a punto. */
  get ocupada() {
    return this.todas.some((c) => c.activa);
  }

  /** Se puede intervenir sin pisar a nadie: nadie habla y ella, si la escuchan, no ha empezado. */
  get hueco() {
    return this.todas.every((c) => !c.activa || (c.estado === 'escucha' && !this.dictado.oyendo));
  }

  /** La conversación en que están cara a cara. */
  get enCara() {
    return this.todas.find((c) => c.interlocutor);
  }

  /** Corta lo que esté sonando, sea de quien sea. */
  callar() {
    for (const c of this.todas) if (c.activa) c.cortar();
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

  /** Para el letrero de medir: qué voz ha sonado, lo que tardó en empezar y las respuestas de Gemini gastadas en este aparato. */
  get medidas() {
    return { voz: this.voz, espera: this.espera, gemini: this.gastadas() };
  }

  private gastadas(): number {
    try {
      const [dia, cuantas] = (localStorage.getItem(CUENTA) ?? '').split(' ');
      return dia === hoy() ? Number(cuantas) || 0 : 0;
    } catch {
      return 0;
    }
  }

  contar() {
    try {
      localStorage.setItem(CUENTA, `${hoy()} ${this.gastadas() + 1}`);
    } catch {
      // Sin almacén, no se cuentan.
    }
  }

  suena(audio: string) {
    this.voz = esGemini(audio) ? 'Gemini' : 'la de reserva';
  }
}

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
  /** Ha terminado de contestarle a ella. */
  alContestar: (dicho: string, contestado: string) => void = () => {};
  /** Dónde está y qué hacía. */
  situacion: () => Situacion = () => ({});
  private enMarcha = false;
  private murmura = false;
  /** Habla, pero no con ella: ni cámara ni turno que contestar. */
  private aparte = false;

  constructor(
    private readonly comun: Charlas,
    private readonly quien: Quien,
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
    this.callados = this.activa ? 0 : this.callados + dt;
    const { nuevas } = this.recuerdos;
    if (!this.repasando && (nuevas >= REPASO_YA || (nuevas >= REPASO && this.callados > REPOSO))) void this.repasar();
    this.pendiente = Math.max(0, this.pendiente - dt);
    // Si echa a andar, la cámara vuelve con ella, aunque sigan hablando.
    if (enMarcha) this.queda = 0;
    else if (this.queda > 0) this.queda = this.estado === 'libre' ? this.queda - dt : SOBREMESA;
    if (this.activa) this.comun.altavoz.alejar(clamp(1.15 - distancia / 14, 0.12, 1) * (this.murmura ? 0.5 : 1));
    const cerca = elegida && !this.murmura && distancia < (this.estado === 'libre' && !this.pendiente ? CERCA : LEJOS);
    if (cerca === this.cerca) return;
    this.cerca = cerca;
    if (!cerca) {
      if (!this.aparte) this.cortar();
      this.queda = 0;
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
    return this.estado === 'escucha';
  }

  /** Cómo está el personaje ahora mismo, para mover su boca y sus gestos. */
  animo(): Animo {
    // Si no habla él, lo que suena es de otro.
    return { estado: this.estado, ...(this.activa ? this.comun.altavoz.voz() : { fuerza: 0, redonda: 0 }) };
  }

  cortar() {
    this.corte.abort();
    // El micrófono y el altavoz pueden estar con otro.
    if (this.activa) {
      this.comun.dictado.cortar();
      this.comun.altavoz.callar();
    }
    this.pendiente = 0;
    this.murmura = this.aparte = false;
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
    let sigue = false;
    try {
      const dicho = await this.comun.dictado.escuchar();
      if (corte.aborted) return;
      if (dicho) {
        this.comun.oidoSolo = true;
        this.pendiente = 0;
        this.intervenciones++;
        this.estado = 'piensa';
        this.comun.altavoz.despertar('playback');
        sigue = !(await this.responder(corte, dicho)) && this.comun.oidoSolo;
      } else if (!solo) this.comun.avisar('No te he oído. Pulsa y habla.');
    } catch (error) {
      if (corte.aborted) return;
      // Si el navegador no deja abrir el micrófono sin un toque, no se insiste: queda el botón.
      if (solo) this.comun.oidoSolo = false;
      else this.comun.avisar(error instanceof Error ? error.message : String(error));
    }
    if (corte.aborted) return;
    if (sigue && this.cerca && !this.enMarcha) return this.escucharle(corte);
    this.estado = 'libre';
  }

  /** Sigue la charla sin tener que volver a pulsar. */
  private escucharle(corte: AbortSignal) {
    this.comun.altavoz.despertar();
    return this.conversar(corte, true);
  }

  /** El navegador no deja sonar nada hasta que se levanta el dedo de la pantalla: si lo intentan antes, el saludo se pierde. */
  get puedeHablar() {
    return !!SERVIDOR && this.comun.altavoz.listo && (!!this.murmura || !this.comun.ocupada);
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
      hace = await this.responder(corte, undefined, momento);
    } catch {
      // Se queda con las ganas de hablar.
    }
    const hablo = this.hablada !== antes;
    if (corte.aborted) return hablo;
    if (hablo && momento !== 'se-va' && momento !== 'no-sigue') {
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
    await this.comun.altavoz.decir(voz, () => this.comun.suena(voz), corte).catch(() => {});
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
      if (frases.length && esGemini(frases[0]!.audio)) this.comun.contar();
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
      await pasan(1 + aTexto(frases).length / LETRAS_POR_SEGUNDO);
    } else {
      const suena = (audio: string, primera: boolean) => () => {
        this.comun.suena(audio);
        if (primera) alEmpezar();
      };
      await Promise.all(frases.map(({ audio }, i) => altavoz.decir(audio, suena(audio, !i), corte))).catch(() => {});
    }
    if (corte.aborted) return false;
    this.aparte = false;
    this.estado = 'libre';
    if (sigueElla) this.comun.interrumpida?.volverAEscuchar();
    return true;
  }

  /** Piensa y dice de una vez algo que no es para ella. */
  async terciar(momento: Momento, alEmpezar?: () => void): Promise<string | undefined> {
    if (!this.comun.altavoz.listo || this.activa) return;
    const frases = await this.pensar(momento);
    return frases && (await this.soltar(frases, { alEmpezar })) ? aTexto(frases) : undefined;
  }

  private volverAEscuchar() {
    this.comun.interrumpida = undefined;
    if (this.activa || !this.cerca || this.enMarcha || !this.comun.oidoSolo) return;
    void this.escucharle((this.corte = new AbortController()).signal);
  }

  /** Ha dicho algo delante de ella sin que fuera su turno: también es parte de la charla. */
  recordarDicho(texto: string) {
    this.turnos.push({ de: 'personaje', texto });
    this.recuerdos.nuevas++;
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
    return { ...this.situacion(), minutos, recuerdos: this.recuerdos.notas };
  }

  /** Pide su respuesta y la hace sonar. Devuelve lo que decide hacer, si se mueve. */
  private async responder(corte: AbortSignal, dicho?: string, momento?: Momento): Promise<string | undefined> {
    const fallo = () => new Error('Ahora no puede contestarte. Prueba otra vez.');
    const nuevos: Turno[] = dicho ? [{ de: 'ella', texto: dicho }] : [];
    const pedida = performance.now();
    let gastada = false;
    const respuesta = await fetch(SERVIDOR, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ con: this.quien, turnos: [...this.turnos, ...nuevos], situacion: { ...this.ahora(), momento } }),
      signal: corte,
    }).catch(() => undefined);
    if (!respuesta?.ok || !respuesta.body) throw fallo();

    // Solo se recuerda lo que ha llegado a oírse: si lo interrumpe, el resto no se ha dicho.
    let contestado: Turno | undefined;
    const oida = (texto: string, audio: string) => {
      if (corte.aborted) return;
      this.comun.suena(audio);
      if (!contestado) this.comun.espera = (performance.now() - pedida) / 1000;
      this.estado = 'habla';
      this.hablada = performance.now();
      if (momento && this.cerca && !this.enMarcha) this.queda = SOBREMESA;
      if (!texto) return; // Solo la cola de lo que estaba diciendo.
      if (contestado) contestado.texto += ` ${texto}`;
      else {
        this.turnos.push(...nuevos, (contestado = { de: 'personaje', texto }));
        this.recuerdos.nuevas += nuevos.length + 1;
        this.guardarRecuerdos();
      }
      this.guardar();
    };
    const sonando: Promise<void>[] = [];
    let entera = false;
    let hace: string | undefined;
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
          if (!gastada && esGemini(mensaje.audio)) {
            gastada = true;
            this.comun.contar();
          }
          sonando.push(this.comun.altavoz.decir(mensaje.audio, () => oida(mensaje.texto, mensaje.audio), corte));
        }
      }
    }
    await Promise.all(sonando);
    if (corte.aborted) return;
    if (!entera && !contestado) throw fallo();
    if (contestado) this.hablada = performance.now();
    if (contestado && dicho) this.alContestar(dicho, contestado.texto);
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
