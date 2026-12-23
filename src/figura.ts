import * as THREE from 'three/webgpu';
import { MOVIL } from './equipo';

const LUZ_CIELO = 1.5;
/** Bajo techo la luz viene de lámparas y paredes ocres, no del cielo azul. */
const LUZ_SALON = new THREE.Color(1.14, 1, 0.88);
const DISTANCIA_PUNTAS = MOVIL ? 2.5 : 5;
/** Más lejos basta el pelo liso que hay debajo de los mechones. */
const DISTANCIA_MECHONES = MOVIL ? 9 : 14;
const BLANCO = new THREE.Color(1, 1, 1);

/** Materiales de una persona, que cambian con la luz del sitio donde está. */
export class Figura {
  private readonly colores = new Map<THREE.MeshStandardMaterial, THREE.Color>();
  private readonly tinte = new THREE.Color();
  /** Pelos sueltos semitransparentes: solo se aprecian de cerca. */
  private readonly puntas: THREE.Object3D[] = [];
  private readonly mechones: THREE.Object3D[] = [];

  constructor(modelo: THREE.Object3D, cielo: THREE.Texture) {
    const pelo: THREE.Mesh[] = [];
    modelo.traverse((o) => {
      o.castShadow = o.receiveShadow = true;
      // El volumen de una malla animada no se actualiza y desaparecería a ratos.
      o.frustumCulled = false;
      if (o instanceof THREE.Mesh) {
        o.material.envMap = cielo;
        this.colores.set(o.material, o.material.color.clone());
        if (o.material.name === 'melena') pelo.push(o);
        // La textura del pelo se repite a lo ancho, pero de la punta no se pasa a la raíz.
        if (/^(pelo|melena)/.test(o.material.name) && o.material.map) {
          o.material.map.wrapT = THREE.ClampToEdgeWrapping;
          o.material.map.anisotropy = 8;
        }
      }
    });
    for (const malla of pelo) this.suavizar(malla);
  }

  /**
   * El pelo son cientos de tiras con transparencia. Se dibuja dos veces: el
   * núcleo opaco, que sí ordena bien por profundidad, y encima las puntas finas.
   */
  private suavizar(malla: THREE.Mesh) {
    const nucleo = malla.material as THREE.MeshStandardMaterial;
    const puntas = nucleo.clone();
    Object.assign(nucleo, { transparent: false, depthWrite: true, alphaTest: 0.38, alphaToCoverage: true });
    Object.assign(puntas, { transparent: true, depthWrite: false, alphaTest: 0.02 });
    const copia = malla.clone();
    copia.material = puntas;
    copia.castShadow = false;
    copia.renderOrder = 1;
    malla.parent!.add(copia);
    this.puntas.push(copia);
    this.mechones.push(malla);
    this.colores.set(puntas, puntas.color.clone());
  }

  /** Quita lo que a esa distancia no se nota. */
  detallar(distancia: number) {
    for (const malla of this.puntas) malla.visible = distancia < DISTANCIA_PUNTAS;
    for (const malla of this.mechones) malla.visible = distancia < DISTANCIA_MECHONES;
  }

  /** `claridad`: 1 al aire libre y menos cuanto más dentro. */
  iluminar(claridad: number) {
    this.tinte.lerpColors(BLANCO, LUZ_SALON, THREE.MathUtils.clamp((1 - claridad) / 0.55, 0, 1));
    for (const [material, color] of this.colores) {
      material.envMapIntensity = LUZ_CIELO * claridad;
      material.color.copy(color).multiply(this.tinte);
    }
  }
}
