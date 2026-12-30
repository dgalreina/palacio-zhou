import * as THREE from 'three/webgpu';
import { attribute, mrt, vec4 } from 'three/tsl';
import type { Altavoz } from './altavoz';
import { alta } from './calidad';
import { CUERDAS, traerCuerdas } from './cuerda';
import { enJoystick, tocarConMando } from './entrada';
import { CUARTO } from './plano';

// La cítara de Yun (瑟), que se toca de verdad. Son 25 cuerdas y cinco notas que se repiten de grave a aguda: con el dedo o el ratón se pulsa
// cualquiera, y con el teclado o el mando, cinco cada vez, cambiando de altura. Medidas, las de `citara`, en blender/cuarto.py.
// Se sabe que tenía 25 cuerdas, que se pulsaban con los dedos y que la música iba por cinco notas; qué afinación llevaba cada una es una suposición.

const caja = CUARTO.muebles.find((m) => m.que === 'citara')!;
/** La primera cuerda, la más lejos de ella y la más grave, y lo que hay de una a otra. */
const PRIMERA = caja.z0 + 0.065;
const ENTRE = (caja.z1 - caja.z0 - 0.13) / (CUERDAS - 1);
const ACABA = caja.x1 - 0.12;
const puente = (k: number) => caja.x0 + 0.42 + (0.8 * k) / (CUERDAS - 1);
const ALTO = { puente: CUARTO.y0 + 0.297, final: CUARTO.y0 + 0.284 };
/** Cada cuerda se dibuja en estos tramos cuando vibra. */
const TRAMOS = 14;
/** Lo que se abre al pulsarla, y el hilo de luz de las cinco que tocan ahora, en metros. */
const VIBRA = 0.0042;
const HILO = 0.0011;
const SEDA = [1, 0.8, 0.5] as const;
/** Lo que tarda en irse el letrero de cómo se toca. */
const EXPLICA = 9;
/** Las teclas de cada nota y las de cambiar de altura. */
const NOTAS = ['Digit1', 'Digit2', 'Digit3', 'Digit4', 'Digit5'];
const ALTURAS: Record<string, number> = { KeyQ: -1, KeyE: 1 };

export class Citara {
  /** Se está tocando: la cámara va a `ojo` y mira a `mira`. */
  tocando = false;
  readonly ojo = new THREE.Vector3();
  readonly mira = new THREE.Vector3();
  private readonly malla: THREE.Mesh;
  /** Lo que vibra cada una, de 0 a 1. */
  private readonly vibran = new Float32Array(CUERDAS);
  private sonidos: Float32Array<ArrayBuffer>[] = [];
  /** Se piden ya jugando, para no alargar la carga; si fallan, otra vez al sentarse. */
  private pedidas = false;
  /** De los cinco grupos de cinco, el que tocan las teclas o los botones, y cuánto se ve. */
  private altura = 2;
  private seVe = 0;
  /** Se toca con teclado o con mando: con el dedo sobra señalar cuerdas. */
  private porBotones = false;
  private readonly dedos = new Map<number, { cuerda: number; cuando: number }>();
  private readonly letrero = document.createElement('p');
  private explica = 0;
  private readonly rayo = new THREE.Raycaster();
  private readonly plano = new THREE.Plane(new THREE.Vector3(0, 1, 0), -ALTO.final);
  private readonly punto = new THREE.Vector3();

  constructor(
    escena: THREE.Scene,
    private readonly lienzo: HTMLCanvasElement,
    private readonly camara: THREE.PerspectiveCamera,
    private readonly altavoz: Altavoz,
  ) {
    this.malla = crearHilos();
    escena.add(this.malla);
    this.letrero.id = 'como-se-toca';
    this.letrero.hidden = true;
    document.body.append(this.letrero);
    lienzo.addEventListener('pointerdown', (e) => this.bajar(e));
    lienzo.addEventListener('pointermove', (e) => this.rozar(e));
    for (const fin of ['pointerup', 'pointercancel', 'lostpointercapture'] as const) lienzo.addEventListener(fin, (e) => this.dedos.delete(e.pointerId));
    // Antes que nadie: mientras toca, la E no es para hablar.
    window.addEventListener('keydown', (e) => this.tecla(e), { capture: true });
    window.addEventListener('mando', () => this.tocando && this.explicar());
  }

  /** En cada fotograma. */
  actualizar(dt: number, tocando: boolean) {
    if (!this.pedidas) this.pedir();
    if (tocando !== this.tocando) this.cambiar(tocando);
    if (tocando) {
      this.encuadrar();
      if ((this.explica -= dt) < 0) this.letrero.classList.add('leido');
    }
    this.seVe = THREE.MathUtils.damp(this.seVe, tocando && this.porBotones ? 1 : 0, 6, dt);
    const suenan = this.vibran.some((v) => v > 0.004);
    this.malla.visible = suenan || this.seVe > 0.01;
    if (this.malla.visible) this.dibujar(dt);
  }

  private pedir() {
    this.pedidas = true;
    traerCuerdas().then((s) => (this.sonidos = s), (e) => console.warn('Sin el sonido de la cítara', e));
  }

  private cambiar(tocando: boolean) {
    this.tocando = tocando;
    this.dedos.clear();
    this.altura = 2;
    this.letrero.hidden = !tocando;
    document.body.classList.toggle('tocando', tocando);
    tocarConMando(tocando ? { nota: (n) => this.boton(n), altura: (d) => this.subir(d) } : undefined);
    if (!tocando) return;
    if (!this.sonidos.length) this.pedir();
    this.altavoz.preparar('playback');
    this.explica = EXPLICA;
    this.letrero.classList.remove('leido');
    this.explicar();
  }

  private explicar() {
    const mando = 'mando' in document.body.dataset;
    const tactil = !mando && matchMedia('(any-pointer: coarse)').matches;
    this.porBotones = !tactil;
    this.letrero.textContent = mando
      ? '✕ □ △ ○ R1: las cinco notas · L1, más aguda · L2, más grave'
      : tactil
        ? 'Toca las cuerdas, o desliza el dedo por ellas'
        : 'Pulsa las cuerdas con el ratón, o del 1 al 5 · Q, más grave · E, más aguda';
  }

  /** Desde encima, como la ve ella. En una pantalla alargada caben menos cuerdas a lo largo: se mira donde se pulsan. */
  private encuadrar() {
    const alargada = this.camara.aspect < 1;
    const x = caja.x0 + (alargada ? 1.32 : 1.16);
    const centro = (caja.z0 + caja.z1) / 2;
    this.ojo.set(x, CUARTO.y0 + (alargada ? 0.84 : 0.76), centro + (alargada ? 0.4 : 0.42));
    this.mira.set(x, ALTO.final, centro + (alargada ? 0.07 : 0.05));
  }

  /** `fuerza`, de 0 a 1. */
  tocar(k: number, fuerza: number) {
    const sonido = this.sonidos[k];
    if (!sonido) return;
    this.vibran[k] = Math.max(this.vibran[k]!, fuerza);
    this.altavoz.pulsar(k, sonido, fuerza);
  }

  private boton(nota: number) {
    this.porBotones = true;
    this.tocar(this.altura * 5 + nota, 0.8);
  }

  private subir(cuanto: number) {
    this.porBotones = true;
    this.altura = THREE.MathUtils.clamp(this.altura + cuanto, 0, CUERDAS / 5 - 1);
  }

  private tecla(e: KeyboardEvent) {
    if (!this.tocando || e.ctrlKey || e.metaKey || e.altKey) return;
    const nota = NOTAS.indexOf(e.code.replace('Numpad', 'Digit'));
    const altura = ALTURAS[e.code];
    if (nota < 0 && altura === undefined) return;
    e.stopImmediatePropagation();
    if (e.repeat) return;
    if (nota >= 0) this.boton(nota);
    else this.subir(altura!);
  }

  /** Sobre qué cuerda está, con decimales, si está sobre lo que se pulsa: entre su puente y el final. */
  private cuerdaEn(e: PointerEvent) {
    const { left, top, width, height } = this.lienzo.getBoundingClientRect();
    this.rayo.setFromCamera(new THREE.Vector2(((e.clientX - left) / width) * 2 - 1, 1 - ((e.clientY - top) / height) * 2), this.camara);
    if (!this.rayo.ray.intersectPlane(this.plano, this.punto)) return undefined;
    const cuerda = (this.punto.z - PRIMERA) / ENTRE;
    const cual = THREE.MathUtils.clamp(Math.round(cuerda), 0, CUERDAS - 1);
    return this.punto.x > puente(cual) - 0.02 && this.punto.x < ACABA + 0.05 ? cuerda : undefined;
  }

  private bajar(e: PointerEvent) {
    if (!this.tocando || (e.pointerType === 'touch' && enJoystick(e.clientX, e.clientY))) return;
    const cuerda = this.cuerdaEn(e);
    if (cuerda === undefined) return;
    this.porBotones = false;
    const cual = Math.round(cuerda);
    const acierta = cual >= 0 && cual < CUERDAS;
    this.dedos.set(e.pointerId, { cuerda: acierta ? cual : cuerda, cuando: e.timeStamp }); // Desde la que pulsa: si no, al deslizar sonaba dos veces.
    if (acierta) this.tocar(cual, 0.8);
  }

  /** Al deslizar el dedo suenan todas las que cruza, más fuerte cuanto más deprisa va. */
  private rozar(e: PointerEvent) {
    const dedo = this.dedos.get(e.pointerId);
    if (!dedo) return;
    for (const paso of e.getCoalescedEvents?.() ?? [e]) {
      const cuerda = this.cuerdaEn(paso);
      if (cuerda === undefined) continue;
      const de = dedo.cuerda;
      const deprisa = Math.abs(cuerda - de) / Math.max(4, paso.timeStamp - dedo.cuando);
      const fuerza = THREE.MathUtils.clamp(0.32 + deprisa * 6, 0.32, 0.8);
      if (cuerda > de) for (let k = Math.ceil(de + 1e-6); k <= cuerda; k++) this.tocar(k, fuerza);
      else for (let k = Math.floor(de - 1e-6); k >= cuerda; k--) this.tocar(k, fuerza);
      dedo.cuerda = cuerda;
      dedo.cuando = paso.timeStamp;
    }
  }

  private dibujar(dt: number) {
    const { position, color } = this.malla.geometry.attributes as Record<string, THREE.BufferAttribute>;
    for (let k = 0; k < CUERDAS; k++) {
      // La aguda se para antes.
      const v = (this.vibran[k]! *= Math.exp(-dt * (1.5 + (3 * k) / CUERDAS)));
      const suya = Math.floor(k / 5) === this.altura ? this.seVe : 0;
      const z = PRIMERA + ENTRE * k;
      const luz = Math.min(1, 0.32 * suya + 0.75 * v ** 0.6);
      for (let i = 0; i <= TRAMOS; i++) {
        const ancho = HILO + VIBRA * v * Math.sin((Math.PI * i) / TRAMOS);
        const n = (k * (TRAMOS + 1) + i) * 2;
        position!.setZ(n, z - ancho);
        position!.setZ(n + 1, z + ancho);
        color!.setW(n, luz);
        color!.setW(n + 1, luz);
      }
    }
    position!.needsUpdate = color!.needsUpdate = true;
  }
}

/** Una cinta finísima encima de cada cuerda, que solo se ve cuando vibra o cuando le toca. */
function crearHilos() {
  const sitios: number[] = [];
  const colores: number[] = [];
  const caras: number[] = [];
  for (let k = 0; k < CUERDAS; k++) {
    for (let i = 0; i <= TRAMOS; i++) {
      const t = i / TRAMOS;
      const n = sitios.length / 3;
      const y = THREE.MathUtils.lerp(ALTO.puente, ALTO.final, t) + 0.0016;
      for (let lado = 0; lado < 2; lado++) {
        sitios.push(THREE.MathUtils.lerp(puente(k), ACABA, t), y, PRIMERA + ENTRE * k);
        colores.push(...SEDA, 0);
      }
      if (i < TRAMOS) caras.push(n, n + 1, n + 2, n + 1, n + 3, n + 2);
    }
  }
  const forma = new THREE.BufferGeometry();
  forma.setAttribute('position', new THREE.Float32BufferAttribute(sitios, 3).setUsage(THREE.DynamicDrawUsage));
  forma.setAttribute('color', new THREE.Float32BufferAttribute(colores, 4).setUsage(THREE.DynamicDrawUsage));
  forma.setIndex(caras);
  const material = new THREE.MeshBasicNodeMaterial({ transparent: true, depthWrite: false, side: THREE.DoubleSide, fog: false });
  material.name = 'cuerdas-vivas';
  const color = attribute<'vec4'>('color');
  material.colorNode = color.rgb;
  material.opacityNode = color.a;
  material.forceSinglePass = true;
  material.mrtNode = mrt(alta ? { normal: vec4(0), base: vec4(0) } : { normal: vec4(0) });
  const malla = new THREE.Mesh(forma, material);
  malla.name = 'cuerdas-vivas';
  return malla;
}
