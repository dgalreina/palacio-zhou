import type { Charla } from './charla';
import type { Jugadora } from './jugadora';
import type { Personaje } from './personaje';

/** Hasta dónde se fija en quien se acerca. */
const SE_FIJA = 7;

/** Alguien que no se mueve de su puesto: se vuelve hacia ella mientras hablan y luego recobra la postura. */
export class Quieto {
  private readonly giro: number;

  constructor(
    private readonly persona: Personaje,
    private readonly charla: Charla,
  ) {
    this.giro = persona.grupo.rotation.y;
  }

  animo() {
    return this.charla.animo();
  }

  actualizar(_dt: number, jugadora: Jugadora) {
    const { x, y, z } = this.persona.grupo.position;
    const ella = jugadora.grupo.position;
    this.persona.atiende = Math.hypot(ella.x - x, ella.y - y, ella.z - z) < SE_FIJA;
    const hablan = this.charla.activa || this.charla.interlocutor;
    this.persona.caminante.mirar(hablan ? Math.atan2(ella.x - x, ella.z - z) : this.giro);
  }
}
