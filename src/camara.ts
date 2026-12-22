import * as THREE from 'three/webgpu';
import { leerCamara } from './entrada';

const SENSIBILIDAD = 0.005;
const ALTURA_MIRADA = 1.4;
const INCLINACION = { min: 0.05, max: 1.3 };
const DISTANCIA = { min: 2.5, max: 10 };

/** Cámara en tercera persona que orbita alrededor de un objetivo. */
export class CamaraOrbital {
  readonly camara = new THREE.PerspectiveCamera(50, 1, 0.1, 500);
  /** Giro horizontal; el movimiento de la protagonista es relativo a él. */
  giro = 0;
  private inclinacion = 0.35;
  private distanciaPedida = 6;
  private distancia = 6;
  private readonly mirada = new THREE.Vector3();
  private readonly destino = new THREE.Vector3();
  private iniciada = false;

  ajustarTamano(ancho: number, alto: number) {
    this.camara.aspect = ancho / alto;
    this.camara.updateProjectionMatrix();
  }

  actualizar(objetivo: THREE.Vector3, dt: number) {
    const gesto = leerCamara();
    const { clamp, damp } = THREE.MathUtils;
    this.giro -= gesto.giroX * SENSIBILIDAD;
    this.inclinacion = clamp(
      this.inclinacion + gesto.giroY * SENSIBILIDAD,
      INCLINACION.min,
      INCLINACION.max,
    );
    this.distanciaPedida = clamp(
      this.distanciaPedida + gesto.zoom * 0.6,
      DISTANCIA.min,
      DISTANCIA.max,
    );
    this.distancia = damp(this.distancia, this.distanciaPedida, 10, dt);

    this.destino.copy(objetivo);
    this.destino.y += ALTURA_MIRADA;
    if (this.iniciada) this.mirada.lerp(this.destino, 1 - Math.exp(-12 * dt));
    else this.mirada.copy(this.destino);
    this.iniciada = true;

    const plano = Math.cos(this.inclinacion) * this.distancia;
    this.camara.position.set(
      this.mirada.x + Math.sin(this.giro) * plano,
      this.mirada.y + Math.sin(this.inclinacion) * this.distancia,
      this.mirada.z + Math.cos(this.giro) * plano,
    );
    this.camara.lookAt(this.mirada);
  }
}
