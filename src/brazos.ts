import * as THREE from 'three/webgpu';
import { positionGeometry, positionLocal, select, uniform, vec3 } from 'three/tsl';
import type { Huesos } from './huesos';

const { damp, smoothstep } = THREE.MathUtils;
/** Desde aquí hacia fuera, en el modelo con los brazos estirados, la piel es de antebrazo y mano. */
const ANTEBRAZO = 0.25;

/**
 * Quien lleva las manos juntas dentro de las mangas y puede separarlas para señalar, coger o dar algo. La tela cayó dos
 * veces, una en cada postura (blender/toga.py): aquí se pasa de una a otra a la vez que los brazos.
 */
export class Brazos {
  /** Pide que las separe; mientras no, vuelve a juntarlas. */
  separa = false;
  private cuanto = 0;
  private readonly mangas: { formas: number[]; cual: number }[] = [];
  private readonly posturas: [THREE.Object3D, THREE.Quaternion][] = [];
  /** Con las manos juntas no se ven, y podrían asomar por la tela: no se dibujan. */
  private readonly sevenManos = uniform(0);

  constructor(modelo: THREE.Object3D, huesos: Huesos, separadas: THREE.AnimationClip) {
    for (const pista of separadas.tracks) {
      const [, nombre] = /mixamorig((?:Left|Right)(?:Arm|ForeArm|Hand)\w*)\.quaternion$/.exec(pista.name) ?? [];
      const hueso = nombre && huesos.get(nombre);
      if (hueso) this.posturas.push([hueso, new THREE.Quaternion().fromArray(pista.values)]);
    }
    const vistos = new Set<THREE.Material>();
    modelo.traverse((o) => {
      if (!(o instanceof THREE.Mesh)) return;
      const material = o.material as THREE.MeshStandardNodeMaterial;
      if (/body$/.test(material.name) && !vistos.has(material)) {
        vistos.add(material);
        const brazo = positionGeometry.x.abs().greaterThan(ANTEBRAZO).and(this.sevenManos.lessThan(0.5));
        material.positionNode = select(brazo, vec3(0, 1, 0), positionLocal);
      }
      const { _apoyo: sitio, _apoyo_normal: normal } = o.geometry.attributes;
      if (!sitio || !normal) return;
      o.geometry.deleteAttribute('_apoyo');
      o.geometry.deleteAttribute('_apoyo_normal');
      if (!sitio.array.some((d: number) => d !== 0)) return;
      const formas = o.geometry.morphAttributes;
      (formas.position ??= []).push(sitio);
      (formas.normal ??= []).push(normal);
      o.geometry.morphTargetsRelative = true;
      o.updateMorphTargets();
      this.mangas.push({ formas: o.morphTargetInfluences!, cual: formas.position.length - 1 });
    });
  }

  /** De 0, juntas, a 1, separadas. */
  get abiertos() {
    return smoothstep(this.cuanto, 0, 1);
  }

  /** Después de la animación y antes de los gestos. */
  actualizar(dt: number) {
    this.cuanto = damp(this.cuanto, this.separa ? 1 : 0, 3.2, dt);
    if (Math.abs(this.cuanto - (this.separa ? 1 : 0)) < 0.004) this.cuanto = this.separa ? 1 : 0;
    const k = this.abiertos;
    this.sevenManos.value = k > 0.03 ? 1 : 0;
    for (const { formas, cual } of this.mangas) formas[cual] = k;
    if (k > 0) for (const [hueso, meta] of this.posturas) hueso.quaternion.slerp(meta, k);
  }
}
