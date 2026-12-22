import * as THREE from 'three/webgpu';
import { piezas, tejados, type Material } from './plano';

// Colores planos provisionales; los materiales llegan en la fase 2.
const COLORES: Record<Material, number> = {
  tierra: 0xb08d62,
  muro: 0xd9c9a8,
  madera: 0x5a3a24,
  laca: 0x7a2318,
  teja: 0x56595a,
};

function crearPalacio() {
  const grupo = new THREE.Group();
  const materiales = Object.fromEntries(
    Object.entries(COLORES).map(([nombre, color]) => [
      nombre,
      new THREE.MeshStandardMaterial({ color, roughness: 0.9, flatShading: nombre === 'teja' }),
    ]),
  ) as Record<Material, THREE.MeshStandardMaterial>;
  const cubo = new THREE.BoxGeometry(1, 1, 1);
  const cilindro = new THREE.CylinderGeometry(0.5, 0.5, 1, 20);

  for (const p of piezas) {
    const malla = new THREE.Mesh(p.forma === 'columna' ? cilindro : cubo, materiales[p.material]);
    malla.scale.set(p.x1 - p.x0, p.y1 - p.y0, p.z1 - p.z0);
    malla.position.set((p.x0 + p.x1) / 2, (p.y0 + p.y1) / 2, (p.z0 + p.z1) / 2);
    grupo.add(malla);
  }

  // Tronco de pirámide de base cuadrada de lado 1, que se estira a cada salón.
  const faldones = new THREE.CylinderGeometry(0.3 * Math.SQRT1_2, Math.SQRT1_2, 1, 4);
  faldones.rotateY(Math.PI / 4);
  for (const t of tejados) {
    const malla = new THREE.Mesh(faldones, materiales.teja);
    malla.scale.set(t.x1 - t.x0, t.alto, t.z1 - t.z0);
    malla.position.set((t.x0 + t.x1) / 2, t.y + t.alto / 2, (t.z0 + t.z1) / 2);
    grupo.add(malla);
  }

  grupo.traverse((o) => (o.castShadow = o.receiveShadow = true));
  return grupo;
}

/** Palacio provisional con luz de tarde (sol del suroeste). */
export function crearEscena() {
  const escena = new THREE.Scene();
  escena.background = new THREE.Color(0xd9b38c);

  const sol = new THREE.DirectionalLight(0xffd9a0, 3);
  sol.target.position.set(6, 0, -9);
  sol.position.set(-24, 32, 25);
  sol.castShadow = true;
  sol.shadow.mapSize.set(4096, 4096);
  sol.shadow.normalBias = 0.04;
  const sombra = sol.shadow.camera;
  sombra.left = sombra.bottom = -42;
  sombra.right = sombra.top = 42;
  sombra.near = 1;
  sombra.far = 110;
  // Luz rebotada, sin sombras: da un tono distinto a cada pared bajo techo.
  const rebote = new THREE.DirectionalLight(0xffc890, 0.9);
  rebote.position.set(10, 3, 5);
  const cielo = new THREE.HemisphereLight(0xcfdcf5, 0x8a6a48, 1.2);
  escena.add(sol, sol.target, rebote, cielo);

  const suelo = new THREE.Mesh(
    new THREE.PlaneGeometry(160, 160),
    new THREE.MeshStandardMaterial({ color: 0x9c7a55, roughness: 1 }),
  );
  suelo.rotation.x = -Math.PI / 2;
  suelo.receiveShadow = true;

  escena.add(suelo, crearPalacio());
  return escena;
}
