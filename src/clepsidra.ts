import * as THREE from 'three/webgpu';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import type { Altavoz } from './altavoz';
import { delDia, DIA, PUESTA } from './momentos';
import { CLEPSIDRA, SALON_ALTO } from './plano';

// La clepsidra del salón: un cubo de bronce que gotea. Dentro flota una varilla de bambú con las horas marcadas, que asoma por la tapa y
// se va hundiendo según se vacía. Hallado: son así las de época Han (unos 40 cm de alto, tres patas, caño abajo y ranura en la tapa) y
// hablan de ellas los Ritos de Zhou; inventado: la mesa, el cuenco, los filetes y que estuviera aquí.

const RADIO = 0.105;
const ALTO = 0.36;
/** Alto de la mesa y de las patas. */
const MESA = 0.36;
const PATAS = 0.052;
/** Hasta dónde llega el agua llena y casi vacía. */
const NIVEL = [0.31, 0.07];
const VARILLA = 0.44;
/** Segundos entre gota y gota, y lo que tarda en caer. */
const RITMO = 1.3;
const CAE = 0.3;
/** Desde aquí se deja de oír, en metros. */
const SE_OYE = 5;

/** Punta del caño y boca del cuenco, desde el pie de la mesa. El caño mira al norte, hacia el salón. */
const PUNTA = new THREE.Vector3(0, MESA + PATAS + 0.017, -RADIO - 0.062);
const CUENCO = MESA + 0.036;

type Forma = THREE.BufferGeometry;
const torno = (perfil: number[][], x = 0, y = 0, z = 0, partes = 40) => new THREE.LatheGeometry(perfil.map(([r, h]) => new THREE.Vector2(r, h)), partes).translate(x, y, z);
const caja = (x: number, y: number, z: number, a: number, b: number, c: number) => new THREE.BoxGeometry(a, b, c).translate(x, y, z);
const tubo = (puntos: number[][], r: number) => new THREE.TubeGeometry(new THREE.CatmullRomCurve3(puntos.map((p) => new THREE.Vector3(...p))), 10, r, 10);

/** Un perfil con cantos: cada tramo recto lleva sus dos puntas, para que el filo brille como filo. */
const conCantos = (perfil: number[][]) => perfil.slice(1).map((b, i) => torno([perfil[i], b]));

function bronce(): Forma {
  const y = MESA + PATAS;
  const cuerpo: number[][] = [[0, 0], [RADIO, 0]];
  for (const h of [0.03, 0.17, 0.19, 0.33]) cuerpo.push([RADIO, h], [RADIO + 0.004, h + 0.002], [RADIO + 0.004, h + 0.008], [RADIO, h + 0.01]);
  cuerpo.push([RADIO, ALTO - 0.014], [RADIO + 0.005, ALTO - 0.014], [RADIO + 0.005, ALTO + 0.008], [RADIO - 0.012, ALTO + 0.012], [0, ALTO + 0.012]);
  const partes: Forma[] = conCantos(cuerpo).map((f) => f.translate(0, y, 0));
  // Tres patas, como cascos.
  for (const a of [Math.PI / 2, (Math.PI * 7) / 6, (Math.PI * 11) / 6]) partes.push(torno([[0, -PATAS], [0.017, -PATAS], [0.012, -0.03], [0.016, -0.012], [0.022, 0.008], [0, 0.01]], Math.cos(a) * RADIO * 0.8, y, Math.sin(a) * RADIO * 0.8, 16));
  // El asa, con la misma ranura que la tapa: por ella pasa la varilla.
  const asa = y + ALTO + 0.01;
  for (const s of [-1, 1]) partes.push(caja(s * 0.066, asa + 0.041, 0, 0.011, 0.082, 0.02));
  for (const s of [-1, 1]) partes.push(caja(s * 0.0405, asa + 0.082, 0, 0.062, 0.011, 0.024));
  for (const s of [-1, 1]) partes.push(caja(0, asa + 0.082, s * 0.0085, 0.02, 0.011, 0.007));
  partes.push(tubo([[0, y + 0.022, -RADIO + 0.004], [0, y + 0.021, -RADIO - 0.04], [0, PUNTA.y + 0.002, PUNTA.z]], 0.007));
  partes.push(tubo([[0, y + 0.022, -RADIO + 0.002], [0, y + 0.0215, -RADIO - 0.014]], 0.012));
  partes.push(torno([[0, 0], [0.034, 0], [0.036, 0.008], [0.056, 0.036], [0.062, 0.045], [0.066, 0.046], [0.064, 0.05], [0.058, 0.046], [0.03, 0.012], [0, 0.012]], PUNTA.x, MESA, PUNTA.z));
  return mergeGeometries(partes)!;
}

function mesa(): Forma {
  const partes = [caja(0, MESA - 0.014, -0.05, 0.42, 0.028, 0.46), caja(0, MESA - 0.05, -0.05, 0.36, 0.044, 0.4)];
  for (const a of [-1, 1]) for (const b of [-1, 1]) partes.push(caja(a * 0.17, (MESA - 0.028) / 2, -0.05 + b * 0.19, 0.03, MESA - 0.028, 0.03));
  return mergeGeometries(partes)!;
}

/** La varilla, desde el agua, y sus marcas: una por cada parte del día, más larga cada cinco. */
function marcas(): Forma {
  const partes: Forma[] = [];
  for (let k = 0; k <= 40; k++) {
    const largo = k % 5 ? 0.007 : 0.0132;
    for (const s of [-1, 1]) partes.push(caja(s * (0.0066 - largo / 2), 0.02 + k * 0.01, s * 0.0021, largo, 0.0012, 0.0006));
  }
  return mergeGeometries(partes)!;
}

export class Clepsidra {
  private readonly varilla = new THREE.Group();
  private readonly gota: THREE.Mesh;
  private tiempo = 0;
  private cayo = false;

  /** Usa los materiales de los muebles, que ya están preparados. */
  constructor(muebles: THREE.Object3D, private readonly altavoz: Altavoz) {
    const de = (nombre: string) => {
      let hallado: THREE.MeshStandardMaterial | undefined;
      muebles.traverse((o) => { if (o instanceof THREE.Mesh && (o.material as THREE.Material).name === nombre) hallado = o.material as THREE.MeshStandardMaterial; });
      return hallado!;
    };
    const negro = de('negro');
    const tenido = (r: number, g: number, b: number) => {
      const material = negro.clone();
      material.color.setRGB(r, g, b);
      return material;
    };
    const grupo = new THREE.Group();
    grupo.name = 'clepsidra';
    grupo.position.set(CLEPSIDRA.x, CLEPSIDRA.y + 0.012, CLEPSIDRA.z);
    const poner = (forma: Forma, material: THREE.Material, donde: THREE.Object3D = grupo) => {
      const malla = new THREE.Mesh(forma, material);
      malla.castShadow = malla.receiveShadow = true;
      donde.add(malla);
      return malla;
    };
    const agua = tenido(0.03, 0.045, 0.045);
    // Con el bronce de espejo de las lámparas, tan cerca del suelo rojo, parecía lacada de rojo.
    const metal = de('bronce').clone();
    metal.color.setRGB(0.42, 0.27, 0.115);
    metal.userData = { ...metal.userData, neutro: 0.8 };
    poner(bronce(), metal);
    poner(mesa(), negro);
    poner(torno([[0.0475, 0], [0, 0]], PUNTA.x, CUENCO, PUNTA.z), agua);
    poner(caja(0, VARILLA / 2, 0, 0.013, VARILLA, 0.004), tenido(0.5, 0.33, 0.14), this.varilla);
    poner(marcas(), negro, this.varilla);
    grupo.add(this.varilla);
    this.gota = poner(new THREE.SphereGeometry(0.0036, 10, 8).scale(1, 1.5, 1), agua);
    this.gota.castShadow = false;
    // En la mitad del oeste, y no en la reflejada: solo hay una.
    muebles.add(grupo);
    this.hundir(0);
  }

  /** Se llena al salir el sol y al ponerse: de día y de noche se contaba aparte. */
  private hundir(minuto: number) {
    const m = delDia(minuto);
    const t = m < PUESTA ? m / PUESTA : (m - PUESTA) / (DIA - PUESTA);
    this.varilla.position.y = MESA + PATAS + THREE.MathUtils.lerp(NIVEL[0], NIVEL[1], t);
  }

  actualizar(minuto: number, ella: THREE.Vector3, dt: number) {
    this.hundir(minuto);
    this.tiempo = (this.tiempo + dt) % RITMO;
    const t = this.tiempo / CAE;
    this.gota.position.set(PUNTA.x, THREE.MathUtils.lerp(PUNTA.y - 0.006, CUENCO, Math.min(1, t * t)), PUNTA.z);
    this.gota.scale.setScalar(t < 1 ? 1 : 0.001 + 0.999 * THREE.MathUtils.smoothstep(this.tiempo, RITMO * 0.5, RITMO)); // Se va formando otra.
    if (t >= 1) this.gota.position.y = PUNTA.y - 0.006;
    if (t >= 1 !== this.cayo) {
      this.cayo = t >= 1;
      const lejos = Math.hypot(ella.x - CLEPSIDRA.x, ella.y - CLEPSIDRA.y, ella.z - CLEPSIDRA.z);
      if (this.cayo && ella.y < SALON_ALTO.y0 - 1) this.altavoz.gota(0.16 * THREE.MathUtils.clamp(1 - lejos / SE_OYE, 0, 1) ** 1.5);
    }
  }
}
