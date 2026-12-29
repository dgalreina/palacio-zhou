import * as THREE from 'three/webgpu';
import { DRACOLoader } from 'three/addons/loaders/DRACOLoader.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { archivo, type Archivo } from './carga';
import { cerrarCompresor, comprimir, prepararCompresor, type Uso } from './comprimir';
import { medir } from './registro';

/** Uno para todos: cada descompresor abre sus propios hilos y gasta memoria. */
const draco = new DRACOLoader().setDecoderPath(`${import.meta.env.BASE_URL}draco/`).preload();
const cargador = new GLTFLoader().setDRACOLoader(draco);

let grafica: THREE.WebGPURenderer;
/** Quién se queda con las texturas. Hay que decirlo antes de cargar nada. */
export function cargarCon(renderer: THREE.WebGPURenderer) {
  grafica = renderer;
  prepararCompresor(renderer);
}

let turno: Promise<unknown> = Promise.resolve();
/** Descomprime el modelo. Se descargan a la vez pero se abren de uno en uno: así la memoria no se llena de golpe. */
export function cargarModelo(nombre: Archivo) {
  const este = turno.then(async () => {
    const datos = await archivo(nombre);
    return medir(`Abrir ${nombre}`, async () => {
      const modelo = await cargador.parseAsync(await datos.arrayBuffer(), '');
      await entregarTexturas(modelo.scene);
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
async function entregarTexturas(modelo: THREE.Object3D) {
  const texturas = new Set<THREE.Texture>();
  /** Una misma imagen puede estar en varias texturas. */
  const imagenes = new Map<THREE.Texture['source'], { uso: Uso; texturas: Set<THREE.Texture> }>();
  modelo.traverse((o) => {
    if (!(o instanceof THREE.Mesh)) return;
    for (const [papel, valor] of Object.entries(o.material)) {
      if (!(valor instanceof THREE.Texture)) continue;
      texturas.add(valor);
      const uso = papel !== 'map' ? 'datos' : (o.material as THREE.Material).transparent ? 'color-transparente' : 'color';
      const imagen = imagenes.get(valor.source) ?? { uso, texturas: new Set() };
      if (uso === 'color-transparente') imagen.uso = uso;
      imagen.texturas.add(valor);
      imagenes.set(valor.source, imagen);
    }
  });
  // De una en una: mientras se comprime, la grande también ocupa.
  for (const { uso, texturas } of imagenes.values()) await comprimir([...texturas], uso);
  for (const t of texturas) grafica.initTexture(t);
  for (const { source } of texturas) {
    if (!(source.data instanceof ImageBitmap)) continue;
    const { width, height } = source.data;
    source.data.close();
    source.data = { width, height };
  }
}

/** Con `uso`, se comprime. */
export async function cargarTextura(nombre: Archivo, uso?: Uso) {
  const url = URL.createObjectURL(await archivo(nombre));
  try {
    const textura = await new THREE.TextureLoader().loadAsync(url);
    textura.name = nombre;
    if (uso) await comprimir([textura], uso);
    return textura;
  } finally {
    URL.revokeObjectURL(url);
  }
}

/** Un mapa de luz de blender/palacio.py. Hay uno por palacio y hora: si no se pueden comprimir, se reducen a la mitad para que quepan. */
export async function cargarMapaDeLuz(nombre: Archivo) {
  let imagen = await createImageBitmap(await archivo(nombre), { colorSpaceConversion: 'none' });
  const textura = new THREE.Texture<unknown>(imagen);
  Object.assign(textura, { name: nombre, flipY: false, colorSpace: THREE.SRGBColorSpace, channel: 1 });
  if (!(await comprimir([textura], 'color'))) {
    const mitad = await createImageBitmap(imagen, { resizeWidth: imagen.width / 2, resizeHeight: imagen.height / 2, resizeQuality: 'high' });
    imagen.close();
    textura.image = imagen = mitad;
    textura.needsUpdate = true;
    return textura;
  }
  const { width, height } = imagen;
  imagen.close();
  textura.image = { width, height };
  return textura;
}

/** Cuando ya está todo descomprimido, los hilos sobran. */
export function soltarDescompresor() {
  draco.dispose();
  void cerrarCompresor();
}
