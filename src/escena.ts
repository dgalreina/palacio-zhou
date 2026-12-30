import * as THREE from 'three/webgpu';
import { float, Fn, int, ivec2, Loop, materialColor, mx_noise_float, positionWorld, smoothstep, texture, textureLoad, uniform, vec2 } from 'three/tsl';
import { plantarArboles } from './arboles';
import { alta } from './calidad';
import { CUARTO as CUAL, DESPACHO as CUAL_DESPACHO } from './carga';
import { dentro, dentroDelDespacho, desarmar } from './maqueta';
import { crearHogueras } from './hogueras';
import { Cielo } from './cielo';
import { crearMontes, crearRio } from './fondo';
import { crearCampo, crearHierba, vestirTierra } from './campo';
import { crearCiudad } from './ciudad';
import { alumbrar, brilla, HORA, LUZ } from './hora';
import { cargarMapaDeLuz, cargarModelo, cargarTextura } from './modelos';
import { crearMuralla } from './muralla';
import { traerPalanquin } from './palanquin';
import { ALTURA, CUARTO, cubiertas, DESPACHO, RECINTO, SALON, SALON_ALTO } from './plano';
import { guardarLejana, SombraDelSol } from './sombra';
import { CAMINO, LLANO, MURALLA, terreno } from './terreno.ts';

/** Hasta dónde llega la sombra más allá del patio, estando en él. */
const ORILLA = 11;
/** Fuera del patio va con ella: metros a la redonda. */
const RUEDO = 88;

/** Capa de lo que puede dar sombra al sol. Quien vive bajo techo no está en ella. */
export const CAPA_SOL = 1;
/** La de lo que da sombra a la luz que entra por la celosía del cuarto de Yun: solo lo suyo y quien ande por allí. */
export const CAPA_CUARTO = 2;
/** Lo que hay dentro de ese cuarto, sin la caja ni la celosía. */
export const ADORNOS_CUARTO = ['cosas-cuarto', 'telas-cuarto', 'metal-cuarto', 'incienso'];
/** Y lo que hay dentro del despacho de Shen. */
export const ADORNOS_DESPACHO = ['cosas-despacho', 'telas-despacho', 'metal-despacho'];

/** Cuánta luz del cielo llega a lo que no está en el mapa de luz. */
const CIELO_POR_MALLA: Record<string, number> = { exterior: 0.8, alero: 0.55, muebles: 0.55, armadura: 0.3, 'alero-cuarto': 0.55, 'celosia-cuarto': 0.4, 'metal-cuarto': 0.4, 'metal-despacho': 0.4, 'fachada-despacho': 0.55 };

const BAJO_TECHO = new Set(['alero', 'muebles', 'alero-cuarto', 'celosia-cuarto', 'metal-cuarto', 'metal-despacho', 'fachada-despacho']);
const LACADOS = new Set(['laca', 'negro', 'friso', 'seda']);
const TEJAS = new Set(['canal', 'cobija', 'disco']);
/** Lo que ocupa mucho y es liso cambia de tono de un sitio a otro, para que no se note que el dibujo se repite. */
const VARIAN: Record<string, number> = { piso: 0.3, ladrillo: 0.2, cinabrio: 0.22, revoque: 0.16, tapial: 0.24, 'c-enlucido': 0.14, 'c-suelo': 0.06 };
/** Suelos al pie de las paredes: ahí el revoque se ensucia. */
const PIES = [0, 4.9, 8.9];
/** La luz del cielo volvía azules las tejas que no ven el sol. */
const BARRO = new THREE.Color().setRGB(1.12, 1, 0.84);
const BAJO_EL_ALERO = new THREE.Color().setRGB(1, 0.88, 0.72);
const REBOTE_DE_MADERA = new THREE.Color().setRGB(1, 0.7, 0.45);

/** El palacio: sol en tiempo real y rebotes ya calculados. */
export function crearEscena(): { escena: THREE.Scene; lista: Promise<Cielo> } {
  const escena = new THREE.Scene();
  escena.fog = new THREE.Fog(0xffffff);
  escena.add(...crearSol());
  ponerBruma(escena);
  return { escena, lista: levantarPalacio(escena) };
}

/** Los otros palacios de dentro de la muralla: van aparte, para no dibujar los que no se ven. */
const OTROS = ['palacio2', 'palacio3', 'palacio5'] as const;

/** La niebla de ahora. */
export function ponerBruma({ fog }: THREE.Scene) {
  const { color, cerca, lejos } = HORA.niebla;
  (fog as THREE.Fog).color.fromArray(color);
  Object.assign(fog as THREE.Fog, { near: cerca, far: lejos });
}

/** Los mapas de luz de un palacio, de todas las horas. */
async function cargarLuces(cual: 'palacio' | (typeof OTROS)[number] | typeof CUAL | typeof CUAL_DESPACHO) {
  // Comprimidas: entre las cuatro ocupan lo que una sin comprimir.
  const [tarde, manana, atardecer, noche] = await Promise.all((['', '-manana', '-atardecer', '-noche'] as const).map((h) => cargarMapaDeLuz(`${cual}-luz${h}.webp`)));
  return alumbrar({ manana, tarde, atardecer, noche });
}

async function levantarPalacio(escena: THREE.Scene) {
  const cielos = cargarTextura('cielo-velo.webp', 'datos').then((velo) => {
    velo.wrapS = THREE.RepeatWrapping;
    return new Cielo(velo);
  });
  const [cielo, luz, palacio, otros, arboles, palanquin, cuarto, luzCuarto, despacho, luzDespacho] = await Promise.all([
    cielos,
    cargarLuces('palacio'),
    cargarModelo('palacio.glb'),
    Promise.all(OTROS.map(async (cual) => { const [modelo, suLuz] = await Promise.all([cargarModelo(`${cual}.glb`), cargarLuces(cual)]); return { cual, modelo: modelo.scene, suLuz }; })),
    cielos.then(({ luz }) => plantarArboles(luz)),
    cielos.then(({ luz }) => traerPalanquin(luz)),
    cargarModelo(`${CUAL}.glb`),
    cargarLuces(CUAL),
    cargarModelo(`${CUAL_DESPACHO}.glb`),
    cargarLuces(CUAL_DESPACHO),
  ]);
  escena.backgroundNode = cielo.fondo;
  // Los otros palacios vienen sin dibujos: usan los del nuestro, y así comparten materiales y programas.
  const crudos = new Map<string, THREE.Material>();
  palacio.scene.traverse((o) => o instanceof THREE.Mesh && crudos.set(o.material.name, o.material));
  const copias: Copias = new Map();
  vestirPalacio(palacio.scene, luz, cielo, copias);
  for (const { cual, modelo, suLuz } of otros) {
    modelo.name = cual;
    modelo.traverse((o) => {
      if (o instanceof THREE.Mesh) o.material = crudos.get(o.material.name)!;
    });
    vestirPalacio(modelo, suLuz, cielo, copias);
  }
  // La mitad del este es la del oeste en un espejo.
  const reflejo = espejo(palacio.scene);
  enderezarSuelos(reflejo);
  // El camino pasa justo por el eje y va entero.
  reflejo.getObjectByName('camino')?.removeFromParent();
  // Al oeste, ese trozo de fachada lo pone el cuarto de Yun, con su puerta abierta.
  for (const suya of ['fachada-cuarto', 'alero-cuarto']) palacio.scene.getObjectByName(suya)?.removeFromParent();
  // Los dibujos del cuarto de Yun que también lleva el despacho se toman de él, antes de vestirlo.
  const delCuarto = new Map<string, THREE.Material>();
  cuarto.scene.traverse((o) => o instanceof THREE.Mesh && delCuarto.set(o.material.name, o.material));
  vestirDespacho(despacho.scene, new Map([...delCuarto, ...crudos]), luzDespacho, cielo, copias);
  vestirCuarto(cuarto.scene, palacio.scene, crudos, luzCuarto, cielo, copias);
  desarmar(cuarto.scene, despacho.scene, palacio.scene);
  if (alta) cuarto.scene.add((await import('./incienso')).crearIncienso());
  escena.add(palacio.scene, reflejo, cuarto.scene, despacho.scene, ...otros.map((o) => o.modelo), crearCampo(palacio.scene.getObjectByName('patio') as THREE.Mesh), crearMuralla(palacio.scene), crearHierba(cielo.templado), crearCiudad(cielo.luz), crearRio(cielo.luz), crearMontes(), palanquin, arboles, crearHogueras(cielo.luz));
  return cielo;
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

/** Lo lejos que se pone el sol: tiene que quedar fuera de la muralla, también rasante. */
const DISTANCIA = 620;
/** Lo que puede dar sombra desde fuera de lo que se encuadra: la muralla, con el sol bajo. */
const ASOMA = 150;
/** Lo que se aparta la sombra de lo que la da, por cada metro de hondo: así salía bien con el sol a 330 m. */
const APARTA = { cada: 0.0004, resta: DISTANCIA - 330 };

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
  sombra.near = Math.max(1, -caja.max.z - ASOMA);
  sombra.far = -caja.min.z;
  sol.shadow.bias = (-APARTA.cada * (sombra.far - APARTA.resta)) / (sombra.far - sombra.near);
  sombra.updateProjectionMatrix();
  medidasSombra.value.set(sombra.right - sombra.left, sombra.top - sombra.bottom, sombra.far - sombra.near);
}

/** Con qué luz se hizo la última sombra lejana. */
const luzLejana = new THREE.Vector3();
/** Grados que se mueve el sol antes de rehacerla. */
const GIRO_LEJANA = 0.6;

/** Hace la sombra de todo el recinto (src/sombra.ts), si el sol se ha movido desde la última. */
export function sombraLejana(renderer: THREE.WebGPURenderer, sol: THREE.DirectionalLight, escena: THREE.Scene, camara: THREE.Camera) {
  if (!(renderer.backend as unknown as { device?: GPUDevice }).device) return; // En WebGL no hay sombra lejana.
  if (!brilla || luzLejana.angleTo(LUZ) < THREE.MathUtils.degToRad(GIRO_LEJANA)) return;
  luzLejana.copy(LUZ);
  encuadrarSombra(sol, 'todo');
  // El palanquín se mueve: su sombra no se puede quedar guardada donde estaba.
  const andas = escena.getObjectByName('palanquin')!;
  const { visible } = andas;
  andas.visible = false;
  (sol.shadow as unknown as { shadowNode: SombraDelSol }).shadowNode.updateShadow({ renderer, scene: escena, camera: camara });
  andas.visible = visible;
  guardarLejana(renderer, sol);
  encuadrarSombra(sol, encuadre);
}

/** Pone el sol, o la luna, por donde va. Lo fuerte que se ve lo lleva src/main.ts. */
export function moverSol(sol: THREE.DirectionalLight) {
  sol.color.fromArray(HORA.color);
  sol.position.copy(sol.target.position).addScaledVector(LUZ, DISTANCIA);
}

/** Dónde se encuadró la última vez, si fue fuera del patio. */
let encuadre: THREE.Vector3 | undefined;
/** En el patio la sombra cubre siempre lo mismo, con todo su detalle; por los otros patios va con ella, a saltos. */
export function seguirSombra(sol: THREE.DirectionalLight, { x, z }: THREE.Vector3) {
  const { x0, x1, z0, z1 } = RECINTO;
  const margen = encuadre ? -2 : 2;
  const fuera = x < x0 - margen || x > x1 + margen || z < z0 - margen || z > z1 + 4 + margen;
  if (!fuera) encuadre = undefined;
  else if (!encuadre || Math.hypot(x - encuadre.x, z - encuadre.z) >= 22) encuadre = new THREE.Vector3(x, terreno(x, z), z);
  encuadrarSombra(sol, encuadre);
}

function crearSol() {
  const sol = new THREE.DirectionalLight(0xffffff, HORA.fuerza * brilla);
  sol.target.position.set(0, 0, (RECINTO.z0 + RECINTO.z1) / 2);
  moverSol(sol);
  sol.name = 'sol';
  sol.castShadow = true;
  // Visto desde el sol, el palacio es muy largo y bajo: la sombra también.
  sol.shadow.mapSize.set(8192, alta ? 4096 : 2048);
  sol.shadow.normalBias = 0.05;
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
  material.colorNode = materialColor.mul(tono).add(uniform(new THREE.Vector3(...(SUMAN[original.name] ?? [0, 0, 0]))));
  // Los tipos de Three.js los separan, pero el de nodos tiene todo lo del otro.
  return material as unknown as THREE.MeshStandardMaterial;
}

/** Un mismo material puede estar al sol y bajo techo: cada grupo usa su copia. */
type Copias = Map<string, THREE.MeshStandardMaterial>;

function vestirPalacio(palacio: THREE.Object3D, luz: THREE.Texture, cielo: Cielo, copias: Copias) {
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
        material.lightMap = luz; // De qué hora, y con cuánta fuerza, lo lleva src/hora.ts.
      } else {
        const bajoTecho = BAJO_TECHO.has(grupo);
        const lacado = bajoTecho && LACADOS.has(original.name);
        material.envMap = lacado ? cielo.templado : cielo.luz;
        material.envMapIntensity = claridad;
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

/** Lo que tiñe la madera del palacio para que haga de suelo lacado. */
const TABLA = new THREE.Color().setRGB(0.72, 0.52, 0.42);

/** El cuarto de Yun viene con sus telas y pinturas; lo demás (laca, bronce, madera…) es lo del palacio, y así comparte sus programas. */
function vestirCuarto(cuarto: THREE.Object3D, palacio: THREE.Object3D, crudos: Map<string, THREE.Material>, luz: THREE.Texture, cielo: Cielo, copias: Copias) {
  cuarto.name = 'cuarto-yun';
  const tabla = (crudos.get('madera') as THREE.MeshStandardMaterial).clone();
  tabla.name = 'c-tabla';
  tabla.color.multiply(TABLA);
  cuarto.traverse((o) => {
    if (o instanceof THREE.Mesh) o.material = o.material.name === tabla.name ? tabla : (crudos.get(o.material.name) ?? o.material);
  });
  vestirPalacio(cuarto, luz, cielo, copias);
  // En alta, las dos caras de cada paño van casi pegadas: que se vea solo la de este lado. En la normal costaría seis programas más,
  // y lleva una sola hoja (`coser`, en blender/cuarto.py).
  if (alta) cuarto.getObjectByName('telas-cuarto')!.traverse((o) => o instanceof THREE.Mesh && (o.material.side = THREE.FrontSide));
  cuarto.traverse((o) => o.layers.enable(CAPA_CUARTO));
}

/** Los colores del despacho que son del palacio, teñidos: la misma cuenta que `tenidos`, en blender/despacho.py. */
const TINTES: [nombre: string, de: string, tinte: [number, number, number]][] = [
  ['c-miel', 'madera', [3, 2.4, 1.6]],
  ['c-suelo', 'madera', [1.36, 1.2, 0.96]],
  ['c-enlucido', 'revoque', [1.25, 1.12, 0.9]],
];
/** Lo que se suma al suelo, para que sus tablas queden calmadas. */
const SUMAN: Record<string, [number, number, number]> = { 'c-suelo': [0.17, 0.105, 0.052] };

/** El despacho de Shen: igual que el cuarto, pero con los materiales del palacio y los dibujos que comparte con el de Yun. */
function vestirDespacho(despacho: THREE.Object3D, crudos: Map<string, THREE.Material>, luz: THREE.Texture, cielo: Cielo, copias: Copias) {
  despacho.name = 'despacho-shen';
  const tenidos = new Map(
    TINTES.map(([nombre, de, tinte]) => {
      const mat = (crudos.get(de) as THREE.MeshStandardMaterial).clone();
      mat.name = nombre;
      mat.color.multiply(new THREE.Color().setRGB(...tinte));
      return [nombre, mat as THREE.Material];
    }),
  );
  despacho.traverse((o) => {
    if (o instanceof THREE.Mesh) o.material = tenidos.get(o.material.name) ?? crudos.get(o.material.name) ?? o.material;
  });
  vestirPalacio(despacho, luz, cielo, copias);
  despacho.traverse((o) => o.layers.enable(CAPA_CUARTO));
}

const cajaDespacho = new THREE.Box3(new THREE.Vector3(DESPACHO.x0, DESPACHO.y0, DESPACHO.z0), new THREE.Vector3(DESPACHO.x1, DESPACHO.y1, DESPACHO.z1));
const cajaCuarto = new THREE.Box3(new THREE.Vector3(CUARTO.x0, CUARTO.y0, CUARTO.z0), new THREE.Vector3(CUARTO.x1, CUARTO.y1, CUARTO.z1));
/** Desde más lejos, o desde arriba, por su celosía no se distingue lo que hay dentro. */
const CUARTO_LEJOS = 18;

/** Desde más lejos, por una puerta no se distinguen los muebles del salón. */
const MUEBLES_LEJOS = 20;
const cajaSalon = new THREE.Box3(new THREE.Vector3(SALON.x0, SALON.y0 - 1, SALON.z0), new THREE.Vector3(SALON.x1, SALON_ALTO.cumbre, SALON.z1));
const enSuMitad = new THREE.Vector3();

/** Los muebles de cada mitad solo se dibujan cerca de su salón: son muchos y casi siempre están tapados. */
export function guardarMuebles(escena: THREE.Scene, camara: THREE.Vector3, ella: THREE.Vector3) {
  const cuarto = escena.getObjectByName('cuarto-yun');
  const seVe = dentro(ella) || (camara.y < CUARTO.y1 && camara.z > CUARTO.z0 && cajaCuarto.distanceToPoint(camara) < CUARTO_LEJOS);
  for (const cual of ADORNOS_CUARTO) {
    const suyo = cuarto?.getObjectByName(cual);
    if (suyo) suyo.visible = seVe;
  }
  const despacho = escena.getObjectByName('despacho-shen');
  const seVeElDespacho = dentroDelDespacho(ella) || (camara.y > DESPACHO.y0 - 1 && cajaDespacho.distanceToPoint(camara) < CUARTO_LEJOS);
  for (const cual of ADORNOS_DESPACHO) {
    const suyo = despacho?.getObjectByName(cual);
    if (suyo) suyo.visible = seVeElDespacho;
  }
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
