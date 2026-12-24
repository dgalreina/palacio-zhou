import * as THREE from 'three/webgpu';
import { cargarModelo, cargarTextura } from './modelos';
import { ALTURA, cubiertas, RECINTO } from './plano';

// Estos valores deben coincidir con los de blender/palacio.py.
export const SOL_DIRECCION = new THREE.Vector3(-18, 12, 33).normalize();
/** El sol y cómo se ve desde dentro: el ojo, hecho a la penumbra, no lo aguantaría entero. */
export const SOL_FUERZA = 4.6;
export const SOL_DESDE_DENTRO = 2.9;
const CIELO_FUERZA = 1.5;
const MAPA_ESCALA = 1.6;

/** Capa de lo que puede dar sombra al sol. Quien vive bajo techo no está en ella. */
export const CAPA_SOL = 1;

/** Cuánta luz del cielo llega a lo que no está en el mapa de luz. */
const CIELO_POR_MALLA: Record<string, number> = { exterior: 0.8, alero: 0.42 };

/** Palacio con luz de tarde: sol en tiempo real y rebotes ya calculados. */
export function crearEscena(): { escena: THREE.Scene; lista: Promise<void> } {
  const escena = new THREE.Scene();
  escena.fog = new THREE.Fog(0xd9b48c, 45, 260);
  escena.add(...crearSol());
  return { escena, lista: levantarPalacio(escena) };
}

async function levantarPalacio(escena: THREE.Scene) {
  const [cielo, luz, palacio] = await Promise.all([
    cargarTextura('cielo.webp'),
    cargarTextura('palacio-luz.webp'),
    cargarModelo('palacio.glb'),
  ]);

  cielo.mapping = THREE.EquirectangularReflectionMapping;
  cielo.colorSpace = THREE.SRGBColorSpace;
  escena.background = cielo;
  escena.backgroundIntensity = CIELO_FUERZA;

  luz.flipY = false;
  luz.colorSpace = THREE.SRGBColorSpace;
  luz.channel = 1;
  vestirPalacio(palacio.scene, luz, cielo);
  // La mitad del este es la del oeste en un espejo.
  const reflejo = palacio.scene.clone();
  reflejo.scale.x = -1;
  escena.add(palacio.scene, reflejo, crearLejania(palacio.scene, cielo));
}

function crearSol() {
  const sol = new THREE.DirectionalLight(new THREE.Color().setRGB(1, 0.74, 0.46), SOL_FUERZA);
  sol.target.position.set(0, 0, (RECINTO.z0 + RECINTO.z1) / 2);
  sol.position.copy(sol.target.position).addScaledVector(SOL_DIRECCION, 160);
  sol.name = 'sol';
  sol.castShadow = true;
  // Visto desde el sol, el palacio es muy largo y bajo: la sombra también.
  sol.shadow.mapSize.set(8192, 2048);
  sol.shadow.normalBias = 0.05;
  sol.shadow.bias = -0.0004;
  sol.shadow.radius = 2;
  const sombra = sol.shadow.camera;
  sombra.layers.set(CAPA_SOL);
  // Se ajusta a lo que ocupa el palacio visto desde el sol: así no se malgasta detalle.
  sol.updateMatrixWorld();
  sol.target.updateMatrixWorld();
  sol.shadow.updateMatrices(sol);
  const caja = new THREE.Box3();
  const { x0, x1, z0, z1 } = RECINTO;
  for (const x of [x0 - 1, x1 + 1]) {
    for (const z of [z0 - 1, z1 + 1]) {
      for (const y of [0, ALTURA]) caja.expandByPoint(new THREE.Vector3(x, y, z).applyMatrix4(sombra.matrixWorldInverse));
    }
  }
  sombra.left = caja.min.x;
  sombra.right = caja.max.x;
  sombra.bottom = caja.min.y;
  sombra.top = caja.max.y;
  sombra.near = -caja.max.z;
  sombra.far = -caja.min.z;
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
    if (o instanceof THREE.Mesh && o.material.name === 'tierra') mapa = o.material.map;
  });
  // La tierra se repite por la malla y no por la textura: así vale la misma que la del patio.
  const plano = new THREE.PlaneGeometry(600, 600);
  const uv = plano.attributes.uv;
  for (let i = 0; i < uv.count; i++) uv.setXY(i, uv.getX(i) * 230, uv.getY(i) * 230);
  const suelo = new THREE.Mesh(
    plano,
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

// --- Luz ambiente de los personajes ------------------------------------------

/** Cuánta luz del cielo llega a un punto: 1 en el patio y poca bajo techo. */
export function claridadEn(p: THREE.Vector3) {
  let claridad = 1;
  for (const t of cubiertas) {
    if (p.y > t.y) continue; // Está por encima de ese techo.
    const dentro = Math.min(p.x - t.x0, t.x1 - p.x, p.z - t.z0, t.z1 - p.z);
    claridad = Math.min(claridad, 1 - 0.55 * THREE.MathUtils.smoothstep(dentro, -1, 6));
  }
  return claridad;
}
