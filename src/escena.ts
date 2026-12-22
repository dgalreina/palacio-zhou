import * as THREE from 'three/webgpu';

/** Patio vacío provisional, con luz de tarde. */
export function crearEscena() {
  const escena = new THREE.Scene();
  escena.background = new THREE.Color(0xd9b38c);

  const sol = new THREE.DirectionalLight(0xffd9a0, 3);
  sol.position.set(20, 16, 10);
  sol.castShadow = true;
  sol.shadow.mapSize.set(2048, 2048);
  sol.shadow.normalBias = 0.03;
  const sombra = sol.shadow.camera;
  sombra.left = sombra.bottom = -30;
  sombra.right = sombra.top = 30;
  sombra.far = 80;
  escena.add(sol, new THREE.HemisphereLight(0xbfd4ff, 0x6b4f35, 1));

  const suelo = new THREE.Mesh(
    new THREE.PlaneGeometry(40, 40),
    new THREE.MeshStandardMaterial({ color: 0x9c7a55 }),
  );
  suelo.rotation.x = -Math.PI / 2;
  suelo.receiveShadow = true;

  // Cuadrícula provisional de 1 m: sin ella no se aprecia el movimiento.
  const cuadricula = new THREE.GridHelper(40, 40, 0x2e2014, 0x4a3420);
  cuadricula.position.y = 0.005;

  escena.add(suelo, cuadricula);
  return escena;
}
