import * as THREE from 'three/webgpu';
import { Acostada } from './acostada';
import { Arrastre } from './arrastre';
import { alturaSuelo, desplazar, ESCALON, type Bloque } from './colisiones';
import { leerMovimiento } from './entrada';
import { Figura, FRENA } from './figura';
import { Ambiente, type Luces } from './luz';
import { archivo } from './carga';
import { cargarModelo } from './modelos';
import { medir } from './registro';
import { Colgante, MANGAS, PELO } from './melena';
import { Parpadeo } from './parpadeo';
import { Sentada } from './sentada';

const ANDAR = 2.2;
const DEPRISA = 6.2;
/** A la que se animó la carrera: más deprisa, la zancada se acelera con ella. */
const CARRERA = 4.5;
/** La del paso con que se animó el andar. */
const PASEO = 1.65;
const RADIO = 0.3;
const GRAVEDAD = 12;
/** Segundos que tarda en sentarse y en levantarse, y lo que se deja para llegar al sitio: si algo estorba, se sienta donde pueda. */
const SE_SIENTA = 1.9;
const SE_LEVANTA = 1.5;
const LLEGA = 4;
/** Lo que tarda en tumbarse desde el borde de la cama, en incorporarse, y en cerrar los ojos y abrirlos; con prisa, si quien juega la mueve, tantas veces menos. */
const SE_TUMBA = 4;
const SE_INCORPORA = 3.6;
const CIERRA = 1.6;
const ABRE = 1.1;
const PRISA = 2.5;
/** Lo que se pisan sentarse y tumbarse: si no, en el borde se queda parada. */
const ENLAZA = 0.16;
/** Lo que baja la cabeza, sentada. */
const MAS_BAJA = 0.54;
/** Lo mismo, en el borde de la cama. */
const MAS_BAJA_CAMA = 0.376;

/** Dónde se sienta, y hacia dónde mira sentada. */
export interface Asiento {
  x: number;
  z: number;
  rumbo: number;
  /** Es el de la cítara. */
  toca?: boolean;
  /** Es el borde de su cama: después se tumba. */
  cama?: boolean;
}

/** La protagonista. El origen del grupo está en los pies y mira hacia +Z. */
export class Jugadora {
  readonly grupo = new THREE.Group();
  readonly lista: Promise<void>;
  /** Lo que se ve; se separa del grupo para suavizar los escalones. */
  private readonly modelo = new THREE.Group();
  private figura?: Figura;
  /** La melena y las mangas, que se mueven con inercia. */
  private colgantes: Colgante[] = [];
  /** El ruedo de la falda, que barre el suelo. */
  private arrastre?: Arrastre;
  private parpadeo?: Parpadeo;
  private claridad = 1;
  private readonly ambiente: Ambiente;
  private mezclador?: THREE.AnimationMixer;
  private readonly acciones = new Map<string, THREE.AnimationAction>();
  /** Lo que pesan andar (sobre el reposo) y correr (sobre andar), y por dónde va el paso, de 0 a 1: el mismo en los dos, o al mezclarlos las piernas se anulan. */
  private anda = 0;
  private corre = 0;
  private fase = 0;
  private caida = 0;
  private sentada?: Sentada;
  private acostada?: Acostada;
  /** Está en la cama, o sentándose en ella, y de 0, en el borde, a 1, tumbada; y lo cerrados que tiene los ojos. */
  private enLaCama = false;
  private tumba = 0;
  private ojos = 0;
  /** Dónde está sentada o va a sentarse, lo que lleva yendo, y de 0, de pie, a 1, sentada. */
  private asiento?: Asiento;
  private yendo = 0;
  private baja = 0;
  private readonly vista = new THREE.Vector3();
  private readonly velocidad = new THREE.Vector3();
  private readonly pedida = new THREE.Vector3();
  private readonly rumbo = new THREE.Vector3();

  constructor(
    private readonly bloques: readonly Bloque[],
    luces: Luces,
  ) {
    this.ambiente = new Ambiente(luces.fotos);
    this.grupo.add(this.modelo);
    this.lista = this.cargar();
  }

  private async cargar() {
    const caidas = Promise.all([archivo('yun-sentada.bin'), archivo('yun-cama.bin')]);
    caidas.catch(() => {}); // Si falla, se dice al esperarlas.
    const { scene, animations } = await cargarModelo('yun.glb');
    const [sentada, cama] = await Promise.all((await caidas).map((r) => r.arrayBuffer()));
    await medir('Preparar a yun', () => this.montar(scene, animations, sentada!, cama!));
  }

  private montar(scene: THREE.Group, animations: THREE.AnimationClip[], sentada: ArrayBuffer, cama: ArrayBuffer) {
    this.figura = new Figura(scene, this.ambiente, true);
    this.parpadeo = new Parpadeo(scene);
    this.mezclador = new THREE.AnimationMixer(scene);
    for (const clip of animations) {
      clip.tracks = clip.tracks.filter((pista) => !/(Melena|Coleta|Manga(Left|Right)|Arrastre)\d/.test(pista.name)); // Esas las mueve la inercia.
      const accion = this.mezclador.clipAction(clip);
      accion.play().setEffectiveWeight(clip.name === 'Reposo' ? 1 : 0);
      this.acciones.set(clip.name, accion);
    }
    this.modelo.add(scene);
    this.arrastre = new Arrastre(scene);
    this.colgantes = [...PELO, ...MANGAS].map((caida) => new Colgante(scene, caida));
    // Un vistazo a la postura en que se cosió la ropa, para aprender cómo cuelga cada cosa.
    const [reposo, vestirse] = [this.acciones.get('Reposo'), this.acciones.get('Vestirse')];
    reposo?.setEffectiveWeight(0);
    vestirse?.setEffectiveWeight(1);
    this.mezclador.update(0);
    for (const colgante of this.colgantes) colgante.actualizar(1 / 60);
    this.sentada = new Sentada(scene, sentada);
    this.acostada = new Acostada(scene, cama);
    vestirse?.stop();
    reposo?.setEffectiveWeight(1);
  }

  /** Va andando o corriendo porque lo pide quien juega. */
  get enMarcha() {
    return this.pedida.lengthSq() > 0;
  }

  /** Está sentada, o sentándose, o levantándose. */
  get enElSuelo() {
    return !!this.asiento || this.baja > 0;
  }

  /** Sentada ante la cítara, o casi. */
  get anteLaCitara() {
    return !!this.asiento?.toca && this.baja > 0.5;
  }

  /** En la cama o a medio sentarse en ella: la cámara la mira de frente. */
  get acostandose() {
    return this.enLaCama && (this.tumba > 0 || this.baja > (this.asiento ? 0 : 0.8));
  }

  /** Va a acostarse o está acostada, y no se ha arrepentido. */
  get enLoDeDormir() {
    return !!this.asiento?.cama;
  }

  /** Tumbada y con los ojos cerrados. */
  get dormida() {
    return this.ojos >= 1;
  }

  /** Lo que mira la cámara: su sitio, más bajo si está sentada. */
  get mirada() {
    return this.vista.copy(this.grupo.position).setY(this.grupo.position.y - MAS_BAJA * this.bajada);
  }

  private get bajada() {
    return THREE.MathUtils.smootherstep(this.baja, 0, 1);
  }

  /** Va hasta allí y se sienta. Se levanta en cuanto quien juega la mueve. */
  sentarse(asiento: Asiento) {
    this.asiento = asiento;
    this.enLaCama = !!asiento.cama;
    this.yendo = 0;
  }

  /** Ya dormida, sin que se la vea acostarse. */
  tumbar(asiento: Asiento) {
    this.sentarse(asiento);
    this.grupo.position.set(asiento.x, this.grupo.position.y, asiento.z);
    this.grupo.rotation.y = asiento.rumbo;
    this.velocidad.setScalar(0);
    this.anda = this.corre = 0;
    this.baja = this.tumba = this.ojos = 1;
    for (const colgante of this.colgantes) colgante.recolocar();
  }

  /** `deGolpe`: sin que se vea, como al amanecer. */
  levantarse(deGolpe = false) {
    this.asiento = undefined;
    if (deGolpe) this.baja = this.tumba = this.ojos = 0;
  }

  get rapidez() {
    return this.velocidad.length();
  }

  /** `interlocutor`: con quién habla; parada, se vuelve hacia él. */
  actualizar(giroCamara: number, dt: number, interlocutor?: THREE.Vector3) {
    const { lado, frente, deprisa } = leerMovimiento();
    const sen = Math.sin(giroCamara);
    const cos = Math.cos(giroCamara);
    this.pedida
      .set(lado * cos - frente * sen, 0, -lado * sen - frente * cos)
      .clampLength(0, 1)
      .multiplyScalar(deprisa ? DEPRISA : ANDAR);
    const mirar = this.acomodarse(dt);

    this.velocidad.lerp(this.pedida, 1 - Math.exp(-12 * dt));
    const posicion = this.grupo.position;
    const alturaPrevia = posicion.y;
    desplazar(this.bloques, posicion, this.velocidad.x * dt, this.velocidad.z * dt, RADIO);
    this.apoyar(alturaPrevia, dt);
    this.animar(dt);

    const hacia = mirar ?? (this.enMarcha ? this.pedida : this.baja > 0 ? undefined : interlocutor && this.rumbo.subVectors(interlocutor, posicion));
    if (hacia) {
      const rumbo = Math.atan2(hacia.x, hacia.z);
      const actual = this.grupo.rotation.y;
      // Diferencia llevada a [-π, π] para girar siempre por el lado corto.
      const diferencia = Math.atan2(Math.sin(rumbo - actual), Math.cos(rumbo - actual));
      this.grupo.rotation.y = actual + diferencia * (1 - Math.exp((this.enMarcha ? -10 : -4) * dt));
    }
    for (const colgante of this.colgantes) colgante.actualizar(dt);
    this.arrastre?.actualizar(this.bajada);
    this.figura?.pisar(this.bajada, this.enLaCama && this.tumba < 0.1 ? MAS_BAJA_CAMA * this.bajada : undefined);
    if (this.parpadeo) this.parpadeo.entorna = THREE.MathUtils.smoothstep(this.ojos, 0, 1);
    this.parpadeo?.actualizar(dt);
  }

  /** Lleva a quien va a sentarse a su sitio y la sienta; si quien juega la mueve, primero se levanta. Devuelve hacia dónde se vuelve. */
  private acomodarse(dt: number) {
    if (this.pedida.lengthSq() > 0) this.asiento = undefined;
    const sitio = this.asiento;
    if (!sitio) {
      const prisa = this.enLaCama && this.pedida.lengthSq() > 0 ? PRISA * dt : dt;
      this.ojos = Math.max(0, this.ojos - prisa / ABRE);
      if (this.ojos < 0.4) this.tumba = Math.max(0, this.tumba - prisa / SE_INCORPORA);
      if (this.tumba < ENLAZA) this.baja = Math.max(0, this.baja - prisa / SE_LEVANTA);
      if (this.baja > 0) this.pedida.setScalar(0);
      else this.enLaCama = false;
      return undefined;
    }
    const { position, rotation } = this.grupo;
    const mira = this.rumbo.set(Math.sin(sitio.rumbo), 0, Math.cos(sitio.rumbo));
    const [dx, dz] = [sitio.x - position.x, sitio.z - position.z];
    const falta = Math.hypot(dx, dz);
    this.yendo += dt;
    if (this.baja === 0 && falta > 0.05 && this.yendo < LLEGA) {
      // Más despacio según llega, para no pasarse.
      this.pedida.set(dx, 0, dz).multiplyScalar(Math.min(1.1, falta * 4 + 0.15) / falta);
      return falta > 0.3 ? this.pedida : mira;
    }
    position.x += dx * Math.min(1, 6 * dt);
    position.z += dz * Math.min(1, 6 * dt);
    const gira = Math.abs(Math.atan2(Math.sin(sitio.rumbo - rotation.y), Math.cos(sitio.rumbo - rotation.y)));
    if (this.baja > 0 || (gira < 0.06 && this.anda < 0.05)) this.baja = Math.min(1, this.baja + dt / SE_SIENTA);
    if (sitio.cama && this.baja > 1 - ENLAZA) this.tumba = Math.min(1, this.tumba + dt / SE_TUMBA);
    if (this.tumba > 0.9) this.ojos = Math.min(1, this.ojos + dt / CIERRA);
    return mira;
  }

  /** Mezcla reposo, andar y correr según la velocidad. */
  private animar(dt: number) {
    if (!this.mezclador) return;
    const { clamp, damp, lerp, smoothstep } = THREE.MathUtils;
    const rapidez = this.velocidad.length();
    if (this.anda < 0.03) this.fase = 0; // Arranca con los pies juntos.
    // Más despacio que la velocidad: si no, los brazos pasan de recogidos a la carrera en un tirón.
    const andar = (this.anda = damp(this.anda, smoothstep(rapidez, 0, ANDAR * 0.7), 9, dt));
    const correr = (this.corre = damp(this.corre, smoothstep(rapidez, ANDAR, DEPRISA), 7, dt));
    this.acciones.get('Reposo')?.setEffectiveWeight(1 - andar);
    const pasos = [
      { accion: this.acciones.get('Andar'), peso: andar * (1 - correr), ritmo: clamp(rapidez / PASEO, 0.5, 1.3) },
      { accion: this.acciones.get('Correr'), peso: andar * correr, ritmo: clamp(rapidez / CARRERA, 0.8, 1.3) },
    ] as const;
    const [a, c] = pasos.map(({ accion, ritmo }) => (accion ? ritmo / accion.getClip().duration : 0)) as [number, number];
    this.fase = (this.fase + dt * lerp(a, c, correr)) % 1;
    for (const { accion, peso } of pasos) {
      if (!accion) continue;
      accion.setEffectiveWeight(peso).setEffectiveTimeScale(0);
      accion.time = this.fase * accion.getClip().duration;
    }
    this.acostada?.retirar();
    this.mezclador.update(dt);
    this.sentada?.aplicar(this.enLaCama ? 0 : this.bajada);
    this.acostada?.aplicar(this.enLaCama ? this.bajada : 0, this.tumba);
    FRENA.value = this.enLaCama ? THREE.MathUtils.smoothstep(this.baja, 0.55, 0.9) : 0;
  }

  /** Luz ambiente que recibe: plena en el patio y tenue bajo techo. */
  iluminar(claridad: number, dt: number) {
    this.claridad = THREE.MathUtils.damp(this.claridad, claridad, 5, dt);
    this.ambiente.situar(this.grupo.position, this.claridad);
  }

  /** La protagonista está a la vista (se oculta si la cámara se le echa encima). */
  mostrar(visible: boolean) {
    this.modelo.visible = visible;
  }

  /** Baja escalones andando y cae si el desnivel es mayor. */
  private apoyar(alturaPrevia: number, dt: number) {
    const posicion = this.grupo.position;
    const suelo = alturaSuelo(this.bloques, posicion);
    if (posicion.y - suelo <= ESCALON && this.caida === 0) {
      posicion.y = suelo;
      this.modelo.position.y -= posicion.y - alturaPrevia;
    } else {
      this.caida += GRAVEDAD * dt;
      posicion.y = Math.max(suelo, posicion.y - this.caida * dt);
      if (posicion.y === suelo) this.caida = 0;
    }
    this.modelo.position.y = THREE.MathUtils.damp(this.modelo.position.y, 0, 14, dt);
  }
}
