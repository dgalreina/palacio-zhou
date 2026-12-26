import type * as THREE from 'three/webgpu';
import type { Lado, Presente } from '../servidor/charla';
import type { Quien } from '../servidor/personas';
import type { Charla, Charlas } from './charla';
import type { Bloque } from './colisiones';
import type { Jugadora } from './jugadora';
import type { Personaje } from './personaje';
import type { Ronda } from './ronda';
import { alcanzaAVer, Sentidos } from './sentidos';

/** Desde dónde la saludan, y a cuánto tiene que estar de Shitou, que es tímido, para que se atreva él. */
const SALUDO = 3.6;
const SE_ATREVE = 1.9;
/** Segundos sin tratarse para volver a saludarla. */
const REENCUENTRO = 150;
/** Si alguien acaba de hablar con ella, esperan esto antes de decirle nada. */
const RESPETO = 5;
/** Segundos callados hasta que vuelve a mirar al camino. */
const CALLA = 6;
/** Lo que gira el cuello sin tener que volverse entero, en radianes. */
const CUELLO = 0.75;
/** A menos de esto de ella, están en la charla; y una vez en ella, hasta algo más lejos. */
const CORRO = 5;
const CORRO_SUELTA = 6.5;

const vuelta = (a: number) => Math.atan2(Math.sin(a), Math.cos(a));

/** Uno de los que esperan junto al palanquín: no se mueve de allí, la ve venir, la saluda y habla con ella. */
class Mozo {
  private readonly sentidos: Sentidos;
  private calla = Infinity;

  constructor(
    readonly quien: Quien,
    readonly persona: Personaje,
    readonly charla: Charla,
    private readonly giro: number,
    bloques: readonly Bloque[],
  ) {
    this.sentidos = new Sentidos(persona, bloques);
  }

  get presente() {
    return this.sentidos.presente;
  }

  /** `hablan`: hay charla con ella, sea de quien sea. `habla`: quien tiene la palabra, si no es él. */
  actualizar(dt: number, { grupo: { position: ella }, rapidez }: Jugadora, hablan: boolean, habla?: Personaje) {
    const { x, z } = this.persona.grupo.position;
    this.sentidos.actualizar(dt, ella, rapidez);
    this.persona.atiende = this.presente && ella.distanceTo(this.persona.grupo.position) < 9;
    // El que calla mira al que habla.
    this.persona.mira = habla?.grupo.position;
    this.calla = hablan ? 0 : this.calla + dt;
    if (this.calla > CALLA) return this.persona.caminante.mirar(this.giro);
    // Se vuelve hacia ella solo lo que no alcanza el cuello.
    const falta = vuelta(Math.atan2(ella.x - x, ella.z - z) - this.persona.grupo.rotation.y);
    const cuello = this.charla.conversando ? CUELLO / 3 : CUELLO;
    if (Math.abs(falta) > cuello) this.persona.caminante.mirar(Math.atan2(ella.x - x, ella.z - z) - Math.sign(falta) * cuello * 0.5);
  }
}

/**
 * Douzi y Shitou. La saluda uno de los dos, casi siempre Douzi, y con ella cerca todos oyen lo que se dice. Si Shen está
 * con ella, o parado allí mismo, es uno más de la charla.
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
    const uno = (i: number) => new Mozo(suyas[i]!.quien, personas[i]!, suyas[i]!, personas[i]!.grupo.rotation.y, bloques);
    this.dos = [uno(0), uno(1)];
    const [a, b] = this.dos;
    a.charla.situacion = () => ({ presentes: this.presentes(a.persona) });
    b.charla.situacion = () => ({ presentes: this.presentes(b.persona) });
    const suya = deShen.situacion;
    deShen.situacion = () => (this.conShen ? { ...suya(), presentes: this.presentes(shen) } : suya());
    const { corro } = charlas;
    charlas.corro = (c) => (this.juntos.some((j) => j.charla === c) ? this.juntos.map((j) => j.charla) : corro(c));
  }

  /** En el orden en que vienen. */
  animo(i: number) {
    return this.dos[i]?.charla.animo();
  }

  private lejos({ persona }: { persona: Personaje }) {
    return this.ella.distanceTo(persona.grupo.position);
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
    for (const m of this.dos) m.actualizar(dt, jugadora, hablan, habla === m.persona ? undefined : habla);
    // Shen también mira al que habla.
    const mira = this.conShen && habla && habla !== this.shen;
    if (mira) this.shen.mira = habla.grupo.position;
    else if (this.shenMira) this.shen.mira = undefined;
    this.shenMira = !!mira;
    this.silencio = this.charlas.ocupada ? 0 : this.silencio + dt;
    if (hablan) this.reencuentro = false;
    this.sinTrato = hablan || Math.min(...this.dos.map((m) => this.lejos(m))) < CORRO ? 0 : this.sinTrato + dt;
    if (this.sinTrato > REENCUENTRO) this.reencuentro = true;
    if (!this.reencuentro) return;
    const [cerca, saluda] = [this.lejos(shitou) < SE_ATREVE && this.lejos(shitou) < this.lejos(douzi), douzi];
    const quien = cerca ? shitou : saluda;
    if (!quien.charla.estaConOtro) douzi.charla.preparar('saludo', this.ella);
    if (!quien.presente || this.lejos(quien) > SALUDO || this.silencio < RESPETO || !quien.charla.puedeHablar || quien.charla.estaConOtro) return;
    this.reencuentro = false;
    void quien.charla.tomarLaPalabra('saludo');
  }
}
