import * as THREE from 'three/webgpu';
import {
  BRDF_GGX,
  BRDF_Lambert,
  bitangentView,
  diffuseColor,
  float,
  mix,
  normalView,
  normalViewGeometry,
  positionViewDirection,
  roughness,
  smoothstep,
  uniform,
  vec3,
} from 'three/tsl';

type Vec3 = THREE.Node<'vec3'>;
type Suma = Vec3 & { addAssign(valor: Vec3): void };

/** Los datos de una luz con sus tipos de verdad: Three.js los declara como nodos sin tipo. */
function leer(entrada: THREE.LightingModelDirectInput) {
  return {
    direccion: entrada.lightDirection as Vec3,
    luz: entrada.lightColor as Vec3,
    difusa: entrada.reflectedLight.directDiffuse as Suma,
    reflejo: entrada.reflectedLight.directSpecular as Suma,
  };
}

const lambert = (color: Vec3) => BRDF_Lambert({ diffuseColor: color }) as unknown as Vec3;

/** Cuánto se cuela la luz bajo la piel en rojo, verde y azul: el rojo llega más lejos. */
const PIEL_ALCANCE = vec3(0.34, 0.18, 0.12);
/** Brillo fino de la grasa de la piel, encima del suyo. */
const PIEL_GRASA = 0.38;
const PIEL_GRASA_RUGOSIDAD = 0.34;
/** Con polvos la luz se cuela menos y la grasa solo asoma donde la textura de brillo lo dice. */
const EMPOLVADA_ALCANCE = vec3(0.21, 0.125, 0.085);

class LuzPiel extends THREE.PhysicalLightingModel {
  constructor(
    private readonly empolvada: boolean,
    private readonly grasa: number,
  ) {
    super();
  }

  override direct(entrada: THREE.LightingModelDirectInput, builder: THREE.NodeBuilder) {
    const { direccion, luz: entera, difusa, reflejo } = leer(entrada);
    // Una luz de detrás solo rozaría el borde de la piel, y ahí deja puntos sueltos encendidos.
    const detras = smoothstep(0.1, -0.3, positionViewDirection.dot(direccion));
    const borde = smoothstep(0.45, 0.1, normalView.dot(positionViewDirection));
    const luz = entera.mul(detras.mul(borde).mul(this.empolvada ? 0.35 : 1).oneMinus()).toVar();
    super.direct({ ...entrada, lightColor: luz }, builder);
    // La luz que entra y sale por otro sitio no distingue poros: se usa el relieve suavizado.
    const suave = mix(normalView, normalViewGeometry, 0.6).normalize() as Vec3;
    const cara = suave.dot(direccion);
    const alcance = this.empolvada ? EMPOLVADA_ALCANCE : PIEL_ALCANCE;
    const llega = vec3(cara).add(alcance).div(alcance.add(1)).clamp();
    const dispersa = llega.pow(1.5).sub(vec3(cara.clamp())).max(0);
    difusa.addAssign(dispersa.mul(luz).mul(lambert(diffuseColor.rgb)));
    const grasa: Vec3 = BRDF_GGX({ lightDirection: direccion, f0: vec3(0.028), f90: float(1), roughness: float(PIEL_GRASA_RUGOSIDAD) }) as unknown as Vec3;
    const cuanta = this.empolvada ? smoothstep(0.62, 0.36, roughness as unknown as THREE.Node<'float'>).mul(1.7).add(0.2) : float(1);
    reflejo.addAssign(normalView.dot(direccion).clamp().mul(luz).mul(grasa).mul(cuanta).mul(uniform(PIEL_GRASA * this.grasa)));
  }
}

/** Fuerza de los dos reflejos del pelo: el de fuera, blanco, y el que lo atraviesa, de su color. */
const PELO_FUERA = 0.03;
const PELO_DENTRO = 0.42;

class LuzPelo extends THREE.PhysicalLightingModel {
  constructor(
    private readonly hebras: number,
    private readonly lustre: number,
    private readonly vuelta: number,
    private readonly alSol: Vec3,
  ) {
    super();
  }

  override direct(entrada: THREE.LightingModelDirectInput) {
    const { direccion, luz, difusa, reflejo } = leer(entrada);
    // El pelo es un cilindro: refleja la luz en una banda atravesada a la hebra, no en una mancha.
    // Si la malla trae su tangente, corre suave por ella; si no, cada triángulo da la suya.
    const hebra = bitangentView as unknown as Vec3;
    const color = diffuseColor.rgb.mul(this.alSol) as Vec3;
    const medio = direccion.add(positionViewDirection).normalize();
    const banda = (corre: THREE.Node<'float'>, cierra: number) => {
      const eje = hebra.add(normalView.mul(corre)).normalize();
      const alinea = eje.dot(medio);
      return alinea.mul(alinea).oneMinus().max(0).sqrt().pow(cierra).mul(smoothstep(-1, 0, alinea));
    };
    // Cada hebra desvía un poco la banda: así se rompe en hilos.
    const suelta = color.g.mul(uniform(this.hebras)).fract().sub(0.5).mul(0.16);
    const cara = normalView.dot(direccion);
    const envuelve = mix(cara, 1, uniform(this.vuelta)).clamp();
    difusa.addAssign(envuelve.mul(luz).mul(lambert(color)).mul(0.85));
    const brillo = vec3(banda(suelta.add(0.08), 110))
      .mul(PELO_FUERA)
      .add(color.mul(banda(suelta.sub(0.12), 22)).mul(PELO_DENTRO));
    reflejo.addAssign(brillo.mul(smoothstep(-0.1, 0.5, cara)).mul(luz).mul(uniform(this.lustre)));
  }
}

/** Piel: la luz se cuela un poco por debajo y sale rojiza donde empieza la sombra. */
export class MaterialPiel extends THREE.MeshStandardNodeMaterial {
  static override get type() {
    return 'MaterialPiel';
  }

  /** Con polvos se cuela menos luz por la piel y brilla menos. */
  empolvada = false;
  /** Cuánto brilla: menos la piel curtida, de poro seco. */
  grasa = 1;

  // Three.js no distingue un número de otro al repartir programas, y estos van con él.
  override customProgramCacheKey() {
    return `${super.customProgramCacheKey()}/${this.empolvada}/${this.grasa}`;
  }

  override setupLightingModel() {
    return new LuzPiel(this.empolvada, this.grasa);
  }
}

/** Pelo con reflejos alargados. La textura tiene que correr de la raíz a la punta. */
export class MaterialPelo extends THREE.MeshStandardNodeMaterial {
  static override get type() {
    return 'MaterialPelo';
  }

  /** Cuánto cambia el brillo de un hilo a otro según su color: el pelo negro necesita mucho más. */
  hebras = 2.2;
  /** Fuerza de los reflejos. */
  lustre = 1;
  /** Cuánto da la vuelta la luz hacia la parte en sombra. */
  vuelta = 0.3;
  /** Lo que cambia su color a la luz directa: si se aclara para la sombra, al sol hay que deshacerlo. */
  alSol: Vec3 = vec3(1);

  override customProgramCacheKey() {
    return `${super.customProgramCacheKey()}/${this.hebras}/${this.lustre}/${this.vuelta}`;
  }

  override setupLightingModel() {
    return new LuzPelo(this.hebras, this.lustre, this.vuelta, this.alSol);
  }
}
