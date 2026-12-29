import * as THREE from 'three/webgpu';
import { float, Fn, ivec2, mix, normalWorldGeometry, positionWorld, screenCoordinate, textureLoad, uniform, vec4 } from 'three/tsl';

// La sombra del sol lejos de la protagonista. La de siempre, con todo su detalle, solo cubre donde está ella; esta cubre el
// recinto entero, más basta, y solo se rehace cuando el sol se ha movido un poco: lo que da sombra allí está quieto.

const ANCHO = 4096;
const ALTO = 1024;
/** Lo que se aparta de la pared para no darse sombra a sí misma, y cuánto hondo se perdona, en metros. */
const SEPARA = 0.3;
const PERDONA = 0.5;

const matriz = uniform(new THREE.Matrix4());
const perdona = uniform(0);
/** Hasta que se hace, o si no se puede hacer, lejos no hay sombra. */
const hay = uniform(0);
const mapa = new THREE.RenderTarget(ANCHO, ALTO, { format: THREE.RedFormat, type: THREE.FloatType, minFilter: THREE.NearestFilter, magFilter: THREE.NearestFilter, depthBuffer: false });

/** 1 al sol y 0 a la sombra, con el borde suave entre cuatro puntos. */
// Con la normal lisa, sin el relieve de la textura.
const lejana = Fn(() => {
  const p = matriz.mul(vec4(positionWorld.add(normalWorldGeometry.mul(SEPARA)), 1)).xyz.toVar();
  const hondo = p.z.sub(perdona).toVar();
  const en = p.xy.mul(vec4(ANCHO, ALTO, 0, 0).xy).sub(0.5).toVar();
  const base = en.floor().toVar();
  const f = en.sub(base).toVar();
  const luz = (x: number, y: number) => {
    const sitio = ivec2(base.add(vec4(x, y, 0, 0).xy).clamp(vec4(0, 0, 0, 0).xy, vec4(ANCHO - 1, ALTO - 1, 0, 0).xy));
    return hondo.lessThanEqual((textureLoad(mapa.texture, sitio as never) as unknown as THREE.Node<'vec4'>).r).select(float(1), float(0)) as THREE.Node<'float'>;
  };
  const arriba = mix(luz(0, 0), luz(1, 0), f.x);
  const abajo = mix(luz(0, 1), luz(1, 1), f.x);
  const suma = mix(arriba, abajo, f.y);
  const dentro = p.x.greaterThan(0).and(p.x.lessThan(1)).and(p.y.greaterThan(0)).and(p.y.lessThan(1)).and(hay.greaterThan(0));
  return dentro.select(suma, float(1));
});

interface Entradas {
  filterFn: (datos: object) => THREE.Node<'float'>;
  depthTexture: THREE.DepthTexture;
  shadowCoord: THREE.Node<'vec3'>;
  shadow: THREE.LightShadow;
}

/** Sombra del sol: la de cerca donde alcanza su mapa, y la lejana en el resto. */
export class SombraDelSol extends (THREE.ShadowNode as unknown as new (luz: THREE.Light, sombra: THREE.LightShadow) => THREE.Node & { updateShadow(donde: { renderer: THREE.WebGPURenderer; scene: THREE.Scene; camera: THREE.Camera }): void }) {
  setupShadowFilter(_: unknown, { filterFn, depthTexture, shadowCoord, shadow }: Entradas) {
    const { x, y, z } = shadowCoord;
    const cerca = x.greaterThanEqual(0).and(x.lessThanEqual(1)).and(y.greaterThanEqual(0)).and(y.lessThanEqual(1)).and(z.lessThanEqual(1));
    return Fn(() => cerca.select(filterFn({ depthTexture, shadowCoord, shadow }), lejana()))();
  }
}

let lienzo: THREE.QuadMesh | undefined;
/** Copia el mapa del sol en el nuestro. */
function crearLienzo({ map, mapSize }: THREE.LightShadow) {
  const [a, b] = [mapSize.x / ANCHO, mapSize.y / ALTO];
  const material = new THREE.NodeMaterial();
  material.name = 'sombra-lejana';
  const esquina = ivec2(screenCoordinate.floor().mul(vec4(a, b, 0, 0).xy) as never);
  // De cada casilla, el punto del medio: ni engorda la sombra ni la adelgaza.
  material.fragmentNode = vec4((textureLoad(map!.depthTexture!, esquina.add(ivec2(Math.floor(a / 2), Math.floor(b / 2))) as never) as unknown as THREE.Node<'vec4'>).r, 0, 0, 1);
  material.depthTest = false;
  return new THREE.QuadMesh(material);
}

/**
 * Guarda como sombra lejana la que acaba de hacer el sol, que tiene que haberse encuadrado para verlo todo.
 * El navegador sin WebGPU se queda sin ella: allí lo de lejos va al sol, como antes.
 */
export function guardarLejana(renderer: THREE.WebGPURenderer, sol: THREE.DirectionalLight) {
  const { map, camera, matrix } = sol.shadow;
  if (!map?.depthTexture || !(renderer.backend as unknown as { device?: GPUDevice }).device) return;
  lienzo ??= crearLienzo(sol.shadow);
  const antes = renderer.getRenderTarget();
  renderer.setRenderTarget(mapa);
  lienzo.render(renderer);
  renderer.setRenderTarget(antes);
  // Como lo hace Three.js: la imagen empieza por arriba.
  matriz.value.makeScale(1, -1, 1).setPosition(0, 1, 0).multiply(matrix);
  perdona.value = PERDONA / ((camera as THREE.OrthographicCamera).far - (camera as THREE.OrthographicCamera).near);
  hay.value = 1;
}
