import * as THREE from 'three/webgpu';
import { DRACOLoader } from 'three/addons/loaders/DRACOLoader.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { archivo, type Archivo } from './carga';

/** Uno para todos: cada descompresor abre sus propios hilos y gasta memoria. */
const draco = new DRACOLoader().setDecoderPath(`${import.meta.env.BASE_URL}draco/`).preload();
const cargador = new GLTFLoader().setDRACOLoader(draco);

export async function cargarModelo(nombre: Archivo) {
  return cargador.parseAsync(await (await archivo(nombre)).arrayBuffer(), '');
}

export async function cargarTextura(nombre: Archivo) {
  const url = URL.createObjectURL(await archivo(nombre));
  try {
    return await new THREE.TextureLoader().loadAsync(url);
  } finally {
    URL.revokeObjectURL(url);
  }
}

/** Cuando ya está todo descomprimido, los hilos sobran. */
export const soltarDescompresor = () => draco.dispose();
