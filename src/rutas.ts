import { FOSO, terreno } from './terreno.ts';
import { alturaSuelo, desplazar, ESCALON, type Bloque } from './colisiones.ts';

export interface Punto {
  x: number;
  y: number;
  z: number;
}

const CELDA = 0.3;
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

/** Del centro del foso a donde se empieza a cruzar. */
const ORILLA = 3.6;

/** Busca por dónde ir andando de un sitio a otro sin salir del palacio. */
export class Rutas {
  private readonly casillas = new Map<number, Bloque[]>();

  constructor(bloques: readonly Bloque[]) {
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
  private derecho(a: Punto, b: Punto, minimo: number) {
    const largo = Math.hypot(b.x - a.x, b.z - a.z);
    const pasos = Math.max(1, Math.ceil(largo / 0.2));
    let p: Punto | undefined = a;
    for (let k = 1; k <= pasos; k++) {
      p = this.paso(p, a.x + ((b.x - a.x) * k) / pasos, a.z + ((b.z - a.z) * k) / pasos, RADIO + 0.12, minimo);
      if (!p) return false;
    }
    return Math.abs(p.y - b.y) < ESCALON;
  }

  /** El camino, en tramos rectos, o nada si no se puede llegar. Va cediendo el paso al juego. `minimo`: lo más bajo que pisa. */
  async buscar(desde: Punto, hasta: Punto, ceder: () => Promise<void>, minimo = SUELO_MINIMO): Promise<Punto[] | undefined> {
    const cruza = (desde.z - FOSO.z) * (hasta.z - FOSO.z) < 0;
    if (!cruza || [desde, hasta].some((p) => Math.abs(p.z - FOSO.z) < ORILLA && Math.abs(p.x) < FOSO.paso)) return this.tramo(desde, hasta, ceder, minimo);
    // Al foso solo lo cruza el camino. Yendo derechos a él se ahorra tantear toda la orilla.
    const s = Math.sign(hasta.z - desde.z);
    const x = Math.min(1.3, Math.max(-1.3, (desde.x + hasta.x) / 2));
    const [a, b] = [-s, s].map((k) => ({ x, y: terreno(x, FOSO.z + k * ORILLA), z: FOSO.z + k * ORILLA })) as [Punto, Punto];
    const antes = await this.tramo(desde, a, ceder, minimo);
    const luego = antes && (await this.tramo(b, hasta, ceder, minimo));
    return luego && [...antes, ...luego];
  }

  private async tramo(desde: Punto, hasta: Punto, ceder: () => Promise<void>, minimo: number): Promise<Punto[] | undefined> {
    // En el campo no hay nada que rodear: más derecho, y mucho menos que tantear.
    const recto = Math.min(desde.z, hasta.z) > FOSO.z ? 1.5 : 1;
    const nodos = new Map<string, Nodo>();
    const pendientes = new Monton();
    const lejos = (p: Punto) => Math.hypot(p.x - hasta.x, p.z - hasta.z);
    const inicio: Nodo = { ...desde, i: 0, j: 0, coste: 0, falta: lejos(desde) };
    nodos.set('0,0,' + Math.round(desde.y / 2), inicio);
    pendientes.meter(inicio);
    let final: Nodo | undefined;
    let desdeCuando = performance.now();
    for (let vueltas = 1; !pendientes.vacio && vueltas < TOPE; vueltas++) {
      const n = pendientes.sacar();
      if (n.visto) continue;
      n.visto = true;
      if (lejos(n) < CELDA && Math.abs(n.y - hasta.y) < 0.6) {
        final = n;
        break;
      }
      for (let di = -1; di <= 1; di++) {
        for (let dj = -1; dj <= 1; dj++) {
          if (!di && !dj) continue;
          const [i, j] = [n.i + di, n.j + dj];
          const [x, z] = [desde.x + i * CELDA, desde.z + j * CELDA];
          const p = this.paso(n, x, z, RADIO, minimo);
          if (!p) continue;
          const clave = `${i},${j},${Math.round(p.y / 2)}`;
          const antes = nodos.get(clave);
          if (antes?.visto) continue;
          const coste = n.coste + Math.hypot(di, dj) * CELDA * (this.paso(p, x, z, ANCHO, minimo) ? 1 : PEGADO);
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
        if (this.derecho(puntos[k]!, puntos[m]!, minimo)) {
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
