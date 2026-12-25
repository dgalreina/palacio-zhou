import * as THREE from 'three/webgpu';
import { mix, positionGeometry, sin, smoothstep, uniform, vec3 } from 'three/tsl';

/** Desde qué altura cuelga la tela, en metros del modelo. */
const CADERA = 0.93;

/** Lo que las piernas empujan la ropa que cuelga de la cadera, y lo que se queda atrás al moverse. */
export class Empuje {
  /** Lo que se adelantan rodilla y tobillo de la pierna izquierda y de la derecha. */
  readonly izquierda = uniform(new THREE.Vector2());
  readonly derecha = uniform(new THREE.Vector2());
  /** Lo que la tela se queda atrás, en el bajo. */
  readonly rezago = uniform(new THREE.Vector2());
  readonly cuesta = uniform(0);
  readonly onda = uniform(new THREE.Vector2());

  /** `reparte`: metros a cada lado del centro en que se pasa de lo que empuja una pierna a lo que empuja la otra. */
  constructor(
    private readonly reparte = 0.13,
    private readonly fuerza = 0.8,
  ) {}

  /** Lo que se mueve cada punto de la tela. Es igual para todas las capas, así que no se cruzan. */
  nodo() {
    const p = positionGeometry;
    // Las mangas también bajan de la cadera, pero cuelgan más afuera y siguen al brazo.
    const suya = smoothstep(0.47, 0.4, p.x.abs());
    const baja = smoothstep(CADERA, 0.05, p.y).mul(suya);
    const pierna = (d: THREE.UniformNode<'vec2', THREE.Vector2>) =>
      mix(d.x.mul(smoothstep(CADERA, 0.51, p.y)), d.y, smoothstep(0.51, 0.08, p.y));
    const adelanta = mix(pierna(this.derecha), pierna(this.izquierda), smoothstep(-this.reparte, this.reparte, p.x));
    // La pierna solo empuja la tela que tiene delante: por delante si avanza, por detrás si se atrasa.
    const delante = smoothstep(-0.03, 0.1, p.z);
    const detras = smoothstep(0.05, -0.08, p.z);
    const empuje = adelanta.max(0).mul(delante).add(adelanta.min(0).mul(detras)).mul(this.fuerza).mul(suya);
    const onda = sin(this.onda.x.add(p.y.mul(-7)).add(p.x.mul(9))).mul(this.onda.y).mul(baja);
    return vec3(
      this.rezago.x.mul(baja.pow(1.6)).add(onda.mul(0.6)),
      p.z.mul(this.cuesta).mul(smoothstep(0.55, 0.05, p.y)).mul(suya),
      empuje.add(this.rezago.y.mul(baja.pow(1.6))).add(onda),
    );
  }
}
