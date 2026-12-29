import * as THREE from 'three/webgpu';
import { DRACOLoader } from 'three/addons/loaders/DRACOLoader.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { archivo, type Archivo } from './carga';
import { medir } from './registro';

/** Uno para todos: cada descompresor abre sus propios hilos y gasta memoria. */
const draco = new DRACOLoader().setDecoderPath(`${import.meta.env.BASE_URL}draco/`).preload();
const cargador = new GLTFLoader().setDRACOLoader(draco);

let grafica: THREE.WebGPURenderer;
/** Quién se queda con las texturas. Hay que decirlo antes de cargar nada. */
export const cargarCon = (renderer: THREE.WebGPURenderer) => void (grafica = renderer);

let turno: Promise<unknown> = Promise.resolve();
/** Descomprime el modelo. Se descargan a la vez pero se abren de uno en uno: así la memoria no se llena de golpe. */
export function cargarModelo(nombre: Archivo) {
  const este = turno.then(async () => {
    const datos = await archivo(nombre);
    return medir(`Abrir ${nombre}`, async () => {
      const modelo = await cargador.parseAsync(await datos.arrayBuffer(), '');
      entregarTexturas(modelo.scene);
      return modelo;
    });
  });
  turno = este.catch(() => {});
  return este;
}

/**
 * Pasa las texturas a la tarjeta gráfica y suelta las copias descomprimidas: son unos 300 MB, y
 * un móvil que se queda sin memoria para la gráfica. Desde aquí ya no se pueden volver a subir.
 */
function entregarTexturas(modelo: THREE.Object3D) {
  const texturas = new Set<THREE.Texture>();
  modelo.traverse((o) => {
    if (!(o instanceof THREE.Mesh)) return;
    for (const valor of Object.values(o.material)) if (valor instanceof THREE.Texture) texturas.add(valor);
  });
  for (const t of texturas) grafica.initTexture(t);
  for (const { source } of texturas) {
    if (!(source.data instanceof ImageBitmap)) continue;
    const { width, height } = source.data;
    source.data.close();
    source.data = { width, height };
  }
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
