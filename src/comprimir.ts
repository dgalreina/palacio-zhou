/**
 * Comprime las texturas en la propia gráfica al cargarlas (spark.js): se ven igual y ocupan la cuarta parte. Sin esto eran 1.000 MB,
 * y el iPhone cerraba la página. Guardarlas ya comprimidas en el archivo multiplicaría la descarga.
 * Su licencia pide una línea visible en el juego: está en los ajustes.
 */
import { Spark } from '@ludicon/spark.js';
import * as THREE from 'three/webgpu';

/** Para qué es: el color va en sRGB; el relieve y el brillo, tal cual. */
export type Uso = 'color' | 'color-transparente' | 'datos';

let taller: Promise<Spark> | undefined;
/** Solo en desarrollo: `?sincomprimir`, para comparar. */
const apagado = import.meta.env.DEV && new URLSearchParams(location.search).has('sincomprimir');

/** La prepara, si esta gráfica sabe leer texturas comprimidas. */
export function prepararCompresor(renderer: THREE.WebGPURenderer) {
  const { device } = renderer.backend as unknown as { device?: GPUDevice };
  if (!device || apagado) return;
  if (!device.features.has('texture-compression-astc') && !device.features.has('texture-compression-bc')) return;
  taller = Spark.create(device); // Sin `cacheTempResources`: reutiliza una textura que no sirve, y la siguiente sale mal.
  taller.catch(() => (taller = undefined)); // Sin él se carga como siempre.
}

/** Todas estas texturas comparten la misma imagen. Devuelve si lo ha conseguido. */
export async function comprimir(texturas: THREE.Texture[], uso: Uso): Promise<boolean> {
  const [{ image, flipY }] = texturas;
  const { width, height } = image as { width: number; height: number };
  if (!taller || width % 4 || height % 4) return false;
  try {
    const hecha = await (await taller).encodeTexture(image as ImageBitmap, {
      format: uso === 'color-transparente' ? 'rgba' : 'rgb',
      srgb: uso !== 'datos',
      mips: true,
      mipmapFilter: 'box', // El mismo que Three.js: el otro afila, y se vería distinto.
      flipY,
    });
    hecha.label = `${texturas[0].name} comprimida`;
    // Three.js la toma como suya, sin subir nada: es lo que hace con una `ExternalTexture`.
    for (const t of texturas) Object.assign(t, { isExternalTexture: true, sourceTexture: hecha });
    return true;
  } catch (error) {
    console.warn('Sin comprimir:', texturas[0].name, error);
    return false;
  }
}

/** Ya no queda nada por comprimir: suelta lo que usaba. */
export async function cerrarCompresor() {
  (await taller?.catch(() => undefined))?.dispose();
  taller = undefined;
}
