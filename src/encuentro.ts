import type * as THREE from 'three/webgpu';
import type { Frase, Linea, Momento, Situacion, Turno } from '../servidor/charla';
import type { Quien } from '../servidor/personas';
import { aTexto, type Charla } from './charla';
import type { Bloque } from './colisiones';
import type { Personaje } from './personaje';
import type { Ronda } from './ronda';
import { alcanzaAVer } from './sentidos';
import type { Vida } from './vida';

/** Yun y Dan a menos de esto, tratándose, están «juntos». */
const JUNTOS = 4.5;
/** Segundos que tienen que llevar juntos: cruzarse no es verse a solas. */
const UN_RATO = 3;
/** Hasta dónde los oye hablar Shen, aunque no los vea. */
const OYE = 7;
/** A esta distancia va pensando el saludo a Dan; a esta otra se para. */
const SE_FIJA = 7;
const SE_PARA = 4;
/** Desde dónde los oye ella: más lejos, hablan sin voz. */
const ELLA_OYE = 13;
/** Segundos hasta volver a saludarse y hasta que verlos juntos cuente otra vez. */
const OTRO_SALUDO = 300;
const OTRA_VEZ = 240;
/** Si no ha podido hacerse oír, lo intenta de nuevo al cabo de estos. */
const REINTENTO = 20;
/** Shen puede hablarle a ella de Dan si él está más lejos que esto. */
const EN_PRIVADO = 7;
/** Segundos que se tiene presente lo que ha dicho el otro. */
const RECIENTE = 40;
/** Grados de la reverencia de cada uno: a un príncipe se le hace más honda. */
const REVERENCIA = { shen: 24, dan: 9 } as const;
/** Segundos hasta que vuelven a tener ganas de charla, y las frases que caben en una, antes de que Shen se despida. */
const OTRA_CHARLA = 420;
const LINEAS = 8;
/** A menos de esto se dan cuenta de que ella los oye. */
const LA_NOTAN = 9;
/** Los tres juntos: a qué distancia, cuántas veces mete baza el que no habla y cada cuántos segundos como mucho. */
const CORRO = 5;
const BAZA = 0.5;
const OTRA_BAZA = 18;
const GUARDADO = 'intendente-vistos';
const HABLADO = 'charla-entre-intendente';

/** Lo que Shen recuerda de una visita a otra. */
interface Recuerdo {
  /** Las veces que los ha visto a solas. */
  veces: number;
  /** Aún tiene que decírselo a ella. */
  pendiente: boolean;
}

function guardar(donde: string, que: unknown) {
  try {
    localStorage.setItem(donde, JSON.stringify(que));
  } catch {
    // Sin almacén, lo recuerdan solo mientras dure la partida.
  }
}

function recordarCharla(): Linea[] {
  try {
    const lineas: unknown = JSON.parse(localStorage.getItem(HABLADO) ?? '[]');
    return Array.isArray(lineas) ? lineas : [];
  } catch {
    return [];
  }
}

function recordar(): Recuerdo {
  try {
    const { veces, pendiente } = JSON.parse(localStorage.getItem(GUARDADO) ?? '{}') as Partial<Recuerdo>;
    return { veces: Number.isInteger(veces) && veces! > 0 ? veces! : 0, pendiente: pendiente === true };
  } catch {
    return { veces: 0, pendiente: false };
  }
}

/**
 * Lo que pasa cuando Shen se cruza con Dan. Lo saluda como a un príncipe; y si lo encuentra a solas con Yun, la primera vez
 * se hace oír para darles tiempo y luego la avisa a ella. La segunda se lo vuelve a decir, preocupado. Después, solo se le nota. No los delata.
 * Los dos hablan entre ellos aunque ella no esté, y con los tres juntos habla cualquiera.
 */
export class Encuentro {
  private readonly recuerdo = recordar();
  private rato = 0;
  private hastaSaludo = 0;
  private hastaVistos = 0;
  private hastaCharla = 0;
  private hastaBaza = 0;
  /** Lo último que hablaron sin ella. */
  private hablado = recordarCharla();
  /** Hay una escena en marcha: no empieza otra. */
  private enEscena = false;
  private reloj = 0;
  private loVe = false;
  private loVeDan = false;
  private dicho?: { quien: Quien; texto: string; cuando: number };
  /** Se lo está diciendo a ella: cuando suene su voz, estará dicho. */
  private diciendolo = false;

  constructor(
    private readonly dan: Personaje,
    private readonly shen: Personaje,
    private readonly vida: Vida,
    private readonly ronda: Ronda,
    private readonly deDan: Charla,
    private readonly deShen: Charla,
    private readonly ella: THREE.Vector3,
    private readonly bloques: readonly Bloque[],
  ) {
    const [suya, laOtra] = [deDan.situacion, deShen.situacion];
    deDan.situacion = () => ({ ...suya(), ...(this.danSabeQueEsta ? { cerca: 'shen' as const } : {}), dijo: this.loQueDijo('shen'), antes: this.hablado });
    deShen.situacion = () => ({ ...laOtra(), ...this.loDeShen() });
    ronda.encargo = () => this.encargo;
    deDan.alContestar = (dicho, contestado) => void this.meterBaza('dan', dicho, contestado);
    deShen.alContestar = (dicho, contestado) => void this.meterBaza('shen', dicho, contestado);
  }

  /** Lo que tiene que decirle a ella, si Dan no puede oírlo. */
  private get encargo() {
    if (!this.recuerdo.pendiente || !this.enPrivado) return;
    return this.recuerdo.veces === 1 ? 'aviso' : 'insiste';
  }

  private get enPrivado() {
    const p = this.dan.grupo.position;
    return this.ella.distanceTo(p) > EN_PRIVADO || Math.abs(this.ella.y - p.y) > 2;
  }

  private get separados() {
    return this.dan.grupo.position.distanceTo(this.shen.grupo.position);
  }

  /** Los dos en la misma planta. */
  private get aLaPar() {
    return Math.abs(this.dan.grupo.position.y - this.shen.grupo.position.y) < 1.2;
  }

  /** En una escalera no se para uno a saludar. */
  private get enEscalera() {
    return this.dan.caminante.escalera > 0.1 || this.shen.caminante.escalera > 0.1;
  }

  private get juntos() {
    const p = this.dan.grupo.position;
    return this.ella.distanceTo(p) < JUNTOS && Math.abs(this.ella.y - p.y) < 1.2 && (this.vida.conElla || this.deDan.conversando || !!this.deDan.interlocutor);
  }

  private get danSabeQueEsta() {
    return !this.shen.ausente && (this.loVeDan || !!this.loQueDijo('shen')) && this.separados < 14;
  }

  private loQueDijo(quien: Quien) {
    const { dicho } = this;
    return dicho?.quien === quien && performance.now() - dicho.cuando < RECIENTE * 1000 ? dicho.texto : undefined;
  }

  private loDeShen(): Partial<Situacion> {
    const cerca = this.loVe && this.separados < SE_FIJA + 1;
    this.diciendolo = !!this.encargo;
    return {
      antes: this.hablado,
      vistos: this.recuerdo.veces,
      aviso: this.recuerdo.pendiente && this.enPrivado,
      juntos: cerca && this.juntos,
      ...(cerca ? { cerca: 'dan' as const, dijo: this.loQueDijo('dan') } : {}),
    };
  }

  actualizar(dt: number) {
    this.hastaSaludo -= dt;
    this.hastaVistos -= dt;
    this.hastaCharla -= dt;
    this.hastaBaza -= dt;
    const { juntos } = this;
    // Con él delante no están a solas: cuenta cuando se marcha y los vuelve a encontrar.
    if (juntos && (this.hastaVistos > 0 || !this.rato) && this.losTres) this.hastaVistos = Math.max(this.hastaVistos, OTRA_VEZ / 4);
    this.rato = juntos ? this.rato + dt : 0;
    if (this.diciendolo) {
      if (this.deShen.estado === 'habla' && this.deShen.conversando) this.contar(this.recuerdo.veces, false);
      if (this.deShen.estado === 'libre' || this.deShen.estado === 'habla') this.diciendolo = false;
    }
    this.reloj -= dt;
    if (this.reloj <= 0) {
      this.reloj = 0.2;
      this.loVe = !this.shen.ausente && alcanzaAVer(this.shen, this.dan.grupo.position, this.bloques);
      this.loVeDan = !this.shen.ausente && alcanzaAVer(this.dan, this.shen.grupo.position, this.bloques);
    }
    if (this.enEscena || !this.ronda.libre) return;
    const lejos = this.separados;
    const seEntera = this.loVe || (lejos < OYE && this.aLaPar && this.deDan.conversando);
    if (this.rato > UN_RATO && this.hastaVistos <= 0 && seEntera) void this.escena(() => this.sorprender());
    // Si están a solas, lo primero es eso: no va a saludarlos y luego hacer como que no los ha visto.
    else if (this.hastaSaludo <= 0 && !(this.juntos && this.hastaVistos <= 0) && this.loVe && lejos < SE_FIJA && this.aLaPar && !this.enEscalera) void this.escena(() => this.cumplimentar());
  }

  /** Pase lo que pase, al acabar cada uno sigue con lo suyo. */
  private async escena(hacer: () => Promise<void>) {
    this.enEscena = true;
    try {
      await hacer();
    } finally {
      this.shen.mira = this.dan.mira = undefined;
      this.ronda.soltar();
      this.vida.soltar();
      this.enEscena = false;
    }
  }

  private contar(veces: number, pendiente: boolean) {
    Object.assign(this.recuerdo, { veces, pendiente });
    guardar(GUARDADO, this.recuerdo);
  }

  private async sorprender() {
    const { veces, pendiente } = this.recuerdo;
    this.hastaVistos = REINTENTO;
    // Mientras no la haya avisado, vuelve a darles tiempo.
    if (veces === 0 || (veces === 1 && pendiente)) {
      const { x, y, z } = this.shen.grupo.position;
      const { cara } = this.shen;
      // Se para donde está y no los mira: que tengan tiempo.
      this.shen.mira = this.ella.clone().set(x + Math.sin(cara) * 4, y, z + Math.cos(cara) * 4);
      this.ronda.detener();
      const texto = await this.deShen.terciar('se-oye', () => (this.dan.mira = this.shen.grupo.position));
      if (!texto) return;
      this.anotar('shen', texto);
      this.hastaVistos = OTRA_VEZ;
      this.hastaSaludo = Math.max(this.hastaSaludo, 10);
      this.contar(1, true);
      await pasan(0.7);
      this.dan.mira = undefined;
      if (this.juntos) await this.deDan.tomarLaPalabra('disimula');
      await pasan(3);
      return;
    }
    // Ya está avisada: se para y los mira, preocupado, sin decir nada.
    this.hastaVistos = OTRA_VEZ;
    this.hastaSaludo = Math.max(this.hastaSaludo, 10);
    this.ronda.detener(this.dan.grupo.position);
    this.shen.mira = this.dan.grupo.position;
    this.contar(veces + 1, veces === 1);
    await pasan(1.5);
    if (this.loVeDan) this.dan.mira = this.shen.grupo.position;
    await pasan(2.5);
  }

  /** Se saludan con una reverencia y, si hace tiempo que no hablan, se quedan de charla. */
  private async cumplimentar() {
    this.hastaSaludo = OTRO_SALUDO;
    const conElla = this.juntos;
    const seParan = () => {
      this.ronda.detener(this.dan.grupo.position);
      this.vida.detener(this.shen.grupo.position);
      this.mirarse();
    };
    let empezado = false;
    const alEmpezar = () => {
      empezado = true;
      seParan();
      this.shen.reverencia(REVERENCIA.shen);
      window.setTimeout(() => this.dan.reverencia(REVERENCIA.dan), 900);
    };
    const conPalabras = this.vida.hayAlguien;
    let frases: Frase[] | undefined;
    let pensado = !conPalabras;
    if (conPalabras) {
      const saludo = conElla ? this.deShen.pensar('cruce') : this.pensar('shen', 'cruce', []);
      void saludo.then((f) => {
        frases = f;
        pensado = true;
      });
    }
    // Mientras piensa qué decir, sigue andando hasta tenerlo delante.
    for (let t = 0; t < 8 && this.separados > SE_PARA && !(conPalabras && pensado); t += 0.1) await pasan(0.1);
    if (this.separados > SE_FIJA + 1 || !this.ronda.libre) return void (this.hastaSaludo = REINTENTO);
    seParan();
    for (let t = 0; t < 20 && !pensado; t += 0.1) await pasan(0.1);
    if (!frases || !(await this.deShen.soltar(frases, { alEmpezar }))) {
      if (!empezado) alEmpezar();
      return pasan(3);
    }
    const saludo = aTexto(frases);
    this.anotar('shen', saludo);
    if (!conElla && this.hastaCharla <= 0) return this.conversar(saludo);
    // Estando ella con Dan, el saludo ha sido para los dos.
    if (conElla) this.ronda.saludados();
    const respuesta = await this.deDan.pensar('contesta', undefined, { mudo: !this.ellaOye });
    if (respuesta && (await this.deDan.soltar(respuesta, { sigueElla: true }))) this.anotar('dan', aTexto(respuesta));
    await pasan(0.6);
  }

  private mirarse() {
    this.shen.mira = this.dan.grupo.position;
    this.dan.mira = this.shen.grupo.position;
  }

  private get ellaOye() {
    return Math.min(this.ella.distanceTo(this.dan.grupo.position), this.ella.distanceTo(this.shen.grupo.position)) < ELLA_OYE;
  }

  /** Alguno de los dos la ha visto o la ha oído. */
  private get laNotan() {
    const cerca = (p: Personaje) => this.ella.distanceTo(p.grupo.position) < LA_NOTAN;
    return (this.vida.laNota && cerca(this.dan)) || (this.ronda.laNota && cerca(this.shen));
  }

  /** Siguen los dos ahí, y ella no se ha puesto a hablar con ninguno. */
  private get siguenHablando() {
    return this.ronda.parado && !this.deDan.conversando && !this.deShen.conversando && this.separados < SE_FIJA + 2;
  }

  /** Lo que diría uno al otro, según lo que llevan hablado. */
  private pensar(quien: Quien, momento: Momento, lineas: readonly Linea[], oida = this.laNotan) {
    return (quien === 'dan' ? this.deDan : this.deShen).pensar(momento, turnosDe(quien, lineas), { entre: quien === 'dan' ? 'shen' : 'dan', mudo: !this.ellaOye, oida });
  }

  /**
   * Hablan los dos, cada uno con su cabeza: mientras uno habla, el otro va pensando. Si se dan cuenta de que está ella,
   * cambian de tema. Quien la acaba es Shen, que tiene trabajo; Dan se quedaría toda la tarde.
   */
  private async conversar(saludo: string) {
    const lineas: Linea[] = [{ quien: 'shen', texto: saludo }];
    const hasta = performance.now() + this.ronda.rato * 1000;
    let quien: Quien = 'dan';
    let momento: Momento = 'conversa';
    let oida = this.laNotan;
    let toca = this.pensar(quien, momento, lineas, oida);
    this.hastaCharla = OTRA_CHARLA;
    this.ronda.arrimarse(this.dan.grupo.position);
    while (this.siguenHablando) {
      let frases = await toca;
      if (!oida && this.laNotan) {
        // Acaban de verla: lo que iba a decir se lo calla.
        oida = true;
        this.shen.mira = this.dan.mira = undefined;
        frases = await this.pensar(quien, momento, lineas, true);
        this.mirarse();
      }
      if (!frases || !this.siguenHablando) break;
      const linea: Linea = { quien, texto: aTexto(frases) };
      const ultima = momento === 'despide';
      const otro: Quien = quien === 'dan' ? 'shen' : 'dan';
      const seVa: boolean = otro === 'shen' && (performance.now() > hasta || lineas.length >= LINEAS);
      const luego: Momento = momento === 'tengo-que-irme' ? 'despide' : seVa ? 'tengo-que-irme' : 'conversa';
      if (!ultima) toca = this.pensar(otro, luego, [...lineas, linea], oida);
      if (!(await (quien === 'dan' ? this.deDan : this.deShen).soltar(frases))) break;
      lineas.push(linea);
      this.anotar(quien, linea.texto);
      if (ultima) break;
      await pasan(0.25 + Math.random() * 0.5);
      [quien, momento] = [otro, luego];
    }
    if (lineas.length < 2) return;
    this.hablado = lineas;
    guardar(HABLADO, lineas);
    if (lineas.length < 4) return;
    // Cada uno se queda con lo suyo. No hace falta esperarlos.
    void this.deDan.aprender(turnosDe('dan', lineas), 'shen');
    void this.deShen.aprender(turnosDe('shen', lineas), 'dan');
  }

  private anotar(quien: Quien, texto: string) {
    this.dicho = { quien, texto, cuando: performance.now() };
  }

  /** Ella habla con uno y el otro está delante: a veces mete baza, y si lo nombra, siempre. */
  private async meterBaza(quien: Quien, dicho: string, contestado: string) {
    const otro = quien === 'dan' ? 'shen' : 'dan';
    this.anotar(quien, contestado);
    if (this.enEscena || !this.losTres || !(otro === 'dan' ? this.vida.quieto : this.ronda.quieto)) return;
    const nombrado = (otro === 'dan' ? /\bDan\b|príncipe|alteza/ : /\b(shen|chen|intendente)\b/i).test(dicho);
    if (!nombrado && (this.hastaBaza > 0 || Math.random() > BAZA)) return;
    this.hastaBaza = OTRA_BAZA;
    const charla = otro === 'dan' ? this.deDan : this.deShen;
    const persona = otro === 'dan' ? this.dan : this.shen;
    const frases = await charla.pensar('baza', undefined, { cerca: quien, dijo: contestado, dijoElla: dicho });
    if (!frases || !this.losTres) return;
    persona.mira = this.ella;
    if (await charla.soltar(frases, { sigueElla: true })) {
      const texto = aTexto(frases);
      this.anotar(otro, texto);
      charla.recordarDicho(texto);
    }
    persona.mira = undefined;
  }

  /** Los tres en corro, o casi. */
  private get losTres() {
    const cerca = (p: Personaje) => !p.ausente && this.ella.distanceTo(p.grupo.position) < CORRO && Math.abs(this.ella.y - p.grupo.position.y) < 1.2;
    return cerca(this.dan) && cerca(this.shen) && this.aLaPar && (this.loVe || this.loVeDan);
  }
}

/** Lo hablado entre ellos, visto por uno: lo del otro va donde iría lo de ella. */
const turnosDe = (quien: Quien, lineas: readonly Linea[]) => lineas.map((l): Turno => ({ de: l.quien === quien ? 'personaje' : 'ella', texto: l.texto }));

const pasan = (segundos: number) => new Promise<void>((sigue) => setTimeout(sigue, segundos * 1000));
