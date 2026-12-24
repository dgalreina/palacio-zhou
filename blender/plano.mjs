// Vuelca src/plano.ts a JSON para que lo lea blender/palacio.py.
import { writeFileSync } from 'node:fs';
import { escaleras, piezas, RECINTO, tejados } from '../src/plano.ts';

writeFileSync(new URL('./plano.json', import.meta.url), JSON.stringify({ piezas, tejados, escaleras, recinto: RECINTO }, null, 1));
console.log(`${piezas.length} piezas, ${tejados.length} tejados`);
