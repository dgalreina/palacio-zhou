import { alero, baranda, bloque, columna, cubierta, escalinata, fachada, GROSOR, nueva, PRETIL, reparte, suelo, trazar, viga, X, Z } from './trazado.ts';
import type { Alero, Faldon, Punto, Rango, Remate } from './trazado.ts';

// El palacio nº 3 de Xianyang, al oeste del nuestro, y la galería pintada que los une. Solo se ve por fuera: está cerrado.
//
// Hallado: un macizo de tierra con cuartos y galerías alrededor, en un solar de unos 117 × 60 m, junto al nº 1 y unido a él, y
// una galería de 32,4 × 5 m, de nueve vanos, con carros, caballos y cortejos pintados en la pared. Lo de encima es hipótesis:
// se hace como el nº 1, con las escaleras gemelas de los palacios de entonces, la del este para el dueño y la del oeste para
// los huéspedes.

export const palacio3 = nueva();
const [OESTE, FRENTE] = [-200, 19];
trazar(palacio3, OESTE, FRENTE);

const TERRAZA = 4.9;
const [ANCHO, FONDO] = [104, 42];
const EJE = ANCHO / 2;
const ESCALERAS = { centros: [EJE - 9, EJE + 9], medio: 1.7 };
const HUECO = ESCALERAS.medio + PRETIL + 0.04;
/** Medio ancho de la galería: del eje a las columnas y al borde del tejado. */
const GALERIA = { columnas: 1.9, vuelo: 2.5, y: 0.16, techo: 2.5, sube: 1.25 };
/** Por dónde va, en el juego: sale de la galería oeste del nº 1, baja al sur y entra por el este del nº 3. */
const CAMINO: Punto[] = [[-65.75, -30.31], [-83, -30.31], [-83, 2.09], [OESTE + ANCHO + 2.85, 2.09]];

/** Un salón con porche alrededor; con `arriba`, tiene otro piso más alto que el porche y su propio tejado. */
function salon(u: Rango, v: Rango, puertas: { sur: number[]; norte: number[]; lados: number[] }, arriba?: { techo: number; sube: number }) {
  const techo = TERRAZA + 3.3;
  bloque('oculta', u, [TERRAZA, arriba?.techo ?? techo], v);
  const porche: Alero = { y: TERRAZA, techo: 2.45, columnas: 1.9, vuelo: 2.5, arriba: TERRAZA + 3.55 };
  const esquinas: [Punto, Punto, number[]][] = [
    [[u[0], v[0]], [u[1], v[0]], puertas.sur],
    [[u[1], v[0]], [u[1], v[1]], puertas.lados],
    [[u[1], v[1]], [u[0], v[1]], puertas.norte],
    [[u[0], v[1]], [u[0], v[0]], puertas.lados],
  ];
  for (const [a, b, donde] of esquinas) {
    fachada(a, b, TERRAZA, techo, donde);
    alero(a, b, ['esquina', 'esquina'], porche);
    if (arriba) fachada(a, b, techo + 0.25, arriba.techo, a[1] === b[1] ? reparte(u[0] + 4, u[1] - 4, 5.4) : reparte(v[0] + 4, v[1] - 4, 5.4));
  }
  const vuela = arriba ? 2.3 : 0.8;
  cubierta([u[0] - vuela, u[1] + vuela], [v[0] - vuela, v[1] + vuela], arriba?.techo ?? techo, arriba?.sube ?? 3, { x0: X(u[0]), x1: X(u[1]), z0: Z(v[1]), z1: Z(v[0]) });
  for (const k of puertas.sur.slice(1)) palacio3.candiles.push({ x: X(k - 2.7), y: TERRAZA + 1.75, z: Z(v[0]), dx: 0, dz: 1 });
}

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
  lado([ANCHO, FONDO], [0, FONDO], ['esquina', 'esquina'], [12, 32, 52, 72, 92]);
  lado([0, FONDO], [0, 0], ['esquina', 'esquina'], [8, 21, 34]);
  for (const [material, m0, m1] of [['ladrillo', 0, 2.5], ['cantos', 2.5, 3.3]] as ['ladrillo' | 'cantos', number, number][]) {
    const h = material === 'ladrillo' ? 0.014 : 0.01;
    suelo(material, [-m1, ANCHO + m1], [-m1, -m0], h);
    suelo(material, [-m1, ANCHO + m1], [FONDO + m0, FONDO + m1], h);
    for (const u of [[-m1, -m0], [ANCHO + m0, ANCHO + m1]] as Rango[]) suelo(material, u, [-m0, FONDO + m0], h);
  }
  // Peldaños bajos: dos juntos no pasan de ESCALON (colisiones.ts), y quien la sigue encuentra el camino.
  for (const c of ESCALERAS.centros) escalinata('v', -1, c, ESCALERAS.medio, 0, 0, TERRAZA, 0.32, 0.17);
  const b = 0.17;
  for (let i = 0; i < cortes.length; i += 2) baranda([cortes[i] + (i ? 0 : b), b], [cortes[i + 1] - (i === 4 ? b : 0), b], TERRAZA);
  baranda([b, FONDO - b], [ANCHO - b, FONDO - b], TERRAZA);
  for (const u of [b, ANCHO - b]) baranda([u, b], [u, FONDO - b], TERRAZA);
}

/** Paso cubierto que dobla dos veces, con la pared de fuera pintada en el tramo largo y en el primero. */
function galeria() {
  const { columnas, vuelo, y, techo, sube } = GALERIA;
  const alto = y + techo;
  const rumbos = CAMINO.slice(1).map(([x, z], i): Punto => [Math.sign(x - CAMINO[i][0]), Math.sign(z - CAMINO[i][1])]);
  /** La línea que va a `m` a la derecha del camino, con sus esquinas a inglete. */
  const paralela = (m: number) =>
    CAMINO.map(([x, z], i): Punto => {
      const [a, b] = [rumbos[i - 1], rumbos[i]];
      const [n, k] = [a && [-a[1], a[0]], b && [-b[1], b[0]]];
      return [x + m * ((n?.[0] ?? 0) + (k && (!n || k[0] !== n[0]) ? k[0] : 0)), z + m * ((n?.[1] ?? 0) + (k && (!n || k[1] !== n[1]) ? k[1] : 0))];
    });
  const enPlano = ([x, z]: Punto): Punto => [x - OESTE, FRENTE - z];
  rumbos.forEach(([dx, dz], i) => {
    const [p, q] = [CAMINO[i], CAMINO[i + 1]];
    const enX = dz === 0;
    // Suelo, algo levantado, y techo plano.
    const pisa = (m: number): [Rango, Rango] => {
      const [a, b] = [i ? -m : 0, i < rumbos.length - 1 ? m : 0];
      const [e0, e1] = [[p[0] + dx * a, p[1] + dz * a], [q[0] + dx * b, q[1] + dz * b]];
      return [[Math.min(e0[0], e1[0]) - (enX ? 0 : m), Math.max(e0[0], e1[0]) + (enX ? 0 : m)], [Math.min(e0[1], e1[1]) - (enX ? m : 0), Math.max(e0[1], e1[1]) + (enX ? m : 0)]];
    };
    const tapa = (m: number, forma: 'zocalo' | 'techo', h: Rango, corto = 0) => {
      const [x, z] = pisa(m);
      // En las esquinas, el tramo de en medio cede el sitio a los otros dos.
      if (i === 1) [z[0], z[1]] = [z[0] + 2 * m - corto, z[1] - 2 * m + corto];
      palacio3.piezas.push({ forma, x0: x[0], x1: x[1], z0: z[0], z1: z[1], y0: h[0], y1: h[1] });
      return { x, z };
    };
    const base = tapa(columnas + 0.3, 'zocalo', [-0.3, y]);
    palacio3.suelos.push({ material: 'ladrillo', x0: base.x[0], x1: base.x[1], z0: base.z[0], z1: base.z[1], y: y + 0.004 });
    const cubre = tapa(vuelo, 'techo', [alto, alto + 0.12]);
    palacio3.techado.push({ x0: cubre.x[0], x1: cubre.x[1], z0: cubre.z[0], z1: cubre.z[1], y: alto + sube });

    for (const lado of [-1, 1]) {
      const [a, b] = [paralela(lado * columnas)[i], paralela(lado * columnas)[i + 1]].map(enPlano);
      const [w0, w1] = [paralela(lado * vuelo)[i], paralela(lado * vuelo)[i + 1]];
      const largo = Math.hypot(b[0] - a[0], b[1] - a[1]);
      // La primera y la última quedan a un paso de los otros tejados.
      const [t0, t1] = [i ? 0 : 0.7, i < rumbos.length - 1 ? largo : largo - 0.7];
      const vanos = Math.max(1, Math.round((t1 - t0) / 3.6));
      const sitios = Array.from({ length: vanos + 1 }, (_, k) => t0 + ((t1 - t0) * k) / vanos);
      // Fuera del recodo va la pared pintada; el último tramo es abierto.
      const pared = lado === 1 && i < 2;
      const en = (s: number): Punto => [a[0] + ((b[0] - a[0]) * s) / largo, a[1] + ((b[1] - a[1]) * s) / largo];
      for (const s of sitios) columna(...en(s), y, techo, 0.15);
      const ejeV = a[0] === b[0];
      viga(a, b, alto - 0.3, alto - 0.02, sitios.map((s) => en(s)[ejeV ? 1 : 0]));
      if (pared) pintada(a, b, [y, alto - 0.3], sitios.map((s) => en(s)[ejeV ? 1 : 0]), [-dz * lado, dx * lado]);
      const remate = (cual: number): Remate => {
        if (cual === 0 || cual === CAMINO.length - 1) return 'recto';
        // Doblar a la izquierda deja la esquina a la derecha.
        const [[ax, az], [bx, bz]] = [rumbos[cual - 1], rumbos[cual]];
        return (ax * bz - az * bx) * lado < 0 ? 'esquina' : 'valle';
      };
      const f: Faldon = {
        borde: [w0, w1],
        cima: [p, q],
        dentro: [dz * lado, -dx * lado].map((c) => c || 0) as Punto,
        remates: [remate(i), remate(i + 1)],
        y: alto + 0.12,
        alto: sube,
        suelto: true,
      };
      palacio3.faldones.push(f);
    }
  });
}

/** Pared encalada entre columnas, con una escena del cortejo en cada vano. `sale`: hacia fuera de la galería, en el juego. */
function pintada(a: Punto, b: Punto, [y0, y1]: Rango, sitios: number[], sale: Punto) {
  const m = GROSOR / 4;
  const ejeV = a[0] === b[0];
  const largo: Rango = ejeV ? [Math.min(a[1], b[1]), Math.max(a[1], b[1])] : [Math.min(a[0], b[0]), Math.max(a[0], b[0])];
  const cara = ejeV ? a[0] : a[1];
  bloque('oculta', ejeV ? [cara - m, cara + m] : largo, [y0, y1], ejeV ? largo : [cara - m, cara + m]);
  const eje = ejeV ? 'z' : 'x';
  const enJuego = ejeV ? Z : X;
  const centro = ejeV ? X(cara) : Z(cara);
  const haciaFuera = (ejeV ? sale[0] : sale[1]) as 1 | -1;
  const [desde, hasta] = largo.map(enJuego).sort((p, q) => p - q);
  for (const fuera of [haciaFuera, -haciaFuera] as (1 | -1)[]) {
    palacio3.fachadas.push({ eje, desde, hasta, cara: centro + fuera * (m - 0.05), fuera, suelo: y0, techo: y1, puertas: [], ...(fuera !== haciaFuera && { postes: sitios.map(enJuego) }) });
  }
  const puestos = sitios.map(enJuego).sort((p, q) => p - q);
  const dentro = -haciaFuera as 1 | -1;
  puestos.slice(1).forEach((q, k) => {
    const libre = q - puestos[k] - 0.34;
    const ancho = Math.min(libre, (y1 - y0 - 0.5) * 1.5);
    // El cortejo va hacia el palacio 3.
    palacio3.murales.push({ eje, centro: (q + puestos[k]) / 2, cara: centro + dentro * (m - 0.05 + 0.05), fuera: dentro, y: y0 + 0.36, ancho, escena: (k * 3 + (ejeV ? 0 : 1)) % 4, volver: true });
  });
}

terraza();
salon([EJE - 20, EJE + 20], [12, 31], { sur: [EJE - 16.2, EJE - 10.8, EJE - 5.4, EJE, EJE + 5.4, EJE + 10.8, EJE + 16.2], norte: [EJE - 10.8, EJE, EJE + 10.8], lados: [21.5] }, { techo: TERRAZA + 7.6, sube: 5 });
for (const u of [[7, 24], [ANCHO - 24, ANCHO - 7]] as Rango[]) salon(u, [14, 30], { sur: [-5.4, 0, 5.4].map((d) => (u[0] + u[1]) / 2 + d), norte: [(u[0] + u[1]) / 2], lados: [22] });
galeria();
