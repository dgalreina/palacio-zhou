import type * as THREE from 'three/webgpu';
import type { Quien } from '../servidor/personas';
import { distanciaLibre, type Bloque } from './colisiones';
import { dondeEsta } from './estancias';
import { delDia } from './momentos';
import type { Personaje } from './personaje';

// Quién ha visto a quién. No hay radio de visión: si nada tapa la línea de los ojos de uno a los del otro y mira hacia allí,
// lo ve, aunque esté lejos. De cada persona solo se guarda la última vez, y al amanecer se borra.

/** Más allá, solo es un bulto. */
const TOPE = 100;
/** A cada lado de la cara: lo que tiene delante y de lado. */
const ANGULO = 1.75;
/** Tan cerca, se entera aunque lo tenga a la espalda; y a ella, que habla, desde algo más. */
const PEGADO = 3;
const LA_OYE = 6;
const OJOS = 1.55;
const CADA = 1;

export type Visto = Quien | 'yun';
export interface Avistamiento {
  quien: Visto;
  /** Dónde (src/estancias.ts) y en qué minuto del día. */
  estancia: string;
  minuto: number;
  /** Lo tiene a la vista en este momento. */
  ahora?: boolean;
}
export type VistosGuardados = Partial<Record<Quien, Partial<Record<Visto, Avistamiento>>>>;

export class Testigos {
  private memoria: VistosGuardados = {};
  private reloj = 0;

  constructor(
    private readonly miran: readonly { quien: Quien; persona: Personaje }[],
    private readonly ella: { position: THREE.Vector3 },
    private readonly bloques: readonly Bloque[],
    private readonly hora: () => number,
  ) {}

  /** Lo que ha visto hoy. */
  de(quien: Quien): Avistamiento[] {
    return Object.values(this.memoria[quien] ?? {});
  }

  /** ¿La está viendo, o la tiene al lado? */
  ve(quien: Quien, otro: Visto) {
    return !!this.memoria[quien]?.[otro]?.ahora;
  }

  actualizar(dt: number) {
    if ((this.reloj -= dt) > 0) return;
    this.reloj = CADA;
    const todos = [{ quien: 'yun' as Visto, position: this.ella.position, ausente: false }, ...this.miran.map(({ quien, persona }) => ({ quien: quien as Visto, position: persona.grupo.position, ausente: persona.ausente }))];
    for (const { quien, persona } of this.miran) {
      const suya = (this.memoria[quien] ??= {});
      for (const v of Object.values(suya)) v.ahora = false;
      if (persona.ausente) continue;
      for (const otro of todos) {
        if (otro.quien === quien || otro.ausente || !this.alcanza(persona, otro.position, otro.quien === 'yun' ? LA_OYE : PEGADO)) continue;
        suya[otro.quien] = { quien: otro.quien, estancia: dondeEsta(otro.position), minuto: delDia(this.hora()), ahora: true };
      }
    }
  }

  private alcanza(persona: Personaje, p: THREE.Vector3, alLado: number) {
    const { x, y, z } = persona.grupo.position;
    const lejos = persona.grupo.position.distanceTo(p);
    if (lejos < 0.1) return true;
    if (lejos > TOPE) return false;
    const giro = Math.atan2(p.x - x, p.z - z) - persona.cara;
    if (lejos > alLado && Math.abs(Math.atan2(Math.sin(giro), Math.cos(giro))) > ANGULO) return false;
    const d = { x: (p.x - x) / lejos, y: (p.y - y) / lejos, z: (p.z - z) / lejos };
    return distanciaLibre(this.bloques, { x, y: y + OJOS, z }, d, lejos, 0) >= lejos - 0.4;
  }

  guardar() {
    return this.memoria;
  }

  retomar(guardado: VistosGuardados) {
    this.memoria = guardado;
    this.reloj = 0;
  }

  /** Otro día. */
  olvidar() {
    this.memoria = {};
    this.reloj = 0;
  }
}
