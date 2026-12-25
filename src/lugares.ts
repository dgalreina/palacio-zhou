import { CENTRO_SALON, SALON, SALON_ALTO } from './plano.ts';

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
}

/** Hacia el sol, que cae del suroeste (SOL, en src/escena.ts). */
const AL_SOL = Math.atan2(-18, 33);
const [SUR, NORTE, OESTE, ESTE] = [0, Math.PI, -Math.PI / 2, Math.PI / 2];
const { x: CX, z: CZ } = CENTRO_SALON;
const abajo = SALON.y0;
const arriba = SALON_ALTO.y0;
/** Del borde de la terraza (medidas del plano) a las del juego. */
const U = (u: number) => u - 62.8;
const V = (v: number) => -17 - v;

const lugar = (id: string, nombre: string, que: string, x: number, y: number, z: number, giro: number): Lugar => ({ id, nombre, que, x, y, z, giro });

export const LUGARES: Lugar[] = [
  lugar('balcon', 'el balcón del piso alto', 'da el sol en la cara y se ve hasta el río Wei y los montes', CX - 3.1, arriba, V(9.75), AL_SOL),
  lugar('balcon-este', 'el otro lado del balcón', 'da el sol y se ven el puente y el camino hundido', CX + 3.1, arriba, V(9.75), AL_SOL),
  lugar('terraza-sur', 'la baranda de la terraza, al sur', 'sol, el patio debajo y los sauces del foso', U(26), abajo, V(0.8), AL_SOL),
  lugar('esquina', 'la esquina suroeste de la terraza', 'el rincón con más sol de la tarde, y nadie pasa por allí', U(0.9), abajo, V(0.9), AL_SOL),
  lugar('puente', 'el puente entre las dos mitades', 'corre el viento y se ve pasar el camino por debajo', U(60), abajo, V(14.45), SUR),
  lugar('terraza-norte', 'la baranda del norte', 'sombra y silencio; hacia allí queda Yan, muy lejos', U(24), abajo, V(32.3), NORTE),
  lugar('sala-norte', 'la sala abierta detrás del salón', 'columnas, aire y sombra: buena para pasear', U(22.4), abajo, V(29.4), NORTE),
  lugar('lampara-oeste', 'la lámpara del lado oeste del salón', 'una llama que mirar, junto al mural de los carros', SALON.x0 + 1.15, abajo, V(18.5), OESTE),
  lugar('lampara-estrado', 'la lámpara junto al estrado', 'una llama que mirar, cerca del asiento vacío del rey', CX + 1.95, abajo, SALON.z0 + 3.2, NORTE),
  lugar('mural', 'el mural del este del salón', 'caballos y carros pintados', SALON.x1 - 0.6, abajo, V(17), ESTE),
  lugar('salon', 'el centro del salón', 'el sitio donde se recibe a la gente', CX + 2.3, abajo, CZ + 0.6, -0.3),
  lugar('campanas', 'las campanas de bronce del piso alto', 'están mudas casi siempre', CX, arriba, SALON.z0 + 1.75, NORTE),
  lugar('citara', 'la cítara del piso alto', 'le recuerda la música de Yan', U(29.6), arriba, V(17.0), NORTE),
  lugar('lampara-alta', 'la lámpara del piso alto', 'una llama que mirar, a solas', CX - 1.95, arriba, SALON.z0 + 3.2, NORTE),
];
