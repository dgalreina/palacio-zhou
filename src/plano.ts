import type { Bloque } from './colisiones';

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
  | 'recinto'
  | 'porton'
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
}

/** Cómo acaba un faldón: en una esquina que sale, en una que entra, o cortado a plomo. */
type Remate = 'esquina' | 'valle' | 'recto';

/** Faldón de teja que baja de la línea `cima` al alero `borde`. */
export interface Faldon {
  borde: [Punto, Punto];
  cima: [Punto, Punto];
  dentro: Punto;
  remates: [Remate, Remate];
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
  puertas: boolean;
}

export interface Viga {
  eje: 'x' | 'z';
  desde: number;
  hasta: number;
  cara: number;
  y0: number;
  y1: number;
  /** Cada cuánto lleva un forro de bronce. */
  paso: number;
}

export interface Suelo extends Planta {
  material: 'piso' | 'losas' | 'cantos' | 'cinabrio' | 'suelo';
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

/** Dónde está cada personaje. `giro` en radianes: 0 mira al sur (+Z). */
export interface Puesto {
  modelo: string;
  x: number;
  y: number;
  z: number;
  giro: number;
}

/** Lo que mide la mitad oeste; blender/palacio.py la construye y el juego le añade su reflejo. */
export const mitad = {
  piezas: [] as Pieza[],
  tejados: [] as Tejado[],
  faldones: [] as Faldon[],
  fachadas: [] as Fachada[],
  vigas: [] as Viga[],
  suelos: [] as Suelo[],
  escaleras: [] as Escalera[],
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
/** Contorno de la terraza: una L. */
const [ANCHO, FONDO] = [57.7, 33];
const [ANCHO_NORTE, FONDO_ESTE] = [42.3, 17.5];
/** Los cuartos de abajo se meten en la terraza y su porche está algo levantado. */
const PORCHE = { y: 0.94, sur: 2.5, hastaU: 31, norte: 29.8, desdeN: 11, hastaN: 40 };
const ESCALERA_OESTE = { centro: 4.2, medio: 1.2 };
const HUECO_ESCALERA = ESCALERA_OESTE.medio + PRETIL + 0.04;
/** Caja de la escalera de dentro, junto al centro del palacio. */
const POZO = { u0: 54.5, u1: 57.45, v0: 2.8, v1: 13.5, entrada: 4.9 };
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
const CENTRO_U = (SALON_FUERA.u0 + SALON_FUERA.u1) / 2;
export const CENTRO_SALON = { x: X(CENTRO_U), z: (SALON.z0 + SALON.z1) / 2 };

/** Muro que cierra el recinto, por su cara de dentro. */
export const RECINTO: Planta = { x0: -86, x1: 86, z0: Z(54), z1: Z(-42) };

export const INICIO = { x: 0, y: 0, z: 9 };

/** ¿Cae este punto en la mitad del este? */
export const enMitadEste = (x: number) => x > 0;

export const personajes: Puesto[] = [{ modelo: 'cortesano', x: CENTRO_SALON.x + 2.3, y: TERRAZA, z: CENTRO_SALON.z + 0.6, giro: -0.3 }];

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

function hilera([u0, v0]: Punto, [u1, v1]: Punto, y: number, alto: number, paso = 3, r = 0.15) {
  const us = reparte(u0, u1, u0 === u1 ? Infinity : paso);
  const vs = reparte(v0, v1, v0 === v1 ? Infinity : paso);
  if (u0 === u1) for (const v of vs) columna(u0, v, y, alto, r);
  else for (const u of us) columna(u, v0, y, alto, r);
}

function viga([u0, v0]: Punto, [u1, v1]: Punto, y0: number, y1: number, paso = 3) {
  const comun = { y0, y1, paso };
  if (v0 === v1) mitad.vigas.push({ eje: 'x', desde: X(Math.min(u0, u1)), hasta: X(Math.max(u0, u1)), cara: Z(v0), ...comun });
  else mitad.vigas.push({ eje: 'z', desde: Z(Math.max(v0, v1)), hasta: Z(Math.min(v0, v1)), cara: X(u0), ...comun });
}

function baranda([u0, v0]: Punto, [u1, v1]: Punto, y: number) {
  const g = 0.05;
  const [u, v]: [Rango, Rango] = v0 === v1 ? [[Math.min(u0, u1), Math.max(u0, u1)], [v0 - g, v0 + g]] : [[u0 - g, u0 + g], [Math.min(v0, v1), Math.max(v0, v1)]];
  bloque('baranda', u, [y, y + 0.85], v, true);
}

/** Pared recorrida de `a` a `b` dejando el edificio a la izquierda. */
function fachada(a: Punto, b: Punto, suelo: number, techo: number, puertas = false) {
  const [n1, n2] = normal(a, b);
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
}

/** Galería contra una pared: columnas, viga, techo y faldón de teja. */
function alero(a: Punto, b: Punto, remates: [Remate, Remate], { y, techo, columnas, vuelo, arriba }: Alero) {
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
  hilera(fila(c0, remates[0], 1), fila(c1, remates[1], -1), y, techo);
  viga(c0, c1, y + techo - 0.3, y + techo - 0.02);
  const [e0, e1] = linea(vuelo);
  const rango = (i: 0 | 1): Rango => [Math.min(a[i], b[i], e0[i], e1[i]), Math.max(a[i], b[i], e0[i], e1[i])];
  // En una esquina entrante el techo llega hasta la pared: las dos galerías se solapan sin verse.
  bloque('techo', rango(0), [y + techo, y + techo + 0.15], rango(1));
  techado.push({ ...planta(rango(0), rango(1)), y: arriba });
  const juego = ([u, v]: Punto): Punto => [X(u), Z(v)];
  mitad.faldones.push({
    borde: [juego(e0), juego(e1)],
    cima: [juego(a), juego(b)],
    dentro: [-n[0] || 0, n[1] || 0],
    remates,
    y: y + techo + 0.15,
    alto: arriba - (y + techo + 0.15),
  });
}

/** Techo plano, que también frena la cámara, con un tejado a cuatro aguas encima. */
function cubierta(u: Rango, v: Rango, y: number, alto: number, apoyo: Planta, losa = 0.3) {
  bloque('techo', u, [y, y + losa], v);
  mitad.tejados.push({ ...planta(u, v), y: y + losa, alto, losa, apoyo });
  techado.push({ ...planta(u, v), y: y + losa });
}

/** Escalinata con pretil a los lados. `borde` y `centro`, en medidas del plano. */
function escalinata(eje: 'u' | 'v', sentido: 1 | -1, centro: number, medio: number, borde: number, y0: number, y1: number, huella = HUELLA, contrahuella = 0.2) {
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
  const enV = eje === 'v';
  mitad.escaleras.push({
    eje: enV ? 'z' : 'x',
    sentido: (enV ? -sentido : sentido) as 1 | -1,
    centro: enV ? X(centro) : Z(centro),
    medio,
    borde: enV ? Z(borde) : X(borde),
    largo: cuantos * huella,
    y0,
    y1,
  });
}

/** Objeto de bronce de planta redonda: caldero ritual o lámpara de pie. */
function bronce(forma: 'ding' | 'lampara', u: number, v: number, y: number) {
  const [r, alto] = forma === 'ding' ? [0.45, 1] : [0.16, 1.4];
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
  for (const [u, v, pared, borde, s] of [
    [[0, hastaU], [0, sur], sur, 0, -1],
    [[desdeN, hastaN], [norte, FONDO], norte, FONDO, 1],
  ] as [Rango, Rango, number, number, 1 | -1][]) {
    bloque('zocalo', u, [0, y], v);
    bloque('techo', u, [TERRAZA - 0.4, TERRAZA - 0.02], v);
    techado.push({ ...planta(u, v), y: TERRAZA });
    suelo('losas', u, v, y);
    if (s < 0) fachada([u[0], pared], [u[1], pared], y, TERRAZA - 0.4, true);
    else fachada([u[1], pared], [u[0], pared], y, TERRAZA - 0.4, true);
    const filo = borde - s * 0.2;
    hilera([u[0] + 0.2, filo], [u[1] - 0.2, filo], y, TERRAZA - 0.4 - y, 3.8, 0.17);
    viga([u[0], filo], [u[1], filo], TERRAZA - 0.72, TERRAZA - 0.42);
    // Frente del porche, con sus dos subidas.
    const subidas = s < 0 ? [8.3, 22.2] : [14.6, 28.6];
    // Cortas, para que quede paso entre ellas y las columnas de la galería. Con peldaños
    // tan estrechos, dos juntos no pueden pasar de ESCALON (colisiones.ts) o la frenan.
    for (const c of subidas) escalinata('v', s, c, 0.9, borde, 0, y, 0.22, 0.157);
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
  const lados: [Punto, Punto, [Remate, Remate]][] = [
    [[0, 0], [ANCHO, 0], ['esquina', 'esquina']],
    [[ANCHO, 0], [ANCHO, FONDO_ESTE], ['esquina', 'esquina']],
    [[ANCHO, FONDO_ESTE], [ANCHO_NORTE, FONDO_ESTE], ['esquina', 'valle']],
    [[ANCHO_NORTE, FONDO_ESTE], [ANCHO_NORTE, FONDO], ['valle', 'esquina']],
    [[ANCHO_NORTE, FONDO], [0, FONDO], ['esquina', 'esquina']],
    [[0, FONDO], [0, e1], ['esquina', 'recto']],
    [[0, e0], [0, 0], ['recto', 'esquina']],
  ];
  for (const [a, b, r] of lados) alero(a, b, r, g);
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
  for (const [material, m0, m1] of [['losas', 0, 2.5], ['cantos', 2.5, 3.3]] as ['losas' | 'cantos', number, number][]) {
    const h = material === 'losas' ? 0.014 : 0.01;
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
  baranda([b, b], [ANCHO - b, b], TERRAZA);
  baranda([ANCHO - b, b + 0.05], [ANCHO - b, PUENTE[0]], TERRAZA);
  baranda([ANCHO - b, PUENTE[1]], [ANCHO - b, FONDO_ESTE - b], TERRAZA);
  baranda([ANCHO_NORTE - b, FONDO_ESTE - b], [ANCHO - b, FONDO_ESTE - b], TERRAZA);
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
  suelo('losas', [u0, ANCHO], [v0, v1 - cuantos * huella], 0.014);
  // Muro que la separa de la galería, y viga sobre la entrada.
  bloque('oculta', [u1, ANCHO], [0, TERRAZA], [entrada, v1], true);
  suelo('piso', [u1, ANCHO], [entrada, v1], TERRAZA);
  bloque('techo', [u1, ANCHO], [2.45, TERRAZA], [v0, entrada], true);
  fachada([u0, v1], [u0, v0], 0, TERRAZA - 0.02);
  mitad.fachadas.at(-1)!.fuera = 1;
  fachada([u1, v1], [u1, entrada], 0, TERRAZA - 0.02);
  fachada([u1, v0], [u0, v0], 0, TERRAZA - 0.02);
  baranda([u0 - 0.1, v0 - 0.1], [u0 - 0.1, v1], TERRAZA);
  baranda([u0 - 0.1, v0 - 0.1], [ANCHO - 0.25, v0 - 0.1], TERRAZA);
  // Templete que la cubre.
  const v: Rango = [1.9, 12.9];
  for (const u of [u0 - 0.35, ANCHO - 0.4]) {
    hilera([u, 2.5], [u, 12.4], TERRAZA, 2.45, 3.3, 0.13);
    viga([u, 2.1], [u, 12.7], TERRAZA + 2.15, TERRAZA + 2.43);
  }
  cubierta([u0 - 1.1, ANCHO + 0.5], v, TERRAZA + 2.45, 1.35, planta([u0 - 0.35, ANCHO - 0.4], [2.5, 12.4]), 0.15);
}

/** Paso cubierto que sale de la sala abierta y cruza a la otra mitad. */
function puente() {
  const [v0, v1] = PUENTE;
  const medio = (v0 + v1) / 2;
  const desde = 41.2;
  bloque('techo', [ANCHO, EJE], [TERRAZA - 0.35, TERRAZA - 0.01], [v0, v1]);
  suelo('suelo', [ANCHO, EJE], [v0, v1], TERRAZA);
  for (const v of [v0 + 0.15, v1 - 0.15]) {
    hilera([42, v], [61.2, v], TERRAZA, 2.45, 3.2);
    viga([desde, v], [EJE, v], TERRAZA + 2.15, TERRAZA + 2.43, 3.2);
    viga([ANCHO, v], [EJE, v], TERRAZA - 0.75, TERRAZA - 0.36, 1.7);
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

  // Piso alto, cerrado por ahora, con balcón al sur.
  bloque('techo', [u0, u1], [alto[1], PISO_ALTO], [v0, v1]);
  bloque('techo', [u0 - 0.3, u1 + 0.3], [alto[1], PISO_ALTO], [v0 - 1.2, v0]);
  baranda([u0 - 0.2, v0 - 1.1], [u1 + 0.2, v0 - 1.1], PISO_ALTO);
  const techo = 12.9;
  bloque('oculta', [u0, u1], [PISO_ALTO, techo], [v0, v1]);
  fachada([u0, v0], [u1, v0], PISO_ALTO, techo, true);
  fachada([u1, v0], [u1, v1], PISO_ALTO, techo);
  fachada([u1, v1], [u0, v1], PISO_ALTO, techo);
  fachada([u0, v1], [u0, v0], PISO_ALTO, techo);
  cubierta([u0 - 2.1, u1 + 2.1], [v0 - 2.4, v1 + 2.4], techo, 3.7, planta([u0, u1], [v0, v1]));
}

/** Cuartos del oeste, el macizo con la rampa que sube al piso alto, y el porche que lo une todo. */
function alaOeste() {
  const { u0, u1, v1 } = CUARTOS;
  const v0 = SALON_FUERA.v0;
  const techo = TERRAZA + 3.3;
  bloque('oculta', [u0, u1], [TERRAZA, techo], [v0, v1]);
  bloque('oculta', [u1, SALON_FUERA.u0], [TERRAZA, techo], [v0, SALON_FUERA.v1]);
  fachada([u0, v0], [SALON_FUERA.u0, v0], TERRAZA, techo, true);
  fachada([u0, v1], [u0, v0], TERRAZA, techo, true);
  fachada([u1, v1], [u0, v1], TERRAZA, techo);
  fachada([u1, SALON_FUERA.v1], [u1, v1], TERRAZA, techo, true);
  fachada([SALON_FUERA.u0, SALON_FUERA.v1], [u1, SALON_FUERA.v1], TERRAZA, techo);
  alero([u0, v1], [u0, v0], ['recto', 'esquina'], ARRIBA);
  alero([u0, v0], [CUARTO_ESTE.u0 - 0.1, v0], ['esquina', 'recto'], ARRIBA);
  const corte = 14.6;
  cubierta([u0 - 0.8, corte + 0.2], [v0 - 0.8, v1 + 0.8], techo, 2.6, planta([u0, corte], [v0, v1]));
  // El tejado de la rampa sube con ella, de sur a norte.
  const lado = SALON_FUERA.u0;
  fachada([lado, SALON_FUERA.v1], [corte, SALON_FUERA.v1], techo, techo + 3.9);
  bloque('oculta', [corte, lado], [techo, techo + 1.5], [v0, SALON_FUERA.v1]);
  bloque('oculta', [corte, lado], [techo + 1.5, 12], [v0 + 6, SALON_FUERA.v1]);
  mitad.faldones.push({
    borde: [[X(corte - 0.2), Z(v0 - 0.8)], [X(lado), Z(v0 - 0.8)]],
    cima: [[X(corte - 0.2), Z(SALON_FUERA.v1 + 0.5)], [X(lado), Z(SALON_FUERA.v1 + 0.5)]],
    dentro: [0, -1],
    remates: ['recto', 'recto'],
    y: techo + 0.1,
    alto: 4.2,
  });
}

/** Cuarto que asoma al sureste, con porche al sur y al este. */
function cuartoEste() {
  const { u0, u1, v0, v1 } = CUARTO_ESTE;
  const techo = TERRAZA + 3.3;
  bloque('oculta', [u0, u1], [TERRAZA, techo], [v0, v1]);
  fachada([u0, v0], [u1, v0], TERRAZA, techo, true);
  fachada([u1, v0], [u1, v1], TERRAZA, techo);
  fachada([u1, v1], [u0, v1], TERRAZA, techo);
  fachada([u0, SALON_FUERA.v0], [u0, v0], TERRAZA, techo);
  alero([u0, v0], [u1, v0], ['recto', 'esquina'], ARRIBA);
  alero([u1, v0], [u1, 12.9], ['esquina', 'recto'], ARRIBA);
  cubierta([u0 - 0.1, u1 + 0.8], [v0 - 0.8, v1 + 0.5], techo, 2.2, planta([u0, u1], [v0, v1]));
}

/** Sala abierta en L, por el norte y el este del salón. */
function salaAbierta() {
  const alto = 3;
  const techo = TERRAZA + alto;
  const [oeste, este, norte] = [11.1, 40.2, 31.4];
  hilera([oeste, norte], [este, norte], TERRAZA, alto, 2.9, 0.18);
  hilera([este, norte], [este, 17], TERRAZA, alto, 2.9, 0.18);
  hilera([oeste, 27.2], [36.3, 27.2], TERRAZA, alto, 2.9, 0.18);
  hilera([36.3, 27.2], [36.3, 17], TERRAZA, alto, 2.6, 0.18);
  const [y0, y1] = [techo - 0.32, techo - 0.01];
  viga([CUARTOS.u1, norte], [41, norte], y0, y1, 2.9);
  viga([este, 32], [este, 14.6], y0, y1, 2.9);
  viga([CUARTOS.u1, 27.2], [este, 27.2], y0, y1, 2.9);
  viga([36.3, norte], [36.3, 14.6], y0, y1, 2.9);
  const apoyoNorte = planta([CUARTOS.u1, este], [SALON_FUERA.v1, norte]);
  const apoyoEste = planta([SALON_FUERA.u1, este], [14.5, norte]);
  cubierta([CUARTOS.u1 + 0.9, 41.4], [SALON_FUERA.v1 + 0.02, 32.6], techo, 2, apoyoNorte);
  cubierta([SALON_FUERA.u1 + 0.02, 41.38], [14.4, 32.58], techo + 0.005, 1.95, apoyoEste);
}

// --- El recinto ---------------------------------------------------------------------------

function recinto() {
  const { x0, z0, z1 } = RECINTO;
  const alto: Rango = [0, 3.6];
  const g = 0.8;
  const pieza = (forma: Forma, x: Rango, z: Rango, y: Rango) => mitad.piezas.push({ forma, x0: x[0], x1: x[1], y0: y[0], y1: y[1], z0: z[0], z1: z[1] });
  pieza('recinto', [x0 - g, x0], [z0, z1], alto);
  pieza('recinto', [x0 - g, 0], [z0 - g, z0], alto);
  pieza('recinto', [x0 - g, 0], [z1, z1 + g], alto);
  // Media puerta, cerrada: la otra media la pone el espejo.
  pieza('porton', [-2, 0], [z1 - 0.15, z1], [0, 3.2]);
  mitad.suelos.push({ material: 'losas', x0: -3, x1: 0, z0: Z(FONDO_ESTE + 3.3), z1: z1 - 0.3, y: 0.008 });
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

export const piezas: Pieza[] = [...mitad.piezas, ...mitad.piezas.map(espejo)];
export const cubiertas = [...techado, ...techado.map(espejo)];
export const puertas: Puerta[] = [...sol, ...sol.map((p) => ({ ...p, centro: -p.centro }))];
/** Punto más alto del palacio. */
export const ALTURA = Math.max(...mitad.tejados.map((t) => t.y + t.alto)) + 1;
