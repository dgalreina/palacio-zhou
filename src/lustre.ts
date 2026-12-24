import * as THREE from 'three/webgpu';
import {
  abs,
  float,
  materialColor,
  mix,
  normalView,
  pmremTexture,
  positionViewDirection,
  positionWorld,
  reflectVector,
  smoothstep,
  vec3,
} from 'three/tsl';
import { con } from './acabado';
import type { Luces } from './luz';
import { CENTRO_SALON, SALON } from './plano';

/** Lo pulido del palacio: rugosidad del reflejo y cuánto refleja de frente. */
const PULIDOS: Record<string, { rugoso: number; fuerza: number }> = {
  laca: { rugoso: 0.2, fuerza: 0.038 },
  negro: { rugoso: 0.24, fuerza: 0.03 },
  bronce: { rugoso: 0.3, fuerza: 1 },
  oro: { rugoso: 0.28, fuerza: 1 },
  herraje: { rugoso: 0.34, fuerza: 1 },
  friso: { rugoso: 0.3, fuerza: 0.03 },
};

/**
 * Da reflejos a la laca y los metales con las fotos de cada sitio.
 * Hay que llamarla después de hacer las fotos: en ellas no puede salir su propio reflejo.
 */
export function lustrar(escena: THREE.Scene, fotos: Luces['fotos']) {
  if (!con('lustre')) return;
  const hechos = new Map<THREE.Material, THREE.Material>();
  escena.traverse((o) => {
    if (!(o instanceof THREE.Mesh) || o instanceof THREE.SkinnedMesh) return;
    const original = o.material as THREE.MeshStandardMaterial;
    const pulido = PULIDOS[original.name];
    if (!pulido) return;
    let material = hechos.get(original);
    if (!material) hechos.set(original, (material = pulir(original, pulido, fotos)));
    o.material = material;
  });
}

function pulir(original: THREE.MeshStandardMaterial, { rugoso, fuerza }: { rugoso: number; fuerza: number }, fotos: Luces['fotos']) {
  const material = new THREE.MeshStandardNodeMaterial();
  THREE.MeshStandardMaterial.prototype.copy.call(material, original);
  material.name = original.name;
  const foto = (t: THREE.Texture) => pmremTexture(t, reflectVector, float(rugoso)).rgb;
  // Cada pieza refleja el sitio donde está: el aire libre o su salón, que es el mismo en las dos mitades.
  const lejos = (medida: THREE.Node<'float'>, centro: number, medio: number) => smoothstep(medio + 0.6, medio, abs(medida.sub(centro)));
  const dentro = lejos(abs(positionWorld.x), Math.abs(CENTRO_SALON.x), (SALON.x1 - SALON.x0) / 2)
    .mul(lejos(positionWorld.z, CENTRO_SALON.z, (SALON.z1 - SALON.z0) / 2))
    .mul(lejos(positionWorld.y, (SALON.y0 + SALON.y1) / 2, (SALON.y1 - SALON.y0) / 2 + 0.05));
  const reflejo = mix(foto(fotos.patio), mix(foto(fotos.oeste), foto(fotos.este), positionWorld.x.greaterThan(0).select(1, 0)), dentro);
  const rasante = normalView.dot(positionViewDirection).clamp().oneMinus().pow(5);
  if (fuerza === 1) {
    // Metal: todo lo que se ve de él es reflejo, teñido de su color.
    material.envMap = null;
    material.emissiveNode = reflejo.mul(mix(materialColor.rgb.mul(1.8), vec3(1), rasante));
  } else {
    material.emissiveNode = reflejo.mul(rasante.mul(0.45 * (1 - rugoso)).add(fuerza));
  }
  return material;
}
