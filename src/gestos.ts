import * as THREE from 'three/webgpu';
import { ALTO, FRENTE, LADO, type Huesos } from './huesos';

const { damp, smoothstep } = THREE.MathUtils;
const [hombro, codo, muneca, meta, v1, v2, v3, v4, v5] = Array.from({ length: 9 }, () => new THREE.Vector3()) as [THREE.Vector3, THREE.Vector3, THREE.Vector3, THREE.Vector3, THREE.Vector3, THREE.Vector3, THREE.Vector3, THREE.Vector3, THREE.Vector3];
const [q1, q2] = [new THREE.Quaternion(), new THREE.Quaternion()];
const en = (v: THREE.Vector3, h: THREE.Object3D) => v.setFromMatrixPosition(h.matrixWorld);
/** Lo que asoma la yema más allá del último hueso del dedo. */
const YEMA = 0.02;
/** Parte del agacharse en que las manos ya han llegado delante: van antes que la cadera. */
const DELANTE = 0.3;
/** Metros que las manos siguen adelantadas hasta que el borde del faldón ha pasado por ellas. */
const SALVA = 0.085;

/** Grados que se mueve un hueso: hacia delante (o hacia arriba, si ya va por delante), hacia fuera y hacia dentro. */
type Giro = readonly [delante: number, fuera: number, dentro?: number];
interface Brazo {
  brazo: Giro;
  antebrazo: Giro;
  mano?: Giro;
}
type Rumbo = readonly [fuera: number, arriba: number, delante: number];
/** Una mano a un sitio, medido desde un hueso en metros: hacia su lado, arriba y delante. `codo`: hacia dónde queda el codo. */
interface Alcance {
  lado: 'Left' | 'Right';
  /** Desde la cabeza, si no se dice otro. `Leg` es la rodilla de su lado. */
  desde?: 'Hips' | 'Leg';
  a: Rumbo;
  codo: Rumbo;
  /** Lo que llega ahí son las yemas de los dos primeros dedos, y no la muñeca; el sitio se mueve con la cara. */
  yemas?: boolean;
  /** Hacia dónde apuntan los dedos y mira la palma. Sin ellos, `mano`: grados que se dobla. */
  dedos?: Rumbo;
  palma?: Rumbo;
  mano?: Giro;
  /** Grados que recoge cada falange del anular y del meñique, y el pulgar: quedan dos dedos tiesos. */
  recoge?: readonly [number, number, number];
}

interface Postura {
  izquierda?: Brazo;
  derecha?: Brazo;
  /** Las manos que van a un sitio. */
  alza?: readonly Alcance[];
  /** Grados que echa hacia delante la espalda y la cabeza. */
  espalda?: number;
  cabeza?: number;
  /** De 0 a 1, lo que se agacha. */
  agacha?: number;
  /** Segundos que dura; sin decirlo, hasta que se le mande otra cosa. */
  dura?: number;
  /** Lo que se mueve esa mano hacia los lados mientras tanto: metros y veces por segundo. */
  frota?: readonly [number, number];
}

/** La palma en la faja, con los dedos hacia delante. */
const enJarras = (lado: 'Left' | 'Right'): Alcance => ({ lado, desde: 'Hips', a: [0.222, 0.1, -0.015], codo: [1, -0.1, -0.35], dedos: [-0.36, -0.3, 0.88], palma: [-0.8, -0.1, -0.5] });
/** El antebrazo cruzado sobre la rodilla, con la mano colgando. */
const enRodilla = (lado: 'Left' | 'Right'): Alcance => ({ lado, desde: 'Leg', a: [-0.03, 0.125, 0.11], codo: [0.6, 0, -1], dedos: [-0.35, -0.75, 0.55], palma: [-0.1, -0.55, -0.8] });
const ATRAS: Brazo = { brazo: [-26, 6], antebrazo: [-6, -44] };

/** Lo que llevan dos porteadores: hasta que lo levantan están agachados, con las manos en las varas. */
export interface Carga {
  /** De 0 a 1, lo cogido que lo tiene y lo alto que está. */
  cuanto: number;
  alto: number;
  /** Por dónde coge cada vara, en el palacio, y hacia dónde van. */
  izquierda: THREE.Vector3;
  derecha: THREE.Vector3;
  rumbo: number;
}
/** Agachado para coger las varas: lo que baja, y grados que echa la espalda y levanta la cabeza. */
const COGE = { agacha: 1.2, espalda: 86, cabeza: -72, hombros: 16 } as const;
/** Grados que le tira el peso de los hombros. */
const PESA = 6;
/** De la muñeca a la vara: lo que sube y lo que queda por fuera. */
const PUNO = [0.084, 0.02] as const;

export const POSTURAS = {
  jarras: { alza: [enJarras('Left'), enJarras('Right')] },
  /** Una mano en la cadera. */
  descansa: { alza: [enJarras('Left')] },
  atras: { izquierda: ATRAS, derecha: ATRAS, espalda: -2 },
  /** Se estira, con los brazos en alto. */
  estira: { izquierda: { brazo: [150, 14], antebrazo: [16, -20] }, derecha: { brazo: [150, 14], antebrazo: [16, -20] }, espalda: -9, cabeza: -14, dura: 3.2 },
  /** Mira a lo lejos, con la mano de visera. */
  visera: { alza: [{ lado: 'Right', yemas: true, a: [-0.03, 0.138, 0.198], codo: [1, -0.35, 0.25], dedos: [-0.95, 0.06, 0.12], palma: [0.05, -1, -0.12] }], cabeza: -2, dura: 6 },
  rasca: { alza: [{ lado: 'Right', a: [0.15, 0.03, -0.045], codo: [1, 0.1, 0.2], mano: [0, 0, 20] }], cabeza: 9, dura: 2.8, frota: [0.012, 3.2] },
  /** Se seca la frente con el antebrazo. */
  seca: { alza: [{ lado: 'Left', a: [0.0, 0.14, 0.195], codo: [1, 0.05, 0.6] }], cabeza: 8, dura: 2.4, frota: [0.045, 0.9] },
  /** Dos dedos en la boca y un silbido. */
  silba: { alza: [{ lado: 'Right', yemas: true, a: [-0.007, 0.037, 0.126], codo: [1, -0.8, 0.2], dedos: [-0.62, 0.62, -0.48], palma: [0.15, -0.55, -0.82], recoge: [58, 62, 18] }], espalda: -3, cabeza: -5, dura: 2.2 },
  cuclillas: { alza: [enRodilla('Left'), enRodilla('Right')], espalda: 26, cabeza: -22, agacha: 1 },
  /** Se agacha un momento a mirar algo. */
  revisa: { alza: [enRodilla('Left'), { lado: 'Right', a: [-0.02, -0.34, 0.4], codo: [1, -0.4, 0], dedos: [-0.2, -0.1, 0.95], palma: [-0.25, -1, -0.1] }], espalda: 30, cabeza: 0, agacha: 0.8, dura: 7 },
} satisfies Record<string, Postura>;
export type Gesto = keyof typeof POSTURAS;

/** Lo que hacen los brazos y la espalda de quien espera de pie sin nada que hacer: se suma a su reposo. */
export class Gestos {
  private actual?: Gesto;
  carga?: Carga;
  private resta = 0;
  private reloj = 0;
  /** Del giro de la cabeza, lo que ya trae de serie. */
  private readonly derecha: THREE.Quaternion;
  /** Lo grande que es, comparado con Douzi, con quien se ajustaron las posturas. */
  private readonly talla: number;
  private readonly pesos = new Map<Gesto, number>();

  constructor(
    private readonly huesos: Huesos,
    private readonly cuerpo: THREE.Object3D,
    /** Lo deprisa que se mueve. */
    private readonly viveza = 1,
  ) {
    cuerpo.updateWorldMatrix(true, true);
    this.talla = cuerpo.worldToLocal(en(new THREE.Vector3(), huesos.get('Hips')!)).y / 0.873;
    this.derecha = cuerpo.getWorldQuaternion(new THREE.Quaternion()).invert().multiply(huesos.get('Head')!.getWorldQuaternion(new THREE.Quaternion())).invert();
  }

  /** Lo que está haciendo, si hace algo. */
  get haciendo() {
    return this.actual;
  }

  hacer(gesto?: Gesto) {
    this.actual = gesto;
    this.resta = (gesto && (POSTURAS[gesto] as Postura).dura) ?? Infinity;
  }

  /** De 0 a 1, lo agachado que está: las piernas las dobla quien lleva los pies (src/paso.ts). */
  get agachado() {
    let k = 0;
    for (const [gesto, peso] of this.pesos) k += ((POSTURAS[gesto] as Postura).agacha ?? 0) * smoothstep(peso, 0, 1);
    if (this.carga) k = Math.max(k, COGE.agacha * this.carga.cuanto * this.inclinado);
    return k;
  }

  /** Lo que le falta para ponerse derecho con la carga. */
  private get inclinado() {
    return 1 - (this.carga?.alto ?? 1);
  }

  /** Antes de las piernas: qué toca ahora. */
  avanzar(dt: number) {
    this.reloj += dt * this.viveza;
    this.resta -= dt;
    if (this.resta <= 0) this.actual = undefined;
    if (this.actual && !this.pesos.has(this.actual)) this.pesos.set(this.actual, 0);
    for (const [gesto, peso] of this.pesos) {
      const meta = gesto === this.actual ? 1 : 0;
      const nuevo = damp(peso, meta, (POSTURAS[gesto] as Postura).agacha ? 2.6 : 3.4, dt * this.viveza);
      if (!meta && nuevo < 0.004) this.pesos.delete(gesto);
      else this.pesos.set(gesto, nuevo);
    }
  }

  /** Después de las piernas y de volver la cabeza: la mano que va a ella. */
  alcanzar() {
    if (this.carga) {
      const { cuanto, rumbo } = this.carga;
      const k = smoothstep(cuanto, 0, 1);
      for (const lado of ['Left', 'Right'] as const) {
        const s = lado === 'Left' ? 1 : -1;
        const vara = lado === 'Left' ? this.carga.izquierda : this.carga.derecha;
        const muneca = vara.clone().add(v1.set(s * PUNO[1] * Math.cos(rumbo), PUNO[0], -s * PUNO[1] * Math.sin(rumbo)));
        this.huesos.cerrarMano(lado, 0.7 * smoothstep(cuanto, 0.45, 1));
        this.llevar({ lado, a: [0, 0, 0], codo: [0.35, 0, -1], dedos: [0.1, -1, 0.12], palma: [-1, -0.12, 0] }, 0, k, 0, muneca);
      }
    }
    for (const [gesto, peso] of this.pesos) {
      const p = POSTURAS[gesto] as Postura;
      const [k, agachado] = [smoothstep(peso, 0, 1), !!p.agacha];
      for (const alcance of p.alza ?? []) this.llevar(alcance, p.frota ? p.frota[0] * Math.sin(this.reloj * p.frota[1] * 2 * Math.PI) : 0, agachado ? smoothstep(peso, 0, DELANTE) : k, agachado ? Math.sqrt(Math.sin(Math.PI * k)) : 0);
    }
  }

  private llevar({ lado, desde, a: sitio, codo: hacia, yemas, dedos, palma, mano: giroMano, recoge }: Alcance, frota: number, k: number, salva: number, fijo?: THREE.Vector3) {
    const s = lado === 'Left' ? 1 : -1;
    const [brazo, antebrazo, mano] = ['Arm', 'ForeArm', 'Hand'].map((n) => this.huesos.get(lado + n)!) as [THREE.Object3D, THREE.Object3D, THREE.Object3D];
    const suyos = [brazo, antebrazo, mano];
    const antes = suyos.map((h) => h.quaternion.clone());
    const suyo = (v: THREE.Vector3, [fuera, arriba, delante]: Rumbo) => v.set(s * fuera, arriba, delante).applyQuaternion(this.cuerpo.quaternion);
    this.cuerpo.updateWorldMatrix(true, true);
    const cabeza = this.huesos.get('Head')!;
    const origen = desde ? this.huesos.get(desde === 'Leg' ? lado + desde : desde)! : cabeza;
    // Al agacharse, las manos salvan el faldón por fuera y por delante antes de posarse.
    const rodea = desde === 'Leg' ? Math.sin(Math.PI * k) : 0;
    v1.set(s * (sitio[0] + frota + 0.16 * rodea), sitio[1], sitio[2] + 0.1 * rodea + SALVA * salva).multiplyScalar(desde ? this.talla : 1);
    v1.applyQuaternion(yemas ? cabeza.getWorldQuaternion(q1).multiply(this.derecha) : this.cuerpo.quaternion);
    if (fijo) meta.copy(fijo);
    else en(meta, origen).add(v1);
    const orientar = () => {
      if (!dedos || !palma) return;
      const [indice, menique, medio] = ['Index1', 'Pinky1', 'Middle1'].map((n) => this.huesos.get(`${lado}Hand${n}`)!) as [THREE.Object3D, THREE.Object3D, THREE.Object3D];
      const marco = (largo: THREE.Vector3, dorso: THREE.Vector3) => {
        const x = largo.clone().normalize();
        const y = dorso.addScaledVector(x, -dorso.dot(x)).normalize();
        return new THREE.Quaternion().setFromRotationMatrix(new THREE.Matrix4().makeBasis(x, y, new THREE.Vector3().crossVectors(x, y)));
      };
      const largo = en(new THREE.Vector3(), medio).sub(en(v2, mano));
      const cruza = en(new THREE.Vector3(), menique).sub(en(v2, indice));
      const tiene = marco(largo, new THREE.Vector3().crossVectors(largo, cruza).multiplyScalar(s));
      const quiere = marco(suyo(new THREE.Vector3(), dedos), suyo(new THREE.Vector3(), palma).negate());
      const padre = mano.parent!.getWorldQuaternion(q1);
      mano.quaternion.premultiply(q2.copy(quiere).multiply(tiene.invert()).multiply(padre)).premultiply(padre.invert());
      mano.updateWorldMatrix(false, true);
    };
    orientar();
    if (recoge) this.cerrar(lado, recoge, k);
    if (yemas) {
      // De la muñeca a las yemas, con la mano ya vuelta.
      const [i2, i3, m2, m3] = ['Index2', 'Index3', 'Middle2', 'Middle3'].map((n) => en(new THREE.Vector3(), this.huesos.get(`${lado}Hand${n}`)!)) as [THREE.Vector3, THREE.Vector3, THREE.Vector3, THREE.Vector3];
      const punta = (a: THREE.Vector3, b: THREE.Vector3) => a.subVectors(b, a).normalize().multiplyScalar(YEMA).add(b);
      meta.sub(punta(i2, i3).add(punta(m2, m3)).multiplyScalar(0.5).sub(en(v1, mano)));
    }
    en(hombro, brazo);
    en(codo, antebrazo);
    en(muneca, mano);
    const [largo1, largo2] = [codo.distanceTo(hombro), muneca.distanceTo(codo)];
    const rumbo = v2.subVectors(meta, hombro);
    const lejos = Math.min(rumbo.length(), (largo1 + largo2) * 0.998);
    rumbo.normalize();
    const avanza = (largo1 ** 2 - largo2 ** 2 + lejos ** 2) / (2 * lejos);
    const sale = Math.sqrt(Math.max(largo1 ** 2 - avanza ** 2, 0));
    const fuera = suyo(v3, hacia);
    fuera.addScaledVector(rumbo, -fuera.dot(rumbo)).normalize();
    const nuevo = v4.copy(hombro).addScaledVector(rumbo, avanza).addScaledVector(fuera, sale);
    const llega = v5.copy(hombro).addScaledVector(rumbo, lejos);
    this.volver(brazo, codo.sub(hombro).normalize(), v1.subVectors(nuevo, hombro).normalize());
    brazo.updateWorldMatrix(false, true);
    en(codo, antebrazo);
    en(muneca, mano);
    this.volver(antebrazo, muneca.sub(codo).normalize(), v1.subVectors(llega, codo).normalize());
    antebrazo.updateWorldMatrix(false, true);
    orientar();
    suyos.forEach((h, i) => h.quaternion.slerpQuaternions(antes[i]!, h.quaternion.clone(), k));
    if (giroMano) this.girar(lado + 'Hand', s, giroMano, k);
  }

  /** Recoge el anular y el meñique, junta los otros dos y cruza el pulgar por la palma. */
  private cerrar(lado: 'Left' | 'Right', recoge: Rumbo, k: number) {
    const hueso = (n: string) => this.huesos.get(`${lado}Hand${n}`)!;
    for (const dedo of ['Ring', 'Pinky']) recoge.forEach((g, i) => hueso(`${dedo}${i + 1}`).rotateX(THREE.MathUtils.degToRad(g * k)));
    const hacia = (desde: string, hasta: string) => en(new THREE.Vector3(), hueso(hasta)).sub(en(v5, hueso(desde))).normalize();
    const mezclar = (n: string, de: THREE.Vector3, a: THREE.Vector3) => {
      this.volver(hueso(n), de, a.clone().sub(de).multiplyScalar(k).add(de).normalize());
      hueso(n).updateWorldMatrix(false, true);
    };
    const [indice, medio] = [hacia('Index1', 'Index3'), hacia('Middle1', 'Middle3')];
    const juntos = indice.clone().add(medio).normalize();
    // Un poco hacia el otro: así se tocan las yemas.
    const cruza = hacia('Index1', 'Pinky1');
    mezclar('Index1', indice, juntos.clone().addScaledVector(cruza, 0.05).normalize());
    mezclar('Middle1', medio, juntos.clone().addScaledVector(cruza, -0.05).normalize());
    const palma = new THREE.Vector3().crossVectors(cruza, juntos).multiplyScalar(lado === 'Left' ? 1 : -1).normalize();
    const pulgar = juntos.clone().multiplyScalar(0.9).addScaledVector(palma, 0.3).addScaledVector(cruza, 0.3).normalize();
    mezclar('Thumb1', hacia('Thumb1', 'Thumb2'), pulgar);
    mezclar('Thumb2', hacia('Thumb2', 'Thumb3'), pulgar.clone().addScaledVector(cruza, 0.35).normalize());
  }

  /** Gira un hueso, en el mundo, para que lo que apuntaba a `de` apunte a `a`. */
  private volver(hueso: THREE.Object3D, de: THREE.Vector3, a: THREE.Vector3) {
    const padre = hueso.parent!.getWorldQuaternion(q1);
    hueso.quaternion.premultiply(q2.setFromUnitVectors(de, a).multiply(padre)).premultiply(padre.invert());
  }

  private girar(hueso: string, s: 1 | -1, [delante, fuera, dentro = 0]: Giro, k: number) {
    this.huesos.girar(hueso, FRENTE, s * fuera * k);
    this.huesos.girar(hueso, LADO, -delante * k);
    this.huesos.girar(hueso, ALTO, -s * dentro * k);
  }

  /** Después de las piernas. */
  aplicar() {
    if (this.carga) {
      const k = smoothstep(this.carga.cuanto, 0, 1) * this.inclinado;
      for (const [hueso, parte] of [['Spine', 0.35], ['Spine1', 0.4], ['Spine2', 0.25]] as const) this.huesos.girar(hueso, LADO, (COGE.espalda * k + 2) * parte);
      for (const hueso of ['Neck', 'Head']) this.huesos.girar(hueso, LADO, (COGE.cabeza / 2) * k);
      const caen = PESA * smoothstep(this.carga.cuanto, 0, 1) * this.carga.alto + COGE.hombros * k;
      this.huesos.girar('LeftShoulder', FRENTE, -caen);
      this.huesos.girar('RightShoulder', FRENTE, caen);
    }
    for (const [gesto, peso] of this.pesos) {
      const p = POSTURAS[gesto] as Postura;
      const k = smoothstep(peso, 0, 1);
      for (const [hueso, parte] of [['Spine', 0.3], ['Spine1', 0.4], ['Spine2', 0.3]] as const) this.huesos.girar(hueso, LADO, (p.espalda ?? 0) * parte * k);
      for (const hueso of ['Neck', 'Head']) this.huesos.girar(hueso, LADO, ((p.cabeza ?? 0) / 2) * k);
      this.brazo('Left', 1, p.izquierda, k);
      this.brazo('Right', -1, p.derecha, k);
    }
  }

  private brazo(lado: 'Left' | 'Right', s: 1 | -1, brazo: Brazo | undefined, k: number) {
    if (!brazo) return;
    this.girar(lado + 'Arm', s, brazo.brazo, k);
    this.girar(lado + 'ForeArm', s, brazo.antebrazo, k);
    if (brazo.mano) this.girar(lado + 'Hand', s, brazo.mano, k);
  }
}
