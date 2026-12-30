import * as THREE from 'three/webgpu';
import { step, texture, uniform, uv, vec3 } from 'three/tsl';
import { alcanzar, type Brazo } from './alcance';
import { APUNTES } from './apuntes';
import type { Animo } from './expresion';
import { LADO, type Huesos } from './huesos';

const { clamp, smoothstep } = THREE.MathUtils;
const V = (x: number, y: number, z: number) => new THREE.Vector3(x, y, z);

// Todo en medidas suyas: a su izquierda, sobre el suelo y por delante de él. La mesa mide 0,39 de alto y empieza a 0,35.
/** La tabla (牘): posada, y arrastrada hasta que asoma por el canto (`ASOMA`) para poder cogerla por debajo; y en su mano izquierda, inclinada hacia él. La cabeza, hacia fuera. */
const POSADA = { sitio: V(0.13, 0.403, 0.472), largo: V(0, 0.02, 1).normalize(), cara: V(0, 1, -0.02).normalize() };
/** A su izquierda y girada hacia dentro: centrada, el antebrazo atravesaba el rollo que lleva en el pecho. */
const EN_MANO = { sitio: V(0.095, 0.49, 0.338), largo: V(-0.3, 0.33, 0.89).normalize(), cara: V(0, 0.94, -0.35) };
EN_MANO.cara.addScaledVector(EN_MANO.largo, -EN_MANO.cara.dot(EN_MANO.largo)).normalize();
/** No se queda asomando: al sentarse y al levantarse, las rodillas darían en ella. */
const ASOMA = 0.114;
/** Cómo la coge, contado desde la tabla (a su izquierda, a lo largo y hacia la cara): la palma debajo y el pulgar encima. Es lo mismo posada que en alto. */
const PRESA = { muneca: V(0.105, -0.155, -0.034), dedos: V(-0.86, 0.5, -0.02), pulgar: V(0.5, 0.86, 0.05), yema: V(0.012, -0.065, 0.011) };
/** El pincel: posado con la punta en la piedra y a lo largo de la mesa (en diagonal, el mango salía por el canto), y en la mano. La punta y hacia dónde va el mango. */
const PINCEL_POSADO = { punta: V(-0.125, 0.421, 0.46), hacia: V(0.97, -0.1, -0.12).normalize() };
const PINCEL_ALZADO = V(-0.15, 0.97, -0.2).normalize();
/** Por dónde lo coge, desde la punta. */
const PINZA = 0.068;
/** Para arrimarse o apartarse de rodillas: dónde planta las muñecas, en el canto, y lo que se inclina estando lejos y cerca. */
const APOYADAS = V(0.235, 0.424, 0.32);
const SE_ECHA = { lejos: 34, cerca: 10, tiron: 9 };
/** Desde aquí hacia delante está la mesa: por debajo de esta altura no puede haber mano. */
const TABLERO = { canto: 0.32, libre: 0.43, yemas: 0.4 };
/** La piedra con la tinta. */
const TINTA = V(-0.13, 0.41, 0.455);

/** Tabla de 5 × 23 cm: el ancho de las de cuentas halladas en Liye, y un chi de largo. */
const TABLA = { ancho: 0.06, largo: 0.232, grueso: 0.008 };
/** Lo que escribe en cada tabla (src/apuntes.ts): dos columnas, todas igual de largas. */
const COLUMNAS = 2;
const LETRAS = APUNTES[0].columnas[0].length;
/** Segundos: en cada letra, en mojar el pincel y en coger o dejar las cosas. */
const LETRA = 1.1;
const MOJA = 2.6;
const COGE = 6;
/** Primero la tabla y luego el pincel; al dejarlos, al revés. De cada uno: cuándo sale la mano, cuándo llega, cuándo lo tiene cogido y cuándo está en su sitio. */
const LA_TABLA = [0.22, 0.42, 0.46, 0.68] as const;
/** Antes le pone los dedos encima y la arrastra hacia él. */
const ARRASTRA = [0.01, 0.09, 0.2] as const;
const EL_PINCEL = [0.46, 0.68, 0.75, 1] as const;
/** Lo que descansa al acabar una tabla, antes de coger otra. */
const DESCANSA = 3;

/** De `a` a `c`, pasando cerca de `b`. */
const curva = (a: THREE.Vector3, b: THREE.Vector3, c: THREE.Vector3, t: number) => a.clone().lerp(b, t).lerp(b.clone().lerp(c, t), t);

/** Quien escribe sentado a su mesa: las cosas, lo que hacen sus manos y lo que sale en la tabla. */
export class Escribano {
  /** Las cosas, en el mundo: se quedan en la mesa aunque él se vaya. */
  readonly objeto = new THREE.Group();
  private readonly tabla = new THREE.Group();
  private readonly pincel = new THREE.Group();
  /** Columnas escritas, de 0 a 2. */
  private readonly avance = uniform(0);
  /** De 0, todo en la mesa, a 1, escribiendo. */
  private cuanto = 0;
  /** Por dónde va la tabla que escribe, en segundos. */
  private reloj = 0;
  private descanso = 0;
  /** De 0 a 1, lo que ha dejado de escribir para contestar. */
  private atento = 0;
  /** De 0 a 1, lo que se apoya en la mesa para arrastrarse; y por dónde va: de 0, apartado, a 1, arrimado. */
  private apoya = 0;
  private desliza = 1;
  /** De 0 a 1, lo fuerte que tira en este momento. */
  tira = 0;
  /** De 0 a 1, lo que descansa las manos en los muslos: al sentarse y al levantarse. */
  muslos = 0;
  /** Cuál de sus apuntes está en la tabla: empieza por uno cualquiera y sigue por orden. */
  apunte = Math.floor(Math.random() * APUNTES.length);
  private readonly lienzo = document.createElement('canvas');
  private readonly tinta = new THREE.CanvasTexture(this.lienzo);
  private readonly brazos: Record<'Left' | 'Right', Brazo>;
  private readonly base = new THREE.Quaternion();

  constructor(
    private readonly huesos: Huesos,
    /** Dónde se sienta y hacia dónde mira. */
    private readonly sitio: { x: number; y: number; z: number; giro: number },
  ) {
    const brazo = (lado: 'Left' | 'Right'): Brazo => {
      const h = (n: string) => huesos.get(`${lado}${n}`)!;
      return { s: lado === 'Left' ? 1 : -1, brazo: h('Arm'), antebrazo: h('ForeArm'), mano: h('Hand'), medio: h('HandMiddle1'), indice: h('HandIndex1'), menique: h('HandPinky1') };
    };
    this.brazos = { Left: brazo('Left'), Right: brazo('Right') };
    this.base.setFromAxisAngle(V(0, 1, 0), sitio.giro);
    this.crear();
    this.colocarTabla(0);
    this.colocarPincel(0, this.puntaEnTabla());
  }

  /** Aún tiene algo en las manos: no puede levantarse. */
  get ocupado() {
    return this.cuanto > 0;
  }

  /** De 0 a 1, lo que se lleva las manos. */
  get manos() {
    return smoothstep(this.cuanto, 0, 0.35);
  }

  /** De 0 a 1, lo que tiene las manos en la mesa para arrastrarse. */
  get apoyado() {
    return this.apoya;
  }

  /**
   * Arrimarse de rodillas, de 0 a 1 (apartarse es lo mismo al revés): echa las manos al canto y tira de la mesa. Ya
   * arrimado, las deja ahí: en el regazo no le caben. Devuelve lo que lleva recorrido, de 0 a 1.
   */
  arrastrar(paso: number) {
    this.apoya = smoothstep(paso, 0, 0.42);
    // Dos tirones, con un respiro en medio para volver a cargar el cuerpo.
    const [uno, dos] = [smoothstep(paso, 0.4, 0.66), smoothstep(paso, 0.74, 1)];
    this.desliza = 0.55 * uno + 0.45 * dos;
    this.tira = Math.sin(Math.PI * uno) + Math.sin(Math.PI * dos);
    return this.desliza;
  }

  /** `quiere`: está sentado a su mesa. Antes de la mirada: la cabeza. */
  actualizar(dt: number, quiere: boolean, animo?: Animo) {
    const contesta = animo?.estado === 'habla' || animo?.estado === 'piensa';
    this.atento = THREE.MathUtils.damp(this.atento, contesta ? 1 : 0, 5, dt);
    if (this.descanso > 0) this.descanso -= dt;
    const acabada = this.reloj >= COLUMNAS * (LETRAS * LETRA + MOJA);
    const coge = quiere && this.descanso <= 0 && !acabada;
    this.cuanto = clamp(this.cuanto + (coge ? dt : -dt) / COGE, 0, 1);
    if (this.cuanto === 1 && !contesta) this.reloj += dt;
    // Acabada y ya en la mesa: coge otra, en blanco.
    if (acabada && this.cuanto === 0) {
      this.reloj = 0;
      this.descanso = DESCANSA;
      this.avance.value = 0;
      this.apunte = (this.apunte + 1) % APUNTES.length;
      this.rotular();
    }
    const mira = smoothstep(this.cuanto, 0, 0.22) * (1 - this.atento);
    this.huesos.girar('Spine1', LADO, 5 * mira);
    this.huesos.girar('Spine2', LADO, 6 * mira);
    // La cabeza baja con la columna y sigue un poco cada letra.
    const { letras, moja } = this.momento();
    const sigue = 5 * (letras / LETRAS) + 1.2 * Math.sin(letras * Math.PI * 2) * (moja > 0 ? 0 : 1);
    this.huesos.girar('Neck', LADO, (9 + 0.5 * sigue) * mira);
    this.huesos.girar('Head', LADO, (10 + sigue) * mira);
    // Echado hacia las manos, sin dejar de mirar al frente.
    const echa = this.apoya * (1 - this.manos) * (THREE.MathUtils.lerp(SE_ECHA.lejos, SE_ECHA.cerca, this.desliza) + SE_ECHA.tiron * this.tira);
    this.huesos.girar('Spine', LADO, 0.4 * echa);
    this.huesos.girar('Spine1', LADO, 0.35 * echa);
    this.huesos.girar('Spine2', LADO, 0.25 * echa);
    this.huesos.girar('Neck', LADO, -0.25 * echa);
    this.huesos.girar('Head', LADO, -0.2 * echa);
  }

  /** Con el cuerpo ya en su sitio: la tabla, el pincel y las dos manos. */
  colocar() {
    const punta = this.puntaEnTabla();
    const tabla = this.colocarTabla(smoothstep(this.cuanto, LA_TABLA[2], LA_TABLA[3]));
    const pincel = this.colocarPincel(smoothstep(this.cuanto, EL_PINCEL[2], EL_PINCEL[3]), punta);
    if (this.muslos > 0 && this.apoya < 1) this.descansar();
    if (this.apoya > 0) this.plantar();
    if (this.manos > 0) {
      this.cogerTabla(tabla);
      this.cogerPincel(pincel);
    }
    // Sea cual sea la postura de partida, al pasar de una a otra la mano no atraviesa el tablero: pasa por encima.
    if (this.manos === 0) this.librar('Left');
    this.librar('Right');
  }

  /** La izquierda se retira del canto, se vuelve palma arriba y se mete debajo de lo que asoma; desde ahí, mano y tabla van juntas. */
  private cogerTabla({ sitio, largo, cara }: { sitio: THREE.Vector3; largo: THREE.Vector3; cara: THREE.Vector3 }) {
    const va = smoothstep(this.cuanto, LA_TABLA[0], LA_TABLA[1]);
    const agarra = smoothstep(this.cuanto, LA_TABLA[1], LA_TABLA[2]);
    const toca = smoothstep(this.cuanto, ARRASTRA[0], ARRASTRA[1]);
    // Los dedos, planos sobre la tabla: van con ella.
    const encima = V(sitio.x + 0.02, 0.456, sitio.z - 0.13);
    if (va <= 0) {
      const meta = APOYADAS.clone().lerp(encima, toca);
      meta.y += 0.03 * Math.sin(Math.PI * toca);
      this.llevar('Left', 1, meta, V(0.8, -0.5, -0.4), V(-0.15, -0.06, 1).lerp(V(-0.12, -0.08, 1), toca), V(-1, 0.1, -0.1));
      return;
    }
    const izquierda = cara.clone().cross(largo).normalize();
    const rumbo = (d: THREE.Vector3) => izquierda.clone().multiplyScalar(d.x).addScaledVector(largo, d.y).addScaledVector(cara, d.z);
    const presa = rumbo(PRESA.muneca).add(sitio).addScaledVector(cara, -0.012 * (1 - agarra));
    const alLado = presa.clone().add(V(0.1, -0.015, -0.015));
    // Un arco hacia fuera y hacia él, y luego de lado, por debajo.
    const arco = clamp(va / 0.68, 0, 1);
    const entra = smoothstep(va, 0.6, 1);
    const meta = curva(encima, V(0.33, 0.49, 0.12), alLado, arco).lerp(presa, entra);
    const gira = smoothstep(va, 0.08, 0.7);
    const dedos = V(-0.12, -0.08, 1).lerp(rumbo(PRESA.dedos), gira);
    const pulgar = curva(V(-1, 0.1, -0.1), V(-0.2, 1.3, 0.2), rumbo(PRESA.pulgar), gira);
    this.llevar('Left', 1, meta, V(0.8, -0.5 - 0.15 * gira, -0.4 + 0.08 * gira), dedos, pulgar);
    this.huesos.cerrarMano('Left', -0.16 * gira);
    this.pulgarA('Left', rumbo(PRESA.yema).add(sitio).addScaledVector(cara, 0.03 * (1 - agarra)), gira);
  }

  /** La derecha baja sobre el pincel con la palma hacia la mesa, lo pinza con las yemas y gira la muñeca: el pincel gira con ella. */
  private cogerPincel({ punta, hacia }: { punta: THREE.Vector3; hacia: THREE.Vector3 }) {
    const va = smoothstep(this.cuanto, EL_PINCEL[0], EL_PINCEL[1]);
    const agarra = smoothstep(this.cuanto, EL_PINCEL[1], EL_PINCEL[2]);
    const trae = smoothstep(this.cuanto, EL_PINCEL[2], EL_PINCEL[3]);
    if (va <= 0) return;
    const coge = punta.clone().addScaledVector(hacia, PINZA);
    const dedos = V(0.5, -0.02, 0.86).lerp(V(0.45, -0.15, 0.88), trae).normalize();
    const pulgar = hacia.clone().add(V(0.4, 0, 0.2).multiplyScalar(trae));
    pulgar.addScaledVector(dedos, -pulgar.dot(dedos)).normalize();
    const palma = pulgar.clone().cross(dedos);
    // Llega con la mano algo abierta y por encima.
    const presa = coge.clone().addScaledVector(dedos, -0.13).addScaledVector(palma, -0.04 - 0.02 * (1 - agarra));
    const cierra = 0.2 + 0.22 * agarra;
    const planta = V(-APOYADAS.x, APOYADAS.y, APOYADAS.z);
    const llevar = (a: THREE.Vector3) =>
      this.llevar('Right', 1, curva(planta, V(-0.24, 0.52, 0.3), a, va), V(-0.8, -0.65, -0.35), V(0.15, -0.06, 1).lerp(dedos, va), V(1, 0.1, -0.1).lerp(pulgar, va));
    llevar(presa);
    this.huesos.cerrarMano('Right', cierra * va);
    // Con los dedos ya doblados se ve dónde han quedado las yemas, y se corrige para que den justo en el pincel.
    const yemas = this.yema('Right', 'Index').add(this.yema('Right', 'Middle')).multiplyScalar(0.5);
    const cae = coge.clone().addScaledVector(dedos, 0.009).addScaledVector(palma, -0.014 * (1 - agarra)).sub(yemas);
    if (va === 1) llevar(presa.add(cae));
    else llevar(presa.addScaledVector(cae, va));
    this.pulgarA('Right', coge.clone().addScaledVector(dedos, -0.008), va * (0.4 + 0.6 * agarra));
  }

  /** La yema de un dedo, en medidas suyas. `pasa`: cuánto sigue el dedo tras su último hueso. */
  private yema(lado: 'Left' | 'Right', dedo: string, pasa = 0.6) {
    const en = (n: number) => this.huesos.get(`${lado}Hand${dedo}${n}`)!.getWorldPosition(new THREE.Vector3());
    const ultimo = en(3);
    return this.enSuyo(ultimo.clone().addScaledVector(ultimo.clone().sub(en(2)), pasa));
  }

  /** Lleva la yema del pulgar hacia un sitio, en medidas suyas. */
  private pulgarA(lado: 'Left' | 'Right', sitio: THREE.Vector3, k: number) {
    if (k <= 0) return;
    const meta = this.enMundo(sitio);
    const [a, b, c] = [1, 2, 3].map((n) => this.huesos.get(`${lado}HandThumb${n}`)!) as [THREE.Object3D, THREE.Object3D, THREE.Object3D];
    const en = (h: THREE.Object3D) => h.getWorldPosition(new THREE.Vector3());
    for (const [hueso, sigue] of [[a, b], [b, c]] as const) {
      hueso.updateWorldMatrix(true, true);
      const desde = en(sigue).sub(en(hueso)).normalize();
      const giro = new THREE.Quaternion().setFromUnitVectors(desde, meta.clone().sub(en(hueso)).normalize());
      const padre = hueso.parent!.getWorldQuaternion(new THREE.Quaternion());
      const suyo = hueso.quaternion.clone().premultiply(padre.clone().invert().multiply(giro).multiply(padre));
      hueso.quaternion.slerp(suyo, k);
      hueso.updateWorldMatrix(false, true);
    }
  }

  /** Las palmas en los muslos, con los dedos hacia la rodilla. */
  private descansar() {
    const en = (n: string) => this.huesos.get(n)!.getWorldPosition(new THREE.Vector3());
    const frente = this.rumbo(V(0, 0, 1));
    for (const [lado, s] of [['Left', 1], ['Right', -1]] as const) {
      const cadera = en(`${lado}UpLeg`);
      const muslo = en(`${lado}Leg`).sub(cadera);
      const largo = muslo.clone().normalize();
      const encima = V(0, 1, 0).addScaledVector(frente, 0.5);
      encima.addScaledVector(largo, -encima.dot(largo)).normalize();
      const meta = cadera.addScaledVector(muslo, 0.45).addScaledVector(encima, 0.125).add(this.rumbo(V(s, 0, 0)).multiplyScalar(0.03));
      alcanzar(this.brazos[lado], this.muslos, meta, this.rumbo(V(s * 0.9, -0.2, -0.5)), largo.clone().add(this.rumbo(V(-s * 0.25, 0, 0))), this.rumbo(V(-s, 0.15, 0)));
      this.huesos.cerrarMano(lado, 0.12 * this.muslos * (1 - this.apoya));
    }
  }

  /** Las palmas en el canto. Quietas en la mesa: es él quien se mueve. */
  private plantar() {
    const t = this.apoya;
    for (const [lado, s] of [['Left', 1], ['Right', -1]] as const) {
      // De donde estén suben junto al cuerpo y bajan sobre el canto: derechas, lo atravesaban.
      const desde = this.brazos[lado].mano.getWorldPosition(new THREE.Vector3());
      const arriba = this.enMundo(V(s * 0.17, 0.56, THREE.MathUtils.lerp(-0.05, 0.2, this.desliza)));
      const meta = desde.lerp(arriba, t).lerp(arriba.clone().lerp(this.enMundo(V(s * APOYADAS.x, APOYADAS.y, APOYADAS.z)), t), t);
      alcanzar(this.brazos[lado], smoothstep(t, 0, 0.3), meta, this.rumbo(V(s * 0.8, -0.5, -0.4)), this.rumbo(V(-s * 0.15, -0.06, 1)), this.rumbo(V(-s, 0.1, -0.1)));
      // Bien abierta: con los dedos doblados, las yemas entraban en la mesa.
      this.huesos.cerrarMano(lado, -0.2 * t * (lado === 'Left' ? 1 - smoothstep(this.cuanto, LA_TABLA[0], LA_TABLA[1]) : 1 - smoothstep(this.cuanto, EL_PINCEL[0], EL_PINCEL[1])));
    }
  }

  private librar(lado: 'Left' | 'Right') {
    const { brazo, antebrazo, mano, medio, indice, menique } = this.brazos[lado];
    mano.updateWorldMatrix(true, true);
    const en = (h: THREE.Object3D) => h.getWorldPosition(new THREE.Vector3());
    const muneca = en(mano);
    const dedos = en(medio).sub(muneca);
    const punta = muneca.clone().addScaledVector(dedos, 2.1);
    const [suya, lejos] = [this.enSuyo(muneca), this.enSuyo(punta)];
    let falta = Math.max(0, TABLERO.libre - Math.min(suya.y, lejos.y)) * smoothstep(Math.max(suya.z, lejos.z), TABLERO.canto - 0.05, TABLERO.canto);
    // Y las yemas, una a una: según cómo estén doblados los dedos, bajan más que la mano.
    for (const dedo of ['Index', 'Middle', 'Ring', 'Pinky']) {
      const yema = this.yema(lado, dedo, 0.9);
      falta = Math.max(falta, (TABLERO.yemas - yema.y) * smoothstep(yema.z, TABLERO.canto, TABLERO.canto + 0.03));
    }
    if (falta <= 0) return;
    // El codo, hacia donde ya iba: sin saltos.
    alcanzar(this.brazos[lado], 1, muneca.setY(muneca.y + falta), en(antebrazo).sub(en(brazo)), dedos, en(indice).sub(en(menique)));
  }

  private llevar(lado: 'Left' | 'Right', k: number, meta: THREE.Vector3, fuera: THREE.Vector3, dedos: THREE.Vector3, pulgar: THREE.Vector3) {
    alcanzar(this.brazos[lado], k, this.enMundo(meta), this.rumbo(fuera), this.rumbo(dedos), this.rumbo(pulgar));
  }

  private enMundo(p: THREE.Vector3) {
    return p.clone().applyQuaternion(this.base).add(this.sitio);
  }

  private enSuyo(p: THREE.Vector3) {
    return p.clone().sub(this.sitio).applyQuaternion(this.base.clone().invert());
  }

  private rumbo(d: THREE.Vector3) {
    return d.clone().normalize().applyQuaternion(this.base);
  }

  /** Por dónde va: la columna, las letras hechas en ella y, si está mojando el pincel, de 0 a 1. Moja antes de cada columna. */
  private momento() {
    const columna = Math.min(COLUMNAS - 1, Math.floor(this.reloj / (LETRAS * LETRA + MOJA)));
    const t = this.reloj - columna * (LETRAS * LETRA + MOJA);
    return { columna, letras: clamp((t - MOJA) / LETRA, 0, LETRAS), moja: t < MOJA ? t / MOJA : 0 };
  }

  /** Dónde tiene que estar la punta del pincel cuando los tiene en las manos. */
  private puntaEnTabla() {
    const { columna, letras, moja } = this.momento();
    this.avance.value = columna + letras / LETRAS;
    const { sitio, largo, cara } = EN_MANO;
    const derecha = largo.clone().cross(cara);
    const en = (col: number, n: number) =>
      sitio.clone().addScaledVector(derecha, col ? -0.012 : 0.012).addScaledVector(largo, TABLA.largo * (0.46 - (0.92 * n) / LETRAS)).addScaledVector(cara, TABLA.grueso / 2 + 0.001);
    // Va a la tinta y vuelve al principio de la columna.
    if (moja > 0) {
      const va = smoothstep(moja, 0, 0.35) * (1 - smoothstep(moja, 0.65, 1));
      const punta = moja < 0.5 && columna > 0 ? en(columna - 1, LETRAS) : en(columna, 0);
      punta.lerp(TINTA, va).y += 0.05 * Math.sin(Math.PI * va);
      // Escurre el pincel en el borde.
      punta.x += 0.008 * Math.sin(moja * 30) * smoothstep(va, 0.9, 1);
      return punta;
    }
    const punta = en(columna, letras);
    const escribe = letras < LETRAS && this.reloj > 0 ? 1 : 0;
    // Cada letra, cuatro trazos: de lado, hacia abajo…, levantando la punta entre uno y otro, y más entre letra y letra.
    const n = (letras % 1) * 4;
    const trazo = smoothstep(n % 1, 0.1, 0.8) - 0.5;
    const tumbado = Math.floor(n) % 2 === 0;
    const amplio = escribe * Math.sin(Math.PI * Math.min(1, (letras % 1) * 8, (1 - (letras % 1)) * 8) * 0.5);
    punta.addScaledVector(derecha, amplio * (tumbado ? 0.016 * trazo : 0.004)).addScaledVector(largo, amplio * (tumbado ? 0.004 : -0.018 * trazo));
    const alza = 0.006 * Math.max(0, Math.cos((n % 1) * Math.PI * 2)) ** 2 + 0.014 * Math.max(0, Math.cos(letras * Math.PI * 2)) ** 8;
    return punta.addScaledVector(cara, escribe * alza + 0.035 * this.atento);
  }

  /** Pone la tabla entre la mesa (0) y la mano (1), y dice dónde ha quedado, en medidas suyas. */
  private colocarTabla(k: number) {
    const sitio = POSADA.sitio.clone();
    sitio.z -= ASOMA * smoothstep(this.cuanto, ARRASTRA[1], ARRASTRA[2]);
    sitio.lerp(EN_MANO.sitio, k);
    sitio.y += 0.02 * Math.sin(Math.PI * k);
    // Espera a un lado hasta que el pincel está en alto: si no, el mango la atravesaba al subir.
    sitio.x += 0.05 * k * (1 - smoothstep(this.cuanto, 0.86, 1));
    const largo = POSADA.largo.clone().lerp(EN_MANO.largo, k).normalize();
    const cara = POSADA.cara.clone().lerp(EN_MANO.cara, k).normalize();
    this.tabla.quaternion.setFromRotationMatrix(new THREE.Matrix4().makeBasis(this.rumbo(largo.clone().cross(cara)), this.rumbo(largo), this.rumbo(cara)));
    this.tabla.position.copy(this.enMundo(sitio));
    return { sitio, largo, cara };
  }

  /** Lo mismo con el pincel. */
  private colocarPincel(k: number, escribiendo: THREE.Vector3) {
    const punta = PINCEL_POSADO.punta.clone().lerp(escribiendo, k);
    punta.y += 0.045 * Math.sin(Math.PI * k);
    const hacia = PINCEL_POSADO.hacia.clone().lerp(PINCEL_ALZADO, k).normalize();
    this.pincel.quaternion.setFromUnitVectors(V(0, 1, 0), this.rumbo(hacia));
    this.pincel.position.copy(this.enMundo(punta));
    return { punta, hacia };
  }

  /** Pinta en la tinta el apunte de ahora: sale a la vista según lo va escribiendo. */
  private rotular() {
    const c = this.lienzo.getContext('2d')!;
    c.clearRect(0, 0, this.lienzo.width, this.lienzo.height);
    c.font = '50px "Kaiti SC", "KaiTi", "Songti SC", serif';
    c.textAlign = 'center';
    c.textBaseline = 'middle';
    APUNTES[this.apunte]!.columnas.forEach((columna, n) => [...columna].forEach((letra, i) => c.fillText(letra, n ? 34 : 94, 36 + i * 72)));
    this.tinta.needsUpdate = true;
  }

  private crear() {
    const mate = (color: number, rugosidad: number) => new THREE.MeshStandardNodeMaterial({ color, roughness: rugosidad });
    const madera = mate(0xb98d55, 0.6);
    this.tabla.add(new THREE.Mesh(new THREE.BoxGeometry(TABLA.ancho, TABLA.largo, TABLA.grueso), madera));

    [this.lienzo.width, this.lienzo.height] = [128, 576];
    this.rotular();
    const escrito = mate(0x120c08, 0.5);
    escrito.transparent = true;
    escrito.depthWrite = false;
    escrito.colorNode = vec3(0.006, 0.004, 0.003);
    escrito.opacityNode = texture(this.tinta).a;
    // La columna de la derecha primero, y cada una de arriba abajo.
    escrito.maskNode = uv().y.oneMinus().lessThan(this.avance.sub(step(uv().x, 0.5)));
    const cara = new THREE.Mesh(new THREE.PlaneGeometry(TABLA.ancho, TABLA.largo), escrito);
    cara.position.z = TABLA.grueso / 2 + 0.0006;
    this.tabla.add(cara);

    const mango = new THREE.Mesh(new THREE.CylinderGeometry(0.0055, 0.0055, 0.19, 8), mate(0x3a0d08, 0.3));
    mango.position.y = 0.12;
    const pelo = new THREE.Mesh(new THREE.ConeGeometry(0.0065, 0.028, 8), mate(0x0c0908, 0.5));
    pelo.position.y = 0.014;
    pelo.rotation.x = Math.PI;
    this.pincel.add(mango, pelo);

    const piedra = new THREE.Mesh(new THREE.CylinderGeometry(0.042, 0.046, 0.016, 20), mate(0x17191b, 0.45));
    piedra.position.copy(this.enMundo(V(TINTA.x, 0.398, TINTA.z)));
    this.objeto.add(this.tabla, this.pincel, piedra);
  }
}
