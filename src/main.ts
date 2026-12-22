import * as THREE from 'three/webgpu';
import { CamaraOrbital } from './camara';
import { iniciarEntrada } from './entrada';
import { crearEscena } from './escena';
import { Jugadora } from './jugadora';
import { INICIO, piezas } from './plano';

const renderer = new THREE.WebGPURenderer({ antialias: true });
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
renderer.shadowMap.enabled = true;
document.body.appendChild(renderer.domElement);
iniciarEntrada(renderer.domElement);

const escena = crearEscena();
const jugadora = new Jugadora(piezas);
jugadora.grupo.position.copy(INICIO);
jugadora.grupo.rotation.y = Math.PI;
escena.add(jugadora.grupo);
const camara = new CamaraOrbital(piezas);

function ajustarTamano() {
  renderer.setSize(window.innerWidth, window.innerHeight);
  camara.ajustarTamano(window.innerWidth, window.innerHeight);
}
window.addEventListener('resize', ajustarTamano);
ajustarTamano();

// Solo en desarrollo: permite comprobar el juego desde la consola y las pruebas.
if (import.meta.env.DEV) Object.assign(window, { juego: { jugadora, camara, renderer, piezas } });

const reloj = new THREE.Timer();
renderer.setAnimationLoop(() => {
  reloj.update();
  // Tope para que una pausa larga (pestaña oculta) no provoque un salto.
  const dt = Math.min(reloj.getDelta(), 0.1);
  jugadora.actualizar(camara.giro, dt);
  camara.actualizar(jugadora.grupo.position, dt);
  jugadora.mostrar(camara.cercania > 0.9);
  renderer.render(escena, camara.camara);
});
