import * as THREE from 'three/webgpu';

/** Quien aún no tiene modelo: un maniquí liso con los colores de Shen (túnica negra, cuello gris y sombrero lacado). */
export function crearManiqui() {
  const maniqui = new THREE.Group();
  const pieza = (forma: THREE.BufferGeometry, color: number, [x, y, z]: readonly [number, number, number], roughness = 0.85) => {
    const malla = new THREE.Mesh(forma, new THREE.MeshStandardMaterial({ color, roughness }));
    malla.position.set(x, y, z);
    maniqui.add(malla);
    return malla;
  };
  const [NEGRO, GRANATE, GRIS, MADERA, PANTALON, CUERO] = [0x1b1a1c, 0x5a1c1c, 0xb9b4a8, 0xb98f6a, 0x2c2a2b, 0x3a2416];
  // La túnica, por su silueta: del bajo, a la rodilla, al cuello.
  const silueta = [[0, 0.47], [0.27, 0.47], [0.255, 0.6], [0.2, 0.9], [0.175, 1.03], [0.205, 1.25], [0.2, 1.38], [0.13, 1.47], [0.06, 1.5], [0, 1.5]];
  pieza(new THREE.LatheGeometry(silueta.map(([r, y]) => new THREE.Vector2(r, y)), 40), NEGRO, [0, 0, 0]).scale.z = 0.72;
  pieza(new THREE.CylinderGeometry(0.268, 0.274, 0.05, 40), GRANATE, [0, 0.495, 0]).scale.z = 0.73;
  pieza(new THREE.CylinderGeometry(0.183, 0.186, 0.05, 40), CUERO, [0, 1.02, 0], 0.5).scale.z = 0.74;
  pieza(new THREE.TorusGeometry(0.075, 0.032, 14, 32), GRIS, [0, 1.485, 0.005]).rotation.x = Math.PI / 2;
  for (const s of [-1, 1]) {
    pieza(new THREE.CylinderGeometry(0.075, 0.062, 0.45, 20), PANTALON, [s * 0.1, 0.27, 0]);
    pieza(new THREE.BoxGeometry(0.095, 0.07, 0.25), NEGRO, [s * 0.1, 0.035, 0.05]);
    const manga = pieza(new THREE.CapsuleGeometry(0.066, 0.42, 8, 20), NEGRO, [s * 0.235, 1.13, 0.02]);
    manga.rotation.z = s * 0.13;
    pieza(new THREE.SphereGeometry(0.043, 20, 14), MADERA, [s * 0.275, 0.84, 0.03], 0.6);
  }
  pieza(new THREE.CylinderGeometry(0.05, 0.055, 0.12, 20), MADERA, [0, 1.52, 0], 0.6);
  pieza(new THREE.SphereGeometry(0.1, 32, 24), MADERA, [0, 1.65, 0.01], 0.6).scale.set(0.8, 1.18, 0.95);
  pieza(new THREE.BoxGeometry(0.085, 0.09, 0.15), NEGRO, [0, 1.79, -0.015], 0.3).rotation.x = -0.2;
  return maniqui;
}
