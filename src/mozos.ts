import type * as THREE from 'three/webgpu';
import type { Lado, Linea, Momento, Presente, Semblante, Situacion } from '../servidor/charla';
import type { Quien } from '../servidor/personas';
import type { Puesto } from './caminante';
import { aTexto, type Charla, type Charlas } from './charla';
import type { Bloque } from './colisiones';
import type { Jugadora } from './jugadora';
import { Aguante, Compania, Escolta } from './compania';
import { ESPERA, vedado, type Espera } from './lugares';
import type { Gesto } from './gestos';
import { PALANQUIN } from './plano';
import type { Personaje } from './personaje';
import type { Ronda } from './ronda';
import type { Punto } from './rutas';
import { alcanzaAVer, Sentidos } from './sentidos';

/** Desde dónde la saludan, y a cuánto tiene que estar de Shitou, que es tímido, para que se atreva él. */
const SALUDO = 3.6;
const SE_ATREVE = 1.9;
/** Segundos sin tratarse para volver a saludarla. */
const REENCUENTRO = 150;
/** Si alguien acaba de hablar con ella, esperan esto antes de decirle nada. */
const RESPETO = 5;
/** Segundos callados hasta que vuelve a lo suyo. */
const CALLA = 6;
/** Lo que gira el cuello sin tener que volverse entero, en radianes. */
const CUELLO = 0.75;
/** A menos de esto de ella, están en la charla; y una vez en ella, hasta algo más lejos. */
const CORRO = 5;
const CORRO_SUELTA = 6.5;
/** Si ella se acerca más que esto, se pone de pie y deja lo que hacía. */
const SE_LEVANTA = 7;
/** Shen impone: desde aquí se ponen firmes, y una reverencia cada tantos segundos. */
const FIRMES = 9;
const OTRA_VENIA = 200;
/** Metros a los que tiene que estar ella para que hablen entre ellos (si no, nadie los oiría) y desde los que se les oye. */
const CHARLAN = 24;
const SE_OYE = 13;
/** A menos de esto se dan cuenta de que ella los oye, y a menos de esto entre ellos se habla sin gritar. */
const LA_NOTAN = 8;
const AL_LADO = 4.2;
/** Segundos hasta que vuelven a tener ganas, y lo que cabe en una charla. */
const OTRA_CHARLA = [70, 130] as const;
const FRASES = [4, 7] as const;
/** Sin tocar el juego este rato no se gasta en conversaciones. */
const AUSENTE = 10 * 60_000;

/** A menos de esto del palanquín, lo está guardando. */
const GUARDA = 8;
/** Lo ligero que va con ella, cuánto se queda detrás. */
const CON_ELLA = 1.6;
const DETRAS = 1.5;
/** Lo más ligero que anda, sin correr, y los metros que ella tiene que sacarle para que corra: detrás de ella, y si la lleva él. */
const A_SU_PASO = 3.15;
const SE_LE_VA = [2.6, 6] as const;
const LO_ADELANTA = [0.5, 6] as const;
/** Segundos que la espera donde se lo pide, y a cuánto tiene que irse ella para no esperarla más. */
const ESPERA_AHI = 120;
const SE_FUE = 30;
/** Segundos que dura el silbido, cuándo empieza a sonar y lo que tarda el otro en salir corriendo si no estaba con ella. */
const SILBA = 2.3;
const SUENA = 0.85;
const REACCIONA = 1.3;
/** Si ella está a menos de esto, no se va sin despedirse. */
const DESPIDE = 14;
/** Lo que hacen con los brazos mientras hablan entre ellos. */
const HABLANDO: readonly Gesto[] = ['jarras', 'descansa', 'atras', 'rasca'];
/** Lo que espera, como mucho, a acabar una frase para despedirse, si lo llaman mientras habla. */
const ACABA = 8;

/** Cómo mata el rato cada uno: segundos que aguanta en un sitio, las ganas de moverse y lo que más hace. `corre`, cuando lo llaman o corre ella: 1 es pasear. */
const GENIO: Record<string, { aguanta: readonly [number, number]; anda: number; brio: number; corre: number; gusta: readonly Gesto[] }> = {
  douzi: { aguanta: [7, 17], anda: 0.6, brio: 1.45, corre: 6.1, gusta: ['estira', 'descansa', 'rasca', 'visera'] },
  shitou: { aguanta: [16, 34], anda: 0.35, brio: 1.2, corre: 4.1, gusta: ['cuclillas', 'atras', 'revisa', 'seca'] },
};

/** La cara que se le pone a cada uno al ver la del otro, y lo que tarda, en segundos. */
const CONTAGIO: Record<string, Partial<Record<Semblante, Semblante>>> = {
  douzi: { alegre: 'alegre', risa: 'risa', sorpresa: 'sorpresa', pena: 'preocupado', preocupado: 'preocupado', enfado: 'picaro', picaro: 'alegre', verguenza: 'picaro' },
  shitou: { alegre: 'alegre', risa: 'alegre', sorpresa: 'preocupado', pena: 'pena', preocupado: 'preocupado', enfado: 'preocupado', picaro: 'alegre', verguenza: 'alegre' },
};
const LO_PILLA = 0.55;

const vuelta = (a: number) => Math.atan2(Math.sin(a), Math.cos(a));
const entre = ([a, b]: readonly [number, number]) => a + Math.random() * (b - a);
const alAzar = <T>(lista: readonly T[]) => lista[Math.floor(Math.random() * lista.length)]!;
const pasan = (segundos: number) => new Promise<void>((sigue) => setTimeout(sigue, segundos * 1000));
/** Lo hablado entre ellos, visto por uno: lo del otro va donde iría lo de ella. */
const turnosDe = (quien: Quien, lineas: readonly Linea[]) => lineas.map((l) => ({ de: l.quien === quien ? ('personaje' as const) : ('ella' as const), texto: l.texto }));

/** Lo que se guarda de uno al cerrar el juego. */
export interface MozoGuardado {
  puesto: Puesto;
  sitio: string;
  resta: number;
  trato?: 'juntos' | 'sigue' | 'espera';
  meta?: string;
  parado: number;
}

/** Uno de los que esperan junto al palanquín: la ve venir, habla con ella y, a solas, mata el rato a su manera. */
class Mozo {
  private readonly sentidos: Sentidos;
  private readonly genio;
  private calla = Infinity;
  /** Dónde está, o adónde va, y lo que le queda allí. */
  sitio: Espera;
  private resta: number;
  private hastaVenia = 0;
  /** Va con ella: la lleva a un sitio, la sigue o la espera. */
  trato?: 'juntos' | 'sigue' | 'espera';
  private meta?: Espera;
  private readonly compania: Compania;
  private readonly escolta: Escolta;
  /** Lo ligero que va llevándola él. */
  private paso = CON_ELLA;
  private readonly alPaso: Aguante;
  /** Metros que ella va por delante, camino de la meta. */
  private saca = 0;
  private parado = 0;
  private avisada = false;
  /** Lo han llamado: va corriendo al palanquín. */
  corriendo = false;
  private silba = 0;
  /** Lo que dirá al llegar. */
  private alLlegar?: () => void;
  /** Habla con su compañero. */
  charlando = false;
  contagio?: Semblante;
  private visto?: Semblante;
  private hastaPillar = 0;
  /** Lo necesita el intendente: vuelve a su sitio y no se mueve de él, o ya lo lleva src/salida.ts. */
  encargo?: 'viene' | 'carga';
  /** Va a su sitio y aún no ha llegado. */
  private deCamino = false;

  constructor(
    readonly quien: Quien,
    readonly persona: Personaje,
    readonly charla: Charla,
    bloques: readonly Bloque[],
  ) {
    this.sentidos = new Sentidos(persona, bloques);
    this.genio = GENIO[quien]!;
    this.sitio = ESPERA.find((s) => s.de === quien)!;
    this.resta = entre(this.genio.aguanta);
    const carrera = this.genio.corre * 1.12;
    this.alPaso = new Aguante([CON_ELLA, A_SU_PASO], carrera, ...LO_ADELANTA);
    this.compania = new Compania(persona, () => this.paso, () => this.saca > 1);
    this.escolta = new Escolta(persona, DETRAS, true, new Aguante([1, A_SU_PASO], carrera, ...SE_LE_VA));
    persona.caminante.minimo = -Infinity;
    persona.caminante.veda = vedado;
    persona.caminante.brio = this.genio.brio;
  }

  get presente() {
    return this.sentidos.presente;
  }

  /** Quieto y a mano para charlar. */
  get libre() {
    return !this.persona.caminante.andando && !this.charla.activa && !this.sitio.lejos && this.guarda;
  }

  /** Está con el palanquín y no se va. */
  get guarda() {
    const { x, z } = this.persona.grupo.position;
    return !this.trato && !this.sitio.lejos && Math.hypot(x - PALANQUIN.x, z - PALANQUIN.z) < GUARDA;
  }

  /** Dónde está, para contárselo al servidor. */
  donde(): Situacion {
    if (this.trato === 'sigue') return { sigue: true };
    if (this.trato === 'juntos') return { hacia: this.meta!.id };
    if (this.trato) return { lugar: this.persona.caminante.andando ? undefined : this.meta?.id };
    return { lugar: this.persona.caminante.andando ? undefined : this.sitio.id };
  }

  guardar(): MozoGuardado {
    const { sitio, resta, trato, meta, parado } = this;
    return { puesto: this.persona.caminante.sitio, sitio: sitio.id, resta, trato, meta: meta?.id, parado };
  }

  /** Sigue con lo que hacía al cerrar el juego. */
  retomar({ puesto, sitio, resta, trato, meta, parado }: MozoGuardado) {
    this.persona.caminante.volverA(puesto);
    this.sitio = ESPERA.find((s) => s.id === sitio) ?? this.sitio;
    this.meta = ESPERA.find((s) => s.id === meta);
    // Si no ha llegado a su sitio, sigue andando hacia él; con lo de correr, igual.
    this.deCamino = !trato;
    this.resta = resta;
    this.parado = parado;
    if (trato === 'juntos') {
      if (!this.meta) return this.volver();
      this.saca = 0;
      this.paso = CON_ELLA;
      this.alPaso.empezar();
      this.compania.empezar(this.meta);
    } else if (trato === 'sigue') this.escolta.empezar();
    this.trato = trato;
  }

  /** La cara que se le pone al que calla. Con la señora delante, si Douzi hace de las suyas, a Shitou le da vergüenza. */
  contagiar(dt: number, suya: Semblante | undefined, conElla: boolean) {
    if (suya !== this.visto) [this.visto, this.hastaPillar] = [suya, LO_PILLA];
    this.hastaPillar -= dt;
    if (this.hastaPillar > 0) return;
    this.contagio = suya && (this.quien === 'shitou' && suya === 'picaro' && conElla ? 'verguenza' : CONTAGIO[this.quien]?.[suya]);
  }

  /** Qué hace, para el letrero de medir. */
  get resumen() {
    const { gestos, caminante } = this.persona;
    if (this.trato) return this.trato === 'juntos' ? `contigo, hacia ${this.meta!.id}` : this.trato === 'sigue' ? 'siguiéndote' : 'esperándote';
    if (this.corriendo) return 'corriendo al palanquín';
    return caminante.andando ? `hacia ${this.sitio.id}` : `en ${this.sitio.id}${gestos?.haciendo ? `, ${gestos.haciendo}` : ''}`;
  }

  /** `hablan`: hay charla con ella, sea de quien sea. `habla`: quien tiene la palabra, si no es él. `shen`: si anda por ahí. */
  actualizar(dt: number, { grupo: { position: ella }, rapidez }: Jugadora, hablan: boolean, habla: Personaje | undefined, compañero: Mozo, shen?: Personaje) {
    const { persona, sentidos } = this;
    const { caminante, gestos, grupo } = persona;
    const { x, z } = grupo.position;
    const lejos = ella.distanceTo(grupo.position);
    sentidos.actualizar(dt, ella, rapidez);
    // Si ella se aleja mientras le habla, la sigue con la mirada hasta acabar.
    const leHabla = this.charla.conversando && lejos < SE_FUE;
    persona.atiende = this.presente && (lejos < 9 || leHabla) && !this.corriendo;
    persona.mira = habla?.grupo.position ?? (this.charlando ? compañero.persona.grupo.position : undefined);
    this.calla = hablan ? 0 : this.calla + dt;
    this.hastaVenia -= dt;
    this.resta -= dt;
    const haciaElla = Math.atan2(ella.x - x, ella.z - z);
    if (this.encargo === 'carga') return;

    if (this.silba > 0) {
      this.silba -= dt;
      persona.atiende = false;
      // Sin nadie que lo vea, el gesto no avanza solo.
      if (this.silba <= 0) gestos?.hacer();
      return;
    }
    if (this.corriendo) return this.correr();
    if (this.trato && this.acompanar(dt, ella, rapidez, lejos, haciaElla)) return;
    if (this.calla < CALLA && (lejos < CORRO_SUELTA || leHabla)) {
      gestos?.hacer();
      if (caminante.andando) caminante.parar();
      // Se vuelve hacia ella solo lo que no alcanza el cuello.
      const falta = vuelta(haciaElla - grupo.rotation.y);
      const cuello = this.charla.conversando ? CUELLO / 3 : CUELLO;
      if (Math.abs(falta) > cuello) caminante.mirar(haciaElla - Math.sign(falta) * cuello * 0.5);
      return;
    }
    if (this.trato) return;
    if (shen && this.cuadrarse(shen)) return;
    // Con una señora delante no se queda uno en cuclillas ni se rasca.
    if (this.presente && lejos < SE_LEVANTA && gestos?.haciendo && gestos.haciendo !== 'atras') gestos.hacer();
    if (this.charlando) {
      const p = compañero.persona.grupo.position;
      const falta = vuelta(Math.atan2(p.x - x, p.z - z) - grupo.rotation.y);
      if (Math.abs(falta) > 0.5) caminante.mirar(grupo.rotation.y + falta - Math.sign(falta) * 0.3);
      return;
    }
    if (caminante.andando) return;
    if (this.encargo && !this.sitio.de) return this.volver();
    if (this.deCamino) {
      // Si lo pararon a medias, sigue adonde iba.
      if (Math.hypot(this.sitio.x - x, this.sitio.z - z) > 1) return this.ir(this.sitio);
      this.deCamino = false;
      this.resta = entre(this.genio.aguanta);
      this.hacerAlgo(lejos);
    } else caminante.mirar(this.sitio.giro);
    if (this.resta > 0 || this.encargo) return;
    this.resta = entre(this.genio.aguanta);
    // Con ella cerca no la deja con la palabra en la boca.
    if (Math.random() < this.genio.anda && !(this.presente && lejos < SE_LEVANTA)) this.irA(compañero);
    else this.hacerAlgo(lejos);
  }

  private hacerAlgo(lejos: number) {
    if (this.encargo || this.presente && lejos < SE_LEVANTA) return;
    const suyos = this.sitio.gestos.filter((g) => this.genio.gusta.includes(g));
    const gesto = Math.random() < 0.15 ? undefined : alAzar(suyos.length && Math.random() < 0.7 ? suyos : this.sitio.gestos);
    this.persona.gestos?.hacer(gesto);
  }

  /** A otro sitio, o al suyo. Uno de los dos se queda siempre con el palanquín. */
  private irA(compañero: Mozo) {
    const vale = (s: Espera) => s !== this.sitio && s !== compañero.sitio && (!s.de || s.de === this.quien) && !s.paseo && !(s.lejos && (!compañero.guarda || compañero.charlando));
    const posibles = ESPERA.filter(vale);
    const suyo = posibles.find((s) => s.de);
    this.ir(suyo && Math.random() < 0.45 ? suyo : alAzar(posibles));
  }

  ir(sitio: Espera) {
    this.sitio = sitio;
    this.deCamino = true;
    this.persona.gestos?.hacer();
    this.persona.caminante.brio = this.corriendo ? this.genio.corre : sitio.de && !this.guarda ? CON_ELLA : this.genio.brio;
    void this.persona.caminante.ir(sitio, sitio.giro);
  }

  /** De pie en su sitio. */
  get formado() {
    return !!this.sitio.de && !this.trato && !this.corriendo && this.silba <= 0 && !this.deCamino && !this.persona.caminante.andando;
  }

  /** Al palanquín, a su sitio. */
  volver() {
    this.trato = undefined;
    this.ir(ESPERA.find((s) => s.de === this.quien)!);
  }

  /** Lo que ha decidido mientras hablaba con ella. Irse, solo si el otro se queda. */
  hacer(hace: string, compañero: Mozo) {
    if (this.encargo) return;
    const [que, id] = hace.split(' ');
    if (que === 'seguir') {
      if (this.trato) this.volver();
      return;
    }
    if (this.corriendo || !compañero.guarda) return;
    const meta = que === 'ir' ? ESPERA.find((s) => s.id === id && s.lejos) : undefined;
    if (que === 'ir' && !meta) return;
    if (que === 'esperar' && !this.trato) return;
    this.persona.gestos?.hacer();
    this.meta = meta;
    this.parado = 0;
    this.avisada = false;
    this.deCamino = false;
    if (que === 'venir') {
      this.trato = 'sigue';
      this.escolta.empezar();
    } else if (meta) {
      this.trato = 'juntos';
      this.saca = 0;
      this.paso = CON_ELLA;
      this.alPaso.empezar();
      this.compania.empezar(meta);
    } else {
      this.trato = 'espera';
      this.persona.caminante.parar();
    }
  }

  /** Va con ella. Dice si ya no hay que mirar nada más. */
  private acompanar(dt: number, ella: THREE.Vector3, rapidez: number, lejos: number, haciaElla: number): boolean {
    const { charla, persona } = this;
    const calla = !charla.activa && !charla.enCorro;
    if (this.trato === 'sigue') {
      const pasa = this.escolta.actualizar(dt, ella, rapidez, calla);
      if (pasa === 'perdida' && calla) this.volver();
      else if (pasa === 'harto') this.despedirse();
      else if (pasa === 'frontera' && !this.avisada) {
        this.avisada = true;
        void charla.tomarLaPalabra('frontera');
      } else if (pasa === 'sigue' && lejos < DETRAS + 1) this.avisada = false;
      return true;
    }
    if (this.trato === 'juntos') {
      const { x, z } = persona.grupo.position;
      const meta = this.meta!;
      this.saca = Math.hypot(meta.x - x, meta.z - z) - Math.hypot(meta.x - ella.x, meta.z - ella.z);
      this.paso = this.alPaso.brio(dt, rapidez, this.saca);
      const pasa = this.compania.actualizar(dt, this.meta!, lejos, haciaElla);
      if (pasa === 'protesta') void charla.tomarLaPalabra('no-sigue');
      else if (pasa === 'imposible' || (pasa === 'cansado' && calla)) this.volver();
      else if (pasa === 'llega' && calla) {
        this.trato = 'espera';
        this.parado = 0;
        persona.caminante.parar(this.meta!.giro);
        void charla.tomarLaPalabra('llegada');
      }
      return true;
    }
    this.parado = calla ? this.parado + dt : 0;
    if (this.parado > ESPERA_AHI || (lejos > SE_FUE && this.parado > ESPERA_AHI / 4)) {
      if (lejos < CORRO) this.despedirse();
      else this.volver();
      return true;
    }
    return false;
  }

  private despedirse() {
    this.parado = 0;
    this.escolta.empezar();
    void this.charla.tomarLaPalabra('se-va').then(() => {
      if (this.trato && !this.charla.activa) this.volver();
    });
  }

  /** Dos dedos en la boca, vuelto hacia donde anda el otro. */
  silbar(hacia: Punto, suena: () => void) {
    const { caminante, gestos, grupo } = this.persona;
    this.silba = SILBA;
    caminante.parar(Math.atan2(hacia.x - grupo.position.x, hacia.z - grupo.position.z));
    gestos?.hacer('silba');
    setTimeout(suena, SUENA * 1000);
  }

  /** Le han silbado: si está con ella, se despide con prisa; y sale corriendo. `callar`: que se callen todos. `decir`, ya apuntado para los demás. */
  async acudir(conElla: boolean, callar: () => void, decir: (momento: Momento) => Promise<() => Promise<unknown>>, cerca: () => boolean) {
    const { charla, persona } = this;
    const adios = conElla ? decir('lo-llaman') : undefined;
    const llegada = decir('vuelves');
    persona.gestos?.hacer();
    persona.caminante.parar();
    this.silba = REACCIONA; // Se queda parado, escuchando.
    await pasan(REACCIONA);
    if (adios) {
      this.silba = ACABA * 3;
      if (charla.estado === 'escucha') charla.cortar();
      for (let t = 0; charla.activa && t < ACABA; t += 0.2) await pasan(0.2);
      callar();
      await pasan(0.1);
      // Si la despedida tarda en pensarse, no se queda ahí plantado.
      const dice = await Promise.race([adios, pasan(4)]);
      if (dice) await dice();
    }
    this.silba = 0;
    this.corriendo = true;
    this.volver();
    this.alLlegar = () => void llegada.then((dice) => cerca() && dice());
  }

  private correr() {
    const { x, z } = this.persona.grupo.position;
    const falta = Math.hypot(this.sitio.x - x, this.sitio.z - z);
    const { caminante } = this.persona;
    if (falta < 4) caminante.brio = CON_ELLA;
    if (falta > 1) {
      if (!caminante.andando) this.ir(this.sitio);
      return;
    }
    this.corriendo = this.deCamino = false;
    this.resta = entre(this.genio.aguanta);
    this.alLlegar?.();
    this.alLlegar = undefined;
  }

  /** Pasa el intendente: de pie, derecho y con una reverencia. Dice si lo tiene delante. */
  private cuadrarse(shen: Personaje) {
    const p = shen.grupo.position;
    const { grupo, caminante, gestos } = this.persona;
    if (p.distanceTo(grupo.position) > FIRMES || shen.caminante.rapidez < 0.1) return false;
    gestos?.hacer();
    if (caminante.andando) return false;
    this.persona.mira = p;
    caminante.mirar(Math.atan2(p.x - grupo.position.x, p.z - grupo.position.z));
    if (this.hastaVenia <= 0 && p.distanceTo(grupo.position) < FIRMES - 0.3) {
      this.hastaVenia = OTRA_VENIA;
      this.persona.reverencia(this.quien === 'shitou' ? 34 : 28);
    }
    return true;
  }
}

/**
 * Douzi y Shitou. La saluda uno de los dos, casi siempre Douzi, y con ella cerca todos oyen lo que se dice. Si Shen está
 * con ella, o parado allí mismo, es uno más de la charla. A solas pasean cerca del palanquín, que nunca se queda sin
 * nadie, y hablan entre ellos: acercándose sin que la vean, se les oye.
 */
export class Mozos {
  private readonly dos: [Mozo, Mozo];
  /** Quiénes están hablando juntos ahora, ella aparte. */
  private juntos: { charla: Charla; persona: Personaje }[] = [];
  private shenMira = false;
  private sinTrato = 0;
  private reencuentro = true;
  /** Segundos desde que alguien habló con ella. */
  private silencio = Infinity;
  private hastaCharla = 12;
  private hablado: Linea[] = [];
  private toque = performance.now();

  constructor(
    private readonly charlas: Charlas,
    personas: readonly Personaje[],
    suyas: readonly Charla[],
    /** Los que pueden pasar por allí. */
    private readonly otros: readonly { quien: Quien; persona: Personaje }[],
    private readonly ella: THREE.Vector3,
    private readonly bloques: readonly Bloque[],
    private readonly ronda: Ronda,
    private readonly deShen: Charla,
    private readonly shen: Personaje,
  ) {
    const uno = (i: number) => new Mozo(suyas[i]!.quien, personas[i]!, suyas[i]!, bloques);
    this.dos = [uno(0), uno(1)];
    for (const m of this.dos) {
      const otro = this.dos.find((o) => o !== m)!;
      m.charla.situacion = () => ({ ...m.donde(), presentes: this.presentes(m.persona), antes: this.hablado, guardia: !m.guarda ? 'fuera' : otro.guarda ? 'juntos' : 'solo' });
      m.charla.alActuar = (hace) => (hace === 'silbar' ? this.llamar() : m.hacer(hace, otro));
    }
    const suya = deShen.situacion;
    deShen.situacion = () => (this.conShen ? { ...suya(), presentes: this.presentes(shen) } : suya());
    const { corro } = charlas;
    charlas.corro = (c) => (this.juntos.some((j) => j.charla === c) ? this.juntos.map((j) => j.charla) : corro(c));
    for (const gesto of ['pointerdown', 'keydown', 'mando']) window.addEventListener(gesto, () => (this.toque = performance.now()));
  }

  /** En el orden en que vienen. */
  animo(i: number) {
    const m = this.dos[i];
    const animo = m?.charla.animo();
    if (animo && !animo.cara) animo.cara = m!.contagio;
    return animo;
  }

  get resumen() {
    return this.dos.map((m) => m.resumen).join(' · ') + (this.dos[0].charlando ? ' (de charla)' : '');
  }

  /** Lo que les ha pedido el intendente: que estén los dos, o que carguen con él. */
  set encargo(que: 'viene' | 'carga' | undefined) {
    for (const m of this.dos) {
      m.encargo = que;
      m.persona.gestos?.hacer();
    }
  }

  /** Quién no está con el palanquín. */
  get ausente() {
    return this.dos.find((m) => !m.guarda)?.quien;
  }

  /** Los dos, de pie y en su sitio. */
  get formados() {
    return this.dos.every((m) => m.formado);
  }

  guardar() {
    return this.dos.map((m) => m.guardar());
  }

  retomar(guardados: readonly MozoGuardado[]) {
    this.dos.forEach((m, i) => guardados[i] && m.retomar(guardados[i]));
  }

  /** Quien no haya llegado, que vaya ya. */
  formar() {
    for (const m of this.dos) if (!m.formado) m.volver();
  }

  puesto(i: number) {
    return ESPERA.find((s) => s.de === this.dos[i]!.quien)!;
  }

  /** Hace falta en el palanquín quien esté lejos: porque ella lo pide o porque alguien quiere que lo lleven. Lo llama el que lo guarda. */
  llamar() {
    const guarda = this.dos.find((m) => m.guarda);
    const lejano = this.dos.find((m) => m !== guarda);
    if (!guarda || !lejano || lejano.guarda || lejano.corriendo) return;
    const conElla = !!lejano.trato && this.lejos(lejano) < DESPIDE;
    guarda.silbar(lejano.persona.grupo.position, () => {
      this.charlas.silbar(this.lejos(guarda));
      void lejano.acudir(conElla, () => this.charlas.callar(), (momento) => this.pensado(lejano, momento), () => this.lejos(lejano) < CORRO_SUELTA);
    });
  }

  /** Va pensando algo que decirle a ella en cuanto haya un hueco. */
  private async pensado({ charla }: Mozo, momento: Momento) {
    const frases = await charla.pensar(momento);
    return async () => {
      if (!frases || !(await charla.soltar(frases, { sigueElla: true }))) return;
      const texto = aTexto(frases);
      charla.apuntar({ de: 'personaje', texto });
      for (const c of this.charlas.corro(charla)) if (c !== charla) c.apuntar({ de: 'otro', quien: charla.quien, texto });
    };
  }

  private lejos({ persona }: { persona: Personaje }) {
    return this.ella.distanceTo(persona.grupo.position);
  }

  private get separados() {
    return this.dos[0].persona.grupo.position.distanceTo(this.dos[1].persona.grupo.position);
  }

  private get conShen() {
    return this.juntos.some((j) => j.charla === this.deShen);
  }

  private reunir() {
    const { deShen, shen } = this;
    const caben = (quien: { charla: Charla; persona: Personaje }) => this.lejos(quien) < (this.juntos.some((j) => j.charla === quien.charla) ? CORRO_SUELTA : CORRO);
    const mozos = this.dos.filter(caben).map(({ charla, persona }) => ({ charla, persona }));
    const suyo = { charla: deShen, persona: shen };
    // Hablándole a uno que está lejos de los demás, los otros no pintan nada.
    this.juntos = mozos.length && !shen.ausente && this.ronda.aMano && caben(suyo) ? [...mozos, suyo] : mozos;
  }

  private presentes(yo: Personaje): Presente[] {
    const lado = ({ grupo }: Personaje): Lado => {
      const p = yo.grupo.position;
      const frente = this.ella.distanceTo(p) < CORRO ? Math.atan2(this.ella.x - p.x, this.ella.z - p.z) : yo.grupo.rotation.y;
      const angulo = vuelta(Math.atan2(grupo.position.x - p.x, grupo.position.z - p.z) - frente);
      return Math.abs(angulo) < 0.6 ? 'delante de ti' : Math.abs(angulo) > 2.4 ? 'detrás de ti' : angulo < 0 ? 'a tu derecha' : 'a tu izquierda';
    };
    const metros = ({ grupo }: Personaje) => Math.max(1, Math.round(grupo.position.distanceTo(yo.grupo.position)));
    const charla = (persona: Personaje) => this.juntos.some((j) => j.persona === persona);
    const pasan = this.otros.filter(({ persona }) => persona !== yo && !persona.ausente && (charla(persona) || alcanzaAVer(yo, persona.grupo.position, this.bloques)));
    const suyos = this.dos.filter(({ persona }) => persona !== yo);
    return [...suyos, ...pasan].map(({ quien, persona }) => ({ quien, metros: metros(persona), lado: lado(persona), charla: charla(persona) }));
  }

  actualizar(dt: number, jugadora: Jugadora) {
    const [douzi, shitou] = this.dos;
    this.reunir();
    const todos = [...this.juntos, ...this.dos.filter((m) => !this.juntos.some((j) => j.persona === m.persona))];
    const hablan = todos.some((m) => m.charla.conversando);
    const habla = todos.find((m) => m.charla.conversando && m.charla.estado === 'habla')?.persona;
    const shen = this.shen.ausente || this.conShen ? undefined : this.shen;
    for (const m of this.dos) m.actualizar(dt, jugadora, hablan, habla === m.persona ? undefined : habla, m === douzi ? shitou : douzi, shen);
    const enCorro = this.dos.every((m) => this.juntos.some((j) => j.charla === m.charla));
    for (const [m, otro] of [[douzi, shitou], [shitou, douzi]] as const) m.contagiar(dt, enCorro || douzi.charlando ? otro.charla.cara : undefined, enCorro);
    // Shen también mira al que habla.
    const mira = this.conShen && habla && habla !== this.shen;
    if (mira) this.shen.mira = habla.grupo.position;
    else if (this.shenMira) this.shen.mira = undefined;
    this.shenMira = !!mira;

    this.silencio = this.charlas.ocupada && !douzi.charlando ? 0 : this.silencio + dt;
    if (hablan) this.reencuentro = false;
    const cerca = Math.min(...this.dos.map((m) => this.lejos(m)));
    this.sinTrato = hablan || cerca < CORRO ? 0 : this.sinTrato + dt;
    if (this.sinTrato > REENCUENTRO) this.reencuentro = true;
    this.hastaCharla -= dt;
    if (douzi.encargo) return;
    if (this.hastaCharla <= 0 && this.apetece(cerca)) void this.conversar();
    if (this.reencuentro) this.saludar();
  }

  private saludar() {
    const [douzi, shitou] = this.dos;
    // Shitou solo se atreve si ella va derecha a él, o si Douzi no está a mano.
    const solo = this.lejos(douzi) > SALUDO + 1.5;
    const quien = this.lejos(shitou) < (solo ? SALUDO : SE_ATREVE) && this.lejos(shitou) < this.lejos(douzi) ? shitou : douzi;
    if (!quien.charla.estaConOtro && !douzi.charlando) (solo ? shitou : douzi).charla.preparar('saludo', this.ella);
    if (!quien.presente || this.lejos(quien) > SALUDO || this.silencio < RESPETO || !quien.charla.puedeHablar || quien.charla.estaConOtro) return;
    this.reencuentro = false;
    void quien.charla.tomarLaPalabra('saludo');
  }

  /** Están los dos a mano, sin nadie con quien hablar, y ella anda lo bastante cerca para que valga la pena. */
  private apetece(cerca: number) {
    const [a, b] = this.dos;
    return !a.charlando && cerca < CHARLAN && cerca > CORRO && a.libre && b.libre && this.separados < AL_LADO && !this.charlas.ocupada && this.silencio > RESPETO && performance.now() - this.toque < AUSENTE;
  }

  /** Alguno sabe que ella está ahí. */
  private get laNotan() {
    return this.dos.some((m) => m.presente && this.lejos(m) < LA_NOTAN);
  }

  /** Cada frase la piensa el que la dice, sin saber lo que calla el otro; mientras uno habla, el otro va pensando. */
  private async conversar() {
    const empieza = Math.random() < 0.7 ? 0 : 1;
    const lineas: Linea[] = [];
    const cuantas = Math.round(entre(FRASES));
    const sigue = () => !this.dos[0].encargo && !this.dos.some((m) => m.charla.conversando) && this.separados < AL_LADO + 1.5;
    const pensar = (m: Mozo, otro: Mozo) => m.charla.pensar('conversa', turnosDe(m.quien, lineas), { entre: otro.quien, mudo: Math.min(this.lejos(m), this.lejos(otro)) > SE_OYE, oida: this.laNotan });
    this.hastaCharla = Infinity;
    try {
      const [uno, dos] = [this.dos[empieza]!, this.dos[1 - empieza]!];
      let frases = await pensar(uno, dos);
      if (!frases || !sigue() || !uno.libre || !dos.libre) return;
      for (const m of this.dos) {
        m.charlando = true;
        if (m.persona.gestos?.haciendo !== 'cuclillas') m.persona.gestos?.hacer();
      }
      for (let n = 0; frases && sigue(); n++) {
        const [m, otro] = n % 2 ? [dos, uno] : [uno, dos];
        const linea: Linea = { quien: m.quien, texto: aTexto(frases) };
        lineas.push(linea);
        for (const quien of [m, otro]) {
          const { gestos } = quien.persona;
          // El inquieto cambia de postura a cada momento.
          if (gestos && gestos.haciendo !== 'cuclillas' && Math.random() < (quien.quien === 'douzi' ? 0.75 : 0.35)) gestos.hacer(alAzar(HABLANDO.filter((g) => g !== gestos.haciendo)));
        }
        const luego = n + 1 < cuantas ? pensar(otro, m) : undefined;
        if (!(await m.charla.soltar(frases))) {
          lineas.pop();
          break;
        }
        await pasan(0.2 + Math.random() * 0.5);
        frases = await luego;
      }
    } finally {
      for (const m of this.dos) m.charlando = false;
      this.hastaCharla = entre(OTRA_CHARLA);
      if (lineas.length) this.hablado = lineas.slice(-10);
      if (lineas.length >= 4) for (const m of this.dos) void m.charla.aprender(turnosDe(m.quien, lineas), m === this.dos[0] ? 'shitou' : 'douzi');
    }
  }
}
