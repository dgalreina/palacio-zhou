import * as THREE from 'three/webgpu';
import { faceDirection, normalMap, texture, uv, vec2, vec3 } from 'three/tsl';
import { MOVIL } from './equipo';

const LUZ_CIELO = 1.5;
/** Bajo techo la luz viene de lámparas y paredes ocres, no del cielo azul. */
const LUZ_SALON = new THREE.Color(1.14, 1, 0.88);
const DISTANCIA_PUNTAS = MOVIL ? 2.5 : 5;
/** Más lejos basta el pelo liso que hay debajo de los mechones. */
const DISTANCIA_MECHONES = MOVIL ? 9 : 14;
const BLANCO = new THREE.Color(1, 1, 1);
/** Repeticiones de la trama en la textura de la ropa: hilos de medio milímetro. */
const TRAMA_REPITE = 170;
const TRAMA_FUERZA = 0.55;
let trama: THREE.DataTexture | undefined;

/** Relieve de un tejido liso: hilos que pasan por encima y por debajo, uno sí y otro no. */
function crearTrama() {
  const lado = 64;
  const hilos = 8;
  const altura = (x: number, y: number) => {
    const u = ((x + lado) % lado) / lado * hilos;
    const v = ((y + lado) % lado) / lado * hilos;
    const encima = (Math.floor(u) + Math.floor(v)) % 2 === 0;
    const [ancho, largo] = encima ? [u % 1, v % 1] : [v % 1, u % 1];
    return Math.sqrt(Math.max(1 - (2 * ancho - 1) ** 2, 0)) * (0.55 + 0.45 * Math.sin(Math.PI * largo));
  };
  const datos = new Uint8Array(lado * lado * 4);
  for (let y = 0; y < lado; y++) {
    for (let x = 0; x < lado; x++) {
      const n = new THREE.Vector3(altura(x - 1, y) - altura(x + 1, y), altura(x, y - 1) - altura(x, y + 1), 1).normalize();
      datos.set([n.x, n.y, n.z, 1].map((c) => Math.round((c * 0.5 + 0.5) * 255)), (y * lado + x) * 4);
    }
  }
  const textura = new THREE.DataTexture(datos, lado, lado);
  textura.wrapS = textura.wrapT = THREE.RepeatWrapping;
  textura.magFilter = THREE.LinearFilter;
  textura.minFilter = THREE.LinearMipmapLinearFilter;
  textura.generateMipmaps = true;
  textura.anisotropy = 4;
  textura.needsUpdate = true;
  return textura;
}

/** Suma la trama del tejido, que solo se ve de cerca, al relieve de los pliegues. */
function tejer(material: THREE.MeshStandardMaterial) {
  trama ??= crearTrama();
  const tejido = new THREE.MeshStandardNodeMaterial();
  THREE.MeshStandardMaterial.prototype.copy.call(tejido, material);
  tejido.name = material.name;
  const pliegues = texture(material.normalMap!).xyz.mul(2).sub(1);
  const hilos = texture(trama, uv().mul(TRAMA_REPITE)).xyz.mul(2).sub(1);
  const suma = vec3(pliegues.xy.add(hilos.xy.mul(TRAMA_FUERZA)), pliegues.z).normalize();
  tejido.normalNode = normalMap(suma.mul(0.5).add(0.5), vec2(material.normalScale.x, material.normalScale.y));
  return tejido;
}

/**
 * Las tiras de pelo vistas por detrás cogerían la luz del lado contrario y saldrían
 * manchas de otro tono: su luz es la de la melena, vuelta hacia la cámara.
 */
function peinar(material: THREE.MeshStandardMaterial) {
  const pelo = new THREE.MeshStandardNodeMaterial();
  THREE.MeshStandardMaterial.prototype.copy.call(pelo, material);
  pelo.name = material.name;
  const normal = normalMap(texture(material.normalMap!), vec2(material.normalScale.x, material.normalScale.y)).mul(faceDirection);
  pelo.normalNode = vec3(normal.xy, normal.z.abs());
  return pelo;
}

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
        if (o.material.name === 'ropa' && o.material.normalMap) o.material = tejer(o.material);
        if (o.material.name === 'melena' && o.material.normalMap) o.material = peinar(o.material);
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
