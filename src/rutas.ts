import { alturaSuelo, desplazar, ESCALON, type Bloque } from './colisiones.ts';
import { PATIO } from './terreno.ts';

export interface Punto {
  x: number;
  y: number;
  z: number;
}

/** Lado de la cuadrícula en que se tantea, y el de los trayectos largos. */
const CELDA = 0.3;
const CELDA_LARGA = 0.6;
const RADIO = 0.32;
/** Con menos sitio que este se puede pasar, pero prefiere ir por el medio. */
const ANCHO = 0.6;
const PEGADO = 1.8;
/** Por debajo de la terraza se sale del palacio: por ahí solo pasa quien puede irse. */
export const SUELO_MINIMO = 4.7;
/** Lado de las casillas en que se reparten los bloques, para no mirarlos todos en cada paso. */
const CASILLA = 2;
/** La búsqueda se reparte entre fotogramas: cada tantos sitios se mira si ya ha gastado su rato, en milisegundos. */
const TANDA = 20;
const RATO = 2.5;
const TOPE = 60_000;
const SUBIDA = 5;

interface Nodo extends Punto {
  i: number;
  j: number;
  coste: number;
  falta: number;
  de?: Nodo;
  visto?: boolean;
}

/** Montón ordenado por lo que falta: el siguiente que mirar, siempre arriba. */
class Monton {
  private readonly lista: Nodo[] = [];
  get vacio() {
    return !this.lista.length;
  }
  meter(n: Nodo) {
    const l = this.lista;
    let k = l.push(n) - 1;
    while (k) {
      const padre = (k - 1) >> 1;
      if (l[padre]!.falta <= n.falta) break;
      l[k] = l[padre]!;
      k = padre;
    }
    l[k] = n;
  }
  sacar() {
    const l = this.lista;
    const primero = l[0]!;
    const n = l.pop()!;
    if (!l.length) return primero;
    let k = 0;
    while (true) {
      let hijo = 2 * k + 1;
      if (hijo >= l.length) break;
      if (hijo + 1 < l.length && l[hijo + 1]!.falta < l[hijo]!.falta) hijo++;
      if (l[hijo]!.falta >= n.falta) break;
      l[k] = l[hijo]!;
      k = hijo;
    }
    l[k] = n;
    return primero;
  }
}

export interface Escalera {
  pie: Punto;
  cima: Punto;
  /** Sin recodos. */
  recta?: boolean;
}
export type Veda = (p: Punto) => boolean;

/** Busca por dónde ir andando de un sitio a otro sin salir del palacio. */
export class Rutas {
  private readonly escaleras: readonly Escalera[];
  private readonly casillas = new Map<number, Bloque[]>();

  /** `escaleras`: las de las terrazas, para no tener que encontrarlas a tientas en los trayectos largos. */
  constructor(bloques: readonly Bloque[], escaleras: readonly Escalera[] = []) {
    this.escaleras = escaleras;
    for (const b of bloques) {
      for (let i = Math.floor((b.x0 - 1) / CASILLA); i <= Math.floor((b.x1 + 1) / CASILLA); i++) {
        for (let j = Math.floor((b.z0 - 1) / CASILLA); j <= Math.floor((b.z1 + 1) / CASILLA); j++) {
          const clave = i * 4096 + j;
          const lista = this.casillas.get(clave);
          if (lista) lista.push(b);
          else this.casillas.set(clave, [b]);
        }
      }
    }
  }

  /** Los bloques que pueden estorbar a menos de un metro. */
  cerca(p: Punto): readonly Bloque[] {
    return this.casillas.get(Math.floor(p.x / CASILLA) * 4096 + Math.floor(p.z / CASILLA)) ?? [];
  }

  /** Da un paso en línea recta; dice dónde queda, o nada si algo lo frena o hay un desnivel. */
  private paso(desde: Punto, x: number, z: number, radio: number, minimo: number): Punto | undefined {
    const p = { x: desde.x, y: desde.y, z: desde.z };
    const cerca = this.cerca(p);
    desplazar(cerca, p, x - p.x, z - p.z, radio);
    if (Math.hypot(p.x - x, p.z - z) > 0.02) return;
    const y = alturaSuelo(this.cerca(p), p);
    if (y < minimo || p.y - y > ESCALON) return;
    return { x, y, z };
  }

  /** ¿Se puede ir derecho y con holgura? */
  private derecho(a: Punto, b: Punto, minimo: number, veda?: Veda) {
    const largo = Math.hypot(b.x - a.x, b.z - a.z);
    const pasos = Math.max(1, Math.ceil(largo / 0.2));
    let p: Punto | undefined = a;
    for (let k = 1; k <= pasos; k++) {
      p = this.paso(p, a.x + ((b.x - a.x) * k) / pasos, a.z + ((b.z - a.z) * k) / pasos, RADIO + 0.12, minimo);
      if (!p || veda?.(p)) return false;
    }
    return Math.abs(p.y - b.y) < ESCALON;
  }

  /** Las escaleras por las que se baja de ahí hasta el suelo, de arriba abajo, eligiendo las que caen hacia `hacia`. */
  private bajada(de: Punto, hacia: Punto) {
    const lista: Escalera[] = [];
    let p = de;
    while (p.y > 1) {
      const plano = (a: Punto, b: Punto) => Math.hypot(a.x - b.x, a.z - b.z);
      const valen = this.escaleras.filter(({ pie, cima }) => cima.y > 1 && cima.y < p.y + 0.6 && pie.y < p.y - 1 && plano(cima, p) < 90);
      if (!valen.length) break;
      // Primero, las que están a su altura; de esas, la que menos rodeo dé.
      const rodeo = ({ pie, cima }: Escalera) => 100 * Math.round(Math.abs(cima.y - p.y)) + plano(p, cima) + plano(pie, hacia);
      const una = valen.reduce((a, b) => (rodeo(b) < rodeo(a) ? b : a));
      lista.push(una);
      p = una.pie;
    }
    return lista;
  }

  /** El camino, en tramos rectos, o nada si no se puede llegar. Va cediendo el paso al juego. `minimo`: lo más bajo que pisa; `veda`: por dónde no pasa. */
  async buscar(desde: Punto, hasta: Punto, ceder: () => Promise<void>, minimo = SUELO_MINIMO, veda?: Veda): Promise<Punto[] | undefined> {
    if (this.escaleras.length && minimo < 0 && Math.hypot(hasta.x - desde.x, hasta.z - desde.z) > 60) {
      const [baja, sube] = [this.bajada(desde, hasta), this.bajada(hasta, desde)];
      const igual = baja.length && sube.length && baja.at(-1)!.cima.y === sube.at(-1)!.cima.y && Math.hypot(baja.at(-1)!.cima.x - sube.at(-1)!.cima.x, baja.at(-1)!.cima.z - sube.at(-1)!.cima.z) < 60;
      if (baja.length + sube.length && !igual) {
        const paradas = [desde, ...baja.flatMap((e) => [e.cima, e.pie]), ...sube.reverse().flatMap((e) => [e.pie, e.cima]), hasta];
        const camino: Punto[] = [];
        for (let k = 1; k < paradas.length; k++) {
          const [a, b] = [paradas[k - 1]!, paradas[k]!];
          // Una escalera se sube derecha: a tientas, según dónde caiga la cuadrícula, los peldaños altos no salen.
          if (this.escaleras.some((e) => e.recta && ((e.pie === a && e.cima === b) || (e.pie === b && e.cima === a)))) {
            camino.push(b);
            continue;
          }
          const parte = await this.tantear(a, b, ceder, minimo, veda);
          if (!parte) return this.tantear(desde, hasta, ceder, minimo, veda);
          camino.push(...parte.slice(k > 1 ? 1 : 0));
        }
        return camino;
      }
    }
    return this.tantear(desde, hasta, ceder, minimo, veda);
  }

  private async tantear(desde: Punto, hasta: Punto, ceder: () => Promise<void>, minimo: number, veda?: Veda): Promise<Punto[] | undefined> {
    // Del suelo al piso alto se busca desde arriba: desde abajo se perdía dando vueltas alrededor de la terraza.
    if (hasta.y - desde.y > SUBIDA) return (await this.tantear(hasta, desde, ceder, minimo, veda))?.reverse();
    // Si ya está dentro, o va dentro, que salga o llegue como pueda.
    if (veda?.(desde) || veda?.(hasta)) veda = undefined;
    // Fuera del patio no hay casi nada que rodear: más derecho, y mucho menos que tantear.
    const fuera = ({ x, z }: Punto) => z > PATIO.z1 || z < PATIO.z0 || Math.abs(x) > PATIO.x;
    const lejano = Math.hypot(hasta.x - desde.x, hasta.z - desde.z) > 60 && (fuera(desde) || fuera(hasta));
    // Con la cuadrícula ancha no se suben escaleras: cada paso serían dos peldaños.
    const celda = lejano && Math.max(desde.y, hasta.y) < 1 ? CELDA_LARGA : CELDA;
    const recto = lejano ? 2 : fuera(desde) && fuera(hasta) ? 1.5 : 1;
    const nodos = new Map<string, Nodo>();
    const pendientes = new Monton();
    const lejos = (p: Punto) => Math.hypot(p.x - hasta.x, p.z - hasta.z);
    const inicio: Nodo = { x: desde.x, y: desde.y, z: desde.z, i: 0, j: 0, coste: 0, falta: lejos(desde) };
    nodos.set('0,0,' + Math.round(desde.y / 2), inicio);
    pendientes.meter(inicio);
    let final: Nodo | undefined;
    let desdeCuando = performance.now();
    for (let vueltas = 1; !pendientes.vacio && vueltas < TOPE; vueltas++) {
      const n = pendientes.sacar();
      if (n.visto) continue;
      n.visto = true;
      // Algo más que la celda: entre dos sitios de la misma baranda, la fila de en medio queda a 0,34.
      if (lejos(n) < celda * 1.2 && Math.abs(n.y - hasta.y) < 0.6) {
        final = n;
        break;
      }
      for (let di = -1; di <= 1; di++) {
        for (let dj = -1; dj <= 1; dj++) {
          if (!di && !dj) continue;
          const [i, j] = [n.i + di, n.j + dj];
          const [x, z] = [desde.x + i * celda, desde.z + j * celda];
          if (veda?.({ x, y: n.y, z })) continue;
          const p = this.paso(n, x, z, RADIO, minimo);
          if (!p) continue;
          const clave = `${i},${j},${Math.round(p.y / 2)}`;
          const antes = nodos.get(clave);
          if (antes?.visto) continue;
          const coste = n.coste + Math.hypot(di, dj) * celda * (this.paso(p, x, z, ANCHO, minimo) ? 1 : PEGADO);
          if (antes && antes.coste <= coste) continue;
          const nuevo: Nodo = { ...p, i, j, coste, falta: coste + recto * lejos(p), de: n };
          nodos.set(clave, nuevo);
          pendientes.meter(nuevo);
        }
      }
      if (vueltas % TANDA === 0 && performance.now() - desdeCuando > RATO) {
        await ceder();
        desdeCuando = performance.now();
      }
    }
    if (!final) return;
    const puntos: Punto[] = [{ ...hasta }];
    for (let n: Nodo | undefined = final; n; n = n.de) puntos.push({ x: n.x, y: n.y, z: n.z });
    puntos.reverse();
    // Se quitan las esquinas de la cuadrícula: de cada punto, al más lejano al que se llegue derecho.
    const camino = [puntos[0]!];
    for (let k = 0; k < puntos.length - 1; ) {
      let sigue = k + 1;
      for (let m = Math.min(puntos.length - 1, k + 40); m > k + 1; m -= 2) {
        if (this.derecho(puntos[k]!, puntos[m]!, minimo, veda)) {
          sigue = m;
          break;
        }
      }
      camino.push(puntos[sigue]!);
      k = sigue;
      if (camino.length % 4 === 0) await ceder();
    }
    return camino;
  }
}
