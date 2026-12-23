import * as THREE from 'three/webgpu';
import { CamaraOrbital } from './camara';
import { MOVIL } from './equipo';
import { iniciarEntrada } from './entrada';
import { claridadEn, crearEscena } from './escena';
import { Jugadora } from './jugadora';
import { Personaje } from './personaje';
import { INICIO, personajes, piezas } from './plano';

const renderer = new THREE.WebGPURenderer({ antialias: true });
let resolucion = Math.min(window.devicePixelRatio, MOVIL ? 1.5 : 2);
renderer.setPixelRatio(resolucion);
renderer.shadowMap.enabled = true;
renderer.toneMapping = THREE.ACESFilmicToneMapping;

/** Exposición al sol y bajo techo: se adapta al entrar, como el ojo. */
const EXPOSICION = { patio: 0.74, salon: 2 };
document.body.appendChild(renderer.domElement);
iniciarEntrada(renderer.domElement);

const carga = document.getElementById('carga')!;
const barra = document.getElementById('barra') as HTMLProgressElement;
THREE.DefaultLoadingManager.onProgress = (_, hechos, total) => {
  // El total crece según se descubren archivos; la barra nunca va hacia atrás.
  barra.value = Math.max(barra.value, (0.9 * hechos) / total);
};

const { escena, cielo } = await crearEscena();
const gente = personajes.map((puesto) => new Personaje(puesto, cielo));
for (const { grupo, luz } of gente) escena.add(grupo, luz, luz.target);
const bloques = [...piezas, ...gente.map((p) => p.bloque)];
const jugadora = new Jugadora(bloques, cielo);
jugadora.grupo.position.copy(INICIO);
jugadora.grupo.rotation.y = Math.PI;
escena.add(jugadora.grupo);
const camara = new CamaraOrbital(bloques);

function ajustarTamano() {
  renderer.setSize(window.innerWidth, window.innerHeight);
  camara.ajustarTamano(window.innerWidth, window.innerHeight);
}
window.addEventListener('resize', ajustarTamano);
ajustarTamano();

// Solo en desarrollo: permite comprobar el juego desde la consola y las pruebas.
if (import.meta.env.DEV) Object.assign(window, { juego: { jugadora, camara, renderer, piezas: bloques, gente } });

/** Si el equipo no da para 40 imágenes por segundo, se baja la resolución poco a poco. */
const RESOLUCION_MINIMA = MOVIL ? 0.6 : 0.7;
let imagenes = 0;
let tiempo = -1; // El primer segundo no cuenta.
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

/** Dibuja una vez todo el palacio, también lo que no se ve, para que nada aparezca tarde ni dé tirones. */
async function prepararTodo() {
  await Promise.all([renderer.init(), jugadora.lista, ...gente.map((p) => p.lista)]);
  const ocultables: THREE.Object3D[] = [];
  escena.traverse((o) => {
    if (o.frustumCulled) ocultables.push(o);
    o.frustumCulled = false;
  });
  camara.actualizar(jugadora.grupo.position, 0);
  await renderer.compileAsync(escena, camara.camara);
  renderer.render(escena, camara.camara);
  for (const o of ocultables) o.frustumCulled = true;
}
await prepararTodo().catch((error) => console.error('No se pudo preparar todo por adelantado', error));
carga.remove();

const vista = new THREE.Frustum();
const proyeccion = new THREE.Matrix4();
const reloj = new THREE.Timer();
renderer.setAnimationLoop(() => {
  reloj.update();
  // Tope para que una pausa larga (pestaña oculta) no provoque un salto.
  const dt = Math.min(reloj.getDelta(), 0.1);
  cuidarFluidez(reloj.getDelta());
  jugadora.actualizar(camara.giro, dt);
  camara.actualizar(jugadora.grupo.position, dt);
  camara.camara.updateMatrixWorld();
  proyeccion.multiplyMatrices(camara.camara.projectionMatrix, camara.camara.matrixWorldInverse);
  vista.setFromProjectionMatrix(proyeccion, camara.camara.coordinateSystem);
  for (const p of gente) {
    p.mirarDesde(camara.camara, vista);
    p.actualizar(jugadora.grupo.position, claridadEn(p.grupo.position), dt);
  }
  jugadora.iluminar(claridadEn(jugadora.grupo.position), dt);
  // Se mide donde está la cámara, que es lo que se ve.
  const sombra = THREE.MathUtils.clamp((1 - claridadEn(camara.camara.position)) / 0.55, 0, 1);
  const pedida = THREE.MathUtils.lerp(EXPOSICION.patio, EXPOSICION.salon, sombra);
  renderer.toneMappingExposure = THREE.MathUtils.damp(renderer.toneMappingExposure, pedida, 2.5, dt);
  jugadora.mostrar(camara.cercania > 0.9);
  renderer.render(escena, camara.camara);
});
