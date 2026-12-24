import * as THREE from 'three/webgpu';
import { float, Fn, materialColor, mx_noise_float, positionWorld, smoothstep, texture, vec2 } from 'three/tsl';
import { cargarModelo, cargarTextura } from './modelos';
import { ALTURA, cubiertas, RECINTO, SALON, SALON_ALTO } from './plano';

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
const CIELO_POR_MALLA: Record<string, number> = { exterior: 0.8, alero: 0.55, muebles: 0.55, armadura: 0.3 };

const LACADOS = new Set(['laca', 'negro', 'friso', 'seda']);
const TEJAS = new Set(['canal', 'cobija', 'disco']);
/** Lo que ocupa mucho y es liso cambia de tono de un sitio a otro, para que no se note que el dibujo se repite. */
const VARIAN: Record<string, number> = { piso: 0.3, ladrillo: 0.2, cinabrio: 0.22, revoque: 0.16, tapial: 0.24 };
/** Suelos al pie de las paredes: ahí el revoque se ensucia. */
const PIES = [0, 4.9, 8.9];
/** La luz del cielo volvía azules las tejas que no ven el sol. */
const BARRO = new THREE.Color().setRGB(1.12, 1, 0.84);
const BAJO_EL_ALERO = new THREE.Color().setRGB(1, 0.88, 0.72);
const REBOTE_DE_MADERA = new THREE.Color().setRGB(1, 0.7, 0.45);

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
  vestirPalacio(palacio.scene, luz, cielo, templar(cielo));
  // La mitad del este es la del oeste en un espejo.
  const reflejo = palacio.scene.clone();
  reflejo.scale.x = -1;
  enderezarSuelos(reflejo);
  escena.add(palacio.scene, reflejo, crearLejania(palacio.scene, cielo));
}

/**
 * Borde de las sombras del sol. El de serie reparte las muestras al azar en cada píxel y deja un
 * punteado; este mira una rejilla de 5 por 5 en nueve lecturas (método de Ignacio Castaño) y sale liso.
 */
const bordeLiso = Fn(({ depthTexture, shadowCoord, shadow }: { depthTexture: THREE.DepthTexture; shadowCoord: THREE.Node<'vec3'>; shadow: THREE.LightShadow }) => {
  const medida = vec2(shadow.mapSize.x, shadow.mapSize.y);
  const p = shadowCoord.xy.mul(medida).toVar();
  const base = p.add(0.5).floor().toVar();
  const f = p.add(0.5).sub(base).toVar();
  const origen = base.sub(0.5).toVar();
  const pesos = [f.mul(-3).add(4), vec2(7), f.mul(3).add(1)].map((n) => n.toVar());
  const sitios = [f.mul(-2).add(3).div(pesos[0]).sub(2), f.add(3).div(7), f.div(pesos[2]).add(2)].map((n) => n.toVar());
  let suma: THREE.Node<'float'> = float(0);
  for (let i = 0; i < 3; i++) {
    for (let j = 0; j < 3; j++) {
      const uv = origen.add(vec2(sitios[i].x, sitios[j].y)).div(medida);
      const luz = texture(depthTexture, uv).compare(shadowCoord.z) as unknown as THREE.Node<'float'>;
      suma = suma.add(luz.mul(pesos[i].x.mul(pesos[j].y)));
    }
  }
  return suma.div(144);
});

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
  (sol.shadow as unknown as { filterNode: unknown }).filterNode = bordeLiso;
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

/** En el reflejo el dibujo del suelo saldría al revés, y en el eje se vería la simetría: se le da la vuelta. */
function enderezarSuelos(reflejo: THREE.Object3D) {
  reflejo.traverse((o) => {
    if (!(o instanceof THREE.Mesh) || (o.name !== 'patio' && o.parent?.name !== 'terraza' && o.name !== 'terraza')) return;
    o.geometry = o.geometry.clone();
    const uv = o.geometry.attributes.uv;
    const nueva = new Float32Array(uv.count * 2);
    for (let i = 0; i < uv.count; i++) nueva.set([-uv.getX(i), uv.getY(i)], i * 2);
    o.geometry.setAttribute('uv', new THREE.BufferAttribute(nueva, 2));
  });
}

function variar(original: THREE.MeshStandardMaterial, fuerza: number) {
  const material = new THREE.MeshStandardNodeMaterial();
  THREE.MeshStandardMaterial.prototype.copy.call(material, original);
  material.name = original.name;
  let tono: THREE.Node<'float'> = mx_noise_float(positionWorld.mul(0.55)).mul(fuerza).add(1);
  if (original.name === 'revoque') {
    let pie: THREE.Node<'float'> = float(0);
    for (const y of PIES) pie = pie.add(smoothstep(0.6, 0.2, positionWorld.y.sub(y)).mul(smoothstep(-0.02, 0, positionWorld.y.sub(y))));
    tono = tono.mul(pie.mul(-0.22).add(1));
  }
  material.colorNode = materialColor.mul(tono);
  // Los tipos de Three.js los separan, pero el de nodos tiene todo lo del otro.
  return material as unknown as THREE.MeshStandardMaterial;
}

/** El mismo cielo sin su azul: lo que refleja la laca bajo techo, donde solo hay madera y llamas. */
function templar(cielo: THREE.Texture) {
  const lienzo = document.createElement('canvas');
  [lienzo.width, lienzo.height] = [256, 128];
  const dibujo = lienzo.getContext('2d')!;
  dibujo.drawImage(cielo.image as CanvasImageSource, 0, 0, 256, 128);
  const datos = dibujo.getImageData(0, 0, 256, 128);
  const { data } = datos;
  for (let i = 0; i < data.length; i += 4) {
    const gris = 0.3 * data[i] + 0.6 * data[i + 1] + 0.1 * data[i + 2];
    data.set([gris, gris * 0.8, gris * 0.6], i);
  }
  dibujo.putImageData(datos, 0, 0);
  const textura = new THREE.CanvasTexture(lienzo);
  textura.mapping = THREE.EquirectangularReflectionMapping;
  textura.colorSpace = THREE.SRGBColorSpace;
  textura.flipY = cielo.flipY;
  return textura;
}

function vestirPalacio(palacio: THREE.Object3D, luz: THREE.Texture, cielo: THREE.Texture, templado: THREE.Texture) {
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
        const bajoTecho = grupo === 'alero' || grupo === 'muebles';
        const lacado = bajoTecho && LACADOS.has(original.name);
        material.envMap = lacado ? templado : cielo;
        material.envMapIntensity = CIELO_FUERZA * claridad;
        // Ahí no llega el azul del cielo, solo rebotes de la madera y las llamas.
        if (TEJAS.has(original.name)) material.color.multiply(BARRO);
        if (grupo === 'armadura') material.color.multiply(REBOTE_DE_MADERA);
        if (bajoTecho) material.color.multiply(BAJO_EL_ALERO);
      }
      if (VARIAN[original.name]) material = variar(material, VARIAN[original.name]);
      material.userData.cubierto = grupo !== 'exterior';
      copias.set(clave, material);
    }
    objeto.material = material;
    // Las tejas no dan sombra: ya la da el techo que tienen debajo.
    objeto.castShadow = grupo !== 'patio' && !TEJAS.has(original.name);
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

/** Desde más lejos, por una puerta no se distinguen los muebles del salón. */
const MUEBLES_LEJOS = 20;
const cajaSalon = new THREE.Box3(new THREE.Vector3(SALON.x0, SALON.y0 - 1, SALON.z0), new THREE.Vector3(SALON.x1, SALON_ALTO.cumbre, SALON.z1));
const enSuMitad = new THREE.Vector3();

/** Los muebles de cada mitad solo se dibujan cerca de su salón: son muchos y casi siempre están tapados. */
export function guardarMuebles(escena: THREE.Scene, camara: THREE.Vector3) {
  for (const mitad of escena.children) {
    const muebles = mitad.getObjectByName('muebles');
    if (!muebles) continue;
    enSuMitad.copy(camara);
    enSuMitad.x *= mitad.scale.x;
    // Desde el patio, abajo, el suelo de la terraza los tapa.
    muebles.visible = camara.y > SALON.y0 - 1 && cajaSalon.distanceToPoint(enSuMitad) < MUEBLES_LEJOS;
  }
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
