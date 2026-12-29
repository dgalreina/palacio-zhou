import type { Quien } from '../servidor/personas';
import type { Bloque } from './colisiones';
import { CAMINO, MURALLA, PATIO, PUERTA, terreno } from './terreno.ts';

// Plano del palacio nº 1 de Xianyang (Qin), según la reconstrucción de Yang Hongxun, en metros.
// Son dos mitades en espejo unidas por un puente: aquí se describe la del oeste, que es la excavada.
//
// Medidas del plano: `u` va hacia el este desde el borde de la terraza y `v` hacia el norte desde su
// frente. En el juego, este es +X, norte es -Z y el eje de simetría es x = 0.
// Aquí están las colisiones; blender/palacio.py viste estas mismas medidas.

type Rango = [number, number];
type Punto = [number, number];

/** Distancia del borde oeste de la terraza al eje de simetría. */
const EJE = 62.8;
const FRENTE = -17;
const X = (u: number) => u - EJE;
const Z = (v: number) => FRENTE - v;

export type Forma =
  | 'columna'
  | 'ding'
  | 'lampara'
  | 'peldano'
  | 'baranda'
  | 'muro'
  | 'dintel'
  | 'techo'
  | 'estrado'
  | 'asiento'
  | 'biombo'
  | 'dosel'
  | 'estera'
  | 'mesa'
  | 'hu'
  | 'campanas'
  | 'citara'
  | 'zocalo'
  /** Solo estorba: lo que se ve de ella lo ponen las fachadas, los suelos y los tejados. */
  | 'oculta';

export interface Pieza extends Bloque {
  forma: Forma;
}

export interface Planta {
  x0: number;
  x1: number;
  z0: number;
  z1: number;
}

/** Tejado a cuatro aguas; `apoyo` son los muros que lo sostienen y `losa`, lo que mide el techo de debajo. */
export interface Tejado extends Planta {
  y: number;
  alto: number;
  losa: number;
  apoyo: Planta;
  /** Si por dentro se ve la armadura, lo que abarca. */
  abierto?: Planta;
}

/** Rampa entre dos paredes: sube de `pie` a `alto`, sigue llana hasta `fondo` y sale por unos escalones hacia +X. */
export interface Rampa {
  x0: number;
  x1: number;
  entrada: number;
  pie: number;
  alto: number;
  fondo: number;
  y0: number;
  y1: number;
  techo: Rango;
  escalones: { z1: number; huella: number; alza: number; cuantos: number };
}

/** Cómo acaba un faldón: en una esquina que sale, en una que entra, cortado a plomo o contra una pared. */
type Remate = 'esquina' | 'valle' | 'recto' | 'pared';

/** Faldón de teja que baja de la línea `cima` al alero `borde`. */
export interface Faldon {
  borde: [Punto, Punto];
  cima: [Punto, Punto];
  dentro: Punto;
  remates: [Remate, Remate];
  y: number;
  alto: number;
  /** Se ve por debajo, desde los porches: lleva sus pares. */
  visto?: boolean;
  /** Dónde acaba el techo plano y se ve el tejado por dentro: ahí se cierra con un tablero. */
  cortes?: number[];
}

/** Dos paños de seda recogidos a los lados de una puerta; `cara` es la de la pared y `fuera`, hacia dónde mira. */
export interface Cortina {
  centro: number;
  ancho: number;
  cara: number;
  fuera: 1 | -1;
  y: number;
  alto: number;
}

/** Pared encalada con postes; `fuera` es hacia dónde mira a través de su eje. */
export interface Fachada {
  eje: 'x' | 'z';
  desde: number;
  hasta: number;
  cara: number;
  fuera: 1 | -1;
  suelo: number;
  techo: number;
  /** Centro de cada puerta cerrada, a lo largo del eje. */
  puertas: number[];
}

export interface Viga {
  eje: 'x' | 'z';
  desde: number;
  hasta: number;
  cara: number;
  y0: number;
  y1: number;
  /** Dónde lleva un forro de bronce: sobre cada columna. */
  herrajes: number[];
}

export interface Suelo extends Planta {
  material: 'madera' | 'piso' | 'losas' | 'ladrillo' | 'cantos' | 'cinabrio';
  y: number;
}

/** Escalinata que baja por `eje` hacia `sentido`; `borde` es el filo al que llega. */
export interface Escalera {
  eje: 'x' | 'z';
  sentido: 1 | -1;
  centro: number;
  medio: number;
  borde: number;
  largo: number;
  y0: number;
  y1: number;
  /** Con machones al pie: solo la grande, en las cortas no cabrían. */
  machones: boolean;
}

interface Hueco {
  centro: number;
  ancho: number;
}

/** Vano por el que entra el sol, en un muro que corre a lo largo de `eje`; `alero`, hasta dónde sale el techo. */
export interface Puerta extends Hueco {
  eje: 'x' | 'z';
  cara: number;
  y: number;
  alto: number;
  alero: { hasta: number; y: number };
}

/** Candil de bronce en una pared; `dx` y `dz` dicen hacia dónde sale de ella. */
export interface Candil {
  x: number;
  y: number;
  z: number;
  dx: number;
  dz: number;
}

/** Dónde está cada personaje. `giro` en radianes: 0 mira al sur (+Z). */
export interface Puesto {
  quien: Quien;
  /** Su archivo en public/modelos, sin «.glb». Sin él, sale un maniquí. */
  modelo?: string;
  x: number;
  y: number;
  z: number;
  giro: number;
}

/** Lo que mide la mitad oeste; blender/palacio.py la construye y el juego le añade su reflejo. */
export const mitad = {
  piezas: [] as Pieza[],
  cortinas: [] as Cortina[],
  doseles: [] as Pieza[],
  tejados: [] as Tejado[],
  faldones: [] as Faldon[],
  fachadas: [] as Fachada[],
  vigas: [] as Viga[],
  suelos: [] as Suelo[],
  escaleras: [] as Escalera[],
  rampas: [] as Rampa[],
  candiles: [] as Candil[],
};
const sol: Puerta[] = [];
/** Lo que queda a cubierto, para saber cuánta luz del cielo llega. */
const techado: (Planta & { y: number })[] = [];

const HUELLA = 0.35;
const PRETIL = 0.32;
const GROSOR = 0.5;

// --- Alturas y contornos -------------------------------------------------------

/** La terraza y, sobre ella, el piso alto del salón. */
const TERRAZA = 4.9;
const PISO_ALTO = 8.9;
const TECHO_ALTO = 12.9;
/** Contorno de la terraza: una L. */
const [ANCHO, FONDO] = [57.7, 33];
const [ANCHO_NORTE, FONDO_ESTE] = [42.3, 17.5];
/** Los cuartos de abajo se meten en la terraza y su porche está algo levantado. */
const PORCHE = { y: 0.94, sur: 2.5, hastaU: 31, norte: 29.8, desdeN: 11, hastaN: 40 };
const ESCALERA_OESTE = { centro: 4.2, medio: 1.2 };
const HUECO_ESCALERA = ESCALERA_OESTE.medio + PRETIL + 0.04;
/** Caja de la escalera de dentro, junto al centro del palacio. */
const POZO = { u0: 54.5, u1: 57.1, v0: 2.8, v1: 13.5, entrada: 4.9 };
const PUENTE: Rango = [13.7, 16.5];
/** Cara de fuera de los muros del salón. */
const SALON_FUERA = { u0: 18.25, u1: 32.65, v0: 10.6, v1: 23.6 };
const CUARTOS = { u0: 3.7, u1: 10.6, v1: 31.8 };
const CUARTO_ESTE = { u0: 33.1, u1: 43.8, v0: 7.8, v1: 13.8 };

const planta = ([u0, u1]: Rango, [v0, v1]: Rango): Planta => ({ x0: X(u0), x1: X(u1), z0: Z(v1), z1: Z(v0) });

/** El salón principal por dentro. */
export const SALON = {
  ...planta([SALON_FUERA.u0 + GROSOR, SALON_FUERA.u1 - GROSOR], [SALON_FUERA.v0 + GROSOR, SALON_FUERA.v1 - GROSOR]),
  y0: TERRAZA,
  y1: PISO_ALTO - 0.3,
};
/** Alturas del salón de arriba. */
export const SALON_ALTO = { y0: PISO_ALTO, y1: TECHO_ALTO, cumbre: TECHO_ALTO + 3.7 };
const CENTRO_U = (SALON_FUERA.u0 + SALON_FUERA.u1) / 2;
export const CENTRO_SALON = { x: X(CENTRO_U), z: (SALON.z0 + SALON.z1) / 2 };

/** El patio del palacio, el suelo que trae hecho blender/palacio.py. No tiene muros: la muralla va mucho más allá (src/muralla.ts). */
export const RECINTO: Planta = { x0: -PATIO.x, x1: PATIO.x, z0: PATIO.z0, z1: PATIO.z1 };

export const INICIO = { x: 0, y: 0, z: 18.5 };

/** ¿Cae este punto en la mitad del este? */
export const enMitadEste = (x: number) => x > 0;

/** ¿Está a la altura del salón de arriba? */
export const enPisoAlto = (y: number) => y > PISO_ALTO - 0.4;

export const personajes: Puesto[] = [
  { quien: 'dan', modelo: 'principe', x: CENTRO_SALON.x + 2.3, y: TERRAZA, z: CENTRO_SALON.z + 0.6, giro: -0.3 },
  // Junto al camino, donde empieza a hundirse, de cara a quien llega.
  { quien: 'shen', modelo: 'funcionario', x: -3.4, y: terreno(-3.4, 12.6), z: 12.6, giro: 0.35 },
];

/** El palanquín espera posado a la derecha del camino, de cara al sur. Sus medidas son las de blender/palanquin.py. */
export const PALANQUIN = { x: 4.6, z: 11.2, medio: { x: 0.45, z: 0.67 }, alto: 1.28, vara: { x: 0.487, r: 0.037, largo: 2.16 } };

/** Los porteadores, que lo esperan de pie. */
export const porteadores: Puesto[] = [
  { quien: 'douzi', modelo: 'douzi', x: 2.95, y: terreno(2.95, 12.5), z: 12.5, giro: -0.35 },
  { quien: 'shitou', modelo: 'shitou', x: 2.9, y: terreno(2.9, 10.4), z: 10.4, giro: -0.6 },
];

// --- Piezas sueltas --------------------------------------------------------------

function bloque(forma: Forma, u: Rango, [y0, y1]: Rango, v: Rango, dejaVer = false) {
  mitad.piezas.push({ forma, ...planta(u, v), y0, y1, ...(dejaVer && { dejaVer }) });
}

function suelo(material: Suelo['material'], u: Rango, v: Rango, y: number) {
  mitad.suelos.push({ material, ...planta(u, v), y });
}

const puestas = new Set<string>();
function columna(u: number, v: number, y: number, alto: number, r = 0.15) {
  const clave = [u, v, y].map((n) => n.toFixed(1)).join();
  if (puestas.has(clave)) return; // Las de esquina son de dos lados a la vez.
  puestas.add(clave);
  bloque('columna', [u - r, u + r], [y, y + alto], [v - r, v + r], true);
}

const reparte = (a: number, b: number, paso: number) => {
  const n = Math.max(1, Math.round(Math.abs(b - a) / paso));
  return Array.from({ length: n + 1 }, (_, k) => a + ((b - a) * k) / n);
};

/** Un paso, para repartir por igual, o la lista de sitios, cuando hay escaleras o puertas que dejar libres. */
type Sitios = number | number[];

/** Hilera de columnas; devuelve sus sitios para que la viga ponga encima los bronces. */
function hilera([u0, v0]: Punto, [u1, v1]: Punto, y: number, alto: number, sitios: Sitios = 3, r = 0.15) {
  const enV = u0 === u1;
  const donde = typeof sitios === 'number' ? (enV ? reparte(v0, v1, sitios) : reparte(u0, u1, sitios)) : sitios;
  for (const s of donde) columna(enV ? u0 : s, enV ? s : v0, y, alto, r);
  return donde;
}

function viga([u0, v0]: Punto, [u1, v1]: Punto, y0: number, y1: number, sitios: Sitios = 3) {
  const enU = v0 === v1;
  const [a, b] = enU ? [Math.min(u0, u1), Math.max(u0, u1)] : [Math.min(v0, v1), Math.max(v0, v1)];
  const donde = typeof sitios === 'number' ? reparte(a + 0.3, b - 0.3, sitios) : sitios.filter((s) => s > a - 0.01 && s < b + 0.01);
  const comun = { y0, y1, herrajes: donde.map(enU ? X : Z) };
  if (enU) mitad.vigas.push({ eje: 'x', desde: X(Math.min(u0, u1)), hasta: X(Math.max(u0, u1)), cara: Z(v0), ...comun });
  else mitad.vigas.push({ eje: 'z', desde: Z(Math.max(v0, v1)), hasta: Z(Math.min(v0, v1)), cara: X(u0), ...comun });
}

function baranda([u0, v0]: Punto, [u1, v1]: Punto, y: number) {
  const g = 0.05;
  const [u, v]: [Rango, Rango] = v0 === v1 ? [[Math.min(u0, u1), Math.max(u0, u1)], [v0 - g, v0 + g]] : [[u0 - g, u0 + g], [Math.min(v0, v1), Math.max(v0, v1)]];
  bloque('baranda', u, [y, y + 0.85], v, true);
}

/** Pared recorrida de `a` a `b` dejando el edificio a la izquierda. */
function fachada(a: Punto, b: Punto, suelo: number, techo: number, sitios: number[] = []) {
  const [n1, n2] = normal(a, b);
  const puertas = sitios.map(n1 === 0 ? X : Z);
  mitad.fachadas.push(
    n1 === 0
      ? { eje: 'x', desde: X(Math.min(a[0], b[0])), hasta: X(Math.max(a[0], b[0])), cara: Z(a[1]), fuera: n2 < 0 ? 1 : -1, suelo, techo, puertas }
      : { eje: 'z', desde: Z(Math.max(a[1], b[1])), hasta: Z(Math.min(a[1], b[1])), cara: X(a[0]), fuera: n1 > 0 ? 1 : -1, suelo, techo, puertas },
  );
}

/** Hacia fuera, para quien recorre el contorno con el edificio a la izquierda. */
const normal = (a: Punto, b: Punto): Punto => [Math.sign(b[1] - a[1]), -Math.sign(b[0] - a[0]) || 0];

interface Alero {
  /** Suelo, alto de las columnas y distancias de la pared a las columnas y al borde. */
  y: number;
  techo: number;
  columnas: number;
  vuelo: number;
  /** Altura a la que el tejado toca la pared. */
  arriba: number;
  sitios?: number[];
  visto?: boolean;
  /** Tramo, a lo largo de `u`, sin techo plano: se ve el tejado por dentro. */
  abierto?: Rango;
}

/** Galería contra una pared: columnas, viga, techo y faldón de teja. */
function alero(a: Punto, b: Punto, remates: [Remate, Remate], { y, techo, columnas, vuelo, arriba, sitios, visto, abierto }: Alero) {
  const n = normal(a, b);
  const d: Punto = [Math.sign(b[0] - a[0]), Math.sign(b[1] - a[1])];
  const alarga = (r: Remate, m: number) => (r === 'esquina' ? m : r === 'valle' ? -m : 0);
  const linea = (m: number): [Punto, Punto] => [
    [a[0] + n[0] * m - d[0] * alarga(remates[0], m), a[1] + n[1] * m - d[1] * alarga(remates[0], m)],
    [b[0] + n[0] * m + d[0] * alarga(remates[1], m), b[1] + n[1] * m + d[1] * alarga(remates[1], m)],
  ];
  const [c0, c1] = linea(columnas);
  const mete = 0.25;
  const fila = (p: Punto, r: Remate, s: number): Punto => (r === 'recto' ? [p[0] + d[0] * mete * s, p[1] + d[1] * mete * s] : p);
  const puestos = hilera(fila(c0, remates[0], 1), fila(c1, remates[1], -1), y, techo, sitios);
  viga(c0, c1, y + techo - 0.3, y + techo - 0.02, puestos);
  const [e0, e1] = linea(vuelo);
  const rango = (i: 0 | 1): Rango => [Math.min(a[i], b[i], e0[i], e1[i]), Math.max(a[i], b[i], e0[i], e1[i])];
  // En una esquina entrante el techo llega hasta la pared: las dos galerías se solapan sin verse.
  if (!abierto) bloque('techo', rango(0), [y + techo, y + techo + 0.15], rango(1));
  else {
    const [u0, u1] = rango(0);
    if (abierto[0] > u0) bloque('techo', [u0, abierto[0]], [y + techo, y + techo + 0.15], rango(1));
    if (abierto[1] < u1) bloque('techo', [abierto[1], u1], [y + techo, y + techo + 0.15], rango(1));
    // El faldón, a escalones, por debajo de sus pares (la curva es la de `faldon`, en blender/palacio.py).
    const pasos = 8;
    for (let k = 0; k < pasos; k++) {
      const t = k / pasos;
      const bajo = y + techo + 0.15 + (arriba - (y + techo + 0.15)) * (t - 0.1 * Math.sin(Math.PI * t)) - 0.16;
      const [m0, m1] = [vuelo * (1 - t), vuelo * (1 - t - 1 / pasos)].map((m) => a[1] + n[1] * m);
      bloque('oculta', abierto, [bajo, bajo + 0.3], [Math.min(m0, m1), Math.max(m0, m1)]);
    }
  }
  techado.push({ ...planta(rango(0), rango(1)), y: arriba });
  const juego = ([u, v]: Punto): Punto => [X(u), Z(v)];
  mitad.faldones.push({
    borde: [juego(e0), juego(e1)],
    cima: [juego(a), juego(b)],
    dentro: [-n[0] || 0, n[1] || 0],
    remates,
    y: y + techo + 0.15,
    alto: arriba - (y + techo + 0.15),
    ...(visto && { visto }),
    ...(abierto && { cortes: abierto.map(X) }),
  });
}

/** Techo plano, que también frena la cámara, con un tejado a cuatro aguas encima. */
function cubierta(u: Rango, v: Rango, y: number, alto: number, apoyo: Planta, losa = 0.3, hueco?: [Rango, Rango]) {
  if (hueco) {
    const [[a0, a1], [b0, b1]] = hueco;
    bloque('techo', u, [y, y + losa], [v[0], b0]);
    bloque('techo', u, [y, y + losa], [b1, v[1]]);
    bloque('techo', [u[0], a0], [y, y + losa], [b0, b1]);
    bloque('techo', [a1, u[1]], [y, y + losa], [b0, b1]);
  } else bloque('techo', u, [y, y + losa], v);
  mitad.tejados.push({ ...planta(u, v), y: y + losa, alto, losa, apoyo, ...(hueco && { abierto: planta(...hueco) }) });
  techado.push({ ...planta(u, v), y: y + losa });
}

/** Escalinata con pretil a los lados. `borde` y `centro`, en medidas del plano. */
function escalinata(eje: 'u' | 'v', sentido: 1 | -1, centro: number, medio: number, borde: number, y0: number, y1: number, huella = HUELLA, contrahuella = 0.2, machones = true) {
  const escalones = Math.round((y1 - y0) / contrahuella);
  const alza = (y1 - y0) / escalones;
  const cuantos = escalones - 1;
  const poner = (forma: Forma, ancho: Rango, alto: Rango, i: number) => {
    const lejos = borde + sentido * (cuantos - i) * huella;
    const fondo: Rango = [Math.min(lejos, lejos - sentido * huella), Math.max(lejos, lejos - sentido * huella)];
    bloque(forma, eje === 'v' ? ancho : fondo, alto, eje === 'v' ? fondo : ancho, true);
  };
  for (let i = 0; i < cuantos; i++) {
    const y = y0 + (i + 1) * alza;
    poner('peldano', [centro - medio, centro + medio], [y - alza, y], i);
    poner('oculta', [centro - medio - PRETIL, centro - medio], [y0, y + 0.6], i);
    poner('oculta', [centro + medio, centro + medio + PRETIL], [y0, y + 0.6], i);
  }
  // Lo que sobresale: los machones de arriba, y al pie los de la grande y el final de su pretil.
  const largo = cuantos * huella;
  const macizo = (d0: number, d1: number, y: Rango) => {
    const d: Rango = [Math.min(borde + sentido * d0, borde + sentido * d1), Math.max(borde + sentido * d0, borde + sentido * d1)];
    for (const lado of [-1, 1]) {
      const c = centro + lado * (medio + PRETIL / 2);
      const l: Rango = [c - PRETIL / 2 - 0.05, c + PRETIL / 2 + 0.05];
      bloque('oculta', eje === 'v' ? l : d, y, eje === 'v' ? d : l, true);
    }
  };
  macizo(-0.42, 0, [y1, y1 + 0.95]);
  if (machones) macizo(largo, largo + 0.73, [y0, y0 + 0.72]);
  const enV = eje === 'v';
  mitad.escaleras.push({
    eje: enV ? 'z' : 'x',
    sentido: (enV ? -sentido : sentido) as 1 | -1,
    centro: enV ? X(centro) : Z(centro),
    medio,
    borde: enV ? Z(borde) : X(borde),
    largo,
    y0,
    y1,
    machones,
  });
}

/** Objeto de bronce de planta redonda: caldero ritual o lámpara de pie. */
function bronce(forma: 'ding' | 'lampara' | 'hu', u: number, v: number, y: number) {
  const [r, alto] = forma === 'ding' ? [0.45, 1] : forma === 'hu' ? [0.26, 0.8] : [0.16, 1.4];
  bloque(forma, [u - r, u + r], [y, y + alto], [v - r, v + r], true);
}

/** Muro a lo largo de `eje`, abierto en los huecos y con dintel sobre ellos. `cara` es su mitad. */
function muro(eje: 'u' | 'v', [desde, hasta]: Rango, cara: number, [y0, y1]: Rango, huecos: Hueco[], alto: number) {
  const grueso: Rango = [cara - GROSOR / 2, cara + GROSOR / 2];
  const tramo = (forma: Forma, largo: Rango, altura: Rango) =>
    eje === 'u' ? bloque(forma, largo, altura, grueso) : bloque(forma, grueso, altura, largo);
  let inicio = desde;
  for (const { centro, ancho } of huecos) {
    tramo('muro', [inicio, centro - ancho / 2], [y0, y1]);
    tramo('dintel', [centro - ancho / 2, centro + ancho / 2], [y0 + alto, y1]);
    inicio = centro + ancho / 2;
  }
  tramo('muro', [inicio, hasta], [y0, y1]);
}

// --- Columnas ------------------------------------------------------------------------

const tramo = (a: number, b: number, vanos: number) => Array.from({ length: vanos + 1 }, (_, k) => a + ((b - a) * k) / vanos);
/** Sitio de las columnas que tienen detrás escaleras o puertas: las dejan siempre entre dos. */
const COLUMNAS = {
  galeriaSur: [-2.2, 0.77, 3.73, 6.7, 9.9, 12.58, 15.25, 17.93, 20.6, ...tramo(23.8, ANCHO + 2.2, 12)],
  porcheSur: [0.2, 3.45, 6.7, 9.9, 13.47, 17.03, 20.6, 23.8, 27.3, 30.8],
  galeriaNorte: [...tramo(-2.2, 13, 5), 16.2, 18.9, 21.6, 24.3, 27, ...tramo(30.2, ANCHO_NORTE + 2.2, 5)],
  porcheNorte: [11.2, 13, 16.2, 19.8, 23.4, 27, 30.2, 33.4, 36.6, 39.8],
  galeriaEste: [-2.2, 0, 2.2, 5.5, 8.34, 11.18, 14.02, 16.86, 19.7],
  arribaSur: [1.8, 4.1, 6.4, 9.6, 12, 15.1, 18.25, 20.8, 23.9, 27, 30.1, 32.75],
  cuartoEste: [33.35, 36.45, 39.55, 42.65, 45.7],
  salaNorte: [11.1, 14.33, 17.57, 20.8, 23.9, 27, 30.1, 33.2, 36.3],
  salaEste: [18.6, 21.47, 24.33, 27.2],
  puente: [45.2, 48.4, 51.6, 54.15, 58, 61.2],
};

// --- La terraza y sus galerías -----------------------------------------------------

function terraza() {
  const alto: Rango = [0, TERRAZA];
  const { sur, hastaU, norte, desdeN, hastaN, y } = PORCHE;
  bloque('oculta', [0, ANCHO_NORTE], alto, [sur, norte]);
  bloque('oculta', [hastaU, ANCHO_NORTE], alto, [0, sur]);
  bloque('oculta', [0, desdeN], alto, [norte, FONDO]);
  bloque('oculta', [hastaN, ANCHO_NORTE], alto, [norte, FONDO]);
  bloque('oculta', [ANCHO_NORTE, POZO.u0], alto, [0, FONDO_ESTE]);
  bloque('oculta', [POZO.u0, ANCHO], alto, [0, POZO.v0]);
  bloque('oculta', [POZO.u0, ANCHO], alto, [POZO.v1, FONDO_ESTE]);

  // Porches de los cuartos de abajo, al sur y al norte.
  for (const [u, v, pared, borde, s, sitios, puertas] of [
    [[0, hastaU], [0, sur], sur, 0, -1, COLUMNAS.porcheSur, [1.83, 8.3, 15.25, 22.2, 29.05]],
    [[desdeN, hastaN], [norte, FONDO], norte, FONDO, 1, COLUMNAS.porcheNorte, [14.6, 21.6, 28.6, 35]],
  ] as [Rango, Rango, number, number, 1 | -1, number[], number[]][]) {
    bloque('zocalo', u, [0, y], v);
    bloque('techo', u, [TERRAZA - 0.4, TERRAZA - 0.02], v);
    techado.push({ ...planta(u, v), y: TERRAZA });
    suelo('ladrillo', u, v, y);
    // Un candil entre puerta y puerta: ahí debajo no llega el sol.
    for (let i = 1; i < puertas.length; i++) mitad.candiles.push({ x: X((puertas[i - 1] + puertas[i]) / 2), y: y + 1.75, z: Z(pared), dx: 0, dz: -s });
    if (s < 0) fachada([u[0], pared], [u[1], pared], y, TERRAZA - 0.4, puertas);
    else fachada([u[1], pared], [u[0], pared], y, TERRAZA - 0.4, puertas);
    const filo = borde - s * 0.2;
    hilera([u[0] + 0.2, filo], [u[1] - 0.2, filo], y, TERRAZA - 0.4 - y, sitios, 0.17);
    viga([u[0], filo], [u[1], filo], TERRAZA - 0.72, TERRAZA - 0.42, sitios);
    // Frente del porche, con sus dos subidas.
    const subidas = s < 0 ? [8.3, 22.2] : [14.6, 28.6];
    // Cortas, para que quede paso entre ellas y las columnas de la galería. Con peldaños
    // tan estrechos, dos juntos no pueden pasar de ESCALON (colisiones.ts) o la frenan.
    for (const c of subidas) escalinata('v', s, c, 0.9, borde, 0, y, 0.22, 0.157, false);
    const m = 0.9 + PRETIL + 0.04;
    const cortes = [u[0] + 0.4, ...subidas.flatMap((c) => [c - m, c + m]), u[1] - 0.4];
    for (let i = 0; i < cortes.length; i += 2) if (cortes[i + 1] - cortes[i] > 0.6) baranda([cortes[i], filo], [cortes[i + 1], filo], y);
  }
  // Costados de los porches.
  fachada([hastaU, sur], [hastaU, 0], y, TERRAZA - 0.4);
  fachada([desdeN, norte], [desdeN, FONDO], y, TERRAZA - 0.4);
  fachada([hastaN, FONDO], [hastaN, norte], y, TERRAZA - 0.4);

  // Galerías todo alrededor, abiertas donde sube la escalera del oeste.
  const g: Alero = { y: 0, techo: 2.45, columnas: 2.2, vuelo: 2.9, arriba: TERRAZA - 0.3 };
  const e0 = ESCALERA_OESTE.centro - HUECO_ESCALERA;
  const e1 = ESCALERA_OESTE.centro + HUECO_ESCALERA;
  const lados: [Punto, Punto, [Remate, Remate], number[]?][] = [
    [[0, 0], [ANCHO, 0], ['esquina', 'esquina'], COLUMNAS.galeriaSur],
    [[ANCHO, 0], [ANCHO, FONDO_ESTE], ['esquina', 'esquina'], COLUMNAS.galeriaEste],
    [[ANCHO, FONDO_ESTE], [ANCHO_NORTE, FONDO_ESTE], ['esquina', 'valle']],
    [[ANCHO_NORTE, FONDO_ESTE], [ANCHO_NORTE, FONDO], ['valle', 'esquina']],
    [[ANCHO_NORTE, FONDO], [0, FONDO], ['esquina', 'esquina'], COLUMNAS.galeriaNorte],
    [[0, FONDO], [0, e1], ['esquina', 'recto']],
    [[0, e0], [0, 0], ['recto', 'esquina']],
  ];
  for (const [a, b, r, sitios] of lados) {
    // Ante los porches no hay techo plano: al bajar sus escaleras daría con la cabeza.
    const abierto: Rango | undefined = a[1] !== b[1] ? undefined : a[1] === 0 ? [0, hastaU] : a[1] === FONDO ? [desdeN, hastaN] : undefined;
    alero(a, b, r, { ...g, sitios, visto: !!abierto, abierto });
  }
  // Paredes que se ven detrás; bajo los porches ya están las suyas.
  const frente = (a: Punto, b: Punto) => fachada(a, b, 0, g.techo);
  frente([hastaU, 0], [ANCHO, 0]);
  frente([ANCHO, 0], [ANCHO, POZO.v0]);
  frente([ANCHO, POZO.entrada], [ANCHO, FONDO_ESTE]);
  frente([ANCHO, FONDO_ESTE], [ANCHO_NORTE, FONDO_ESTE]);
  frente([ANCHO_NORTE, FONDO_ESTE], [ANCHO_NORTE, FONDO]);
  frente([ANCHO_NORTE, FONDO], [hastaN, FONDO]);
  frente([desdeN, FONDO], [0, FONDO]);
  frente([0, FONDO], [0, e1]);
  frente([0, e0], [0, 0]);
  // Ladrillo bajo la galería y, fuera, una franja de cantos donde cae el agua.
  for (const [material, m0, m1] of [['ladrillo', 0, 2.5], ['cantos', 2.5, 3.3]] as ['ladrillo' | 'cantos', number, number][]) {
    const h = material === 'ladrillo' ? 0.014 : 0.01;
    suelo(material, [-m1, ANCHO + m1], [-m1, -m0], h);
    suelo(material, [ANCHO + m0, ANCHO + m1], [-m0, FONDO_ESTE + m1], h);
    suelo(material, [ANCHO_NORTE + m1, ANCHO + m0], [FONDO_ESTE + m0, FONDO_ESTE + m1], h);
    suelo(material, [ANCHO_NORTE + m0, ANCHO_NORTE + m1], [FONDO_ESTE + m0, FONDO + m1], h);
    suelo(material, [-m1, ANCHO_NORTE + m0], [FONDO + m0, FONDO + m1], h);
    suelo(material, [-m1, -m0], [e1, FONDO + m0], h);
    suelo(material, [-m1, -m0], [-m0, e0], h);
  }

  escalinata('u', -1, ESCALERA_OESTE.centro, ESCALERA_OESTE.medio, 0, 0, TERRAZA);

  // Piso de la terraza, sin el hueco de la escalera de dentro, y barandas en el filo.
  suelo('piso', [0, ANCHO_NORTE], [0, FONDO], TERRAZA);
  suelo('piso', [ANCHO_NORTE, POZO.u0], [0, FONDO_ESTE], TERRAZA);
  suelo('piso', [POZO.u0, ANCHO], [0, POZO.v0], TERRAZA);
  suelo('piso', [POZO.u0, ANCHO], [POZO.v1, FONDO_ESTE], TERRAZA);
  const b = 0.17;
  // Bajo techo, ladrillo: los porches de arriba y la sala abierta. Los trozos no se pisan.
  for (const [u, v] of [
    [[1.4, 33.1], [8.3, 10.6]],
    [[1.4, 3.7], [10.6, 32.2]],
    [[33.1, 46.1], [5.5, 7.8]],
    [[43.8, 46.1], [7.8, 13.7]],
    [[10.6, 41], [23.6, 32.2]],
    [[32.65, 41], [13.8, 23.6]],
  ] as [Rango, Rango][]) suelo('ladrillo', u, v, TERRAZA + 0.012);
  const be = 0.3; // En el eje de las columnas del templete.
  baranda([b, b], [ANCHO - be, b], TERRAZA);
  baranda([ANCHO - be, b + 0.05], [ANCHO - be, PUENTE[0]], TERRAZA);
  baranda([ANCHO - be, PUENTE[1]], [ANCHO - be, FONDO_ESTE - b], TERRAZA);
  baranda([ANCHO_NORTE - b, FONDO_ESTE - b], [ANCHO - be, FONDO_ESTE - b], TERRAZA);
  baranda([ANCHO_NORTE - b, FONDO_ESTE - b], [ANCHO_NORTE - b, FONDO - b], TERRAZA);
  baranda([b, FONDO - b], [ANCHO_NORTE - b, FONDO - b], TERRAZA);
  baranda([b, e1], [b, FONDO - b], TERRAZA);
  baranda([b, b], [b, e0], TERRAZA);
}

/** Escalera metida en la terraza: se entra por la galería del centro y se sale junto al puente. */
function escaleraDeDentro() {
  const { u0, u1, v0, v1, entrada } = POZO;
  const cuantos = 23;
  const huella = 0.4;
  for (let i = 0; i < cuantos; i++) {
    const v = v1 - (cuantos - i) * huella;
    const y = ((i + 1) * TERRAZA) / (cuantos + 1);
    bloque('peldano', [u0, u1], [y - TERRAZA / (cuantos + 1), y], [v, v + huella], true);
  }
  suelo('ladrillo', [u0, ANCHO], [v0, v1 - cuantos * huella], 0.014);
  // Muro que la separa de la galería, y viga sobre la entrada.
  bloque('oculta', [u1, ANCHO], [0, TERRAZA], [entrada, v1], true);
  suelo('piso', [u1, ANCHO], [entrada, v1], TERRAZA);
  bloque('techo', [u1, ANCHO], [2.45, TERRAZA], [v0, entrada], true);
  fachada([u0, v1], [u0, v0], 0, TERRAZA - 0.02);
  mitad.fachadas.at(-1)!.fuera = 1;
  fachada([u1, v1], [u1, entrada], 0, TERRAZA - 0.02);
  fachada([u1, v0], [u0, v0], 0, TERRAZA - 0.02);
  baranda([u0 - 0.1, v0 - 0.1], [u0 - 0.1, v1], TERRAZA);
  baranda([u0 - 0.1, v0 - 0.1], [ANCHO - 0.35, v0 - 0.1], TERRAZA);
  // Templete que la cubre.
  const v: Rango = [1.9, 12.9];
  for (const u of [u0 - 0.35, ANCHO - 0.3]) {
    const sitios = hilera([u, 2.5], [u, 12.4], TERRAZA, 2.45, 3.3, 0.13);
    viga([u, 2.1], [u, 12.7], TERRAZA + 2.15, TERRAZA + 2.43, sitios);
  }
  cubierta([u0 - 1.1, ANCHO + 0.5], v, TERRAZA + 2.45, 1.35, planta([u0 - 0.35, ANCHO - 0.3], [2.5, 12.4]), 0.15);
  mitad.candiles.push({ x: X(u0), y: 1.8, z: Z(3.85), dx: 1, dz: 0 }, { x: X(u0), y: 3.9, z: Z(8.4), dx: 1, dz: 0 });
}

/** Paso cubierto que sale de la sala abierta y cruza a la otra mitad. */
function puente() {
  const [v0, v1] = PUENTE;
  const medio = (v0 + v1) / 2;
  const desde = 41.2;
  bloque('techo', [ANCHO, EJE], [TERRAZA - 0.35, TERRAZA - 0.01], [v0, v1]);
  suelo('ladrillo', [41, EJE], [v0, v1], TERRAZA + 0.012);
  for (const v of [v0 + 0.15, v1 - 0.15]) {
    // La primera del sur caería dentro del cuarto del este.
    const sitios = v > 15 ? [42, ...COLUMNAS.puente] : COLUMNAS.puente;
    hilera([42, v], [61.2, v], TERRAZA, 2.45, sitios);
    viga([desde, v], [EJE, v], TERRAZA + 2.15, TERRAZA + 2.43, sitios);
    viga([ANCHO, v], [EJE, v], TERRAZA - 0.75, TERRAZA - 0.36, [58, 59.6, 61.2]);
    baranda([ANCHO, v], [EJE, v], TERRAZA);
  }
  const vuelo = 2.1;
  bloque('techo', [desde, EJE], [TERRAZA + 2.45, TERRAZA + 2.6], [medio - vuelo, medio + vuelo]);
  techado.push({ ...planta([desde, EJE], [medio - vuelo, medio + vuelo]), y: TERRAZA + 2.6 });
  for (const s of [-1, 1] as const) {
    mitad.faldones.push({
      borde: [[X(desde), Z(medio + s * vuelo)], [0, Z(medio + s * vuelo)]],
      cima: [[X(desde), Z(medio)], [0, Z(medio)]],
      dentro: [0, s],
      remates: ['recto', 'recto'],
      y: TERRAZA + 2.6,
      alto: 1.2,
    });
  }
}

// --- Lo que hay sobre la terraza ------------------------------------------------------

/** Porches de arriba. */
const ARRIBA: Alero = { y: TERRAZA, techo: 2.45, columnas: 1.9, vuelo: 2.5, arriba: PISO_ALTO - 0.45 };

function salon() {
  const { u0, u1, v0, v1 } = SALON_FUERA;
  const m = GROSOR / 2;
  const alto: Rango = [TERRAZA, PISO_ALTO - 0.3];
  const huecos = [-3.1, 3.1].map((d) => ({ centro: CENTRO_U + d, ancho: 2.3 }));
  const puerta = 2.6;
  muro('u', [u0, u1], v0 + m, alto, huecos, puerta);
  muro('u', [u0, u1], v1 - m, alto, huecos, puerta);
  muro('v', [v0 + GROSOR, v1 - GROSOR], u1 - m, alto, [{ centro: 17, ancho: 2.3 }], puerta);
  muro('v', [v0 + GROSOR, v1 - GROSOR], u0 + m, alto, [], puerta);
  for (const { centro, ancho } of huecos) {
    sol.push({ eje: 'x', centro: X(centro), ancho, cara: Z(v0 + m), y: TERRAZA, alto: puerta, alero: { hasta: Z(v0 - ARRIBA.vuelo), y: TERRAZA + ARRIBA.techo } });
  }
  // La columna del centro y el suelo pintado de rojo salieron en la excavación.
  const centroV = (v0 + v1) / 2;
  columna(CENTRO_U, centroV, TERRAZA, alto[1] - TERRAZA, 0.3);
  suelo('cinabrio', [u0 + 0.05, u1 - 0.05], [v0 + 0.05, v1 - 0.05], TERRAZA + 0.012);
  viga([u0 + GROSOR, centroV], [u1 - GROSOR, centroV], alto[1] - 0.34, alto[1] - 0.01, 2.2);
  viga([CENTRO_U, v0 + GROSOR], [CENTRO_U, v1 - GROSOR], alto[1] - 0.34, alto[1] - 0.01, 2.2);
  // Estrado con biombo, entre las dos puertas del norte.
  const fondo = v1 - GROSOR;
  bloque('estrado', [CENTRO_U - 1.7, CENTRO_U + 1.7], [TERRAZA, TERRAZA + 0.3], [fondo - 2.7, fondo - 0.15]);
  bloque('biombo', [CENTRO_U - 1.4, CENTRO_U + 1.4], [TERRAZA + 0.3, TERRAZA + 2.2], [fondo - 0.5, fondo - 0.32]);
  bloque('asiento', [CENTRO_U - 0.8, CENTRO_U + 0.8], [TERRAZA + 0.3, TERRAZA + 0.72], [fondo - 1.6, fondo - 0.8]);
  for (const d of [-1.95, 1.95]) bronce('lampara', CENTRO_U + d, fondo - 2.4, TERRAZA);

  bloque('techo', [u0, u1], [alto[1], PISO_ALTO], [v0, v1]);
  pisoAlto();
  muebles();
}

/** Salón de arriba: abierto hasta el tejado, con balcón al sur y entrada desde la rampa. */
/** Mesa baja con su estera detrás; quien se sienta en el suelo mira hacia `lado`. */
function puesto(u: number, v: number, y: number, lado: 1 | -1) {
  bloque('estera', [u - 0.5, u + 0.5], [y, y + 0.03], [v - 0.7, v + 0.7], true);
  const m = u + lado * 0.86;
  bloque('mesa', [m - 0.23, m + 0.23], [y, y + 0.32], [v - 0.52, v + 0.52], true);
  estorbo(m, v, 0.23, 0.52, y);
}

/** Lo bajo se podría pisar como un escalón: esto lo impide. */
function estorbo(u: number, v: number, a: number, b: number, y: number) {
  mitad.piezas.push({ forma: 'oculta', x0: X(u - a), x1: X(u + a), y0: y, y1: y + 0.7, z0: Z(v + b), z1: Z(v - b), dejaVer: true });
}

/** Entonces se vivía a ras de suelo: esteras y mesas bajas, sin sillas. */
function muebles() {
  const { u0, u1, v0, v1 } = SALON_FUERA;
  const [oeste, este, sur, norte] = [u0 + GROSOR, u1 - GROSOR, v0 + GROSOR, v1 - GROSOR];
  for (const v of [13, 15.2, 17.4, 19.6]) puesto(oeste + 1.15, v, TERRAZA, 1);
  // Entre las del este queda libre la puerta.
  for (const v of [12.8, 14.7, 19.3, 21.2]) puesto(este - 1.15, v, TERRAZA, -1);
  for (const v of [14.1, 18.5]) bronce('lampara', oeste + 0.4, v, TERRAZA);
  for (const v of [13.75, 20.25]) bronce('lampara', este - 0.4, v, TERRAZA);
  for (const u of [oeste + 0.55, este - 0.55]) bronce('hu', u, norte - 0.55, TERRAZA);
  // Dosel sobre el estrado, con un poste en cada esquina.
  const [a, b, c, d] = [CENTRO_U - 1.62, CENTRO_U + 1.62, norte - 2.62, norte - 0.22];
  bloque('dosel', [a, b], [TERRAZA + 0.3, TERRAZA + 3], [c, d], true);
  // El dosel solo es tela y postes: que no frene, salvo en los postes.
  const dosel = mitad.piezas.pop()!;
  mitad.doseles.push(dosel);
  for (const u of [a, b]) estorbo(u, c, 0.06, 0.06, TERRAZA + 0.3);
  for (const s of [-3.1, 3.1]) {
    mitad.cortinas.push({ centro: X(CENTRO_U + s), ancho: 2.3, cara: Z(sur), fuera: -1, y: TERRAZA, alto: 2.6 });
    mitad.cortinas.push({ centro: X(CENTRO_U + s), ancho: 2.3, cara: Z(norte), fuera: 1, y: TERRAZA, alto: 2.6 });
    mitad.cortinas.push({ centro: X(CENTRO_U + s), ancho: 2.3, cara: Z(sur), fuera: -1, y: PISO_ALTO, alto: 2.6 });
  }
  // Arriba, la música: campanas de bronce al fondo y una cítara a un lado.
  bloque('campanas', [CENTRO_U - 1.9, CENTRO_U + 1.9], [PISO_ALTO, PISO_ALTO + 2], [norte - 1.05, norte - 0.55], true);
  bloque('estera', [28.6, 30.6], [PISO_ALTO, PISO_ALTO + 0.03], [18.1, 19.1], true);
  bloque('citara', [28.75, 30.45], [PISO_ALTO, PISO_ALTO + 0.36], [17.5, 17.92], true);
  estorbo(29.6, 17.71, 0.85, 0.21, PISO_ALTO);
  for (const v of [13, 15.2]) puesto(este - 1.15, v, PISO_ALTO, -1);
  for (const v of [14.1, 18.5]) {
    bronce('lampara', oeste + 0.4, v, PISO_ALTO);
    bronce('lampara', este - 0.4, v, PISO_ALTO);
  }
}

function pisoAlto() {
  const { u0, u1, v0, v1 } = SALON_FUERA;
  const m = GROSOR / 2;
  const alto: Rango = [PISO_ALTO, TECHO_ALTO];
  const puerta = 2.6;
  const huecos = [-3.1, 3.1].map((d) => ({ centro: CENTRO_U + d, ancho: 2.3 }));
  const dentroU: Rango = [u0 + GROSOR, u1 - GROSOR];
  const dentroV: Rango = [v0 + GROSOR, v1 - GROSOR];
  muro('u', [u0, u1], v0 + m, alto, huecos, puerta);
  muro('u', [u0, u1], v1 - m, alto, [], puerta);
  muro('v', dentroV, u1 - m, alto, [], puerta);
  muro('v', dentroV, u0 + m, alto, [RAMPA.puerta], puerta);
  for (const { centro, ancho } of huecos) {
    sol.push({ eje: 'x', centro: X(centro), ancho, cara: Z(v0 + m), y: PISO_ALTO, alto: puerta, alero: { hasta: Z(v0 - 2.4), y: TECHO_ALTO } });
  }
  suelo('madera', [u0 + 0.05, u1 - 0.05], [v0 + 0.05, v1 - 0.05], PISO_ALTO + 0.01);

  // Balcón.
  bloque('techo', [u0 - 0.3, u1 + 0.3], [PISO_ALTO - 0.3, PISO_ALTO], [v0 - 1.4, v0]);
  baranda([u0 - 0.2, v0 - 1.3], [u1 + 0.2, v0 - 1.3], PISO_ALTO);
  for (const u of [u0 - 0.2, u1 + 0.2]) baranda([u, v0 - 1.25], [u, v0], PISO_ALTO);

  const centroV = (v0 + v1) / 2;
  columna(CENTRO_U, centroV, PISO_ALTO, TECHO_ALTO - PISO_ALTO, 0.27);
  viga([dentroU[0], centroV], [dentroU[1], centroV], TECHO_ALTO - 0.34, TECHO_ALTO - 0.01, 2.2);
  viga([CENTRO_U, dentroV[0]], [CENTRO_U, dentroV[1]], TECHO_ALTO - 0.34, TECHO_ALTO - 0.01, 2.2);
  for (const d of [-1.95, 1.95]) bronce('lampara', CENTRO_U + d, dentroV[1] - 2.4, PISO_ALTO);
  cubierta([u0 - 2.1, u1 + 2.1], [v0 - 2.4, v1 + 2.4], TECHO_ALTO, 3.7, planta([u0, u1], [v0, v1]), 0.3, [dentroU, dentroV]);
  // El tejado, a escalones, para que la cámara no lo atraviese.
  const base = TECHO_ALTO + 0.3;
  const pasos = 4;
  for (let k = 0; k < pasos; k++) {
    const y: Rango = [base + k * 0.6, base + (k + 1) * 0.6];
    const [a, b] = [0.95 * (k + 1), 1.05 * (k + 1)];
    bloque('oculta', dentroU, y, [dentroV[0], dentroV[0] + a]);
    bloque('oculta', dentroU, y, [dentroV[1] - a, dentroV[1]]);
    bloque('oculta', [dentroU[0], dentroU[0] + b], y, dentroV);
    bloque('oculta', [dentroU[1] - b, dentroU[1]], y, dentroV);
  }
  bloque('oculta', dentroU, [base + pasos * 0.6, base + pasos * 0.6 + 1], dentroV);
}

/** Rampa de 17° entre los cuartos y el salón: sube a 8,2 m y entra arriba por unos escalones. */
const RAMPA = { u0: 15.1, v1: 21.4, y1: 8.2, puerta: { centro: 22.2, ancho: 1.4 } };

function rampa(techoBajo: number) {
  const { u0, v1, y1 } = RAMPA;
  const u1 = SALON_FUERA.u0;
  const v0 = SALON_FUERA.v0;
  const fondo = SALON_FUERA.v1 - GROSOR;
  muro('u', [u0, u1], v0 + GROSOR / 2, [TERRAZA, techoBajo], [{ centro: (u0 + u1) / 2, ancho: 2.3 }], 2.6);
  const tramos = 54;
  const largo = (v1 - v0) / tramos;
  for (let i = 0; i < tramos; i++) {
    bloque('oculta', [u0, u1], [TERRAZA, TERRAZA + ((y1 - TERRAZA) * (i + 0.5)) / tramos], [v0 + i * largo, v0 + (i + 1) * largo]);
  }
  bloque('oculta', [u0, u1], [TERRAZA, y1], [v1, fondo]);
  const [huella, cuantos] = [0.28, 4];
  const alza = (PISO_ALTO - y1) / (cuantos + 1);
  const pieEscalon = RAMPA.puerta.centro - RAMPA.puerta.ancho / 2;
  for (let i = 0; i < cuantos; i++) {
    const u = u1 - (cuantos - i) * huella;
    bloque('oculta', [u, u + huella], [y1, y1 + (i + 1) * alza], [pieEscalon, fondo]);
  }
  // Pared del oeste, techo inclinado y pared del fondo.
  const techo: Rango = [techoBajo, techoBajo + 3.3];
  const desde = v0 + GROSOR;
  const trozos = 8;
  for (let i = 0; i < trozos; i++) {
    const v: Rango = [desde + ((fondo - desde) * i) / trozos, desde + ((fondo - desde) * (i + 1)) / trozos];
    const y = techo[0] + ((techo[1] - techo[0]) * i) / trozos;
    bloque('oculta', [CORTE, u0], [TERRAZA, y + 0.3], v);
    bloque('oculta', [u0, u1], [y, y + 0.3], v);
  }
  bloque('oculta', [CORTE, u1], [TERRAZA, techo[1] + 0.3], [fondo, SALON_FUERA.v1]);
  // Es un pasillo entre cuartos: se cuenta más ancho para que su penumbra no dependa de lo cerca que esté la pared.
  techado.push({ ...planta([CORTE - 4, u1 + 4], [v0, SALON_FUERA.v1 + 4]), y: techo[1] });
  for (const v of [14.4, 18.6, 22.2]) {
    const sube = Math.min(1, (v - v0) / (v1 - v0));
    mitad.candiles.push({ x: X(u0), y: TERRAZA + (y1 - TERRAZA) * sube + 1.75, z: Z(v), dx: 1, dz: 0 });
  }
  mitad.rampas.push({
    x0: X(u0),
    x1: X(u1),
    entrada: Z(desde),
    pie: Z(v0),
    alto: Z(v1),
    fondo: Z(fondo),
    y0: TERRAZA,
    y1,
    techo,
    escalones: { z1: Z(pieEscalon), huella, alza, cuantos },
  });
}

/** Donde acaba el tejado de los cuartos y empieza el de la rampa. */
const CORTE = 14.6;

/** Cuartos del oeste, el macizo con la rampa que sube al piso alto, y el porche que lo une todo. */
function alaOeste() {
  const { u0, u1, v1 } = CUARTOS;
  const v0 = SALON_FUERA.v0;
  const techo = TERRAZA + 3.3;
  bloque('oculta', [u0, u1], [TERRAZA, techo], [v0, v1]);
  bloque('oculta', [u1, RAMPA.u0], [TERRAZA, techo], [v0, SALON_FUERA.v1]);
  fachada([u0, v0], [RAMPA.u0, v0], TERRAZA, techo, [8, 13.55]);
  fachada([u0, v1], [u0, v0], TERRAZA, techo, [13, 18.7, 24.4, 30.1]);
  fachada([u1, v1], [u0, v1], TERRAZA, techo);
  fachada([u1, SALON_FUERA.v1], [u1, v1], TERRAZA, techo, [29.3]);
  fachada([SALON_FUERA.u0, SALON_FUERA.v1], [u1, SALON_FUERA.v1], TERRAZA, techo);
  alero([u0, v1], [u0, v0], ['recto', 'esquina'], ARRIBA);
  alero([u0, v0], [CUARTO_ESTE.u0 - 0.1, v0], ['esquina', 'recto'], { ...ARRIBA, sitios: COLUMNAS.arribaSur });
  const corte = CORTE;
  cubierta([u0 - 0.8, corte + 0.2], [v0 - 0.8, v1 + 0.8], techo, 2.6, planta([u0, corte], [v0, v1]));
  // El tejado de la rampa sube con ella, de sur a norte.
  const lado = SALON_FUERA.u0;
  fachada([lado, SALON_FUERA.v1], [corte - 0.2, SALON_FUERA.v1], techo, techo + 4.3);
  rampa(techo);
  mitad.faldones.push({
    borde: [[X(corte - 0.2), Z(v0 - 0.8)], [X(lado), Z(v0 - 0.8)]],
    cima: [[X(corte - 0.2), Z(SALON_FUERA.v1 + 0.15)], [X(lado), Z(SALON_FUERA.v1 + 0.15)]],
    dentro: [0, -1],
    remates: ['recto', 'pared'],
    y: techo + 0.1,
    alto: 4.2,
  });
}

/** Cuarto que asoma al sureste, con porche al sur y al este. */
function cuartoEste() {
  const { u0, u1, v0, v1 } = CUARTO_ESTE;
  const techo = TERRAZA + 3.3;
  bloque('oculta', [u0, u1], [TERRAZA, techo], [v0, v1]);
  fachada([u0, v0], [u1, v0], TERRAZA, techo, [34.9, 38, 41.1]);
  fachada([u1, v0], [u1, v1], TERRAZA, techo);
  fachada([u1, v1], [u0, v1], TERRAZA, techo);
  fachada([u0, SALON_FUERA.v0], [u0, v0], TERRAZA, techo);
  alero([u0, v0], [u1, v0], ['recto', 'esquina'], { ...ARRIBA, sitios: COLUMNAS.cuartoEste });
  alero([u1, v0], [u1, 12.9], ['esquina', 'recto'], ARRIBA);
  cubierta([u0 - 0.1, u1 + 0.8], [v0 - 0.8, v1 + 0.5], techo, 2.2, planta([u0, u1], [v0, v1]));
}

/** Sala abierta en L, por el norte y el este del salón. */
function salaAbierta() {
  const alto = 3;
  const techo = TERRAZA + alto;
  const [oeste, este, norte] = [11.1, 40.2, 31.4];
  const { salaNorte, salaEste } = COLUMNAS;
  hilera([oeste, norte], [este, norte], TERRAZA, alto, [...salaNorte, este], 0.18);
  hilera([este, norte], [este, 17], TERRAZA, alto, salaEste, 0.18);
  hilera([oeste, 27.2], [36.3, 27.2], TERRAZA, alto, salaNorte, 0.18);
  hilera([36.3, 27.2], [36.3, 17], TERRAZA, alto, salaEste, 0.18);
  const [y0, y1] = [techo - 0.32, techo - 0.01];
  viga([CUARTOS.u1, norte], [41, norte], y0, y1, [...salaNorte, este]);
  viga([este, 32], [este, CUARTO_ESTE.v1], y0, y1, [...salaEste, norte]);
  viga([CUARTOS.u1, 27.2], [este, 27.2], y0, y1, [...salaNorte, este]);
  viga([36.3, norte], [36.3, CUARTO_ESTE.v1], y0, y1, [...salaEste, norte]);
  // Un solo tejado en L: las dos alas se juntan en una lima al noreste y en un valle junto al salón.
  const [o, e, s, n] = [CORTE + 0.1, 41.4, 14.4, 32.6];
  const [ue, vs] = [SALON_FUERA.u1 + 0.02, SALON_FUERA.v1 + 0.02];
  const [cu, cv] = [(ue + e) / 2, (vs + n) / 2];
  const losa = 0.15;
  bloque('techo', [CUARTOS.u1 + 0.9, e], [techo, techo + losa], [vs, n]);
  bloque('techo', [ue, e - 0.02], [techo + 0.005, techo + losa - 0.005], [s, vs + 0.02]);
  techado.push({ ...planta([CUARTOS.u1 + 0.9, e], [vs, n]), y: techo + losa }, { ...planta([ue, e], [s, n]), y: techo + losa });
  const cs = s + (e - cu);
  const agua = (borde: [Punto, Punto], cima: [Punto, Punto], dentro: Punto, remates: [Remate, Remate]) => {
    const juego = ([u, v]: Punto): Punto => [X(u), Z(v)];
    mitad.faldones.push({ borde: [juego(borde[0]), juego(borde[1])], cima: [juego(cima[0]), juego(cima[1])], dentro, remates, y: techo + losa, alto: 2.1 });
  };
  agua([[o, vs], [ue, vs]], [[o, cv], [cu, cv]], [0, -1], ['recto', 'valle']);
  agua([[ue, vs], [ue, s]], [[cu, cv], [cu, cs]], [1, 0], ['valle', 'esquina']);
  agua([[ue, s], [e, s]], [[cu, cs], [cu, cs]], [0, -1], ['esquina', 'esquina']);
  agua([[e, s], [e, n]], [[cu, cs], [cu, cv]], [-1, 0], ['esquina', 'esquina']);
  agua([[e, n], [o, n]], [[cu, cv], [o, cv]], [0, 1], ['esquina', 'recto']);
}

// --- El recinto ---------------------------------------------------------------------------

function recinto() {
  const pieza = (forma: Forma, x: Rango, z: Rango, y: Rango, dejaVer = false) =>
    mitad.piezas.push({ forma, x0: x[0], x1: x[1], y0: y[0], y1: y[1], z0: z[0], z1: z[1], ...(dejaVer && { dejaVer }) });
  // Caballones del camino hundido, que de paso son sus paredes.
  const { medio, hondo, bordillo } = CAMINO;
  pieza('oculta', [-medio - bordillo.ancho, -medio], [CAMINO.norte[0], CAMINO.sur[0]], [-hondo - 1, bordillo.alto]);
  for (const v of [-4.6, -9]) bronce('ding', EJE - 4.1, v, 0);
}

recinto();
terraza();
escaleraDeDentro();
salon();
alaOeste();
cuartoEste();
salaAbierta();
puente();

// --- La otra mitad ---------------------------------------------------------------------------

const espejo = <T extends { x0: number; x1: number }>(p: T): T => ({ ...p, x0: -p.x1, x1: -p.x0 });

// --- Árboles -----------------------------------------------------------------------

export type Especie = 'sofora' | 'sauce' | 'cipres';
export interface Arbol {
  especie: Especie;
  x: number;
  z: number;
  giro: number;
  talla: number;
  /** Cuál de sus dos formas. */
  variante: number;
}

const plantar = (especie: Especie, sitios: [x: number, z: number, talla?: number][]): Arbol[] =>
  sitios.map(([x, z, talla = 1], i) => ({ especie, x, z, talla, giro: (i * 2.4) % 6.28, variante: i % 2 }));

/** El sitio es inventado: no van en espejo, y ninguno tapa la vista del palacio desde el camino. */
export const arboles: Arbol[] = [
  // Viejas y grandes, en el patio.
  ...plantar('sofora', [[-17, 9], [31, 5, 1.08], [-47, 3, 1.05], [68, 8], [-73, -4, 0.92]]),
  // En la cuesta, sin tapar el río.
  ...plantar('sauce', [[-31, 41, 0.92], [44, 44, 0.95], [-88, 52], [96, 50, 1.05]]),
  // A los lados de la puerta del sur.
  ...plantar('cipres', [[-6.6, 61], [6.6, 61, 0.95]]),
  // En los otros patios, lejos de donde irán los palacios 2, 3 y 5.
  ...plantar('sofora', [[118, -22, 1.05], [152, 18], [128, -98, 1.1], [172, -70, 0.95], [-245, -18, 1.08], [-150, -34], [-282, 28, 0.95], [-222, -146], [66, -128, 1.05], [28, -112, 0.95]]),
  ...plantar('sauce', [[-118, -72, 1.05], [186, 40, 0.95], [-300, -96]]),
  // En fila, a los lados del patio.
  ...plantar('cipres', [-46, -35, -24, -13, -2, 9].flatMap((z, i): [number, number, number][] => [[-81.5, z, 0.9 + ((i * 7) % 5) * 0.05], [81.5, z + 1, 0.92 + ((i * 3) % 5) * 0.05]])),
];

/** El tronco no se atraviesa; la cámara sí puede pasar por él. */
const tronco = ({ x, z, talla }: Arbol): Pieza => {
  const r = 0.36 * talla;
  const y = terreno(x, z);
  return { forma: 'oculta', x0: x - r, x1: x + r, z0: z - r, z1: z + r, y0: y - 0.5, y1: y + 3, dejaVer: true };
};

/** Las varas se pueden pisar; la caja, no. */
const palanquin = (): Pieza[] => {
  const { x, z, medio, alto, vara } = PALANQUIN;
  const y = terreno(x, z);
  const bloque = (cx: number, mx: number, mz: number, y1: number): Pieza => ({ forma: 'oculta', x0: cx - mx, x1: cx + mx, z0: z - mz, z1: z + mz, y0: y - 0.2, y1: y + y1, dejaVer: true });
  return [bloque(x, medio.x + 0.05, medio.z + 0.05, alto), ...[-1, 1].map((s) => bloque(x + s * vara.x, vara.r, vara.largo, 2 * vara.r))];
};

/** Quien anda solo rodea el palanquín entero, varas incluidas: pasarles por encima queda mal. */
export const rodeo: Pieza[] = [PALANQUIN].map(({ x, z, vara }) => {
  const y = terreno(x, z);
  const mx = vara.x + vara.r;
  return { forma: 'oculta', x0: x - mx, x1: x + mx, z0: z - vara.largo, z1: z + vara.largo, y0: y - 0.2, y1: y + 1.3, dejaVer: true };
});

/** Los dos machones de tierra de cada puerta. */
export const TORRE = { ancho: 3, medio: 2.1, alto: 5.4 } as const;

/** La muralla de los palacios, con sus puertas cerradas. Se dibuja en src/muralla.ts. */
const muralla = (): Pieza[] => {
  const { x0, x1, z0, z1, medio: m, alto } = MURALLA;
  const muro = (a: Rango, b: Rango, y1: number): Pieza => ({ forma: 'oculta', x0: a[0], x1: a[1], z0: b[0], z1: b[1], y0: -12, y1 });
  const torres = [-1, 1].flatMap((s) => [z0, z1].map((z) => muro([s * PUERTA, s * (PUERTA + TORRE.ancho)].sort((a, b) => a - b) as Rango, [z - TORRE.medio, z + TORRE.medio], terreno(0, z) + TORRE.alto)));
  return [
    muro([x0 - m, x1 + m], [z1 - m, z1 + m], terreno(0, z1) + alto),
    muro([x0 - m, x1 + m], [z0 - m, z0 + m], terreno(0, z0) + alto),
    ...[x0, x1].flatMap((x) => [muro([x - m, x + m], [z0, 45], alto), muro([x - m, x + m], [45, z1], alto - 3)]),
    ...torres,
  ];
};

export const piezas: Pieza[] = [...mitad.piezas, ...mitad.piezas.map(espejo), ...arboles.map(tronco), ...palanquin(), ...muralla()];
export const cubiertas = [...techado, ...techado.map(espejo)];
export const puertas: Puerta[] = [...sol, ...sol.map((p) => ({ ...p, centro: -p.centro }))];
/** Las rampas, con los candiles de su pared. */
export const rampas = mitad.rampas.flatMap((r) => {
  const candiles = mitad.candiles.filter((c) => c.x === r.x0).map((c) => ({ x: c.x + 0.6, y: c.y + 0.1, z: c.z }));
  const una = { x0: r.x0, x1: r.x1, z0: r.fondo, z1: r.entrada };
  return [
    { ...una, candiles },
    { ...espejo(una), candiles: candiles.map((c) => ({ ...c, x: -c.x })) },
  ];
});
/** Punto más alto del palacio. */
export const ALTURA = Math.max(...mitad.tejados.map((t) => t.y + t.alto)) + 1;
