import * as THREE from 'three/webgpu';
import { Arrastre } from './arrastre';
import { alturaSuelo, desplazar, ESCALON, type Bloque } from './colisiones';
import { leerMovimiento } from './entrada';
import { Figura } from './figura';
import { Ambiente, type Luces } from './luz';
import { cargarModelo } from './modelos';
import { medir } from './registro';
import { Colgante, MANGAS, PELO } from './melena';
import { Parpadeo } from './parpadeo';

const ANDAR = 2.2;
const DEPRISA = 6.2;
/** A la que se animó la carrera: más deprisa, la zancada se acelera con ella. */
const CARRERA = 4.5;
/** La del paso con que se animó el andar. */
const PASEO = 1.65;
const RADIO = 0.3;
const GRAVEDAD = 12;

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
    const { scene, animations } = await cargarModelo('yun.glb');
    await medir('Preparar a yun', () => this.montar(scene, animations));
  }

  private montar(scene: THREE.Group, animations: THREE.AnimationClip[]) {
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
    vestirse?.stop();
    reposo?.setEffectiveWeight(1);
  }

  /** Va andando o corriendo porque lo pide quien juega. */
  get enMarcha() {
    return this.pedida.lengthSq() > 0;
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

    this.velocidad.lerp(this.pedida, 1 - Math.exp(-12 * dt));
    const posicion = this.grupo.position;
    const alturaPrevia = posicion.y;
    desplazar(this.bloques, posicion, this.velocidad.x * dt, this.velocidad.z * dt, RADIO);
    this.apoyar(alturaPrevia, dt);
    this.animar(dt);

    const hacia = this.enMarcha ? this.pedida : interlocutor && this.rumbo.subVectors(interlocutor, posicion);
    if (hacia) {
      const rumbo = Math.atan2(hacia.x, hacia.z);
      const actual = this.grupo.rotation.y;
      // Diferencia llevada a [-π, π] para girar siempre por el lado corto.
      const diferencia = Math.atan2(Math.sin(rumbo - actual), Math.cos(rumbo - actual));
      this.grupo.rotation.y = actual + diferencia * (1 - Math.exp((this.enMarcha ? -10 : -4) * dt));
    }
    for (const colgante of this.colgantes) colgante.actualizar(dt);
    this.arrastre?.actualizar();
    this.figura?.pisar();
    this.parpadeo?.actualizar(dt);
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
    this.mezclador.update(dt);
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
