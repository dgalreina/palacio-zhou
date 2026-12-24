import * as THREE from 'three/webgpu';
import { distanciaLibre, type Bloque } from './colisiones';
import { leerCamara } from './entrada';

const SENSIBILIDAD = 0.005;
const ALTURA_MIRADA = 1.4;
const INCLINACION = { min: -0.25, max: 1.3 };
/** Hueco que se deja entre la cámara y los muros. */
const MARGEN = 0.2;
/** Con menos distancia que esta, ella tapa la pantalla o desaparece. */
const HOLGURA = 1.9;
const ALZAS = [0, 0.2, 0.4];
const DISTANCIA = { min: 2.5, max: 10 };

/** Cámara en tercera persona que orbita alrededor de un objetivo. */
export class CamaraOrbital {
  readonly camara = new THREE.PerspectiveCamera(50, 1, 0.1, 500);
  /** Giro horizontal; el movimiento de la protagonista es relativo a él. */
  giro = 0;
  private inclinacion = 0.12;
  private distanciaPedida = 6;
  private distancia = 6;
  private readonly direccion = new THREE.Vector3();
  private readonly mirada = new THREE.Vector3();
  private readonly destino = new THREE.Vector3();
  private iniciada = false;
  /** Lo que se levanta de más por falta de sitio. */
  private alza = 0;

  constructor(private readonly bloques: readonly Bloque[]) {}

  /** Distancia real a la protagonista, ya recortada por los muros. */
  get cercania() {
    return this.distancia;
  }

  /** Apunta la cámara con esa inclinación y dice cuánto puede alejarse. */
  private probar(inclinacion: number) {
    const plano = Math.cos(inclinacion);
    this.direccion.set(Math.sin(this.giro) * plano, Math.sin(inclinacion), Math.cos(this.giro) * plano);
    return distanciaLibre(this.bloques, this.mirada, this.direccion, this.distanciaPedida, MARGEN);
  }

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

    this.destino.copy(objetivo);
    this.destino.y += ALTURA_MIRADA;
    if (this.iniciada) this.mirada.lerp(this.destino, 1 - Math.exp(-12 * dt));
    else this.mirada.copy(this.destino);
    this.iniciada = true;

    // En un rincón no cabría detrás de ella: se levanta hasta donde haya sitio.
    const holgura = Math.min(HOLGURA, this.distanciaPedida);
    let quiere = 0;
    let mejor = -1;
    for (const alza of ALZAS) {
      const cabe = this.probar(Math.min(this.inclinacion + alza, INCLINACION.max));
      if (cabe > mejor + 0.2) [mejor, quiere] = [cabe, alza];
      if (cabe >= holgura) break;
    }
    this.alza = damp(this.alza, quiere, 5, dt);
    const libre = this.probar(Math.min(this.inclinacion + this.alza, INCLINACION.max));
    // Se acerca de golpe para no atravesar el muro y se aleja con suavidad.
    this.distancia = Math.min(libre, damp(this.distancia, libre, 6, dt));
    this.camara.position.copy(this.mirada).addScaledVector(this.direccion, this.distancia);
    this.camara.lookAt(this.mirada);
  }
}
