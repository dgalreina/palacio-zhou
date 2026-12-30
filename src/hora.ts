import * as THREE from 'three/webgpu';
import { atan, float, mix, smoothstep, texture, uniform, vec2, vec3, vec4 } from 'three/tsl';
import horas from './horas.json';
import { conLuna, delDia, DIA, lunaEn, PRISA, solEn } from './momentos';

// La luz de cada momento del día. Los datos de cada hora están en src/horas.json, que también lee blender/palacio.py; aquí se pasa
// de unos a otros según el reloj (src/momentos.ts).

export type Clave = keyof typeof horas;
type Datos = (typeof horas)['noche'];

/** En qué minuto la luz es justo la de cada una. */
const CLAVES: [number, Clave][] = [[5, 'manana'], [17, 'mediodia'], [28.5, 'tarde'], [36, 'atardecer'], [41.5, 'crepusculo'], [46, 'noche'], [55, 'noche'], [58.6, 'alba']];
/** Las que tienen mapa de luz calculado, y cuándo se ve cada uno. */
const MAPAS: [number, ConMapa][] = [[4, 'manana'], [26, 'tarde'], [36, 'atardecer'], [44.5, 'noche'], [56, 'noche']];
export type ConMapa = 'manana' | 'tarde' | 'atardecer' | 'noche';

/** Entre qué dos está un minuto, y cuánto le queda para la segunda. El día da la vuelta. */
function entre<T>(lista: [number, T][], m: number): [T, T, number] {
  let i = lista.findLastIndex(([cuando]) => cuando <= m);
  if (i < 0) [i, m] = [lista.length - 1, m + DIA];
  const [desde, a] = lista[i];
  const [cuando, b] = lista[(i + 1) % lista.length];
  const hasta = i + 1 < lista.length ? cuando : cuando + DIA;
  return [a, b, (m - desde) / (hasta - desde)];
}

function mezclar<T>(a: T, b: T, t: number): T {
  if (typeof a === 'number') return (a + ((b as number) - a) * t) as T;
  if (Array.isArray(a)) return a.map((x, i) => mezclar(x, (b as unknown[])[i], t)) as T;
  if (a && typeof a === 'object') return Object.fromEntries(Object.entries(a).map(([k, v]) => [k, mezclar(v, (b as Record<string, unknown>)[k], t)])) as T;
  return a;
}

/** Los datos de ahora mismo. */
export let HORA: Datos;
/** De dónde viene la luz que hace sombra: el sol o, de noche, la luna. */
export const LUZ = new THREE.Vector3();
/** Lo fuerte que es, de 0 a su máximo: se apaga al llegar al horizonte. */
export let brilla = 1;

const color = () => uniform(new THREE.Vector3());
/** Lo mismo para los programas de la gráfica. */
export const U = {
  luz: color(),
  sol: color(),
  luna: color(),
  rebote: color(),
  humo: color(),
  rio: color(),
  aire: color(),
  rayos: color(),
  /** Sombras pintadas de la ciudad, de 0 a 1. */
  sombras: uniform(1),
  /** Lo mismo que `brilla`. */
  brilla: uniform(1),
  /** De 0, de día, a 1, noche cerrada. */
  noche: uniform(0),
  /** Lo que arden las antorchas del patio. */
  fuego: uniform(0),
  palidez: uniform(0),
  montes: { sombra: color(), luz: color(), alta: color(), baja: color() },
};
const cielo = {
  cenit: color(), medio: color(), bajo: color(), halo: color(), halos: uniform(new THREE.Vector2()), luna: color(), nubes: color(), densas: uniform(0),
  colinas: [color(), color(), color()], bruma: uniform(0), suelo: color(), fuerza: uniform(1), corren: uniform(0),
};
/** Qué dos mapas de luz se ven, cuánto de cada uno y lo que vale su blanco. */
const mapas = { mezcla: uniform(0), blancoA: uniform(1), blancoB: uniform(1) };

const poner = (u: { value: THREE.Vector3 }, c: number[]) => u.value.fromArray(c);
/** Sube de 0 a 1 entre `a` y `b`. */
const sube = THREE.MathUtils.smoothstep;

/** Pone la luz de ese minuto del día. */
export function ponerHora(minuto: number) {
  const m = delDia(minuto);
  const [a, b, t] = entre(CLAVES, m);
  HORA = mezclar(horas[a] as Datos, horas[b] as Datos, t);
  const sol = solEn(m);
  const luna = lunaEn(m);
  const deLuna = conLuna(m);
  const { altura, hacia } = deLuna ? luna : sol;
  // Rasante del todo, la sombra no acabaría nunca: se queda a cuatro grados mientras se apaga.
  LUZ.fromArray(hacia);
  const minimo = Math.sin((4 * Math.PI) / 180);
  if (LUZ.y < minimo) LUZ.setY(0).normalize().multiplyScalar(Math.sqrt(1 - minimo ** 2)).setY(minimo);
  brilla = deLuna ? sube(m, 42, 46) * (1 - sube(m, 55, 58)) : sube(altura, 0.2, 5);
  U.brilla.value = brilla;
  poner(U.luz, LUZ.toArray());
  poner(U.sol, sol.hacia);
  poner(U.luna, luna.hacia);
  for (const cual of ['rebote', 'humo', 'rio'] as const) poner(U[cual], HORA[cual]);
  U.aire.value.fromArray(HORA.aire.color).multiplyScalar(HORA.aire.fuerza);
  U.rayos.value.fromArray(HORA.rayos.color).multiplyScalar(HORA.rayos.aire * brilla);
  for (const cual of ['sombra', 'luz', 'alta', 'baja'] as const) poner(U.montes[cual], HORA.montes[cual]);
  U.sombras.value = Math.min(1, (HORA.fuerza * brilla) / 3);
  U.noche.value = sube(m, 41, 45) * (1 - sube(m, 56, 59.5));
  U.fuego.value = sube(m, 39.5, 41) * (1 - sube(m, 58.5, 59.8));
  U.palidez.value = HORA.palidez;
  const p = HORA.panorama;
  for (const cual of ['cenit', 'medio', 'bajo', 'luna', 'nubes', 'suelo'] as const) poner(cielo[cual], p[cual]);
  // El halo de la noche es el de la luna, que va aparte: el del sol se apaga con él bajo el horizonte.
  cielo.halo.value.fromArray(p.halo).multiplyScalar(1 - sube(-sol.altura, 5, 13));
  cielo.halos.value.set(p.ancho, p.disco);
  p.colinas.forEach((c, i) => poner(cielo.colinas[i], c));
  cielo.densas.value = p.densas;
  cielo.bruma.value = p.bruma;
  cielo.fuerza.value = HORA.cielo;
  cielo.corren.value = minuto / DIA / 3 / PRISA; // Las nubes no llevan prisa.
  const [ma, mb, mt] = entre(MAPAS, m);
  mapas.mezcla.value = mt;
  mapas.blancoA.value = horas[ma].mapa;
  mapas.blancoB.value = horas[mb].mapa;
  [deAhora.a, deAhora.b] = [ma, mb];
}

// --- La luz que rebota, ya calculada -----------------------------------------------------

type Suyos = Record<ConMapa, THREE.Texture>;
/** Los mapas de cada palacio. La clave es el de la tarde, que es el que llevan puesto sus materiales. */
const alumbrados = new Map<THREE.Texture, Suyos>();
/** Entre qué dos horas se está. */
const deAhora: { a: ConMapa; b: ConMapa } = { a: 'tarde', b: 'noche' };
/**
 * El mapa de una de esas dos horas, el del palacio de lo que se esté dibujando. Se mira en cada objeto: dos materiales iguales de dos
 * palacios comparten programa, y con el mapa puesto fijo en él, uno se alumbraba con la luz del otro.
 */
const suMapa = (cual: 'a' | 'b', primero: THREE.Texture) =>
  texture(primero).onObjectUpdate(({ material }) => {
    const mapa = (material as THREE.MeshStandardMaterial | null)?.lightMap;
    return (mapa && alumbrados.get(mapa)?.[deAhora[cual]]) ?? undefined;
  }) as unknown as THREE.TextureNode;
let nodos: { a: THREE.TextureNode; b: THREE.TextureNode } | undefined;

/** Da a un palacio sus mapas de luz. Devuelve el que hay que poner en los materiales. */
export function alumbrar(suyos: Suyos) {
  alumbrados.set(suyos.tarde, suyos);
  // Todos usan los segundos puntos de dibujo, y `texture` lo sabe por su canal.
  nodos ??= { a: suMapa('a', suyos.tarde), b: suMapa('b', suyos.noche) };
  return suyos.tarde;
}

let vistos = '';
let roces = 0;
/**
 * Al cambiar de mapas. Three.js no vuelve a mirar los materiales sencillos mientras no cambie nada suyo, y seguirían con el mapa de antes
 * (al empezar, con el que hubiera al prepararlos): se les roza la fuerza, lo justo para que se entere.
 */
export function repasarMapas(escena: THREE.Object3D) {
  if (vistos === (vistos = deAhora.a + deAhora.b)) return;
  const fuerza = 1 - (++roces % 100) * 1e-5;
  escena.traverse((o) => {
    if (o instanceof THREE.Mesh) for (const m of [o.material].flat() as THREE.MeshStandardMaterial[]) if (m.lightMap) m.lightMapIntensity = fuerza;
  });
}

// Three.js solo mira un mapa de luz. Se le enseña a mezclar los dos de ahora, en todos los materiales que llevan uno.
const deSerie = THREE.NodeMaterial.prototype.setupLightMap;
THREE.NodeMaterial.prototype.setupLightMap = function (builder) {
  const mapa = (builder.material as THREE.MeshStandardMaterial).lightMap;
  if (nodos && mapa && alumbrados.has(mapa)) {
    // Blender guarda luz reflejada (E/π) y Three.js espera la recibida (E).
    this.lightMapNode = mix(nodos.a.rgb.mul(mapas.blancoA), nodos.b.rgb.mul(mapas.blancoB), mapas.mezcla).mul(Math.PI) as unknown as THREE.Node;
  }
  return deSerie.call(this, builder);
};

// --- El cielo ----------------------------------------------------------------------------

/**
 * El cielo hacia donde mire `d`: la misma cuenta que `cielo`, en blender/palacio.py. `velo` trae las nubes en rojo, las colinas del
 * horizonte en verde y, en azul, cuál de las tres es. `astros`: con el disco del sol, que solo se quiere ver, no que alumbre otra vez.
 */
export function pintarCielo(velo: THREE.Texture, d: THREE.Node<'vec3'>, astros: boolean) {
  const pi = Math.PI;
  const alto = d.y.clamp(-1, 1).asin();
  const sitio = vec2(atan(d.z, d.x).div(2 * pi).add(0.5), alto.div(pi).add(0.5)).toVar();
  // Sin niveles: en la costura, donde el rumbo salta de un lado a otro, saldría una raya.
  const lee = (en: THREE.Node<'vec2'>) => texture(velo, en).level(float(0));
  const sube = d.y.clamp(0, 1).toVar();
  let c: THREE.Node<'vec3'> = cielo.cenit.add(cielo.medio.sub(cielo.cenit).mul(sube.mul(-3.2).exp())).add(cielo.bajo.sub(cielo.medio).mul(sube.mul(-9).exp()));
  const sol = d.dot(U.sol).clamp().toVar();
  const luna = d.dot(U.luna).clamp().toVar();
  c = c.add(cielo.halo.mul(sol.pow(8).mul(cielo.halos.x).add(sol.pow(90).mul(cielo.halos.y))));
  c = c.add(cielo.luna.mul(luna.pow(8).mul(0.05).add(luna.pow(90).mul(0.1))));
  const nubes = lee(sitio.add(vec2(cielo.corren, 0))).r.mul(cielo.densas).toVar();
  c = mix(c.min(1), cielo.nubes.mul(sol.max(luna.mul(U.noche)).mul(0.5).add(0.85)), nubes);
  if (astros) c = c.add(cielo.halo.mul(vec3(3, 3.6, 3.4)).mul(smoothstep(0.99988, 0.99993, sol)).mul(nubes.mul(-0.7).add(1)));
  const colinas = lee(sitio).toVar();
  const cual = colinas.b.mul(2).toVar();
  const tinte = mix(mix(cielo.colinas[0], cielo.colinas[1], cual.clamp()), cielo.colinas[2], cual.sub(1).clamp());
  const cima = mix(mix(float(7.5), float(4.8), cual.clamp()), float(2.6), cual.sub(1).clamp());
  const bruma = float(1).sub(alto.mul(180 / pi).div(cima)).clamp().mul(cielo.bruma);
  c = mix(c, mix(tinte, cielo.bajo.mul(0.92), bruma), colinas.g);
  c = mix(c, cielo.suelo, d.y.mul(-25).clamp());
  return vec4(c.mul(cielo.fuerza), 1);
}

/** Solo en desarrollo, `?hora=` dice en qué minuto del día se empieza, o en qué luz. */
export const pedida = import.meta.env.DEV ? new URLSearchParams(location.search).get('hora') : null;
const NOMBRES: Record<string, number> = { ...Object.fromEntries(CLAVES.map(([m, c]) => [c, m])), noche: 47 };
/** La primera partida empieza por la mañana, recién salido el sol. */
export const EMPIEZA_EL_DIA = 2.5;
export const EMPIEZA = pedida ? (NOMBRES[pedida] ?? Number(pedida)) : EMPIEZA_EL_DIA;
ponerHora(EMPIEZA);
