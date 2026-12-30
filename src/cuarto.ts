import { GROSOR, X, Z, type Pieza, type Planta, type Rango } from './trazado.ts';

// El cuarto de Yun: abajo, en la mitad del oeste, a ras de los porches del sur. Está abierto solo ahí: en la otra mitad, ese sitio sigue macizo.
//
// Medidas del cuarto: `a` hacia el este desde el eje de su puerta y `b` hacia el norte desde la cara de dentro de la pared del sur.
// De aquí salen las colisiones; blender/cuarto.py lo construye con estas mismas medidas.
//
// De dónde sale cada cosa: el suelo de esteras, de los Ritos de Zhou, que miden los cuartos por esteras; la cama baja con baranda y el dosel
// de varas con uniones de bronce, de tumbas de Chu y de la del marqués Yi de Zeng; la caja de afeites con apoyo para el espejo, de Jiuliandun;
// las sedas, de Mashan. Inventado: cómo se reparte todo y que el cuarto fuera de ella.

/** Suelo, techo y hueco, en medidas del palacio. */
const [U0, U1, V0, V1] = [18.8, 25.55, 2.5, 8.6];
const PARED = GROSOR / 2;
export const EJE_PUERTA = 22.2;
export const HUECO: [Rango, Rango] = [[U0, U1], [V0, V1]];
const SUELO = 0.94;
const TECHO = 4.35;

/** De las medidas del cuarto a las del palacio. */
const enU = (a: number) => EJE_PUERTA + a;
const enV = (b: number) => V0 + PARED + b;
const caja = ([a0, a1]: Rango, [b0, b1]: Rango): Planta => ({ x0: X(enU(a0)), x1: X(enU(a1)), z0: Z(enV(b1)), z1: Z(enV(b0)) });

export interface Mueble extends Planta {
  que: string;
  /** Hasta dónde llega. Sin esto, se pisa. */
  alto?: number;
}

/** Puerta y ventanas, a lo largo de la pared del sur: centro, medio ancho, y de dónde a dónde desde el suelo. */
export const VANOS = [
  { que: 'ventana', centro: -2.32, medio: 0.88, y0: 0.62, y1: 2.5 },
  { que: 'puerta', centro: 0, medio: 0.85, y0: 0, y1: 2.5 },
  { que: 'ventana', centro: 2.3, medio: 0.86, y0: 0.62, y1: 2.5 },
] as const;

const mueble = (que: string, a: Rango, b: Rango, alto?: number): Mueble => ({ que, ...caja(a, b), ...(alto && { alto }) });

function amueblar(): Mueble[] {
  return [
    mueble('cama', [-0.55, 1.75], [4.05, 5.6], 0.62),
    mueble('biombo', [2.0, 3.2], [4.75, 5.5], 1.3),
    mueble('percha', [2.72, 3.2], [2.55, 4.05], 1.7),
    mueble('tocador', [-2.95, -1.7], [0.7, 1.22], 0.45),
    mueble('cojin', [-2.62, -2.02], [1.5, 2.05]),
    mueble('citara', [-2.95, -1.2], [3.2, 3.6], 0.3),
    mueble('cojin-citara', [-2.25, -1.65], [2.4, 2.95]),
    mueble('arcon', [-3.3, -2.72], [4.0, 4.85], 0.75),
    mueble('brasero', [-2.05, -1.45], [4.0, 4.6], 0.4),
    mueble('arbol', [-1.55, -1.0], [4.95, 5.5], 1.7),
    mueble('candil', [2.85, 3.15], [1.95, 2.25], 0.7),
    mueble('incensario', [1.95, 2.35], [3.2, 3.6], 0.6),
    mueble('apoyo', [1.72, 1.98], [0.95, 1.65], 0.35),
    mueble('asiento', [2.12, 2.72], [1.0, 1.6]),
    mueble('estera', [-1.0, 1.6], [0.75, 3.75]),
  ];
}

/** Se hace después de trazar la mitad del oeste, que es la que dice dónde caen `X` y `Z`. */
export function trazarCuarto() {
  const planta = caja([U0 - EJE_PUERTA, U1 - EJE_PUERTA], [0, V1 - V0 - PARED]);
  const muebles = amueblar();
  const pared = (a: Rango, y: Rango): Pieza => ({ forma: 'oculta', ...caja(a, [-PARED, 0]), y0: y[0], y1: y[1] });
  const [, puerta] = VANOS;
  const entero = caja([U0 - EJE_PUERTA, U1 - EJE_PUERTA], [-PARED, V1 - V0 - PARED]);
  const hojas = [-1, 1].map((s): Pieza => ({ forma: 'oculta', ...caja(s < 0 ? [-0.92, -0.83] : [0.83, 0.92], [0, 0.78]), y0: SUELO, y1: SUELO + 2.4, dejaVer: true }));
  const piezas: Pieza[] = [
    { forma: 'oculta', ...entero, y0: 0, y1: SUELO },
    { forma: 'techo', ...entero, y0: TECHO, y1: 4.9 },
    pared([U0 - EJE_PUERTA, -puerta.medio], [SUELO, TECHO]),
    pared([puerta.medio, U1 - EJE_PUERTA], [SUELO, TECHO]),
    pared([-puerta.medio, puerta.medio], [SUELO + puerta.y1, TECHO]),
    ...hojas,
    // Lo bajo se podría pisar como un escalón: siempre estorba hasta la cintura.
    ...muebles.filter((m) => m.alto).map(({ que, alto, ...m }): Pieza => ({ forma: 'oculta', ...m, y0: SUELO, y1: SUELO + Math.max(0.75, alto!), dejaVer: true })),
  ];
  const en = (que: string) => {
    const m = muebles.find((q) => q.que === que)!;
    return { x: (m.x0 + m.x1) / 2, z: (m.z0 + m.z1) / 2 };
  };
  return {
    ...planta,
    y0: SUELO,
    y1: TECHO,
    puerta: { x: X(EJE_PUERTA), z: planta.z1 },
    vanos: VANOS,
    muebles,
    cama: en('cama'),
    /** Dónde se sienta: en el cojín del tocador, mirando al espejo, y en el de la cítara. Un poco atrás, que las rodillas van por delante. */
    asientos: [
      { x: en('cojin').x, z: en('cojin').z - 0.06, rumbo: 0 },
      { x: en('cojin-citara').x, z: en('cojin-citara').z + 0.06, rumbo: Math.PI, toca: true },
    ],
    /** De pie ante su cama, de espaldas a ella, para sentarse en el borde: el almohadón queda a la altura de su cabeza (blender/acostada.py). */
    alPie: { x: muebles[0]!.x0 + 1.11, z: muebles[0]!.z1 + 0.31, rumbo: 0, cama: true },
    /** De dónde sale la luz de noche. */
    llamas: [{ ...en('arbol'), y: SUELO + 1.45 }, { ...en('candil'), y: SUELO + 0.62 }],
    piezas,
  };
}
