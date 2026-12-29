import * as THREE from 'three/webgpu';
import { float, Fn, int, ivec2, Loop, materialColor, mx_noise_float, positionWorld, smoothstep, texture, textureLoad, uniform, vec2 } from 'three/tsl';
import { plantarArboles } from './arboles';
import { alta } from './calidad';
import { crearMontes, crearRio } from './fondo';
import { crearCampo, crearHierba, vestirTierra } from './campo';
import { crearCiudad } from './ciudad';
import { cargarModelo, cargarTextura } from './modelos';
import { crearMuralla } from './muralla';
import { traerPalanquin } from './palanquin';
import { ALTURA, cubiertas, RECINTO, SALON, SALON_ALTO } from './plano';
import { guardarLejana, SombraDelSol } from './sombra';
import { CAMINO, LLANO, MURALLA, terreno } from './terreno.ts';

// Estos valores deben coincidir con los de blender/palacio.py.
export const SOL_DIRECCION = new THREE.Vector3(-18, 12, 33).normalize();
/** El sol y cómo se ve desde dentro: el ojo, hecho a la penumbra, no lo aguantaría entero. */
export const SOL_FUERZA = 4.6;
export const SOL_DESDE_DENTRO = 2.9;
const CIELO_FUERZA = 1.5;
/** Hasta dónde llega la sombra más allá del patio, estando en él. */
const ORILLA = 11;
/** Fuera del patio va con ella: metros a la redonda. */
const RUEDO = 88;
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
  escena.fog = new THREE.Fog(0xd9b48c, 45, 640);
  escena.add(...crearSol());
  return { escena, lista: levantarPalacio(escena) };
}

/** Los otros palacios de dentro de la muralla: van aparte, para no dibujar los que no se ven. */
const OTROS = ['palacio2', 'palacio3', 'palacio5'] as const;

async function levantarPalacio(escena: THREE.Scene) {
  const cielos = cargarTextura('cielo.webp').then((cielo) => {
    cielo.mapping = THREE.EquirectangularReflectionMapping;
    cielo.colorSpace = THREE.SRGBColorSpace;
    return cielo;
  });
  const [cielo, luz, palacio, otros, arboles, palanquin] = await Promise.all([
    cielos,
    cargarTextura('palacio-luz.webp'),
    cargarModelo('palacio.glb'),
    Promise.all(OTROS.map(async (cual) => { const [modelo, suLuz] = await Promise.all([cargarModelo(`${cual}.glb`), cargarTextura(`${cual}-luz.webp`)]); return { cual, modelo: modelo.scene, suLuz }; })),
    cielos.then((cielo) => plantarArboles(cielo, CIELO_FUERZA)),
    cielos.then((cielo) => traerPalanquin(cielo, CIELO_FUERZA)),
  ]);

  escena.background = cielo;
  escena.backgroundIntensity = CIELO_FUERZA;

  for (const mapa of [luz, ...otros.map((o) => o.suLuz)]) {
    mapa.flipY = false;
    mapa.colorSpace = THREE.SRGBColorSpace;
    mapa.channel = 1;
  }
  const templado = templar(cielo);
  // Los otros palacios vienen sin dibujos: usan los del nuestro, y así comparten materiales y programas.
  const crudos = new Map<string, THREE.Material>();
  palacio.scene.traverse((o) => o instanceof THREE.Mesh && crudos.set(o.material.name, o.material));
  const copias: Copias = new Map();
  vestirPalacio(palacio.scene, luz, cielo, templado, copias);
  for (const { cual, modelo, suLuz } of otros) {
    modelo.name = cual;
    modelo.traverse((o) => {
      if (o instanceof THREE.Mesh) o.material = crudos.get(o.material.name)!;
    });
    vestirPalacio(modelo, suLuz, cielo, templado, copias);
  }
  // La mitad del este es la del oeste en un espejo.
  const reflejo = espejo(palacio.scene);
  enderezarSuelos(reflejo);
  // El camino pasa justo por el eje y va entero.
  reflejo.getObjectByName('camino')?.removeFromParent();
  escena.add(palacio.scene, reflejo, ...otros.map((o) => o.modelo), crearCampo(palacio.scene.getObjectByName('patio') as THREE.Mesh), crearMuralla(palacio.scene), crearHierba(templado, CIELO_FUERZA), crearCiudad(cielo, CIELO_FUERZA), crearRio(cielo, CIELO_FUERZA), crearMontes(), palanquin, arboles);
}

/**
 * Borde de las sombras del sol. El de serie reparte las muestras al azar en cada píxel y deja un
 * punteado; este mira una rejilla de 5 por 5 en nueve lecturas (método de Ignacio Castaño) y sale liso.
 */
export const bordeLiso = Fn(({ depthTexture, shadowCoord, shadow }: { depthTexture: THREE.DepthTexture; shadowCoord: THREE.Node<'vec3'>; shadow: THREE.LightShadow }) => {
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

/** Lo que mide el mapa de sombra, en metros: a lo ancho, a lo alto y a lo hondo. */
const medidasSombra = uniform(new THREE.Vector3(1, 1, 1));
/** Cuánto se abre el borde por cada metro que hay hasta lo que da la sombra, y entre qué anchos, en metros. */
const APERTURA = 0.012;
const BORDE = { fino: 0.012, ancho: 0.16 };
/** Metros a la redonda en que se busca qué da la sombra. */
const BUSCA = 0.13;

/**
 * En calidad alta, el borde es como el de verdad: nítido junto a lo que da la sombra y más suave cuanto más lejos está.
 * Las muestras van siempre en la misma rejilla, sin azar: así no hay punteado.
 */
const bordeVivo = Fn(({ depthTexture, shadowCoord, shadow }: { depthTexture: THREE.DepthTexture; shadowCoord: THREE.Node<'vec3'>; shadow: THREE.LightShadow }) => {
  const medida = vec2(shadow.mapSize.x, shadow.mapSize.y);
  const metro = vec2(1).div(medidasSombra.xy).toVar();
  const hondo = shadowCoord.z.toVar();
  const cuantos = float(0).toVar();
  const lejos = float(0).toVar();
  // En bucles, no desplegado: cada material lleva su copia y tardaban una eternidad en prepararse.
  Loop(16, ({ i }) => {
    const en = vec2(float(int(i).mod(4)), float(int(i).div(4))).sub(1.5).div(1.5).mul(BUSCA);
    const uv = shadowCoord.xy.add(metro.mul(en));
    const tapa = hondo.sub((textureLoad(depthTexture, ivec2(uv.mul(medida)) as never) as unknown as THREE.Node<'vec4'>).r).mul(medidasSombra.z).toVar();
    const es = tapa.greaterThan(0.02).select(float(1), float(0));
    cuantos.addAssign(es);
    lejos.addAssign(tapa.mul(es));
  });
  const ancho = lejos.div(cuantos.max(1)).mul(APERTURA).clamp(BORDE.fino, BORDE.ancho);
  const paso = metro.mul(ancho).div(3).toVar();
  const suma = float(0).toVar();
  const total = float(0).toVar();
  Loop(49, ({ i }) => {
    const en = vec2(float(int(i).mod(7)), float(int(i).div(7))).sub(3).toVar();
    const peso = en.dot(en).div(-7).exp().toVar();
    total.addAssign(peso);
    suma.addAssign((texture(depthTexture, shadowCoord.xy.add(paso.mul(en))).compare(hondo) as unknown as THREE.Node<'float'>).mul(peso));
  });
  return suma.div(total);
});

/** Ajusta la sombra a lo que hay que ver, mirado desde el sol: así no se malgasta detalle. */
function encuadrarSombra(sol: THREE.DirectionalLight, ella?: THREE.Vector3 | 'todo') {
  const sombra = sol.shadow.camera;
  sol.updateMatrixWorld();
  sol.target.updateMatrixWorld();
  sol.shadow.updateMatrices(sol);
  const caja = new THREE.Box3();
  const en = (x: number, y: number, z: number) => caja.expandByPoint(new THREE.Vector3(x, y, z).applyMatrix4(sombra.matrixWorldInverse));
  if (ella === 'todo') {
    const { x0, x1, z0, z1 } = MURALLA;
    for (const x of [x0 - 3, x1 + 3]) {
      for (const y of [-1, ALTURA]) en(x, y, z0 - 3);
      en(x, LLANO, z1 + 16);
    }
  } else if (ella) {
    for (const x of [ella.x - RUEDO, ella.x + RUEDO]) {
      for (const z of [ella.z - RUEDO, ella.z + RUEDO]) for (const y of [ella.y - 6, ella.y + 12]) en(x, y, z);
    }
  } else {
    const { x0, x1, z0, z1 } = RECINTO;
    for (const x of [x0 - 1, x1 + 1]) {
      for (const y of [-CAMINO.hondo, ALTURA]) en(x, y, z0 - 1);
      en(x, -CAMINO.hondo, z1 + ORILLA);
    }
  }
  sombra.left = caja.min.x;
  sombra.right = caja.max.x;
  sombra.bottom = caja.min.y;
  sombra.top = caja.max.y;
  // Lo que quede entre el sol y el palacio también da sombra.
  sombra.near = 1;
  sombra.far = -caja.min.z;
  sombra.updateProjectionMatrix();
  medidasSombra.value.set(sombra.right - sombra.left, sombra.top - sombra.bottom, sombra.far - sombra.near);
}

/** Hace, una sola vez, la sombra de todo el recinto (src/sombra.ts). `dibujar` pinta un fotograma. */
export function sombraLejana(renderer: THREE.WebGPURenderer, sol: THREE.DirectionalLight, dibujar: () => void) {
  if (!(renderer.backend as unknown as { device?: GPUDevice }).device) return; // En WebGL no hay sombra lejana.
  encuadrarSombra(sol, 'todo');
  dibujar();
  guardarLejana(renderer, sol);
  encuadrarSombra(sol);
}

/** Dónde se encuadró la última vez, si fue fuera del patio. */
let encuadre: THREE.Vector3 | undefined;
/** En el patio la sombra es fija y se queda con todo su detalle; por los otros patios va con ella, a saltos. */
export function seguirSombra(sol: THREE.DirectionalLight, { x, z }: THREE.Vector3) {
  const { x0, x1, z0, z1 } = RECINTO;
  const margen = encuadre ? -2 : 2;
  const fuera = x < x0 - margen || x > x1 + margen || z < z0 - margen || z > z1 + 4 + margen;
  if (!fuera && !encuadre) return;
  if (fuera && encuadre && Math.hypot(x - encuadre.x, z - encuadre.z) < 22) return;
  encuadre = fuera ? new THREE.Vector3(x, terreno(x, z), z) : undefined;
  encuadrarSombra(sol, encuadre);
}

function crearSol() {
  const sol = new THREE.DirectionalLight(new THREE.Color().setRGB(1, 0.74, 0.46), SOL_FUERZA);
  sol.target.position.set(0, 0, (RECINTO.z0 + RECINTO.z1) / 2);
  sol.position.copy(sol.target.position).addScaledVector(SOL_DIRECCION, 330);
  sol.name = 'sol';
  sol.castShadow = true;
  // Visto desde el sol, el palacio es muy largo y bajo: la sombra también.
  sol.shadow.mapSize.set(8192, alta ? 4096 : 2048);
  sol.shadow.normalBias = 0.05;
  sol.shadow.bias = -0.0004;
  (sol.shadow as unknown as { filterNode: unknown }).filterNode = alta ? bordeVivo : bordeLiso;
  const sombra = sol.shadow.camera;
  sombra.layers.set(CAPA_SOL);
  encuadrarSombra(sol);
  (sol.shadow as unknown as { shadowNode: unknown }).shadowNode = new SombraDelSol(sol, sol.shadow);
  return [sol, sol.target];
}

/** En el reflejo el dibujo del suelo saldría al revés, y en el eje se vería la simetría: se le da la vuelta. */
/** Cómo se llama la mitad del este. */
const ESPEJO = 'espejo';

/**
 * La otra mitad, con los puntos ya cambiados de lado. Con una escala de -1 saldría igual, pero sus caras quedan del revés y
 * la gráfica tendría que preparar otra vez cada material: 24 programas de más.
 */
function espejo(mitad: THREE.Object3D) {
  const otra = mitad.clone();
  otra.name = ESPEJO;
  const hechas = new Map<THREE.BufferGeometry, THREE.BufferGeometry>();
  otra.traverse((o) => {
    o.position.x *= -1;
    o.quaternion.set(o.quaternion.x, -o.quaternion.y, -o.quaternion.z, o.quaternion.w);
    if (!(o instanceof THREE.Mesh)) return;
    if (!hechas.has(o.geometry)) hechas.set(o.geometry, voltear(o.geometry));
    o.geometry = hechas.get(o.geometry)!;
  });
  return otra;
}

/** Cambia de lado una pieza. El dibujo y la luz son los mismos, y no se copian. */
function voltear(pieza: THREE.BufferGeometry) {
  const nueva = new THREE.BufferGeometry();
  for (const [nombre, a] of Object.entries(pieza.attributes)) nueva.setAttribute(nombre, a);
  for (const nombre of ['position', 'normal']) {
    const a = (pieza.attributes[nombre] as THREE.BufferAttribute).clone();
    for (let i = 0; i < a.count; i++) a.setX(i, -a.getX(i));
    nueva.setAttribute(nombre, a);
  }
  const caras = pieza.index!.clone();
  for (let i = 0; i < caras.count; i += 3) {
    const b = caras.getX(i + 1);
    caras.setX(i + 1, caras.getX(i + 2));
    caras.setX(i + 2, b);
  }
  nueva.setIndex(caras);
  return nueva;
}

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
  let tono: THREE.Node<'float'> = mx_noise_float(positionWorld.mul(0.55)).mul(uniform(fuerza)).add(1);
  // Solo se ensucia el revoque, pero todos llevan la cuenta: así comparten programa.
  let pie: THREE.Node<'float'> = float(0);
  for (const y of PIES) pie = pie.add(smoothstep(0.6, 0.2, positionWorld.y.sub(y)).mul(smoothstep(-0.02, 0, positionWorld.y.sub(y))));
  tono = tono.mul(pie.mul(uniform(original.name === 'revoque' ? -0.22 : 0)).add(1));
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

/** Un mismo material puede estar al sol y bajo techo: cada grupo usa su copia. */
type Copias = Map<string, THREE.MeshStandardMaterial>;

function vestirPalacio(palacio: THREE.Object3D, luz: THREE.Texture, cielo: THREE.Texture, templado: THREE.Texture, copias: Copias) {
  palacio.traverse((objeto) => {
    if (!(objeto instanceof THREE.Mesh)) return;
    objeto.receiveShadow = true;
    const grupo = objeto.parent?.name && objeto.parent !== palacio ? objeto.parent.name : objeto.name;
    const claridad = CIELO_POR_MALLA[grupo];
    const original = objeto.material as THREE.MeshStandardMaterial;
    // Lo que lleva mapa de luz no se comparte: cada palacio tiene el suyo.
    const clave = `${claridad === undefined ? luz.uuid : ''}${grupo}/${original.name}`;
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
      if (original.name === 'tierra') material = vestirTierra(material);
      if (VARIAN[original.name]) material = variar(material, VARIAN[original.name]);
      material.userData.cubierto = grupo !== 'exterior';
      copias.set(clave, material);
    }
    objeto.material = material;
    // De las tejas, solo da sombra la pendiente del tejado: las cobijas y los discos son miles y no la cambian.
    // Y las piedras de la cumbrera, tampoco: el caballete que las sostiene no la da y saldrían dos manchas sueltas.
    objeto.castShadow = grupo !== 'patio' && !(grupo === 'exterior' && original.name === 'piedra') && (original.name === 'canal' || !TEJAS.has(original.name));
  });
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
    if (mitad.name === ESPEJO) enSuMitad.x *= -1;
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
