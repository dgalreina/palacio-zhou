// El tiempo del juego. Un día son 60 minutos del reloj: 40 de sol y 20 de noche. No lleva nada de gráficos, para que también lo pueda leer el servidor.

/** Lo que dura un día en el reloj. El minuto 0 es la salida del sol. */
export const DIA = 60;
/** Cuántas veces más deprisa que de verdad corre el reloj. Con 1, el día dura una hora; con 3, veinte minutos (provisional, para verlo pasar entero). */
export const PRISA = 3;
export const PUESTA = 40;

/**
 * La jornada de Shen y de los porteadores, en minutos del día: cuándo salen de casa para que la puerta del sur se abra con el sol, y cuándo
 * lo deja todo, como muy tarde, para que se cierre tras ellos al ponerse. Andar cuesta lo mismo vaya como vaya el reloj: con prisa, hay que contar más.
 */
export const SALE_DE_CASA = DIA - 1.1 * PRISA;
export const RECOGE = PUESTA - 2.2 * PRISA;
/** Es hora de estar en palacio trabajando. */
export const deJornada = (m: number) => delDia(m) < RECOGE || delDia(m) >= SALE_DE_CASA;
/** Los segundos de verdad que han pasado desde que salió el sol. */
export const desdeElAlba = (m: number) => (delDia(m) * 60) / PRISA;

/**
 * Los dieciséis momentos en que se partía el día en Qin, según el almanaque de la tumba de Fangmatan (hacia estos mismos años).
 * Las doce horas con nombre de animal son posteriores.
 */
export const MOMENTOS = [
  { chino: '日出', nombre: 'Sale el sol', desde: 0 },
  { chino: '夙食', nombre: 'Comida temprana', desde: 4.5 },
  { chino: '莫食', nombre: 'Comida tardía', desde: 10 },
  { chino: '日中', nombre: 'Mediodía', desde: 16 },
  { chino: '日過中', nombre: 'Pasado el mediodía', desde: 21 },
  { chino: '日昃', nombre: 'El sol se inclina', desde: 25 },
  { chino: '日下昃', nombre: 'El sol baja', desde: 29 },
  { chino: '日未入', nombre: 'Antes del ocaso', desde: 33 },
  { chino: '日入', nombre: 'Se pone el sol', desde: 37.5 },
  { chino: '昏', nombre: 'Anochece', desde: 41 },
  { chino: '夜莫', nombre: 'Noche cerrada', desde: 43.5 },
  { chino: '夜未中', nombre: 'Antes de medianoche', desde: 46 },
  { chino: '夜中', nombre: 'Medianoche', desde: 49 },
  { chino: '夜過中', nombre: 'Pasada la medianoche', desde: 52 },
  { chino: '雞鳴', nombre: 'Canta el gallo', desde: 54.5 },
  { chino: '平旦', nombre: 'Clarea el día', desde: 57 },
] as const;

/** El minuto, dentro del día. */
export const delDia = (m: number) => ((m % DIA) + DIA) % DIA;
export const cualEs = (m: number) => MOMENTOS.findLastIndex((x) => x.desde <= delDia(m));

type Paso = readonly [minuto: number, rumbo: number, altura: number];
/** Por dónde va el sol: grados desde el norte hacia el este y grados sobre el horizonte. Es un sol de otoño avanzado, algo más bajo que el de verdad. */
const SOL: Paso[] = [[-14, 80, -26], [-6, 101, -11], [0, 112, 0], [5, 121.5, 11.6], [18.5, 178, 31], [28.5, 208.6, 17.7], [36, 240, 8], [40, 251, 0], [46, 264, -13], [54, 290, -30]];
const LUNA: Paso[] = [[40, 108, 12], [44, 120, 24], [51, 150, 38], [58, 186, 41], [60, 196, 40]];

/** Curva suave que pasa por todos los puntos. */
function seguir(pasos: Paso[], m: number, cual: 1 | 2) {
  let i = Math.max(0, pasos.findLastIndex((p) => p[0] <= m));
  i = Math.min(i, pasos.length - 2);
  const pendiente = (k: number) => {
    const [a, b] = [pasos[Math.max(0, k - 1)], pasos[Math.min(pasos.length - 1, k + 1)]];
    return (b[cual] - a[cual]) / (b[0] - a[0]);
  };
  const [a, b] = [pasos[i], pasos[i + 1]];
  const largo = b[0] - a[0];
  const t = Math.min(1, Math.max(0, (m - a[0]) / largo));
  const [t2, t3] = [t * t, t * t * t];
  return (2 * t3 - 3 * t2 + 1) * a[cual] + (t3 - 2 * t2 + t) * largo * pendiente(i) + (3 * t2 - 2 * t3) * b[cual] + (t3 - t2) * largo * pendiente(i + 1);
}

function lugar(pasos: Paso[], m: number) {
  const [rumbo, altura] = [seguir(pasos, m, 1), seguir(pasos, m, 2)];
  const [r, h] = [(rumbo * Math.PI) / 180, (altura * Math.PI) / 180];
  // En el juego, +x es el este y +z, el sur.
  return { altura, hacia: [Math.sin(r) * Math.cos(h), Math.sin(h), -Math.cos(r) * Math.cos(h)] as [number, number, number] };
}

/** Dónde está el sol. De madrugada ya va camino de salir. */
export const solEn = (m: number) => lugar(SOL, delDia(m) > 50 ? delDia(m) - DIA : delDia(m));
export const lunaEn = (m: number) => lugar(LUNA, delDia(m));
/** No hay sol, ni su claridad. */
export const deNoche = (m: number) => delDia(m) >= 41 && delDia(m) < 57;
/** Mientras tanto, la luz que hace sombra es la de la luna. */
export const conLuna = (m: number) => delDia(m) > 41.5 && delDia(m) < 58;
