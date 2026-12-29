import { alero, bloque, columna, cubierta, fachada, GROSOR, obra, PRETIL, reparte, suelo, viga, X, Z } from './trazado.ts';
import type { Alero, Faldon, Punto, Rango, Remate } from './trazado.ts';

// Lo que se repite en los palacios de alrededor (src/palacio2.ts, palacio3.ts y palacio5.ts): salones con porche y galerías
// cubiertas. Se añade al palacio que se esté trazando.

/** Medio ancho de la galería: del eje a las columnas y al borde del tejado. */
const GALERIA = { columnas: 1.9, vuelo: 2.5, y: 0.16, techo: 2.5, sube: 1.25 };

/** Un salón con porche alrededor; con `arriba`, tiene otro piso más alto que el porche y su propio tejado. */
export function salon(y: number, u: Rango, v: Rango, puertas: { sur: number[]; norte: number[]; lados: number[] }, arriba?: { techo: number; sube: number }) {
  const techo = y + 3.3;
  bloque('oculta', u, [y, arriba?.techo ?? techo], v);
  const porche: Alero = { y, techo: 2.45, columnas: 1.9, vuelo: 2.5, arriba: y + 3.55 };
  const esquinas: [Punto, Punto, number[]][] = [
    [[u[0], v[0]], [u[1], v[0]], puertas.sur],
    [[u[1], v[0]], [u[1], v[1]], puertas.lados],
    [[u[1], v[1]], [u[0], v[1]], puertas.norte],
    [[u[0], v[1]], [u[0], v[0]], puertas.lados],
  ];
  for (const [a, b, donde] of esquinas) {
    fachada(a, b, y, techo, donde);
    alero(a, b, ['esquina', 'esquina'], porche);
    if (arriba) fachada(a, b, techo + 0.25, arriba.techo, a[1] === b[1] ? reparte(u[0] + 4, u[1] - 4, 5.4) : reparte(v[0] + 4, v[1] - 4, 5.4));
  }
  const vuela = arriba ? 2.3 : 0.8;
  cubierta([u[0] - vuela, u[1] + vuela], [v[0] - vuela, v[1] + vuela], arriba?.techo ?? techo, arriba?.sube ?? 3, { x0: X(u[0]), x1: X(u[1]), z0: Z(v[1]), z1: Z(v[0]) });
  for (const k of puertas.sur.slice(1)) obra.candiles.push({ x: X(k - 2.7), y: y + 1.75, z: Z(v[0]), dx: 0, dz: 1 });
}

/** Hueco en la galería o la baranda para una escalinata de ese medio ancho. */
export const hueco = (medio: number) => medio + PRETIL + 0.04;

/** Las galerías de abajo de una terraza: suelo de ladrillo y, por fuera, cantos que recogen el agua del alero. */
export function andenes([u0, u1]: Rango, [v0, v1]: Rango) {
  for (const [material, m0, m1] of [['ladrillo', 0, 2.5], ['cantos', 2.5, 3.3]] as ['ladrillo' | 'cantos', number, number][]) {
    const h = material === 'ladrillo' ? 0.014 : 0.01;
    suelo(material, [u0 - m1, u1 + m1], [v0 - m1, v0 - m0], h);
    suelo(material, [u0 - m1, u1 + m1], [v1 + m0, v1 + m1], h);
    for (const u of [[u0 - m1, u0 - m0], [u1 + m0, u1 + m1]] as Rango[]) suelo(material, u, [v0 - m0, v1 + m0], h);
  }
}

/** Paso cubierto entre dos palacios, por `camino`, en el juego. Con `cortejo`, la pared de fuera va pintada, menos en el último tramo. */
export function galeria(camino: Punto[], pintar: 'cortejo' | 'nada') {
  const { columnas, vuelo, y, techo, sube } = GALERIA;
  const alto = y + techo;
  const rumbos = camino.slice(1).map(([x, z], i): Punto => [Math.sign(x - camino[i][0]), Math.sign(z - camino[i][1])]);
  /** La línea que va a `m` a la derecha del camino, con sus esquinas a inglete. */
  const paralela = (m: number) =>
    camino.map(([x, z], i): Punto => {
      const [a, b] = [rumbos[i - 1], rumbos[i]];
      const [n, k] = [a && [-a[1], a[0]], b && [-b[1], b[0]]];
      return [x + m * ((n?.[0] ?? 0) + (k && (!n || k[0] !== n[0]) ? k[0] : 0)), z + m * ((n?.[1] ?? 0) + (k && (!n || k[1] !== n[1]) ? k[1] : 0))];
    });
  const enPlano = ([x, z]: Punto): Punto => [x - X(0), Z(0) - z];
  rumbos.forEach(([dx, dz], i) => {
    const [p, q] = [camino[i], camino[i + 1]];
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
      obra.piezas.push({ forma, x0: x[0], x1: x[1], z0: z[0], z1: z[1], y0: h[0], y1: h[1] });
      return { x, z };
    };
    const base = tapa(columnas + 0.3, 'zocalo', [-0.3, y]);
    obra.suelos.push({ material: 'ladrillo', x0: base.x[0], x1: base.x[1], z0: base.z[0], z1: base.z[1], y: y + 0.004 });
    const cubre = tapa(vuelo, 'techo', [alto, alto + 0.12]);
    obra.techado.push({ x0: cubre.x[0], x1: cubre.x[1], z0: cubre.z[0], z1: cubre.z[1], y: alto + sube });

    for (const lado of [-1, 1]) {
      const [a, b] = [paralela(lado * columnas)[i], paralela(lado * columnas)[i + 1]].map(enPlano);
      const [w0, w1] = [paralela(lado * vuelo)[i], paralela(lado * vuelo)[i + 1]];
      const largo = Math.hypot(b[0] - a[0], b[1] - a[1]);
      // La primera y la última quedan a un paso de los otros tejados.
      const [t0, t1] = [i ? 0 : 0.7, i < rumbos.length - 1 ? largo : largo - 0.7];
      const vanos = Math.max(1, Math.round((t1 - t0) / 3.6));
      const sitios = Array.from({ length: vanos + 1 }, (_, k) => t0 + ((t1 - t0) * k) / vanos);
      // Fuera del recodo va la pared pintada; el último tramo es abierto.
      const pared = pintar === 'cortejo' && lado === 1 && i < 2;
      const en = (s: number): Punto => [a[0] + ((b[0] - a[0]) * s) / largo, a[1] + ((b[1] - a[1]) * s) / largo];
      for (const s of sitios) columna(...en(s), y, techo, 0.15);
      const ejeV = a[0] === b[0];
      viga(a, b, alto - 0.3, alto - 0.02, sitios.map((s) => en(s)[ejeV ? 1 : 0]));
      if (pared) pintada(a, b, [y, alto - 0.3], sitios.map((s) => en(s)[ejeV ? 1 : 0]), [-dz * lado, dx * lado]);
      const remate = (cual: number): Remate => {
        if (cual === 0 || cual === camino.length - 1) return 'recto';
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
      obra.faldones.push(f);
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
    obra.fachadas.push({ eje, desde, hasta, cara: centro + fuera * (m - 0.05), fuera, suelo: y0, techo: y1, puertas: [], ...(fuera !== haciaFuera && { postes: sitios.map(enJuego) }) });
  }
  const puestos = sitios.map(enJuego).sort((p, q) => p - q);
  const dentro = -haciaFuera as 1 | -1;
  puestos.slice(1).forEach((q, k) => {
    const libre = q - puestos[k] - 0.34;
    const ancho = Math.min(libre, (y1 - y0 - 0.5) * 1.5);
    // El cortejo va hacia el palacio 3.
    obra.murales.push({ eje, centro: (q + puestos[k]) / 2, cara: centro + dentro * (m - 0.05 + 0.05), fuera: dentro, y: y0 + 0.36, ancho, escena: (k * 3 + (ejeV ? 0 : 1)) % 4, volver: true });
  });
}
