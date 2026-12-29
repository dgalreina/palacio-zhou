import * as THREE from 'three/webgpu';
import { cross, dFdx, dFdy, dot, faceDirection, mix, normalViewGeometry, positionGeometry, positionView, step, texture, uniform, uv, vec2, vec3, vec4 } from 'three/tsl';

/**
 * Las arrugas finas de la túnica de Dan y la sombra de sus pliegues (las hace blender/arrugas.py). Las mangas llevan tres
 * juegos, uno por caída, y pasan de uno a otro a la vez que la tela: con lo mismo que la mueven src/manos.ts y src/mangas.ts.
 */
const FRANJAS = 4;
/** Lo inclinado que está cada punto se guarda de -2 a 2. */
const PENDIENTE = 2;
/** Cuánto se marcan, y cuánto oscurece el fondo de un pliegue. */
const FUERZA = 1.35;
const HONDO = 1;

/** Lo que pesa ahora una caída, sacado de la propia malla: codo izquierdo, codo derecho y apoyado, en ese orden. */
const caida = (cual: number) => uniform(0).onObjectUpdate(({ object }) => (object as THREE.Mesh).morphTargetInfluences?.[cual] ?? 0);

export function arrugar(tela: THREE.MeshStandardNodeMaterial, tejida: THREE.Node<'vec3'>, dibujo: THREE.Texture) {
  const sitio = vec2(uv(1).x, uv(1).y.oneMinus());
  const enManga = step(1 / FRANJAS, sitio.y);
  const juego = (n: number) => texture(dibujo, vec2(sitio.x, sitio.y.add(enManga.mul(n / FRANJAS)))).xyz;
  const [izquierda, derecha, apoyado] = [caida(0), caida(1), caida(2)];
  const codo = mix(derecha, izquierda, step(0, positionGeometry.x));
  const mezcla = mix(mix(juego(0), juego(1), codo), juego(2), apoyado).toVar();
  const inclina = mezcla.xy.sub(0.5).mul(2 * PENDIENTE * FUERZA);

  // Hacia dónde crece la imagen sobre la tela, visto desde la cámara: lo mismo que usó blender/arrugas.py.
  const n = normalViewGeometry.normalize();
  const [px, py] = [dFdx(positionView), dFdy(positionView)];
  const [a, b] = [cross(py, n), cross(n, px)];
  const largo = a.mul(dFdx(sitio.x)).add(b.mul(dFdy(sitio.x))).mul(dot(px, a).sign());
  const u = largo.sub(n.mul(dot(largo, n))).add(vec3(1e-9, 0, 0)).normalize();
  const normal = tejida.add(u.mul(inclina.x).add(cross(n, u).mul(inclina.y)).mul(faceDirection)).normalize();
  tela.normalNode = normal;
  tela.colorNode = texture(tela.map!).mul(vec4(vec3(mix(1, mezcla.z, HONDO)), 1));
  return normal;
}
