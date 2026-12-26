import type * as THREE from 'three/webgpu';

import { alta } from './calidad';

/** Por debajo de esto, en imágenes por segundo, se dibuja con menos puntos. En alta sobran puntos: antes, que vaya fluido. */
const JUSTO = alta ? 50 : 40;
/** Y si va así de holgado, se prueba a volver a subir. */
const SOBRADO = alta ? 57 : 52;
/** Ni con los puntos justos llega a esto: es demasiado para el equipo. */
const AHOGO = 28;
const PASO = 0.85;
/** De la resolución de partida, lo mínimo a lo que se baja. */
const MINIMA = 0.55;
/** Lo que dura cada medida y lo que se deja pasar al empezar, en segundos: la gráfica aún se está asentando. */
const MEDIDA = 1.5;
const ARRANQUE = 3;

/**
 * La resolución: toda la que se pueda. Si el equipo no llega se baja poco a poco, y en
 * cuanto puede se recupera. Si bajarla no ayuda (en un móvil ahorrando batería, que va
 * siempre a 30), se deja como estaba: sería perder imagen a cambio de nada.
 */
export class Nitidez {
  private actual: number;
  private imagenes = 0;
  private tiempo = -ARRANQUE;
  /** El último cambio, pendiente de ver si ha servido. */
  private prueba: { antes: number; fps: number } | null = null;
  private esperaBajar = 0;
  private esperaSubir = 0;
  private castigo = 20;
  private ahogos = 0;
  /** Se llama una vez si el equipo no puede ni con la resolución más baja. */
  alAhogarse?: () => void;

  constructor(
    private readonly renderer: THREE.WebGPURenderer,
    private readonly maxima: number,
  ) {
    this.actual = maxima;
    renderer.setPixelRatio(maxima);
  }

  /** De toda la resolución que podría usar, de 0 a 1, la que usa ahora. */
  get parte() {
    return this.actual / this.maxima;
  }

  private poner(resolucion: number) {
    this.actual = Math.min(this.maxima, Math.max(this.maxima * MINIMA, resolucion));
    this.renderer.setPixelRatio(this.actual);
    this.tiempo = -0.3; // El tirón del propio cambio no cuenta.
  }

  /** Se llama en cada imagen, con lo que ha tardado. */
  medir(dt: number) {
    if (dt > 0.25) return; // Pestaña oculta o un tirón suelto.
    this.tiempo += dt;
    if (this.tiempo <= 0) return;
    this.imagenes++;
    if (this.tiempo < MEDIDA) return;
    const fps = this.imagenes / this.tiempo;
    this.imagenes = this.tiempo = 0;
    this.esperaBajar -= MEDIDA;
    this.esperaSubir -= MEDIDA;
    this.decidir(fps);
  }

  private decidir(fps: number) {
    this.ahogos = fps < AHOGO ? this.ahogos + 1 : 0;
    if (this.ahogos === 8) {
      this.alAhogarse?.();
      this.alAhogarse = undefined;
    }
    const { prueba } = this;
    this.prueba = null;
    if (prueba && this.actual < prueba.antes && fps < prueba.fps * 1.08) {
      // Bajar no ha servido: el freno no era la resolución.
      this.esperaBajar = 40;
      this.poner(prueba.antes);
    } else if (prueba && this.actual > prueba.antes && fps < JUSTO + 4) {
      // Era demasiado: se vuelve atrás y se tarda más en probar otra vez.
      this.esperaSubir = this.castigo *= 2;
      this.poner(prueba.antes);
    } else if (fps < JUSTO && this.actual > this.maxima * MINIMA + 0.01 && this.esperaBajar <= 0) {
      this.prueba = { antes: this.actual, fps };
      this.esperaSubir = Math.max(this.esperaSubir, 6);
      this.poner(this.actual * PASO);
    } else if (fps > SOBRADO && this.actual < this.maxima && this.esperaSubir <= 0) {
      this.prueba = { antes: this.actual, fps };
      this.poner(this.actual / PASO);
    }
  }
}
