// Vuelca a JSON la mitad oeste de src/plano.ts para que la lea blender/palacio.py.
import { writeFileSync } from 'node:fs';
import { CUARTO, DESPACHO, mitad, RECINTO, SALON } from '../src/plano.ts';
import { palacio2 } from '../src/palacio2.ts';
import { palacio3 } from '../src/palacio3.ts';
import { palacio5 } from '../src/palacio5.ts';
import { CAMINO, hierba, hondura, terreno } from '../src/terreno.ts';

/** De `a` a `b` en pasos de más o menos `paso`. El último es `b` justo: con -1,5999… el borde del patio caía al fondo del camino. */
const linea = (a, b, paso) => {
  const n = Math.round((b - a) / paso);
  return Array.from({ length: n + 1 }, (_, i) => (i === n ? b : a + ((b - a) * i) / n));
};
// El patio va en cuadrícula hasta el borde del camino; justo en el borde ya está arriba.
const xs = linea(RECINTO.x0, -CAMINO.medio, 1);
const zs = linea(RECINTO.z0, RECINTO.z1, 1);
const patio = { xs, zs, y: zs.map((z) => xs.map((x) => terreno(x, z))), hierba: zs.map((z) => xs.map((x) => hierba(x, z))) };
const tramos = linea(RECINTO.z0, RECINTO.z1, 0.5);
const camino = { ...CAMINO, zs: tramos, y: tramos.map((z) => -hondura(z)) };

writeFileSync(new URL('./plano.json', import.meta.url), JSON.stringify({ ...mitad, salon: SALON, recinto: { ...RECINTO, x1: 0 }, patio, camino }, null, 1));
writeFileSync(new URL('./plano-cuarto.json', import.meta.url), JSON.stringify(CUARTO, null, 1));
writeFileSync(new URL('./plano-despacho.json', import.meta.url), JSON.stringify({ ...DESPACHO, fachadas: mitad.fachadas.filter((f) => f.aparte && f.suelo === DESPACHO.y0) }, null, 1));
for (const [cual, palacio] of [[2, palacio2], [3, palacio3], [5, palacio5]]) writeFileSync(new URL(`./plano${cual}.json`, import.meta.url), JSON.stringify(palacio, null, 1));
console.log(`${mitad.piezas.length} piezas, ${mitad.tejados.length} tejados, ${mitad.faldones.length} faldones`);
