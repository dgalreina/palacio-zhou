import * as THREE from 'three/webgpu';
import { max, mix, positionGeometry, smoothstep, uniform, vec3 } from 'three/tsl';
import { Empuje } from './empuje';
import { LADO, type Huesos } from './huesos';

const { clamp, radToDeg } = THREE.MathUtils;
/** Lo alta que queda la cadera sobre donde se sienta, con las piernas dobladas debajo, y el tobillo. */
const ASIENTO = 0.125;
const TOBILLO = 0.045;
/** Grados que se estira el pie: el empeine queda en el suelo. */
const EMPEINE = 74;
/** La tela, sentado: la altura a la que se dobla, lo que baja antes de seguir el muslo, lo que corre por él y lo redondo de los dobleces. */
const CINTURA = 1.03;
const CAE = 0.07;
const MUSLO = 0.42;
const REDONDO = 0.07;

/** La ropa de quien, además de andar, se sienta sobre los talones: por delante corre por los muslos y cae por las rodillas; por detrás se posa en el suelo. */
export class Tunica extends Empuje {
  /** De 0 a 1, lo sentado que está, y la altura del suelo contada en el modelo de pie. */
  readonly sienta = uniform(0);
  readonly suelo = uniform(0);
  /** Lo que el muslo, al doblarse, sube la tela y la lleva hacia delante. */
  readonly sube = uniform(0);
  readonly avanza = uniform(0);

  override nodo() {
    const p = positionGeometry;
    const { sienta: k, suelo, sube, avanza } = this;
    const [cintura, cae, muslo, redondo] = [CINTURA, CAE, MUSLO, REDONDO].map((n) => uniform(n));
    const suave = (x: THREE.Node<'float'>) => x.add(x.mul(x).add(redondo.mul(redondo)).sqrt()).mul(0.5) as THREE.Node<'float'>;
    const s = cintura.sub(p.y).max(0);
    const dobla = smoothstep(0, 0.12, s);
    const [u, v] = [suave(s.sub(cae)), suave(s.sub(cae).sub(muslo))];
    const corre = u.sub(v).mul(dobla);
    // Lo que abultaba hacia delante, tumbado, es el grueso que queda encima del muslo.
    const tumbada = smoothstep(cae, cae.add(redondo.mul(2)), s).mul(smoothstep(cae.add(muslo).add(redondo), cae.add(muslo).sub(redondo), s)).mul(k);
    const delante = vec3(0, max(corre.mul(sube).add(p.z.max(0).mul(tumbada).mul(0.3)), suelo.sub(p.y).add(0.012)), corre.mul(avanza).sub(p.z.max(0).mul(tumbada).mul(0.55)));
    const sobra = suelo.sub(p.y).max(0).mul(k);
    // Lo que sobra por detrás se mete debajo de él: extendido hacia atrás, el bajo hacía un bucle suelto en la estera.
    const detras = vec3(p.x.sign().mul(sobra).mul(0.05), sobra.add(0.012), sobra.mul(0.2));
    const frente = smoothstep(-0.07, 0.05, p.z);
    return super.nodo().mul(k.oneMinus()).add(mix(detras, delante, frente).mul(smoothstep(0, 0.02, k)));
  }
}

/** Dobla las piernas de quien está de pie hasta dejarlo sentado sobre los talones. Se suma a la postura de reposo, después del andar. */
export class Sentarse {
  private readonly muslo: number;
  private readonly canilla: number;
  private readonly cadera: number;
  private readonly tobillo: number;
  private readonly escala: number;

  constructor(
    private readonly huesos: Huesos,
    cuerpo: THREE.Object3D,
    private readonly tela?: Empuje,
  ) {
    cuerpo.updateWorldMatrix(true, true);
    const en = (n: string) => cuerpo.worldToLocal(huesos.get(n)!.getWorldPosition(new THREE.Vector3()));
    const [cadera, rodilla, pie] = ['LeftUpLeg', 'LeftLeg', 'LeftFoot'].map(en) as [THREE.Vector3, THREE.Vector3, THREE.Vector3];
    [this.muslo, this.canilla] = [cadera.distanceTo(rodilla), rodilla.distanceTo(pie)];
    [this.cadera, this.tobillo] = [cadera.y, pie.y];
    this.escala = huesos.get('Hips')!.parent!.getWorldScale(new THREE.Vector3()).y / cuerpo.getWorldScale(new THREE.Vector3()).y;
  }

  /** `k`: de 0, de pie, a 1, sentado. `echa`: grados que se inclina hacia delante. */
  aplicar(k: number, echa: number) {
    if (this.tela instanceof Tunica) {
      this.tela.sienta.value = k;
      this.tela.suelo.value = (this.cadera - ASIENTO) * k;
      this.tela.sube.value = this.tela.avanza.value = 0;
    }
    const { huesos } = this;
    // Sentado, los pies quedan debajo y los tapa la túnica: las suelas asomaban como dos tablas. Encogidos no se ven.
    for (const lado of ['Left', 'Right']) huesos.get(`${lado}Foot`)!.scale.setScalar(k > 0.6 ? 0.01 : 1);
    if (k <= 0) return;
    const baja = (this.cadera - ASIENTO) * k;
    huesos.get('Hips')!.position.y -= baja / this.escala;
    const pie = THREE.MathUtils.lerp(this.tobillo, TOBILLO, k);
    const lejos = clamp(this.cadera - baja - pie, 0.02, (this.muslo + this.canilla) * 0.999);
    const angulo = (a: number, b: number, c: number) => Math.acos(clamp((a * a + b * b - c * c) / (2 * a * b), -1, 1));
    const muslo = radToDeg(angulo(this.muslo, lejos, this.canilla));
    const rodilla = 180 - radToDeg(angulo(this.muslo, this.canilla, lejos));
    if (this.tela instanceof Tunica) {
      const echado = THREE.MathUtils.degToRad(Math.min(90, muslo * 1.06));
      this.tela.sube.value = 1 - Math.cos(echado);
      this.tela.avanza.value = Math.sin(echado);
    }
    // El pie no se tumba hasta que la rodilla llega abajo.
    const tumba = THREE.MathUtils.smoothstep(k, 0.55, 0.95);
    for (const lado of ['Left', 'Right']) {
      huesos.girar(`${lado}UpLeg`, LADO, -muslo);
      huesos.girar(`${lado}Leg`, LADO, rodilla);
      huesos.girar(`${lado}Foot`, LADO, -(rodilla - muslo) * (1 - tumba) + EMPEINE * tumba);
    }
    for (const [hueso, parte] of [['Spine', 0.4], ['Spine1', 0.35], ['Spine2', 0.25]] as const) huesos.girar(hueso, LADO, echa * parte);
    for (const hueso of ['Neck', 'Head']) huesos.girar(hueso, LADO, -echa * 0.3);
  }
}
