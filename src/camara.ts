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
/**
 * Al conversar se acerca a las dos caras. `abre`: cuánto se aparta de la espalda de ella, en radianes; en una pantalla
 * alargada, menos, que de lado no cabrían los dos. `mira`: a qué altura. `aire`: lo que deja a los lados.
 */
const CHARLA = {
  apaisada: { abre: 1.2, mira: 1.48, aire: 0.3 },
  vertical: { abre: 0.65, mira: 1.32, aire: 0.13 },
  inclinacion: 0.05,
  alto: 0.5,
};
/** Con más gente en la charla: a menos de esto de la línea de la mirada, en metros, alguien tapa una cara; y lo que cuesta. */
const ESTORBA = 0.45;
const TAPADA = 6;
/** Si ya mira a los dos desde un ángulo así respecto a la espalda de ella, no hace falta moverse al cambiar quien habla. */
const VALE = [0.55, 1.75] as const;
/** Lo deprisa que se coloca para la charla, y lo que tarda en volver a ir pegada a ella. */
const RITMO_CHARLA = 2.6;
const VUELTA = 1.6;
/** Segundos que tarda en llegar a un sitio fijo, y lo que se levanta por el camino, para no atravesarla a ella. */
const TARDA = 1.7;
const PASA_POR_ENCIMA = 0.45;

/** Cámara en tercera persona que orbita alrededor de un objetivo. */
export class CamaraOrbital {
  readonly camara = new THREE.PerspectiveCamera(50, 1, 0.1, 900);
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
  private conversaba?: THREE.Vector3;
  /** Se está colocando para la charla; en cuanto quien juega mueve la cámara, manda quien juega. */
  private colocando = false;
  private rumbo = 0;
  /** Hasta dónde se aleja ahora mismo, y lo que queda (de 1 a 0) de la vuelta desde una charla. */
  private alcance = 6;
  private calma = 0;
  /** En su cuarto atraviesa paredes y techo, que no se dibujan (src/maqueta.ts), y solo la para el suelo, a esta altura. */
  suelo?: number;
  /** Lo más que se aleja donde está ella. */
  tope = Infinity;
  private sala = DISTANCIA.max;
  /** Un sitio fijo desde el que mirar, como al tocar la cítara: va hasta él y, cuando se quita, vuelve. */
  fija?: { ojo: THREE.Vector3; mira: THREE.Vector3 };
  private ultimaFija?: { ojo: THREE.Vector3; mira: THREE.Vector3 };
  private va = 0;
  private readonly haciaFija = new THREE.Vector3();

  constructor(private readonly bloques: readonly Bloque[]) {}

  /** Distancia real a la protagonista, ya recortada por los muros. */
  get cercania() {
    return this.distancia;
  }

  /** Está en un sitio fijo, o yendo, o volviendo. */
  get fijandose() {
    return this.va > 0;
  }

  /** Apunta la cámara con esa inclinación y dice cuánto puede alejarse. */
  private probar(inclinacion: number, maxima: number) {
    const plano = Math.cos(inclinacion);
    this.direccion.set(Math.sin(this.giro) * plano, Math.sin(inclinacion), Math.cos(this.giro) * plano);
    if (this.suelo !== undefined) return this.direccion.y < 0 ? Math.min(maxima, Math.max(0, this.mirada.y - this.suelo - MARGEN) / -this.direccion.y) : maxima;
    return distanciaLibre(this.bloques, this.mirada, this.direccion, maxima, MARGEN);
  }

  /** Lo próximo que mire, de golpe, sin ir hasta allí. */
  saltar(giro: number, fija?: { ojo: THREE.Vector3; mira: THREE.Vector3 }) {
    this.giro = giro;
    this.fija = this.ultimaFija = fija;
    this.va = fija ? 1 : 0;
    this.iniciada = false;
    this.sala = Math.min(this.tope, DISTANCIA.max);
    this.distancia = Math.min(this.distancia, this.sala);
  }

  ajustarTamano(ancho: number, alto: number) {
    this.camara.aspect = ancho / alto;
    this.camara.updateProjectionMatrix();
  }

  private get plano() {
    return this.camara.aspect > 1 ? CHARLA.apaisada : CHARLA.vertical;
  }

  /** A qué distancia caben las dos cabezas, vistas desde ese giro. */
  private encuadre(ella: THREE.Vector3, otro: THREE.Vector3, giro: number) {
    const [dx, dz] = [(ella.x - otro.x) / 2, (ella.z - otro.z) / 2];
    const lado = Math.abs(dx * Math.cos(giro) - dz * Math.sin(giro));
    const fondo = Math.abs(dx * Math.sin(giro) + dz * Math.cos(giro));
    const alto = Math.tan(THREE.MathUtils.degToRad(this.camara.fov / 2));
    return Math.max((lado + this.plano.aire) / (alto * this.camara.aspect), CHARLA.alto / alto) + fondo;
  }

  /** A cuántas de las dos caras taparía alguien mirando desde ahí. */
  private tapadas(ella: THREE.Vector3, otro: THREE.Vector3, resto: readonly THREE.Vector3[], giro: number, lejos: number) {
    const x = (ella.x + otro.x) / 2 + Math.sin(giro) * lejos;
    const z = (ella.z + otro.z) / 2 + Math.cos(giro) * lejos;
    let cuantas = 0;
    for (const cara of [ella, otro]) {
      const [dx, dz] = [cara.x - x, cara.z - z];
      const largo = Math.hypot(dx, dz);
      const tapa = (p: THREE.Vector3) => {
        const avance = ((p.x - x) * dx + (p.z - z) * dz) / largo;
        return avance > -ESTORBA && avance < largo && Math.abs((p.x - x) * dz - (p.z - z) * dx) / largo < ESTORBA;
      };
      if (resto.some(tapa)) cuantas++;
    }
    return cuantas;
  }

  /** Desde qué lado mirar a los dos: el que pille más a mano, salvo que haya un muro o se ponga alguien por medio. */
  private elegirLado(ella: THREE.Vector3, otro: THREE.Vector3, resto: readonly THREE.Vector3[]) {
    const eje = Math.atan2(ella.x - otro.x, ella.z - otro.z);
    const { abre } = this.plano;
    const giro = this.giro;
    let mejor = Infinity;
    const lados = [eje - abre, eje + abre];
    if (resto.length) {
      const ahora = Math.abs(Math.atan2(Math.sin(giro - eje), Math.cos(giro - eje)));
      if (this.conversaba && ahora > VALE[0] && ahora < VALE[1]) lados.push(giro);
      // Entre varios, a veces solo se ve bien algo más de frente o más de espaldas.
      for (const mas of [-0.5, 0.4, 0.7]) lados.push(eje - abre - mas, eje + abre + mas);
    }
    for (const rumbo of lados) {
      this.giro = rumbo;
      const hace = this.encuadre(ella, otro, rumbo);
      const coste = Math.abs(Math.atan2(Math.sin(rumbo - giro), Math.cos(rumbo - giro))) + 10 * (hace - this.probar(CHARLA.inclinacion, hace)) + TAPADA * this.tapadas(ella, otro, resto, rumbo, hace);
      if (coste < mejor) [mejor, this.rumbo] = [coste, rumbo];
    }
    this.giro = giro;
  }

  /** `otro`: con quién está conversando. `resto`: los demás de la charla, que pueden ponerse por medio. */
  actualizar(objetivo: THREE.Vector3, dt: number, otro?: THREE.Vector3, resto: readonly THREE.Vector3[] = []) {
    const leido = leerCamara();
    const gesto = this.fija ? { giroX: 0, giroY: 0, zoom: 0 } : leido;
    const { clamp, damp } = THREE.MathUtils;
    this.giro -= gesto.giroX * SENSIBILIDAD;
    this.inclinacion = clamp(
      this.inclinacion + gesto.giroY * SENSIBILIDAD,
      INCLINACION.min,
      INCLINACION.max,
    );
    if (gesto.zoom) this.distanciaPedida = Math.min(this.distanciaPedida, this.sala);
    // Al entrar en una sala pequeña se arrima desde donde está: sin muros que la paren, primero se alejaría.
    if (this.tope < Infinity) this.sala = Math.min(this.sala, Math.max(this.tope, this.distancia));
    this.sala = damp(this.sala, Math.min(this.tope, DISTANCIA.max), 3, dt);
    this.distanciaPedida = clamp(
      this.distanciaPedida + gesto.zoom * 0.6,
      DISTANCIA.min,
      DISTANCIA.max,
    );

    this.destino.copy(objetivo);
    this.destino.y += ALTURA_MIRADA;
    let pedida = Math.min(this.distanciaPedida, this.sala);
    if (otro) {
      this.destino.lerpVectors(objetivo, otro, 0.5).y += this.plano.mira;
      if (!this.conversaba) this.colocando = true;
      // Al cambiar quien habla se mira otra vez, salvo que quien juega ya la haya puesto a su gusto.
      if (!this.conversaba || (resto.length && this.conversaba !== otro && this.colocando)) this.elegirLado(objetivo, otro, resto);
      if (Math.abs(gesto.giroX) + Math.abs(gesto.giroY) > 2) this.colocando = false;
      if (this.colocando) {
        const falta = Math.atan2(Math.sin(this.rumbo - this.giro), Math.cos(this.rumbo - this.giro));
        this.giro += falta * (1 - Math.exp(-RITMO_CHARLA * dt));
        this.inclinacion = damp(this.inclinacion, CHARLA.inclinacion, RITMO_CHARLA, dt);
      }
      pedida = this.encuadre(objetivo, otro, this.giro);
    }
    this.conversaba = otro;
    this.calma = otro ? 1 : Math.max(0, this.calma - dt / VUELTA);
    this.alcance = this.calma ? damp(this.alcance, pedida, RITMO_CHARLA, dt) : pedida;
    const sigue = otro ? RITMO_CHARLA : THREE.MathUtils.lerp(12, RITMO_CHARLA, this.calma);
    if (this.iniciada) this.mirada.lerp(this.destino, 1 - Math.exp(-sigue * dt));
    else this.mirada.copy(this.destino);
    this.iniciada = true;

    // En un rincón no cabría detrás de ella: se levanta hasta donde haya sitio.
    const holgura = Math.min(HOLGURA, this.alcance);
    let quiere = 0;
    let mejor = -1;
    for (const alza of ALZAS) {
      const cabe = this.probar(Math.min(this.inclinacion + alza, INCLINACION.max), this.alcance);
      if (cabe > mejor + 0.2) [mejor, quiere] = [cabe, alza];
      if (cabe >= holgura) break;
    }
    this.alza = damp(this.alza, quiere, 5, dt);
    const libre = this.probar(Math.min(this.inclinacion + this.alza, INCLINACION.max), this.alcance);
    // Se acerca de golpe para no atravesar el muro y se aleja con suavidad.
    this.distancia = Math.min(libre, damp(this.distancia, libre, 6, dt));
    this.camara.position.copy(this.mirada).addScaledVector(this.direccion, this.distancia);
    this.va = clamp(this.va + (this.fija ? dt : -dt) / TARDA, 0, 1);
    this.ultimaFija = this.fija ?? this.ultimaFija;
    if (!this.va || !this.ultimaFija) return this.camara.lookAt(this.mirada);
    const k = THREE.MathUtils.smootherstep(this.va, 0, 1);
    this.camara.position.lerp(this.ultimaFija.ojo, k).y += PASA_POR_ENCIMA * Math.sin(Math.PI * k);
    this.camara.lookAt(this.haciaFija.lerpVectors(this.mirada, this.ultimaFija.mira, k));
  }
}
