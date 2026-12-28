import * as THREE from 'three/webgpu';
import type { Huesos } from './huesos';

const { smoothstep } = THREE.MathUtils;
/** Desde dónde y hasta dónde sube el brazo mientras la tela cambia de caída: -1, colgando; 1, derecho hacia arriba. */
const SUBE = [-0.62, 0.45] as const;

/** Una segunda caída de la tela, guardada en el modelo: `poner` dice de 0 a 1 cuánto hay de ella. */
export interface Caida {
  poner(cuanto: number): void;
}

/** Prepara la caída que el modelo trae en `atributo`; con `lado`, solo la de esa manga (1, la izquierda). */
export function caida(modelo: THREE.Object3D, atributo: string, lado?: 1 | -1): Caida {
  const mangas: { formas: number[]; cual: number }[] = [];
  modelo.traverse((o) => {
    if (!(o instanceof THREE.Mesh)) return;
    const { [atributo]: sitio, [`${atributo}_normal`]: normal, position } = o.geometry.attributes;
    if (!sitio || !normal) return;
    // Como atributos sueltos ya no hacen falta: ocuparían sitio en la gráfica.
    if (!lado) for (const n of [atributo, `${atributo}_normal`]) o.geometry.deleteAttribute(n);
    const suyo = (de: THREE.BufferAttribute | THREE.InterleavedBufferAttribute) => {
      const solo = new Float32Array(de.count * 3);
      for (let i = 0; i < de.count; i++) if (!lado || position.getX(i) * lado > 0) solo.set([de.getX(i), de.getY(i), de.getZ(i)], i * 3);
      return new THREE.BufferAttribute(solo, 3);
    };
    const cambia = suyo(sitio);
    if (!cambia.array.some((d) => d !== 0)) return;
    const formas = o.geometry.morphAttributes;
    (formas.position ??= []).push(cambia);
    (formas.normal ??= []).push(suyo(normal));
    o.geometry.morphTargetsRelative = true;
    o.updateMorphTargets();
    mangas.push({ formas: o.morphTargetInfluences!, cual: formas.position.length - 1 });
  });
  return { poner: (cuanto) => mangas.forEach(({ formas, cual }) => (formas[cual] = cuanto)) };
}

/** Las mangas de los porteadores cayeron dos veces, con los brazos colgando y en alto (blender/sayal.py): cada una pasa de una caída a la otra según sube su brazo. */
export class Mangas {
  private readonly lados: { brazo: THREE.Object3D; codo: THREE.Object3D; tela: Caida }[];

  constructor(
    modelo: THREE.Object3D,
    private readonly huesos: Huesos,
  ) {
    this.lados = (['Left', 'Right'] as const).map((l) => ({ brazo: huesos.get(l + 'Arm')!, codo: huesos.get(l + 'ForeArm')!, tela: caida(modelo, '_alzado', l === 'Left' ? 1 : -1) }));
    modelo.traverse((o) => {
      if (!(o instanceof THREE.Mesh)) return;
      o.geometry.deleteAttribute('_alzado');
      o.geometry.deleteAttribute('_alzado_normal');
    });
  }

  /** Cuando los brazos ya están en su sitio. */
  actualizar() {
    const en = (h: THREE.Object3D) => new THREE.Vector3().setFromMatrixPosition(h.matrixWorld);
    this.huesos.get('Hips')!.updateWorldMatrix(true, true);
    // Lo que sube se mide contra la espalda, que al agacharse se inclina con el brazo.
    const espalda = en(this.huesos.get('Neck')!).sub(en(this.huesos.get('Spine1')!)).normalize();
    for (const { brazo, codo, tela } of this.lados) tela.poner(smoothstep(en(codo).sub(en(brazo)).normalize().dot(espalda), ...SUBE));
  }
}
