import * as THREE from 'three/webgpu';
import { mix, positionGeometry, positionLocal, sin, smoothstep, uniform, vec3 } from 'three/tsl';
import { ALTO, FRENTE, LADO, type Huesos } from './huesos';

/** Metros que avanza con dos pasos, a su ritmo tranquilo. */
const ZANCADA = 1.02;
/** Rapidez a la que el paso es el entero; más despacio, pasos más cortos. */
export const PASEO = 0.8;
/** Grados que se adelanta y se atrasa cada pierna, y lo que dobla la rodilla al pasar. */
const PIERNA = 15;
const RODILLA = 34;
const [MUSLO, PANTORRILLA] = [0.46, 0.435];
/** Desde qué altura cuelga la tela, en metros del modelo. */
const CADERA = 0.93;
/** Las telas que caen hasta el suelo. */
const TELAS = /^(ropa|bordado|lino-blanco.*)$/;
const { degToRad, damp, clamp, smoothstep: rampa } = THREE.MathUtils;

/**
 * La tela venía sujeta a las piernas, y cada capa a su manera: al andar, la túnica se salía del manto. Aquí pasa a
 * colgar entera de la cadera, y sus puntos se corrigen para que en la postura de ahora caiga igual que antes.
 */
function soltarPiernas(malla: THREE.SkinnedMesh) {
  const { position, normal, skinIndex, skinWeight } = malla.geometry.attributes as Record<string, THREE.BufferAttribute>;
  const { bones, boneInverses } = malla.skeleton;
  bones[0]!.updateWorldMatrix(true, true);
  malla.updateWorldMatrix(true, false);
  const alMundo = malla.matrixWorld.clone().invert();
  const matrices = bones.map((b, i) => alMundo.clone().multiply(b.matrixWorld).multiply(boneInverses[i]!));
  const cadera = bones.findIndex((b) => b.name.endsWith('Hips'));
  const pierna = bones.map((b) => /(Leg|Foot|Toe\w*)$/.test(b.name));
  const [antes, luego] = [new THREE.Matrix4(), new THREE.Matrix4()];
  const [p, n, q] = [new THREE.Vector3(), new THREE.Vector3(), new THREE.Matrix3()];
  for (let i = 0; i < position!.count; i++) {
    let suelta = 0;
    antes.elements.fill(0);
    luego.elements.fill(0);
    const huesos = [0, 1, 2, 3].map((k) => [skinIndex!.getComponent(i, k), skinWeight!.getComponent(i, k)] as const);
    for (const [k, [hueso, peso]] of huesos.entries()) {
      if (!peso) continue;
      const nuevo = pierna[hueso] ? cadera : hueso;
      if (nuevo !== hueso) {
        suelta += peso;
        skinIndex!.setComponent(i, k, cadera);
      }
      for (let e = 0; e < 16; e++) {
        antes.elements[e]! += matrices[hueso]!.elements[e]! * peso;
        luego.elements[e]! += matrices[nuevo]!.elements[e]! * peso;
      }
    }
    if (!suelta) continue;
    const cambio = luego.invert().multiply(antes);
    p.fromBufferAttribute(position!, i).applyMatrix4(cambio);
    position!.setXYZ(i, p.x, p.y, p.z);
    n.fromBufferAttribute(normal!, i).applyMatrix3(q.getNormalMatrix(cambio)).normalize();
    normal!.setXYZ(i, n.x, n.y, n.z);
  }
  for (const a of [position, normal, skinIndex]) a!.needsUpdate = true;
}

/**
 * El andar de un hombre con túnica larga: se suma a la postura de reposo. Las piernas apenas se ven; lo que se ve es
 * la tela, que ellas empujan, y que se queda atrás al moverse.
 */
export class Andar {
  private fase = 0;
  private cuanto = 0;
  /** Lo que se adelantan rodilla y tobillo de la pierna izquierda y de la derecha. */
  private readonly izquierda = uniform(new THREE.Vector2());
  private readonly derecha = uniform(new THREE.Vector2());
  /** Lo que la tela se queda atrás, en el bajo. */
  private readonly rezago = uniform(new THREE.Vector2());
  private readonly cuesta = uniform(0);
  private readonly onda = uniform(new THREE.Vector2());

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
      if (o instanceof THREE.SkinnedMesh) soltarPiernas(o);
      material.positionNode = positionLocal.add(this.empujar());
    });
  }

  /** Lo que se mueve cada punto de la tela. Es igual para todas las capas, así que no se cruzan. */
  private empujar() {
    const p = positionGeometry;
    // Las mangas también bajan de la cadera, pero cuelgan más afuera y siguen al brazo.
    const suya = smoothstep(0.42, 0.33, p.x.abs());
    const baja = smoothstep(CADERA, 0.05, p.y).mul(suya);
    const pierna = (d: THREE.UniformNode<'vec2', THREE.Vector2>) =>
      mix(d.x.mul(smoothstep(CADERA, 0.51, p.y)), d.y, smoothstep(0.51, 0.08, p.y));
    const adelanta = mix(pierna(this.derecha), pierna(this.izquierda), smoothstep(-0.13, 0.13, p.x));
    // La pierna solo empuja la tela que tiene delante: por delante si avanza, por detrás si se atrasa.
    const delante = smoothstep(-0.03, 0.1, p.z);
    const detras = smoothstep(0.05, -0.08, p.z);
    const empuje = adelanta.max(0).mul(delante).add(adelanta.min(0).mul(detras)).mul(0.8).mul(suya);
    const onda = sin(this.onda.x.add(p.y.mul(-7)).add(p.x.mul(9))).mul(this.onda.y).mul(baja);
    return vec3(
      this.rezago.x.mul(baja.pow(1.6)).add(onda.mul(0.6)),
      p.z.mul(this.cuesta).mul(smoothstep(0.55, 0.05, p.y)).mul(suya),
      empuje.add(this.rezago.y.mul(baja.pow(1.6))).add(onda),
    );
  }

  /**
   * `rapidez` hacia delante, en metros por segundo; `vuelta`, lo que gira, en radianes por segundo; `cuesta`, lo que
   * sube el suelo por cada metro.
   */
  actualizar(dt: number, rapidez: number, vuelta: number, cuesta: number) {
    this.cuanto = damp(this.cuanto, clamp(rapidez / PASEO, 0, 1.2), 7, dt);
    const c = this.cuanto;
    // Pasos más cortos al arrancar y al parar, no solo más lentos.
    const largo = Math.sqrt(c);
    if (c > 0.02) this.fase = (this.fase + (rapidez / (ZANCADA * Math.max(0.35, largo))) * 2 * Math.PI * dt) % (2 * Math.PI);
    // Al girar en el sitio también mueve los pies.
    else if (Math.abs(vuelta) > 0.3) this.fase = (this.fase + 5 * dt) % (2 * Math.PI);
    const gira = clamp(Math.abs(vuelta) / 2, 0, 0.3) * (1 - Math.min(1, c));
    const brio = largo + gira;

    this.rezago.value.x = damp(this.rezago.value.x, clamp(-vuelta * 0.035, -0.07, 0.07), 4, dt);
    this.rezago.value.y = damp(this.rezago.value.y, -0.05 * c, 3, dt);
    this.cuesta.value = damp(this.cuesta.value, clamp(cuesta, -0.4, 0.4), 6, dt);
    this.onda.value.set(this.fase * 2, 0.009 * Math.min(1, brio));
    if (brio < 0.02) {
      this.izquierda.value.set(0, 0);
      this.derecha.value.set(0, 0);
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
      (s > 0 ? this.izquierda : this.derecha).value.set(rodilla, rodilla + PANTORRILLA * Math.sin(degToRad(muslo - dobla)));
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
