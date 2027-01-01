import type { Gesto } from './gestos.ts';
import { arboles, CENTRO_SALON, CUARTO, PALANQUIN, personajes, piezas, porteadores, SALON, SALON_ALTO } from './plano.ts';
import { MURALLA, terreno } from './terreno.ts';

/** Un sitio del palacio donde pararse. `giro`, hacia dónde se mira: 0 es el sur. */
export interface Lugar {
  id: string;
  /** Como lo nombraría alguien de la casa. */
  nombre: string;
  /** Lo que se ve o se puede hacer allí. */
  que: string;
  x: number;
  y: number;
  z: number;
  giro: number;
  /** Lo que tiene de noche. Sin esto, de noche no va nadie allí a pasar el rato. */
  noche?: string;
  /** La madera de la baranda en que se apoya. */
  baranda?: { x: number; y: number; z: number };
}

/** Hacia dónde queda el sol, que cae del suroeste (SOL, en src/escena.ts). */
export const AL_SOL = Math.atan2(-18, 33);
const [SUR, NORTE, OESTE, ESTE] = [0, Math.PI, -Math.PI / 2, Math.PI / 2];
const { x: CX, z: CZ } = CENTRO_SALON;
const abajo = SALON.y0;
const arriba = SALON_ALTO.y0;
/** Del borde de la terraza (medidas del plano) a las del juego. */
const U = (u: number) => u - 62.8;
const V = (v: number) => -17 - v;

const lugar = (id: string, nombre: string, que: string, x: number, y: number, z: number, giro: number): Lugar => ({ id, nombre, que, x, y, z, giro });

/** Altura de la madera y separación de sus remates de bronce (`barandilla`, en blender/palacio.py). */
const MADERA = 0.795;
const REMATES = 1.5;
/** Lo cerca que se pone: lo justo para llegar con las manos. */
const CERCA = 0.345;

/** Lo arrima a la baranda que tiene al sur o al norte, entre dos remates, para que se apoye. */
function apoyado(l: Lugar): Lugar {
  const s = Math.cos(l.giro) > 0 ? 1 : -1;
  const suyas = piezas.filter((p) => p.forma === 'baranda' && Math.abs(p.y0 - l.y) < 0.1 && p.x1 - p.x0 > 1 && l.x > p.x0 && l.x < p.x1);
  const lejos = (p: (typeof suyas)[number]) => ((p.z0 + p.z1) / 2 - l.z) * s;
  const p = suyas.filter((b) => lejos(b) > 0).sort((a, b) => lejos(a) - lejos(b))[0];
  if (!p) return l;
  const [a, b] = [p.x0 + 0.05, p.x1 - 0.05];
  const n = Math.max(1, Math.round((b - a) / REMATES));
  const x = a + ((Math.min(Math.max(Math.floor(((l.x - a) / (b - a)) * n), 0), n - 1) + 0.5) * (b - a)) / n;
  const z = (p.z0 + p.z1) / 2;
  return { ...l, x, z: z - s * CERCA, giro: s > 0 ? SUR : NORTE, baranda: { x, y: l.y + MADERA, z } };
}

export const LUGARES: Lugar[] = [
  apoyado(lugar('balcon', 'el balcón del piso alto', 'da el sol en la cara y se ven, por encima de la muralla, la ciudad, el río Wei y los montes', CX - 3.1, arriba, V(9.75), AL_SOL)),
  apoyado(lugar('balcon-este', 'el otro lado del balcón', 'da el sol y se ven el puente y el camino hundido', CX + 3.1, arriba, V(9.75), AL_SOL)),
  apoyado(lugar('terraza-sur', 'la baranda de la terraza, al sur', 'sol, el patio debajo y, por encima de la muralla, la ciudad y el río', U(26), abajo, V(0.8), AL_SOL)),
  apoyado(lugar('esquina', 'la esquina suroeste de la terraza', 'el rincón con más sol de la tarde, y nadie pasa por allí', U(0.9), abajo, V(0.9), AL_SOL)),
  apoyado(lugar('puente', 'el puente entre las dos mitades', 'corre el viento y se ve pasar el camino por debajo', U(60), abajo, V(14.45), SUR)),
  apoyado(lugar('terraza-norte', 'la baranda del norte', 'sombra y silencio; hacia allí queda Yan, muy lejos', U(24), abajo, V(32.3), NORTE)),
  lugar('sala-norte', 'la sala abierta detrás del salón', 'columnas, aire y sombra: buena para pasear', U(22.4), abajo, V(29.4), NORTE),
  lugar('lampara-oeste', 'la lámpara del lado oeste del salón', 'una llama que mirar, junto al mural de los carros', SALON.x0 + 1.15, abajo, V(18.5), OESTE),
  lugar('lampara-estrado', 'la lámpara junto al estrado', 'una llama que mirar, cerca del asiento vacío del rey', CX + 1.95, abajo, SALON.z0 + 3.2, NORTE),
  lugar('mural', 'el mural del este del salón', 'caballos y carros pintados', SALON.x1 - 0.6, abajo, V(17), ESTE),
  lugar('salon', 'el centro del salón', 'el sitio donde se recibe a la gente', CX + 2.3, abajo, CZ + 0.6, -0.3),
  lugar('campanas', 'las campanas de bronce del piso alto', 'están mudas casi siempre', CX, arriba, SALON.z0 + 1.75, NORTE),
  lugar('citara', 'la cítara del piso alto', 'le recuerda la música de Yan', U(29.6), arriba, V(17.0), NORTE),
  lugar('lampara-alta', 'la lámpara del piso alto', 'una llama que mirar, a solas', CX - 1.95, arriba, SALON.z0 + 3.2, NORTE),
];

const LUNA = 'la luna, las estrellas y, abajo, las antorchas del patio';
const DE_NOCHE: Record<string, string> = {
  balcon: LUNA,
  'balcon-este': LUNA,
  'terraza-sur': 'el fresco, la luna y las antorchas del patio, debajo',
  'lampara-oeste': 'una llama que mirar, junto al mural de los carros',
  'lampara-estrado': 'una llama que mirar, cerca del asiento vacío del rey',
  'lampara-alta': 'una llama que mirar, a solas',
  mural: 'los caballos pintados, que con la luz de las lámparas parece que se mueven',
  salon: 'el salón vacío, con las lámparas encendidas',
  campanas: 'el bronce a la luz de las lámparas, y ni un ruido',
  citara: 'le recuerda la música de Yan, y a estas horas más',
};
for (const l of LUGARES) l.noche = DE_NOCHE[l.id];

/** Donde para la furen, casi todo en la mitad del este, el espejo de la otra. */
export const ESTANCIAS: Lugar[] = [
  lugar('furen-puerta', 'la terraza, ante el salón del este', 'el sol de su lado', -CX, abajo, -23, SUR),
  lugar('furen-baranda', 'la baranda del sur, en la mitad del rey', 'el patio debajo y la ciudad a lo lejos', -U(26), abajo, V(1.4), SUR),
  lugar('furen-balcon', 'su balcón del piso alto', 'se ve quién cruza el patio', -(CX - 3.1), arriba, V(10.2), SUR),
  lugar('furen-puente', 'el puente entre las dos mitades', 'corre el viento y se la ve desde abajo', -U(60), abajo, V(14.45), SUR),
  lugar('furen-poniente', 'la terraza de la mitad de la corte', 'donde la ven pasar', U(34), abajo, V(3), SUR),
  lugar('furen-salon', 'su salón, en la mitad del este', 'las lámparas encendidas', -(CX + 2.3), abajo, CZ + 0.6, 0.3),
];

/** El sitio con nombre donde está alguien, si está en alguno. */
export function cercaDe({ x, y, z }: { x: number; y: number; z: number }, sitios: readonly Lugar[] = LUGARES): Lugar | undefined {
  const lejos = (l: Lugar) => Math.hypot(l.x - x, l.z - z) + (Math.abs(l.y - y) > 1.5 ? Infinity : 0);
  const mejor = sitios.reduce((a, b) => (lejos(b) < lejos(a) ? b : a));
  return lejos(mejor) < AL_LADO ? mejor : undefined;
}
const AL_LADO = 5;

/** Un alto en la ronda de Shen, y cuánto se queda. */
export interface Parada extends Lugar {
  segundos: number;
  /** Allí no está de pie: se sienta sobre los talones. */
  deRodillas?: boolean;
}

const puesto = personajes.find((p) => p.quien === 'shen')!;
const parada = (segundos: number, l: Lugar): Parada => ({ ...l, segundos });
const enSuPuesto = (id: string, segundos: number) =>
  parada(segundos, lugar(id, 'el puesto del patio, junto al camino', 'ver que el patio esté barrido, recibir lo que llega para la casa y saludar a quien pase', puesto.x, puesto.y, puesto.z, puesto.giro));

/**
 * La ronda de Shen, en orden: en cada sitio hace guardia un buen rato. `que` es lo que le toca hacer allí, y él lo sabe.
 * Nunca son los sitios de Dan, para que no se los quiten.
 */
export const RONDA: Parada[] = [
  enSuPuesto('puesto', 100),
  // En su estera, detrás de la mesa y de cara a la puerta de quien venga (src/despacho.ts).
  { ...parada(120, lugar('ronda-despacho', 'el despacho, arriba, en el ala de poniente', 'sentarte en tu estera, ante la mesa, a anotar en las tablillas lo que entra y sale de la casa, repasarlas y sellarlas', -55.6, abajo, -29.45, NORTE)), deRodillas: true },
  parada(75, lugar('ronda-puente', 'el puente entre las dos mitades del palacio', 'repasar las barandas y las tablas, y mirar si viene ya el carro de la leña', 1.6, abajo, V(15.1), SUR)),
  parada(60, lugar('ronda-salon', 'el salón de abajo', 'comprobar que cada cosa está en su sitio, esteras, mesas y lámparas, y que a ninguna le falta aceite', CX - 2.3, abajo, CZ + 1.2, NORTE)),
  parada(60, lugar('ronda-campanas', 'el piso alto, ante las campanas de bronce', 'contarlas una a una: tienen que ser veinte, doce pequeñas arriba y ocho grandes abajo', CX + 1.3, arriba, SALON.z0 + 1.75, NORTE)),
  parada(75, lugar('ronda-balcon', 'el balcón del piso alto', 'ver desde lo alto que todo marcha en el patio y, de paso, mirar un momento la ciudad y el río', CX, arriba, V(9.6), SUR)),
  parada(60, lugar('ronda-norte', 'la sala abierta del norte, detrás del salón', 'ver si hay goteras o corrientes de aire, que es la parte más fría de la casa', -32.5, abajo, V(28.6), NORTE)),
  enSuPuesto('puesto-tarde', 90),
  parada(0, lugar('palanquin', 'el palanquín, a la entrada', 'pedir a los porteadores que te lleven a casa: has terminado la jornada', PALANQUIN.x - 0.25, terreno(PALANQUIN.x - 0.25, PALANQUIN.z + 3.5), PALANQUIN.z + 3.5, NORTE)),
];

/** Hasta donde llega Shen si va con ella a su cuarto: en el porche, a un lado de la puerta, para no taparla. Desde ahí se ve dentro. */
export const UMBRAL = lugar('cuarto-yun', 'la puerta del cuarto de Yun, abajo, en el porche del sur', 'dejarla en su puerta', CUARTO.puerta.x + 0.7, CUARTO.y0, CUARTO.puerta.z + 1.15, NORTE);

/** Un sitio de los que esperan con el palanquín, y lo que puede hacer allí cada uno. */
export interface Espera extends Lugar {
  gestos: readonly Gesto[];
  /** El suyo, al que vuelve. */
  de?: string;
  /** Desde allí ya no se vigila el palanquín: solo se va uno si el otro se queda. */
  lejos?: boolean;
  /** Tan lejos, que solo va con ella. */
  paseo?: boolean;
}
const espera = (id: string, nombre: string, que: string, x: number, z: number, giro: number, gestos: readonly Gesto[], mas: Pick<Espera, 'de' | 'lejos' | 'paseo'> = {}): Espera => ({
  ...lugar(id, nombre, que, x, terreno(x, z), z, giro),
  gestos,
  ...mas,
});
const { x: PX, z: PZ, medio } = PALANQUIN;
const DE_PIE: readonly Gesto[] = ['jarras', 'descansa', 'atras', 'estira', 'rasca', 'seca', 'cuclillas'];
export const ESPERA: Espera[] = [
  ...porteadores.map((p) => espera(`puesto-${p.quien}`, 'tu sitio de siempre, al lado del palanquín', 'esperar', p.x, p.z, p.giro, DE_PIE, { de: p.quien })),
  espera('delante', 'la parte de delante del palanquín', 'mirar si las varas están derechas', PX, PZ + medio.z + 1.95, NORTE, ['revisa', 'jarras', 'seca']),
  espera('detras', 'la parte de atrás del palanquín', 'mirar los nudos de las varas', PX, PZ - medio.z - 1.95, SUR, ['revisa', 'descansa', 'rasca']),
  espera('otro-lado', 'el otro lado del palanquín', 'quitarle el polvo a las cortinas', PX + medio.x + 0.95, PZ + 0.2, OESTE, ['revisa', 'atras', 'cuclillas']),
  espera('camino', 'la orilla del camino', 'mirar si viene alguien por el sur', 3.4, 16.4, -0.12, ['visera', 'descansa', 'jarras']),
  espera('cuesta', 'lo alto de la cuesta', 'mirar el río por encima de la muralla', 7.5, 30, 0.1, ['cuclillas', 'visera', 'estira'], { lejos: true }),
  espera('patio', 'el patio, unos pasos más allá', 'estirar las piernas al sol', 11, 8.5, AL_SOL, ['estira', 'jarras', 'atras'], { lejos: true }),
  espera('sofora', 'la sófora vieja del patio', 'sombra y hojas secas en el suelo', -15.2, 10.6, 0.6, ['cuclillas', 'atras', 'estira'], { lejos: true }),
  espera('sauce', 'el sauce de la cuesta', 'sombra fresca, a medio camino de la muralla', 41.8, 42, 0.6, ['cuclillas', 'descansa', 'atras'], { lejos: true, paseo: true }),
  espera('puerta', 'la puerta del sur', 'dos hojas de madera muy altas, cerradas, y al otro lado se oye la ciudad', 3.2, 70, 0, ['jarras', 'descansa'], { lejos: true, paseo: true }),
  espera('patio-este', 'el patio grande del este', 'mucho sitio, silencio y una sófora vieja', 115.6, -19.5, 0.6, ['cuclillas', 'estira', 'visera'], { lejos: true, paseo: true }),
  espera('patio-oeste', 'el patio del palacio de poniente', 'la escalinata doble enfrente, sol toda la tarde y nadie que mande nada', -139.5, 38, AL_SOL, ['jarras', 'atras', 'visera'], { lejos: true, paseo: true }),
  espera('patio-gobierno', 'el patio del palacio de los despachos', 'dos sóforas y tres tejados uno encima de otro', -236, -52, NORTE, ['visera', 'jarras', 'atras'], { lejos: true, paseo: true }),
  espera('portal-norte', 'el portal de la casa del norte', 'por el portal se ve el patio, con su pozo y sus árboles', -88.5, -92, NORTE, ['atras', 'descansa', 'cuclillas'], { lejos: true, paseo: true }),
];

/** Los palacios 3, 2 y 5, con sus galerías. */
const VEDADOS = [
  { x0: -203.3, x1: -92.7, z0: -26.3, z1: 22.3 },
  { x0: -303.3, x1: -175.7, z0: -108.3, z1: -67.7 },
  { x0: -129.9, x1: -52.1, z0: -155.9, z1: -96 },
];
/** Los porteadores no suben a los palacios ni pasan bajo ellos. */
export const vedado = ({ x, z }: { x: number; z: number }) =>
  (z < -11 && z > MURALLA.z0 / 2 && Math.abs(x) < 78) || VEDADOS.some((v) => x > v.x0 && x < v.x1 && z > v.z0 && z < v.z1);
