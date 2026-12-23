import * as THREE from 'three/webgpu';
import { crearAcabado } from './acabado';
import { CamaraOrbital } from './camara';
import { iniciarEntrada } from './entrada';
import { CAPA_SOL, claridadEn, crearEscena, SOL_DESDE_DENTRO, SOL_FUERZA } from './escena';
import { Jugadora } from './jugadora';
import { lustrar } from './lustre';
import { Luces } from './luz';
import { Personaje } from './personaje';
import { Rayos } from './rayos';
import { INICIO, personajes, piezas } from './plano';

const renderer = new THREE.WebGPURenderer({ antialias: true, powerPreference: 'high-performance' });
let resolucion = Math.min(window.devicePixelRatio, 2);
renderer.setPixelRatio(resolucion);
renderer.shadowMap.enabled = true;
renderer.toneMapping = THREE.ACESFilmicToneMapping;

/** Exposición al sol y bajo techo: se adapta al entrar, como el ojo. */
const EXPOSICION = { patio: 0.74, salon: 1.7 };
document.body.appendChild(renderer.domElement);
iniciarEntrada(renderer.domElement);

const carga = document.getElementById('carga')!;
const barra = document.getElementById('barra') as HTMLProgressElement;
THREE.DefaultLoadingManager.onProgress = (_, hechos, total) => {
  // El total crece según se descubren archivos; la barra nunca va hacia atrás.
  barra.value = Math.max(barra.value, (0.9 * hechos) / total);
};

const escena = await crearEscena();
const sol = escena.getObjectByName('sol') as THREE.DirectionalLight;
const luces = new Luces(escena);
const gente = personajes.map((puesto) => new Personaje(puesto, luces));
for (const { grupo } of gente) escena.add(grupo);
const bloques = [...piezas, ...gente.map((p) => p.bloque)];
const jugadora = new Jugadora(bloques, luces);
jugadora.grupo.position.copy(INICIO);
jugadora.grupo.rotation.y = Math.PI;
escena.add(jugadora.grupo);
const camara = new CamaraOrbital(bloques);
const rayos = new Rayos(escena);
const acabado = crearAcabado(renderer, escena, camara.camara, rayos);

function ajustarTamano() {
  renderer.setSize(window.innerWidth, window.innerHeight);
  camara.ajustarTamano(window.innerWidth, window.innerHeight);
}
window.addEventListener('resize', ajustarTamano);
ajustarTamano();

// Solo en desarrollo: permite comprobar el juego desde la consola y las pruebas.
if (import.meta.env.DEV) Object.assign(window, { juego: { jugadora, camara, renderer, piezas: bloques, gente } });

/** Si el equipo no da para 40 imágenes por segundo, se baja la resolución poco a poco. */
const RESOLUCION_MINIMA = 0.7;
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
  const personas = [jugadora.grupo, ...gente.map((p) => p.grupo)];
  for (const p of personas) p.visible = false;
  luces.fotografiar(renderer);
  lustrar(escena, luces.fotos);
  for (const p of personas) p.visible = true;
  escena.traverse((o) => o.layers.enable(CAPA_SOL));
  for (const p of gente) p.grupo.traverse((o) => o.layers.disable(CAPA_SOL));
  const ocultables: THREE.Object3D[] = [];
  escena.traverse((o) => {
    if (o.frustumCulled) ocultables.push(o);
    o.frustumCulled = false;
  });
  camara.actualizar(jugadora.grupo.position, 0);
  acabado.render();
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
    p.actualizar(jugadora.grupo.position, dt);
  }
  jugadora.iluminar(claridadEn(jugadora.grupo.position), dt);
  // Se mide donde está la cámara, que es lo que se ve.
  const sombra = THREE.MathUtils.clamp((1 - claridadEn(camara.camara.position)) / 0.55, 0, 1);
  const pedida = THREE.MathUtils.lerp(EXPOSICION.patio, EXPOSICION.salon, sombra);
  renderer.toneMappingExposure = THREE.MathUtils.damp(renderer.toneMappingExposure, pedida, 2.5, dt);
  sol.intensity = THREE.MathUtils.damp(sol.intensity, THREE.MathUtils.lerp(SOL_FUERZA, SOL_DESDE_DENTRO, sombra), 2.5, dt);
  jugadora.mostrar(camara.cercania > 0.9);
  luces.actualizar(jugadora.grupo.position, claridadEn(jugadora.grupo.position), dt);
  rayos.actualizar(camara.camara.position);
  acabado.render();
});
