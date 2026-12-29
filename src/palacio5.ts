import { alero, bloque, columna, cubierta, escalinata, fachada, nueva, planta, reparte, suelo, trazar, trasto, viga, type Alero, type Punto, type Rango, type Remate } from './trazado.ts';
import { salon } from './salones.ts';

// El palacio nº 5 de Xianyang, al norte del nuestro. No se ha excavado: solo se sabe dónde está, así que todo es inventado.
// Se hace como una casa baja alrededor de un patio, con una galería doble en el muro, que es la planta de los palacios más
// antiguos que sí se conocen (Erlitou y Fengchu). El patio se pisa; la sala está cerrada.

export const palacio5 = nueva();
const [OESTE, FRENTE] = [-127, -101];
trazar(palacio5, OESTE, FRENTE);

const [ANCHO, FONDO] = [72, 52];
const EJE = ANCHO / 2;
/** Medio grueso del muro que va entre las dos galerías. */
const MURO = 0.12;
const CUMBRE = 3.7;
/** Medio ancho del portal. */
const PORTAL = 3.6;
/** El zócalo de la sala. */
const ALTO = 1.36;
const SALA: [Rango, Rango] = [[EJE - 22, EJE + 22], [29.5, 47]];

function cerca() {
  const g: Alero = { y: 0, techo: 2.45, columnas: 1.9, vuelo: 2.5, arriba: CUMBRE, suelto: true };
  const lado = (a: Punto, b: Punto, remates: [Remate, Remate]) => {
    alero(a, b, remates, g);
    fachada(a, b, 0, g.techo);
  };
  const [i0, i1, d0, d1] = [EJE - PORTAL, EJE + PORTAL, MURO, ANCHO - MURO];
  // Por fuera.
  const [f0, f1] = [-MURO, FONDO + MURO];
  lado([-MURO, f0], [i0, f0], ['esquina', 'recto']);
  lado([i1, f0], [ANCHO + MURO, f0], ['recto', 'esquina']);
  lado([ANCHO + MURO, f0], [ANCHO + MURO, f1], ['esquina', 'esquina']);
  lado([ANCHO + MURO, f1], [-MURO, f1], ['esquina', 'esquina']);
  lado([-MURO, f1], [-MURO, f0], ['esquina', 'esquina']);
  // Por dentro, al revés.
  lado([i0, MURO], [d0, MURO], ['recto', 'valle']);
  lado([d0, MURO], [d0, FONDO - MURO], ['valle', 'valle']);
  lado([d0, FONDO - MURO], [d1, FONDO - MURO], ['valle', 'valle']);
  lado([d1, FONDO - MURO], [d1, MURO], ['valle', 'valle']);
  lado([d1, MURO], [i1, MURO], ['valle', 'recto']);
  // El canto del muro, a los dos lados del portal: si no, se ve una rendija entre sus dos caras.
  fachada([i0, -MURO], [i0, MURO], 0, g.techo);
  fachada([i1, MURO], [i1, -MURO], 0, g.techo);
  for (const u of [[-MURO, i0], [i1, ANCHO + MURO]] as Rango[]) bloque('oculta', u, [0, CUMBRE], [-MURO, MURO]);
  bloque('oculta', [-MURO, ANCHO + MURO], [0, CUMBRE], [FONDO - MURO, FONDO + MURO]);
  for (const u of [0, ANCHO]) bloque('oculta', [u - MURO, u + MURO], [0, CUMBRE], [0, FONDO]);
  const [m, h] = [2.3, 0.014];
  for (const [v, corta] of [[0, true], [FONDO, false]] as [number, boolean][]) {
    if (corta) for (const u of [[-m, i0], [i1, ANCHO + m]] as Rango[]) suelo('ladrillo', u, [v - m, v + m], h);
    else suelo('ladrillo', [-m, ANCHO + m], [v - m, v + m], h);
  }
  for (const u of [0, ANCHO]) suelo('ladrillo', [u - m, u + m], [m, FONDO - m], h);
}

/** Portal de tres vanos, más alto que las galerías. */
function portal() {
  const [y, v, r] = [3.85, 2.7, 0.17];
  const sitios = [-PORTAL + 0.25, -1.5, 1.5, PORTAL - 0.25].map((d) => EJE + d);
  for (const s of [-v, v]) {
    for (const u of sitios) columna(u, s, 0, y, r);
    viga([EJE - PORTAL, s], [EJE + PORTAL, s], y - 0.32, y - 0.02, sitios);
  }
  for (const u of [sitios[0], sitios[3]]) viga([u, -v], [u, v], y - 0.32, y - 0.02, [-v, v]);
  cubierta([EJE - PORTAL - 1.5, EJE + PORTAL + 1.5], [-v - 1.6, v + 1.6], y, 2.5, planta([sitios[0], sitios[3]], [-v, v]));
  suelo('ladrillo', [EJE - PORTAL, EJE + PORTAL], [-v - 0.5, v + 0.5], 0.018);
}

function sala() {
  const [u, v] = SALA;
  bloque('zocalo', u, [-0.3, ALTO], v);
  suelo('piso', u, v, ALTO + 0.004);
  escalinata('v', -1, EJE, 2.4, v[0], 0, ALTO, 0.32, 0.17);
  salon(ALTO, [EJE - 17, EJE + 17], [33.5, 43.5], { sur: reparte(EJE - 12, EJE + 12, 6), norte: [EJE], lados: [38.5] });
}

function patio() {
  suelo('ladrillo', [EJE - 1.7, EJE + 1.7], [3.2, 26.4], 0.012);
  trasto('pozo', EJE + 13, 9.5);
  for (const [u, v] of [[EJE + 10.6, 8.6], [EJE + 10.9, 9.6]]) trasto('tinaja', u, v);
  trasto('lena', 8, FONDO - 6.4);
  for (const [u, v] of [[5.2, FONDO - 6.2], [66.4, FONDO - 6]]) trasto('tinaja', u, v);
}

cerca();
portal();
sala();
patio();
