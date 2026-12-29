import { AL_NORTE } from './palacio3.ts';
import { alero, baranda, bloque, escalinata, fachada, nueva, reparte, suelo, trazar, trasto, Z, type Alero, type Punto, type Rango, type Remate } from './trazado.ts';
import { andenes, galeria, hueco, salon } from './salones.ts';

// El palacio nº 2 de Xianyang, al noroeste del nuestro: se cree que era donde se despachaban los asuntos de gobierno. Está
// cerrado: se sube a sus dos terrazas y no se entra.
//
// Hallado: un macizo de tierra escalonado, de unos 127 m de largo y de 33 a 45 de fondo, con edificios de varios pisos y
// galerías que lo unían al nº 1 y al nº 3. Es hipótesis cómo se repartían los pisos, las escaleras y todo lo de madera.

export const palacio2 = nueva();
const [OESTE, FRENTE] = [-300, -71];
trazar(palacio2, OESTE, FRENTE);

const [ANCHO, FONDO] = [121, 34];
const EJE = ANCHO / 2;
const BAJA = 4.0;
const ALTA = 7.9;
/** El segundo cuerpo, encima de la terraza baja. */
const CUERPO: [Rango, Rango] = [[EJE - 24, EJE + 24], [8, 30]];
/** La escalinata de delante y las dos que suben por los costados del segundo cuerpo. */
const DELANTE = 2.6;
const COSTADO = 1.5;
const [HUELLA, ALZA] = [0.32, 0.17];

const ESQUINAS: [Remate, Remate] = ['esquina', 'esquina'];

/** Terraza baja, con galerías por los cuatro lados. */
function baja() {
  bloque('oculta', [0, ANCHO], [0, BAJA], [0, FONDO]);
  suelo('piso', [0, ANCHO], [0, FONDO], BAJA);
  const g: Alero = { y: 0, techo: 2.35, columnas: 2.2, vuelo: 2.9, arriba: BAJA - 0.3, filo: BAJA };
  const lado = (a: Punto, b: Punto, remates: [Remate, Remate], puertas: number[], sitios?: number[]) => {
    alero(a, b, remates, { ...g, sitios });
    fachada(a, b, 0, g.techo, puertas);
  };
  const h = hueco(DELANTE);
  // Por aquí llega, entre dos columnas, la galería que viene del palacio 3.
  const llega = AL_NORTE - OESTE;
  lado([0, 0], [EJE - h, 0], ['esquina', 'recto'], [8, 20, 32, 44]);
  lado([EJE + h, 0], [ANCHO, 0], ['recto', 'esquina'], [77, 89, 101, llega], [...reparte(EJE + h + 0.25, llega - 1.9, 3), ...reparte(llega + 1.9, ANCHO + 2.2, 3)]);
  lado([ANCHO, 0], [ANCHO, FONDO], ESQUINAS, [9, 25]);
  lado([ANCHO, FONDO], [0, FONDO], ESQUINAS, [15, 38, EJE, 83, 106]);
  lado([0, FONDO], [0, 0], ESQUINAS, [9, 25]);
  andenes([0, ANCHO], [0, FONDO]);
  escalinata('v', -1, EJE, DELANTE, 0, 0, BAJA, HUELLA, ALZA);
  const b = 0.17;
  baranda([b, b], [EJE - h, b], BAJA);
  baranda([EJE + h, b], [ANCHO - b, b], BAJA);
  baranda([b, FONDO - b], [ANCHO - b, FONDO - b], BAJA);
  for (const u of [b, ANCHO - b]) baranda([u, b], [u, FONDO - b], BAJA);
}

/** Segundo cuerpo: otra terraza con su porche, a la que se sube por los costados. */
function alta() {
  const [[u0, u1], [v0, v1]] = CUERPO;
  bloque('oculta', [u0, u1], [BAJA, ALTA], [v0, v1]);
  suelo('piso', [u0, u1], [v0, v1], ALTA);
  const g: Alero = { y: BAJA, techo: 2.35, columnas: 1.9, vuelo: 2.5, arriba: ALTA - 0.3, filo: ALTA };
  const medio = (v0 + v1) / 2;
  const h = hueco(COSTADO);
  const lado = (a: Punto, b: Punto, remates: [Remate, Remate], puertas: number[]) => {
    alero(a, b, remates, g);
    fachada(a, b, BAJA, BAJA + g.techo, puertas);
  };
  lado([u0, v0], [u1, v0], ESQUINAS, [-18, -10.8, -3.6, 3.6, 10.8, 18].map((d) => EJE + d));
  lado([u1, v1], [u0, v1], ESQUINAS, [-15, 0, 15].map((d) => EJE + d));
  lado([u1, v0], [u1, medio - h], ['esquina', 'recto'], []);
  lado([u1, medio + h], [u1, v1], ['recto', 'esquina'], []);
  lado([u0, v1], [u0, medio + h], ['esquina', 'recto'], []);
  lado([u0, medio - h], [u0, v0], ['recto', 'esquina'], []);
  escalinata('u', 1, medio, COSTADO, u1, BAJA, ALTA, HUELLA, ALZA);
  escalinata('u', -1, medio, COSTADO, u0, BAJA, ALTA, HUELLA, ALZA);
  const b = 0.17;
  for (const v of [v0 + b, v1 - b]) baranda([u0 + b, v], [u1 - b, v], ALTA);
  for (const u of [u0 + b, u1 - b]) {
    baranda([u, v0 + b], [u, medio - h], ALTA);
    baranda([u, medio + h], [u, v1 - b], ALTA);
  }
}

baja();
alta();
salon(ALTA, [EJE - 18, EJE + 18], [13, 25], { sur: [-13, -7.8, -2.6, 2.6, 7.8, 13].map((d) => EJE + d), norte: [EJE - 9, EJE, EJE + 9], lados: [19] }, { techo: ALTA + 6.6, sube: 4.4 });
for (const u of [[6, 21], [ANCHO - 21, ANCHO - 6]] as Rango[]) salon(BAJA, u, [10, 25], { sur: [-4.8, 0, 4.8].map((d) => (u[0] + u[1]) / 2 + d), norte: [(u[0] + u[1]) / 2], lados: [17.5] });
// Lo del servicio, al pie de la galería.
for (const [u, v] of [[27, -3.9], [28, -4.1], [27.6, -4.9]]) trasto('tinaja', u, v);
galeria([[AL_NORTE, -25.85], [AL_NORTE, Z(-2.85)]], 'nada');
