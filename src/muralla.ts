import * as THREE from 'three/webgpu';
import { dado } from './azar';
import { TORRE } from './plano';
import { MURALLA, PUERTA, terreno } from './terreno.ts';

// La muralla de los palacios: tierra apisonada con tejadillo y una puerta de madera al sur y otra al norte. Usa los mismos
// materiales del palacio, así que no hay que preparar ninguno nuevo.

type Punto = [number, number, number];
type Cual = 'tapial' | 'canal' | 'cobija' | 'laca' | 'madera' | 'bronce';

/** Lo que mide cada dibujo, en metros: como en blender/palacio.py. */
const PASO = { tapial: 2.4, largo: 3.4, laca: 1.2, madera: 1.3, bronce: 1 };
/** De una hilera de tejas a la siguiente, y el radio de la teja de encima. */
const HILERA = 0.29;
const TEJA = 0.082;
/** Lo que se estrecha el muro hacia arriba, y lo que vuela su tejadillo. */
const TALUD = 0.32;
const VUELO = 0.28;
/** Metros del centro de la puerta al eje sobre el que gira cada hoja: abierta, no se mete en el marco. */
const GOZNE = PUERTA - 0.26;
/** Tramos en que se parte, para no dibujar los que no se ven. */
const TRAMO = 95;

/** Junta caras por material. */
class Obra {
  private readonly caras = new Map<Cual, { puntos: number[]; normales: number[]; uvs: number[] }>();

  /** Una cara de cuatro puntos, que se ve por el lado de `hacia`. */
  cara(cual: Cual, p: [Punto, Punto, Punto, Punto], uvs: [number, number][], hacia: Punto) {
    const [a, b, c, d] = p.map((q) => new THREE.Vector3(...q));
    const normal = b.clone().sub(a).cross(c.clone().sub(a));
    if (normal.lengthSq() < 1e-9) normal.copy(c).sub(a).cross(d.clone().sub(a));
    normal.normalize();
    const derecho = normal.dot(new THREE.Vector3(...hacia)) >= 0;
    if (!derecho) normal.negate();
    if (!this.caras.has(cual)) this.caras.set(cual, { puntos: [], normales: [], uvs: [] });
    const suya = this.caras.get(cual)!;
    for (const i of derecho ? [0, 1, 2, 0, 2, 3] : [0, 2, 1, 0, 3, 2]) {
      suya.puntos.push(...p[i]);
      suya.normales.push(normal.x, normal.y, normal.z);
      suya.uvs.push(...uvs[i]);
    }
  }

  /** Caja de tablas o de bronce. */
  caja(cual: 'laca' | 'madera' | 'bronce', [x0, x1]: [number, number], [y0, y1]: [number, number], [z0, z1]: [number, number]) {
    const s = PASO[cual];
    // La veta sigue el lado largo.
    const uv = (a: number, b: number, tumbada: boolean): [number, number] => (tumbada ? [b / s, a / s] : [a / s, b / s]);
    const echada = x1 - x0 > y1 - y0;
    for (const [z, n] of [[z0, -1], [z1, 1]] as const) this.cara(cual, [[x0, y0, z], [x1, y0, z], [x1, y1, z], [x0, y1, z]], [uv(x0, y0, echada), uv(x1, y0, echada), uv(x1, y1, echada), uv(x0, y1, echada)], [0, 0, n]);
    for (const [x, n] of [[x0, -1], [x1, 1]] as const) this.cara(cual, [[x, y0, z0], [x, y0, z1], [x, y1, z1], [x, y1, z0]], [uv(z0, y0, false), uv(z1, y0, false), uv(z1, y1, false), uv(z0, y1, false)], [n, 0, 0]);
    for (const [y, n] of [[y0, -1], [y1, 1]] as const) this.cara(cual, [[x0, y, z0], [x1, y, z0], [x1, y, z1], [x0, y, z1]], [uv(x0, z0, true), uv(x1, z0, true), uv(x1, z1, true), uv(x0, z1, true)], [0, n, 0]);
  }

  /**
   * Un faldón de tejas: `alero` va de punta a punta, `dentro` es lo que avanza hasta la cumbrera, y `quita`, lo que se
   * acorta la cumbrera por cada lado.
   */
  tejas(alero: [Punto, Punto], dentro: [number, number], sube: number, quita = 0) {
    const [a, b] = alero.map((q) => new THREE.Vector3(...q));
    const largo = a.distanceTo(b);
    const d = b.clone().sub(a).divideScalar(largo);
    const cuesta = new THREE.Vector3(dentro[0], sube, dentro[1]);
    const fondo = cuesta.length();
    const en = (s: number, t: number, h = 0): Punto => {
      const p = a.clone().addScaledVector(d, s).addScaledVector(cuesta, t);
      return [p.x, p.y + h, p.z];
    };
    const v = fondo / 1.4;
    this.cara('canal', [en(0, 0), en(largo, 0), en(largo - quita, 1), en(quita, 1)], [[0, 0], [largo / (4 * HILERA), 0], [(largo - quita) / (4 * HILERA), v], [quita / (4 * HILERA), v]], [0, 1, 0]);
    const n = Math.floor(largo / HILERA);
    for (let k = 0; k < n; k++) {
      const s = (k + 0.5) * (largo / n);
      const tope = quita ? Math.min(1, s / quita, (largo - s) / quita) : 1;
      if (tope * fondo < 0.12) continue;
      const u = (k * 3) % 4;
      const w = ((k * 5) % 4) / 4;
      const corte = [[-1, 0], [-0.55, 0.8], [0.55, 0.8], [1, 0]].map(([x, h]) => [x * TEJA, h * TEJA]);
      for (let q = 0; q < 3; q++) {
        const [[x0, h0], [x1, h1]] = [corte[q], corte[q + 1]];
        const [u0, u1] = [(u + 0.02 + 0.32 * q) / 4, (u + 0.34 + 0.32 * q) / 4];
        this.cara('cobija', [en(s + x0, 0, h0), en(s + x1, 0, h1), en(s + x1, tope, h1), en(s + x0, tope, h0)], [[u0, w], [u1, w], [u1, w + tope * v], [u0, w + tope * v]], [d.x * (q - 1), 1, d.z * (q - 1)]);
      }
      // La boca de la teja, que se ve desde abajo.
      this.cara('cobija', corte.map(([x, h]) => en(s + x, 0, h)) as [Punto, Punto, Punto, Punto], [[u / 4, w], [(u + 0.3) / 4, w], [(u + 0.6) / 4, w], [(u + 0.9) / 4, w]], [-dentro[0], 0, -dentro[1]]);
    }
  }

  mallas(materiales: Record<Cual, THREE.Material>, luz: [number, number]) {
    return [...this.caras].map(([cual, { puntos, normales, uvs }]) => {
      const forma = new THREE.BufferGeometry();
      forma.setAttribute('position', new THREE.Float32BufferAttribute(puntos, 3));
      forma.setAttribute('normal', new THREE.Float32BufferAttribute(normales, 3));
      forma.setAttribute('uv', new THREE.Float32BufferAttribute(uvs, 2));
      // El tapial toma la luz del cielo de un punto del patio.
      if (cual === 'tapial') forma.setAttribute('uv1', new THREE.Float32BufferAttribute(Float32Array.from({ length: (puntos.length / 3) * 2 }, (_, i) => luz[i % 2]), 2));
      const cuantos = puntos.length / 3;
      forma.setIndex(new THREE.BufferAttribute(Uint32Array.from({ length: cuantos }, (_, i) => i), 1));
      const malla = new THREE.Mesh(forma, materiales[cual]);
      malla.name = `muralla-${cual}`;
      malla.receiveShadow = true;
      malla.castShadow = cual !== 'canal' && cual !== 'cobija';
      return malla;
    });
  }
}

/** Un tramo de muro de `a` a `b`, por su eje, con su tejadillo. `lado` es hacia dónde queda su cara de la derecha. */
function muro(obra: Obra, a: [number, number], b: [number, number]) {
  const { alto, medio } = MURALLA;
  const largo = Math.hypot(b[0] - a[0], b[1] - a[1]);
  const [dx, dz] = [(b[0] - a[0]) / largo, (b[1] - a[1]) / largo];
  const azar = dado(Math.round(a[0] * 7 + a[1] * 13));
  const trozos = Math.max(1, Math.round(largo / 4));
  const en = (s: number, fuera: number, y: number): Punto => [a[0] + dx * s - dz * fuera, y, a[1] + dz * s + dx * fuera];
  const suelo = (s: number) => terreno(a[0] + dx * s, a[1] + dz * s);
  const alturas = [0, 0.32, 0.68, 1];
  // Comido por la lluvia: cada junta entra o sale un poco.
  const comido = Array.from({ length: trozos + 1 }, () => [-1, 1].map(() => alturas.map(() => (azar() - 0.5) * 0.09)));
  for (let k = 0; k < trozos; k++) {
    const [s0, s1] = [(k * largo) / trozos, ((k + 1) * largo) / trozos];
    const [y0, y1] = [suelo(s0), suelo(s1)];
    [-1, 1].forEach((lado, l) => {
      const p = (s: number, y: number, i: number, junta: number): Punto => en(s, lado * (medio - TALUD * alturas[i] + comido[junta][l][i]), y + (i ? alto * alturas[i] : -0.6));
      const v = (y: number, i: number) => (y + alto * alturas[i]) / PASO.tapial;
      for (let i = 0; i < 3; i++) {
        obra.cara('tapial', [p(s0, y0, i, k), p(s1, y1, i, k + 1), p(s1, y1, i + 1, k + 1), p(s0, y0, i + 1, k)], [[s0 / PASO.largo, v(y0, i)], [s1 / PASO.largo, v(y1, i)], [s1 / PASO.largo, v(y1, i + 1)], [s0 / PASO.largo, v(y0, i + 1)]], [-dz * lado, 0.1, dx * lado]);
      }
    });
  }
  // El tejadillo va en tramos rectos, tan largos como deje el suelo.
  const vuela = medio - TALUD + VUELO;
  const pasos = Math.max(1, Math.round(largo / (Math.abs(suelo(0) - suelo(largo)) > 0.6 ? 4 : 32)));
  for (let k = 0; k < pasos; k++) {
    const [s0, s1] = [(k * largo) / pasos, ((k + 1) * largo) / pasos];
    const [y0, y1] = [suelo(s0) + alto, suelo(s1) + alto];
    for (const lado of [-1, 1]) obra.tejas([en(s0, lado * vuela, y0 - 0.02), en(s1, lado * vuela, y1 - 0.02)], [dz * lado * vuela, -dx * lado * vuela], 0.46);
    // Por debajo del vuelo, la tierra del muro.
    obra.cara('tapial', [en(s0, -vuela, y0 - 0.03), en(s1, -vuela, y1 - 0.03), en(s1, vuela, y1 - 0.03), en(s0, vuela, y0 - 0.03)], [[s0 / PASO.tapial, 0], [s1 / PASO.tapial, 0], [s1 / PASO.tapial, 0.9], [s0 / PASO.tapial, 0.9]], [0, -1, 0]);
  }
  // El lomo de la cumbrera.
  for (let k = 0; k < pasos; k++) {
    const [s0, s1] = [(k * largo) / pasos, ((k + 1) * largo) / pasos];
    const [y0, y1] = [suelo(s0) + alto + 0.44, suelo(s1) + alto + 0.44];
    lomo(obra, en(s0, 0, y0), en(s1, 0, y1));
  }
}

/** Una hilera de tejas gordas que tapa la junta de dos faldones. */
function lomo(obra: Obra, a: Punto, b: Punto, grueso = 0.13) {
  const d = new THREE.Vector3(...b).sub(new THREE.Vector3(...a));
  const largo = d.length();
  const lado = new THREE.Vector3(-d.z, 0, d.x).normalize();
  const corte = [[-1, -0.35], [-0.6, 0.85], [0.6, 0.85], [1, -0.35]].map(([x, h]) => [x * grueso, h * grueso]);
  const p = (q: Punto, [x, h]: number[]): Punto => [q[0] + lado.x * x, q[1] + h, q[2] + lado.z * x];
  for (let q = 0; q < 3; q++) {
    obra.cara('cobija', [p(a, corte[q]), p(b, corte[q]), p(b, corte[q + 1]), p(a, corte[q + 1])], [[(0.02 + 0.32 * q) / 4, 0], [(0.02 + 0.32 * q) / 4, largo / 1.4], [(0.34 + 0.32 * q) / 4, largo / 1.4], [(0.34 + 0.32 * q) / 4, 0]], [lado.x * (q - 1), 1, lado.z * (q - 1)]);
  }
}

/** Una puerta: dos machones de tierra, dos hojas de tablones con herrajes y, encima, un tejado a cuatro aguas. */
function puerta(obra: Obra, z: number, hojas: readonly Obra[]) {
  const y = terreno(0, z);
  const { ancho, medio, alto } = TORRE;
  const s = PASO.tapial;
  for (const lado of [-1, 1]) {
    const [cx, mx] = [lado * (PUERTA + ancho / 2), ancho / 2];
    const p = (x: number, w: number, h: number): Punto => {
      const f = 1 - 0.09 * h;
      return [cx + x * mx * f, y + (h ? alto : -0.6), z + w * medio * f];
    };
    for (const [[ax, aw], [bx, bw]] of [[[-1, 1], [1, 1]], [[1, -1], [-1, -1]], [[1, 1], [1, -1]], [[-1, -1], [-1, 1]]]) {
      const largo = Math.hypot((bx - ax) * mx, (bw - aw) * medio) / s;
      obra.cara('tapial', [p(ax, aw, 0), p(bx, bw, 0), p(bx, bw, 1), p(ax, aw, 1)], [[0, -0.6 / s], [largo, -0.6 / s], [largo, alto / s], [0, alto / s]], [(ax + bx) / 2, 0.05, (aw + bw) / 2]);
    }
    // El marco y una hoja, cerrada, medida desde su gozne.
    const hoja = hojas[lado > 0 ? 0 : 1]!;
    const [gx, gy] = [lado * GOZNE, terreno(0, z)];
    obra.caja('madera', [lado * PUERTA - 0.16, lado * PUERTA + 0.16], [y - 0.3, y + 4.2], [z - 0.3, z + 0.3]);
    const tablas = 5;
    for (let k = 0; k < tablas; k++) {
      const w = (PUERTA - 0.16) / tablas;
      const x = lado * (k + 0.5) * w;
      hoja.caja('laca', [x - w / 2 + 0.008 - gx, x + w / 2 - 0.008 - gx], [y - 0.1 - gy, y + 3.75 - gy], [-0.07, 0.07]);
    }
    for (const h of [0.55, 1.85, 3.15]) hoja.caja('bronce', [Math.min(0, lado * (PUERTA - 0.16)) + (lado > 0 ? 0.02 : 0) - gx, Math.max(0, lado * (PUERTA - 0.16)) - (lado < 0 ? 0.02 : 0) - gx], [y + h - 0.06 - gy, y + h + 0.06 - gy], [-0.095, 0.095]);
  }
  obra.caja('madera', [-PUERTA - 0.5, PUERTA + 0.5], [y + 3.75, y + 4.2], [z - 0.34, z + 0.34]);
  obra.caja('madera', [-PUERTA - 0.1, PUERTA + 0.1], [y + 4.2, y + alto], [z - 0.1, z + 0.1]);
  // Vigas sobre los machones, que llevan el tejado.
  const [bx, bz, bajo] = [PUERTA + ancho + 0.75, medio + 0.95, y + alto];
  for (const w of [-1, 0, 1]) obra.caja('madera', [-bx + 0.35, bx - 0.35], [bajo, bajo + 0.3], [z + w * (medio - 0.35) - 0.14, z + w * (medio - 0.35) + 0.14]);
  for (let x = -5; x <= 5; x += 1.25) obra.caja('madera', [x - 0.08, x + 0.08], [bajo + 0.3, bajo + 0.46], [z - bz + 0.12, z + bz - 0.12]);
  const [e, sube, quita] = [bajo + 0.46, 1.75, bz * 0.95];
  obra.caja('madera', [-bx, bx], [e, e + 0.05], [z - bz, z + bz]);
  const esquina = (a: number, b: number): Punto => [a * bx, e + 0.06, z + b * bz];
  obra.tejas([esquina(-1, 1), esquina(1, 1)], [0, -bz], sube, quita);
  obra.tejas([esquina(1, -1), esquina(-1, -1)], [0, bz], sube, quita);
  obra.tejas([esquina(1, 1), esquina(1, -1)], [-quita, 0], sube, bz);
  obra.tejas([esquina(-1, -1), esquina(-1, 1)], [quita, 0], sube, bz);
  const cima = (a: number): Punto => [a * (bx - quita), e + 0.1 + sube, z];
  lomo(obra, cima(-1), cima(1), 0.2);
  for (const a of [-1, 1]) for (const b of [-1, 1]) lomo(obra, [a * bx, e + 0.1, z + b * bz], cima(a), 0.13);
}

/** `palacio`, ya vestido: de él salen los materiales y la luz. */
export function crearMuralla(palacio: THREE.Object3D) {
  const de = (grupo: string, material: string) => {
    let suyo: THREE.Material | undefined;
    palacio.getObjectByName(grupo)!.traverse((o) => {
      if (o instanceof THREE.Mesh && o.material.name === material) suyo = o.material;
    });
    if (!suyo) throw new Error(`El palacio no tiene ${material} en ${grupo}`);
    return suyo;
  };
  const materiales: Record<Cual, THREE.Material> = {
    tapial: de('terraza', 'tapial'),
    canal: de('exterior', 'canal'),
    cobija: de('exterior', 'cobija'),
    laca: de('exterior', 'laca'),
    madera: de('alero', 'madera'),
    bronce: de('alero', 'bronce'),
  };
  const luz = luzDelPatio(palacio.getObjectByName('patio') as THREE.Mesh);
  const { x0, x1, z0, z1 } = MURALLA;
  const grupo = new THREE.Group();
  grupo.name = 'muralla';
  const hueco = PUERTA + TORRE.ancho - 0.3;
  const lados: [[number, number], [number, number]][] = [
    [[x0, z1], [-hueco, z1]],
    [[hueco, z1], [x1, z1]],
    [[x1, z0], [hueco, z0]],
    [[-hueco, z0], [x0, z0]],
    [[x1, z1], [x1, 32]],
    [[x1, 32], [x1, z0]],
    [[x0, z0], [x0, 32]],
    [[x0, 32], [x0, z1]],
  ];
  for (const [a, b] of lados) {
    const n = Math.max(1, Math.round(Math.hypot(b[0] - a[0], b[1] - a[1]) / TRAMO));
    for (let k = 0; k < n; k++) {
      const en = (t: number): [number, number] => [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t];
      const obra = new Obra();
      muro(obra, en(k / n), en((k + 1) / n));
      grupo.add(...obra.mallas(materiales, luz));
    }
  }
  for (const z of [z0, z1]) {
    const obra = new Obra();
    const hojas = [new Obra(), new Obra()];
    puerta(obra, z, hojas);
    grupo.add(...obra.mallas(materiales, luz));
    hojas.forEach((suya, i) => {
      const hoja = new THREE.Group();
      hoja.name = `hoja-${z > 0 ? 'sur' : 'norte'}-${i}`;
      hoja.position.set(i ? -GOZNE : GOZNE, terreno(0, z), z);
      hoja.add(...suya.mallas(materiales, luz));
      grupo.add(hoja);
    });
  }
  return grupo;
}

/** Dónde está, en el mapa de luz, la tierra del borde del patio: a cielo abierto. */
export function luzDelPatio(patio: THREE.Mesh): [number, number] {
  const { position, uv1 } = patio.geometry.attributes;
  let mejor = 0;
  let distancia = Infinity;
  for (let i = 0; i < position.count; i++) {
    const d = Math.hypot(position.getX(i) + 30, position.getZ(i) - 23);
    if (d < distancia) [mejor, distancia] = [i, d];
  }
  return [uv1.getX(mejor), uv1.getY(mejor)];
}
