import * as THREE from 'three/webgpu';

// Base de partida: patio vacío y un maniquí que se mueve con WASD o flechas.
const renderer = new THREE.WebGPURenderer({ antialias: true });
renderer.setSize(window.innerWidth, window.innerHeight);
document.body.appendChild(renderer.domElement);

const scene = new THREE.Scene();
scene.background = new THREE.Color(0xd9b38c);
const camera = new THREE.PerspectiveCamera(50, window.innerWidth / window.innerHeight, 0.1, 500);

const sun = new THREE.DirectionalLight(0xffd9a0, 3);
sun.position.set(10, 8, 5);
scene.add(sun, new THREE.HemisphereLight(0xbfd4ff, 0x6b4f35, 1));

const floor = new THREE.Mesh(
  new THREE.PlaneGeometry(40, 40),
  new THREE.MeshStandardMaterial({ color: 0x9c7a55 }),
);
floor.rotation.x = -Math.PI / 2;
scene.add(floor);

const player = new THREE.Mesh(
  new THREE.CapsuleGeometry(0.35, 1),
  new THREE.MeshStandardMaterial({ color: 0x8b1e1e }),
);
player.position.y = 0.85;
scene.add(player);

const keys = new Set<string>();
window.addEventListener('keydown', (e) => keys.add(e.code));
window.addEventListener('keyup', (e) => keys.delete(e.code));
window.addEventListener('blur', () => keys.clear());
window.addEventListener('resize', () => {
  camera.aspect = window.innerWidth / window.innerHeight;
  camera.updateProjectionMatrix();
  renderer.setSize(window.innerWidth, window.innerHeight);
});

const pressed = (...codes: string[]) => (codes.some((c) => keys.has(c)) ? 1 : 0);
const timer = new THREE.Timer();
const move = new THREE.Vector3();

renderer.setAnimationLoop(() => {
  timer.update();
  move.set(
    pressed('KeyD', 'ArrowRight') - pressed('KeyA', 'ArrowLeft'),
    0,
    pressed('KeyS', 'ArrowDown') - pressed('KeyW', 'ArrowUp'),
  );
  player.position.addScaledVector(move.normalize(), 3 * timer.getDelta());
  camera.position.set(player.position.x, 3.5, player.position.z + 6);
  camera.lookAt(player.position);
  renderer.render(scene, camera);
});
