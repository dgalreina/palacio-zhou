import * as THREE from 'three/webgpu';
import { positionLocal } from 'three/tsl';
import { Empuje } from './empuje';
import { ALTO, FRENTE, LADO, type Huesos } from './huesos';

/** Metros que avanza con dos pasos, a su ritmo tranquilo. */
const ZANCADA = 1.02;
/** Rapidez a la que el paso es el entero; más despacio, pasos más cortos. */
export const PASEO = 0.8;
/** Grados que se adelanta y se atrasa cada pierna, y lo que dobla la rodilla al pasar. */
const PIERNA = 15;
const RODILLA = 34;
/** Grados que se cierran las piernas. */
const JUNTA = 5;
const [MUSLO, PANTORRILLA] = [0.46, 0.435];
/** Las telas que caen hasta el suelo: van cosidas a la cadera, no a las piernas (blender/ropaje.py). */
const TELAS = /^(manto|tunica|bordado|lino-blanco)$/;
const { degToRad, damp, clamp, smoothstep: rampa } = THREE.MathUtils;

/**
 * El andar de un hombre con túnica larga: se suma a la postura de reposo. Las piernas apenas se ven; lo que se ve es
 * la tela, que ellas empujan, y que se queda atrás al moverse.
 */
export class Andar {
  private fase = 0;
  private cuanto = 0;
  private readonly tela = new Empuje();
  /** Sin túnica larga no hay pies que esconder, y las perneras se cruzarían. */
  private readonly junta: number;

  constructor(
    modelo: THREE.Object3D,
    private readonly huesos: Huesos,
  ) {
    const vistos = new Set<THREE.Material>();
    modelo.traverse((o) => {
      if (!(o instanceof THREE.Mesh)) return;
      const material = o.material as THREE.MeshStandardNodeMaterial;
      if (!TELAS.test(material.name) || vistos.has(material)) return;
      vistos.add(material);
      material.positionNode = positionLocal.add(this.tela.nodo());
    });
    this.junta = vistos.size ? JUNTA : 0;
  }

  /**
   * `rapidez` hacia delante, en metros por segundo; `vuelta`, lo que gira, en radianes por segundo; `cuesta`, lo que
   * sube el suelo por cada metro.
   */
  actualizar(dt: number, rapidez: number, vuelta: number, cuesta: number) {
    this.cuanto = damp(this.cuanto, clamp(rapidez / PASEO, 0, 1.6), 7, dt);
    const c = this.cuanto;
    // Pasos más cortos al arrancar y al parar, no solo más lentos.
    const largo = Math.sqrt(c);
    if (c > 0.02) this.fase = (this.fase + (rapidez / (ZANCADA * Math.max(0.35, largo))) * 2 * Math.PI * dt) % (2 * Math.PI);
    // Al girar en el sitio también mueve los pies.
    else if (Math.abs(vuelta) > 0.3) this.fase = (this.fase + 5 * dt) % (2 * Math.PI);
    const gira = clamp(Math.abs(vuelta) / 2, 0, 0.3) * (1 - Math.min(1, c));
    const brio = largo + gira;

    this.tela.rezago.value.x = damp(this.tela.rezago.value.x, clamp(-vuelta * 0.035, -0.07, 0.07), 4, dt);
    this.tela.rezago.value.y = damp(this.tela.rezago.value.y, -0.05 * c, 3, dt);
    this.tela.cuesta.value = damp(this.tela.cuesta.value, clamp(cuesta, -0.4, 0.4), 6, dt);
    this.tela.onda.value.set(this.fase * 2, 0.009 * Math.min(1, brio));
    // Los pies, más juntos que en el modelo: separados, asomaban por los lados de la túnica.
    for (const [lado, s] of [['Left', 1], ['Right', -1]] as const) {
      this.huesos.girar(`${lado}UpLeg`, FRENTE, -this.junta * s);
      this.huesos.girar(`${lado}Foot`, FRENTE, this.junta * s);
    }
    if (brio < 0.02) {
      this.tela.izquierda.value.set(0, 0);
      this.tela.derecha.value.set(0, 0);
      return;
    }
    const [sen, cos] = [Math.sin(this.fase), Math.cos(this.fase)];
    const pierna = (lado: 'Left' | 'Right', s: 1 | -1) => {
      const alza = Math.max(0, s * cos) ** 1.4;
      const muslo = brio * (PIERNA * s * sen + 7 * alza);
      const dobla = brio * (4 + RODILLA * alza);
      // Hacia delante es un giro negativo sobre su lado.
      this.huesos.girar(`${lado}UpLeg`, LADO, -muslo);
      this.huesos.girar(`${lado}Leg`, LADO, dobla);
      this.huesos.girar(`${lado}Foot`, LADO, (muslo - dobla) * 0.75);
      const rodilla = MUSLO * Math.sin(degToRad(muslo));
      (s > 0 ? this.tela.izquierda : this.tela.derecha).value.set(rodilla, rodilla + PANTORRILLA * Math.sin(degToRad(muslo - dobla)));
    };
    const cadera = this.huesos.get('Hips')!;
    // Pasa el peso de un pie a otro y baja un poco cuando las piernas están abiertas.
    cadera.position.x += 0.013 * cos * brio * rampa(c, 0, 0.4);
    cadera.position.y -= (0.018 * sen * sen + 0.004) * brio;
    this.huesos.girar('Hips', ALTO, -3.5 * sen * brio);
    this.huesos.girar('Hips', FRENTE, 1.3 * cos * brio);
    this.huesos.girar('Spine', FRENTE, -0.9 * cos * brio);
    this.huesos.girar('Spine1', ALTO, 4 * Math.sin(this.fase - 0.2) * brio);
    this.huesos.girar('Spine1', LADO, 1.6 * c);
    this.huesos.girar('Neck', LADO, -0.8 * c);
    this.huesos.girar('Head', ALTO, -0.8 * Math.sin(this.fase - 0.5) * brio);
    pierna('Left', 1);
    pierna('Right', -1);
    // El brazo suelto se balancea al revés que su pierna; el otro sigue recogido ante la faja.
    this.huesos.girar('LeftArm', LADO, 5.5 * Math.sin(this.fase - 0.35) * brio);
    this.huesos.girar('LeftForeArm', LADO, 2.5 * (Math.sin(this.fase - 0.7) - 0.6) * brio);
    this.huesos.girar('RightArm', LADO, -1.8 * Math.sin(this.fase - 0.35) * brio);
  }
}
