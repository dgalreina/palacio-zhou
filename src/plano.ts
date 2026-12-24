import type { Bloque } from './colisiones';

// Plano del palacio, en metros. Norte es -Z y este es +X.
// Aquí están las colisiones; blender/palacio.py viste estas mismas medidas.

export type Material = 'tierra' | 'muro' | 'madera' | 'laca' | 'teja' | 'bronce';

export interface Pieza extends Bloque {
  material: Material;
  /** `zanca` es el pretil de una escalinata, que Blender dibuja entero a partir de `escaleras`. */
  forma?: 'columna' | 'ding' | 'lampara' | 'peldano' | 'zanca' | 'baranda';
}

interface Planta {
  x0: number;
  x1: number;
  z0: number;
  z1: number;
}

export interface Tejado extends Planta {
  y: number;
  alto: number;
  /** Dónde acaba por arriba, si no llega a cumbrera: los faldones van del borde a este rectángulo. */
  cima?: Planta;
  /** Cuerpo de madera que asoma sobre la cima y sostiene el tejado siguiente. */
  cuello?: number;
  /** Lo que hay debajo, cuando no son muros del plano. */
  apoyo?: Planta;
}

/** Escalinata que baja por `eje` hacia `sentido`; `borde` es el filo de la terraza a la que llega. */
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

export const INICIO = { x: 0, y: 0, z: 9 };

/** Las tres terrazas del palacio, de abajo arriba: altura, medio ancho, frente (sur) y fondo. */
export const TERRAZAS = [
  { y: 1, medio: 22, frente: -17, fondo: -53 },
  { y: 4.2, medio: 18, frente: -25, fondo: -51 },
  { y: 7.4, medio: 14, frente: -33, fondo: -49 },
];
/** Suelo del salón del trono y cara de sus puertas. */
export const TRONO = { y: TERRAZAS[2].y, z: -37 };

/** El salón del este es el otro sitio cubierto: ¿está ahí este punto? */
export const enSalonEste = (x: number, z: number) => x > 15 && z > -12;

/** Dónde está cada personaje. `giro` en radianes: 0 mira al sur (+Z). */
export interface Puesto {
  modelo: string;
  x: number;
  y: number;
  z: number;
  giro: number;
}

export const personajes: Puesto[] = [{ modelo: 'cortesano', x: 1.9, y: TRONO.y, z: TRONO.z - 5.7, giro: -0.3 }];

/** Vano de una puerta en un muro que corre a lo largo de `eje`; `alero`, hasta dónde sale el techo. */
export interface Puerta extends Hueco {
  eje: 'x' | 'z';
  cara: number;
  y: number;
  alto: number;
  alero: { hasta: number; y: number };
}

export const puertas: Puerta[] = [];
export const piezas: Pieza[] = [];
export const tejados: Tejado[] = [];
export const escaleras: Escalera[] = [];

const GROSOR = 0.5;
const ALTO_MURO = 4.5;
const ALTO_PUERTA = 3;
/** El salón del trono es más alto que los demás. */
const TRONO_MURO = 5.2;
const TRONO_PUERTA = 3.2;
const HUELLA = 0.35;
const CONTRAHUELLA = 0.2;
const PRETIL = 0.32;

type Rango = [number, number];

function bloque(material: Material, [x0, x1]: Rango, [y0, y1]: Rango, [z0, z1]: Rango) {
  piezas.push({ material, x0, x1, y0, y1, z0, z1 });
}

function columna(x: number, z: number, y: number, alto = ALTO_MURO, r = 0.22) {
  piezas.push({
    material: 'laca',
    forma: 'columna',
    dejaVer: true,
    x0: x - r,
    x1: x + r,
    y0: y,
    y1: y + alto,
    z0: z - r,
    z1: z + r,
  });
}

/** Escalinata con pretil a los lados, desde `y0` hasta la terraza de altura `y1`. */
function escalinata(eje: 'x' | 'z', sentido: 1 | -1, centro: number, medio: number, borde: number, y0: number, y1: number) {
  const peldanos = Math.round((y1 - y0) / CONTRAHUELLA) - 1;
  const poner = (forma: 'peldano' | 'zanca', ancho: Rango, alto: Rango, i: number) => {
    const lejos = borde + sentido * (peldanos - i) * HUELLA;
    const fondo: Rango = [Math.min(lejos, lejos - sentido * HUELLA), Math.max(lejos, lejos - sentido * HUELLA)];
    const [x, z] = eje === 'z' ? [ancho, fondo] : [fondo, ancho];
    piezas.push({ material: 'tierra', forma, dejaVer: true, x0: x[0], x1: x[1], y0: alto[0], y1: alto[1], z0: z[0], z1: z[1] });
  };
  for (let i = 0; i < peldanos; i++) {
    const y = y0 + (i + 1) * CONTRAHUELLA;
    poner('peldano', [centro - medio, centro + medio], [y - CONTRAHUELLA, y], i);
    poner('zanca', [centro - medio - PRETIL, centro - medio], [y0, y + 0.6], i);
    poner('zanca', [centro + medio, centro + medio + PRETIL], [y0, y + 0.6], i);
  }
  escaleras.push({ eje, sentido, centro, medio, borde, largo: peldanos * HUELLA, y0, y1 });
}

function baranda(x: Rango, z: Rango, y: number) {
  piezas.push({ material: 'laca', forma: 'baranda', dejaVer: true, x0: x[0], x1: x[1], y0: y, y1: y + 0.85, z0: z[0], z1: z[1] });
}

/** Objeto de bronce de planta redonda: caldero ritual o lámpara de pie. */
function bronce(forma: 'ding' | 'lampara', x: number, z: number, y: number) {
  const [r, alto] = forma === 'ding' ? [0.45, 1] : [0.16, 1.4];
  piezas.push({
    material: 'bronce',
    forma,
    dejaVer: true,
    x0: x - r,
    x1: x + r,
    y0: y,
    y1: y + alto,
    z0: z - r,
    z1: z + r,
  });
}

/** Apunta por dónde puede entrar el sol. */
function darLuz(eje: 'x' | 'z', cara: number, y: number, hasta: number, huecos: Hueco[], alto = ALTO_MURO, puerta = ALTO_PUERTA) {
  for (const h of huecos) puertas.push({ ...h, eje, cara, y, alto: puerta, alero: { hasta, y: y + alto } });
}

/** Muro a lo largo de `eje`, abierto en los huecos y con dintel sobre ellos. */
function muro(eje: 'x' | 'z', [desde, hasta]: Rango, cara: number, y: number, huecos: Hueco[] = [], alto = ALTO_MURO, puerta = ALTO_PUERTA) {
  const grueso: Rango = [cara - GROSOR / 2, cara + GROSOR / 2];
  const tramo = (material: Material, largo: Rango, altura: Rango) =>
    eje === 'x' ? bloque(material, largo, altura, grueso) : bloque(material, grueso, altura, largo);
  // Medio grosor de más en cada extremo para cerrar las esquinas.
  let inicio = desde - GROSOR / 2;
  for (const { centro, ancho } of [...huecos].sort((a, b) => a.centro - b.centro)) {
    tramo('muro', [inicio, centro - ancho / 2], [y, y + alto]);
    tramo('madera', [centro - ancho / 2, centro + ancho / 2], [y + puerta, y + alto]);
    inicio = centro + ancho / 2;
  }
  tramo('muro', [inicio, hasta + GROSOR / 2], [y, y + alto]);
}

/** Techo plano, que también frena la cámara, con el tejado encima. */
function cubierta(x: Rango, z: Rango, y: number, alto: number) {
  bloque('madera', x, [y, y + 0.3], z);
  tejados.push({ x0: x[0], x1: x[1], z0: z[0], z1: z[1], y: y + 0.3, alto });
}

/** Centro de cada una de las dos escalinatas: la del este para el anfitrión y la del oeste para los invitados. */
const SUBIDAS = [-6, 6];
const MEDIA_SUBIDA = 1.75;
/** Lo que ocupa una escalinata con sus pretiles, a cada lado de su centro. */
const HUECO_SUBIDA = MEDIA_SUBIDA + PRETIL;

const GALERIA = { columnas: 2.2, alero: 2.9, techo: 2.45 };

/** Tres terrazas de tierra apisonada; contra cada escalón, una galería con tejado. */
function terrazas() {
  TERRAZAS.forEach(({ y, medio, frente, fondo }, i) => {
    const y0 = i ? TERRAZAS[i - 1].y : 0;
    bloque('tierra', [-medio, medio], [y0, y], [fondo, frente]);
    for (const centro of SUBIDAS) escalinata('z', 1, centro, MEDIA_SUBIDA, frente, y0, y);
    if (!i) return;
    const hueco = HUECO_SUBIDA + 0.04;
    const filo: Rango = [frente - 0.22, frente - 0.12];
    baranda([-medio + 0.12, -6 - hueco], filo, y);
    baranda([-6 + hueco, 6 - hueco], filo, y);
    baranda([6 + hueco, medio - 0.12], filo, y);
    baranda([-medio + 0.12, -medio + 0.22], [fondo + 0.12, frente - 0.22], y);
    baranda([medio - 0.22, medio - 0.12], [fondo + 0.12, frente - 0.22], y);
    baranda([-medio + 0.22, medio - 0.22], [fondo + 0.12, fondo + 0.22], y);
    galeria(medio, frente, fondo, y0, y);
  });
}

function galeria(medio: number, frente: number, fondo: number, y: number, arriba: number) {
  const { columnas, alero, techo } = GALERIA;
  const soporte = (x: number, z: number) => columna(x, z, y, techo, 0.15);
  const reparte = (a: number, b: number) => {
    const n = Math.max(1, Math.round((b - a) / 3));
    return Array.from({ length: n + 1 }, (_, k) => a + ((b - a) * k) / n);
  };
  const tejadillo = (borde: Planta, cima: Planta) =>
    tejados.push({ ...borde, y: y + techo + 0.15, alto: arriba + 0.3 - (y + techo + 0.15), cima });
  const alto: Rango = [y + techo, y + techo + 0.15];
  const dentro = 6 - HUECO_SUBIDA;
  const fuera = 6 + HUECO_SUBIDA;
  for (const x of reparte(-dentro + 0.3, dentro - 0.3)) soporte(x, frente + columnas);
  bloque('madera', [-dentro, dentro], alto, [frente, frente + alero]);
  tejadillo({ x0: -dentro, x1: dentro, z0: frente, z1: frente + alero }, { x0: -dentro, x1: dentro, z0: frente, z1: frente });
  for (const lado of [-1, 1]) {
    const entre = (a: number, b: number): Rango => (lado > 0 ? [a, b] : [-b, -a]);
    for (const x of reparte(fuera + 0.3, medio + columnas)) soporte(lado * x, frente + columnas);
    for (const z of reparte(fondo + 0.3, frente + columnas).slice(0, -1)) soporte(lado * (medio + columnas), z);
    bloque('madera', entre(fuera, medio + alero), alto, [frente, frente + alero]);
    bloque('madera', entre(medio, medio + alero), alto, [fondo, frente]);
    const [x0, x1] = entre(fuera, medio + alero);
    const [c0, c1] = entre(fuera, medio);
    tejadillo({ x0, x1, z0: fondo, z1: frente + alero }, { x0: c0, x1: c1, z0: fondo, z1: frente });
  }
}

function salonPrincipal() {
  const { y, z } = TRONO;
  const norte = z - 10;
  const huecos = [
    { centro: -6, ancho: 2.6 },
    { centro: 0, ancho: 4 },
    { centro: 6, ancho: 2.6 },
  ];
  const alero = z + 4.8;
  muro('x', [-12, 12], z, y, huecos, TRONO_MURO, TRONO_PUERTA);
  darLuz('x', z, y, alero, huecos, TRONO_MURO, TRONO_PUERTA);
  muro('x', [-12, 12], norte, y, [], TRONO_MURO);
  muro('z', [norte, z], -12, y, [], TRONO_MURO);
  muro('z', [norte, z], 12, y, [], TRONO_MURO);
  for (const x of [-12.6, -8.4, -3.6, 3.6, 8.4, 12.6]) columna(x, z + 3.1, y, TRONO_MURO, 0.27);
  for (const x of [-8, -4, 4, 8]) for (const dz of [-7, -3]) columna(x, z + dz, y, TRONO_MURO, 0.25);
  // Estrado del rey, con biombo.
  bloque('madera', [-2.6, 2.6], [y, y + 0.3], [z - 9.75, z - 6.6]);
  bloque('laca', [-1.8, 1.8], [y + 0.3, y + 2.3], [z - 9.4, z - 9.2]);
  // Asiento del rey, lámparas y calderos rituales al pie del palacio.
  bloque('laca', [-0.85, 0.85], [y + 0.3, y + 0.72], [z - 8.95, z - 8.15]);
  for (const x of [-3.1, 3.1]) bronce('lampara', x, z - 8, y);
  for (const x of [-2.4, 2.4]) bronce('ding', x, TERRAZAS[0].frente + 1.6, 0);
  // Techo y tejado de doble alero: el faldón de abajo, un cuerpo de madera y el tejado de arriba.
  const borde: Planta = { x0: -15.2, x1: 15.2, z0: norte - 2.8, z1: alero };
  bloque('madera', [borde.x0, borde.x1], [y + TRONO_MURO, y + TRONO_MURO + 0.3], [borde.z0, borde.z1]);
  const cima: Planta = { x0: -9.8, x1: 9.8, z0: borde.z0 + 5.4, z1: borde.z1 - 5.4 };
  const cuello = 1.35;
  const faldon = { ...borde, y: y + TRONO_MURO + 0.3, alto: 2.2, cima, cuello };
  tejados.push(faldon);
  const vuelo = 1.7;
  tejados.push({
    x0: cima.x0 - vuelo,
    x1: cima.x1 + vuelo,
    z0: cima.z0 - vuelo,
    z1: cima.z1 + vuelo,
    y: faldon.y + faldon.alto + cuello,
    alto: 3.4,
    apoyo: cima,
  });
}

function salonEste() {
  const y = 0.8;
  bloque('tierra', [18, 30], [0, y], [-6, 12]);
  escalinata('x', -1, 3, 2, 18, 0, y);
  const huecos = [
    { centro: -2, ancho: 2.2 },
    { centro: 3, ancho: 3.4 },
    { centro: 8, ancho: 2.2 },
  ];
  muro('z', [-5, 11], 21, y, huecos);
  darLuz('z', 21, y, 17, huecos);
  muro('z', [-5, 11], 29, y);
  muro('x', [21, 29], -5, y);
  muro('x', [21, 29], 11, y);
  for (const z of [-5, 0.5, 5.5, 11]) columna(18.7, z, y);
  for (const z of [-1, 7]) columna(25, z, y);
  // Mesa baja, para el escriba o quien toque.
  bloque('madera', [26, 27], [y, y + 0.4], [2, 4]);
  for (const z of [0.9, 5.1]) bronce('lampara', 26.5, z, y);
  cubierta([17, 31], [-7, 13], y + ALTO_MURO, 3.4);
}

/** Muro que cierra el palacio, por su cara de dentro. */
export const RECINTO: Planta = { x0: -26, x1: 32, z0: -55, z1: 20 };

function recinto() {
  const { x0, x1, z0, z1 } = RECINTO;
  const alto: Rango = [0, 3.6];
  const g = 0.8;
  bloque('tierra', [x0 - g, x0], alto, [z0, z1]);
  bloque('tierra', [x1, x1 + g], alto, [z0, z1]);
  bloque('tierra', [x0 - g, x1 + g], alto, [z0 - g, z0]);
  bloque('tierra', [x0 - g, x1 + g], alto, [z1, z1 + g]);
  // Portón del sur, cerrado.
  bloque('laca', [-2, 2], [0, 3.2], [z1 - 0.15, z1]);
  for (const x of [-2.2, 2.2]) bloque('madera', [x - 0.2, x + 0.2], alto, [z1 - 0.3, z1]);
}

recinto();
terrazas();
salonPrincipal();
salonEste();
