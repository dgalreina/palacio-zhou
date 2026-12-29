import * as THREE from 'three/webgpu';
import { attribute, float, mix, mrt, positionLocal, time, vec2, vec3, vec4 } from 'three/tsl';
import { dado } from './azar';
import { trocear } from './trocear';
import { alta } from './calidad';
import { U } from './hora';
import { LLANO, MURALLA, RIO, terreno } from './terreno.ts';

// Lo que se ve por encima de la muralla y adonde no se llega: la ciudad en el llano del río, el palacio 6, los almacenes y los
// árboles. Muy pocos triángulos, sin dibujos y con un solo material: el color va en cada punto.

type Terna = [number, number, number];
type Punto = Terna;

/** El mismo color, más claro o más oscuro. */
const tono = (color: Terna, cuanto: number) => color.map((c) => c * cuanto) as Terna;

const TIERRA: Terna = [0.4, 0.29, 0.18];
const ENLUCIDO: Terna = [0.5, 0.41, 0.3];
const TEJADO: Terna = [0.14, 0.104, 0.074];
const PAJA: Terna = [0.27, 0.19, 0.095];
const MADERA: Terna = [0.11, 0.045, 0.03];
const MIJO: Terna = [0.44, 0.29, 0.085];
const COPAS: Terna[] = [[0.1, 0.135, 0.04], [0.135, 0.15, 0.045], [0.075, 0.115, 0.045], [0.19, 0.16, 0.05]];

/** Junta caras de color. */
class Monton {
  readonly puntos: number[] = [];
  readonly colores: number[] = [];
  /** Para dónde mira cada punto de lo redondo, por su número; lo demás, según su cara. */
  private readonly redondos: [number, Terna][] = [];

  /** Un triángulo de algo redondo: sin aristas, y con su color en cada punto. */
  redondo(puntos: Punto[], normales: Terna[], colores: Terna[]) {
    puntos.forEach((p, i) => {
      this.redondos.push([this.puntos.length / 3, normales[i]]);
      this.puntos.push(...p);
      this.colores.push(...colores[i]);
    });
  }

  cara(puntos: Punto[], color: Terna, tono = 1) {
    for (let i = 1; i < puntos.length - 1; i++) {
      for (const p of [puntos[0], puntos[i], puntos[i + 1]]) {
        this.puntos.push(...p);
        this.colores.push(...color.map((c) => c * tono));
      }
    }
  }

  /** Las cuatro paredes de una caja, y su tapa si lleva color. */
  caja(x0: number, x1: number, y0: number, y1: number, z0: number, z1: number, color: Terna, tapa?: Terna) {
    this.cara([[x0, y0, z1], [x1, y0, z1], [x1, y1, z1], [x0, y1, z1]], color);
    this.cara([[x1, y0, z0], [x0, y0, z0], [x0, y1, z0], [x1, y1, z0]], color);
    this.cara([[x1, y0, z1], [x1, y0, z0], [x1, y1, z0], [x1, y1, z1]], color);
    this.cara([[x0, y0, z0], [x0, y0, z1], [x0, y1, z1], [x0, y1, z0]], color);
    if (tapa) this.cara([[x0, y1, z1], [x1, y1, z1], [x1, y1, z0], [x0, y1, z0]], tapa);
  }

  /** Tejado a cuatro aguas, o a dos si `quita` es 0, con la cumbrera a lo largo de x. */
  tejado(x0: number, x1: number, z0: number, z1: number, y: number, sube: number, quita: number, color: Terna) {
    const c = (z0 + z1) / 2;
    const [a, b]: Punto[] = [[x0 + quita, y + sube, c], [x1 - quita, y + sube, c]];
    this.cara([[x0, y, z1], [x1, y, z1], b, a], color);
    this.cara([[x1, y, z0], [x0, y, z0], a, b], color, 0.92);
    this.cara([[x1, y, z1], [x1, y, z0], b], color, 0.96);
    this.cara([[x0, y, z0], [x0, y, z1], a], color, 0.96);
    this.cara([[x0, y, z0], [x1, y, z0], [x1, y, z1], [x0, y, z1]], MADERA, 0.5);
  }

  forma() {
    const forma = new THREE.BufferGeometry();
    forma.setAttribute('position', new THREE.Float32BufferAttribute(this.puntos, 3));
    forma.setAttribute('color', new THREE.Float32BufferAttribute(this.colores, 3));
    forma.computeVertexNormals();
    for (const [i, n] of this.redondos) forma.attributes.normal.setXYZ(i, ...n);
    return forma;
  }
}

type Tinte = [number, number, number, number];
/** Qué es cada velo: cada uno cambia con la hora a su manera. */
const [SOMBRA, HUMO, VELA] = [0, 1, 2] as const;
type Clase = 0 | 1 | 2;

/** Lo que es medio transparente: las sombras largas de la tarde, pintadas en el suelo, y el humo. */
class Velos {
  readonly puntos: number[] = [];
  readonly colores: number[] = [];
  readonly mece: number[] = [];
  readonly tira: number[] = [];
  readonly clase: number[] = [];

  /** `tira`, de las sombras: el alto del bulto, cómo baja el suelo hacia el este y hacia el sur, y lo que se aparta hacia el lado de la sombra. */
  cara(puntos: Punto[], tonos: Tinte[], clase: Clase, mece = [0, 0, 0, 0], tira: Tinte[] = []) {
    for (let i = 1; i < puntos.length - 1; i++) {
      for (const k of [0, i, i + 1]) {
        this.puntos.push(...puntos[k]);
        this.colores.push(...tonos[k]);
        this.mece.push(mece[k]);
        this.tira.push(...(tira[k] ?? [0, 0, 0, 0]));
        this.clase.push(clase);
      }
    }
  }

  /** La sombra que echa un bulto de esa altura, que se pierde hacia la punta. */
  sombra(x0: number, x1: number, z0: number, z1: number, alto: number) {
    const y = (x: number, z: number) => terreno(x, z) + 0.22;
    const p = (x: number, z: number): Punto => [x, y(x, z), z];
    const [pie, punta]: Tinte[] = [[0.035, 0.028, 0.03, 0.62], [0.035, 0.028, 0.03, 0.4]];
    // La punta la estira la gráfica, según por dónde vaya el sol.
    const estira = (x: number, z: number, medio = 0): Tinte => [alto, (y(x + 5, z) - y(x - 5, z)) / 10, (y(x, z) - y(x, z - 8)) / 8, medio];
    const quieta = (medio = 0): Tinte => [0, 0, 0, medio];
    this.cara([p(x0, z0), p(x1, z0), p(x1, z0), p(x0, z0)], [pie, pie, punta, punta], SOMBRA, undefined, [quieta(), quieta(), estira(x1, z0), estira(x0, z0)]);
    // El costado al que no le da el sol.
    const [c, m] = [(x0 + x1) / 2, (x1 - x0) / 2];
    this.cara([p(c, z1), p(c, z1), p(c, z0), p(c, z0)], [pie, punta, punta, pie], SOMBRA, undefined, [quieta(m), estira(c, z1, m), estira(c, z0, m), quieta(m)]);
  }

  humo(x: number, y: number, z: number, alto: number) {
    const N = 12;
    const fila = (k: number) => {
      const t = k / N;
      const ancho = 0.35 + 3.4 * t ** 0.8;
      const cx = x + 7 * t * t + Math.sin(t * 7 + x) * 0.8 * t;
      const color: Tinte = [1.05, 0.9, 0.76, 0.5 * (1 - t) ** 1.3 * Math.min(1, t * 6 + 0.35)];
      return { p: [[cx - ancho, y + alto * t, z], [cx, y + alto * t, z], [cx + ancho, y + alto * t, z]] as Punto[], color, borde: [color[0], color[1], color[2], 0] as typeof color, t };
    };
    for (let k = 0; k < N; k++) {
      const [a, b] = [fila(k), fila(k + 1)];
      for (const i of [0, 1]) this.cara([a.p[i], a.p[i + 1], b.p[i + 1], b.p[i]], [i ? a.color : a.borde, i ? a.borde : a.color, i ? b.borde : b.color, i ? b.color : b.borde], HUMO, [a.t, a.t, b.t, b.t]);
    }
  }
}

/** Manzanas de la ciudad: calles rectas entre corrales de tapia con una casa o dos. */
const CALLES = { x: 74, z: 38, ancho: 5 };
const CIUDAD = { x0: -430, x1: 360, z0: 131, z1: 246 };
/** Un barrio de hornos, abajo, junto al río. */
const HORNOS: [number, number][] = [[-118, 233], [-109, 238], [-99, 232], [88, 236], [98, 231], [-262, 236], [236, 238]];

function levantarCiudad(m: Monton, velos: Velos, azar: () => number, arbol: (x: number, z: number, talla: number) => void) {
  const casa = (x: number, z: number, largo: number, fondo: number) => {
    const y = terreno(x, z);
    const alto = 2.5 + azar() * 0.7;
    const color = tono(azar() < 0.4 ? ENLUCIDO : TIERRA, 0.8 + azar() * 0.35);
    const [x0, x1, z0, z1] = [x - largo / 2, x + largo / 2, z - fondo / 2, z + fondo / 2];
    m.caja(x0, x1, y - 0.4, y + alto, z0, z1, color);
    // La puerta y una ventana, al sur, y otra por detrás.
    const hueco = (a: number, b: number, h0: number, h1: number, w: number) => m.cara(w > 0 ? [[a, y + h0, z1 + 0.05], [b, y + h0, z1 + 0.05], [b, y + h1, z1 + 0.05], [a, y + h1, z1 + 0.05]] : [[b, y + h0, z0 - 0.05], [a, y + h0, z0 - 0.05], [a, y + h1, z0 - 0.05], [b, y + h1, z0 - 0.05]], MADERA, 0.5);
    hueco(x - 0.6, x + 0.6, 0, 2, 1);
    hueco(x + largo * 0.2, x + largo * 0.2 + 1.1, 1.1, 1.9, -1);
    hueco(x - largo * 0.3, x - largo * 0.3 + 1.1, 1.1, 1.9, -1);
    // De noche, en unas pocas casas hay un candil encendido.
    const vela = Math.abs(Math.sin(x * 12.9898 + z * 78.233) * 43758.5453) % 1;
    if (vela < 0.5) {
      const a = x - largo * 0.3;
      velos.cara([[a + 1, y + 1.15, z0 - 0.09], [a + 0.1, y + 1.15, z0 - 0.09], [a + 0.1, y + 1.85, z0 - 0.09], [a + 1, y + 1.85, z0 - 0.09]], Array.from({ length: 4 }, (): Tinte => [2.6 * (0.4 + vela * 2), 1.05 * (0.4 + vela * 2), 0.28, 1]), VELA);
    }
    const sube = 1.5 + azar() * 0.6;
    m.tejado(x0 - 0.6, x1 + 0.6, z0 - 0.7, z1 + 0.7, y + alto - 0.1, sube, azar() < 0.25 ? 2 : 0.15, tono(azar() < 0.62 ? TEJADO : PAJA, 0.8 + azar() * 0.5));
    velos.sombra(x0 - 0.6, x1 + 0.6, z0, z1, alto + sube * 0.8);
  };
  const corral = (x: number, z: number, ancho: number, fondo: number) => {
    const y = terreno(x, z);
    const [x0, x1, z0, z1] = [x - ancho / 2, x + ancho / 2, z - fondo / 2, z + fondo / 2];
    const alto = 1.5 + azar() * 0.4;
    for (const [a, b, c, d] of [[x0, x1, z0, z0 + 0.4], [x0, x1, z1 - 0.4, z1], [x0, x0 + 0.4, z0, z1], [x1 - 0.4, x1, z0, z1]]) m.caja(a, b, y - 0.4, y + alto, c, d, TIERRA, PAJA);
    velos.sombra(x0, x1, z0, z0 + 0.4, alto);
    const largo = Math.min(ancho - 2.5, 7 + azar() * 5);
    casa(x + (azar() - 0.5) * (ancho - largo - 2), z0 + 3.9 + azar(), largo, 4.6 + azar());
    if (azar() < 0.75) casa(x + (azar() < 0.5 ? -1 : 1) * (ancho / 2 - 3.2), z1 - 3.4, 4.6, 3.6);
    if (azar() < 0.4) arbol(x + (azar() - 0.5) * (ancho - 5), z + 1.5, 0.45 + azar() * 0.3);
  };
  const { x0, x1, z0, z1 } = CIUDAD;
  for (let bx = x0; bx < x1; bx += CALLES.x) {
    for (let bz = z0; bz + CALLES.z - CALLES.ancho <= z1 + 1; bz += CALLES.z) {
      let x = bx + CALLES.ancho / 2;
      const fin = bx + CALLES.x - CALLES.ancho / 2;
      while (fin - x > 11) {
        const ancho = Math.min(fin - x, 12 + azar() * 7);
        for (const fila of [0, 1]) {
          const z = bz + 8.4 + fila * 16.6;
          const cx = x + ancho / 2;
          // Por el camino que baja de la puerta se deja sitio, y hacia las afueras clarea.
          if (Math.abs(cx) < ancho / 2 + 4) continue;
          const afueras = Math.max(0, Math.abs(cx + 35) - 250) / 170 + (fila && bz > z1 - 45 ? 0.25 : 0);
          if (HORNOS.some(([hx, hz]) => Math.hypot(hx - cx, hz - z) < 17) || azar() < afueras) {
            if (azar() < 0.5) arbol(cx, z, 0.7 + azar() * 0.4);
            continue;
          }
          corral(cx, z, ancho - 0.6, 15.6);
        }
        x += ancho;
      }
    }
  }
  for (const [x, z] of HORNOS) {
    const y = terreno(x, z);
    const [r, h, n] = [2.1 + azar() * 0.6, 3 + azar(), 9];
    const aro = (k: number, t: number): Punto => [x + Math.cos((k / n) * 6.2832) * r * Math.cos(t * 1.25), y - 0.2 + h * Math.sin(t * 1.25), z + Math.sin((k / n) * 6.2832) * r * Math.cos(t * 1.25)];
    for (let k = 0; k < n; k++) for (const t of [0, 1, 2]) m.cara([aro(k + 1, t / 3), aro(k, t / 3), aro(k, (t + 1) / 3), aro(k + 1, (t + 1) / 3)], [0.33, 0.17, 0.1], 1 - 0.18 * t);
    velos.sombra(x - r * 0.8, x + r * 0.8, z - 1, z + 1, h);
    if (azar() < 0.75) velos.humo(x, y + h * 0.9, z, 17 + azar() * 9);
  }
  // Fogones de las casas.
  for (let i = 0; i < 9; i++) velos.humo(-290 + azar() * 520, LLANO + 4, 140 + azar() * 80, 8 + azar() * 5);
  // Mijo sin segar, en las afueras y junto al río.
  for (const [a, b, c, d] of [[-560, -445, 135, 175], [-540, -440, 182, 226], [372, 470, 140, 182], [380, 500, 190, 232], [-215, -150, 249, 262], [130, 205, 248, 261], [-60, -14, 250, 262], [22, 70, 250, 262]]) {
    for (let z = c; z < d; z += 2.6) {
      const y = terreno((a + b) / 2, z);
      const color = tono(MIJO, 0.8 + azar() * 0.35);
      m.caja(a, b, y - 0.2, y + 1.05 + azar() * 0.25, z, z + 2, color, tono(color, 1.25));
    }
  }
}

/** El palacio 6, el mayor de todos: tres pisos de tejados sobre su terraza. Solo se ve a lo lejos. */
function palacioSeis(m: Monton) {
  const [cx, cz] = [395, -45];
  const y = terreno(cx, cz);
  const piso = (mx: number, mz: number, y0: number, alto: number, sube: number, quita: number) => {
    m.caja(cx - mx, cx + mx, y0, y0 + alto, cz - mz, cz + mz, ENLUCIDO);
    for (let x = -mx; x <= mx + 0.1; x += mx / Math.round(mx / 4.5)) for (const z of [-mz - 1.6, mz + 1.6]) m.caja(cx + x - 0.35, cx + x + 0.35, y0, y0 + alto, cz + z - 0.35, cz + z + 0.35, MADERA);
    for (let z = -mz; z <= mz + 0.1; z += mz / Math.round(mz / 4.5)) for (const x of [-mx - 1.6, mx + 1.6]) m.caja(cx + x - 0.35, cx + x + 0.35, y0, y0 + alto, cz + z - 0.35, cz + z + 0.35, MADERA);
    m.tejado(cx - mx - 3.2, cx + mx + 3.2, cz - mz - 3.2, cz + mz + 3.2, y0 + alto, sube, quita, TEJADO);
  };
  m.caja(cx - 62, cx + 62, y - 2, y + 7, cz - 46, cz + 46, TIERRA, TIERRA);
  piso(58, 42, y, 4.4, 5, 24);
  m.caja(cx - 50, cx + 50, y + 5, y + 12.5, cz - 35, cz + 35, TIERRA, TIERRA);
  piso(38, 25, y + 12.5, 5, 5, 16);
  m.caja(cx - 27, cx + 27, y + 14, y + 20, cz - 16, cz + 16, TIERRA);
  piso(23, 12.5, y + 20, 5.6, 7, 13);
}

/** Almacenes reales y oficinas, al oeste: naves largas y bajas. */
function almacenes(m: Monton) {
  for (const [x, z, largo] of [[-385, -120, 62], [-385, -88, 62], [-385, -56, 62], [-385, -18, 54], [-465, -104, 60], [-465, -68, 60], [-455, -22, 48]]) {
    const y = terreno(x, z);
    m.caja(x - largo / 2, x + largo / 2, y - 1, y + 5.2, z - 6, z + 6, ENLUCIDO);
    m.tejado(x - largo / 2 - 1.4, x + largo / 2 + 1.4, z - 7.6, z + 7.6, y + 5.1, 3.6, 5, TEJADO);
  }
}

/** Barcas con su toldo de estera. */
function barcas(m: Monton) {
  for (const [x, z, giro, largo] of [[-64, 276, 0.15, 8], [38, 292, -0.1, 11], [-190, 300, 0.05, 11], [150, 281, 0.2, 7], [21, 272, 1.2, 6]]) {
    const y = RIO.agua;
    const [c, s] = [Math.cos(giro), Math.sin(giro)];
    const p = (a: number, h: number, b: number): Punto => [x + a * c + b * s, y + h, z - a * s + b * c];
    const [l, w] = [largo / 2, largo / 9];
    for (const lado of [-1, 1]) {
      const casco: Punto[] = [p(-l, 0.9, 0), p(-l * 0.6, 0.5, lado * w), p(l * 0.6, 0.5, lado * w), p(l, 0.9, 0), p(l * 0.7, -0.2, 0), p(-l * 0.7, -0.2, 0)];
      m.cara(lado > 0 ? casco.reverse() : casco, MADERA, 1.3);
      const toldo: Punto[] = [p(-l * 0.4, 0.5, lado * w), p(l * 0.3, 0.5, lado * w), p(l * 0.3, 1.9, 0), p(-l * 0.4, 1.9, 0)];
      m.cara(lado < 0 ? toldo.reverse() : toldo, PAJA, 1.2);
    }
  }
}

/** La copa de un árbol visto de lejos: un bulto irregular, más oscuro por abajo. */
function crearArbol(m: Monton, velos: Velos, azar: () => number) {
  const bolas = [2, 1].map((detalle) => new THREE.IcosahedronGeometry(1, detalle).attributes.position);
  return (x: number, z: number, talla: number) => {
    const y = terreno(x, z);
    const alto = 9.5 * talla;
    const cipres = azar() < 0.14;
    const [r, ry] = cipres ? [alto * 0.17, alto * 0.52] : [alto * (0.4 + azar() * 0.12), alto * 0.36];
    const cy = y + alto - ry;
    const bola = bolas[z > RIO.z ? 1 : 0];
    const color = COPAS[Math.floor(azar() * COPAS.length)];
    const [f1, f2] = [azar() * 9, azar() * 9];
    const v = (i: number): Terna => [bola.getX(i), bola.getY(i), bola.getZ(i)];
    const hoja = ([a, b, c]: Terna) => Math.sin(a * 9 + f1 * 3) * Math.sin(b * 11 + f2) * Math.sin(c * 10 + f1);
    const p = (i: number): Punto => {
      const [a, b, c] = v(i);
      const bulto = 1 + 0.24 * Math.sin(a * 4.1 + f1) * Math.sin(b * 3.7 + f2) + 0.14 * Math.sin(c * 6.3 + f1 * 2) + 0.16 * hoja([a, b, c]);
      return [x + a * r * bulto, cy + b * ry * bulto, z + c * r * bulto];
    };
    // Los huecos entre las ramas, más oscuros; arriba, más claro.
    const suyo = (i: number) => tono(color, 0.78 + 0.34 * bola.getY(i) + 0.55 * hoja(v(i)));
    for (let i = 0; i < bola.count; i += 3) {
      const tres = [i, i + 1, i + 2];
      m.redondo(tres.map(p), tres.map(v), tres.map(suyo));
    }
    const t = 0.028 * alto;
    m.caja(x - t, x + t, y - 0.5, cy - ry * 0.4, z - t, z + t, [0.1, 0.07, 0.05]);
    if (z < RIO.z && talla > 0.5) velos.sombra(x - r * 0.7, x + r * 0.7, z - 0.5, z + 0.5, alto * 0.85);
  };
}

function plantar(azar: () => number, arbol: (x: number, z: number, talla: number) => void) {
  const { x0, x1, z0 } = MURALLA;
  // Matas y árboles sueltos en la ladera, en la orilla y al otro lado del río.
  for (let i = 0; i < 46; i++) arbol(-420 + azar() * 800, 122 + azar() * 7, 0.55 + azar() * 0.45);
  for (let i = 0; i < 54; i++) arbol(-520 + azar() * 1040, 249 + azar() * 13, 0.6 + azar() * 0.5);
  for (let corro = 0; corro < 60; corro++) {
    const [cx, cz] = [-640 + azar() * 1280, 388 + azar() ** 1.5 * 150];
    for (let i = 2 + Math.floor(azar() * 5); i > 0; i--) arbol(cx + (azar() - 0.5) * 34, cz + (azar() - 0.5) * 18, 0.7 + azar() * 0.5);
  }
  // Por detrás y a los lados de la muralla.
  for (let corro = 0; corro < 46; corro++) {
    const donde = corro % 3;
    const [cx, cz] = donde === 0 ? [x0 + azar() * (x1 - x0), z0 - 45 - azar() * 170] : donde === 1 ? [x1 + 28 + azar() * 60, -170 + azar() * 230] : [x0 - 190 - azar() * 90, -170 + azar() * 240];
    for (let i = 2 + Math.floor(azar() * 4); i > 0; i--) arbol(cx + (azar() - 0.5) * 26, cz + (azar() - 0.5) * 18, 0.8 + azar() * 0.5);
  }
}

export function crearCiudad(cielo: THREE.Texture) {
  const azar = dado(31);
  const m = new Monton();
  const velos = new Velos();
  const arbol = crearArbol(m, velos, azar);
  levantarCiudad(m, velos, azar, arbol);
  palacioSeis(m);
  almacenes(m);
  barcas(m);
  plantar(azar, arbol);
  const casas = new THREE.Mesh(m.forma(), new THREE.MeshStandardNodeMaterial({ vertexColors: true, roughness: 1, envMap: cielo, envMapIntensity: 0.7 }));

  const forma = new THREE.BufferGeometry();
  forma.setAttribute('position', new THREE.Float32BufferAttribute(velos.puntos, 3));
  forma.setAttribute('color', new THREE.Float32BufferAttribute(velos.colores, 4));
  forma.setAttribute('mece', new THREE.Float32BufferAttribute(velos.mece, 1));
  forma.setAttribute('tira', new THREE.Float32BufferAttribute(velos.tira, 4));
  forma.setAttribute('clase', new THREE.Float32BufferAttribute(velos.clase, 1));
  const material = new THREE.MeshBasicNodeMaterial({ transparent: true, depthWrite: false, side: THREE.DoubleSide });
  material.forceSinglePass = true;
  const color = attribute('color', 'vec4') as unknown as THREE.Node<'vec4'>;
  const clase = attribute('clase', 'float') as unknown as THREE.Node<'float'>;
  const es = (cual: Clase) => clase.sub(cual).abs().lessThan(0.5).select(float(1), float(0));
  material.colorNode = color.rgb.mul(mix(vec3(1), U.humo, es(HUMO)));
  material.opacityNode = color.a.mul(es(HUMO).add(es(SOMBRA).mul(U.sombras)).add(es(VELA).mul(U.noche)));
  // Sin relieve: si no, la sombra de contacto ennegrece el humo.
  material.mrtNode = mrt(alta ? { normal: vec4(0), base: vec4(0) } : { normal: vec4(0) });
  const mece = attribute('mece', 'float') as unknown as THREE.Node<'float'>;
  const tira = attribute('tira', 'vec4') as unknown as THREE.Node<'vec4'>;
  // Con el sol muy bajo no acabarían nunca.
  const largo = tira.x.div(U.luz.y.max(0.22));
  const va = vec2(U.luz.x, U.luz.z).mul(largo).negate();
  const sombra = vec3(va.x.sub(tira.w.mul(U.luz.x.sign())), va.dot(tira.yz), va.y);
  material.positionNode = positionLocal.add(sombra).add(vec3(time.mul(0.5).add(positionLocal.y.mul(0.35)).add(positionLocal.x.mul(0.05)).sin().mul(mece).mul(1.3), 0, 0));
  const velo = new THREE.Mesh(forma, material);
  const grupo = new THREE.Group();
  grupo.name = 'ciudad';
  // Por barrios: los que no se ven no se dibujan.
  grupo.add(trocear(casas, (x, _, z) => (z < 80 ? (x < 0 ? 'oeste' : 'este') : Math.floor(x / 90))), velo);
  return grupo;
}
