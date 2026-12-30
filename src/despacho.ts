import type { Mueble } from './cuarto.ts';
import { GROSOR, X, Z, type Pieza, type Planta, type Rango } from './trazado.ts';

// El despacho de Shen: arriba, en la esquina del sudoeste del ala de poniente. Dibujo aprobado: referencias/despacho-shen-claro.png.
//
// Medidas como las del cuarto de Yun (src/cuarto.ts): `a` hacia el este desde el eje de su puerta y `b` hacia el norte desde la cara de dentro
// de la pared del sur. blender/despacho.py lo construye con ellas.
//
// De dónde sale cada cosa: pinceles en fundas de bambú y cuchillo de raspar, de la tumba 11 de Shuihudi (un funcionario de Qin); la mesa baja
// de laca, de tumbas de Chu; las bolitas de arcilla con sello, de cómo se precintaban los documentos. Inventado: el reparto, los estantes,
// que este fuera su cuarto y la tablilla de su hija.

/** Suelo, techo y hueco, en medidas del palacio: caras de fuera de los muros del oeste y del sur. */
const [U0, U1, V0, V1] = [3.7, 10.6, 10.6, 17.6];
/** Lo que ocupa en la planta del palacio: ahí se abre el macizo, solo en la mitad del oeste. */
export const HUECO_DESPACHO: [Rango, Rango] = [[U0, U1], [V0, V1]];
const PARED = GROSOR / 2;
const EJE_PUERTA = 8;
const SUELO = 4.9;
const TECHO = 8.2;

const enU = (a: number) => EJE_PUERTA + a;
const enV = (b: number) => V0 + PARED + b;
const caja = ([a0, a1]: Rango, [b0, b1]: Rango): Planta => ({ x0: X(enU(a0)), x1: X(enU(a1)), z0: Z(enV(b1)), z1: Z(enV(b0)) });

function amueblar(): Mueble[] {
  return [
    // La mesa va cruzada: él se arrodilla al sur, de cara a los estantes, con la luz a su izquierda.
    mueble('mesa', [-1.9, 1.0], [2.2, 3.1], 0.42),
    mueble('estera-suya', [-2.1, 1.2], [0.65, 2.55]),
    mueble('apoyo', [-1.75, -1.45], [1.05, 1.8], 0.35),
    mueble('estera-visita', [-1.8, 0.8], [3.65, 5.5]),
    // Contra la pared del norte, de lado a lado, y uno más en la del este.
    mueble('estante-1', [-3.5, -2.3], [6.2, 6.68], 1.45),
    mueble('estante-2', [-2.2, -1.0], [6.2, 6.68], 1.45),
    mueble('estante-3', [-0.9, 0.3], [6.2, 6.68], 1.45),
    mueble('estante-4', [0.4, 1.6], [6.2, 6.68], 1.45),
    mueble('estante-5', [2.05, 2.55], [1.3, 2.7], 1.45),
    mueble('cesta-1', [1.7, 2.5], [6.0, 6.65], 0.95),
    mueble('cesta-2', [1.85, 2.5], [5.25, 5.95], 0.6),
    mueble('cesta-3', [1.9, 2.45], [4.6, 5.15], 0.45),
    mueble('medida', [0.95, 1.85], [4.45, 5.1], 0.6),
    mueble('vasijas', [1.95, 2.5], [2.95, 4.3], 0.8),
    mueble('arcon', [-3.5, -3.0], [1.45, 3.05], 0.5),
    mueble('tinaja', [-3.5, -2.9], [5.55, 6.15], 0.75),
    mueble('brasero', [1.3, 1.9], [3.25, 3.85], 0.4),
    mueble('candil', [1.3, 1.7], [3.95, 4.35], 1.25),
    mueble('candil-2', [-3.25, -2.85], [3.75, 4.15], 1.25),
  ];
}

/** La puerta, en la pared del sur, y la celosía, en la del oeste (`centro`, a lo largo de su pared: `a` en la una y `b` en la otra). */
const VANOS = [
  { que: 'puerta', pared: 'sur', centro: 0, medio: 0.85, y0: 0, y1: 2.5 },
  { que: 'ventana', pared: 'oeste', centro: 2.25, medio: 0.9, y0: 0.6, y1: 2.5 },
] as const;

const mueble = (que: string, a: Rango, b: Rango, alto?: number): Mueble => ({ que, ...caja(a, b), ...(alto && { alto }) });

export function trazarDespacho() {
  const planta = caja([U0 + PARED - EJE_PUERTA, U1 - EJE_PUERTA], [0, V1 - V0 - PARED]);
  const muebles = amueblar();
  const pared = (a: Rango, b: Rango, y: Rango): Pieza => ({ forma: 'oculta', ...caja(a, b), y0: y[0], y1: y[1] });
  const [sur] = VANOS;
  const [oeste, este] = [U0 - EJE_PUERTA, U1 - EJE_PUERTA];
  // Las hojas de la puerta, abiertas hacia dentro.
  const hojas = [-1, 1].map((s): Pieza => ({ forma: 'oculta', ...caja(s < 0 ? [-0.92, -0.83] : [0.83, 0.92], [0, 0.78]), y0: SUELO, y1: SUELO + 2.4, dejaVer: true }));
  const piezas: Pieza[] = [
    pared([oeste, oeste + PARED], [-PARED, V1 - V0 - PARED], [SUELO, TECHO]),
    pared([oeste + PARED, -sur.medio], [-PARED, 0], [SUELO, TECHO]),
    pared([sur.medio, este], [-PARED, 0], [SUELO, TECHO]),
    pared([-sur.medio, sur.medio], [-PARED, 0], [SUELO + sur.y1, TECHO]),
    ...hojas,
    // Lo bajo se podría pisar como un escalón: siempre estorba hasta la cintura.
    ...muebles.filter((m) => m.alto).map(({ que, alto, ...m }): Pieza => ({ forma: 'oculta', ...m, y0: SUELO, y1: SUELO + Math.max(0.75, alto!), dejaVer: true })),
  ];
  return {
    ...planta,
    y0: SUELO,
    y1: TECHO,
    puerta: { x: X(EJE_PUERTA), z: planta.z1 },
    vanos: VANOS,
    muebles,
    piezas,
    llamas: [{ x: X(enU(1.5)), z: Z(enV(4.15)), y: SUELO + 1.2 }, { x: X(enU(-3.05)), z: Z(enV(3.95)), y: SUELO + 1.2 }],
  };
}
