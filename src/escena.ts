import * as THREE from 'three/webgpu';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { DRACOLoader } from 'three/addons/loaders/DRACOLoader.js';
import { piezas, tejados, type Material, type Tejado } from './plano';

// Estos valores deben coincidir con los de blender/palacio.py.
export const SOL_DIRECCION = new THREE.Vector3(-18, 12, 33).normalize();
/** El sol y cómo se ve desde dentro: el ojo, hecho a la penumbra, no lo aguantaría entero. */
export const SOL_FUERZA = 4.6;
export const SOL_DESDE_DENTRO = 2.9;
const CIELO_FUERZA = 1.5;
const MAPA_ESCALA = 1.6;

/** Capa de lo que puede dar sombra al sol. Quien vive bajo techo no está en ella. */
export const CAPA_SOL = 1;

const RUTA = `${import.meta.env.BASE_URL}modelos/`;

/** Cuánta luz del cielo llega a lo que no está en el mapa de luz. */
const CIELO_POR_MALLA: Record<string, number> = { exterior: 0.8, alero: 0.42 };

/** Palacio con luz de tarde: sol en tiempo real y rebotes ya calculados. */
export async function crearEscena(): Promise<THREE.Scene> {
  const escena = new THREE.Scene();
  const texturas = new THREE.TextureLoader();
  const draco = new DRACOLoader().setDecoderPath(`${import.meta.env.BASE_URL}draco/`);
  const cargador = new GLTFLoader().setDRACOLoader(draco);
  const [cielo, luz, palacio] = await Promise.all([
    texturas.loadAsync(`${RUTA}cielo.webp`),
    texturas.loadAsync(`${RUTA}palacio-luz.webp`),
    cargador.loadAsync(`${RUTA}palacio.glb`).catch((error) => {
      console.error('No se pudo cargar el palacio', error);
      return null;
    }),
  ]);

  draco.dispose();

  cielo.mapping = THREE.EquirectangularReflectionMapping;
  cielo.colorSpace = THREE.SRGBColorSpace;
  escena.background = cielo;
  escena.backgroundIntensity = CIELO_FUERZA;
  escena.fog = new THREE.Fog(0xd9b48c, 45, 260);
  escena.add(...crearSol());

  luz.flipY = false;
  luz.colorSpace = THREE.SRGBColorSpace;
  luz.channel = 1;
  if (palacio) {
    vestirPalacio(palacio.scene, luz, cielo);
    escena.add(palacio.scene, crearLejania(palacio.scene, cielo));
  } else {
    escena.add(crearPalacioDeCajas(), new THREE.HemisphereLight(0xcfdcf5, 0x8a6a48, 2));
  }
  return escena;
}

function crearSol() {
  const sol = new THREE.DirectionalLight(new THREE.Color().setRGB(1, 0.74, 0.46), SOL_FUERZA);
  sol.target.position.set(6, 0, -9);
  sol.position.copy(sol.target.position).addScaledVector(SOL_DIRECCION, 55);
  sol.name = 'sol';
  sol.castShadow = true;
  sol.shadow.mapSize.setScalar(4096);
  sol.shadow.normalBias = 0.05;
  sol.shadow.bias = -0.0004;
  sol.shadow.radius = 2;
  const sombra = sol.shadow.camera;
  sombra.layers.set(CAPA_SOL);
  sombra.left = sombra.bottom = -42;
  sombra.right = sombra.top = 42;
  sombra.near = 1;
  sombra.far = 110;
  return [sol, sol.target];
}

function vestirPalacio(palacio: THREE.Object3D, luz: THREE.Texture, cielo: THREE.Texture) {
  // Un mismo material puede estar al sol y bajo techo: cada grupo usa su copia.
  const copias = new Map<string, THREE.MeshStandardMaterial>();
  palacio.traverse((objeto) => {
    if (!(objeto instanceof THREE.Mesh)) return;
    objeto.receiveShadow = true;
    const grupo = objeto.parent?.name && objeto.parent !== palacio ? objeto.parent.name : objeto.name;
    const claridad = CIELO_POR_MALLA[grupo];
    const original = objeto.material as THREE.MeshStandardMaterial;
    const clave = `${grupo}/${original.name}`;
    let material = copias.get(clave);
    if (!material) {
      material = original.clone();
      if (material.map) material.map.anisotropy = 8;
      if (claridad === undefined) {
        material.lightMap = luz;
        // Blender guarda luz reflejada (E/π) y Three.js espera la recibida (E).
        material.lightMapIntensity = MAPA_ESCALA * Math.PI;
      } else {
        material.envMap = cielo;
        material.envMapIntensity = CIELO_FUERZA * claridad;
      }
      copias.set(clave, material);
    }
    objeto.material = material;
    // Las tejas no dan sombra: ya la da el techo que tienen debajo.
    objeto.castShadow = grupo !== 'patio' && original.name !== 'teja';
  });
}

/** Tierra fuera del recinto, hasta fundirse con las colinas del cielo. */
function crearLejania(palacio: THREE.Object3D, cielo: THREE.Texture) {
  let mapa: THREE.Texture | null = null;
  palacio.traverse((o) => {
    if (o instanceof THREE.Mesh && o.material.name === 'tierra') mapa = o.material.map.clone();
  });
  if (mapa) (mapa as THREE.Texture).repeat.set(230, 230);
  const suelo = new THREE.Mesh(
    new THREE.PlaneGeometry(600, 600),
    new THREE.MeshStandardMaterial({
      map: mapa,
      color: 0xc8c0a0,
      roughness: 1,
      envMap: cielo,
      envMapIntensity: CIELO_FUERZA,
    }),
  );
  suelo.rotation.x = -Math.PI / 2;
  suelo.position.y = -0.05;
  suelo.receiveShadow = true;
  return suelo;
}

// --- Palacio de cajas: solo si no se puede cargar el modelo ------------------

const COLORES: Record<Material, number> = {
  tierra: 0xb08d62,
  muro: 0xd9c9a8,
  madera: 0x5a3a24,
  laca: 0x7a2318,
  teja: 0x56595a,
  bronce: 0x6a5a34,
};

function crearPalacioDeCajas() {
  const grupo = new THREE.Group();
  const cubo = new THREE.BoxGeometry(1, 1, 1);
  const color = (m: Material) => new THREE.MeshStandardMaterial({ color: COLORES[m], roughness: 0.9 });
  for (const p of piezas) {
    const malla = new THREE.Mesh(cubo, color(p.material));
    malla.scale.set(p.x1 - p.x0, p.y1 - p.y0, p.z1 - p.z0);
    malla.position.set((p.x0 + p.x1) / 2, (p.y0 + p.y1) / 2, (p.z0 + p.z1) / 2);
    grupo.add(malla);
  }
  for (const t of tejados) grupo.add(tejadoSencillo(t, color('teja')));
  const suelo = new THREE.Mesh(new THREE.PlaneGeometry(160, 160), color('tierra'));
  suelo.rotation.x = -Math.PI / 2;
  grupo.add(suelo);
  grupo.traverse((o) => (o.castShadow = o.receiveShadow = true));
  return grupo;
}

function tejadoSencillo(t: Tejado, material: THREE.Material) {
  const faldones = new THREE.CylinderGeometry(0.3 * Math.SQRT1_2, Math.SQRT1_2, 1, 4);
  faldones.rotateY(Math.PI / 4);
  const malla = new THREE.Mesh(faldones, material);
  malla.scale.set(t.x1 - t.x0, t.alto, t.z1 - t.z0);
  malla.position.set((t.x0 + t.x1) / 2, t.y + t.alto / 2, (t.z0 + t.z1) / 2);
  return malla;
}

// --- Luz ambiente de los personajes ------------------------------------------

/** Cuánta luz del cielo llega a un punto: 1 en el patio y poca bajo techo. */
export function claridadEn(p: THREE.Vector3) {
  let claridad = 1;
  for (const t of tejados) {
    const dentro = Math.min(p.x - t.x0, t.x1 - p.x, p.z - t.z0, t.z1 - p.z);
    claridad = Math.min(claridad, 1 - 0.55 * THREE.MathUtils.smoothstep(dentro, -1, 6));
  }
  return claridad;
}
