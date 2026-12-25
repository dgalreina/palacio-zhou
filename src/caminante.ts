import * as THREE from 'three/webgpu';
import { PASEO } from './andar';
import { alturaSuelo, desplazar, type Bloque } from './colisiones';
import type { Punto, Rutas } from './rutas';

const RADIO = 0.28;
const ALTURA = 1.8;
/** A esta distancia de una esquina ya mira a la siguiente. */
const DOBLA = 0.45;
const LLEGA = 0.025;
const { damp, clamp, smoothstep } = THREE.MathUtils;
const vuelta = (a: number) => Math.atan2(Math.sin(a), Math.cos(a));

/** Lleva a alguien andando por el palacio, sin chocar, y lo gira hacia donde toca. */
export class Caminante {
  /** Metros por segundo hacia delante, radianes por segundo de giro y lo que sube el suelo por metro. */
  rapidez = 0;
  giro = 0;
  cuesta = 0;
  /** Lo que estorba a los demás. */
  readonly bloque: Bloque = { x0: 0, x1: 0, y0: 0, y1: 0, z0: 0, z1: 0, dejaVer: true };
  /** Cuánto aprieta el paso: 1 es pasear a solas. */
  brio = 1;
  private camino: Punto[] = [];
  private mira?: number;
  private readonly pie: Punto;
  private atasco = 0;
  /** Cambia con cada orden: así una ruta que llega tarde se descarta. */
  private orden = 0;
  private buscando = false;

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
    const camino = await this.rutas.buscar(this.pie, destino, () => new Promise((sigue) => requestAnimationFrame(() => sigue())));
    if (esta !== this.orden) return false;
    this.buscando = false;
    this.camino = camino?.slice(1) ?? [];
    this.mira = giro;
    this.atasco = 0;
    return !!camino;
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
    const destino = this.camino[0];
    const antes = { ...this.pie };
    let quiere = 0;
    let rumbo = this.mira;
    if (destino) {
      let [dx, dz] = [destino.x - this.pie.x, destino.z - this.pie.z];
      const falta = Math.hypot(dx, dz);
      const ultimo = this.camino.length === 1;
      if (falta < (ultimo ? LLEGA : DOBLA)) this.camino.shift();
      [dx, dz] = [dx / (falta || 1), dz / (falta || 1)];
      // Si ella está delante, la rodea por el lado que tenga más libre.
      const [ex, ez] = [ella.x - this.pie.x, ella.z - this.pie.z];
      const enfrente = ex * dx + ez * dz;
      const alLado = ex * dz - ez * dx;
      if (enfrente > 0 && enfrente < 1.3 && Math.abs(alLado) < 0.7 && Math.abs(ella.y - this.pie.y) < 1) {
        const esquiva = (alLado > 0 ? -1 : 1) * (1 - Math.abs(alLado) / 0.7) * 1.1;
        [dx, dz] = [dx + dz * esquiva, dz - dx * esquiva];
        const largo = Math.hypot(dx, dz);
        [dx, dz] = [dx / largo, dz / largo];
      }
      rumbo = Math.atan2(dx, dz);
      const torcido = Math.abs(vuelta(rumbo - this.cuerpo.rotation.y));
      // Primero se vuelve y luego anda; al llegar, frena.
      quiere = PASEO * this.brio * smoothstep(1.3 - torcido, 0, 0.9) * (ultimo ? clamp(falta / 0.6, 0.25, 1) : 1);
    }
    this.rapidez = damp(this.rapidez, quiere, quiere > this.rapidez ? 3 : 6, dt);
    if (this.rapidez > 0.01 && destino && rumbo !== undefined) {
      const avance = this.rapidez * dt;
      const estorba: Bloque = { x0: ella.x - 0.25, x1: ella.x + 0.25, z0: ella.z - 0.25, z1: ella.z + 0.25, y0: ella.y, y1: ella.y + 1.7 };
      desplazar([...this.rutas.cerca(this.pie), estorba], this.pie, Math.sin(rumbo) * avance, Math.cos(rumbo) * avance, RADIO);
      this.pie.y = alturaSuelo(this.rutas.cerca(this.pie), this.pie);
    }
    const hecho = Math.hypot(this.pie.x - antes.x, this.pie.z - antes.z);
    if (dt > 0) this.cuesta = damp(this.cuesta, hecho > 0.001 ? (this.pie.y - antes.y) / hecho : 0, 5, dt);
    // Atascado: se rinde, y quien le mande ya elegirá otra cosa.
    this.atasco = destino && hecho < 0.1 * dt ? this.atasco + dt : 0;
    if (this.atasco > 5) this.parar();

    if (rumbo !== undefined) {
      const falta = vuelta(rumbo - this.cuerpo.rotation.y);
      const pide = clamp(falta * 3, -1.9, 1.9);
      this.giro = damp(this.giro, pide, 8, dt);
      this.cuerpo.rotation.y += this.giro * dt;
    } else this.giro = damp(this.giro, 0, 8, dt);
    this.cuerpo.position.set(this.pie.x, damp(this.cuerpo.position.y, this.pie.y, 12, dt), this.pie.z);
    this.ocupar();
  }

  private ocupar() {
    const { x, y, z } = this.pie;
    Object.assign(this.bloque, { x0: x - RADIO, x1: x + RADIO, y0: y, y1: y + ALTURA, z0: z - RADIO, z1: z + RADIO });
  }
}
