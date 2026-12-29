import * as THREE from 'three/webgpu';
import { FRENTE, LADO, type Huesos } from './huesos';
import { caida, type Caida } from './mangas';

/** Lo que se inclina el tronco al apoyarse, de abajo arriba, y lo que levanta la cara, en grados. */
const TRONCO = { Spine: 12, Spine1: 9, Spine2: 7 };
const CARA = { Neck: -10, Head: -21 };
const HOMBROS = 7;
/** Separación de las manos, y dónde queda la muñeca respecto al centro de la madera. */
const MANO = 0.23;
const MUNECA = { atras: 0.075, alto: 0.042 };
/** Desde qué torcido no llega a apoyarse, en radianes. */
const TORCIDO = 0.25;
/** Lo doblado que está el codo con los brazos colgando y en la caída de codo doblado, en radianes. */
const DOBLA = [0.35, 1.05] as const;
const { damp, smoothstep, clamp } = THREE.MathUtils;
type Mano = 'Left' | 'Right';

const [hombro, codo, muneca, a, b, c, x, y, z] = Array.from({ length: 9 }, () => new THREE.Vector3());
const [q, q2] = [new THREE.Quaternion(), new THREE.Quaternion()];
const [desde, hasta] = [new THREE.Matrix4(), new THREE.Matrix4()];

/** Lleva las manos a un sitio doblando hombro, codo y muñeca. Por ahora, a la baranda en que se apoya. */
export class Manos {
  /** El centro de la baranda, arriba, delante de él; sin nada, los brazos van a su aire. */
  baranda?: { x: number; y: number; z: number };
  private ultima?: { x: number; y: number; z: number };
  private cuanto = 0;
  private reloj = 0;
  private readonly dedos: [THREE.Object3D, THREE.Quaternion, Mano][] = [];
  private readonly meta = new THREE.Vector3();

  /** Las mangas cayeron con los brazos colgando, con el codo doblado y apoyadas (blender/gala.py): aquí se pasa de una caída a otra. */
  private readonly mangas: Caida;
  private readonly codos: [Mano, Caida][];

  constructor(
    modelo: THREE.Object3D,
    private readonly huesos: Huesos,
    private readonly grupo: THREE.Object3D,
  ) {
    this.codos = [['Left', caida(modelo, '_codo', 1)], ['Right', caida(modelo, '_codo', -1)]];
    this.mangas = caida(modelo, '_apoyo');
    modelo.traverse((o) => {
      if (o instanceof THREE.Mesh) for (const n of ['_codo', '_codo_normal']) o.geometry.deleteAttribute(n);
    });
    const { bones, boneInverses } = huesos.esqueleto;
    for (const [i, hueso] of bones.entries()) {
      const [, lado] = /(Left|Right)Hand(?!Thumb)[A-Z]\w*[123]$/.exec(hueso.name) ?? [];
      if (!lado) continue;
      const recto = boneInverses[bones.indexOf(hueso.parent as THREE.Bone)]!.clone().multiply(boneInverses[i]!.clone().invert());
      this.dedos.push([hueso, new THREE.Quaternion().setFromRotationMatrix(recto), lado as Mano]);
    }
  }

  /** De 0 a 1, cuánto está apoyado. */
  get apoyo() {
    return smoothstep(this.cuanto, 0, 1);
  }

  private quiere() {
    if (!this.baranda) return 0;
    this.ultima = this.baranda;
    const rumbo = Math.atan2(this.baranda.x - this.grupo.position.x, this.baranda.z - this.grupo.position.z) - this.grupo.rotation.y;
    return Math.abs(Math.atan2(Math.sin(rumbo), Math.cos(rumbo))) < TORCIDO ? 1 : 0;
  }

  /** Nadie lo ve: que al volver a mirarlo ya esté como toca. */
  saltar() {
    this.cuanto = this.quiere();
  }

  /** Antes de los gestos y de la mirada: el tronco. */
  inclinar(dt: number) {
    const quiere = this.quiere();
    this.cuanto = damp(this.cuanto, quiere, quiere ? 2.2 : 4.5, dt);
    if (this.cuanto < 0.002) return;
    this.reloj += dt;
    const k = this.apoyo;
    // Respira apoyado: el tronco sube y baja apenas.
    const aire = 0.8 * Math.sin(this.reloj * 1.1);
    for (const [hueso, grados] of Object.entries(TRONCO)) this.huesos.girar(hueso, LADO, (grados + aire * 0.4) * k);
    for (const [hueso, grados] of Object.entries(CARA)) this.huesos.girar(hueso, LADO, (grados - aire * 0.5) * k);
    this.huesos.girar('LeftShoulder', FRENTE, -HOMBROS * k);
    this.huesos.girar('RightShoulder', FRENTE, HOMBROS * k);
  }

  /** Con el cuerpo ya en su sitio: los brazos. */
  colocar() {
    this.mangas.poner(this.apoyo);
    this.plegar();
    if (this.cuanto < 0.002 || !this.ultima) return;
    this.grupo.updateWorldMatrix(true, false);
    for (const lado of ['Left', 'Right'] as const) this.alcanzar(lado, this.apoyo);
    for (const [dedo, recto] of this.dedos) dedo.quaternion.slerp(recto, 0.35 * this.apoyo);
    for (const lado of ['Left', 'Right'] as const) this.juntar(lado, 0.75 * this.apoyo);
  }

  /** Cada manga coge sus arrugas de codo doblado según lo que se doble el suyo. */
  private plegar() {
    const en = (v: THREE.Vector3, hueso: string) => v.setFromMatrixPosition(this.huesos.get(hueso)!.matrixWorld);
    for (const [lado, tela] of this.codos) {
      this.huesos.get(`${lado}Arm`)!.updateWorldMatrix(true, true);
      en(codo, `${lado}ForeArm`);
      const dobla = a.subVectors(codo, en(hombro, `${lado}Arm`)).angleTo(b.subVectors(en(muneca, `${lado}Hand`), codo));
      tela.poner(smoothstep(dobla, ...DOBLA) * (1 - this.apoyo));
    }
  }

  /** Los dedos, casi paralelos al corazón: abiertos parecerían una garra. */
  private juntar(lado: Mano, k: number) {
    const hueso = (dedo: string, n: number) => this.huesos.get(`${lado}Hand${dedo}${n}`)!;
    hueso('Middle', 1).parent!.updateWorldMatrix(true, true);
    const rumbo = (dedo: string) => {
      const v = b.setFromMatrixPosition(hueso(dedo, 2).matrixWorld).sub(a.setFromMatrixPosition(hueso(dedo, 1).matrixWorld));
      return Math.atan2(v.x, v.z);
    };
    const recto = rumbo('Middle');
    for (const dedo of ['Index', 'Ring', 'Pinky']) {
      const falta = recto - rumbo(dedo);
      this.volver(hueso(dedo, 1), q.setFromAxisAngle(c.set(0, 1, 0), Math.atan2(Math.sin(falta), Math.cos(falta)) * k));
    }
  }

  /** Un vector visto por él (a su izquierda, arriba, delante), puesto en el mundo. */
  private suyo(v: THREE.Vector3, izquierda: number, arriba: number, delante: number) {
    return v.set(izquierda, arriba, delante).applyQuaternion(this.grupo.quaternion).normalize();
  }

  private alcanzar(lado: Mano, k: number) {
    const s = lado === 'Left' ? 1 : -1;
    const [brazo, antebrazo, mano] = [lado + 'Arm', lado + 'ForeArm', lado + 'Hand'].map((n) => this.huesos.get(n)!) as [THREE.Object3D, THREE.Object3D, THREE.Object3D];
    const antes = [brazo, antebrazo, mano].map((h) => h.quaternion.clone());
    const sitio = (v: THREE.Vector3, h: THREE.Object3D) => v.setFromMatrixPosition(h.matrixWorld);
    brazo.updateWorldMatrix(true, true);
    sitio(hombro, brazo);
    sitio(codo, antebrazo);
    sitio(muneca, mano);
    const [largo1, largo2] = [codo.distanceTo(hombro), muneca.distanceTo(codo)];

    const meta = this.meta.set(this.ultima!.x, this.ultima!.y + MUNECA.alto, this.ultima!.z);
    meta.addScaledVector(this.suyo(a, 1, 0, 0), MANO * s).addScaledVector(this.suyo(a, 0, 0, 1), -MUNECA.atras);
    // El codo, por el teorema del coseno, abierto hacia fuera y atrás.
    const rumbo = b.subVectors(meta, hombro);
    const lejos = clamp(rumbo.length(), 0.1, (largo1 + largo2) * 0.998);
    rumbo.normalize();
    const avanza = (largo1 ** 2 - largo2 ** 2 + lejos ** 2) / (2 * lejos);
    const sale = Math.sqrt(Math.max(largo1 ** 2 - avanza ** 2, 0));
    const fuera = this.suyo(c, s * 0.7, 0, -1);
    fuera.addScaledVector(rumbo, -fuera.dot(rumbo)).normalize();
    const nuevoCodo = y.copy(hombro).addScaledVector(rumbo, avanza).addScaledVector(fuera, sale);
    const llega = z.copy(hombro).addScaledVector(rumbo, lejos);

    this.volver(brazo, q.setFromUnitVectors(a.subVectors(codo, hombro).normalize(), x.subVectors(nuevoCodo, hombro).normalize()));
    brazo.updateWorldMatrix(false, true);
    sitio(codo, antebrazo);
    sitio(muneca, mano);
    this.volver(antebrazo, q.setFromUnitVectors(a.subVectors(muneca, codo).normalize(), x.subVectors(llega, codo).normalize()));
    antebrazo.updateWorldMatrix(false, true);

    // La palma, plana sobre la madera, con los dedos por delante y algo hacia dentro.
    const giro = this.palma(lado, mano, s);
    // Parte de lo que gira la muñeca lo pone el antebrazo.
    const eje = a.subVectors(sitio(muneca, mano), sitio(codo, antebrazo)).normalize();
    const vuelta = 2 * Math.atan2(giro.x * eje.x + giro.y * eje.y + giro.z * eje.z, giro.w);
    this.volver(antebrazo, q2.setFromAxisAngle(eje, Math.atan2(Math.sin(vuelta), Math.cos(vuelta)) * 0.5));
    antebrazo.updateWorldMatrix(false, true);
    this.volver(mano, this.palma(lado, mano, s));

    [brazo, antebrazo, mano].forEach((h, i) => h.quaternion.slerpQuaternions(antes[i]!, h.quaternion.clone(), k));
  }

  /** Lo que le falta girar a la mano para quedar apoyada. */
  private palma(lado: Mano, mano: THREE.Object3D, s: number) {
    const en = (dedo: string, v: THREE.Vector3) => v.setFromMatrixPosition(this.huesos.get(`${lado}Hand${dedo}1`)!.matrixWorld);
    const base = (m: THREE.Matrix4, dedos: THREE.Vector3, pulgar: THREE.Vector3) => {
      dedos.normalize();
      pulgar.addScaledVector(dedos, -pulgar.dot(dedos)).normalize();
      return m.makeBasis(dedos, pulgar, z.crossVectors(dedos, pulgar));
    };
    base(desde, en('Middle', x).sub(muneca.setFromMatrixPosition(mano.matrixWorld)), en('Index', y).sub(en('Pinky', c)));
    base(hasta, this.suyo(x, -s * 0.18, -0.1, 1), this.suyo(y, -s, 0, 0));
    return q.setFromRotationMatrix(hasta.multiply(desde.transpose()));
  }

  /** Gira un hueso en el mundo. */
  private volver(hueso: THREE.Object3D, giro: THREE.Quaternion) {
    const padre = hueso.parent!.getWorldQuaternion(new THREE.Quaternion());
    hueso.quaternion.premultiply(padre.clone().invert().multiply(giro).multiply(padre));
  }
}
