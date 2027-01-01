import * as THREE from 'three/webgpu';
import { Andar } from './andar';
import { Brazos } from './brazos';
import { Caminante } from './caminante';
import { alturaSuelo } from './colisiones';
import { Expresion, type Animo } from './expresion';
import { Figura } from './figura';
import { Gestos, type Carga } from './gestos';
import { Huesos, LADO } from './huesos';
import { AL_SOL, RONDA } from './lugares';
import { Mangas } from './mangas';
import { Manos } from './manos';
import { crearManiqui } from './maniqui';
import { claridadEn } from './escena';
import { Ambiente, type Luces } from './luz';
import type { Archivo } from './carga';
import { Colgante, MANGAS, PELO, PELO_DAN } from './melena';
import { cargarModelo, cargarTextura } from './modelos';
import { medir } from './registro';
import { Parpadeo } from './parpadeo';
import { AIRES, medirPierna, Paso } from './paso';
import { Sentarse } from './sentarse';
import { Escribano } from './escribir';
import { Cortejo } from './cortejo';
import { PROPIAS, Rostro } from './semblante';
import type { Puesto } from './plano';
import type { Rutas } from './rutas';

const ALTURA = 1.8;
/** Sentarse sobre los talones: lo que tarda, en segundos, y los grados que se echa hacia delante a medio camino. */
const TARDA_EN_SENTARSE = 1.8;
const SE_INCLINA = 26;
/** Lo mismo a su mesa, sin prisa: se echa más y carga las manos en los muslos. */
const A_SU_MESA = { tarda: 2.5, inclina: 36 };
/** A su mesa no se sienta pegado: las rodillas cortaban el tablero al bajar. Se sienta un poco atrás y se arrima de rodillas; para irse, al revés. */
const ARRIMA = 0.25;
const TARDA_EN_ARRIMARSE = 3;
/** Lo que sube al sentarse en su estera, que abulta: sin esto el bajo se hundía en ella. */
const ESTERA = 0.018;
/** Hasta dónde gira la cabeza, sumando cuello y cabeza. */
const GIRO_MAXIMO = 1.1;

/** Lo vivos que son los gestos de cada porteador: 1 es lo normal. */
const VIVEZA: Record<string, number> = { douzi: 1.5, shitou: 0.72 };

/** La falda del príncipe es el doble de honda que la túnica de Shen. */
const AMPLIA = 1.5;
/** Lo que se le nota a cada uno en la cara. */
const EXPRESIVO: Record<string, number> = { principe: 1, douzi: 1.1, shitou: 1.2, funcionario: 0.8, miying: 1 };
const SILBIDO: Animo = { estado: 'habla', fuerza: 0.3, redonda: 0.9 };
/** Lo que dura una reverencia, en segundos. */
const VENIA = 2.9;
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
  private andar?: Andar | Paso;
  /** Solo las damas, que andan con la animación de su modelo. */
  private cortejo?: Cortejo;
  private manos?: Manos;
  /** Solo quien lleva las manos juntas en las mangas: `brazos.separa` se las suelta. */
  brazos?: Brazos;
  /** La baranda en que se apoya, si está en una. */
  baranda?: Manos['baranda'];
  /** Solo quien lleva los brazos sueltos. */
  gestos?: Gestos;
  private mangas?: Mangas;
  private expresion?: Expresion;
  private parpadeo?: Parpadeo;
  private melena: Colgante[] = [];
  private readonly mirada: THREE.Object3D[] = [];
  private mezclador?: THREE.AnimationMixer;
  /** Se ha ido del palacio: no se dibuja. */
  ausente = false;
  private vista?: THREE.Frustum;
  /** Si la ha visto: la sigue con la mirada. Si no, va mirando a su aire. */
  atiende = false;
  /** Lo que lleva cogido con las dos manos. */
  carga?: Carga;
  /** De 0 a 1, lo sentado que está, y los grados que se echa hacia delante. */
  asiento = 0;
  echa = 0;
  /** Hacia dónde mira cuando se sienta en su sitio; sin decirlo, está de pie. */
  arrodillarse?: number;
  private rodillas = 0;
  /** De 0 a 1, lo que se ha arrimado a su mesa; y lo que lo lleva, con su cuerpo dentro. */
  private arrimado = 0;
  private readonly arrimo = new THREE.Group();
  /** Solo quien tiene mesa en que escribir. */
  private escribano?: Escribano;
  private escribiendo = false;
  /** Lo suyo que no lleva encima y se queda en su sitio: va suelto en la escena. */
  readonly cosas = new THREE.Group();
  private sentarse?: Sentarse;
  /** Otra cosa que mirar, antes que a ella. */
  mira?: THREE.Vector3;
  private venia = { grados: 0, resta: 0 };
  private giro = 0;
  private aire = 0;
  private relojAire = 0;
  private claridad = 1;
  private readonly volumen = new THREE.Sphere(undefined, 1.2);
  private readonly q = new THREE.Quaternion();
  private readonly eje = new THREE.Vector3();

  constructor(
    { modelo, x, y, z, giro }: Omit<Puesto, 'quien'>,
    luces: Luces,
    private readonly rutas: Rutas,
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
    const [{ scene, animations }, pliegues] = await Promise.all([cargarModelo(`${modelo}.glb` as Archivo), modelo === 'principe' ? cargarTextura('principe-pliegues.webp') : undefined]);
    await medir(`Preparar a ${modelo}`, () => this.montar(modelo, scene, animations, pliegues));
  }

  private montar(modelo: string, scene: THREE.Group, animations: THREE.AnimationClip[], pliegues?: THREE.Texture) {
    // Va maquillada y con la ropa de ella: su pelo y sus mangas los mueve la inercia.
    const dama = modelo === 'miying';
    this.figura = new Figura(scene, this.ambiente, dama, pliegues);
    for (const nombre of ['mixamorigNeck', 'mixamorigHead']) {
      const hueso = scene.getObjectByName(nombre);
      if (hueso) this.mirada.push(hueso);
    }
    this.mezclador = new THREE.AnimationMixer(scene);
    const separadas = animations.find(({ name }) => name === 'Separadas');
    for (const clip of animations) {
      if (dama) clip.tracks = clip.tracks.filter((pista) => !/(Melena|Manga(Left|Right)|Arrastre)\d/.test(pista.name));
      if (clip !== separadas && (!dama || clip.name === 'Reposo')) this.mezclador.clipAction(clip).play();
    }
    // En su postura desde ya: la tela se ajusta a ella al cargar.
    this.mezclador.update(0);
    this.grupo.add(this.arrimo.add(scene));
    this.huesos = new Huesos(scene, this.grupo);
    this.expresion = new Expresion(scene, this.huesos, modelo in EXPRESIVO);
    // Con las manos juntas y la túnica por la rodilla se anda de otra manera.
    const suelo = (x: number, z: number) => {
      const p = { x, y: this.grupo.position.y + 0.15, z };
      return alturaSuelo(this.rutas.cerca(p), p);
    };
    const aire = AIRES[modelo];
    if (separadas || modelo === 'principe') this.andar = new Paso(scene, this.huesos, this.grupo, suelo, undefined, separadas ? 1 : AMPLIA);
    else if (aire) {
      this.andar = new Paso(scene, this.huesos, this.grupo, suelo, medirPierna(this.huesos, this.grupo, aire));
      this.gestos = new Gestos(this.huesos, this.grupo, VIVEZA[modelo]);
      this.mangas = new Mangas(scene, this.huesos);
    }
    else if (!dama) this.andar = new Andar(scene, this.huesos);
    if (separadas && this.andar instanceof Paso) this.sentarse = new Sentarse(this.huesos, this.grupo, this.andar.tela);
    const mesa = RONDA.find((p) => p.deRodillas);
    // Donde queda ya arrimado.
    const arrimado = mesa && { ...mesa, x: mesa.x + Math.sin(mesa.giro) * ARRIMA, z: mesa.z + Math.cos(mesa.giro) * ARRIMA };
    if (separadas) this.brazos = new Brazos(scene, this.huesos, separadas, arrimado);
    if (separadas && arrimado) {
      this.escribano = new Escribano(this.huesos, arrimado);
      this.cosas.add(this.escribano.objeto);
    }
    else this.manos = new Manos(scene, this.huesos, this.grupo);
    // Las manos, recogidas una sobre otra, no las separa para gesticular; y habla sin abrir mucho la boca.
    if (dama) Object.assign(this.expresion, { libres: 0, abertura: 0.85 });
    this.parpadeo = new Parpadeo(scene);
    if (EXPRESIVO[modelo]) this.expresion.rostro = new Rostro(scene, EXPRESIVO[modelo], PROPIAS[modelo]);
    this.melena = [...(dama ? PELO : PELO_DAN), ...MANGAS].map((caida) => new Colgante(scene, caida));
    // Un vistazo a la postura en que se cosió la ropa, para aprender cómo cuelga cada cosa.
    const vestirse = dama ? animations.find(({ name }) => name === 'Vestirse') : undefined;
    if (vestirse) {
      this.mezclador.stopAllAction();
      this.mezclador.clipAction(vestirse).play();
      this.mezclador.update(0);
      for (const cae of this.melena) cae.actualizar(1 / 60);
      this.mezclador.stopAllAction();
      const [reposo, paso] = ['Reposo', 'Andar'].map((n) => this.mezclador!.clipAction(animations.find(({ name }) => name === n)!)) as [THREE.AnimationAction, THREE.AnimationAction];
      reposo.play();
      this.cortejo = new Cortejo(scene, this.figura, reposo, paso, suelo);
      this.mezclador.update(0);
    }
  }

  /** Hacia dónde tiene vuelta la cara. */
  get cara() {
    return this.grupo.rotation.y + this.giro;
  }

  /** Deja de dibujarse fuera de la vista: las mallas animadas no se descartan solas. */
  mirarDesde(camara: THREE.Camera, vista: THREE.Frustum) {
    this.volumen.center.copy(this.grupo.position).y += ALTURA / 2;
    this.vista = vista;
    this.grupo.visible = !this.ausente && vista.intersectsSphere(this.volumen);
    this.figura?.detallar(camara.position.distanceTo(this.volumen.center));
  }

  /** ¿Se le vería en ese sitio, si no lo tapa nada? */
  enCuadro({ x, y, z }: { x: number; y: number; z: number } = this.grupo.position) {
    return !this.vista || this.vista.intersectsSphere(this.volumen.set(this.eje.set(x, y + ALTURA / 2, z), this.volumen.radius));
  }

  /** Se inclina, con las manos como las tenga, y se vuelve a poner derecho. */
  reverencia(grados: number) {
    this.venia = { grados, resta: VENIA };
  }

  /** Baja, se queda un momento y sube más despacio. Reparte la curva por la espalda para que la ropa no se quiebre. */
  private inclinarse(dt: number) {
    if (this.venia.resta <= 0) return;
    this.venia.resta -= dt;
    const t = VENIA - this.venia.resta;
    const cuanto = this.venia.grados * THREE.MathUtils.smoothstep(t, 0, 0.8) * (1 - THREE.MathUtils.smoothstep(t, 1.5, VENIA));
    for (const [hueso, parte] of [['Spine', 0.3], ['Spine1', 0.3], ['Spine2', 0.1], ['Neck', 0.15], ['Head', 0.15]] as const) this.huesos?.girar(hueso, LADO, cuanto * parte);
  }

  /** Sentado a su mesa, cuál de sus apuntes (src/apuntes.ts) tiene entre manos. */
  get apunte() {
    return this.rodillas === 1 ? this.escribano?.apunte : undefined;
  }

  /** Ya estaba así al abrir el juego: sin verle sentarse. */
  yaDeRodillas(giro: number) {
    this.arrodillarse = giro;
    this.rodillas = 1;
    if (this.escribano) this.arrimado = 1;
  }

  /** Se sienta cuando está quieto y vuelto hacia allí; hasta que no se levanta del todo, no anda ni se gira. */
  private arrodillar(dt: number, objetivo: THREE.Vector3) {
    const { caminante, grupo } = this;
    const giro = this.arrodillarse;
    const baja = giro !== undefined && !caminante.andando && (this.rodillas > 0 || Math.cos(grupo.rotation.y - giro) > 0.99);
    // Primero se sienta y luego se arrima; al irse suelta las cosas, se aparta y se levanta.
    if (!baja && this.escribano?.ocupado) {
      // Aún tiene algo en las manos.
    } else if (!baja && this.arrimado > 0) this.arrimado = Math.max(0, this.arrimado - dt / TARDA_EN_ARRIMARSE);
    else {
      this.rodillas = THREE.MathUtils.clamp(this.rodillas + (baja ? dt : -dt) / (this.escribano ? A_SU_MESA.tarda : TARDA_EN_SENTARSE), 0, 1);
      if (baja && this.rodillas === 1 && this.escribano) this.arrimado = Math.min(1, this.arrimado + dt / TARDA_EN_ARRIMARSE);
    }
    if (this.escribano) {
      this.arrimo.position.z = ARRIMA * this.escribano.arrastrar(this.arrimado);
      // A cada tirón la cadera se despega un poco.
      this.arrimo.position.y = ESTERA * THREE.MathUtils.smoothstep(this.rodillas, 0, 0.5) + 0.007 * this.escribano.tira;
      this.escribano.muslos = THREE.MathUtils.smoothstep(this.rodillas, 0.25, 0.65);
    }
    if (this.rodillas === 0) caminante.actualizar(dt, objetivo);
    else caminante.rapidez = caminante.giro = 0;
  }

  /** `animo`, si está conversando: mueve la boca y gesticula. */
  actualizar(objetivo: THREE.Vector3, dt: number, animo?: Animo) {
    this.arrodillar(dt, objetivo);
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
    const { rapidez, giro, cuesta, escalera } = this.caminante;
    this.cortejo?.avanzar(dt, rapidez, giro);
    this.mezclador.update(dt);
    this.huesos?.guardar();
    if (this.gestos) this.gestos.carga = this.carga;
    this.gestos?.avanzar(dt);
    if (this.andar instanceof Paso) this.andar.actualizar(dt, rapidez, giro, escalera, this.gestos?.agachado);
    else this.andar?.actualizar(dt, rapidez, giro, cuesta);
    // A su mesa arranca despacio al levantarse, y se posa despacio.
    const k = THREE.MathUtils.smoothstep(this.escribano ? this.rodillas ** 0.75 : this.rodillas, 0, 1);
    const inclina = this.escribano ? A_SU_MESA.inclina * Math.sin(Math.PI * this.rodillas ** 1.3) : SE_INCLINA * Math.sin(Math.PI * k);
    // Al sentarse y al levantarse se echa hacia delante.
    if (k > this.asiento) this.sentarse?.aplicar(k, inclina + 3 * k);
    else this.sentarse?.aplicar(this.asiento, this.echa);
    this.gestos?.aplicar();
    this.manos?.inclinar(dt);
    const { escribano } = this;
    escribano?.actualizar(dt, this.arrimado === 1 && this.arrodillarse !== undefined, animo);
    if (escribano && this.brazos) {
      // Para escribir saca las manos de las mangas, y al acabar las vuelve a juntar.
      if (escribano.ocupado || this.arrimado > 0 || (this.rodillas > 0.1 && k > this.asiento)) this.brazos.separa = this.escribiendo = true;
      else if (this.escribiendo) this.brazos.separa = this.escribiendo = false;
    }
    if (this.brazos && escribano) {
      // Las manos adelante, para escribir o para apoyarse: las mangas, las de esa caída.
      this.brazos.escribe = Math.max(escribano.manos, escribano.apoyado);
      this.brazos.enLaMesa.value = this.brazos.escribe > 0.02 ? 1 : 0;
    }
    this.brazos?.actualizar(dt);
    // Con las cosas en las manos no gesticula con ellas.
    if (this.brazos && this.expresion) this.expresion.libres = this.brazos.abiertos * (1 - Math.max(escribano?.manos ?? 0, escribano?.apoyado ?? 0));
    const apoyado = (this.manos?.apoyo ?? 0) > 0.5;
    // Con los dedos en la boca, los labios se abren un poco alrededor.
    if (this.gestos?.haciendo === 'silba') animo ??= SILBIDO;
    this.expresion?.actualizar(dt, apoyado && animo?.estado === 'piensa' ? undefined : animo);
    this.inclinarse(dt);
    if (this.parpadeo) this.parpadeo.entorna = this.expresion?.rostro?.entorna ?? 0;
    this.parpadeo?.actualizar(dt);

    const foco = this.mira ?? objetivo;
    const dx = foco.x - this.grupo.position.x;
    const dz = foco.z - this.grupo.position.z;
    const rumbo = Math.atan2(dx, dz) - this.grupo.rotation.y;
    const angulo = Math.atan2(Math.sin(rumbo), Math.cos(rumbo));
    // Si pasa por detrás deja de seguirla, en vez de girar el cuello de golpe.
    const alcanza = (this.atiende || !!this.mira) && Math.abs(angulo) < 2.2;
    this.relojAire -= dt;
    if (this.relojAire < 0) {
      this.relojAire = THREE.MathUtils.randFloat(2.5, 7);
      this.aire = Math.random() < 0.4 ? 0 : THREE.MathUtils.randFloatSpread(rapidez > 0.1 ? 0.35 : 0.7);
    }
    // Apoyado, busca el sol con la cara y a ratos mira a otro lado.
    const sol = Math.atan2(Math.sin(AL_SOL - this.grupo.rotation.y), Math.cos(AL_SOL - this.grupo.rotation.y));
    if (apoyado && Math.abs(sol) < GIRO_MAXIMO) this.aire = sol + THREE.MathUtils.clamp(this.aire - sol, -0.12, 0.12);
    const pedido = alcanza ? THREE.MathUtils.clamp(angulo, -GIRO_MAXIMO, GIRO_MAXIMO) : escribano?.ocupado ? 0 : this.aire;
    this.giro = THREE.MathUtils.damp(this.giro, pedido, alcanza ? 3.5 : 1.2, dt);

    for (const hueso of this.mirada) {
      // Giro sobre la vertical del mundo, expresado en los ejes del hueso padre.
      hueso.parent!.updateWorldMatrix(true, false);
      hueso.parent!.getWorldQuaternion(this.q).invert();
      this.eje.copy(VERTICAL).applyQuaternion(this.q);
      hueso.quaternion.premultiply(this.q.setFromAxisAngle(this.eje, this.giro / this.mirada.length));
    }
    this.manos?.colocar();
    this.escribano?.colocar();
    this.gestos?.alcanzar();
    this.mangas?.actualizar();
    for (const cae of this.melena) {
      // Las mangas de quien junta las manos ya traen su forma en las dos posturas.
      cae.posada = this.brazos ? 1 : (this.manos?.apoyo ?? 0);
      cae.actualizar(dt);
    }
    this.cortejo?.arrastrar(dt, escalera);
  }
}
