import type { Bloque } from './colisiones';

// Plano del palacio, en metros. Norte es -Z y este es +X.
// Aquí están las colisiones; blender/palacio.py viste estas mismas medidas.

export type Material = 'tierra' | 'muro' | 'madera' | 'laca' | 'teja' | 'bronce';

export interface Pieza extends Bloque {
  material: Material;
  forma?: 'columna' | 'ding' | 'lampara';
}

export interface Tejado {
  x0: number;
  x1: number;
  z0: number;
  z1: number;
  y: number;
  alto: number;
}

interface Hueco {
  centro: number;
  ancho: number;
}

export const INICIO = { x: 0, y: 0, z: 9 };

/** Dónde está cada personaje. `giro` en radianes: 0 mira al sur (+Z). */
export interface Puesto {
  modelo: string;
  x: number;
  y: number;
  z: number;
  giro: number;
}

export const personajes: Puesto[] = [{ modelo: 'cortesano', x: 1.9, y: 1.2, z: -27.2, giro: -0.3 }];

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

const GROSOR = 0.5;
const ALTO_MURO = 4.5;
const ALTO_PUERTA = 3;
const HUELLA = 0.35;
const CONTRAHUELLA = 0.2;

type Rango = [number, number];

function bloque(material: Material, [x0, x1]: Rango, [y0, y1]: Rango, [z0, z1]: Rango) {
  piezas.push({ material, x0, x1, y0, y1, z0, z1 });
}

function columna(x: number, z: number, y: number) {
  const r = 0.22;
  piezas.push({
    material: 'laca',
    forma: 'columna',
    dejaVer: true,
    x0: x - r,
    x1: x + r,
    y0: y,
    y1: y + ALTO_MURO,
    z0: z - r,
    z1: z + r,
  });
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
function darLuz(eje: 'x' | 'z', cara: number, y: number, hasta: number, huecos: Hueco[]) {
  for (const h of huecos) puertas.push({ ...h, eje, cara, y, alto: ALTO_PUERTA, alero: { hasta, y: y + ALTO_MURO } });
}

/** Muro a lo largo de `eje`, abierto en los huecos y con dintel sobre ellos. */
function muro(eje: 'x' | 'z', [desde, hasta]: Rango, cara: number, y: number, huecos: Hueco[] = []) {
  const grueso: Rango = [cara - GROSOR / 2, cara + GROSOR / 2];
  const tramo = (material: Material, largo: Rango, alto: Rango) =>
    eje === 'x' ? bloque(material, largo, alto, grueso) : bloque(material, grueso, alto, largo);
  // Medio grosor de más en cada extremo para cerrar las esquinas.
  let inicio = desde - GROSOR / 2;
  for (const { centro, ancho } of [...huecos].sort((a, b) => a.centro - b.centro)) {
    tramo('muro', [inicio, centro - ancho / 2], [y, y + ALTO_MURO]);
    tramo('madera', [centro - ancho / 2, centro + ancho / 2], [y + ALTO_PUERTA, y + ALTO_MURO]);
    inicio = centro + ancho / 2;
  }
  tramo('muro', [inicio, hasta + GROSOR / 2], [y, y + ALTO_MURO]);
}

/** Techo plano, que también frena la cámara, con el tejado encima. */
function cubierta(x: Rango, z: Rango, y: number, alto: number) {
  bloque('madera', x, [y, y + 0.3], z);
  tejados.push({ x0: x[0], x1: x[1], z0: z[0], z1: z[1], y: y + 0.3, alto });
}

function salonPrincipal() {
  const y = 1.2;
  bloque('tierra', [-14, 14], [0, y], [-34, -18]);
  // Dos escalinatas: la del este para el anfitrión y la del oeste para los invitados.
  const peldanos = Math.round(y / CONTRAHUELLA) - 1;
  for (const centro of [-6, 6]) {
    for (let i = 0; i < peldanos; i++) {
      const z = -18 + (peldanos - i) * HUELLA;
      bloque('tierra', [centro - 1.75, centro + 1.75], [0, (i + 1) * CONTRAHUELLA], [z - HUELLA, z]);
    }
  }
  const huecos = [
    { centro: -6, ancho: 2.6 },
    { centro: 0, ancho: 4 },
    { centro: 6, ancho: 2.6 },
  ];
  muro('x', [-12, 12], -22, y, huecos);
  darLuz('x', -22, y, -17, huecos);
  muro('x', [-12, 12], -32, y);
  muro('z', [-32, -22], -12, y);
  muro('z', [-32, -22], 12, y);
  for (const x of [-12, -8.5, -3.5, 3.5, 8.5, 12]) columna(x, -18.8, y);
  for (const x of [-8, -4, 4, 8]) for (const z of [-29, -25]) columna(x, z, y);
  // Estrado del rey, con biombo.
  bloque('madera', [-2.6, 2.6], [y, y + 0.3], [-31.75, -28.6]);
  bloque('laca', [-1.8, 1.8], [y + 0.3, y + 2.3], [-31.4, -31.2]);
  // Asiento del rey, lámparas y calderos rituales ante la plataforma.
  bloque('laca', [-0.85, 0.85], [y + 0.3, y + 0.72], [-30.95, -30.15]);
  for (const x of [-3.1, 3.1]) bronce('lampara', x, -30, y);
  for (const x of [-2.4, 2.4]) bronce('ding', x, -15.4, 0);
  cubierta([-15, 15], [-35, -17], y + ALTO_MURO, 4.2);
}

function salonEste() {
  const y = 0.8;
  bloque('tierra', [18, 30], [0, y], [-6, 12]);
  const peldanos = Math.round(y / CONTRAHUELLA) - 1;
  for (let i = 0; i < peldanos; i++) {
    const x = 18 - (peldanos - i) * HUELLA;
    bloque('tierra', [x, x + HUELLA], [0, (i + 1) * CONTRAHUELLA], [1, 5]);
  }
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

function recinto() {
  const alto: Rango = [0, 3.6];
  bloque('tierra', [-20.8, -20], alto, [-38, 20]);
  bloque('tierra', [32, 32.8], alto, [-38, 20]);
  bloque('tierra', [-20.8, 32.8], alto, [-38.8, -38]);
  bloque('tierra', [-20.8, 32.8], alto, [20, 20.8]);
  // Portón del sur, cerrado.
  bloque('laca', [-2, 2], [0, 3.2], [19.85, 20]);
  for (const x of [-2.2, 2.2]) bloque('madera', [x - 0.2, x + 0.2], alto, [19.7, 20]);
}

recinto();
salonPrincipal();
salonEste();
