import type * as THREE from 'three/webgpu';
import { distanciaLibre, type Bloque } from './colisiones';
import type { Personaje } from './personaje';

/** Hasta dónde la reconoce y cuánto abarca con la vista, a cada lado de la cara. */
const VISTA = 13;
const ANGULO = 1.2;
const OJOS = 1.55;
/** A qué distancia la oye correr y andar; más despacio, ni se entera. */
const OYE_CORRER = 6;
const OYE_ANDAR = 1.5;
/** Segundos que sigue sabiendo que está ahí después de perderla de vista. */
const MEMORIA = 3;

/** Si algo que está ahí le entra por los ojos: ni a la espalda ni detrás de una pared. */
export function alcanzaAVer(persona: Personaje, p: THREE.Vector3, bloques: readonly Bloque[]) {
  const { x, y, z } = persona.grupo.position;
  const lejos = p.distanceTo(persona.grupo.position);
  if (lejos > VISTA) return false;
  const giro = Math.atan2(p.x - x, p.z - z) - persona.cara;
  if (Math.abs(Math.atan2(Math.sin(giro), Math.cos(giro))) > ANGULO) return false;
  const d = { x: (p.x - x) / lejos, y: (p.y - y) / lejos, z: (p.z - z) / lejos };
  return distanciaLibre(bloques, { x, y: y + OJOS, z }, d, lejos, 0) >= lejos - 0.1;
}

/** Lo que alguien ve y oye de ella: con campo de visión, y sin ver a través de las paredes. */
export class Sentidos {
  /** Segundos que aún la tiene presente. */
  private nota = 0;
  private reloj = 0;

  constructor(
    private readonly persona: Personaje,
    private readonly bloques: readonly Bloque[],
  ) {}

  get presente() {
    return this.nota > 0;
  }

  actualizar(dt: number, ella: THREE.Vector3, rapidez: number) {
    this.nota -= dt;
    this.reloj -= dt;
    if (this.reloj > 0) return;
    this.reloj = 0.15;
    if (this.percibe(ella, rapidez)) this.nota = MEMORIA;
  }

  private percibe(ella: THREE.Vector3, rapidez: number) {
    const lejos = ella.distanceTo(this.persona.grupo.position);
    if (rapidez > 3 && lejos < OYE_CORRER) return true;
    if (rapidez > 1.3 && lejos < OYE_ANDAR) return true;
    return alcanzaAVer(this.persona, ella, this.bloques);
  }
}
