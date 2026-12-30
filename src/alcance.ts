import * as THREE from 'three/webgpu';

const nuevo = () => new THREE.Vector3();
const [hombro, codo, muneca, llega, rumbo, sale, dedos, a, b, c] = [nuevo(), nuevo(), nuevo(), nuevo(), nuevo(), nuevo(), nuevo(), nuevo(), nuevo(), nuevo()] as const;
const [q, q2, padre] = [new THREE.Quaternion(), new THREE.Quaternion(), new THREE.Quaternion()];
const [desde, hasta] = [new THREE.Matrix4(), new THREE.Matrix4()];
const en = (v: THREE.Vector3, h: THREE.Object3D) => v.setFromMatrixPosition(h.matrixWorld);

/** Un brazo: de aquí salen el hombro, el codo, la muñeca y hacia dónde caen los dedos. */
export interface Brazo {
  s: 1 | -1;
  brazo: THREE.Object3D;
  antebrazo: THREE.Object3D;
  mano: THREE.Object3D;
  medio: THREE.Object3D;
  indice: THREE.Object3D;
  menique: THREE.Object3D;
}

/** Gira un hueso en el mundo. */
function volver(hueso: THREE.Object3D, giro: THREE.Quaternion) {
  hueso.parent!.getWorldQuaternion(padre);
  hueso.quaternion.premultiply(q2.copy(padre).invert().multiply(giro).multiply(padre));
  hueso.updateWorldMatrix(true, true);
}

function base(m: THREE.Matrix4, largo: THREE.Vector3, pulgar: THREE.Vector3) {
  largo.normalize();
  pulgar.addScaledVector(largo, -pulgar.dot(largo)).normalize();
  return m.makeBasis(largo, pulgar, c.crossVectors(largo, pulgar));
}

/** Lo que le falta girar a la mano para que los dedos vayan hacia `hacia` y el pulgar hacia `pulgar`, todo en el mundo. */
function falta(que: Brazo, hacia: THREE.Vector3, pulgar: THREE.Vector3) {
  base(desde, en(a, que.medio).sub(en(dedos, que.mano)), en(b, que.indice).sub(en(dedos, que.menique)));
  base(hasta, a.copy(hacia), b.copy(pulgar));
  return q.setFromRotationMatrix(hasta.multiply(desde.transpose()));
}

/** Lleva la muñeca a `meta` doblando hombro y codo, con el codo hacia `fuera`, y pone la mano. De la postura que trae, `k`, de 0 a 1. Todo en el mundo. */
export function alcanzar(que: Brazo, k: number, meta: THREE.Vector3, fuera: THREE.Vector3, hacia: THREE.Vector3, pulgar: THREE.Vector3) {
  if (k <= 0) return;
  const huesos = [que.brazo, que.antebrazo, que.mano];
  const antes = huesos.map((h) => h.quaternion.clone());
  que.brazo.updateWorldMatrix(true, true);
  en(hombro, que.brazo);
  en(codo, que.antebrazo);
  en(muneca, que.mano);
  const [arriba, abajo] = [codo.distanceTo(hombro), muneca.distanceTo(codo)];
  rumbo.subVectors(meta, hombro);
  const lejos = THREE.MathUtils.clamp(rumbo.length(), 0.1, (arriba + abajo) * 0.995);
  rumbo.normalize();
  const avanza = (arriba ** 2 - abajo ** 2 + lejos ** 2) / (2 * lejos);
  sale.copy(fuera).addScaledVector(rumbo, -fuera.dot(rumbo)).normalize();
  const dobla = b.copy(hombro).addScaledVector(rumbo, avanza).addScaledVector(sale, Math.sqrt(Math.max(arriba ** 2 - avanza ** 2, 0)));
  llega.copy(hombro).addScaledVector(rumbo, lejos);
  volver(que.brazo, q.setFromUnitVectors(a.subVectors(codo, hombro).normalize(), dobla.sub(hombro).normalize()));
  en(codo, que.antebrazo);
  en(muneca, que.mano);
  volver(que.antebrazo, q.setFromUnitVectors(a.subVectors(muneca, codo).normalize(), b.subVectors(llega, codo).normalize()));
  // La mitad de lo que gira la muñeca lo pone el antebrazo.
  const giro = falta(que, hacia, pulgar).clone();
  const eje = a.subVectors(en(muneca, que.mano), en(codo, que.antebrazo)).normalize().clone();
  const vuelta = 2 * Math.atan2(giro.x * eje.x + giro.y * eje.y + giro.z * eje.z, giro.w);
  volver(que.antebrazo, q.setFromAxisAngle(eje, Math.atan2(Math.sin(vuelta), Math.cos(vuelta)) * 0.5));
  volver(que.mano, falta(que, hacia, pulgar));
  huesos.forEach((h, i) => h.quaternion.slerpQuaternions(antes[i]!, h.quaternion.clone(), k));
  que.brazo.updateWorldMatrix(true, true);
}
