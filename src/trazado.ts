import type { Bloque } from './colisiones';

// Con qué se traza un palacio: columnas, vigas, paredes, aleros, tejados y escalinatas. De cada pieza salen sus colisiones, y
// blender/palacio.py la viste con las mismas medidas.
//
// Medidas del plano: `u` va hacia el este desde el borde de la terraza y `v` hacia el norte desde su frente. En el juego, este
// es +X y norte es -Z.

export type Rango = [number, number];
export type Punto = [number, number];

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
  | 'tinaja'
  | 'pozo'
  | 'lena'
  /** Solo estorba: lo que se ve de ella lo ponen las fachadas, los suelos y los tejados. */
  | 'oculta';

export interface Pieza extends Bloque {
  forma: Forma;
  /** Un peldaño: hacia dónde mira, en el juego. */
  mira?: 'x+' | 'x-' | 'z+' | 'z-';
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
export type Remate = 'esquina' | 'valle' | 'recto' | 'pared';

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
  /** De una galería que no va pegada a la terraza. */
  suelto?: boolean;
  /** Altura de la terraza que tiene encima, si lleva filo de losas y no es la de 4,9 m. */
  filo?: number;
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
  /** Una pared pintada: sin la banda de media altura y con los postes justo ahí. */
  postes?: number[];
  /** Tramo, a lo largo de su eje, que va en una malla suelta («fachada-cuarto»): el de un cuarto abierto. */
  aparte?: Rango;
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

export interface Hueco {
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

/** Escena pintada en una pared: `fuera` es hacia dónde mira, `escena`, cuál de las cuatro, y `volver`, si va hacia la izquierda. */
export interface Mural {
  eje: 'x' | 'z';
  centro: number;
  cara: number;
  fuera: 1 | -1;
  y: number;
  ancho: number;
  escena: number;
  volver: boolean;
}

/** Todo lo que compone un palacio. */
export const nueva = () => ({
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
  murales: [] as Mural[],
  /** Lo que queda a cubierto, para saber cuánta luz del cielo llega. */
  techado: [] as (Planta & { y: number })[],
  /** Columnas ya puestas. */
  puestas: new Set<string>(),
});
export type Obra = ReturnType<typeof nueva>;

/** El palacio que se está trazando, y dónde caen en el juego el borde oeste de su terraza y su frente. */
export let obra: Obra;
let [oeste, frente] = [0, 0];
export function trazar(cual: Obra, borde: number, sur: number) {
  obra = cual;
  [oeste, frente] = [borde, sur];
}
export const X = (u: number) => u + oeste;
export const Z = (v: number) => frente - v;

export const HUELLA = 0.35;
export const PRETIL = 0.32;
export const GROSOR = 0.5;

export const planta = ([u0, u1]: Rango, [v0, v1]: Rango): Planta => ({ x0: X(u0), x1: X(u1), z0: Z(v1), z1: Z(v0) });

export const tramo = (a: number, b: number, vanos: number) => Array.from({ length: vanos + 1 }, (_, k) => a + ((b - a) * k) / vanos);

// --- Piezas sueltas --------------------------------------------------------------

export function bloque(forma: Forma, u: Rango, [y0, y1]: Rango, v: Rango, dejaVer = false) {
  obra.piezas.push({ forma, ...planta(u, v), y0, y1, ...(dejaVer && { dejaVer }) });
}

export function suelo(material: Suelo['material'], u: Rango, v: Rango, y: number) {
  obra.suelos.push({ material, ...planta(u, v), y });
}

export function columna(u: number, v: number, y: number, alto: number, r = 0.15) {
  const clave = [u, v, y].map((n) => n.toFixed(1)).join();
  if (obra.puestas.has(clave)) return; // Las de esquina son de dos lados a la vez.
  obra.puestas.add(clave);
  bloque('columna', [u - r, u + r], [y, y + alto], [v - r, v + r], true);
}

export const reparte = (a: number, b: number, paso: number) => {
  const n = Math.max(1, Math.round(Math.abs(b - a) / paso));
  return Array.from({ length: n + 1 }, (_, k) => a + ((b - a) * k) / n);
};

/** Un paso, para repartir por igual, o la lista de sitios, cuando hay escaleras o puertas que dejar libres. */
type Sitios = number | number[];

/** Hilera de columnas; devuelve sus sitios para que la viga ponga encima los bronces. */
export function hilera([u0, v0]: Punto, [u1, v1]: Punto, y: number, alto: number, sitios: Sitios = 3, r = 0.15) {
  const enV = u0 === u1;
  const donde = typeof sitios === 'number' ? (enV ? reparte(v0, v1, sitios) : reparte(u0, u1, sitios)) : sitios;
  for (const s of donde) columna(enV ? u0 : s, enV ? s : v0, y, alto, r);
  return donde;
}

export function viga([u0, v0]: Punto, [u1, v1]: Punto, y0: number, y1: number, sitios: Sitios = 3) {
  const enU = v0 === v1;
  const [a, b] = enU ? [Math.min(u0, u1), Math.max(u0, u1)] : [Math.min(v0, v1), Math.max(v0, v1)];
  const donde = typeof sitios === 'number' ? reparte(a + 0.3, b - 0.3, sitios) : sitios.filter((s) => s > a - 0.01 && s < b + 0.01);
  const comun = { y0, y1, herrajes: donde.map(enU ? X : Z) };
  if (enU) obra.vigas.push({ eje: 'x', desde: X(Math.min(u0, u1)), hasta: X(Math.max(u0, u1)), cara: Z(v0), ...comun });
  else obra.vigas.push({ eje: 'z', desde: Z(Math.max(v0, v1)), hasta: Z(Math.min(v0, v1)), cara: X(u0), ...comun });
}

export function baranda([u0, v0]: Punto, [u1, v1]: Punto, y: number) {
  const g = 0.05;
  const [u, v]: [Rango, Rango] = v0 === v1 ? [[Math.min(u0, u1), Math.max(u0, u1)], [v0 - g, v0 + g]] : [[u0 - g, u0 + g], [Math.min(v0, v1), Math.max(v0, v1)]];
  bloque('baranda', u, [y, y + 0.85], v, true);
}

/** Pared recorrida de `a` a `b` dejando el edificio a la izquierda. */
export function fachada(a: Punto, b: Punto, suelo: number, techo: number, sitios: number[] = []) {
  const [n1, n2] = normal(a, b);
  const puertas = sitios.map(n1 === 0 ? X : Z);
  obra.fachadas.push(
    n1 === 0
      ? { eje: 'x', desde: X(Math.min(a[0], b[0])), hasta: X(Math.max(a[0], b[0])), cara: Z(a[1]), fuera: n2 < 0 ? 1 : -1, suelo, techo, puertas }
      : { eje: 'z', desde: Z(Math.max(a[1], b[1])), hasta: Z(Math.min(a[1], b[1])), cara: X(a[0]), fuera: n1 > 0 ? 1 : -1, suelo, techo, puertas },
  );
}

/** Hacia fuera, para quien recorre el contorno con el edificio a la izquierda. */
export const normal = (a: Punto, b: Punto): Punto => [Math.sign(b[1] - a[1]), -Math.sign(b[0] - a[0]) || 0];

export interface Alero {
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
  filo?: number;
  suelto?: boolean;
}

/** Galería contra una pared: columnas, viga, techo y faldón de teja. */
export function alero(a: Punto, b: Punto, remates: [Remate, Remate], { y, techo, columnas, vuelo, arriba, sitios, visto, abierto, filo, suelto }: Alero) {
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
  obra.techado.push({ ...planta(rango(0), rango(1)), y: arriba });
  const juego = ([u, v]: Punto): Punto => [X(u), Z(v)];
  obra.faldones.push({
    borde: [juego(e0), juego(e1)],
    cima: [juego(a), juego(b)],
    dentro: [-n[0] || 0, n[1] || 0],
    remates,
    y: y + techo + 0.15,
    alto: arriba - (y + techo + 0.15),
    ...(visto && { visto }),
    ...(filo && { filo }),
    ...(suelto && { suelto }),
    ...(abierto && { cortes: abierto.map(X) }),
  });
}

/** Techo plano, que también frena la cámara, con un tejado a cuatro aguas encima. */
export function cubierta(u: Rango, v: Rango, y: number, alto: number, apoyo: Planta, losa = 0.3, hueco?: [Rango, Rango]) {
  if (hueco) {
    const [[a0, a1], [b0, b1]] = hueco;
    bloque('techo', u, [y, y + losa], [v[0], b0]);
    bloque('techo', u, [y, y + losa], [b1, v[1]]);
    bloque('techo', [u[0], a0], [y, y + losa], [b0, b1]);
    bloque('techo', [a1, u[1]], [y, y + losa], [b0, b1]);
  } else bloque('techo', u, [y, y + losa], v);
  obra.tejados.push({ ...planta(u, v), y: y + losa, alto, losa, apoyo, ...(hueco && { abierto: planta(...hueco) }) });
  obra.techado.push({ ...planta(u, v), y: y + losa });
}

/** Escalinata con pretil a los lados. `borde` y `centro`, en medidas del plano. */
export function escalinata(eje: 'u' | 'v', sentido: 1 | -1, centro: number, medio: number, borde: number, y0: number, y1: number, huella = HUELLA, contrahuella = 0.2, machones = true) {
  const escalones = Math.round((y1 - y0) / contrahuella);
  const alza = (y1 - y0) / escalones;
  const cuantos = escalones - 1;
  const poner = (forma: Forma, ancho: Rango, alto: Rango, i: number) => {
    const lejos = borde + sentido * (cuantos - i) * huella;
    const fondo: Rango = [Math.min(lejos, lejos - sentido * huella), Math.max(lejos, lejos - sentido * huella)];
    bloque(forma, eje === 'v' ? ancho : fondo, alto, eje === 'v' ? fondo : ancho, true);
    if (forma === 'peldano') obra.piezas.at(-1)!.mira = eje === 'v' ? (sentido < 0 ? 'z+' : 'z-') : sentido > 0 ? 'x+' : 'x-';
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
  obra.escaleras.push({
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
export function bronce(forma: 'ding' | 'lampara' | 'hu', u: number, v: number, y: number) {
  const [r, alto] = forma === 'ding' ? [0.45, 1] : forma === 'hu' ? [0.26, 0.8] : [0.16, 1.4];
  bloque(forma, [u - r, u + r], [y, y + alto], [v - r, v + r], true);
}

/** Cosas de patio: tinaja de barro, pozo o montón de leña. */
export function trasto(forma: 'tinaja' | 'pozo' | 'lena', u: number, v: number, y = 0) {
  const [mu, mv, alto] = { tinaja: [0.36, 0.36, 0.92], pozo: [0.85, 0.62, 0.7], lena: [1.1, 0.42, 0.95] }[forma];
  bloque(forma, [u - mu, u + mu], [y, y + alto], [v - mv, v + mv], true);
}

/** Muro a lo largo de `eje`, abierto en los huecos y con dintel sobre ellos. `cara` es su obra. */
export function muro(eje: 'u' | 'v', [desde, hasta]: Rango, cara: number, [y0, y1]: Rango, huecos: Hueco[], alto: number) {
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

