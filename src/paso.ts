import * as THREE from 'three/webgpu';
import { attribute, positionGeometry, positionLocal, smoothstep as entre, vec3 } from 'three/tsl';
import { PASEO } from './andar';
import { type Empuje, Faldon } from './empuje';
import { ALTO, FRENTE, LADO, type Huesos } from './huesos';
import { Tunica } from './sentarse';

/** Metros que avanza con dos pasos, al ritmo de `PASEO`. */
const ZANCADA = 1.02;
/** Lo mismo en una escalera: un peldaño por paso, que son de 40 cm. */
const ZANCADA_ESCALERA = 0.8;
/** Cómo pisa cada pie al andar. */
interface Pisar {
  /** Parte de la zancada que pasa en el suelo. */
  pisa: number;
  /** Grados que levanta la punta al posar el talón, y el talón al despegar; y en qué parte de la pisada empieza a despegarlo. */
  punta: number;
  talon: number;
  desde: number;
  /** Lo que el talón sigue subiendo nada más despegar. */
  recoge: number;
  /** Metros que levanta el pie al pasarlo. */
  alza: number;
  /** Parte de la zancada que el cuerpo va por delante del centro de la pisada: el pie se posa cerca y se despega lejos. */
  delantero: number;
}
/** Shen, y cualquiera al correr. */
const CORTO: Pisar = { pisa: 0.62, punta: 15, talon: 34, desde: 0.6, recoge: 13, alza: 0.03, delantero: 0.045 };
/**
 * Quien enseña las piernas. Salen de buscar la rodilla de una persona andando: casi recta al posar el talón, unos 20° al cargar el peso,
 * recta otra vez a medio paso y cerca de 50° al pasar el pie. Con lo de Shen iban siempre a medio doblar, como a hurtadillas.
 */
const LARGO: Pisar = { pisa: 0.58, punta: 23, talon: 46, desde: 0.65, recoge: 22, alza: 0.022, delantero: 0.02 };
/** Lo que baja y recula la cadera al agacharse, en partes de su altura. */
const AGACHA = 0.58;
const RECULA = 0.16;
/** Metros por segundo entre los que pasa de andar a correr, zancadas por segundo corriendo y la parte en que cada pie pisa: con menos de media, vuela. */
const TROTA = [2.7, 3.4] as const;
const PISA_CORRIENDO = 0.36;
/** Lo que crece la zancada, andando, por cada `PASEO` de más. */
const ALARGA = 0.1;
const mezclar = (a: Pisar, b: Pisar, k: number) => Object.fromEntries(Object.entries(a).map(([n, x]) => [n, x + (b[n as keyof Pisar] - x) * k])) as unknown as Pisar;
/** El aire que tiene cada uno al andar y al correr. */
export interface Aire {
  /** Grados que se balancea cada brazo y que lo separa del cuerpo, andando y corriendo. */
  bracea: readonly [number, number];
  abre: readonly [number, number];
  /** Lo largo del paso andando, sobre lo normal, y zancadas por segundo corriendo. */
  paso: number;
  cadencia: number;
  /** Metros que lleva dobladas las rodillas andando y corriendo, y que bota corriendo. */
  dobla: readonly [number, number];
  bota: number;
  /** Metros que recoge el pie por detrás y grados que echa adelante el cuerpo y dobla los codos, corriendo. */
  recoge: number;
  echa: number;
  codos: number;
  /** Grados que se balancea de lado a lado y metros que separa los pies, andando y corriendo. */
  balancea: readonly [number, number];
  separa: readonly [number, number];
  /** Grados que echa atrás los brazos corriendo y lo que cierra las manos, de 0 a 1. */
  hombros: number;
  puno: number;
  porte: Porte;
}
/** Cómo se planta quien espera de pie, para no parecer un maniquí. */
interface Porte {
  /** Metros que carga la cadera hacia un lado (a su izquierda, positivo) y grados que la ladea. */
  carga: number;
  ladea: number;
  /** Metros que adelanta y que separa cada pie, y grados que lo vuelve hacia fuera: izquierdo y derecho. */
  adelanta: readonly [number, number];
  abre: readonly [number, number];
  vuelve: readonly [number, number];
  /** Grados que ladea y que agacha la cabeza, y que deja caer los hombros. */
  cabeza: readonly [number, number];
  hombros: number;
}
export const AIRES: Record<string, Aire> = {
  // Un crío que corre como un mono: agachado, a pasos cortos y muy seguidos, con los brazos sueltos. Andando, solo va ligero.
  douzi: { bracea: [22, 46], abre: [1, 30], paso: 1.06, cadencia: 1.95, dobla: [0.001, 0.125], bota: 0.042, recoge: 0.3, echa: 20, codos: 42, balancea: [2.6, 6.5], separa: [0, 0.035], hombros: 0, puno: 0,
    // El peso en una pierna, la otra algo adelantada y la cabeza ladeada.
    porte: { carga: -0.026, ladea: 2.6, adelanta: [0.1, -0.01], abre: [0.015, -0.02], vuelve: [12, 3], cabeza: [5, 0], hombros: 0 } },
  // Pesado y sin prisa: pisa ancho, a zancadas largas.
  shitou: { bracea: [18, 26], abre: [-1, 11], paso: 1.05, cadencia: 1.34, dobla: [0.001, 0.075], bota: 0.024, recoge: 0.19, echa: 9, codos: 66, balancea: [2.8, 3.6], separa: [0.014, 0.042], hombros: 13, puno: 0.92,
    // Plantado, con los hombros caídos y la vista baja.
    porte: { carga: 0.006, ladea: 0, adelanta: [0.015, -0.015], abre: [0.024, 0.024], vuelve: [7, 7], cabeza: [0, 4.5], hombros: 3.5 } },
};
/** Lo que mide una pierna, con el modelo de pie: de lado, hacia delante y hacia arriba. */
interface Pierna {
  cadera: readonly [number, number];
  rodilla: readonly [number, number];
  /** El tobillo. */
  pie: readonly [number, number];
  /** Del tobillo hasta el talón y hasta donde se dobla la suela. */
  atras: number;
  delante: number;
  /** De la columna a cada cadera, y a cada pie. */
  media: number;
  ancho: number;
  /** Lo que se acercan los pies al centro, de pie y andando. */
  junta: readonly [number, number];
  /** Grados que se vuelven las botas hacia dentro. */
  alFrente: number;
  /** Sin él, anda como Shen: con las manos juntas en las mangas y sin correr. */
  aire?: Aire;
}
/** Shen. Sus botas están hechas con la punta hacia fuera y así andaba como un pato. */
const SHEN: Pierna = { cadera: [-0.015, 0.93], rodilla: [0.019, 0.499], pie: [0.002, 0.067], atras: 0.052, delante: 0.13, media: 0.111, ancho: 0.111, junta: [0.022, 0.066], alFrente: 9 };
/** Dónde pisa, andando, quien lleva los pies a la vista: casi en línea. */
const EN_LINEA = 0.052;

/** Las de cualquier otro, que se le miden al cargar. */
export function medirPierna(huesos: Huesos, cuerpo: THREE.Object3D, aire: Aire): Pierna {
  const de = (nombre: string) => {
    const hueso = huesos.get(nombre)!;
    hueso.updateWorldMatrix(true, false);
    return cuerpo.worldToLocal(hueso.getWorldPosition(new THREE.Vector3()));
  };
  const [cadera, rodilla, pie, dedos] = ['LeftUpLeg', 'LeftLeg', 'LeftFoot', 'LeftToeBase'].map(de) as [THREE.Vector3, THREE.Vector3, THREE.Vector3, THREE.Vector3];
  return {
    cadera: [cadera.z, cadera.y],
    rodilla: [rodilla.z, rodilla.y],
    pie: [pie.z, pie.y],
    atras: 0.056 * cadera.y,
    delante: dedos.z - pie.z,
    media: cadera.x,
    ancho: pie.x,
    junta: [0, pie.x - EN_LINEA],
    alFrente: 0,
    aire,
  };
}
/** A qué altura de la cadera cuelga el faldón de la faja. */
const FAJA = 1.15;
/** Las telas que mueven las piernas, y lo que llevan colgado. */
const TELAS = /^(sayo|meandros|musgo|cosas|canamo|rombos|nubes)$/;
const { degToRad, radToDeg, damp, clamp, smoothstep } = THREE.MathUtils;
/** Lo que se inclina hacia delante un tramo de pierna que baja de `a` a `b`. */
const caida = (a: readonly [number, number], b: readonly [number, number]) => Math.atan2(b[0] - a[0], a[1] - b[1]);

/** Pasos por segundo con que se recoloca sin avanzar, y desde cuántos metros fuera de sitio lo hace. */
const RECOLOCA = 0.95;
const SUELTO = 0.02;
/** Con un pie en el aire a medio pasar: así, al arrancar, ya sale andando. */
const LISTO = 0.81;

interface Pisada {
  /** Dónde queda el tobillo: hacia delante y hacia arriba. */
  z: number;
  y: number;
  /** Grados que levanta el talón; en negativo, la punta. */
  giro: number;
  enSuelo: boolean;
  /** Dónde pisa, sin contar el giro del tobillo, y cuánto lleva por el aire, de 0 a 1. */
  base: number;
  aire?: number;
}

/** La altura del suelo en un punto del palacio. */
type Suelo = (x: number, z: number) => number;
/** Cada cuánto se tantea el suelo bajo la suela, y a partir de qué salto es un peldaño y no una cuesta. */
const TANTEO = 0.09;
const PELDANO = 0.09;
/** Momento del ciclo en que la cadera va más baja y el cuerpo más deprisa: con los dos pies en el suelo. */
const HONDO = 0.045;
/** Metros por segundo a los que, como mucho, sube o baja un pie que cambia de peldaño. */
const ALZADA = 2.6;
/** Y a los que sube o baja la cadera. */
const HUNDE = 0.5;
/** Grados que adelanta la cadera de la pierna que avanza. */
const TUERCE = 4.5;
/** En una escalera, además, la cadera sube cuanto dé la pierna: el cuerpo llega con retraso y se subía en cuclillas. */
const ESTIRA = 0.35;
/** Metros por segundo a los que, como mucho, sube y baja el cuerpo en una escalera: lo justo para no ir a tirones. */
const [SUBE, CAE] = [0.36, 0.48];
/** De lo que la cadera tendría que bajar y subir con las piernas rectas, lo que hace: el resto lo absorben las rodillas. */
const BOTE = 0.62;
/** Lo mismo en quien enseña las piernas, y los metros que le faltan por bajar sin que se note que el pie no llega: con las rodillas siempre dobladas parecía que iba a hurtadillas. */
const BOTE_SUELTO = 0.95;
const CEDE = 0.004;
/** Andando, lo que dobla el codo quien lleva los brazos sueltos, en grados: con el brazo atrás y lo que suma al adelantarlo. */
const CODO = [6, 19] as const;
/** Grados que vuelve la palma hacia el muslo, en el antebrazo y en la muñeca: si mira hacia delante, parece que va pidiendo. */
const PALMA = [24, 12] as const;
/** Grados que dobla cada falange, con la mano suelta: más hacia el meñique. */
const DEDOS = { Index: 13, Middle: 17, Ring: 20, Pinky: 22 };
/** Metros que se adelanta y se atrasa el cuerpo: se frena al posar un pie y se impulsa al despegar el otro. */
const VAIVEN = 0.007;
/** Puntos de medio ciclo en que se mira cuánto hay que bajar. */
const MIRADAS = 12;
/** Lo que se puede adelantar o atrasar un pie para caber entero en su peldaño, y de dónde a dónde llega la suela. */
const ACOMODA = 0.3;
/** Lo que prefiere estirarse antes que poner los dos pies en el mismo peldaño, o saltarse uno. */
const REPITE = 0.25;
const SUELA = [-0.07, 0.2] as const;

/** Dónde se posó un pie, en el palacio, y lo que eso lo aparta de donde le tocaría según el paso. */
class Huella {
  x = 0;
  z = 0;
  gira = 0;
  /** Altura del suelo que pisa, o que va a pisar, y lo que sube por cada metro. */
  alto = 0;
  sube = 0;
  /** La altura con que cuenta la cadera: si el pie va a bajar un peldaño, ya empieza a bajar con él. */
  pesa = 0;
  private meta = { alto: 0, sube: 0 };
  /** Lo que adelanta el pie, sobre donde le tocaría, para caer entero en su peldaño. */
  corre = 0;
  /** Dónde le gusta tenerlo parado, contado desde ese sitio. */
  readonly porte = { x: 0, z: 0, gira: 0 };
  private puesta = false;
  private readonly suelo = { x: 0, z: 0, gira: 0 };
  private readonly salida = { x: 0, z: 0, gira: 0, alto: 0, sube: 0 };

  constructor(private readonly bajo: Suelo) {}

  /** Tantea el suelo a lo largo de la suela. En una escalera, el pie se apoya entero en el peldaño más alto que toca. */
  private tantear(cuerpo: THREE.Object3D, lado: number, delante: number) {
    const [s, c] = [Math.sin(cuerpo.rotation.y), Math.cos(cuerpo.rotation.y)];
    const en = (d: number) => this.bajo(cuerpo.position.x + lado * c + (delante + d) * s, cuerpo.position.z - lado * s + (delante + d) * c);
    const alturas = [-2, -1, 0, 1, 2, 3].map((k) => en(k * TANTEO));
    const salta = alturas.some((h, k) => k > 0 && Math.abs(h - alturas[k - 1]!) > PELDANO);
    if (salta) return { alto: Math.max(en(-0.04), en(0.05), en(0.12)), sube: 0 };
    const sube = (alturas[5]! - alturas[0]!) / (5 * TANTEO);
    return { alto: alturas.reduce((a, b) => a + b) / 6 - sube * TANTEO * 0.5, sube };
  }

  /** Cuánto hay que adelantar el pie para que la suela no quede a caballo entre dos peldaños. */
  private encajar(cuerpo: THREE.Object3D, lado: number, cae: number, otro: number) {
    const [s, c] = [Math.sin(cuerpo.rotation.y), Math.cos(cuerpo.rotation.y)];
    const en = (d: number) => this.bajo(cuerpo.position.x + lado * c + d * s, cuerpo.position.z - lado * s + d * c);
    let [mejor, coste] = [0, Infinity];
    let escalones = false;
    for (let k = -15; k <= 15; k++) {
      const e = (k / 15) * ACOMODA;
      const [talon, punta] = [en(cae + e + SUELA[0]), en(cae + e + SUELA[1])];
      if (Math.abs(talon - punta) >= PELDANO) {
        escalones = true;
        continue;
      }
      const salto = Math.abs((talon + punta) / 2 - otro);
      const cuesta = Math.abs(e) + (salto < PELDANO || salto > PELDANO * 3.5 ? REPITE : 0);
      if (cuesta < coste) [mejor, coste] = [e, cuesta];
    }
    return escalones ? mejor : 0;
  }

  /** `cae`: cuánto más allá se posará, si va por el aire. `lado` y `delante`: el sitio que le tocaría. `aire`: de 0 a 1 mientras va por el aire. `gira`: hacia dónde caerá. */
  seguir(cuerpo: THREE.Object3D, lado: number, delante: number, aire: number | undefined, gira: number, cae: number, otro: number, dt: number) {
    const { x, y, z } = cuerpo.position;
    if (Math.abs(this.alto - y) > 0.8) {
      // Lo han llevado de golpe a otro piso.
      this.alto = this.salida.alto = this.meta.alto = y;
      this.puesta = false;
    }
    const rumbo = cuerpo.rotation.y;
    const [s, c] = [Math.sin(rumbo), Math.cos(rumbo)];
    if (aire !== undefined) {
      if (this.puesta) Object.assign(this.salida, { x: this.x, z: this.z, gira: this.gira, alto: this.alto, sube: this.sube });
      this.puesta = false;
      const queda = 1 - smoothstep(aire, 0, 0.9);
      this.x = this.salida.x * queda + this.porte.x * (1 - queda);
      this.z = this.salida.z * queda + (this.corre + this.porte.z) * (1 - queda);
      this.gira = this.salida.gira * queda + (gira + this.porte.gira) * (1 - queda);
      // Ya se ve dónde va a caer: sube pronto y baja tarde, para no dar en el canto.
      if (aire < 0.6) {
        this.corre = this.encajar(cuerpo, lado, cae, otro);
        this.meta = this.tantear(cuerpo, lado, cae + this.corre);
      }
      const salva = this.meta.alto - this.salida.alto;
      const llega = salva > 0 ? smoothstep(aire, 0, 0.45) : smoothstep(aire, 0.35, 0.98);
      let alto = this.salida.alto + salva * llega + Math.min(0.05, Math.abs(salva) * 0.4) * Math.sin(Math.PI * aire);
      // Por el aire tampoco atraviesa el canto de los peldaños que pasa.
      const debajo = this.tantear(cuerpo, lado + this.x, delante + this.z);
      if (!debajo.sube) alto = Math.max(alto, debajo.alto);
      this.alto += clamp(alto - this.alto, -ALZADA * dt, ALZADA * dt);
      this.sube = this.salida.sube + (this.meta.sube - this.salida.sube) * aire;
      this.pesa = salva < 0 ? Math.min(this.alto, this.salida.alto + salva * smoothstep(aire, -0.1, 0.85)) : this.alto;
      return;
    }
    if (!this.puesta) {
      this.puesta = true;
      const [a, b] = [lado + this.x, delante + this.z];
      Object.assign(this.suelo, { x: x + a * c + b * s, z: z - a * s + b * c, gira: rumbo + this.gira });
      this.meta = this.tantear(cuerpo, a, b);
      this.sube = this.meta.sube;
    }
    this.alto += clamp(this.meta.alto - this.alto, -ALZADA * dt, ALZADA * dt);
    this.pesa = this.alto;
    const [dx, dz] = [this.suelo.x - x, this.suelo.z - z];
    const [ox, oz] = [dx * c - dz * s - lado, dx * s + dz * c - delante];
    const og = Math.atan2(Math.sin(this.suelo.gira - rumbo), Math.cos(this.suelo.gira - rumbo));
    // Más allá no llega la pierna: el pie cede. Si lo han llevado de golpe a otro sitio, vuelve a pisar.
    const lejos = Math.hypot(ox, oz) > 0.6;
    this.x = lejos ? 0 : clamp(ox, -0.22, 0.22);
    this.z = lejos ? 0 : clamp(oz, -0.4, 0.4);
    this.gira = lejos ? 0 : clamp(og, -0.95, 0.95);
    if (lejos) this.puesta = false;
  }

  /** Lo que le falta para estar en su sitio, en metros. */
  get fuera() {
    return Math.hypot(this.x - this.porte.x, this.z - this.porte.z) + Math.abs(this.gira - this.porte.gira) * 0.1;
  }

  /** De pie, lo poco que queda se deshace. */
  soltar(dt: number, cuerpo: THREE.Object3D) {
    this.alto = damp(this.alto, cuerpo.position.y, 8, dt);
    this.pesa = this.alto;
    this.sube = damp(this.sube, 0, 8, dt);
    this.x = damp(this.x, this.porte.x, 3, dt);
    this.z = damp(this.z, this.porte.z, 3, dt);
    this.gira = damp(this.gira, this.porte.gira, 3, dt);
    this.puesta = false;
    Object.assign(this.salida, { x: this.x, z: this.z, gira: this.gira, alto: this.alto, sube: this.sube });
  }
}

/**
 * El andar de quien enseña los pies, con la túnica por la rodilla o con chaqueta corta: primero se decide dónde pisa cada pie, que se
 * queda clavado mientras el cuerpo pasa por encima, y luego se dobla la pierna para que llegue.
 */
export class Paso {
  private fase = 0;
  private cuanto = 0;
  private brio = 0;
  private antes = 0;
  private baja = 0;
  /** De 0, andando, a 1, corriendo; y la parte de la zancada en que pisa. */
  private corre = 0;
  private pisar = CORTO;
  private demas = 0;
  private alto?: number;
  private subiendo = 0;
  private readonly huellas: readonly [Huella, Huella];
  readonly tela: Empuje;
  private readonly faldon?: Faldon;
  /** De 0 a 1, lo que descansa en su porte, parado. */
  private posa = 0;
  /** Lo que ha crecido el modelo: los huesos se mueven en su medida. */
  private readonly escala: number;
  private readonly muslo: number;
  private readonly canilla: number;
  /** La pierna nunca se estira del todo. */
  private readonly larga: number;
  private readonly musloRecto: number;
  private readonly canillaRecta: number;
  /** Lo larga que es la pierna, comparada con la de Shen: los pasos van con ella. */
  private readonly talla: number;

  constructor(
    modelo: THREE.Object3D,
    private readonly huesos: Huesos,
    private readonly cuerpo: THREE.Object3D,
    suelo: Suelo,
    private readonly pierna: Pierna = SHEN,
    /** Lo amplia que es la falda: ver `Empuje`. */
    amplia = 1,
  ) {
    const { cadera: alta, rodilla, pie } = pierna;
    this.muslo = Math.hypot(alta[0] - rodilla[0], alta[1] - rodilla[1]);
    this.canilla = Math.hypot(rodilla[0] - pie[0], rodilla[1] - pie[1]);
    this.larga = (this.muslo + this.canilla) * 0.9985;
    this.musloRecto = caida(alta, rodilla);
    this.canillaRecta = caida(rodilla, pie);
    this.talla = alta[1] / SHEN.cadera[1];
    if (pierna.aire) this.faldon = new Faldon(alta, alta[1] * FAJA, this.muslo);
    this.tela = this.faldon ?? new Tunica(0.24, 0.85, alta[1], amplia);
    this.escala = huesos.get('Hips')!.parent!.getWorldScale(new THREE.Vector3()).y / cuerpo.getWorldScale(new THREE.Vector3()).y;
    this.huellas = [new Huella(suelo), new Huella(suelo)];
    const cadera = huesos.esqueleto.bones.findIndex((b) => /Hips$/.test(b.name));
    const vistos = new Set<THREE.Material>();
    modelo.traverse((o) => {
      if (!(o instanceof THREE.SkinnedMesh)) return;
      const material = o.material as THREE.MeshStandardNodeMaterial;
      if (!TELAS.test(material.name)) return;
      // Las perneras y las mangas son de la misma tela, pero ya siguen a su hueso: solo se empuja lo que cuelga de la cadera.
      const { skinIndex, skinWeight } = o.geometry.attributes;
      const cuelga = new Float32Array(skinIndex.count);
      for (let i = 0; i < cuelga.length; i++) {
        for (let k = 0; k < 4; k++) if (skinIndex.getComponent(i, k) === cadera) cuelga[i] += skinWeight.getComponent(i, k);
      }
      o.geometry.setAttribute('cuelga', new THREE.BufferAttribute(cuelga, 1));
      if (vistos.has(material)) return;
      vistos.add(material);
      let mueve = this.tela.nodo();
      // Sentado, las capas se posan a la misma altura: por los lados y por detrás, la de dentro se mete un poco para que no asome por la de fuera.
      if (this.tela instanceof Tunica && /musgo/.test(material.name)) {
        const p = positionGeometry;
        mueve = mueve.add(vec3(p.x, 0, p.z).mul(-0.25).mul(entre(0.12, 0, p.z)).mul(this.tela.sienta));
      }
      material.positionNode = positionLocal.add(mueve.mul(attribute<'float'>('cuelga', 'float')));
    });
  }

  /** Dónde está un pie en ese momento de la zancada, de 0 (posa el talón) a 1. */
  private pisada(t: number, largo: number, brio: number, escalera: number): Pisada {
    // En un peldaño se posa la suela plana.
    const { corre } = this;
    const { pisa, talon, desde, recoge, alza, delantero } = this.pisar;
    const punta = this.pisar.punta * (1 - escalera) * (1 - 0.6 * corre);
    const abre = (largo * pisa) / 2;
    const enSuelo = t < pisa;
    let z: number;
    let giro: number;
    let y = 0;
    if (enSuelo) {
      const u = t / pisa;
      z = abre * (1 - 2 * u);
      giro = -punta * (1 - smoothstep(u, 0, 0.2)) + talon * smoothstep(u, desde, 1.15) * 1.25;
    } else {
      // Sale con la velocidad del suelo y llega con la mitad, para no dar tirones ni pasarse de largo.
      const u = (t - pisa) / (1 - pisa);
      const m = -largo * (1 - pisa);
      const [u2, u3] = [u * u, u * u * u];
      z = -abre * (2 * u3 - 3 * u2 + 1) + m * (u3 - 2 * u2 + u) + abre * (3 * u2 - 2 * u3) + m * 0.5 * (u3 - u2);
      const despega = talon * smoothstep(1, desde, 1.15) * 1.25;
      giro = despega * (1 - smoothstep(u, 0.02, 0.66)) + recoge * Math.sin(Math.PI * clamp(u / 0.5, 0, 1)) - punta * smoothstep(u, 0.5, 0.95);
      giro += corre * 48 * Math.sin(Math.PI * clamp(u / 0.75, 0, 1));
      y = (alza * Math.sin(Math.PI * u) ** 1.3 + corre * (this.pierna.aire?.recoge ?? 0) * this.talla * Math.sin(Math.PI * u ** 0.75) ** 1.4) * brio;
    }
    giro *= brio;
    z -= delantero * largo * (1 - escalera);
    // Gira sobre la punta o sobre el talón, que son los que tocan.
    const apoyo = giro > 0 ? -this.pierna.delante : this.pierna.atras;
    const [s, c] = [Math.sin(degToRad(giro)), Math.cos(degToRad(giro))];
    return { z: this.pierna.pie[0] + z - apoyo + this.pierna.pie[1] * s + apoyo * c, y: y + this.pierna.pie[1] * c - apoyo * s, giro, enSuelo, base: z, aire: enSuelo ? undefined : (t - pisa) / (1 - pisa) };
  }

  /**
   * Lo que baja la cadera en llano: una onda suave, la más alta que deja llegar a las dos piernas en todo el ciclo.
   * Bajarla solo cuando hacía falta la dejaba caer de golpe y luego quieta arriba: parecía que se paraba a cada paso.
   */
  private onda(largo: number, brio: number, tuerce: number) {
    const faltan: number[] = [];
    for (let k = 0; k < MIRADAS; k++) {
      const t = k / MIRADAS / 2;
      const pie = [this.pisada(t, largo, brio, 0), this.pisada(t + 0.5, largo, brio, 0)];
      faltan.push(
        Math.max(
          ...pie.map((p, i) => {
            if (!p.enSuelo) return 0; // Por el aire da igual que no llegue del todo.
            const z = this.pierna.cadera[0] + this.vaiven(t) * brio + (i ? 1 : -1) * this.pierna.media * Math.sin(degToRad(tuerce * brio * Math.cos(2 * Math.PI * t)));
            return this.pierna.cadera[1] - p.y - Math.sqrt(this.larga ** 2 - (p.z - z) ** 2);
          }),
        ),
      );
    }
    const hondo = ((this.pierna.aire ? BOTE_SUELTO : BOTE) / 2) * (Math.max(...faltan) - Math.min(...faltan));
    const ola = (t: number) => hondo * Math.cos(4 * Math.PI * (t - HONDO));
    const media = Math.max(...faltan.map((f, k) => f - ola(k / MIRADAS / 2))) - (this.pierna.aire ? CEDE : 0);
    const andando = media + ola(this.fase);
    // Corriendo es al revés: baja al pisar, con la rodilla doblada, y vuela entre paso y paso.
    const { aire } = this.pierna;
    if (!aire) return andando;
    return THREE.MathUtils.lerp(andando + aire.dobla[0] * brio, aire.dobla[1] + aire.bota * Math.cos(4 * Math.PI * (this.fase - this.pisar.pisa / 2)), this.corre);
  }

  private vaiven(t: number) {
    return VAIVEN * Math.sin(4 * Math.PI * (t - HONDO));
  }

  /** Metros por segundo, radianes por segundo y, de 0 a 1, si va por una escalera y lo agachado que está. La altura de cada pie la busca él. */
  actualizar(dt: number, rapidez: number, vuelta: number, escalera: number, agachado = 0) {
    this.cuanto = damp(this.cuanto, clamp(rapidez / PASEO, 0, 1.6), 9, dt);
    const c = this.cuanto;
    const { aire } = this.pierna;
    if (aire) this.corre = damp(this.corre, smoothstep(rapidez, ...TROTA) * (1 - escalera), 6, dt);
    const { corre: trote } = this;
    this.pisar = mezclar(aire ? LARGO : CORTO, { ...CORTO, pisa: PISA_CORRIENDO }, trote);
    const { pisa, delantero } = this.pisar;
    // Quien anda ligero alarga el paso: si no, iba a pasitos muy seguidos.
    const ligero = aire ? ALARGA * clamp(rapidez / PASEO - 1.6, 0, 1.6) : 0;
    const andado = ZANCADA * (aire?.paso ?? 1) * this.talla * (Math.max(0.45, Math.sqrt(c)) + ligero);
    const paso = THREE.MathUtils.lerp(THREE.MathUtils.lerp(andado, Math.max(andado, rapidez / (aire?.cadencia ?? 1)), trote), ZANCADA_ESCALERA, escalera);
    const anda = smoothstep(c, 0, 0.35);
    const largo = paso * anda;
    if (aire) {
      const parado = rapidez < 0.02 || (rapidez < this.antes - 1e-5 && c < 0.6);
      this.huellas.forEach(({ porte }, i) => {
        const { adelanta, abre, vuelve } = aire.porte;
        const s = i ? -1 : 1;
        porte.x = parado ? s * abre[i]! * this.talla : 0;
        porte.z = parado ? adelanta[i]! * this.talla : 0;
        porte.gira = parado ? s * degToRad(vuelve[i]!) : 0;
      });
    }
    // Al frenar o al volverse sigue dando pasos hasta tener los dos pies debajo.
    const fuera = Math.max(...this.huellas.map((h) => h.fuera));
    const frena = rapidez < 0.02 || rapidez < this.antes - 1e-5;
    this.antes = rapidez;
    const recoloca = frena && fuera > SUELTO;
    const gira = Math.abs(vuelta) > 0.25;
    const quieto = rapidez < 0.02 && !recoloca && !gira;
    const ritmo = Math.max(rapidez / paso, recoloca ? RECOLOCA * (1 - smoothstep(c, 0.35, 0.85)) : 0, gira ? Math.max(RECOLOCA, Math.abs(vuelta) * 0.85) : 0);
    // En una escalera, el paso se atrasa o se adelanta hasta ir a la par de los peldaños.
    const corre = this.huellas[this.fase > pisa ? 0 : 1].corre;
    if (!quieto) this.fase = (this.fase + ritmo * (1 - clamp(corre * 1.5, -0.3, 0.3) * escalera) * dt) % 1;
    this.brio = damp(this.brio, quieto ? 0 : Math.max(anda, recoloca || gira ? 0.6 : 0), 10, dt);
    const { brio } = this;
    // Los últimos pasos, al parar, ya caen donde se va a quedar: si no, luego resbalan los dos pies.
    const estrecha = aire ? Math.min(brio, smoothstep(c, 0.1, 0.6)) : brio;
    const junta = THREE.MathUtils.lerp(...this.pierna.junta, estrecha) - (aire ? THREE.MathUtils.lerp(...aire.separa, trote) : 0) * estrecha;
    const { y } = this.cuerpo.position;
    if (dt > 0) this.subiendo = damp(this.subiendo, escalera * clamp((y - (this.alto ?? y)) / dt / 0.3, -1, 1), 4, dt);
    const antes = this.alto ?? y;
    this.alto = y;

    const { tela, huesos } = this;
    tela.rezago.value.x = damp(tela.rezago.value.x, clamp(-vuelta * 0.03, -0.05, 0.05), 5, dt);
    tela.rezago.value.y = damp(tela.rezago.value.y, -0.035 * c, 4, dt);
    tela.cuesta.value = 0;
    tela.onda.value.set(this.fase * 4 * Math.PI, 0.007 * brio);
    if (quieto && brio < 0.01) this.fase = this.fase > 0.06 && this.fase < 0.56 ? LISTO - 0.5 : LISTO;
    if (!aire && quieto && brio < 0.01 && fuera < 0.002 && agachado < 0.002) {
      this.baja = this.demas = 0;
      tela.izquierda.value.set(0, 0);
      tela.derecha.value.set(0, 0);
      for (const [nombre, s] of [['Left', 1], ['Right', -1]] as const) {
        const cierra = radToDeg(Math.atan((-s * junta) / (0.925 * this.pierna.cadera[1])));
        huesos.girar(`${nombre}UpLeg`, FRENTE, cierra);
        huesos.girar(`${nombre}Foot`, FRENTE, -cierra);
        huesos.girar(`${nombre}Foot`, ALTO, -s * this.pierna.alFrente);
      }
      return;
    }

    const f = this.fase * 2 * Math.PI;
    // Pasa el peso al pie que pisa y adelanta un poco la cadera de la pierna que avanza.
    const mece = (aire ? THREE.MathUtils.lerp(...aire.balancea, trote) : 0) * Math.sin(f - 0.35) * brio;
    // De pie y sin agacharse, descansa a su manera.
    this.posa = damp(this.posa, quieto ? 1 - agachado : 0, quieto ? 2.5 : 7, dt);
    const { posa } = this;
    const porte = aire?.porte;
    const lado = 0.016 * Math.sin(f - 0.35) * brio + mece * 0.003 + (porte?.carga ?? 0) * this.talla * posa;
    const tuerce = -TUERCE * Math.cos(f) * brio;
    const adelanta = this.vaiven(this.fase) * brio * (1 - escalera);
    const cae = 1.2 * Math.sin(f) * brio + (porte?.ladea ?? 0) * posa;
    const pies = ([1, -1] as const).map((s) => {
      const pie = this.pisada((this.fase + (s > 0 ? 0 : 0.5)) % 1, largo, brio, escalera);
      const huella = this.huellas[s > 0 ? 0 : 1];
      if (quieto) huella.soltar(dt, this.cuerpo);
      else huella.seguir(this.cuerpo, s * (this.pierna.ancho - junta), pie.base, pie.aire, clamp(vuelta * 0.18, -0.35, 0.35), largo * (pisa / 2 - delantero * (1 - escalera)) + ((1 - (pie.aire ?? 1)) * (1 - pisa) * rapidez) / Math.max(ritmo, 0.1), this.huellas[s > 0 ? 1 : 0].alto, dt);
      pie.z += huella.z;
      pie.y += huella.alto - this.cuerpo.position.y;
      const cadera = [this.pierna.cadera[0] + adelanta - s * this.pierna.media * Math.sin(degToRad(tuerce)), this.pierna.cadera[1] + s * this.pierna.media * Math.sin(degToRad(cae))] as const;
      return { s, pie, cadera, huella, pesa: pie.y + huella.pesa - huella.alto };
    });
    // Baja la cadera lo justo para que lleguen los dos pies.
    const faltan = pies.map(({ pie, cadera, pesa }) => cadera[1] - pesa - Math.sqrt(this.larga ** 2 - (pie.z - cadera[0]) ** 2));
    const blando = THREE.MathUtils.lerp(220, 60, escalera);
    const junto = Math.log(Math.exp(faltan[0]! * blando) + Math.exp(faltan[1]! * blando)) / blando;
    const falta = Math.max(-ESTIRA, junto);
    const onda = this.onda(largo, brio, TUERCE);
    // Solo si una huella ha quedado a desmano, al girar o al parar, hace falta bajar más.
    this.demas = damp(this.demas, Math.max(0, Math.max(...faltan) - onda - (aire ? CEDE : 0)), 12, dt);
    // En la escalera se suaviza la altura de verdad, no lo que se aparta de un cuerpo que llega tarde.
    const llano = this.baja + clamp(onda + this.demas - this.baja, -HUNDE * (1 + 2 * trote) * dt, HUNDE * (1 + 2 * trote) * dt);
    const venia = this.baja + y - antes;
    const enEscalera = venia + clamp(damp(venia, falta, 14, dt) - venia, -SUBE * dt, CAE * dt);
    this.baja = THREE.MathUtils.lerp(llano, enEscalera, escalera);
    // En cuclillas, la cadera baja hasta casi sentarse en los talones y se echa atrás.
    const baja = this.baja + AGACHA * this.pierna.cadera[1] * agachado;
    const recula = -RECULA * this.pierna.cadera[1] * agachado;

    const hueso = huesos.get('Hips')!;
    hueso.position.x += lado / this.escala;
    hueso.position.y -= baja / this.escala;
    hueso.position.z += (adelanta + recula) / this.escala;
    huesos.girar('Hips', ALTO, tuerce);
    huesos.girar('Hips', FRENTE, cae);
    huesos.girar('Spine', FRENTE, -cae * 0.8);
    huesos.girar('Spine', ALTO, -tuerce * 0.7);
    huesos.girar('Spine1', ALTO, -tuerce * 0.7);
    // Algo echado hacia delante, y más si sube.
    const echa = (aire?.echa ?? 0) * trote + 2.6 * Math.min(1, c) + 5 * Math.max(0, this.subiendo);
    huesos.girar('Spine', LADO, echa * 0.5);
    huesos.girar('Spine1', LADO, echa * 0.5);
    huesos.girar('Neck', LADO, -echa * 0.6);
    huesos.girar('Head', ALTO, tuerce * 0.4);
    if (aire) {
      const [bracea, abre] = [THREE.MathUtils.lerp(...aire.bracea, trote), THREE.MathUtils.lerp(...aire.abre, trote)];
      // El cuerpo se vence hacia el pie que pisa; la cabeza lo compensa.
      huesos.girar('Spine1', FRENTE, -mece * 0.6);
      huesos.girar('Spine2', FRENTE, -mece * 0.4);
      huesos.girar('Neck', FRENTE, mece * 0.6);
      // Cada brazo va con la pierna contraria, algo por detrás de ella, y el codo se dobla al adelantarse.
      const cuanto = brio * Math.min(1.2, c);
      for (const [nombre, s] of [['Left', 1], ['Right', -1]] as const) {
        const atras = s * Math.cos(f - 0.25);
        // Andando, la mano va tanto por detrás como por delante, y el codo solo se dobla al adelantarla: si no, parece que tantea a oscuras.
        huesos.girar(`${nombre}Arm`, LADO, (bracea * atras + 4 + (2 + aire.hombros) * trote) * cuanto);
        huesos.girar(`${nombre}Arm`, FRENTE, s * abre * brio);
        huesos.girar(`${nombre}ForeArm`, ALTO, -s * PALMA[0] * (1 - trote) * brio);
        huesos.girar(`${nombre}Hand`, ALTO, -s * PALMA[1] * (1 - trote) * brio);
        // La muñeca, floja: al adelantar el brazo, la mano se queda colgando.
        huesos.girar(`${nombre}Hand`, LADO, 7 * (1 - s * Math.cos(f - 0.9)) * (1 - trote) * brio);
        const [suelto, trota] = [CODO[0] + (CODO[1] * (1 - s * Math.cos(f - 0.6))) / 2, bracea * 0.55 * (0.7 - s * Math.cos(f - 0.6))];
        huesos.girar(`${nombre}ForeArm`, LADO, -THREE.MathUtils.lerp(suelto, trota, trote) * cuanto - aire.codos * trote * brio);
        const cierra = aire.puno * trote;
        for (const [dedo, grados] of Object.entries(DEDOS)) for (const n of [1, 2, 3]) huesos.get(`${nombre}Hand${dedo}${n}`)?.rotateX(degToRad(grados * (1.5 - 0.5 * trote) * brio * (1 - cierra)));
        if (cierra > 0.02) huesos.cerrarMano(nombre, cierra * brio);
      }
      // Andando, los hombros giran al revés que la cadera, con los brazos; la cara sigue al frente.
      huesos.girar('Spine2', ALTO, tuerce * THREE.MathUtils.lerp(-0.9, 0.9, trote));
      huesos.girar('Neck', ALTO, tuerce * 0.9 * (1 - trote));
      const { cabeza, hombros } = aire.porte;
      for (const nombre of ['Neck', 'Head']) {
        huesos.girar(nombre, FRENTE, (cabeza[0] / 2) * posa);
        huesos.girar(nombre, LADO, (cabeza[1] / 2) * posa);
      }
      for (const [nombre, s] of [['Left', 1], ['Right', -1]] as const) huesos.girar(`${nombre}Shoulder`, FRENTE, -s * hombros * posa);
    } else {
      // Las manos, juntas, suben y bajan apenas con cada paso.
      for (const brazo of ['LeftArm', 'RightArm']) huesos.girar(brazo, LADO, 0.9 * Math.sin(2 * f + 0.6) * brio);
    }

    for (const { s, pie, cadera, huella } of pies) {
      const nombre = s > 0 ? 'Left' : 'Right';
      const [dz, dy] = [pie.z - cadera[0] - recula, cadera[1] - baja - pie.y];
      const d = Math.min(this.larga, Math.hypot(dz, dy));
      const muslo = Math.atan2(dz, dy) + Math.acos(clamp((this.muslo ** 2 + d ** 2 - this.canilla ** 2) / (2 * this.muslo * d), -1, 1));
      const rodilla = [cadera[0] + recula + this.muslo * Math.sin(muslo), cadera[1] - baja - this.muslo * Math.cos(muslo)] as const;
      const canilla = caida(rodilla, [pie.z, pie.y]);
      const [a, b] = [radToDeg(muslo - this.musloRecto), radToDeg(canilla - this.canillaRecta)];
      const cierra = radToDeg(Math.atan((huella.x - s * junta - lado) / (aire ? Math.max(0.3, dy) : 0.925 * this.pierna.cadera[1])));
      // La pierna no hereda los giros de la cadera. Hacia delante es un giro negativo sobre su lado.
      huesos.girar(`${nombre}UpLeg`, FRENTE, -cae);
      huesos.girar(`${nombre}UpLeg`, ALTO, -tuerce);
      // Si el pie quedó mirando a otro lado, la pierna se tuerce con él.
      const tuerto = radToDeg(huella.gira);
      if (this.faldon) this.faldon.muslos.value.setComponent(s > 0 ? 0 : 1, muslo - this.musloRecto);
      huesos.girar(`${nombre}UpLeg`, ALTO, tuerto * 0.5);
      huesos.girar(`${nombre}UpLeg`, LADO, -a);
      huesos.girar(`${nombre}UpLeg`, FRENTE, cierra);
      huesos.girar(`${nombre}Leg`, LADO, a - b);
      const cuestaPie = -radToDeg(Math.atan(clamp(huella.sube, -0.5, 0.5)));
      huesos.girar(`${nombre}Foot`, LADO, b + pie.giro + cuestaPie);
      huesos.girar(`${nombre}Foot`, FRENTE, -cierra);
      huesos.girar(`${nombre}Foot`, ALTO, tuerto * 0.5 - s * this.pierna.alFrente);
      if (pie.giro > 0 && pie.enSuelo) huesos.girar(`${nombre}ToeBase`, LADO, -pie.giro * 0.9);
      (s > 0 ? tela.izquierda : tela.derecha).value.set(rodilla[0] - this.pierna.rodilla[0], pie.z - this.pierna.pie[0]);
    }
  }
}
