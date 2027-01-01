import * as THREE from 'three/webgpu';
import type { Semblante } from '../servidor/charla';
import { FORMAS, prepararBoca } from './boca';
import { ALTO, FRENTE, LADO, type Huesos } from './huesos';
import type { Rostro } from './semblante';

/** Lo que está haciendo quien conversa, y cómo suena su voz en este instante. */
export interface Animo {
  estado: 'libre' | 'escucha' | 'piensa' | 'habla';
  /** De 0 a 1: lo fuerte que suena. */
  fuerza: number;
  /** De -1 (una «i») a 1 (una «u»). */
  redonda: number;
  /** Con qué cara está. */
  cara?: Semblante;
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

/** Quien habla con la boca suelta: lo que la abre como mucho (1 es un centímetro), el volumen que ya cuenta como hablar alto y los segundos que lo recuerda. */
const AMPLIA = 1.25;
const BAJITO = 0.4;
const RECUERDA = 2.5;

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
  /** Lo más fuerte que ha hablado hace poco: la boca se mide con eso, y así habla igual una voz floja que una fuerte. */
  private pico = BAJITO;
  /** De 0 a 1, lo libres que tiene las manos: juntas dentro de las mangas, no gesticula con ellas. */
  libres = 1;
  /** Lo que abre la boca como mucho, si la tiene suelta. */
  abertura = AMPLIA;
  /** La cara que pone, si sabe cambiarla. */
  rostro?: Rostro;

  constructor(
    modelo: THREE.Object3D,
    private readonly huesos: Huesos,
    private readonly suelta = false,
  ) {
    this.caras = prepararBoca(modelo, suelta);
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
  actualizar(dt: number, { estado, fuerza, redonda, cara = 'calma' }: Animo = QUIETO) {
    this.elegir(estado, dt);
    // Las manos llegan más despacio que la cabeza, y todo vuelve al reposo con calma.
    for (const c of CANALES) {
      this.pose[c] = damp(this.pose[c], this.gesto[c] ?? 0, c === 'cejas' ? 7 : /mano|palma|suelta|abre/.test(c) ? 3.2 : 4, dt);
    }
    this.mover(this.pose, fuerza);

    // Se abre deprisa y se cierra algo más despacio, como una boca de verdad.
    const abre = this.suelta ? this.soltar(fuerza, redonda, dt) : fuerza;
    this.abre = damp(this.abre, abre, abre > this.abre ? 32 : this.suelta ? 26 : 20, dt);
    this.redonda = damp(this.redonda, redonda * Math.min(1, fuerza * 3), 14, dt);
    const { rostro } = this;
    if (rostro) rostro.semblante = cara;
    rostro?.actualizar(dt, this.abre, estado === 'habla');
    for (const { morphTargetInfluences: formas } of this.caras) {
      formas![FORMAS.abre] = Math.max(this.abre, rostro?.boca ?? 0);
      if (formas!.length < 2) continue; // Los dientes de abajo.
      formas![FORMAS.redonda] = clamp(this.redonda + (rostro?.redonda ?? 0), -0.5, 1);
      formas![FORMAS.cejas] = this.pose.cejas;
    }
  }

  /** Lo que se abre con esta voz: del todo en las vocales fuertes, menos en la «o» y la «u», y cerrada entre sílabas. */
  private soltar(fuerza: number, redonda: number, dt: number) {
    this.pico = Math.max(fuerza, damp(this.pico, BAJITO, 1 / RECUERDA, dt));
    return this.abertura * (fuerza / this.pico) ** 0.85 * (1 - 0.3 * clamp(redonda, 0, 1));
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
    if (this.rostro) {
      const { baja, ladea, aparta } = this.rostro.cabeza;
      for (const hueso of ['Neck', 'Head']) {
        girar(hueso, LADO, baja / 2);
        girar(hueso, FRENTE, ladea / 2);
        girar(hueso, ALTO, aparta / 2);
      }
    }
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
