import * as THREE from 'three/webgpu';
import { leerMovimiento } from './entrada';

const ANDAR = 2.2;
const DEPRISA = 4.5;

/** La protagonista. El origen del grupo está en los pies y mira hacia +Z. */
export class Jugadora {
  readonly grupo = new THREE.Group();
  private readonly velocidad = new THREE.Vector3();
  private readonly pedida = new THREE.Vector3();

  constructor() {
    // Maniquí provisional hasta la fase 3.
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
    this.grupo.add(cuerpo, cabeza, nariz);
    this.grupo.traverse((o) => (o.castShadow = true));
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
    this.grupo.position.addScaledVector(this.velocidad, dt);

    if (this.pedida.lengthSq() > 0) {
      const rumbo = Math.atan2(this.pedida.x, this.pedida.z);
      const actual = this.grupo.rotation.y;
      // Diferencia llevada a [-π, π] para girar siempre por el lado corto.
      const diferencia = Math.atan2(Math.sin(rumbo - actual), Math.cos(rumbo - actual));
      this.grupo.rotation.y = actual + diferencia * (1 - Math.exp(-10 * dt));
    }
  }
}
