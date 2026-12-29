// Vuelca a JSON la mitad oeste de src/plano.ts para que la lea blender/palacio.py.
import { writeFileSync } from 'node:fs';
import { mitad, RECINTO, SALON } from '../src/plano.ts';
import { palacio3 } from '../src/palacio3.ts';
import { CAMINO, hierba, hondura, terreno } from '../src/terreno.ts';

/** De `a` a `b` en pasos de más o menos `paso`. */
const linea = (a, b, paso) => Array.from({ length: Math.round((b - a) / paso) + 1 }, (_, i) => a + ((b - a) * i) / Math.round((b - a) / paso));
// El patio va en cuadrícula hasta el borde del camino; justo en el borde ya está arriba.
const xs = linea(RECINTO.x0, -CAMINO.medio, 1);
const zs = linea(RECINTO.z0, RECINTO.z1, 1);
const patio = { xs, zs, y: zs.map((z) => xs.map((x) => terreno(x, z))), hierba: zs.map((z) => xs.map((x) => hierba(x, z))) };
const tramos = linea(RECINTO.z0, RECINTO.z1, 0.5);
const camino = { ...CAMINO, zs: tramos, y: tramos.map((z) => -hondura(z)) };

writeFileSync(new URL('./plano.json', import.meta.url), JSON.stringify({ ...mitad, salon: SALON, recinto: { ...RECINTO, x1: 0 }, patio, camino }, null, 1));
writeFileSync(new URL('./plano3.json', import.meta.url), JSON.stringify(palacio3, null, 1));
console.log(`${mitad.piezas.length} piezas, ${mitad.tejados.length} tejados, ${mitad.faldones.length} faldones`);
