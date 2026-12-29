import * as THREE from 'three/webgpu';
import { cos, mix, positionGeometry, sin, smoothstep, uniform, vec3 } from 'three/tsl';

// Las medidas de cada uno van como datos (`uniform`) y no escritas en el programa: así Douzi y Shitou comparten el mismo, y el móvil prepara la mitad.

/** Desde qué altura cuelga la tela, si no se dice otra, en metros del modelo. */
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
    private readonly cadera = CADERA,
    /** Cuánto más ancho es el paso de la tela que empujan a la que no: en una falda larga y amplia, si es corto, se quiebra en una arista. */
    private readonly amplia = 1,
  ) {}

  /** Lo que se mueve cada punto de la tela. Es igual para todas las capas, así que no se cruzan. */
  nodo(): THREE.Node<'vec3'> {
    const p = positionGeometry;
    // Las mangas también bajan de la cadera, pero cuelgan más afuera y siguen al brazo.
    const suya = smoothstep(0.47, 0.4, p.x.abs());
    const [cadera, media, reparte, fuerza] = [this.cadera, 0.55 * this.cadera, this.reparte, this.fuerza].map((n) => uniform(n));
    const baja = smoothstep(cadera, 0.05, p.y).mul(suya);
    const pierna = (d: THREE.UniformNode<'vec2', THREE.Vector2>) =>
      mix(d.x.mul(smoothstep(cadera, media, p.y)), d.y, smoothstep(media, 0.08, p.y));
    const adelanta = mix(pierna(this.derecha), pierna(this.izquierda), smoothstep(reparte.negate(), reparte, p.x));
    // La pierna solo empuja la tela que tiene delante: por delante si avanza, por detrás si se atrasa.
    const paso = uniform(0.065 * this.amplia);
    const delante = smoothstep(paso.negate().add(0.035), paso.add(0.035), p.z);
    const detras = smoothstep(paso.sub(0.015), paso.negate().sub(0.015), p.z);
    const empuje = adelanta.max(0).mul(delante).add(adelanta.min(0).mul(detras)).mul(fuerza).mul(suya);
    const onda = sin(this.onda.x.add(p.y.mul(-7)).add(p.x.mul(9))).mul(this.onda.y).mul(baja);
    return vec3(
      this.rezago.x.mul(baja.pow(1.6)).add(onda.mul(0.6)),
      p.z.mul(this.cuesta).mul(smoothstep(0.55, 0.05, p.y)).mul(suya),
      empuje.add(this.rezago.y.mul(baja.pow(1.6))).add(onda),
    );
  }
}

/** Lo que abulta el muslo con el pantalón, en partes de la altura de la cadera. */
const MUSLO = 0.188;

/** El faldón corto de quien enseña las piernas: por delante sube con el muslo que se adelanta, y por detrás con el que se atrasa. */
export class Faldon extends Empuje {
  /** Radianes que se adelanta cada muslo: izquierdo y derecho. */
  readonly muslos = uniform(new THREE.Vector2());

  /** `articulacion`: dónde gira el muslo, hacia delante y hacia arriba; `faja`: la altura de la que cuelga la tela. */
  constructor(
    private readonly articulacion: readonly [number, number],
    private readonly faja: number,
    /** Del muslo, lo que hay hasta la rodilla. */
    private readonly rodilla: number,
  ) {
    super(0.24, 0, articulacion[1]);
  }

  override nodo() {
    const p = positionGeometry;
    const radio = uniform(MUSLO * this.articulacion[1]);
    const [dz, dy] = [p.z.sub(uniform(this.articulacion[0])), p.y.sub(uniform(this.articulacion[1]))];
    // La tela de en medio va con la pierna que más la empuja.
    const suya = this.muslos.mul(vec3(smoothstep(-0.13, -0.01, p.x), smoothstep(0.13, 0.01, p.x), 0).xy);
    const delante = suya.x.max(suya.y).max(0);
    const detras = suya.x.min(suya.y).min(0);
    const angulo = mix(detras, delante, smoothstep(-0.07, 0.05, dz));
    // Se dobla en la faja, no en la cadera: desde ahí corre a lo largo del muslo, cada vez más pegada a él.
    const cuelga = dy.max(uniform(this.faja - this.articulacion[1]));
    const baja = cuelga.sub(dy);
    const holgura = angulo.abs().min(1).mul(0.03).mul(smoothstep(-0.07, 0.05, dz).mul(2).sub(1));
    const [s, c] = [sin(angulo), cos(angulo)];
    const corrido = dz.mul(s).sub(cuelga.mul(c)).add(baja);
    // En cuclillas no vuela: el bajo se posa en el muslo, que abulta más hacia fuera.
    const sentado = smoothstep(0.85, 1.5, angulo);
    const suelta = dz.add(holgura);
    const subido = mix(dz.mul(c).add(cuelga.mul(s)), mix(suelta, smoothstep(0, 0.075, dz).mul(radio), sentado), smoothstep(0, 1, baja.div(mix(0.16, 0.06, sentado))));
    const abulta = p.x.sign().mul(smoothstep(0.05, 0.13, p.x.abs())).mul(smoothstep(0, 0.07, baja)).mul(smoothstep(0.4, 1.4, delante)).mul(0.052);
    // Lo que pasa de la rodilla se dobla sobre ella y cae: recto, parecía una tabla.
    const dobla = corrido.sub(uniform(this.rodilla * 0.9)).max(0).div(radio).mul(sentado);
    const largo = corrido.add(sin(dobla).sub(dobla).mul(radio));
    const alto = subido.sub(cos(dobla).oneMinus().mul(radio));
    return super.nodo().add(vec3(abulta, alto.mul(s).sub(largo.mul(c)).sub(dy), largo.mul(s).add(alto.mul(c)).sub(dz)));
  }
}
