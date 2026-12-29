import * as THREE from 'three/webgpu';

/** Precisión con que se busca el borde de los párpados, en metros. */
const COLUMNA = 0.0005;
const FILA = 0.00025;
/** Hasta dónde se estira la piel de encima del ojo y la de debajo. */
const ESTIRA = { arriba: 0.013, abajo: 0.007 };
/** Dónde se juntan: casi todo el camino lo hace el de arriba. */
const JUNTA = 0.12;
/** Lo que monta uno sobre otro, para que no quede rendija. */
const MONTA = 0.0006;
/** Segundos que tarda en cerrarse, que está cerrado y que tarda en abrirse. */
const BAJA = 0.075;
const CERRADO = 0.035;
const SUBE = 0.15;
const { smoothstep, clamp, randFloat } = THREE.MathUtils;

interface Ojo {
  x0: number;
  alto: number[];
  bajo: number[];
}

/** Lo más adelantado de una malla en cada punto de una cuadrícula vista de frente. */
function relieve(g: THREE.BufferGeometry, x0: number, y0: number, columnas: number, filas: number) {
  const p = g.attributes.position!;
  const indice = g.index!;
  const fondo = new Float32Array(columnas * filas).fill(-1);
  for (let k = 0; k < indice.count; k += 3) {
    const [a, b, c] = [indice.getX(k), indice.getX(k + 1), indice.getX(k + 2)];
    const xs = [a, b, c].map((i) => (p.getX(i) - x0) / COLUMNA) as [number, number, number];
    if (Math.max(...xs) < 0 || Math.min(...xs) > columnas) continue;
    const ys = [a, b, c].map((i) => (p.getY(i) - y0) / FILA) as [number, number, number];
    if (Math.max(...ys) < 0 || Math.min(...ys) > filas) continue;
    const area = (xs[1] - xs[0]) * (ys[2] - ys[0]) - (xs[2] - xs[0]) * (ys[1] - ys[0]);
    if (Math.abs(area) < 1e-9) continue;
    for (let i = Math.max(0, Math.ceil(Math.min(...xs))); i <= Math.min(columnas - 1, Math.max(...xs)); i++) {
      for (let j = Math.max(0, Math.ceil(Math.min(...ys))); j <= Math.min(filas - 1, Math.max(...ys)); j++) {
        const v = ((i - xs[0]) * (ys[2] - ys[0]) - (xs[2] - xs[0]) * (j - ys[0])) / area;
        const w = ((xs[1] - xs[0]) * (j - ys[0]) - (i - xs[0]) * (ys[1] - ys[0])) / area;
        if (v < 0 || w < 0 || v + w > 1) continue;
        const z = p.getZ(a) * (1 - v - w) + p.getZ(b) * v + p.getZ(c) * w;
        if (z > fondo[j * columnas + i]!) fondo[j * columnas + i] = z;
      }
    }
  }
  return fondo;
}

/** El borde de los párpados, columna a columna: hasta dónde asoma el globo por delante de la piel. */
function medir(piel: THREE.BufferGeometry, globos: THREE.BufferGeometry): Ojo {
  const p = globos.attributes.position!;
  const caja = new THREE.Box3();
  const punto = new THREE.Vector3();
  for (let i = 0; i < p.count; i++) if (p.getX(i) > 0) caja.expandByPoint(punto.fromBufferAttribute(p, i));
  const columnas = Math.ceil((caja.max.x - caja.min.x) / COLUMNA);
  const filas = Math.ceil((caja.max.y - caja.min.y) / FILA);
  const [delante, globo] = [piel, globos].map((g) => relieve(g, caja.min.x, caja.min.y, columnas, filas)) as [Float32Array, Float32Array];
  const alto: number[] = [];
  const bajo: number[] = [];
  for (let i = 0; i < columnas; i++) {
    let [min, max] = [Infinity, -Infinity];
    for (let j = 0; j < filas; j++) {
      if (globo[j * columnas + i]! <= delante[j * columnas + i]!) continue;
      min = Math.min(min, j);
      max = Math.max(max, j);
    }
    // Fuera del ojo, los dos bordes coinciden: ahí no hay nada que cerrar.
    alto.push(max > min ? caja.min.y + max * FILA : NaN);
    bajo.push(max > min ? caja.min.y + min * FILA : NaN);
  }
  const suave = (lista: number[]) =>
    lista.map((v, i) => {
      if (Number.isNaN(v)) return v;
      const cerca = lista.slice(Math.max(0, i - 3), i + 4).filter((n) => !Number.isNaN(n));
      return cerca.reduce((s, n) => s + n, 0) / cerca.length;
    });
  return { x0: caja.min.x, alto: suave(alto), bajo: suave(bajo) };
}

/** Lo que baja o sube cada punto al cerrar los ojos. */
function cerrar(g: THREE.BufferGeometry, { x0, alto, bajo }: Ojo, fondo: number, pestaña: boolean) {
  const p = g.attributes.position!;
  const mueve = new Float32Array(p.count * 3);
  const abertura = Math.max(...alto.map((a, i) => (Number.isNaN(a) ? 0 : a - bajo[i]!)));
  const en = (lista: number[], c: number) => {
    const i = Math.floor(c);
    const [a, b] = [lista[i] ?? NaN, lista[i + 1] ?? NaN];
    return a + (b - a) * (c - i);
  };
  // Las pestañas pasan un poco de la comisura: siguen a la columna más cercana del ojo.
  const primera = alto.findIndex((a) => !Number.isNaN(a));
  const ultima = alto.findLastIndex((a) => !Number.isNaN(a));
  for (let i = 0; i < p.count; i++) {
    const [y, z] = [p.getY(i), p.getZ(i)];
    if (z < fondo) continue;
    let c = (Math.abs(p.getX(i)) - x0) / COLUMNA;
    if (pestaña) c = clamp(c, primera, ultima - 0.001);
    const [a, b] = [en(alto, c), en(bajo, c)];
    if (Number.isNaN(a) || Number.isNaN(b)) continue;
    // Junto a las comisuras apenas hay rendija: que no quede un escalón.
    const orilla = smoothstep(Math.min(c - primera, ultima - c), 0, 4);
    const junta = b + (a - b) * JUNTA;
    let dy: number;
    if (y > (a + b) / 2) {
      const sobre = Math.max(0, y - a);
      dy = pestaña
        ? junta - MONTA - a - 1.25 * sobre * Math.min(1, (a - b) / abertura)
        : (junta - MONTA - a) * (1 - smoothstep(sobre, 0.0008, ESTIRA.arriba));
    } else dy = (junta + MONTA / 2 - b) * (pestaña ? 1 : 1 - smoothstep(b - y, 0.0005, ESTIRA.abajo));
    // De paso avanza un poco, que el globo es curvo y asomaría por el centro.
    mueve.set([0, dy * (pestaña ? 1 : orilla), Math.abs(dy) * 0.17 * orilla], i * 3);
  }
  return mueve;
}

/** Hace que alguien parpadee: mide sus párpados una vez y luego los mueve a ratos. */
export class Parpadeo {
  private readonly mallas: { malla: THREE.Mesh; cual: number }[] = [];
  private espera = randFloat(1, 4);
  private marcha = Infinity;
  /** De 0 a 1, lo cerrados que los lleva por la cara que pone; en negativo, muy abiertos. */
  entorna = 0;

  constructor(modelo: THREE.Object3D) {
    const busca = (nombre: RegExp) => {
      let hallada: THREE.Mesh | undefined;
      modelo.traverse((o) => {
        if (o instanceof THREE.Mesh && nombre.test((o.material as THREE.Material).name)) hallada ??= o;
      });
      return hallada;
    };
    const [piel, globos, pestañas] = [busca(/body$/), busca(/^ojo$/), busca(/eyelash/)];
    if (!piel || !globos) return;
    const ojo = medir(piel.geometry, globos.geometry);
    globos.geometry.computeBoundingBox();
    const fondo = globos.geometry.boundingBox!.min.z;
    for (const malla of [piel, pestañas]) {
      if (!malla) continue;
      const forma = new THREE.Float32BufferAttribute(cerrar(malla.geometry, ojo, fondo, malla === pestañas), 3);
      const formas = (malla.geometry.morphAttributes.position ??= []);
      formas.push(forma);
      malla.geometry.morphTargetsRelative = true;
      malla.updateMorphTargets();
      this.mallas.push({ malla, cual: formas.length - 1 });
    }
  }

  actualizar(dt: number) {
    this.espera -= dt;
    this.marcha += dt;
    if (this.espera <= 0) {
      this.marcha = 0;
      // De vez en cuando, dos seguidos.
      this.espera = Math.random() < 0.15 ? 0.35 : randFloat(2.2, 5.5);
    }
    const t = this.marcha;
    const cierra = t < BAJA ? smoothstep(t, 0, BAJA) : 1 - smoothstep(t, BAJA + CERRADO, BAJA + CERRADO + SUBE);
    // La lista se pide cada vez: al sumarle las expresiones (src/semblante.ts), la malla estrena otra.
    for (const { malla, cual } of this.mallas) malla.morphTargetInfluences![cual] = this.entorna + (1 - this.entorna) * cierra;
  }
}
