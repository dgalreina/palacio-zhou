import * as THREE from 'three/webgpu';
import { attribute, materialColor, mix, mx_noise_float, positionLocal, smoothstep, time, vec3 } from 'three/tsl';
import { cargarModelo } from './modelos';
import { PALANQUIN } from './plano';
import { terreno } from './terreno.ts';

// El palanquín, que modela blender/palanquin.py. Va aparte del palacio, con su luz en vivo, porque se moverá.

/** Color de cada material (el de las telas tiñe su dibujo) y lo áspero que es. */
const MATERIALES: Record<string, { color: [number, number, number]; aspero: number; laca?: string }> = {
  varas: { color: [1.15, 1.05, 1.05], aspero: 0.5, laca: 'negro' },
  negro: { color: [0.012, 0.008, 0.007], aspero: 0.55, laca: 'negro' },
  bronce: { color: [0.2, 0.16, 0.09], aspero: 0.45, laca: 'bronce' },
  juncos: { color: [0.92, 0.9, 0.86], aspero: 0.95 },
  canamo: { color: [0.55, 0.47, 0.36], aspero: 0.95 },
  rojo: { color: [0.15, 0.02, 0.018], aspero: 0.9 },
  estera: { color: [0.95, 0.9, 0.8], aspero: 0.9 },
};
const TELAS = new Set(['canamo', 'rojo']);
/** El polvo del camino, que se queda en lo de abajo. */
const POLVO = vec3(0.36, 0.25, 0.15);

function vestir(original: THREE.MeshStandardMaterial, cielo: THREE.Texture, fuerza: number) {
  const { color, aspero, laca } = MATERIALES[original.name];
  const material = new THREE.MeshStandardNodeMaterial();
  THREE.MeshStandardMaterial.prototype.copy.call(material, original);
  material.name = laca ?? original.name; // Con ese nombre, src/lustre.ts le da sus reflejos.
  material.color.setRGB(...color);
  material.roughness = aspero;
  material.metalness = 0;
  material.vertexColors = false; // El color guarda otra cosa: la luz del cielo, el tono y el viento.
  material.envMap = cielo;
  // A la laca, sus reflejos se los pone src/lustre.ts.
  material.envMapIntensity = laca === 'negro' ? fuerza * 0.3 : fuerza;
  material.userData.cubierto = original.name === 'negro'; // Bajo el tejadillo no refleja el cielo.
  if (material.map) material.map.anisotropy = 8;
  // Con tope: en un triángulo visto de canto, el dato se desborda y salían destellos.
  const { x: luz, y: tono, z: mece } = (attribute('color', 'vec4') as unknown as THREE.Node<'vec4'>).clamp();
  const p = positionLocal;
  const mancha = mx_noise_float(p.mul(9)).mul(0.5).add(0.5);
  const limpio = materialColor.mul(tono.sub(0.5).mul(0.35).add(1)).mul(luz.mul(0.5).add(0.5)).mul(mx_noise_float(p.mul(3.1)).mul(0.14).add(1));
  const polvo = smoothstep(0.3, 0, p.y).mul(mancha).mul(laca ? 0.3 : 0.45);
  material.colorNode = mix(limpio, POLVO.mul(luz.mul(0.5).add(0.5)), polvo);
  material.aoNode = luz;
  if (TELAS.has(original.name)) {
    material.side = THREE.DoubleSide;
    // El cáñamo es ralo: por dentro se ve claro cuando le da el sol, y la tierra soleada lo aviva por abajo.
    material.emissiveNode = materialColor.mul(vec3(0.3, 0.2, 0.11)).mul(luz.mul(0.7).add(0.3));
    const brisa = mx_noise_float(vec3(p.x.mul(1.5), p.z.mul(1.5), time.mul(0.35))).add(0.3);
    const onda = p.y.mul(7).add(p.x.mul(5)).add(p.z.mul(5)).sub(time.mul(1.9)).sin();
    const mueve = mece.mul(brisa.mul(0.022).add(onda.mul(0.004)));
    material.positionNode = p.add(vec3(mueve.mul(-0.6), 0, mueve.mul(-1)));
  } else if (!laca) material.emissiveNode = materialColor.mul(vec3(0.2, 0.14, 0.08)).mul(luz.mul(0.7).add(0.3));
  return material;
}

/** El palanquín, posado en su sitio. */
export async function traerPalanquin(cielo: THREE.Texture, fuerza: number) {
  const { scene } = await cargarModelo('palanquin.glb');
  const hechos = new Map<THREE.Material, THREE.Material>();
  scene.traverse((o) => {
    if (!(o instanceof THREE.Mesh)) return;
    const original = o.material as THREE.MeshStandardMaterial;
    if (!hechos.has(original)) hechos.set(original, vestir(original, cielo, fuerza));
    o.material = hechos.get(original)!;
    o.castShadow = o.receiveShadow = true;
  });
  scene.name = 'palanquin';
  const { x, z, vara } = PALANQUIN;
  // Se apoya en las puntas de las varas: el patio no es del todo llano.
  const [sur, norte] = [terreno(x, z + vara.largo), terreno(x, z - vara.largo)];
  const [este, oeste] = [terreno(x + vara.x, z), terreno(x - vara.x, z)];
  scene.position.set(x, (sur + norte) / 2 - 0.004, z);
  scene.rotation.set(Math.atan2(norte - sur, 2 * vara.largo), 0, Math.atan2(este - oeste, 2 * vara.x));
  return scene;
}
