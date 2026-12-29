import * as THREE from 'three/webgpu';
import type { Bloque } from './colisiones';
import type { Personaje } from './personaje';
import { PALANQUIN, posado } from './plano';
import { terreno } from './terreno.ts';

// El palanquín cuando lo llevan: por dónde va, dónde quedan las varas y quién va dentro.

/** Metros del centro a cada porteador, que van entre las varas. */
export const PUESTO = 1.36;
/** Lo que suben las varas: con el brazo casi estirado. */
const ALZA = 0.835;
/** Del suelo del palanquín a donde se apoya quien va dentro, y lo que queda detrás del centro. */
const COJIN = 0.112;
const DENTRO = -0.13;
/** De la cuesta, lo que se inclina: el de abajo sube las manos y el de arriba las baja. */
const CUESTA = 0.82;
/** Metros por segundo y lo que tarda en cogerlos. */
const PASO = 1.32;
const ARRANCA = 0.9;
/** Metros a los que se paran si hay alguien en medio, lo que se apartan y los segundos que esperan. */
const DELANTE = 2.6;
const HOLGURA = 0.95;
const ESPERAN = 5;

export type Sitio = { x: number; z: number };
const { damp, clamp, smoothstep } = THREE.MathUtils;

export class Andas {
  /** De 0, posado, a 1, en alto. */
  alto = 0;
  /** El sitio que recorre quien va delante, y por dónde va. */
  private camino?: THREE.CatmullRomCurve3;
  private largo = 0;
  recorrido = 0;
  rapidez = 0;
  /** Hasta dónde puede avanzar: en la puerta, hasta que se abra. */
  tope = Infinity;
  private espera = 0;
  private fase = 0;
  readonly delante = new THREE.Vector3();
  readonly detras = new THREE.Vector3();
  private readonly quietos: { bloque: Bloque; era: Bloque }[];
  /** Lo que estorba mientras se mueve. */
  readonly bloque: Bloque = { x0: 0, x1: 0, y0: -300, y1: -299, z0: 0, z1: 0, dejaVer: true };
  private cosa?: THREE.Object3D;

  constructor(private readonly porteadores: readonly [Personaje, Personaje]) {
    this.quietos = posado.map((bloque) => ({ bloque, era: { ...bloque } }));
    this.aparcar();
  }

  /** Se le da cuando el palacio ha cargado. */
  traer(modelo: THREE.Object3D) {
    this.cosa = modelo;
    modelo.rotation.order = 'YXZ';
    this.colocar();
  }

  /** En su sitio de siempre, en el suelo. */
  aparcar() {
    const { x, z } = PALANQUIN;
    this.delante.set(x, 0, z + PUESTO);
    this.detras.set(x, 0, z - PUESTO);
    this.camino = undefined;
    this.alto = this.rapidez = 0;
    this.estorbar(true);
    this.colocar();
  }

  /** Parado estorba a todos, y las rutas lo rodean; en marcha, solo se aparta de él quien juega. */
  private estorbar(quieto: boolean) {
    for (const { bloque, era } of this.quietos) Object.assign(bloque, quieto ? era : { x0: 9e5, x1: 9e5, z0: 9e5, z1: 9e5 });
    if (quieto) this.bloque.y0 = this.bloque.y1 = -300;
  }

  /** Se lo han llevado: no se ve ni estorba. */
  retirar() {
    this.parar();
    this.estorbar(false);
    this.visible = false;
  }

  /** Echa a andar por esos puntos; con `ya`, aparece de golpe en el primero. */
  salir(puntos: readonly Sitio[], ya = false) {
    this.camino = new THREE.CatmullRomCurve3(puntos.map(({ x, z }) => new THREE.Vector3(x, 0, z)), false, 'centripetal');
    this.camino.arcLengthDivisions = 600;
    this.largo = this.camino.getLength();
    this.recorrido = this.espera = 0;
    this.tope = Infinity;
    this.estorbar(false);
    if (!ya) return;
    this.delante.copy(this.camino.getPointAt(0));
    this.detras.copy(this.delante).addScaledVector(this.camino.getTangentAt(0), -2 * PUESTO);
    this.colocar();
  }

  /** De golpe, a tantos metros del principio del camino. */
  adelantar(recorrido: number) {
    this.recorrido = clamp(recorrido, 0, this.largo);
    const { x, z } = this.camino!.getPointAt(this.recorrido / this.largo);
    this.delante.set(x, 0, z);
    const antes = this.recorrido - 2 * PUESTO;
    if (antes > 0) this.detras.copy(this.camino!.getPointAt(antes / this.largo));
    else this.detras.copy(this.camino!.getPointAt(0)).addScaledVector(this.camino!.getTangentAt(0), antes);
    this.colocar();
  }

  get llegado() {
    return !this.camino || this.recorrido >= this.largo - 0.004;
  }

  /** Se queda sin camino, donde esté. */
  parar() {
    this.camino = undefined;
    this.rapidez = 0;
  }

  /** Lo que lleva andado quien va delante al pasar por esa `z` del camino del sur. */
  hastaZ(z: number) {
    const p = new THREE.Vector3();
    for (let k = 0; k <= 1000; k++) if (Math.abs(this.camino!.getPointAt(k / 1000, p).z - z) < this.largo / 1500 && Math.abs(p.x) < 1) return (k / 1000) * this.largo;
    return Infinity;
  }

  get giro() {
    return Math.atan2(this.delante.x - this.detras.x, this.delante.z - this.detras.z);
  }

  /** `paso`: hay alguien en medio y acaban de pararse. */
  actualizar(dt: number, ella: THREE.Vector3): 'paso' | undefined {
    if (!this.camino || !dt) return;
    const rumbo = this.camino.getTangentAt(clamp((this.recorrido + 0.5) / this.largo, 0, 1));
    const [ex, ez] = [ella.x - this.delante.x, ella.z - this.delante.z];
    const enMedio = Math.abs(ella.y - this.delante.y) < 1.5 && ex * rumbo.x + ez * rumbo.z > 0 && ex * rumbo.x + ez * rumbo.z < DELANTE && Math.abs(ex * rumbo.z - ez * rumbo.x) < HOLGURA;
    const paraba = this.espera > 0;
    this.espera = enMedio ? this.espera + dt : Math.max(0, Math.min(this.espera, ESPERAN) - dt * 3);
    // Si no se quita, siguen: ya la aparta quien va delante.
    const queda = Math.min(this.largo, this.tope) - this.recorrido;
    const quiere = enMedio && this.espera < ESPERAN ? 0 : PASO * smoothstep(queda, -0.05, 1.3) + (queda > 0.004 ? 0.05 : 0);
    this.rapidez = damp(this.rapidez, quiere, quiere < this.rapidez ? 4 : ARRANCA, dt);
    const avanza = Math.max(0, Math.min(queda, this.rapidez * dt));
    if (queda <= 0.004) this.rapidez = 0;
    this.recorrido += avanza;
    this.fase = (this.fase + (avanza / 0.62) * Math.PI) % (2 * Math.PI);
    const { x, z } = this.camino.getPointAt(clamp(this.recorrido / this.largo, 0, 1));
    this.delante.set(x, 0, z);
    // El de atrás va por donde lo llevan las varas.
    const [dx, dz] = [this.detras.x - x, this.detras.z - z];
    const lejos = Math.hypot(dx, dz) || 1;
    let atras = Math.atan2(dx / lejos, dz / lejos);
    // Al llegar, lo dejan derecho.
    if (this.largo - this.recorrido < 2.5) {
      const final = this.camino.getTangentAt(1);
      const falta = Math.atan2(-final.x, -final.z) - atras;
      atras += Math.atan2(Math.sin(falta), Math.cos(falta)) * (1 - Math.exp(-1.6 * dt));
    }
    this.detras.set(x + Math.sin(atras) * 2 * PUESTO, 0, z + Math.cos(atras) * 2 * PUESTO);
    this.apartar(ella, dt);
    this.colocar();
    if (enMedio && !paraba && this.recorrido > 1) return 'paso';
  }

  /** Si aun así sigue en medio, la echan a un lado con suavidad. */
  private apartar(ella: THREE.Vector3, dt: number) {
    const { giro } = this;
    const [s, c] = [Math.sin(giro), Math.cos(giro)];
    const [ex, ez] = [ella.x - (this.delante.x + this.detras.x) / 2, ella.z - (this.delante.z + this.detras.z) / 2];
    const [lado, frente] = [ex * c - ez * s, ex * s + ez * c];
    if (Math.abs(lado) > 0.95 || Math.abs(frente) > PUESTO + 0.6 || Math.abs(ella.y - this.delante.y) > 1.5) return;
    const hacia = (lado < 0 ? -1 : 1) * 2.2 * dt;
    ella.x += c * hacia;
    ella.z -= s * hacia;
  }

  /** Lo pone donde toca, según el suelo que pisa cada uno. */
  colocar() {
    const [a, b] = [this.delante, this.detras];
    a.y = terreno(a.x, a.z);
    b.y = terreno(b.x, b.z);
    const { giro } = this;
    const [s, c] = [Math.sin(giro), Math.cos(giro)];
    const [x, z] = [(a.x + b.x) / 2, (a.z + b.z) / 2];
    const { vara } = PALANQUIN;
    const en = (lado: number, frente: number) => terreno(x + lado * c + frente * s, z - lado * s + frente * c);
    // Posado, se apoya en las puntas de las varas: el patio no es del todo llano.
    const [sur, norte, este, oeste] = [en(0, vara.largo), en(0, -vara.largo), en(vara.x, 0), en(-vara.x, 0)];
    const suelo = { y: (sur + norte) / 2 - 0.004, x: Math.atan2(norte - sur, 2 * vara.largo), z: Math.atan2(este - oeste, 2 * vara.x) };
    const k = this.alto;
    const anda = clamp(this.rapidez / PASO, 0, 1) * k;
    const aire = { y: (a.y + b.y) / 2 + ALZA + 0.007 * Math.cos(2 * this.fase) * anda, x: Math.atan2((b.y - a.y) * CUESTA, 2 * PUESTO), z: 0.007 * Math.sin(this.fase) * anda };
    const parte = smoothstep(k, 0, 0.25);
    const m = this.cosa;
    if (!m) return;
    m.position.set(x, suelo.y + (aire.y - suelo.y) * k, z);
    m.rotation.set(suelo.x + (aire.x - suelo.x) * parte, giro, suelo.z + (aire.z - suelo.z) * parte);
    m.updateMatrixWorld(true);
    if (this.camino) Object.assign(this.bloque, { x0: x - 0.62, x1: x + 0.62, z0: z - 0.75, z1: z + 0.75, y0: suelo.y + 0.2, y1: suelo.y + 1.9 });
  }

  set visible(si: boolean) {
    if (this.cosa) this.cosa.visible = si;
    if (!si) this.bloque.y0 = this.bloque.y1 = -300;
  }

  /** Un punto del palanquín, medido desde su centro: a su izquierda, arriba y delante. */
  punto(x: number, y: number, z: number, en = new THREE.Vector3()) {
    en.set(x, y, z);
    return this.cosa ? en.applyMatrix4(this.cosa.matrixWorld) : en;
  }

  /** Los dos porteadores, en su sitio y con las varas cogidas. `agarra`: de 0 a 1. */
  llevan(dt: number, agarra: readonly [number, number]) {
    const { vara } = PALANQUIN;
    this.porteadores.forEach((p, i) => {
      if (agarra[i]! <= 0) return void (p.carga = undefined);
      const s = i ? -1 : 1;
      const suyo = i ? this.detras : this.delante;
      p.caminante.mover(dt, suyo, this.giro);
      const mano = (lado: number) => this.punto(lado * vara.x, vara.r, s * PUESTO + 0.06);
      p.carga = { cuanto: agarra[i]!, alto: this.alto, izquierda: mano(1), derecha: mano(-1), rumbo: this.giro };
    });
  }

  /** Quien va dentro. `dentro`: de 0, delante de la puerta, a 1, en el cojín. */
  montado(persona: Personaje, dt: number, dentro: number) {
    const sitio = this.punto(0, THREE.MathUtils.lerp(0, COJIN, smoothstep(dentro, 0.15, 0.6)), THREE.MathUtils.lerp(0.97, DENTRO, dentro));
    persona.caminante.mover(dt, sitio, this.giro, false);
    if (!this.cosa) return;
    persona.grupo.rotation.order = 'YXZ';
    persona.grupo.rotation.x = this.cosa.rotation.x;
    persona.grupo.rotation.z = this.cosa.rotation.z;
  }
}
