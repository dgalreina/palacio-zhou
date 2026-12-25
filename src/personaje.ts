import * as THREE from 'three/webgpu';
import { Andar } from './andar';
import { Brazos } from './brazos';
import { Caminante } from './caminante';
import { Expresion, type Animo } from './expresion';
import { Figura } from './figura';
import { Huesos } from './huesos';
import { AL_SOL } from './lugares';
import { Manos } from './manos';
import { crearManiqui } from './maniqui';
import { claridadEn } from './escena';
import { Ambiente, type Luces } from './luz';
import type { Archivo } from './carga';
import { Colgante, MANGAS, PELO_DAN } from './melena';
import { cargarModelo } from './modelos';
import { Parpadeo } from './parpadeo';
import type { Puesto } from './plano';
import type { Rutas } from './rutas';

const ALTURA = 1.8;
/** Hasta dónde gira la cabeza, sumando cuello y cabeza. */
const GIRO_MAXIMO = 1.1;

const VERTICAL = new THREE.Vector3(0, 1, 0);

/** Alguien del palacio: respira y sigue con la mirada a quien se acerca. */
export class Personaje {
  readonly grupo = new THREE.Group();
  readonly caminante: Caminante;
  /** Se cumple cuando ya se puede ver (o si no se ha podido cargar). */
  readonly lista: Promise<void>;
  private figura?: Figura;
  private readonly ambiente: Ambiente;
  private huesos?: Huesos;
  private andar?: Andar;
  private manos?: Manos;
  /** Solo quien lleva las manos juntas en las mangas: `brazos.separa` se las suelta. */
  brazos?: Brazos;
  /** La baranda en que se apoya, si está en una. */
  baranda?: Manos['baranda'];
  private expresion?: Expresion;
  private parpadeo?: Parpadeo;
  private melena: Colgante[] = [];
  private readonly mirada: THREE.Object3D[] = [];
  private mezclador?: THREE.AnimationMixer;
  /** Si la ha visto: la sigue con la mirada. Si no, va mirando a su aire. */
  atiende = false;
  private giro = 0;
  private aire = 0;
  private relojAire = 0;
  private claridad = 1;
  private readonly volumen = new THREE.Sphere(undefined, 1.2);
  private readonly q = new THREE.Quaternion();
  private readonly eje = new THREE.Vector3();

  constructor(
    { modelo, x, y, z, giro }: Puesto,
    luces: Luces,
    rutas: Rutas,
  ) {
    this.grupo.position.set(x, y, z);
    this.grupo.rotation.y = giro;
    this.caminante = new Caminante(this.grupo, rutas);
    this.ambiente = new Ambiente(luces.fotos);
    this.ambiente.situar(this.grupo.position, claridadEn(this.grupo.position));
    this.claridad = claridadEn(this.grupo.position);
    this.lista = this.cargar(modelo);
  }

  private async cargar(modelo?: string) {
    if (!modelo) {
      const maniqui = crearManiqui();
      this.figura = new Figura(maniqui, this.ambiente);
      this.grupo.add(maniqui);
      return;
    }
    const { scene, animations } = await cargarModelo(`${modelo}.glb` as Archivo);
    this.figura = new Figura(scene, this.ambiente);
    for (const nombre of ['mixamorigNeck', 'mixamorigHead']) {
      const hueso = scene.getObjectByName(nombre);
      if (hueso) this.mirada.push(hueso);
    }
    this.mezclador = new THREE.AnimationMixer(scene);
    const separadas = animations.find(({ name }) => name === 'Separadas');
    for (const clip of animations) if (clip !== separadas) this.mezclador.clipAction(clip).play();
    // En su postura desde ya: la tela se ajusta a ella al cargar.
    this.mezclador.update(0);
    this.grupo.add(scene);
    this.huesos = new Huesos(scene, this.grupo);
    this.expresion = new Expresion(scene, this.huesos);
    this.andar = new Andar(scene, this.huesos);
    if (separadas) this.brazos = new Brazos(scene, this.huesos, separadas);
    else this.manos = new Manos(scene, this.huesos, this.grupo);
    this.parpadeo = new Parpadeo(scene);
    this.melena = [...PELO_DAN, ...MANGAS].map((caida) => new Colgante(scene, caida));
  }

  /** Hacia dónde tiene vuelta la cara. */
  get cara() {
    return this.grupo.rotation.y + this.giro;
  }

  /** Deja de dibujarse fuera de la vista: las mallas animadas no se descartan solas. */
  mirarDesde(camara: THREE.Camera, vista: THREE.Frustum) {
    this.volumen.center.copy(this.grupo.position).y += ALTURA / 2;
    this.grupo.visible = vista.intersectsSphere(this.volumen);
    this.figura?.detallar(camara.position.distanceTo(this.volumen.center));
  }

  /** `animo`, si está conversando: mueve la boca y gesticula. */
  actualizar(objetivo: THREE.Vector3, dt: number, animo?: Animo) {
    this.caminante.actualizar(dt, objetivo);
    if (this.caminante.rapidez > 0.01) {
      this.claridad = THREE.MathUtils.damp(this.claridad, claridadEn(this.grupo.position), 5, dt);
      this.ambiente.situar(this.grupo.position, this.claridad);
    }
    if (this.manos) this.manos.baranda = this.caminante.andando ? undefined : this.baranda;
    if (!this.mezclador || !this.grupo.visible) {
      this.manos?.saltar();
      for (const cae of this.melena) cae.recolocar();
      return;
    }
    this.huesos?.retirar();
    this.mezclador.update(dt);
    this.huesos?.guardar();
    const { rapidez, giro, cuesta } = this.caminante;
    this.andar?.actualizar(dt, rapidez, giro, cuesta);
    this.manos?.inclinar(dt);
    this.brazos?.actualizar(dt);
    if (this.brazos && this.expresion) this.expresion.libres = this.brazos.abiertos;
    const apoyado = (this.manos?.apoyo ?? 0) > 0.5;
    this.expresion?.actualizar(dt, apoyado && animo?.estado === 'piensa' ? undefined : animo);
    this.parpadeo?.actualizar(dt);

    const dx = objetivo.x - this.grupo.position.x;
    const dz = objetivo.z - this.grupo.position.z;
    const rumbo = Math.atan2(dx, dz) - this.grupo.rotation.y;
    const angulo = Math.atan2(Math.sin(rumbo), Math.cos(rumbo));
    // Si pasa por detrás deja de seguirla, en vez de girar el cuello de golpe.
    const alcanza = this.atiende && Math.abs(angulo) < 2.2;
    this.relojAire -= dt;
    if (this.relojAire < 0) {
      this.relojAire = THREE.MathUtils.randFloat(2.5, 7);
      this.aire = Math.random() < 0.4 ? 0 : THREE.MathUtils.randFloatSpread(rapidez > 0.1 ? 0.35 : 0.7);
    }
    // Apoyado, busca el sol con la cara y a ratos mira a otro lado.
    const sol = Math.atan2(Math.sin(AL_SOL - this.grupo.rotation.y), Math.cos(AL_SOL - this.grupo.rotation.y));
    if (apoyado && Math.abs(sol) < GIRO_MAXIMO) this.aire = sol + THREE.MathUtils.clamp(this.aire - sol, -0.12, 0.12);
    const pedido = alcanza ? THREE.MathUtils.clamp(angulo, -GIRO_MAXIMO, GIRO_MAXIMO) : this.aire;
    this.giro = THREE.MathUtils.damp(this.giro, pedido, alcanza ? 3.5 : 1.2, dt);

    for (const hueso of this.mirada) {
      // Giro sobre la vertical del mundo, expresado en los ejes del hueso padre.
      hueso.parent!.updateWorldMatrix(true, false);
      hueso.parent!.getWorldQuaternion(this.q).invert();
      this.eje.copy(VERTICAL).applyQuaternion(this.q);
      hueso.quaternion.premultiply(this.q.setFromAxisAngle(this.eje, this.giro / this.mirada.length));
    }
    this.manos?.colocar();
    for (const cae of this.melena) {
      // Las mangas de quien junta las manos ya traen su forma en las dos posturas.
      cae.posada = this.brazos ? 1 : (this.manos?.apoyo ?? 0);
      cae.actualizar(dt);
    }
  }
}
