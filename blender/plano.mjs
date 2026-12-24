// Vuelca a JSON la mitad oeste de src/plano.ts para que la lea blender/palacio.py.
import { writeFileSync } from 'node:fs';
import { mitad, RECINTO, SALON } from '../src/plano.ts';

writeFileSync(new URL('./plano.json', import.meta.url), JSON.stringify({ ...mitad, salon: SALON, recinto: { ...RECINTO, x1: 0 } }, null, 1));
console.log(`${mitad.piezas.length} piezas, ${mitad.tejados.length} tejados, ${mitad.faldones.length} faldones`);
