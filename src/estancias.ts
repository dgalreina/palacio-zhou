import { DESPACHO, enCuarto, enDespacho, enPisoAlto } from './plano.ts';
import { MURALLA, PATIO, SOLARES } from './terreno.ts';

// En qué planta y estancia está alguien, por su posición. Lo calcula el juego y el servidor lo cuenta con estas palabras:
// al servidor solo viaja el nombre corto. Las medidas son las de `trazar` y `salon`, en src/plano.ts.

/** Las de una mitad del palacio: con «-o» van las de la corte (oeste) y con «-e», las del rey (este). */
const DENTRO = {
  balcon: ['arriba del todo, en el balcón del piso alto del salón', 'arriba del todo, en el balcón del piso alto del salón'],
  alto: ['arriba del todo, en el piso alto del salón del trono', 'arriba del todo, en el piso alto del salón del rey'],
  rampa: ['la rampa que sube al piso alto', 'la rampa que sube al piso alto'],
  salon: ['el salón del trono, en la planta de la terraza', 'el salón privado del rey, en la planta de la terraza'],
  sala: ['la sala abierta que hay detrás del salón, en la terraza', 'la sala abierta que hay detrás del salón, en la terraza'],
  'terraza-sur': ['la parte sur de la terraza, al aire, sobre el patio', 'la parte sur de la terraza, al aire, sobre el patio'],
  terraza: ['la terraza, en alto', 'la terraza, en alto'],
  'porche-sur': ['la planta baja, en el porche del sur, donde dan los cuartos de las mujeres', 'la planta baja, en el porche del sur'],
  'porche-norte': ['la planta baja, en el porche del norte, donde las despensas', 'la planta baja, en el porche del norte'],
  escalera: ['una escalera, entre el patio y la terraza', 'una escalera, entre el patio y la terraza'],
  galeria: ['la planta baja, en las galerías que rodean la terraza', 'la planta baja, en las galerías que rodean la terraza'],
} as const;

const FUERA: Record<string, string> = {
  puente: 'el puente cubierto que une las dos mitades del palacio, a la altura de la terraza',
  'cuarto-yun': 'el cuarto de Yun, en la planta baja, en la mitad de la corte',
  despacho: 'el despacho del intendente Shen, en la planta de la terraza, en la mitad de la corte',
  patio: 'el patio, abajo, al aire libre',
  poniente: 'el otro palacio, el de poniente, al aire libre',
  noroeste: 'el palacio alto del noroeste, al aire libre',
  norte: 'la casa del norte, al aire libre',
  recinto: 'los patios grandes que rodean el palacio, al aire libre, dentro de la muralla',
  ciudad: 'la ciudad, fuera de la muralla',
};

const MITAD = { o: 'en la mitad de la corte, la del oeste', e: 'en la mitad del rey, la del este' };

/** Dicho con palabras, o nada si el nombre no es de ninguno. */
export function contarEstancia(id: unknown): string | undefined {
  if (typeof id !== 'string') return;
  if (Object.hasOwn(FUERA, id)) return FUERA[id];
  const [, sitio, lado] = /^(.+)-([oe])$/.exec(id) ?? [];
  if (!sitio || !Object.hasOwn(DENTRO, sitio)) return;
  return `${DENTRO[sitio as keyof typeof DENTRO][lado === 'o' ? 0 : 1]}, ${MITAD[lado as 'o' | 'e']}`;
}

export function dondeEsta(p: { x: number; y: number; z: number }): string {
  const { x, y, z } = p;
  if (enCuarto(p)) return 'cuarto-yun';
  if (y > DESPACHO.y0 - 0.4 && enDespacho(p)) return 'despacho';
  // `u`, hacia el centro desde el borde de fuera de su mitad; `v`, hacia el norte desde el frente.
  const u = 62.8 - Math.abs(x);
  const v = -17 - z;
  const en = (sitio: keyof typeof DENTRO) => `${sitio}-${x > 0 ? 'e' : 'o'}`;
  const palacio = u > -4 && v > -4 && v < 37 && !(u > 47 && v > 22);
  if (!palacio) {
    const solar = SOLARES.findIndex((s) => x > s.x0 && x < s.x1 && z > s.z0 && z < s.z1);
    if (solar >= 0) return ['poniente', 'noroeste', 'norte'][solar]!;
    if (x < MURALLA.x0 || x > MURALLA.x1 || z < MURALLA.z0 || z > MURALLA.z1) return 'ciudad';
    return Math.abs(x) <= PATIO.x && z >= PATIO.z0 && z <= PATIO.z1 ? 'patio' : 'recinto';
  }
  const enSalon = u > 18.25 && u < 32.65 && v > 10.6 && v < 23.6;
  if (enPisoAlto(y)) return en(v < 11.1 ? 'balcon' : 'alto');
  if (y > 4.5) {
    if (u > 41 && v > 13.7 && v < 16.5) return 'puente';
    if (y > 5.1 && u > 15 && u < 18.3) return en('rampa');
    if (enSalon) return en('salon');
    if (u > 10.6 && u < 41 && v >= 23.6 && v < 32.2) return en('sala');
    return en(v < 8.3 ? 'terraza-sur' : 'terraza');
  }
  if (y > 1.2) return en('escalera');
  if (y > 0.5 && v >= 0 && v < 2.6 && u < 31) return en('porche-sur');
  if (y > 0.5 && v > 29.7 && v < 33 && u > 11 && u < 40) return en('porche-norte');
  const alrededor = u > -2.6 && v > -2.6 && v < 35.6;
  return alrededor ? en('galeria') : 'patio';
}
