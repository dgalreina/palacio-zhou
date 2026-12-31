import * as THREE from 'three/webgpu';
import { PASEO } from './andar';
import { alturaSuelo, desplazar, type Bloque } from './colisiones';
import type { Punto, Rutas } from './rutas';

const RADIO = 0.28;
const ALTURA = 1.8;
/** A esta distancia de una esquina ya mira a la siguiente. */
const DOBLA = 0.45;
const LLEGA = 0.025;
/** Lo que frena en una escalera, para ir de peldaño en peldaño. */
const FRENA_ESCALERA = 0.4;
/** Ella está en medio si la tiene delante a menos de esto, o si está donde él va y ya ha llegado a su lado. */
const EN_MEDIO = 1;
const EN_SU_META = [0.6, 1.3] as const;
/** Segundos sin avanzar por su culpa para darlo por hecho. */
const ESTORBA = 1.2;
const { damp, clamp, smoothstep } = THREE.MathUtils;
const vuelta = (a: number) => Math.atan2(Math.sin(a), Math.cos(a));

/** x, y, z y hacia dónde mira. */
export type Puesto = readonly [number, number, number, number];

/** Lleva a alguien andando por el palacio, sin chocar, y lo gira hacia donde toca. */
export class Caminante {
  /** Metros por segundo hacia delante, radianes por segundo de giro y lo que sube el suelo por metro. */
  rapidez = 0;
  giro = 0;
  cuesta = 0;
  /** De 0 a 1, si va por una escalera. */
  escalera = 0;
  /** No puede seguir porque ella está en medio: se para, la mira y espera a que se quite. */
  estorbado = false;
  private frenado = 0;
  private mejor = Infinity;
  /** Lo que estorba a los demás. */
  readonly bloque: Bloque = { x0: 0, x1: 0, y0: 0, y1: 0, z0: 0, z1: 0, dejaVer: true };
  /** Cuánto aprieta el paso: 1 es pasear a solas. */
  brio = 1;
  /** Lo más bajo que puede pisar; sin decirlo, no sale de la terraza. */
  minimo?: number;
  /** Adónde no va, aunque pueda. */
  veda: (p: Punto) => boolean = () => false;
  /** Los demás personajes, con quienes se puede cruzar. */
  otros: readonly Punto[] = [];
  private camino: Punto[] = [];
  private mira?: number;
  private readonly pie: Punto;
  private atasco = 0;
  /** Cambia con cada orden: así una ruta que llega tarde se descarta. */
  private orden = 0;
  private buscando = false;
  /** Este fotograma ya lo han movido. */
  private llevado = false;

  constructor(
    private readonly cuerpo: THREE.Object3D,
    private readonly rutas: Rutas,
  ) {
    const { x, y, z } = cuerpo.position;
    this.pie = { x, y, z };
    this.ocupar();
  }

  get andando() {
    return this.buscando || this.camino.length > 0;
  }

  /** Echa a andar hacia un sitio. Dice si hay por dónde. */
  async ir(destino: Punto, giro?: number): Promise<boolean> {
    const esta = ++this.orden;
    this.buscando = true;
    const camino = await this.rutas.buscar(this.pie, destino, () => new Promise((sigue) => requestAnimationFrame(() => sigue())), this.minimo, this.veda);
    if (esta !== this.orden) return false;
    this.buscando = false;
    this.camino = camino?.slice(1) ?? [];
    this.mira = giro;
    this.atasco = 0;
    return !!camino;
  }

  /** Echa a andar por un camino ya sabido. */
  seguir(camino: readonly Punto[], giro?: number) {
    this.parar(giro);
    this.camino = [...camino];
    this.atasco = 0;
  }

  /** Lo que le queda por andar. */
  get resto() {
    return [...this.camino];
  }

  /** Dónde está y hacia dónde mira, para guardarlo. */
  get sitio(): Puesto {
    const { x, y, z } = this.pie;
    return [x, y, z, this.cuerpo.rotation.y].map((v) => Math.round(v * 1000) / 1000) as unknown as Puesto;
  }

  /** Lo devuelve a donde estaba. */
  volverA([x, y, z, giro]: Puesto) {
    this.poner({ x, y, z }, giro);
  }

  /** Lo lleva de golpe a otro sitio. */
  poner({ x, y, z }: Punto, giro?: number) {
    this.parar(giro);
    Object.assign(this.pie, { x, y, z });
    this.cuerpo.position.set(x, y, z);
    if (giro !== undefined) this.cuerpo.rotation.y = giro;
    this.rapidez = this.giro = this.cuesta = 0;
    this.ocupar();
  }

  /** Lo lleva otro: en este fotograma, a ese sitio y vuelto hacia allí. `pisa`: por su pie. */
  mover(dt: number, { x, y, z }: Punto, giro: number, pisa = true) {
    if (this.andando) this.parar();
    const hecho = Math.hypot(x - this.pie.x, z - this.pie.z);
    const gira = vuelta(giro - this.cuerpo.rotation.y);
    const [rapidez, tuerce] = pisa && dt > 0 && hecho < 1 ? [hecho / dt, gira / dt] : [0, 0];
    this.rapidez = damp(this.rapidez, rapidez, 12, dt);
    this.giro = damp(this.giro, clamp(tuerce, -2, 2), 8, dt);
    this.escalera = this.cuesta = 0;
    Object.assign(this.pie, { x, y, z });
    this.cuerpo.position.set(x, y, z);
    this.cuerpo.rotation.y += gira;
    this.mira = undefined;
    this.llevado = true;
    this.ocupar();
  }

  /** Se queda donde está; con `giro`, se vuelve hacia allí. */
  parar(giro?: number) {
    this.orden++;
    this.buscando = false;
    this.camino = [];
    this.mira = giro;
  }

  /** Parado, se vuelve hacia allí. */
  mirar(giro: number) {
    if (!this.andando) this.mira = giro;
  }

  /** `ella` es quien puede estar en medio. */
  actualizar(dt: number, ella: Punto) {
    if (this.llevado) {
      this.llevado = false;
      this.estorbado = false;
      return;
    }
    const destino = this.camino[0];
    const antes = { ...this.pie };
    let quiere = 0;
    let rumbo = this.mira;
    const enMedio = this.enMedio(ella);
    // Lo que le queda de camino: si con ella ahí no baja, es que no le deja.
    const queda = enMedio ? this.camino.reduce((suma, p, i) => suma + Math.hypot(p.x - (this.camino[i - 1] ?? this.pie).x, p.z - (this.camino[i - 1] ?? this.pie).z), 0) : Infinity;
    if (!enMedio || queda < this.mejor - 0.15) [this.mejor, this.frenado] = [queda, 0];
    else this.frenado += dt;
    this.estorbado = this.frenado > ESTORBA;
    if (destino) {
      let [dx, dz] = [destino.x - this.pie.x, destino.z - this.pie.z];
      const falta = Math.hypot(dx, dz);
      const ultimo = this.camino.length === 1;
      if (falta < (ultimo ? LLEGA : DOBLA)) this.camino.shift();
      [dx, dz] = [dx / (falta || 1), dz / (falta || 1)];
      // Si hay alguien delante, lo rodea por el lado que tenga más libre.
      for (const quien of [ella, ...this.otros]) {
        const [ex, ez] = [quien.x - this.pie.x, quien.z - this.pie.z];
        const enfrente = ex * dx + ez * dz;
        const alLado = ex * dz - ez * dx;
        if (enfrente < 0 || enfrente > 1.3 || Math.abs(alLado) > 0.7 || Math.abs(quien.y - this.pie.y) > 1) continue;
        const esquiva = (alLado > 0 ? -1 : 1) * (1 - Math.abs(alLado) / 0.7) * 1.1;
        [dx, dz] = [dx + dz * esquiva, dz - dx * esquiva];
        const largo = Math.hypot(dx, dz);
        [dx, dz] = [dx / largo, dz / largo];
      }
      rumbo = Math.atan2(dx, dz);
      const torcido = Math.abs(vuelta(rumbo - this.cuerpo.rotation.y));
      // Primero se vuelve y luego anda; al llegar, frena.
      quiere = PASEO * this.brio * smoothstep(1.3 - torcido, 0, 0.9) * (ultimo ? clamp(falta / 0.6, 0.25, 1) : 1) * (1 - FRENA_ESCALERA * this.escalera);
      this.escalera = damp(this.escalera, this.haySaltos(dx, dz) ? 1 : 0, 5, dt);
      if (this.estorbado) [quiere, rumbo] = [0, Math.atan2(ella.x - this.pie.x, ella.z - this.pie.z)];
    }
    this.rapidez = damp(this.rapidez, quiere, quiere > this.rapidez ? 3 : 6, dt);
    if (this.rapidez > 0.01 && destino && rumbo !== undefined) {
      const avance = this.rapidez * dt;
      const estorban = [ella, ...this.otros].map((q): Bloque => ({ x0: q.x - 0.25, x1: q.x + 0.25, z0: q.z - 0.25, z1: q.z + 0.25, y0: q.y, y1: q.y + 1.7 }));
      desplazar([...this.rutas.cerca(this.pie), ...estorban], this.pie, Math.sin(rumbo) * avance, Math.cos(rumbo) * avance, RADIO);
      this.pie.y = alturaSuelo(this.rutas.cerca(this.pie), this.pie);
    }
    const hecho = Math.hypot(this.pie.x - antes.x, this.pie.z - antes.z);
    if (dt > 0) this.cuesta = damp(this.cuesta, hecho > 0.001 ? (this.pie.y - antes.y) / hecho : 0, 5, dt);
    // Atascado: se rinde, y quien le mande ya elegirá otra cosa.
    this.atasco = destino && !enMedio && hecho < 0.1 * dt ? this.atasco + dt : 0;
    if (this.atasco > 5) this.parar();

    if (rumbo !== undefined) {
      const falta = vuelta(rumbo - this.cuerpo.rotation.y);
      // Corriendo toma las curvas más deprisa.
      const tope = Math.max(1.9, this.rapidez);
      const pide = clamp(falta * 3, -tope, tope);
      this.giro = damp(this.giro, pide, 8, dt);
      this.cuerpo.rotation.y += this.giro * dt;
    } else this.giro = damp(this.giro, 0, 8, dt);
    this.cuerpo.position.set(this.pie.x, damp(this.cuerpo.position.y, this.pie.y, 12 - 8.5 * this.escalera, dt), this.pie.z);
    this.ocupar();
  }

  /** Entre un paso atrás y otro adelante hay más desnivel que en una rampa. */
  private haySaltos(dx: number, dz: number) {
    const [atras, delante] = [-0.4, 0.4].map((d) => {
      const p = { x: this.pie.x + dx * d, y: this.pie.y + 0.15, z: this.pie.z + dz * d };
      return alturaSuelo(this.rutas.cerca(p), p);
    });
    return Math.abs(delante! - atras!) > 0.3;
  }

  private enMedio(ella: Punto) {
    const [sigue, meta] = [this.camino[0], this.camino.at(-1)];
    if (!sigue || !meta || Math.abs(ella.y - this.pie.y) > 1) return false;
    const [ex, ez] = [ella.x - this.pie.x, ella.z - this.pie.z];
    if (Math.hypot(ex, ez) < EN_MEDIO && ex * (sigue.x - this.pie.x) + ez * (sigue.z - this.pie.z) > 0) return true;
    return Math.hypot(ella.x - meta.x, ella.z - meta.z) < EN_SU_META[0] && Math.hypot(meta.x - this.pie.x, meta.z - this.pie.z) < EN_SU_META[1];
  }

  private ocupar() {
    const { x, y, z } = this.pie;
    Object.assign(this.bloque, { x0: x - RADIO, x1: x + RADIO, y0: y, y1: y + ALTURA, z0: z - RADIO, z1: z + RADIO });
  }
}
