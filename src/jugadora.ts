import * as THREE from 'three/webgpu';
import { DRACOLoader } from 'three/addons/loaders/DRACOLoader.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { Arrastre } from './arrastre';
import { alturaSuelo, desplazar, ESCALON, type Bloque } from './colisiones';
import { leerMovimiento } from './entrada';
import { Figura } from './figura';
import { Ambiente, type Luces } from './luz';
import { Colgante, MANGAS, PELO } from './melena';

const ANDAR = 2.2;
const DEPRISA = 4.5;
const RADIO = 0.3;
const GRAVEDAD = 12;
const MODELO = `${import.meta.env.BASE_URL}modelos/protagonista.glb`;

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
  private claridad = 1;
  private readonly ambiente: Ambiente;
  private mezclador?: THREE.AnimationMixer;
  private readonly acciones = new Map<string, THREE.AnimationAction>();
  private caida = 0;
  private readonly velocidad = new THREE.Vector3();
  private readonly pedida = new THREE.Vector3();

  constructor(
    private readonly bloques: readonly Bloque[],
    luces: Luces,
  ) {
    this.ambiente = new Ambiente(luces.fotos);
    this.grupo.add(this.modelo);
    this.lista = this.cargar().catch((error) => {
      console.error('No se pudo cargar la protagonista', error);
      this.ponerManiqui();
    });
  }

  private async cargar() {
    const draco = new DRACOLoader().setDecoderPath(`${import.meta.env.BASE_URL}draco/`);
    const { scene, animations } = await new GLTFLoader().setDRACOLoader(draco).loadAsync(MODELO);
    draco.dispose();
    this.figura = new Figura(scene, this.ambiente, true);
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

  /** Figura de emergencia, por si el modelo no carga. */
  private ponerManiqui() {
    const tela = new THREE.MeshStandardMaterial({ color: 0x8b1e1e });
    const piel = new THREE.MeshStandardMaterial({ color: 0xd8a983 });
    const cuerpo = new THREE.Mesh(new THREE.CapsuleGeometry(0.28, 0.8, 12, 32), tela);
    cuerpo.position.y = 0.68;
    const cabeza = new THREE.Mesh(new THREE.SphereGeometry(0.15, 24, 16), piel);
    cabeza.position.y = 1.5;
    // La nariz deja ver hacia dónde mira.
    const nariz = new THREE.Mesh(new THREE.ConeGeometry(0.04, 0.12, 12), piel);
    nariz.position.set(0, 1.5, 0.18);
    nariz.rotation.x = Math.PI / 2;
    this.modelo.add(cuerpo, cabeza, nariz);
    this.modelo.traverse((o) => (o.castShadow = o.receiveShadow = true));
  }

  actualizar(giroCamara: number, dt: number) {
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

    if (this.pedida.lengthSq() > 0) {
      const rumbo = Math.atan2(this.pedida.x, this.pedida.z);
      const actual = this.grupo.rotation.y;
      // Diferencia llevada a [-π, π] para girar siempre por el lado corto.
      const diferencia = Math.atan2(Math.sin(rumbo - actual), Math.cos(rumbo - actual));
      this.grupo.rotation.y = actual + diferencia * (1 - Math.exp(-10 * dt));
    }
    for (const colgante of this.colgantes) colgante.actualizar(dt);
    this.arrastre?.actualizar();
  }

  /** Mezcla reposo, andar y correr según la velocidad. */
  private animar(dt: number) {
    if (!this.mezclador) return;
    const { clamp, smoothstep } = THREE.MathUtils;
    const rapidez = this.velocidad.length();
    const andar = smoothstep(rapidez, 0, ANDAR * 0.7);
    const correr = smoothstep(rapidez, ANDAR, DEPRISA);
    this.acciones.get('Reposo')?.setEffectiveWeight(1 - andar);
    this.acciones
      .get('Andar')
      ?.setEffectiveWeight(andar * (1 - correr))
      .setEffectiveTimeScale(clamp(rapidez / ANDAR, 0.5, 1.3));
    this.acciones.get('Correr')?.setEffectiveWeight(andar * correr);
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
