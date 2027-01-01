import * as THREE from 'three/webgpu';
import { Arrastre } from './arrastre';
import type { Figura } from './figura';

/** Lo que avanza en un ciclo del andar de su modelo, el mismo de Yun, en metros. */
const CICLO = 1.53;
/** A su paso, en metros por segundo, y qué parte de aquella zancada da entonces: corta y sin prisa. */
const PASEA = 0.68;
const ZANCADA = 0.72;
/** Al girarse en el sitio da pasitos: cuánto, por cada radián por segundo, y como mucho; y los ciclos por segundo. */
const GIRA = [0.16, 0.2] as const;
const PASITOS = 0.75;
const { clamp, damp } = THREE.MathUtils;

/** El andar de una dama, pausado y con la cola detrás: el de su modelo, mezclado con el reposo para acortar la zancada. */
export class Cortejo {
  private readonly arrastre: Arrastre;
  private anda = 0;
  private fase = 0;

  constructor(
    modelo: THREE.Object3D,
    private readonly figura: Figura,
    private readonly reposo: THREE.AnimationAction,
    private readonly paso: THREE.AnimationAction,
    private readonly suelo: (x: number, z: number) => number,
  ) {
    this.arrastre = new Arrastre(modelo);
    this.arrastre.empujar();
    paso.play().setEffectiveWeight(0).setEffectiveTimeScale(0);
  }

  /** Antes de la animación. `rapidez`, en metros por segundo; `giro`, en radianes por segundo. */
  avanzar(dt: number, rapidez: number, giro: number) {
    const meta = Math.max(ZANCADA * Math.sqrt(Math.min(1.8, rapidez / PASEA)), Math.min(GIRA[1], Math.abs(giro) * GIRA[0]));
    if (this.anda < 0.02) this.fase = 0; // Arranca con los pies juntos.
    this.anda = damp(this.anda, meta, 5, dt);
    const ritmo = Math.max(rapidez / (CICLO * Math.max(this.anda, 0.2)), PASITOS * clamp(Math.abs(giro) * 2, 0, 1));
    this.fase = (this.fase + dt * Math.min(ritmo, 1.1)) % 1;
    this.paso.setEffectiveWeight(this.anda);
    this.paso.time = this.fase * this.paso.getClip().duration;
    this.reposo.setEffectiveWeight(1 - this.anda);
  }

  /** Con el cuerpo ya en su postura. `escalera`, de 0 a 1: el ruedo busca entonces la altura de cada peldaño. */
  arrastrar(dt: number, escalera: number) {
    this.arrastre.actualizar(0, dt, escalera > 0.05 ? this.suelo : undefined);
    this.figura.pisar();
  }
}
