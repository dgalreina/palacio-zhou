/** Lo que pesa cada archivo de public/modelos, en bytes. Lo pone vite.config.ts. */
declare const __PESOS__: Record<string, number>;
declare const __VERSION__: string;

declare module 'three/addons/libs/meshopt_simplifier.module.js' {
  export const MeshoptSimplifier: {
    ready: Promise<void>;
    simplifyWithAttributes(caras: Uint32Array, puntos: Float32Array, paso: number, datos: Float32Array, pasoDatos: number, pesos: number[], fijos: Uint8Array | null, cuantos: number, error: number, avisos?: string[]): [Uint32Array, number];
  };
}
