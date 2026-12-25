import * as THREE from 'three/webgpu';
import { FORMAS, prepararBoca } from './boca';
import { ALTO, FRENTE, LADO, type Huesos } from './huesos';

/** Lo que está haciendo quien conversa, y cómo suena su voz en este instante. */
export interface Animo {
  estado: 'libre' | 'escucha' | 'piensa' | 'habla';
  /** De 0 a 1: lo fuerte que suena. */
  fuerza: number;
  /** De -1 (una «i») a 1 (una «u»). */
  redonda: number;
}

const QUIETO: Animo = { estado: 'libre', fuerza: 0, redonda: 0 };
const { damp, clamp, randFloat } = THREE.MathUtils;

/**
 * Los gestos, en grados como mucho: pequeños, que la ropa está cosida para esta postura. `mano` es la derecha, la que
 * lleva ante la faja; `suelta`, la que cuelga; `abre`, cuánto se estiran los dedos.
 */
interface Gesto {
  asiente?: number;
  ladea?: number;
  gira?: number;
  inclina?: number;
  mano?: number;
  palma?: number;
  suelta?: number;
  abre?: number;
  cejas?: number;
  hombros?: number;
}
const CANALES = ['asiente', 'ladea', 'gira', 'inclina', 'mano', 'palma', 'suelta', 'abre', 'cejas', 'hombros'] as const;
type Pose = Record<(typeof CANALES)[number], number>;

/** Al hablar, uno cada poco, sin repetir el anterior. */
const AL_HABLAR: Gesto[] = [
  { mano: 11, palma: 16, abre: 0.7, asiente: 2 },
  { mano: 6, palma: 8, abre: 0.4, ladea: 4, cejas: 0.7 },
  { suelta: 9, abre: 0.5, inclina: 2, gira: -3 },
  { asiente: 5, inclina: 2.5, cejas: 0.3 },
  { mano: 9, suelta: 7, palma: 12, abre: 0.8, hombros: 3, cejas: 0.9 },
  { gira: 5, asiente: -2, ladea: -3 },
];
const AL_ESCUCHAR: Gesto[] = [{ ladea: 4, inclina: 2 }, { asiente: 4, inclina: 2 }, { ladea: -2, inclina: 1.5, cejas: 0.6 }];
/** Baja la mirada y aparta un poco la cara antes de contestar. */
const AL_PENSAR: Gesto = { asiente: 5, gira: -7, ladea: -2, abre: 0.2 };

/** La boca y los gestos de alguien que conversa, sumados a su postura de reposo. */
export class Expresion {
  private readonly caras: THREE.Mesh[];
  private readonly rectos = new Map<THREE.Object3D, THREE.Quaternion>();
  private readonly pose = Object.fromEntries(CANALES.map((c) => [c, 0])) as Pose;
  private gesto: Gesto = {};
  private espera = 0;
  private estado: Animo['estado'] = 'libre';
  private abre = 0;
  private redonda = 0;
  /** De 0 a 1, lo libres que tiene las manos: juntas dentro de las mangas, no gesticula con ellas. */
  libres = 1;

  constructor(
    modelo: THREE.Object3D,
    private readonly huesos: Huesos,
  ) {
    this.caras = prepararBoca(modelo);
    // Los dedos estirados: como venía el esqueleto antes de ponerle postura.
    const { bones, boneInverses } = huesos.esqueleto;
    for (const [i, hueso] of bones.entries()) {
      if (!/Hand[A-Z]\w*[123]$/.test(hueso.name)) continue;
      const padre = boneInverses[bones.indexOf(hueso.parent as THREE.Bone)]!;
      const recto = padre.clone().multiply(boneInverses[i]!.clone().invert());
      this.rectos.set(hueso, new THREE.Quaternion().setFromRotationMatrix(recto));
    }
  }

  /** Después de la animación. */
  actualizar(dt: number, { estado, fuerza, redonda }: Animo = QUIETO) {
    this.elegir(estado, dt);
    // Las manos llegan más despacio que la cabeza, y todo vuelve al reposo con calma.
    for (const c of CANALES) {
      this.pose[c] = damp(this.pose[c], this.gesto[c] ?? 0, c === 'cejas' ? 7 : /mano|palma|suelta|abre/.test(c) ? 3.2 : 4, dt);
    }
    this.mover(this.pose, fuerza);

    // Se abre deprisa y se cierra algo más despacio, como una boca de verdad.
    this.abre = damp(this.abre, fuerza, fuerza > this.abre ? 32 : 20, dt);
    this.redonda = damp(this.redonda, redonda * Math.min(1, fuerza * 3), 14, dt);
    for (const { morphTargetInfluences: formas } of this.caras) {
      formas![FORMAS.abre] = this.abre;
      formas![FORMAS.redonda] = clamp(this.redonda, -0.5, 1);
      formas![FORMAS.cejas] = this.pose.cejas;
    }
  }

  private elegir(estado: Animo['estado'], dt: number) {
    this.espera -= dt;
    const cambia = estado !== this.estado;
    this.estado = estado;
    if (!cambia && this.espera > 0) return;
    const entre = (lista: Gesto[]) => {
      const otros = lista.filter((g) => g !== this.gesto);
      return otros[Math.floor(Math.random() * otros.length)]!;
    };
    if (estado === 'habla') {
      this.gesto = entre(AL_HABLAR);
      this.espera = randFloat(1.1, 2.4);
    } else if (estado === 'escucha') {
      this.gesto = entre(AL_ESCUCHAR);
      this.espera = randFloat(1.8, 3.5);
    } else {
      this.gesto = estado === 'piensa' ? AL_PENSAR : {};
      this.espera = Infinity;
    }
  }

  private mover(p: Pose, fuerza: number) {
    const girar = this.huesos.girar.bind(this.huesos);
    girar('Spine1', LADO, p.inclina);
    girar('Spine2', ALTO, p.gira * 0.35);
    girar('Neck', LADO, p.asiente * 0.4);
    girar('Neck', FRENTE, p.ladea * 0.4);
    // La cabeza acompaña un poco a la voz.
    girar('Head', LADO, p.asiente * 0.6 - p.inclina * 0.5 + fuerza * 1.6);
    girar('Head', FRENTE, p.ladea * 0.6);
    girar('Head', ALTO, p.gira * 0.65);
    const k = this.libres;
    girar('LeftShoulder', FRENTE, p.hombros * k);
    girar('RightShoulder', FRENTE, -p.hombros * k);
    girar('RightForeArm', LADO, -p.mano * k);
    girar('RightHand', ALTO, -p.palma * k);
    girar('RightHand', LADO, -p.palma * 0.5 * k);
    girar('LeftForeArm', LADO, -p.suelta * k);
    girar('LeftHand', ALTO, p.suelta * k);
    if (p.abre * k < 0.01) return;
    for (const [dedo, recto] of this.rectos) dedo.quaternion.slerp(recto, p.abre * 0.55 * k);
  }
}
