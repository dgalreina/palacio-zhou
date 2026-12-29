import * as THREE from 'three/webgpu';
import type { Encargo } from './ligero.obrero';

/**
 * Versiones ligeras de las personas, para cuando están lejos. No son otros modelos: son los mismos puntos con menos triángulos,
 * apuntados detrás de los de siempre. Pasar de una a otra es dibujar otro tramo de la lista, sin cargar ni preparar nada.
 */

/**
 * Desde qué distancia se usa cada una, y lo que puede apartarse de la de verdad, en metros: bastante menos de lo que mide un punto
 * de la pantalla. Con más, el forro de la ropa asomaba a motas por los pliegues.
 */
const VERSIONES = [
  { desde: 7, error: 0.0008 },
  { desde: 16, error: 0.0016 },
  { desde: 34, error: 0.0035 },
] as const;
/** La piel, menos todavía: el hueco oscuro de la boca se salía por la cara. */
const PIEL = 0.4;
/** Con menos triángulos no compensa. */
const POCOS = 900;

const tramos = new WeakMap<THREE.BufferGeometry, { start: number; count: number }[]>();

function numeros(a: THREE.BufferAttribute | THREE.InterleavedBufferAttribute) {
  const lista = new Float32Array(a.count * 3);
  for (let i = 0; i < a.count; i++) lista.set([a.getX(i), a.getY(i), a.getZ(i)], i * 3);
  return lista;
}

/** Calcula las versiones de cada uno, pieza a pieza. `soltar`: libera en la gráfica la lista que ya no se usa. */
export async function aligerar(modelos: THREE.Object3D[], soltar: (lista: THREE.BufferAttribute) => void) {
  const piezas = new Map<THREE.BufferGeometry, number>();
  for (const modelo of modelos) modelo.traverse((o) => o instanceof THREE.SkinnedMesh && (o.geometry.index?.count ?? 0) > POCOS * 3 && !tramos.has(o.geometry) && piezas.set(o.geometry, /body$/.test((o.material as THREE.Material).name) ? PIEL : 1));
  const obrero = new Worker(new URL('./ligero.obrero.ts', import.meta.url), { type: 'module' });
  try {
    for (const [g, cuanto] of piezas) {
      const antes = g.index!;
      const encargo: Encargo = { caras: Uint32Array.from(antes.array), puntos: numeros(g.attributes.position!), normales: numeros(g.attributes.normal!), errores: VERSIONES.map((v) => v.error * cuanto) };
      const versiones = await new Promise<Uint32Array[]>((bien, mal) => {
        obrero.onmessage = (e: MessageEvent<Uint32Array[]>) => bien(e.data);
        obrero.onerror = (e) => mal(new Error(`Versión ligera: ${e.message}`));
        obrero.postMessage(encargo, [encargo.caras.buffer, encargo.puntos.buffer, encargo.normales.buffer]);
      });
      // Una pieza muy menuda puede quedarse en nada: entonces vale la versión anterior.
      const listas: ArrayLike<number>[] = [antes.array];
      for (const v of versiones) listas.push(v.length ? v : listas.at(-1)!);
      const todas = new (antes.array.constructor as Uint32ArrayConstructor)(listas.reduce((n, l) => n + l.length, 0));
      let start = 0;
      tramos.set(g, listas.map((l) => {
        todas.set(l, start);
        const tramo = { start, count: l.length };
        start += l.length;
        return tramo;
      }));
      g.setIndex(new THREE.BufferAttribute(todas, 1));
      g.setDrawRange(0, antes.count);
      soltar(antes);
    }
  } finally {
    obrero.terminate();
  }
}

/** Pone la versión que toca a esa distancia. */
export function aDistancia(g: THREE.BufferGeometry, metros: number) {
  const suyos = tramos.get(g);
  if (!suyos) return;
  const { start, count } = suyos[VERSIONES.filter((v) => metros > v.desde).length]!;
  g.setDrawRange(start, count);
}
