// La forma del suelo, en metros: el camino hundido entre las dos mitades, los desniveles de los patios, la cuesta hasta la
// muralla y, fuera, la ladera que baja al llano de la ciudad y el río.
// La usan las colisiones, el dibujo del campo y, a través de blender/plano.mjs, blender/palacio.py.

/** El camino pasa bajo el puente por el eje, x = 0. `sur` y `norte` son [donde empieza a bajar, donde llega al fondo]. */
export const CAMINO = {
  medio: 1.6,
  hondo: 3.3,
  sur: [14, -9],
  norte: [-62, -40],
  /** Caballón de tierra en el borde, para no caerse. */
  bordillo: { ancho: 0.28, alto: 0.42 },
  /** Los carros de Qin medían 6 pies entre ruedas. */
  rodada: { x: 0.69, ancho: 0.1, hondo: 0.045 },
} as const;

/** El patio del palacio: el suelo que trae hecho blender/palacio.py. Lo de alrededor lo dibuja src/campo.ts. */
export const PATIO = { x: 86, z0: -71, z1: 25 } as const;

/**
 * La muralla de los palacios, por el eje del muro. La de verdad medía unos 870 × 500 m: aquí es algo más de la mitad, con los
 * palacios a las distancias publicadas. `medio` es medio grueso al pie.
 */
export const MURALLA = { x0: -330, x1: 205, z0: -180, z1: 75, alto: 3.6, medio: 1.1 } as const;
/** Medio ancho del hueco de las puertas, en el eje del camino. */
export const PUERTA = 2.3;

/** Lo que baja el suelo hacia la muralla del sur: así, desde el patio, se ve el río por encima de ella. */
const CUESTA = { desde: 28, hasta: 72, baja: 6.5 } as const;
/** La ladera de fuera, donde acaba la terraza natural en que están los palacios. La de verdad baja unos 20 m: con tanto, la muralla taparía la ciudad. */
const LADERA = { desde: 83, hasta: 119, baja: 4.5 } as const;
/** El llano de la ciudad. */
export const LLANO = -(CUESTA.baja + LADERA.baja);

const suave = (a: number, b: number, x: number) => {
  const t = Math.min(1, Math.max(0, (x - a) / (b - a)));
  return t * t * (3 - 2 * t);
};

/** Lo que baja el camino a esa altura de su recorrido. */
export function hondura(z: number) {
  return CAMINO.hondo * Math.min(suave(CAMINO.sur[0], CAMINO.sur[1], z), suave(CAMINO.norte[0], CAMINO.norte[1], z));
}

/** Ondas sueltas que no se repiten a la vista. */
const ondas = (x: number, z: number) =>
  Math.sin(x * 0.31 + 1.3 * Math.sin(z * 0.17)) * 0.5 + Math.sin(z * 0.37 + 1.1 * Math.sin(x * 0.13) + 2) * 0.35 + Math.sin((x + z) * 0.61) * 0.15;

/** Desniveles del patio, solo en su parte abierta. Es igual a los dos lados del camino, como el palacio. */
function relieve(x: number, z: number) {
  const lejos = suave(3, 10, x) * suave(PATIO.x, PATIO.x - 6, x);
  return 0.17 * (ondas(x, z) + 0.5) * lejos * suave(-7, 1, z) * suave(PATIO.z1, PATIO.z1 - 5, z);
}

/** El río Wei, que pasa al sur de este a oeste. `agua` es la altura a la que corre. */
export const RIO = { z: 318, medio: 50, agua: LLANO - 1.5, hondo: 3.4 } as const;
/** Por dónde va el centro del río a esa altura de su recorrido. */
const curso = (x: number) => RIO.z + 9 * Math.sin(x * 0.011 + 0.6) + 3 * Math.sin(x * 0.034);
/** Distancia al centro del río. */
const alRio = (x: number, z: number) => Math.abs(z - curso(x) - 1.2 * Math.sin(x * 0.17) - 0.5 * Math.sin(x * 0.43));

/** Lo que se aparta del patio. */
export const lejosDelPatio = (x: number, z: number) => Math.hypot(Math.max(0, Math.abs(x) - PATIO.x), Math.max(0, z - PATIO.z1, PATIO.z0 - z));

/** Donde se levantan los palacios 3, 2 y 5: ahí la tierra está allanada y barrida. */
export const SOLARES = [
  { x0: -206, x1: -88, z0: -29, z1: 29 },
  { x0: -306, x1: -173, z0: -111, z1: -60 },
  { x0: -133, x1: -50, z0: -159, z1: -96 },
] as const;
const alSolar = (x: number, z: number) => Math.min(...SOLARES.map((s) => Math.hypot(Math.max(0, s.x0 - x, x - s.x1), Math.max(0, s.z0 - z, z - s.z1))));

/** Sendas de tierra pisada de unos palacios a otros: de dónde a dónde va cada tramo, en [x, z]. */
export const SENDAS = [
  [[-157, 30], [-157, 35]],
  [[-139, 30], [-139, 35]],
  [[-157, 35], [-84, 33]],
  [[-91, -99], [-91, -82]],
  [[-91, -82], [-3, -79]],
  [[-239.5, -56], [-239.5, -47]],
  [[-239.5, -47], [-91, -82]],
] as const;
export const SENDA = { dentro: 0.9, fuera: 2.6 } as const;
const aSenda = (x: number, z: number) =>
  Math.min(...SENDAS.map(([[a, b], [c, d]]) => {
    const [dx, dz] = [c - a, d - b];
    const t = Math.min(1, Math.max(0, ((x - a) * dx + (z - b) * dz) / (dx * dx + dz * dz)));
    return Math.hypot(x - a - t * dx, z - b - t * dz);
  }));

/** Alrededor del patio: los otros patios, la cuesta y, pasada la muralla, la ladera y el llano. */
function campo(x: number, z: number) {
  const lado = Math.abs(x);
  const cuesta = CUESTA.baja * suave(CUESTA.desde, CUESTA.hasta, z);
  // El loess se desmorona en entrantes y salientes; por el camino baja derecho.
  const muerde = (6 * Math.sin(x * 0.021) + 4 * Math.sin(x * 0.073 + 1) + 2 * Math.sin(x * 0.19)) * suave(5, 22, lado);
  const ladera = LADERA.baja * suave(LADERA.desde + Math.max(0, muerde) * 0.6, LADERA.hasta + muerde, z);
  const ondula = 0.13 * ondas(x, z) * suave(0, 10, lejosDelPatio(x, z)) * suave(2.5, 8, lado) * suave(0, 8, alSolar(x, z));
  const lomas = z < MURALLA.z0 ? 2.5 * (ondas(x * 0.12, z * 0.12) + 0.35) * suave(MURALLA.z0 - 25, MURALLA.z0 - 180, z) : 0;
  return ondula + lomas - cuesta - ladera - RIO.hondo * suave(RIO.medio + 6, RIO.medio - 5, alRio(x, z));
}

/** Altura del suelo de tierra; lo construido va aparte, en `piezas`. */
export function terreno(x: number, z: number) {
  const lado = Math.abs(x);
  if (lado > PATIO.x || z > PATIO.z1 || z < PATIO.z0) return campo(x, z);
  return lado < CAMINO.medio ? -hondura(z) : relieve(lado, z);
}

/** Cuánta hierba hay en cada sitio, de 0 a 1: ninguna donde se pisa y mucha al pie de la muralla. La misma cuenta, en src/campo.ts. */
export function hierba(x: number, z: number) {
  const { x0, x1, z0, z1 } = MURALLA;
  const muro = Math.min(x - x0, x1 - x, z - z0, z1 - z);
  const patios = 0.45 * suave(0, 16, lejosDelPatio(x, z)) + 0.35 * suave(30, 52, z);
  return Math.max(suave(15, 2, muro), patios) * suave(2, 4.5, Math.abs(x)) * suave(0, 5, alSolar(x, z)) * suave(SENDA.dentro, SENDA.fuera, aSenda(x, z));
}

/** De la muralla no se sale: la detiene el muro, y esto es por si acaso. */
export function limitar(p: { x: number; z: number }) {
  const { x0, x1, z0, z1, medio } = MURALLA;
  p.x = Math.min(x1 - medio, Math.max(x0 + medio, p.x));
  p.z = Math.min(z1 - medio, Math.max(z0 + medio, p.z));
}
