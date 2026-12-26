import type * as THREE from 'three/webgpu';
import type { Lado, Presente } from '../servidor/charla';
import type { Quien } from '../servidor/personas';
import type { Charla, Charlas } from './charla';
import type { Bloque } from './colisiones';
import type { Jugadora } from './jugadora';
import type { Personaje } from './personaje';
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
/** A menos de esto de ella, los dos están en la charla. */
const CORRO = 5;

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

  actualizar(dt: number, { grupo: { position: ella }, rapidez }: Jugadora, compañero: Mozo) {
    const { x, z } = this.persona.grupo.position;
    this.sentidos.actualizar(dt, ella, rapidez);
    this.persona.atiende = this.presente && ella.distanceTo(this.persona.grupo.position) < 9;
    const hablan = this.charla.conversando || compañero.charla.conversando;
    // El que calla mira al que habla.
    this.persona.mira = compañero.charla.conversando && compañero.charla.estado === 'habla' ? compañero.persona.grupo.position : undefined;
    this.calla = hablan ? 0 : this.calla + dt;
    if (this.calla > CALLA) return this.persona.caminante.mirar(this.giro);
    // Se vuelve hacia ella solo lo que no alcanza el cuello.
    const falta = vuelta(Math.atan2(ella.x - x, ella.z - z) - this.persona.grupo.rotation.y);
    const cuello = this.charla.conversando ? CUELLO / 3 : CUELLO;
    if (Math.abs(falta) > cuello) this.persona.caminante.mirar(Math.atan2(ella.x - x, ella.z - z) - Math.sign(falta) * cuello * 0.5);
  }
}

/** Douzi y Shitou. La saluda uno de los dos, casi siempre Douzi, y con ella cerca todos oyen lo que se dice. */
export class Mozos {
  private readonly dos: [Mozo, Mozo];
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
  ) {
    const uno = (i: number) => new Mozo(suyas[i]!.quien, personas[i]!, suyas[i]!, personas[i]!.grupo.rotation.y, bloques);
    this.dos = [uno(0), uno(1)];
    const [a, b] = this.dos;
    a.charla.situacion = () => ({ presentes: this.presentes(a, b) });
    b.charla.situacion = () => ({ presentes: this.presentes(b, a) });
    const { corro } = charlas;
    charlas.corro = (c) => (c !== a.charla && c !== b.charla ? corro(c) : this.dos.every((m) => this.lejos(m) < CORRO) ? [a.charla, b.charla] : [c]);
  }

  /** En el orden en que vienen. */
  animo(i: number) {
    return this.dos[i]?.charla.animo();
  }

  private lejos({ persona }: Mozo) {
    return this.ella.distanceTo(persona.grupo.position);
  }

  private presentes(yo: Mozo, compañero: Mozo): Presente[] {
    const lado = ({ grupo }: Personaje): Lado => {
      const p = yo.persona.grupo.position;
      const frente = this.lejos(yo) < CORRO ? Math.atan2(this.ella.x - p.x, this.ella.z - p.z) : yo.persona.grupo.rotation.y;
      const angulo = vuelta(Math.atan2(grupo.position.x - p.x, grupo.position.z - p.z) - frente);
      return Math.abs(angulo) < 0.6 ? 'delante de ti' : Math.abs(angulo) > 2.4 ? 'detrás de ti' : angulo < 0 ? 'a tu derecha' : 'a tu izquierda';
    };
    const metros = ({ grupo }: Personaje) => Math.max(1, Math.round(grupo.position.distanceTo(yo.persona.grupo.position)));
    const pasan = this.otros.filter(({ persona }) => !persona.ausente && alcanzaAVer(yo.persona, persona.grupo.position, this.bloques));
    return [{ quien: compañero.quien, persona: compañero.persona }, ...pasan].map(({ quien, persona }) => ({ quien, metros: metros(persona), lado: lado(persona) }));
  }

  actualizar(dt: number, jugadora: Jugadora) {
    const [douzi, shitou] = this.dos;
    douzi.actualizar(dt, jugadora, shitou);
    shitou.actualizar(dt, jugadora, douzi);
    const hablan = this.dos.some((m) => m.charla.conversando);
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
