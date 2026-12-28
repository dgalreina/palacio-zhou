import * as THREE from 'three/webgpu';

/** Grados que dobla cada falange en un puño, de la primera a la última. */
const PUNO = [58, 72, 38] as const;

export const LADO = new THREE.Vector3(1, 0, 0);
export const ALTO = new THREE.Vector3(0, 1, 0);
export const FRENTE = new THREE.Vector3(0, 0, 1);

/**
 * Los huesos de alguien, para sumar gestos y pasos a su postura de reposo. La animación solo escribe lo que cambia:
 * por eso cada fotograma hay que devolverle los huesos como los dejó (`retirar`) antes de que siga.
 */
export class Huesos {
  readonly esqueleto: THREE.Skeleton;
  private readonly todos = new Map<string, THREE.Object3D>();
  private readonly limpios = new Map<THREE.Object3D, { giro: THREE.Quaternion; sitio: THREE.Vector3 }>();
  private readonly q = new THREE.Quaternion();
  private readonly eje = new THREE.Vector3();

  constructor(
    modelo: THREE.Object3D,
    private readonly grupo: THREE.Object3D,
  ) {
    let esqueleto: THREE.Skeleton | undefined;
    modelo.traverse((o) => {
      if (o instanceof THREE.SkinnedMesh) esqueleto ??= o.skeleton;
    });
    this.esqueleto = esqueleto!;
    for (const hueso of this.esqueleto.bones) {
      this.todos.set(hueso.name.replace(/^mixamorig/, ''), hueso);
      this.limpios.set(hueso, { giro: hueso.quaternion.clone(), sitio: hueso.position.clone() });
    }
  }

  get(nombre: string) {
    return this.todos.get(nombre);
  }

  /** Antes de la animación. */
  retirar() {
    for (const [hueso, { giro, sitio }] of this.limpios) {
      hueso.quaternion.copy(giro);
      hueso.position.copy(sitio);
    }
  }

  /** Después de la animación y antes de sumar nada. */
  guardar() {
    for (const [hueso, { giro, sitio }] of this.limpios) {
      giro.copy(hueso.quaternion);
      sitio.copy(hueso.position);
    }
  }

  /** Cierra la mano en un puño, de 0 a 1. Se dobla por los nudillos y no por el eje de cada hueso, que viene torcido. */
  cerrarMano(lado: 'Left' | 'Right', cuanto: number) {
    const hueso = (n: string) => this.todos.get(`${lado}Hand${n}`)!;
    const en = (n: string) => hueso(n).getWorldPosition(new THREE.Vector3());
    const largo = en('Middle1').sub(hueso('').getWorldPosition(this.eje));
    const bisagra = en('Index1').sub(en('Pinky1')).normalize();
    // Que al girar los dedos vayan hacia la palma.
    if (lado === 'Left') bisagra.negate();
    const doblar = (n: string, eje: THREE.Vector3, grados: number) => {
      hueso(n).parent!.getWorldQuaternion(this.q).invert();
      this.eje.copy(eje).applyQuaternion(this.q);
      hueso(n).quaternion.premultiply(this.q.setFromAxisAngle(this.eje, THREE.MathUtils.degToRad(grados * cuanto)));
    };
    for (const dedo of ['Index', 'Middle', 'Ring', 'Pinky']) PUNO.forEach((grados, i) => doblar(`${dedo}${i + 1}`, bisagra, grados));
    // El pulgar cruza por delante de los dedos.
    const cruza = largo.normalize().multiplyScalar(lado === 'Left' ? 1 : -1);
    doblar('Thumb1', cruza, 28);
    doblar('Thumb2', cruza, 38);
    doblar('Thumb3', cruza, 30);
  }

  /** Gira un hueso alrededor de un eje de la persona: su lado, su vertical o su frente. */
  girar(nombre: string, eje: THREE.Vector3, grados: number) {
    const hueso = this.todos.get(nombre);
    if (!hueso || Math.abs(grados) < 0.01) return;
    hueso.parent!.updateWorldMatrix(true, false);
    hueso.parent!.getWorldQuaternion(this.q).invert();
    this.eje.copy(eje).applyQuaternion(this.grupo.quaternion).applyQuaternion(this.q);
    hueso.quaternion.premultiply(this.q.setFromAxisAngle(this.eje, THREE.MathUtils.degToRad(grados)));
  }
}
