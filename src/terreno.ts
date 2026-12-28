// La forma del suelo, en metros: el camino hundido entre las dos mitades, los desniveles del patio y el foso.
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

/** El patio por su cara de dentro; al sur no hay muro sino un foso, que se cruza por el camino. */
export const PATIO = { x: 86, z0: -71, z1: 25 } as const;
export const FOSO = { z: 28.1, medio: 2.7, hondo: 1.7, paso: 2.7 };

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
export const RIO = { z: 188, medio: 46, agua: -4.7, hondo: 3.4 } as const;
/** Por dónde va el centro del río a esa altura de su recorrido. */
const curso = (x: number) => RIO.z + 9 * Math.sin(x * 0.011 + 0.6) + 3 * Math.sin(x * 0.034);
/** Distancia al centro del río. */
const alRio = (x: number, z: number) => Math.abs(z - curso(x) - 1.2 * Math.sin(x * 0.17) - 0.5 * Math.sin(x * 0.43));

/** Lo que se puede andar por el campo: hasta el agua, y a los lados hasta las arboledas. */
export const CAMPO = { x: 122 } as const;

/** Fuera del recinto: llano junto a los muros y con lomas suaves a lo lejos. */
function campo(x: number, z: number) {
  const lado = Math.abs(x);
  const lejos = Math.hypot(Math.max(0, lado - PATIO.x), Math.max(0, z - PATIO.z1 - 6, PATIO.z0 - z));
  const rio = alRio(x, z);
  // Hacia el río el campo baja: así se ve el agua desde la terraza.
  const vega = 3 * suave(45, 125, z);
  const lomas = (ondas(x * 0.12, z * 0.12) + 0.35) * (z > 0 ? 1 : 2.2) * suave(10, 140, lejos) * suave(RIO.medio + 4, RIO.medio + 45, rio) + 0.12 * ondas(x, z) * suave(0, 8, lejos);
  const cauce = RIO.hondo * suave(RIO.medio + 6, RIO.medio - 5, rio);
  const foso = FOSO.hondo * suave(FOSO.medio, 0.7, Math.abs(z - FOSO.z)) * suave(FOSO.paso, FOSO.paso + 2.2, lado) * suave(130, 100, lado);
  return lomas * suave(1.6, 7, lado) - foso - cauce - vega;
}

/** Altura del suelo de tierra; lo construido va aparte, en `piezas`. */
export function terreno(x: number, z: number) {
  const lado = Math.abs(x);
  if (lado > PATIO.x || z > PATIO.z1 || z < PATIO.z0) return campo(x, z);
  return lado < CAMINO.medio ? -hondura(z) : relieve(lado, z);
}

/** Cuánta hierba hay en cada sitio, de 0 a 1: ninguna donde se pisa y mucha hacia los bordes. */
export function hierba(x: number, z: number) {
  const lado = Math.abs(x);
  const camino = suave(2, 4.5, lado);
  if (lado > PATIO.x || z > PATIO.z1 || z < PATIO.z0) return camino;
  return Math.max(suave(PATIO.x - 9, PATIO.x, lado) * suave(-14, -4, z), suave(PATIO.z1 - 9, PATIO.z1, z), suave(PATIO.z0 + 6, PATIO.z0, z)) * camino;
}

/** Fuera del recinto no hay muros: la detienen el agua y, a los lados, las arboledas. */
export function limitar(p: { x: number; z: number }) {
  const { x: ancho, z0, z1 } = PATIO;
  const fuera = z1 + 0.4;
  p.x = Math.min(CAMPO.x, Math.max(-CAMPO.x, p.x));
  // Por detrás de los muros no hay nada que ver.
  if (Math.abs(p.x) > ancho + 0.4 && p.z < fuera) p.z = fuera;
  if (p.z < z0) p.z = z0;
  // Se para con los pies casi en el agua.
  for (let i = 0; i < 40 && p.z > z1 + 60 && campo(p.x, p.z) < RIO.agua + 0.12; i++) p.z -= 0.05;
}
