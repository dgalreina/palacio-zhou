import * as THREE from 'three/webgpu';
import { FORMAS, prepararBoca } from './boca';

/** Lo que está haciendo quien conversa, y cómo suena su voz en este instante. */
export interface Animo {
  estado: 'libre' | 'escucha' | 'piensa' | 'habla';
  /** De 0 a 1: lo fuerte que suena. */
  fuerza: number;
  /** De -1 (una «i») a 1 (una «u»). */
  redonda: number;
}

const QUIETO: Animo = { estado: 'libre', fuerza: 0, redonda: 0 };
const LADO = new THREE.Vector3(1, 0, 0);
const ALTO = new THREE.Vector3(0, 1, 0);
const FRENTE = new THREE.Vector3(0, 0, 1);
const { damp, clamp, randFloat, degToRad } = THREE.MathUtils;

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
  private readonly huesos = new Map<string, THREE.Object3D>();
  /** Cómo deja cada hueso la animación, sin los gestos: hay que devolverlo así antes de que la animación siga. */
  private readonly limpios = new Map<THREE.Object3D, THREE.Quaternion>();
  private readonly rectos = new Map<THREE.Object3D, THREE.Quaternion>();
  private readonly pose = Object.fromEntries(CANALES.map((c) => [c, 0])) as Pose;
  private gesto: Gesto = {};
  private espera = 0;
  private estado: Animo['estado'] = 'libre';
  private abre = 0;
  private redonda = 0;
  private readonly q = new THREE.Quaternion();
  private readonly eje = new THREE.Vector3();

  constructor(
    modelo: THREE.Object3D,
    private readonly grupo: THREE.Object3D,
  ) {
    this.caras = prepararBoca(modelo);
    let esqueleto: THREE.Skeleton | undefined;
    modelo.traverse((o) => {
      if (o instanceof THREE.SkinnedMesh) esqueleto ??= o.skeleton;
    });
    const nombres = /^mixamorig(Head|Neck|Spine[12]?|(Left|Right)(Shoulder|ForeArm|Hand(\w+[123])?))$/;
    for (const [i, hueso] of esqueleto!.bones.entries()) {
      const nombre = nombres.exec(hueso.name)?.[1];
      if (!nombre) continue;
      this.huesos.set(nombre, hueso);
      this.limpios.set(hueso, hueso.quaternion.clone());
      if (!/Hand\w/.test(nombre)) continue;
      // El dedo estirado: como venía el esqueleto antes de ponerle postura.
      const padre = esqueleto!.boneInverses[esqueleto!.bones.indexOf(hueso.parent as THREE.Bone)]!;
      const recto = padre.clone().multiply(esqueleto!.boneInverses[i]!.clone().invert());
      this.rectos.set(hueso, new THREE.Quaternion().setFromRotationMatrix(recto));
    }
  }

  /** Antes de la animación: le devuelve los huesos como los dejó. */
  retirar() {
    for (const [hueso, limpio] of this.limpios) hueso.quaternion.copy(limpio);
  }

  /** Después de la animación. */
  actualizar(dt: number, { estado, fuerza, redonda }: Animo = QUIETO) {
    for (const [hueso, limpio] of this.limpios) limpio.copy(hueso.quaternion);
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

  /** Gira un hueso alrededor de un eje de la persona: su lado, su vertical o su frente. */
  private girar(nombre: string, eje: THREE.Vector3, grados: number) {
    const hueso = this.huesos.get(nombre);
    if (!hueso || Math.abs(grados) < 0.01) return;
    hueso.parent!.updateWorldMatrix(true, false);
    hueso.parent!.getWorldQuaternion(this.q).invert();
    this.eje.copy(eje).applyQuaternion(this.grupo.quaternion).applyQuaternion(this.q);
    hueso.quaternion.premultiply(this.q.setFromAxisAngle(this.eje, degToRad(grados)));
  }

  private mover(p: Pose, fuerza: number) {
    this.girar('Spine1', LADO, p.inclina);
    this.girar('Spine2', ALTO, p.gira * 0.35);
    this.girar('LeftShoulder', FRENTE, p.hombros);
    this.girar('RightShoulder', FRENTE, -p.hombros);
    this.girar('Neck', LADO, p.asiente * 0.4);
    this.girar('Neck', FRENTE, p.ladea * 0.4);
    // La cabeza acompaña un poco a la voz.
    this.girar('Head', LADO, p.asiente * 0.6 - p.inclina * 0.5 + fuerza * 1.6);
    this.girar('Head', FRENTE, p.ladea * 0.6);
    this.girar('Head', ALTO, p.gira * 0.65);
    this.girar('RightForeArm', LADO, -p.mano);
    this.girar('RightHand', ALTO, -p.palma);
    this.girar('RightHand', LADO, -p.palma * 0.5);
    this.girar('LeftForeArm', LADO, -p.suelta);
    this.girar('LeftHand', ALTO, p.suelta);
    if (p.abre < 0.01) return;
    for (const [dedo, recto] of this.rectos) dedo.quaternion.slerp(recto, p.abre * 0.55);
  }
}
