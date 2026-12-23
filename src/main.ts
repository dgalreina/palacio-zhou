import * as THREE from 'three/webgpu';
import { CamaraOrbital } from './camara';
import { iniciarEntrada } from './entrada';
import { claridadEn, crearEscena } from './escena';
import { Jugadora } from './jugadora';
import { INICIO, piezas } from './plano';

const renderer = new THREE.WebGPURenderer({ antialias: true });
let resolucion = Math.min(window.devicePixelRatio, 2);
renderer.setPixelRatio(resolucion);
renderer.shadowMap.enabled = true;
renderer.toneMapping = THREE.ACESFilmicToneMapping;

/** Exposición al sol y bajo techo: se adapta al entrar, como el ojo. */
const EXPOSICION = { patio: 0.74, salon: 2 };
document.body.appendChild(renderer.domElement);
iniciarEntrada(renderer.domElement);

const { escena, cielo } = await crearEscena();
const jugadora = new Jugadora(piezas, cielo);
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

/** Si el equipo no da para 40 imágenes por segundo, se baja la resolución poco a poco. */
const RESOLUCION_MINIMA = 0.7;
let imagenes = 0;
let tiempo = -3; // Los primeros segundos no cuentan: aún se están preparando los materiales.
function cuidarFluidez(dt: number) {
  if (dt > 0.25) return; // Pestaña oculta o un tirón suelto.
  tiempo += dt;
  if (tiempo <= 0) return;
  imagenes++;
  if (tiempo < 1.5) return;
  if (imagenes / tiempo < 40 && resolucion > RESOLUCION_MINIMA) {
    resolucion = Math.max(RESOLUCION_MINIMA, resolucion * 0.85);
    renderer.setPixelRatio(resolucion);
  }
  imagenes = tiempo = 0;
}

document.getElementById('carga')?.remove();
const reloj = new THREE.Timer();
renderer.setAnimationLoop(() => {
  reloj.update();
  // Tope para que una pausa larga (pestaña oculta) no provoque un salto.
  const dt = Math.min(reloj.getDelta(), 0.1);
  cuidarFluidez(reloj.getDelta());
  jugadora.actualizar(camara.giro, dt);
  camara.actualizar(jugadora.grupo.position, dt);
  jugadora.iluminar(claridadEn(jugadora.grupo.position), dt);
  // Se mide donde está la cámara, que es lo que se ve.
  const sombra = THREE.MathUtils.clamp((1 - claridadEn(camara.camara.position)) / 0.55, 0, 1);
  const pedida = THREE.MathUtils.lerp(EXPOSICION.patio, EXPOSICION.salon, sombra);
  renderer.toneMappingExposure = THREE.MathUtils.damp(renderer.toneMappingExposure, pedida, 2.5, dt);
  jugadora.mostrar(camara.cercania > 0.9);
  renderer.render(escena, camara.camara);
});
