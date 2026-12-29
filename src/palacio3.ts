import { alero, baranda, bloque, escalinata, fachada, nueva, reparte, suelo, trazar, trasto, type Alero, type Punto, type Rango, type Remate } from './trazado.ts';
import { andenes, galeria, hueco, salon } from './salones.ts';

// El palacio nº 3 de Xianyang, al oeste del nuestro, y la galería pintada que los une. Solo se ve por fuera: está cerrado.
//
// Hallado: un macizo de tierra con cuartos y galerías alrededor, en un solar de unos 117 × 60 m, junto al nº 1 y unido a él, y
// una galería de 32,4 × 5 m, de nueve vanos, con carros, caballos y cortejos pintados en la pared. Lo de encima es hipótesis:
// se hace como el nº 1, con las escaleras gemelas de los palacios de entonces, la del este para el dueño y la del oeste para
// los huéspedes.

export const palacio3 = nueva();
/** En el juego, por dónde sale al norte la galería que va al palacio 2. */
export const AL_NORTE = -188;
const [OESTE, FRENTE] = [-200, 19];
trazar(palacio3, OESTE, FRENTE);

const TERRAZA = 4.9;
const [ANCHO, FONDO] = [104, 42];
const EJE = ANCHO / 2;
const ESCALERAS = { centros: [EJE - 9, EJE + 9], medio: 1.7 };
const HUECO = hueco(ESCALERAS.medio);
/** Por dónde va la galería pintada, en el juego: sale de la galería oeste del nº 1, baja al sur y entra por el este del nº 3. */
const CAMINO: Punto[] = [[-65.75, -30.31], [-83, -30.31], [-83, 2.09], [OESTE + ANCHO + 2.85, 2.09]];

function terraza() {
  bloque('oculta', [0, ANCHO], [0, TERRAZA], [0, FONDO]);
  suelo('piso', [0, ANCHO], [0, FONDO], TERRAZA);
  const g: Alero = { y: 0, techo: 2.45, columnas: 2.2, vuelo: 2.9, arriba: TERRAZA - 0.3 };
  const cortes = [0, ...ESCALERAS.centros.flatMap((c) => [c - HUECO, c + HUECO]), ANCHO];
  const lado = (a: Punto, b: Punto, remates: [Remate, Remate], puertas: number[], sitios?: number[]) => {
    alero(a, b, remates, { ...g, sitios });
    fachada(a, b, 0, g.techo, puertas);
  };
  lado([0, 0], [cortes[1], 0], ['esquina', 'recto'], [6, 16.8, 27.6]);
  lado([cortes[2], 0], [cortes[3], 0], ['recto', 'recto'], [EJE]);
  lado([cortes[4], 0], [ANCHO, 0], ['recto', 'esquina'], [ANCHO - 27.6, ANCHO - 16.8, ANCHO - 6]);
  // Las columnas del este dejan paso a la galería pintada, que llega entre dos.
  const llega = FRENTE - CAMINO[3][1];
  lado([ANCHO, 0], [ANCHO, FONDO], ['esquina', 'esquina'], [8, llega, 36], [...reparte(-2.2, llega - 1.9, 3), ...reparte(llega + 1.9, FONDO + 2.2, 3)]);
  const sale = AL_NORTE - OESTE;
  lado([ANCHO, FONDO], [0, FONDO], ['esquina', 'esquina'], [sale, 32, 52, 72, 92], [...reparte(-2.2, sale - 1.9, 3), ...reparte(sale + 1.9, ANCHO + 2.2, 3)]);
  lado([0, FONDO], [0, 0], ['esquina', 'esquina'], [8, 21, 34]);
  andenes([0, ANCHO], [0, FONDO]);
  // Peldaños bajos: dos juntos no pasan de ESCALON (colisiones.ts), y quien la sigue encuentra el camino.
  for (const c of ESCALERAS.centros) escalinata('v', -1, c, ESCALERAS.medio, 0, 0, TERRAZA, 0.32, 0.17);
  const b = 0.17;
  for (let i = 0; i < cortes.length; i += 2) baranda([cortes[i] + (i ? 0 : b), b], [cortes[i + 1] - (i === 4 ? b : 0), b], TERRAZA);
  baranda([b, FONDO - b], [ANCHO - b, FONDO - b], TERRAZA);
  for (const u of [b, ANCHO - b]) baranda([u, b], [u, FONDO - b], TERRAZA);
}

terraza();
salon(TERRAZA, [EJE - 20, EJE + 20], [12, 31], { sur: [EJE - 16.2, EJE - 10.8, EJE - 5.4, EJE, EJE + 5.4, EJE + 10.8, EJE + 16.2], norte: [EJE - 10.8, EJE, EJE + 10.8], lados: [21.5] }, { techo: TERRAZA + 7.6, sube: 5 });
for (const u of [[7, 24], [ANCHO - 24, ANCHO - 7]] as Rango[]) salon(TERRAZA, u, [14, 30], { sur: [-5.4, 0, 5.4].map((d) => (u[0] + u[1]) / 2 + d), norte: [(u[0] + u[1]) / 2], lados: [22] });
galeria(CAMINO, 'cortejo');
// El servicio, en el patio de delante.
trasto('pozo', 12, -9);
for (const [u, v] of [[14.6, -8.4], [14.4, -9.4], [9.6, -3.9]]) trasto('tinaja', u, v);
trasto('lena', 7.6, -4);
