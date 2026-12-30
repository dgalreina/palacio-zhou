import * as THREE from 'three/webgpu';

/** Lo que baja la cadera y lo que se echa atrás al sentarse sobre los talones en el cojín: los de blender/sentada.py. */
const BAJA = new THREE.Vector3(0, -0.542, -0.098);
/** Lo que traen yun-sentada.bin y yun-cama.bin, en este orden. */
const PIEZAS = ['falda', 'gasa', 'hilo', 'lazo', 'cuentas'];
/** Grados que se inclina hacia delante a medio bajar: recta del todo, parecía un ascensor. */
const SE_INCLINA = 13;
const QUIETOS = ['Hips', 'LeftUpLeg', 'RightUpLeg', 'LeftLeg', 'RightLeg'];

/** Lo que ella lleva de cintura para abajo, que cae de otra manera según la postura. */
export function piezasDe(modelo: THREE.Object3D) {
  const mallas = new Map<string, THREE.SkinnedMesh>();
  modelo.traverse((o) => {
    if (o instanceof THREE.SkinnedMesh) mallas.set((o.material as THREE.Material).name, o);
  });
  return PIEZAS.map((n) => mallas.get(n)!);
}

/** Una caída, vista desde el modelo: dónde está cada punto y hacia dónde mira, todas las piezas seguidas. */
export interface Caida {
  sitios: Float32Array;
  normales: Float32Array;
}

/** `tope`: los metros del número más grande; `resta`: lo que hay que descontarle. */
export function leerCaida(piezas: THREE.SkinnedMesh[], datos: ArrayBuffer, tope = 1, resta = new THREE.Vector3()): Caida {
  const total = piezas.reduce((suma, m) => suma + m.geometry.attributes.position!.count, 0);
  if (datos.byteLength < total * 9 || datos.byteLength > total * 9 + 1) throw new Error('La falda caída no es de este yun.glb: hay que volver a sacarla con blender/sentada.py y blender/acostada.py');
  const menos = resta.toArray();
  return {
    sitios: Float32Array.from(new Int16Array(datos, 0, total * 3), (v, i) => (v * tope) / 32767 - menos[i % 3]!),
    normales: Float32Array.from(new Int8Array(datos, total * 6, total * 3)),
  };
}

/** Guarda una caída como otra forma de cada pieza, quitándole la postura que ella tiene ahora mismo. */
export function guardarCaida(modelo: THREE.Object3D, piezas: THREE.SkinnedMesh[], { sitios, normales }: Caida) {
  let desde = 0;
  return piezas.map((malla) => {
    const { position, normal, skinIndex, skinWeight } = malla.geometry.attributes as Record<string, THREE.BufferAttribute>;
    const { bones, boneInverses } = malla.skeleton;
    const alMundo = bones.map((b, i) => new THREE.Matrix4().multiplyMatrices(b.matrixWorld, boneInverses[i]!));
    const [m, v, n] = [new THREE.Matrix4(), new THREE.Vector3(), new THREE.Vector3()];
    const cambia = new Float32Array(position!.count * 3);
    const gira = new Float32Array(position!.count * 3);
    for (let i = 0; i < position!.count; i++) {
      m.elements.fill(0);
      for (let k = 0; k < 4; k++) {
        const peso = skinWeight!.getComponent(i, k);
        if (peso) alMundo[skinIndex!.getComponent(i, k)]!.elements.forEach((e, j) => (m.elements[j]! += e * peso));
      }
      m.multiply(malla.bindMatrix).invert().multiply(modelo.matrixWorld);
      const c = (desde + i) * 3;
      v.fromArray(sitios, c).applyMatrix4(m);
      n.fromArray(normales, c).transformDirection(m);
      cambia.set([v.x - position!.getX(i), v.y - position!.getY(i), v.z - position!.getZ(i)], i * 3);
      gira.set([n.x - normal!.getX(i), n.y - normal!.getY(i), n.z - normal!.getZ(i)], i * 3);
    }
    const formas = malla.geometry.morphAttributes;
    (formas.position ??= []).push(new THREE.BufferAttribute(cambia, 3));
    (formas.normal ??= []).push(new THREE.BufferAttribute(gira, 3));
    malla.geometry.morphTargetsRelative = true;
    malla.updateMorphTargets();
    desde += position!.count;
    return { malla, cual: formas.position.length - 1 };
  }).map(({ malla, cual }) => ({ get cuanto() { return malla.morphTargetInfluences!; }, cual })); // La lista se pide cada vez: al sumar otra caída, la malla estrena otra.
}

/**
 * Yun, sentada sobre los talones. Lo que lleva de cintura para abajo cayó otra vez con ella así (blender/sentada.py) y va aparte del modelo:
 * aquí se le quita la postura y se guarda como segunda forma de cada pieza. Las piernas no se doblan, porque bajo la falda no hay piernas.
 */
export class Sentada {
  private readonly huesos: { hueso: THREE.Object3D; giro: THREE.Quaternion }[];
  private readonly cadera: THREE.Object3D;
  private readonly espalda: THREE.Object3D[];
  private readonly giro = new THREE.Quaternion();
  private readonly lado = new THREE.Vector3();
  /** La cadera de pie, vista desde el modelo. */
  private readonly alto: THREE.Vector3;
  private readonly formas: { cuanto: number[]; cual: number }[];
  private readonly meta = new THREE.Vector3();

  /** Con ella derecha, como al vestirse. */
  constructor(
    private readonly modelo: THREE.Object3D,
    datos: ArrayBuffer,
  ) {
    const todos = new Map<string, THREE.Object3D>();
    modelo.traverse((o) => {
      if (o instanceof THREE.Bone) todos.set(o.name.replace(/^mixamorig:?/, ''), o);
    });
    this.huesos = QUIETOS.map((n) => ({ hueso: todos.get(n)!, giro: todos.get(n)!.quaternion.clone() }));
    this.cadera = todos.get('Hips')!;
    this.espalda = ['Spine', 'Spine1', 'Spine2'].map((n) => todos.get(n)!);
    modelo.updateWorldMatrix(true, true);
    this.alto = modelo.worldToLocal(this.cadera.getWorldPosition(new THREE.Vector3()));

    const sitio = this.cadera.position.clone();
    this.colocar(1);
    const piezas = piezasDe(modelo);
    this.formas = guardarCaida(modelo, piezas, leerCaida(piezas, datos));
    this.cadera.position.copy(sitio);
    modelo.updateWorldMatrix(true, true);
  }

  /** Baja la cadera: `k`, de 0, de pie, a 1, sentada. */
  private colocar(k: number) {
    for (const { hueso, giro } of this.huesos) hueso.quaternion.slerp(giro, k);
    this.modelo.updateWorldMatrix(true, true);
    const meta = this.modelo.worldToLocal(this.cadera.getWorldPosition(this.meta)).lerp(this.alto, k).addScaledVector(BAJA, k);
    this.cadera.position.copy(this.cadera.parent!.worldToLocal(this.modelo.localToWorld(meta)));
    this.modelo.updateWorldMatrix(true, true);
  }

  /** Después de la animación. */
  aplicar(k: number) {
    for (const { cuanto, cual } of this.formas) cuanto[cual] = k;
    if (k <= 0) return;
    this.colocar(k);
    const grados = (SE_INCLINA * Math.sin(Math.PI * k)) / this.espalda.length;
    for (const hueso of this.espalda) {
      this.lado.set(1, 0, 0).transformDirection(this.modelo.matrixWorld).applyQuaternion(hueso.parent!.getWorldQuaternion(this.giro).invert());
      hueso.quaternion.premultiply(this.giro.setFromAxisAngle(this.lado, THREE.MathUtils.degToRad(grados)));
    }
  }
}
