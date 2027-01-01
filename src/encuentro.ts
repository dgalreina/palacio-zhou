import type * as THREE from 'three/webgpu';
import type { Frase, Lado, Linea, Momento, Presente, Situacion, Turno } from '../servidor/charla';
import type { Quien } from '../servidor/personas';
import { aTexto, type Charla, type Charlas } from './charla';
import { distanciaLibre, type Bloque } from './colisiones';
import type { Furen } from './furen';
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
/** Y si los porteadores están a más de esto de ella. */
const SIN_TESTIGOS = 5;
/** Hasta dónde sabe cada uno que está el otro, si no hay pared por medio: mire o no hacia allí. */
const PRESENTE = 13;
const OJOS = 1.5;
/** Hasta dónde distingue a los porteadores. */
const A_LA_VISTA = 25;
/** Grados de la reverencia de cada uno: a un príncipe se le hace más honda. */
const REVERENCIA = { shen: 24, dan: 9 } as const;
/** Segundos hasta que vuelven a tener ganas de charla, y las frases que caben en una, antes de que Shen se despida. */
const OTRA_CHARLA = 420;
const LINEAS = 8;
/** A menos de esto se dan cuenta de que ella los oye. */
const LA_NOTAN = 9;
/** A menos de esto de ella, los dos están en la misma charla; y una vez en ella, hasta algo más lejos. */
const CORRO = 5;
const CORRO_SUELTA = 6.5;
const GUARDADO = 'intendente-vistos';
const HABLADO = 'charla-entre-intendente';
/** Segundos hasta que Dan o Shen vuelven a pararse con la furen, y lo que ella inclina la cabeza. */
const OTRO_CORTEJO = 420;
const VENIA_DAMA = 6;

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
 * Los dos hablan entre ellos aunque ella no esté. Con los tres juntos hay una sola charla (`corro`, en src/charla.ts): todos oyen todo y contesta quien toque.
 */
export class Encuentro {
  private readonly recuerdo = recordar();
  private rato = 0;
  private hastaSaludo = 0;
  private hastaVistos = 0;
  private hastaCharla = 0;
  /** Lo último que hablaron sin ella. */
  private hablado = recordarCharla();
  /** Hay una escena en marcha: no empieza otra. */
  private enEscena = false;
  private reloj = 0;
  private loVe = false;
  private loVeDan = false;
  /** No hay pared entre los dos. */
  private seTienen = false;
  private losTres = false;
  /** A quienes se les ha vuelto la cara hacia el que habla. */
  private mirando: Personaje[] = [];
  /** Se lo está diciendo a ella: cuando suene su voz, estará dicho. */
  private diciendolo = false;

  constructor(
    charlas: Charlas,
    private readonly dan: Personaje,
    private readonly shen: Personaje,
    private readonly vida: Vida,
    private readonly ronda: Ronda,
    private readonly deDan: Charla,
    private readonly deShen: Charla,
    private readonly ella: THREE.Vector3,
    private readonly bloques: readonly Bloque[],
    private readonly mozos: readonly Personaje[],
    private readonly furen: Furen,
    private readonly dama: Personaje,
  ) {
    const deDama = (this.deDama = furen.charla);
    const [suya, laOtra, laDeElla] = [deDan.situacion, deShen.situacion, deDama.situacion];
    deDan.situacion = () => ({ ...suya(), presentes: this.presentes(dan, [shen, 'shen'], [dama, 'miying']), palanquin: this.palanquin(dan), antes: this.hablado });
    deShen.situacion = () => ({ ...laOtra(), ...this.loDeShen() });
    deDama.situacion = () => ({ ...laDeElla(), presentes: this.presentes(dama, [dan, 'dan'], [shen, 'shen']) });
    ronda.encargo = () => this.encargo;
    charlas.corro = (c) => (this.corrillo.includes(c) ? this.corrillo : [c]);
  }

  /** Lo que tiene que decirle a ella, si Dan no puede oírlo. */
  private get encargo() {
    if (!this.recuerdo.pendiente || !this.enPrivado) return;
    return this.recuerdo.veces === 1 ? 'aviso' : 'insiste';
  }

  private get enPrivado() {
    const p = this.dan.grupo.position;
    if (this.mozos.some((m) => this.ella.distanceTo(m.grupo.position) < SIN_TESTIGOS)) return false;
    // Ni con la furen cerca, que es la que más cuenta.
    if (this.ella.distanceTo(this.dama.grupo.position) < EN_PRIVADO) return false;
    return this.ella.distanceTo(p) > EN_PRIVADO || Math.abs(this.ella.y - p.y) > 2;
  }

  private get separados() {
    return this.dan.grupo.position.distanceTo(this.shen.grupo.position);
  }

  private hastaDama = { shen: 0, dan: 0 };
  /** Los que están con ella en la misma charla. */
  private corrillo: Charla[] = [];
  private readonly deDama: Charla;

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

  /** Los otros que estén ahí, y a qué lado le quedan: con ella delante, él está vuelto hacia ella. */
  private presentes(yo: Personaje, ...otros: readonly (readonly [Personaje, Quien])[]): Presente[] {
    if (yo.ausente) return [];
    const a = yo.grupo.position;
    const frente = this.ella.distanceTo(a) < CORRO ? Math.atan2(this.ella.x - a.x, this.ella.z - a.z) : yo.grupo.rotation.y;
    return otros.flatMap(([otro, quien]): Presente[] => {
      const b = otro.grupo.position;
      if (otro.ausente || !this.seVen(a, b)) return [];
      const giro = Math.atan2(b.x - a.x, b.z - a.z) - frente;
      const angulo = Math.atan2(Math.sin(giro), Math.cos(giro));
      const lado: Lado = Math.abs(angulo) < 0.6 ? 'delante de ti' : Math.abs(angulo) > 2.4 ? 'detrás de ti' : angulo < 0 ? 'a tu derecha' : 'a tu izquierda';
      return [{ quien, metros: a.distanceTo(b), lado }];
    });
  }

  /** Metros hasta los porteadores, si no hay pared por medio: con ellos a la vista, no puede decir que allí no hay nadie. */
  private palanquin({ grupo }: Personaje): number | undefined {
    const o = grupo.position;
    const ve = ({ grupo: { position: p } }: Personaje) => {
      const lejos = p.distanceTo(o);
      return lejos < A_LA_VISTA && distanciaLibre(this.bloques, { x: o.x, y: o.y + OJOS, z: o.z }, { x: (p.x - o.x) / lejos, y: (p.y - o.y) / lejos, z: (p.z - o.z) / lejos }, lejos, 0) >= lejos - 0.4;
    };
    return this.mozos.some(ve) ? Math.min(...this.mozos.map((m) => m.grupo.position.distanceTo(o))) : undefined;
  }

  private loDeShen(): Partial<Situacion> {
    this.diciendolo = !!this.encargo;
    return {
      antes: this.hablado,
      vistos: this.recuerdo.veces,
      aviso: this.recuerdo.pendiente && this.enPrivado,
      juntos: this.seTienen && this.separados < SE_FIJA + 1 && this.juntos,
      presentes: this.presentes(this.shen, [this.dan, 'dan'], [this.dama, 'miying']),
      palanquin: this.palanquin(this.shen),
    };
  }

  actualizar(dt: number) {
    this.hastaSaludo -= dt;
    this.hastaVistos -= dt;
    this.hastaCharla -= dt;
    this.hastaDama.shen -= dt;
    this.hastaDama.dan -= dt;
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
      this.seTienen = !this.shen.ausente && this.seVen(this.dan.grupo.position, this.shen.grupo.position);
      this.juntarse();
    }
    if (!this.enEscena) this.atenderse();
    if (this.enEscena) return;
    const conDama = (['shen', 'dan'] as const).find((q) => this.puedeCortejar(q));
    if (conDama) return void this.escena(() => this.cortejar(conDama));
    if (!this.ronda.libre) return;
    const lejos = this.separados;
    const seEntera = this.loVe || (lejos < OYE && this.aLaPar && this.deDan.conversando);
    if (this.rato > UN_RATO && this.hastaVistos <= 0 && seEntera) void this.escena(() => this.sorprender());
    // Si están a solas, lo primero es eso: no va a saludarlos y luego hacer como que no los ha visto.
    else if (this.hastaSaludo <= 0 && !(this.juntos && this.hastaVistos <= 0) && this.loVe && lejos < SE_FIJA && this.aLaPar && !this.enEscalera) void this.escena(() => this.cumplimentar());
  }

  private seVen(a: THREE.Vector3, b: THREE.Vector3) {
    const lejos = a.distanceTo(b) || 1;
    if (lejos > PRESENTE) return false;
    const d = { x: (b.x - a.x) / lejos, y: (b.y - a.y) / lejos, z: (b.z - a.z) / lejos };
    return distanciaLibre(this.bloques, { x: a.x, y: a.y + OJOS, z: a.z }, d, lejos, 0) >= lejos - 0.1;
  }

  /** Quiénes están lo bastante cerca de ella y unos de otros para estar en la misma charla: Dan, Shen y la furen. */
  private juntarse() {
    const cerca = (
      [
        [this.deDan, this.dan],
        [this.deShen, this.shen],
        [this.deDama, this.dama],
      ] as const
    ).filter(([c, p]) => {
      const dentro = this.corrillo.includes(c);
      // La furen que pasa de largo no se mete.
      if (p === this.dama && !dentro && p.caminante.andando) return false;
      const { position } = p.grupo;
      return !p.ausente && this.ella.distanceTo(position) < (dentro ? CORRO_SUELTA : CORRO) && Math.abs(this.ella.y - position.y) < 1.2;
    });
    const juntos = cerca.filter(([, p]) => cerca.some(([, q]) => q !== p && this.seVen(p.grupo.position, q.grupo.position)));
    this.corrillo = juntos.map(([c]) => c);
    this.losTres = this.corrillo.includes(this.deDan) && this.corrillo.includes(this.deShen);
  }

  /** En una charla de varios, los que callan miran al que habla. */
  private atenderse() {
    const todos = [this.dan, this.shen, this.dama];
    const habla = this.corrillo.find((c) => c.conversando && c.estado === 'habla');
    const quien = habla && (habla === this.deDan ? this.dan : habla === this.deShen ? this.shen : this.dama);
    const callan = quien ? todos.filter((p) => p !== quien && this.corrillo.includes(this.deQuien(p))) : [];
    for (const p of this.mirando) if (!callan.includes(p)) p.mira = undefined;
    this.mirando = callan;
    for (const p of callan) p.mira = quien!.grupo.position;
  }

  private deQuien(p: Personaje) {
    return p === this.dan ? this.deDan : p === this.shen ? this.deShen : this.deDama;
  }

  /** Dan o Shen se cruzan con la furen y no tienen otra cosa entre manos. */
  private puedeCortejar(quien: 'shen' | 'dan') {
    const el = quien === 'shen' ? this.shen : this.dan;
    const [a, b] = [el.grupo.position, this.dama.grupo.position];
    if (this.hastaDama[quien] > 0 || el.ausente || !this.furen.libre || a.distanceTo(b) > SE_FIJA || Math.abs(a.y - b.y) > 1.2) return false;
    if (quien === 'shen' ? !this.ronda.libre : this.vida.conElla || this.deDan.conversando || !!this.deDan.interlocutor) return false;
    return el.caminante.escalera <= 0.1 && this.dama.caminante.escalera <= 0.1 && alcanzaAVer(el, b, this.bloques);
  }

  /** Él la saluda y ella contesta; si no tiene prisa, cruzan una frase más cada uno. La acaba ella. */
  private async cortejar(quien: 'shen' | 'dan') {
    const { dama } = this;
    const el = quien === 'shen' ? this.shen : this.dan;
    const deEl = this.deQuien(el);
    this.hastaDama[quien] = OTRO_CORTEJO;
    const pararse = () => {
      if (quien === 'shen') this.ronda.detener(dama.grupo.position);
      else this.vida.detener(dama.grupo.position);
      this.furen.detener(el.grupo.position);
      el.mira = dama.grupo.position;
      dama.mira = el.grupo.position;
    };
    let empezado = false;
    const alEmpezar = () => {
      empezado = true;
      pararse();
      el.reverencia(REVERENCIA[quien]);
      window.setTimeout(() => dama.reverencia(VENIA_DAMA), 900);
    };
    if (!this.vida.hayAlguien) {
      alEmpezar();
      return pasan(3);
    }
    const guion = (
      [
        [quien, 'saluda-dama'],
        ['miying', 'contesta-senor'],
        [quien, 'habla-dama'],
        ['miying', 'despide-dama'],
      ] as const
    ).slice(0, quien === 'shen' && this.ronda.seVa ? 2 : 4);
    const lineas: Linea[] = [];
    const pensar = (i: number) => {
      const [de, momento] = guion[i]!;
      return this.pensar(de, de === quien ? 'miying' : quien, momento, lineas);
    };
    let pensado = false;
    let toca = pensar(0);
    void toca.then(() => (pensado = true));
    // Mientras piensa qué decir, sigue andando hasta tenerla delante.
    const lejos = () => el.grupo.position.distanceTo(dama.grupo.position);
    for (let t = 0; t < 8 && lejos() > SE_PARA && !pensado; t += 0.1) await pasan(0.1);
    if (lejos() > SE_FIJA + 1 || !this.furen.libre) return void (this.hastaDama[quien] = REINTENTO);
    pararse();
    for (let i = 0; i < guion.length; i++) {
      const frases = await toca;
      const siguen = (quien === 'dan' || this.ronda.parado) && !deEl.conversando && this.furen.libre && lejos() < SE_FIJA + 2;
      if (!frases || !siguen) break;
      const [de] = guion[i]!;
      const linea: Linea = { quien: de, texto: aTexto(frases) };
      lineas.push(linea);
      if (i + 1 < guion.length) toca = pensar(i + 1);
      if (!(await (de === quien ? deEl : this.deDama).soltar(frases, i ? {} : { alEmpezar }))) {
        lineas.pop();
        break;
      }
      // Delante de Yun: los dos lo recuerdan como parte de la charla con ella.
      if (this.ella.distanceTo(el.grupo.position) < CORRO_SUELTA) {
        const [suya, otra] = de === quien ? [deEl, this.deDama] : [this.deDama, deEl];
        suya.apuntar({ de: 'personaje', texto: linea.texto });
        otra.apuntar({ de: 'otro', quien: de, texto: linea.texto });
      }
      await pasan(0.25 + Math.random() * 0.5);
    }
    if (!empezado) {
      alEmpezar();
      return pasan(3);
    }
    if (lineas.length < 4) return;
    void deEl.aprender(turnosDe(quien, lineas), 'miying');
    void this.deDama.aprender(turnosDe('miying', lineas), quien);
  }

  /** Pase lo que pase, al acabar cada uno sigue con lo suyo. */
  private async escena(hacer: () => Promise<void>) {
    this.enEscena = true;
    this.mirando = [];
    try {
      await hacer();
    } finally {
      this.shen.mira = this.dan.mira = this.dama.mira = undefined;
      this.furen.soltar();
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
      this.apuntar('shen', texto);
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
      const saludo = conElla ? this.deShen.pensar('cruce') : this.pensar('shen', 'dan', 'cruce', []);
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
    if (conElla) this.apuntar('shen', saludo);
    if (!conElla && this.hastaCharla <= 0 && !this.ronda.seVa) return this.conversar(saludo);
    // Estando ella con Dan, el saludo ha sido para los dos.
    if (conElla) this.ronda.saludados();
    const alSaludo = this.deDan.conDicho(...(conElla ? [] : [{ de: 'otro', quien: 'shen', texto: saludo } as const]));
    const respuesta = await this.deDan.pensar('contesta', alSaludo, { mudo: !this.ellaOye });
    if (respuesta && (await this.deDan.soltar(respuesta, { sigueElla: true })) && conElla) this.apuntar('dan', aTexto(respuesta));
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
  private pensar(quien: Quien, entre: Quien, momento: Momento, lineas: readonly Linea[], oida?: boolean) {
    const charlan = [quien, entre].map((q) => (q === 'dan' ? this.dan : q === 'shen' ? this.shen : this.dama));
    const aMenos = (metros: number) => charlan.some((p) => this.ella.distanceTo(p.grupo.position) < metros);
    return this.deQuien(charlan[0]!).pensar(momento, turnosDe(quien, lineas), { entre, mudo: !aMenos(ELLA_OYE), oida: oida ?? (entre === 'miying' || quien === 'miying' ? aMenos(LA_NOTAN) : this.laNotan) });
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
    let toca = this.pensar(quien, 'shen', momento, lineas, oida);
    this.hastaCharla = OTRA_CHARLA;
    this.ronda.arrimarse(this.dan.grupo.position);
    while (this.siguenHablando) {
      let frases = await toca;
      if (!oida && this.laNotan) {
        // Acaban de verla: lo que iba a decir se lo calla.
        oida = true;
        this.shen.mira = this.dan.mira = undefined;
        frases = await this.pensar(quien, quien === 'dan' ? 'shen' : 'dan', momento, lineas, true);
        this.mirarse();
      }
      if (!frases || !this.siguenHablando) break;
      const linea: Linea = { quien, texto: aTexto(frases) };
      const ultima = momento === 'despide';
      const otro: Quien = quien === 'dan' ? 'shen' : 'dan';
      const seVa: boolean = otro === 'shen' && (performance.now() > hasta || lineas.length >= LINEAS);
      const luego: Momento = momento === 'tengo-que-irme' ? 'despide' : seVa ? 'tengo-que-irme' : 'conversa';
      if (!ultima) toca = this.pensar(otro, quien, luego, [...lineas, linea], oida);
      if (!(await (quien === 'dan' ? this.deDan : this.deShen).soltar(frases))) break;
      lineas.push(linea);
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

  /** Lo ha dicho delante de Yun: los dos lo recuerdan como parte de la charla con ella. */
  private apuntar(quien: Quien, texto: string) {
    const [suya, otra] = quien === 'dan' ? [this.deDan, this.deShen] : [this.deShen, this.deDan];
    suya.apuntar({ de: 'personaje', texto });
    otra.apuntar({ de: 'otro', quien, texto });
  }
}

/** Lo hablado entre ellos, visto por uno: lo del otro va donde iría lo de ella. */
const turnosDe = (quien: Quien, lineas: readonly Linea[]) => lineas.map((l): Turno => ({ de: l.quien === quien ? 'personaje' : 'ella', texto: l.texto }));

const pasan = (segundos: number) => new Promise<void>((sigue) => setTimeout(sigue, segundos * 1000));
