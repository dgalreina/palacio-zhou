import * as THREE from 'three/webgpu';
import { DRACOLoader } from 'three/addons/loaders/DRACOLoader.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import type { Bloque } from './colisiones';
import { Figura } from './figura';
import type { Puesto } from './plano';

const RADIO = 0.28;
const ALTURA = 1.8;
/** Desde qué distancia se fija en la protagonista. */
const ATENCION = 7;
/** Hasta dónde gira la cabeza, sumando cuello y cabeza. */
const GIRO_MAXIMO = 1.1;

const VERTICAL = new THREE.Vector3(0, 1, 0);

/** Alguien del palacio: respira y sigue con la mirada a quien se acerca. */
export class Personaje {
  readonly grupo = new THREE.Group();
  readonly bloque: Bloque;
  /** Se cumple cuando ya se puede ver (o si no se ha podido cargar). */
  readonly lista: Promise<void>;
  /** Luz lateral que da relieve; no hace sombra para no costar fluidez. */
  readonly luz = new THREE.SpotLight(0xffe0cc, 6, 6, 0.42, 0.9);
  private figura?: Figura;
  private readonly mirada: THREE.Object3D[] = [];
  private mezclador?: THREE.AnimationMixer;
  private giro = 0;
  private readonly volumen = new THREE.Sphere(undefined, 1.2);
  private readonly q = new THREE.Quaternion();
  private readonly eje = new THREE.Vector3();

  constructor(
    { modelo, x, y, z, giro }: Puesto,
    private readonly cielo: THREE.Texture,
  ) {
    this.grupo.position.set(x, y, z);
    this.grupo.rotation.y = giro;
    // Delante, a un lado y por encima.
    this.luz.position.set(x + 2.2 * Math.sin(giro - 1), y + 3.1, z + 2.2 * Math.cos(giro - 1));
    this.luz.target.position.set(x, y + 1.2, z);
    this.bloque = {
      x0: x - RADIO,
      x1: x + RADIO,
      y0: y,
      y1: y + ALTURA,
      z0: z - RADIO,
      z1: z + RADIO,
      dejaVer: true,
    };
    this.lista = this.cargar(modelo).catch((error) => console.error(`No se pudo cargar ${modelo}`, error));
  }

  private async cargar(modelo: string) {
    const ruta = `${import.meta.env.BASE_URL}modelos/${modelo}.glb`;
    const draco = new DRACOLoader().setDecoderPath(`${import.meta.env.BASE_URL}draco/`);
    const { scene, animations } = await new GLTFLoader().setDRACOLoader(draco).loadAsync(ruta);
    draco.dispose();
    this.figura = new Figura(scene, this.cielo);
    // Están bajo techo: el sol no les da, así que no hace falta calcular su sombra.
    scene.traverse((o) => (o.castShadow = false));
    for (const nombre of ['mixamorigNeck', 'mixamorigHead']) {
      const hueso = scene.getObjectByName(nombre);
      if (hueso) this.mirada.push(hueso);
    }
    this.mezclador = new THREE.AnimationMixer(scene);
    for (const clip of animations) this.mezclador.clipAction(clip).play();
    this.grupo.add(scene);
  }

  /** Deja de dibujarse fuera de la vista: las mallas animadas no se descartan solas. */
  mirarDesde(camara: THREE.Camera, vista: THREE.Frustum) {
    this.volumen.center.copy(this.grupo.position).y += ALTURA / 2;
    this.grupo.visible = vista.intersectsSphere(this.volumen);
    this.figura?.detallar(camara.position.distanceTo(this.volumen.center));
  }

  actualizar(objetivo: THREE.Vector3, claridad: number, dt: number) {
    if (!this.mezclador || !this.grupo.visible) return;
    this.figura?.iluminar(claridad);
    this.mezclador.update(dt);

    const dx = objetivo.x - this.grupo.position.x;
    const dz = objetivo.z - this.grupo.position.z;
    const rumbo = Math.atan2(dx, dz) - this.grupo.rotation.y;
    const angulo = Math.atan2(Math.sin(rumbo), Math.cos(rumbo));
    // Si pasa por detrás deja de seguirla, en vez de girar el cuello de golpe.
    const atiende = Math.hypot(dx, dz) < ATENCION && Math.abs(angulo) < 2.2;
    const pedido = atiende ? THREE.MathUtils.clamp(angulo, -GIRO_MAXIMO, GIRO_MAXIMO) : 0;
    this.giro = THREE.MathUtils.damp(this.giro, pedido, 3.5, dt);

    for (const hueso of this.mirada) {
      // Giro sobre la vertical del mundo, expresado en los ejes del hueso padre.
      hueso.parent!.updateWorldMatrix(true, false);
      hueso.parent!.getWorldQuaternion(this.q).invert();
      this.eje.copy(VERTICAL).applyQuaternion(this.q);
      hueso.quaternion.premultiply(this.q.setFromAxisAngle(this.eje, this.giro / this.mirada.length));
    }
  }
}
