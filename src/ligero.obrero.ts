import { MeshoptSimplifier } from 'three/addons/libs/meshopt_simplifier.module.js';

/** Quita triángulos en un hilo aparte: con cientos de miles, en el del juego daría tirones. */
export interface Encargo {
  caras: Uint32Array;
  puntos: Float32Array;
  normales: Float32Array;
  /** Lo que se puede apartar la superficie en cada versión, en metros. */
  errores: readonly number[];
}

/** Lo que pesa la dirección de la superficie frente a su sitio: sin ella, los pliegues suaves salían a facetas. */
const NORMAL = 0.004;

self.onmessage = async ({ data }: MessageEvent<Encargo>) => {
  await MeshoptSimplifier.ready;
  const { caras, puntos, normales, errores } = data;
  const versiones = errores.map((error) => MeshoptSimplifier.simplifyWithAttributes(caras, puntos, 3, normales, 3, [NORMAL, NORMAL, NORMAL], null, 0, error, ['ErrorAbsolute'])[0].slice());
  self.postMessage(versiones, { transfer: versiones.map((v) => v.buffer) });
};
