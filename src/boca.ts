import * as THREE from 'three/webgpu';
import { attribute, mix, texture, vec3 } from 'three/tsl';

/**
 * La boca de quien habla: su modelo la trae cerrada pero hueca, con los labios sueltos. Aquí se calcula, sobre
 * su propia malla, cuánto arrastra la mandíbula a cada punto de la piel. Medidas en metros de la cara del príncipe:
 * las de cada cual están en `CARAS`, y salen de la línea «BOCA» que escribe su programa de Blender.
 */
const LABIOS = { y: 1.6095, z: 0.152, comisura: 0.0205, curva: 15 };
const BISAGRA = { y: 1.635, z: 0.045 };
/** Giro de la mandíbula con la boca abierta del todo, en radianes: un centímetro entre los labios. */
const GIRO = 0.1;
/** Entre estas alturas la piel cede; por encima (nariz) y por debajo (cuello) no se mueve. */
const NARIZ = 1.622;
const CUELLO = 1.525;
const VUELTAS = 350;
/** Lo oscuro de la garganta y el color de los dientes, que casi no reciben luz. */
const GARGANTA = [0.13, 0.035, 0.03] as const;
const DIENTES = [0.5, 0.46, 0.39] as const;
/** Metros que sube el labio de arriba, con la boca abierta, a quien habla abriéndola de verdad: así enseña los dientes. */
const SUBE_LABIO = 0.0019;

/**
 * Las demás caras se miden llevándolas a la suya: lo que hay que subir y adelantar la rendija de los labios, y cuánto
 * se estrecha la boca. La de Shen sale de blender/funcionario.py
 * y las de los porteadores, de blender/porteador.py, salvo `adelanta`: si se queda corto, el hueco de la boca se sale por la comisura y tiñe de rojo la barbilla.
 */
interface Cara {
  sube: number;
  adelanta: number;
  estrecha: number;
  /** Lo que se ensancha la fila de dientes para llegar a sus comisuras. */
  dientes?: number;
  /** Si la piel de los labios mira de frente, ahí acaba el hueco: en una barbilla metida, si no, se escapaba y la teñía de rojo. */
  cerrada?: boolean;
  /** Vueltas de más que se alisa lo que cede la barbilla: en una cara redonda, donde acaba el mentón se le hacían dos esquinas. */
  alisa?: number;
}
const DAN: Cara = { sube: 0, adelanta: 0, estrecha: 1 };
const CARAS: Record<string, Cara> = { principe: { sube: 0.0018, adelanta: -0.0145, estrecha: 0.878, dientes: 1.26, cerrada: true }, funcionario: { sube: 0.0446, adelanta: 0.0135, estrecha: 0.9 }, douzi: { sube: 0.1629, adelanta: -0.0045, estrecha: 0.849 }, shitou: { sube: 0.0328, adelanta: -0.005, estrecha: 0.885 }, miying: { sube: 0.0941, adelanta: 0.0135, estrecha: 1.222, cerrada: true, alisa: 60 } };

type Puntos = Pick<THREE.BufferAttribute, 'count' | 'getX' | 'getY' | 'getZ'>;
function llevar(g: THREE.BufferGeometry, { sube, adelanta, estrecha }: Cara): Puntos {
  const p = g.attributes.position!;
  return { count: p.count, getX: (i) => p.getX(i) * estrecha, getY: (i) => p.getY(i) + sube, getZ: (i) => p.getZ(i) + adelanta };
}

/** En este orden van las formas. */
export const FORMAS = { abre: 0, redonda: 1, cejas: 2 } as const;

const campana = (d: number, ancho: number) => Math.exp(-((d / ancho) ** 2));

/** Vecinos de cada punto, con las costuras de la textura cosidas pero los labios separados, aunque se toquen. */
function vecindad(g: THREE.BufferGeometry, p: Puntos, dentro: (i: number) => boolean) {
  const n = g.attributes.normal!;
  const sitios = new Map<string, number[]>();
  const igual = new Int32Array(p.count).fill(-1);
  for (let i = 0; i < p.count; i++) {
    if (!dentro(i)) continue;
    const clave = [p.getX(i), p.getY(i), p.getZ(i)].map((c) => Math.round(c * 2e4)).join();
    const otros = sitios.get(clave) ?? [];
    const gemelo = otros.find((j) => n.getX(i) * n.getX(j) + n.getY(i) * n.getY(j) + n.getZ(i) * n.getZ(j) > 0.3);
    igual[i] = gemelo ?? i;
    if (gemelo === undefined) sitios.set(clave, [...otros, i]);
  }
  const vecinos = new Map<number, Set<number>>();
  const unir = (a: number, b: number) => {
    if (a < 0 || b < 0 || a === b) return;
    vecinos.get(a)?.add(b) ?? vecinos.set(a, new Set([b]));
  };
  const indice = g.index!;
  for (let k = 0; k < indice.count; k += 3) {
    const t = [0, 1, 2].map((q) => igual[indice.getX(k + q)]!);
    for (let q = 0; q < 3; q++) {
      unir(t[q]!, t[(q + 1) % 3]!);
      unir(t[(q + 1) % 3]!, t[q]!);
    }
  }
  return { igual, vecinos: new Map([...vecinos].map(([i, v]) => [i, [...v]])) };
}

/** Cuánto sigue cada punto a la mandíbula (de 0 a 1) y cuáles quedan por dentro de la boca. */
function medir(g: THREE.BufferGeometry, p: Puntos, cerrada = false, alisa = 0) {
  const n = g.attributes.normal!;
  const { igual, vecinos } = vecindad(g, p, (i) => p.getY(i) > 1.5 && p.getY(i) < 1.68 && p.getZ(i) > -0.03);
  // El hueco: desde el fondo hacia delante, sin pasar de la línea de los labios.
  const hueco = new Set<number>();
  const pendientes = [...vecinos.keys()].filter((i) => Math.abs(p.getX(i)) < 0.02 && p.getY(i) > 1.585 && p.getY(i) < 1.63 && p.getZ(i) > 0.04 && p.getZ(i) < 0.12);
  const linea = (i: number) => LABIOS.z - LABIOS.curva * p.getX(i) ** 2;
  // Más allá de las comisuras ya no hay rendija: la pared de dentro y la mejilla se separan por aquí.
  const fuera = (i: number) => {
    const x = Math.abs(p.getX(i));
    if (cerrada && p.getZ(i) > 0.128 && n.getZ(i) > 0.3) return true;
    return p.getZ(i) > (x < LABIOS.comisura ? linea(i) - 0.0004 : 0.1445 - 1.2 * (x - LABIOS.comisura)) || x > 0.05;
  };
  while (pendientes.length) {
    const i = pendientes.pop()!;
    if (hueco.has(i) || fuera(i)) continue;
    hueco.add(i);
    pendientes.push(...vecinos.get(i)!);
  }
  // El mentón sigue entero a la mandíbula, la nariz y el cuello nada, y lo de en medio se reparte solo.
  const sigue = new Float32Array(p.count);
  const libres: number[] = [];
  for (const i of vecinos.keys()) {
    const [x, y, z] = [Math.abs(p.getX(i)), p.getY(i), p.getZ(i)];
    const suelo = hueco.has(i) && x < 0.02 && y < 1.597 && z > 0.05;
    const menton = !hueco.has(i) && x < 0.017 && y > 1.562 && y < 1.6 && z > 0.13;
    if (suelo || menton) sigue[i] = 1;
    else if (y < NARIZ && y > CUELLO && z > -0.02) libres.push(i);
  }
  for (let vuelta = 0; vuelta < VUELTAS; vuelta++) {
    for (const i of libres) {
      const suyos = vecinos.get(i)!;
      let suma = 0;
      for (const j of suyos) suma += sigue[j]!;
      sigue[i]! += 1.85 * (suma / suyos.length - sigue[i]!);
    }
  }
  // Bajo el labio, y sin tocar la boca.
  const blandos = alisa ? [...vecinos.keys()].filter((i) => !hueco.has(i) && p.getY(i) < 1.6 && p.getY(i) > CUELLO && p.getZ(i) > 0) : [];
  for (let vuelta = 0; vuelta < alisa; vuelta++) {
    for (const i of blandos) {
      const suyos = vecinos.get(i)!;
      let suma = 0;
      for (const j of suyos) suma += sigue[j]!;
      sigue[i]! += 0.8 * THREE.MathUtils.smoothstep(1.6 - p.getY(i), 0, 0.012) * (suma / suyos.length - sigue[i]!);
    }
  }
  const garganta = new Float32Array(p.count);
  for (const i of hueco) garganta[i] = THREE.MathUtils.smoothstep(linea(i) - p.getZ(i), 0, 0.0045);
  for (let i = 0; i < p.count; i++) {
    if (igual[i]! < 0) continue;
    sigue[i] = THREE.MathUtils.clamp(sigue[igual[i]!]!, 0, 1);
    garganta[i] = garganta[igual[i]!]!;
  }
  return { sigue, garganta, piel: [...vecinos.keys()].filter((i) => !hueco.has(i) && p.getZ(i) > 0.11 && p.getY(i) > 1.55 && p.getY(i) < 1.635 && Math.abs(p.getX(i)) < 0.045) };
}

/** Lo que se desplaza cada punto con cada forma. */
function deformar(malla: THREE.Mesh, p: Puntos, sigue: ArrayLike<number>, ceja: number, sube = 0) {
  const formas = [0, 1, 2].map(() => new Float32Array(p.count * 3));
  const [sen, cos] = [Math.sin(GIRO), Math.cos(GIRO) - 1];
  for (let i = 0; i < p.count; i++) {
    const [x, y, z] = [p.getX(i), p.getY(i), p.getZ(i)];
    if (y < 1.5 || z < -0.03) continue;
    const [dy, dz] = [y - BISAGRA.y, z - BISAGRA.z];
    const w = sigue[i]!;
    const arriba = z < 0.1 ? 0 : sube * (1 - w) * campana(x, 0.0155) * campana(y - LABIOS.y - 0.003, y > LABIOS.y + 0.003 ? 0.0085 : 0.005);
    formas[FORMAS.abre]!.set([0, w * (dy * cos - dz * sen) + arriba, w * (dz * cos + dy * sen) + arriba * 0.3], i * 3);
    if (z < 0.1) continue;
    const labio = campana(x, 0.03) * campana(y - LABIOS.y, 0.019);
    formas[FORMAS.redonda]!.set([-0.3 * x * labio, 0, 0.0045 * labio], i * 3);
    formas[FORMAS.cejas]!.set([0, 0.0032 * campana(Math.abs(x) - 0.028, 0.024) * campana(y - ceja, 0.011), 0], i * 3);
  }
  malla.geometry.morphAttributes.position = formas.map((f) => new THREE.Float32BufferAttribute(f, 3));
  malla.geometry.morphTargetsRelative = true;
  malla.updateMorphTargets();
}

/** La lengua, tumbada detrás de los dientes de abajo: sin ella, la boca muy abierta era un agujero negro. */
function lengua(puntos: number[], colores: number[], caras: number[], { sube, adelanta, estrecha }: Cara) {
  const [columnas, filas, desde] = [12, 8, puntos.length / 3];
  for (let f = 0; f <= filas; f++) {
    for (let c = 0; c <= columnas; c++) {
      const [s, v] = [(c / columnas) * 2 - 1, f / filas];
      // La punta es redonda y cae; el lomo sube hacia el fondo, con un surco en medio.
      const ancho = 0.0125 * Math.sqrt(1 - (1 - Math.min(1, v * 2.2)) ** 2 * 0.75);
      const alto = 1.6015 + 0.0045 * v - 0.0045 * s * s - 0.004 * (1 - Math.min(1, v * 4)) ** 2 - 0.0008 * campana(s, 0.16);
      puntos.push((s * ancho) / estrecha, alto - sube, 0.1375 - 0.032 * v - 0.004 * s * s - adelanta);
      const claro = 1 - 0.75 * v;
      colores.push(1.5 * claro, 0.5 * claro, 0.38 * claro);
      if (f && c) {
        const a = desde + f * (columnas + 1) + c;
        caras.push(a - columnas - 2, a - 1, a, a - columnas - 2, a, a - columnas - 1);
      }
    }
  }
}

/** Los dientes: una fila curva detrás del labio, que solo asoma al hablar. Los de abajo, más menudos y algo por detrás, bajan con la mandíbula. */
function dientes(cuerpo: THREE.SkinnedMesh, cabeza: number, { sube, adelanta, estrecha, dientes: llega = 1 }: Cara, deAbajo = false) {
  const ancho = (deAbajo ? 0.0155 : 0.0175) * llega;
  const [columnas, filas, piezas] = [64, 5, deAbajo ? 10 : 8];
  const puntos: number[] = [];
  const colores: number[] = [];
  const caras: number[] = [];
  for (let f = 0; f < filas; f++) {
    for (let c = 0; c <= columnas; c++) {
      const s = (c / columnas) * 2 - 1;
      const x = s * ancho;
      const enDiente = Math.abs((((c / columnas) * piezas) % 1) * 2 - 1);
      const junta = enDiente ** 6;
      const v = f / (filas - 1);
      const borde = deAbajo ? 1.6082 - 0.0005 * junta : 1.6052 + (0.0012 + 0.03 * (llega - 1)) * s * s + 0.0005 * junta;
      puntos.push(x / estrecha, THREE.MathUtils.lerp(deAbajo ? 1.594 : 1.62, borde, v) - sube, (deAbajo ? 0.1412 : 0.1448) - 16 * x * x - 0.0007 * junta - 0.0008 * v ** 4 - adelanta);
      const claro = (1 - 0.55 * junta) * (1 - 0.6 * s * s) * (0.55 + 0.45 * v);
      colores.push(claro, claro, claro);
      if (f && c) {
        const a = f * (columnas + 1) + c;
        caras.push(a - columnas - 2, a - 1, a, a - columnas - 2, a, a - columnas - 1);
      }
    }
  }
  if (deAbajo) lengua(puntos, colores, caras, { sube, adelanta, estrecha });
  const g = new THREE.BufferGeometry();
  const total = puntos.length / 3;
  g.setAttribute('position', new THREE.Float32BufferAttribute(puntos, 3));
  g.setAttribute('color', new THREE.Float32BufferAttribute(colores, 3));
  g.setAttribute('skinIndex', new THREE.Uint16BufferAttribute(Array.from({ length: total }, () => [cabeza, 0, 0, 0]).flat(), 4));
  g.setAttribute('skinWeight', new THREE.Float32BufferAttribute(Array.from({ length: total }, () => [1, 0, 0, 0]).flat(), 4));
  g.setIndex(caras);
  g.computeVertexNormals();
  if (deAbajo) {
    const [sen, cos] = [Math.sin(GIRO), Math.cos(GIRO) - 1];
    const baja = puntos.flatMap((_, k) => {
      if (k % 3) return [];
      const [dy, dz] = [puntos[k + 1]! + sube - BISAGRA.y, puntos[k + 2]! + adelanta - BISAGRA.z];
      return [0, dy * cos - dz * sen, dz * cos + dy * sen];
    });
    g.morphAttributes.position = [new THREE.Float32BufferAttribute(baja, 3)];
    g.morphTargetsRelative = true;
  }
  const material = new THREE.MeshStandardNodeMaterial({ color: new THREE.Color(...DIENTES), vertexColors: true, roughness: 0.32, side: THREE.DoubleSide });
  material.envNode = (cuerpo.material as THREE.MeshStandardNodeMaterial).envNode;
  const malla = new THREE.SkinnedMesh(g, material);
  malla.name = 'dientes';
  malla.position.copy(cuerpo.position);
  malla.quaternion.copy(cuerpo.quaternion);
  malla.scale.copy(cuerpo.scale);
  malla.frustumCulled = false;
  malla.receiveShadow = true;
  cuerpo.parent!.add(malla);
  malla.bind(cuerpo.skeleton, cuerpo.bindMatrix);
  return malla;
}

function dejarCrecer(barba: THREE.Mesh, cara: Cara, p: Puntos, sigue: ArrayLike<number>, piel: readonly number[], ceja: number, sube: number) {
  const q = llevar(barba.geometry, cara);
  // Ordenada por alturas, basta mirar hacia arriba y hacia abajo hasta que la altura sola ya quede más lejos: con las barbas largas, mirar toda la piel tardaba más de un segundo.
  const orden = [...piel].sort((a, b) => p.getY(a) - p.getY(b));
  const [px, py, pz] = [p.getX, p.getY, p.getZ].map((lee) => Float64Array.from(orden, (j) => lee.call(p, j))) as [Float64Array, Float64Array, Float64Array];
  const suya = Float32Array.from({ length: q.count }, (_, i) => {
    const [x, y, z] = [q.getX(i), q.getY(i), q.getZ(i)];
    let desde = 0;
    for (let hasta = py.length; desde < hasta; ) {
      const medio = (desde + hasta) >> 1;
      if (py[medio]! < y) desde = medio + 1;
      else hasta = medio;
    }
    let cerca = Infinity;
    let cual = -1;
    const mira = (k: number) => {
      const alto = (py[k]! - y) ** 2;
      const d = (px[k]! - x) ** 2 + alto + (pz[k]! - z) ** 2;
      if (d < cerca) [cerca, cual] = [d, k];
      return alto < cerca;
    };
    for (let k = desde; k < py.length && mira(k); k++);
    for (let k = desde - 1; k >= 0 && mira(k); k--);
    return cual < 0 ? 0 : sigue[orden[cual]!]!;
  });
  deformar(barba, q, suya, ceja, sube);
}

/** La piel de alguien, cómo llevar su cara a la del príncipe y a qué altura tiene las cejas. */
export function medidasCara(modelo: THREE.Object3D) {
  let cuerpo: THREE.SkinnedMesh | undefined;
  let barba: THREE.Mesh | undefined;
  let ojos: THREE.Mesh | undefined;
  modelo.traverse((o) => {
    if (!(o instanceof THREE.Mesh)) return;
    const { name } = o.material as THREE.Material;
    if (/body$/.test(name)) cuerpo = o as THREE.SkinnedMesh;
    if (name === 'barba') barba = o;
    if (name === 'ojo') ojos = o;
  });
  if (!cuerpo || !ojos) return;
  const cara = CARAS[(cuerpo.material as THREE.Material).name.replace(/\.?body$/, '')] ?? DAN;
  ojos.geometry.computeBoundingBox();
  const ceja = ojos.geometry.boundingBox!.getCenter(new THREE.Vector3()).y + 0.024 + cara.sube;
  return { cuerpo, barba, cara, ceja };
}

/** Prepara la cara para hablar. Devuelve las mallas cuyas formas hay que mover. `suelta`: enseña los dientes, los de arriba y los de abajo. */
export function prepararBoca(modelo: THREE.Object3D, suelta = false): THREE.Mesh[] {
  const medidas = medidasCara(modelo);
  if (!medidas) return [];
  const { cuerpo, barba, cara, ceja } = medidas;
  const p = llevar(cuerpo.geometry, cara);
  const { sigue, garganta, piel } = medir(cuerpo.geometry, p, cara.cerrada, cara.alisa);
  const sube = suelta ? SUBE_LABIO : 0;
  deformar(cuerpo, p, sigue, ceja, sube);

  // Cada pelo de la barba, si la lleva, sigue al punto de piel que tiene más cerca.
  if (barba) dejarCrecer(barba, cara, p, sigue, piel, ceja, sube);

  cuerpo.geometry.setAttribute('garganta', new THREE.Float32BufferAttribute(garganta, 1));
  const material = cuerpo.material as THREE.MeshStandardNodeMaterial;
  material.colorNode = ((material.colorNode as THREE.Node<'vec4'> | null) ?? texture(material.map!)).mul(mix(vec3(1), vec3(...GARGANTA), attribute<'float'>('garganta', 'float')));
  const cabeza = cuerpo.skeleton.bones.findIndex((b) => b.name === 'mixamorigHead');
  dientes(cuerpo, cabeza, cara);
  return [cuerpo, ...(barba ? [barba] : []), ...(suelta ? [dientes(cuerpo, cabeza, cara, true)] : [])];
}
