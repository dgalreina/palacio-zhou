import type { Lugar } from './lugares';
import type { Personaje } from './personaje';

/** Con ella más lejos de lo primero, se para a esperarla; con ella a menos de lo segundo, sigue. */
const REZAGADA = 6.5;
const ALCANZADO = 3.8;
/** Acompañado anda algo más ligero. */
const BRIO = 1.35;
/** Segundos parado hasta decirle que venga, y hasta cansarse de esperar. */
const PROTESTA = 5;
const SE_CANSA = 30;

/** Ir con ella a un sitio: si se queda atrás, la espera. */
export class Compania {
  private atras = 0;
  private quejado = false;
  private sinCamino = false;
  private orden = 0;

  constructor(private readonly persona: Personaje) {}

  empezar(meta: Lugar) {
    this.atras = 0;
    this.quejado = false;
    this.andar(meta);
  }

  /** Qué ha pasado: sigue de camino, acaba de hartarse de llamarla, ha llegado, se ha cansado de esperar o no hay por dónde. */
  actualizar(dt: number, meta: Lugar, lejos: number, haciaElla: number): 'sigue' | 'protesta' | 'llega' | 'cansado' | 'imposible' {
    const { caminante, grupo } = this.persona;
    const { x, y, z } = grupo.position;
    const llegado = Math.hypot(x - meta.x, z - meta.z) < 0.4 && Math.abs(y - meta.y) < 0.5;
    if (lejos > REZAGADA || (this.atras > 0 && lejos > ALCANZADO)) {
      if (this.atras === 0) caminante.parar(haciaElla);
      caminante.mirar(haciaElla);
      this.atras += dt;
      if (this.atras > SE_CANSA) return 'cansado';
      if (this.atras < PROTESTA || this.quejado) return 'sigue';
      this.quejado = true;
      return 'protesta';
    }
    if (llegado) return 'llega';
    if (this.sinCamino) return 'imposible';
    if (this.atras > 0 || !caminante.andando) this.andar(meta);
    this.atras = 0;
    return 'sigue';
  }

  private andar(meta: Lugar) {
    this.sinCamino = false;
    this.persona.caminante.brio = BRIO;
    const orden = ++this.orden;
    void this.persona.caminante.ir(meta, meta.giro).then((hay) => {
      if (!hay && orden === this.orden && this.atras === 0 && !this.persona.caminante.andando) this.sinCamino = true;
    });
  }
}
