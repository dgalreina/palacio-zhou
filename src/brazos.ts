import * as THREE from 'three/webgpu';
import { modelWorldMatrix, modelWorldMatrixInverse, positionGeometry, positionLocal, select, smoothstep as paso, step, uniform, vec3, vec4 } from 'three/tsl';
import type { Huesos } from './huesos';
import { caida, type Caida } from './mangas';

const { damp, smoothstep } = THREE.MathUtils;
/** Desde aquí hacia fuera, en el modelo con los brazos estirados, la piel es de antebrazo y mano. */
const ANTEBRAZO = 0.25;
/** La mesa en que escribe, vista desde donde se sienta: lo que hay hasta su canto y lo alta que es (src/despacho.ts). */
const MESA = { canto: 0.338, alto: 0.398 };

/**
 * Quien lleva las manos juntas dentro de las mangas y puede separarlas para señalar, coger o dar algo. La tela cayó dos
 * veces, una en cada postura (blender/toga.py): aquí se pasa de una a otra a la vez que los brazos.
 */
export class Brazos {
  /** Pide que las separe; mientras no, vuelve a juntarlas. */
  separa = false;
  private cuanto = 0;
  private readonly mangas: Caida;
  /** La tercera caída: de 0 a 1, lo que está en la postura de escribir. */
  private readonly escritas: Caida;
  escribe = 0;
  /** De 0 a 1, si sus mangas tienen la mesa delante: no la atraviesan. */
  readonly enLaMesa = uniform(0);
  private readonly posturas: [THREE.Object3D, THREE.Quaternion][] = [];
  /** Con las manos juntas no se ven, y podrían asomar por la tela: no se dibujan. */
  private readonly sevenManos = uniform(0);

  constructor(modelo: THREE.Object3D, huesos: Huesos, separadas: THREE.AnimationClip, mesa?: { x: number; y: number; z: number; giro: number }) {
    for (const pista of separadas.tracks) {
      const [, nombre] = /mixamorig((?:Left|Right)(?:Arm|ForeArm|Hand)\w*)\.quaternion$/.exec(pista.name) ?? [];
      const hueso = nombre && huesos.get(nombre);
      if (hueso) this.posturas.push([hueso, new THREE.Quaternion().fromArray(pista.values)]);
    }
    this.mangas = caida(modelo, '_apoyo');
    this.escritas = caida(modelo, '_escribe');
    const vistos = new Set<THREE.Material>();
    modelo.traverse((o) => {
      if (!(o instanceof THREE.Mesh)) return;
      const material = o.material as THREE.MeshStandardNodeMaterial;
      if (/body$/.test(material.name) && !vistos.has(material)) {
        vistos.add(material);
        const brazo = positionGeometry.x.abs().greaterThan(ANTEBRAZO).and(this.sevenManos.lessThan(0.5));
        material.positionNode = select(brazo, vec3(0, 1, 0), positionLocal);
      }
    });
    if (mesa) this.frenar(modelo, mesa);
  }

  /**
   * Lo que de las mangas bajaría del tablero se queda posado encima, cada capa algo más arriba que la de debajo; y lo que
   * cuelga muy por debajo, junto al canto, se queda por delante de él, sin entrar.
   */
  private frenar(modelo: THREE.Object3D, mesa: { x: number; y: number; z: number; giro: number }) {
    const vistos = new Set<THREE.Material>();
    const origen = uniform(new THREE.Vector2(mesa.x, mesa.z));
    const frente = uniform(new THREE.Vector2(Math.sin(mesa.giro), Math.cos(mesa.giro)));
    const alto = uniform(mesa.y + MESA.alto);
    const canto = uniform(MESA.canto);
    modelo.traverse((o) => {
      if (!(o instanceof THREE.Mesh)) return;
      const material = o.material as THREE.MeshStandardNodeMaterial;
      // La piel no: a las manos las cuida quien las mueve, y así salían con las yemas cortadas.
      if (vistos.has(material) || /body$/.test(material.name)) return;
      vistos.add(material);
      const p = (material.positionNode ?? positionLocal) as typeof positionLocal;
      const w = modelWorldMatrix.mul(vec4(p, 1)).xyz;
      const delante = w.xz.sub(origen).dot(frente);
      const hundido = alto.sub(w.y).max(0);
      // Solo las mangas: la falda y las rodillas van por debajo de la mesa, que es su sitio.
      const manga = paso(0.17, 0.23, positionGeometry.x.abs()).mul(step(0.75, positionGeometry.y));
      const suya = manga.mul(this.enLaMesa).mul(step(canto, delante)).mul(step(0.0001, hundido));
      const cuelga = paso(0.05, 0.09, hundido).mul(paso(canto.add(0.04), canto.add(0.09), delante).oneMinus());
      const sube = hundido.add(w.y.sub(alto).add(0.4).max(0).mul(0.05)).mul(cuelga.oneMinus());
      // No del todo: en un solo plano, el forro del puño asomaba por la tela.
      const atras = frente.mul(delante.sub(canto).mul(cuelga).mul(0.86));
      const falta = vec3(atras.x.negate(), sube, atras.y.negate()).mul(suya);
      material.positionNode = p.add(modelWorldMatrixInverse.mul(vec4(falta, 0)).xyz);
    });
  }

  /** De 0, juntas, a 1, separadas. */
  get abiertos() {
    return smoothstep(this.cuanto, 0, 1);
  }

  /** Después de la animación y antes de los gestos. */
  actualizar(dt: number) {
    this.cuanto = damp(this.cuanto, this.separa ? 1 : 0, 3.2, dt);
    if (Math.abs(this.cuanto - (this.separa ? 1 : 0)) < 0.004) this.cuanto = this.separa ? 1 : 0;
    const k = this.abiertos;
    this.sevenManos.value = k > 0.03 ? 1 : 0;
    this.mangas.poner(k * (1 - this.escribe));
    this.escritas.poner(k * this.escribe);
    if (k > 0) for (const [hueso, meta] of this.posturas) hueso.quaternion.slerp(meta, k);
  }
}
