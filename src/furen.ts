import type * as THREE from 'three/webgpu';
import type { Puesto } from './caminante';
import type { Charla, Charlas } from './charla';
import { ESTANCIAS } from './lugares';
import { delDia } from './momentos';
import type { Personaje } from './personaje';

/** Lo que hace a lo largo del día: desde qué minuto del reloj, por qué sitios y cuántos segundos se queda en cada uno. */
const COSTUMBRE = [
  // Amanece en sus aposentos, que aún no están hechos: mientras, el salón de su mitad.
  { desde: 0, sitios: ['furen-salon'], segundos: 40 },
  { desde: 3, sitios: ['furen-puerta', 'furen-baranda', 'furen-balcon'], segundos: 60 },
  { desde: 14, sitios: ['furen-puente', 'furen-poniente'], segundos: 45 },
  { desde: 27, sitios: ['furen-puerta', 'furen-baranda'], segundos: 60 },
  { desde: 39, sitios: ['furen-salon'], segundos: 120 },
];
/** Ve a Yun a menos de esto, en metros, y entonces puede dirigirse ella primero; y lo que tarda, en segundos, en volver a hacerlo. */
const VE = 3.5;
const OTRA_VEZ = 180;
/** Cada cuánto repite que se quite, si le corta el paso. */
const REPITE = 9;

export interface FurenGuardada {
  puesto: Puesto;
  cual: number;
  queda: number;
  saludo: number;
}

/** La vida de la furen: la lleva el juego, sin IA. Pasea a sus horas, y si le hablan se para y luego sigue. */
export class Furen {
  readonly charla: Charla;
  ella!: THREE.Vector3;
  private cual = 0;
  private queda = 0;
  private saludo = 0;
  private pide = 0;
  private parada = false;
  /** Por quién se ha parado, que no es Yun (src/encuentro.ts). */
  private detenida?: THREE.Vector3;

  constructor(
    private readonly persona: Personaje,
    charlas: Charlas,
    private readonly hora: () => number,
  ) {
    this.charla = charlas.con('miying', persona.grupo.position);
    persona.caminante.brio = 0.85;
    this.charla.situacion = () => {
      const { sitio } = this;
      return { lugar: persona.caminante.andando ? undefined : sitio.id, iba: persona.caminante.andando ? sitio.id : undefined };
    };
  }

  private get tramo() {
    const m = delDia(this.hora());
    // Lo que queda de noche, hasta el alba, también es su salón.
    return COSTUMBRE.findLast((t) => t.desde <= m)!;
  }

  private get sitio() {
    const { sitios } = this.tramo;
    return ESTANCIAS.find((l) => l.id === sitios[this.cual % sitios.length])!;
  }

  /** La pone de golpe donde le toca a esta hora: al abrir el juego y al amanecer. */
  situar() {
    this.cual = 0;
    const { x, y, z, giro } = this.sitio;
    this.persona.caminante.poner({ x, y, z }, giro);
    this.queda = this.tramo.segundos;
  }

  guardar(): FurenGuardada {
    const { cual, queda, saludo } = this;
    return { puesto: this.persona.caminante.sitio, cual, queda, saludo };
  }

  /** Sigue donde estaba al cerrar el juego, y si iba de camino, sigue andando. */
  retomar({ puesto, cual, queda, saludo }: FurenGuardada) {
    this.persona.caminante.volverA(puesto);
    Object.assign(this, { cual, queda, saludo });
    const { x, y, z, giro } = this.sitio;
    if (Math.hypot(x - puesto[0], z - puesto[2]) > 1) void this.persona.caminante.ir({ x, y, z }, giro);
  }

  /** No está hablando con Yun: se la puede parar a saludar. */
  get libre() {
    return !this.charla.conversando && !this.charla.interlocutor;
  }

  /** Se para un momento por alguien. */
  detener(quien: THREE.Vector3) {
    this.detenida = quien;
  }

  /** Y sigue con lo suyo. */
  soltar() {
    this.detenida = undefined;
  }

  /** Metros de Yun a ella, si la tiene a la vista: los demás lo saben. */
  aLaVista() {
    const { position } = this.persona.grupo;
    const metros = this.ella.distanceTo(position);
    return metros < 15 && Math.abs(this.ella.y - position.y) < 2 ? metros : undefined;
  }

  animo() {
    return this.charla.animo();
  }

  actualizar(dt: number) {
    const { persona, charla, ella } = this;
    const { caminante, grupo } = persona;
    const [dx, dz] = [ella.x - grupo.position.x, ella.z - grupo.position.z];
    const lejos = Math.hypot(dx, dz);
    const delante = Math.abs(ella.y - grupo.position.y) < 1;
    const charlando = !this.libre || charla.enCorro;
    persona.atiende = charlando || (delante && lejos < 4);
    this.saludo -= dt;
    this.pide -= dt;
    charla.preparar('saludo', ella);

    if (charlando) {
      // Se para y se vuelve hacia ella.
      if (caminante.andando) caminante.parar();
      caminante.mirar(Math.atan2(dx, dz));
      this.parada = true;
      this.saludo = OTRA_VEZ;
    } else if (this.detenida) {
      const { x, z } = this.detenida;
      if (caminante.andando) caminante.parar();
      caminante.mirar(Math.atan2(x - grupo.position.x, z - grupo.position.z));
      this.parada = true;
    } else if (this.parada) {
      this.parada = false;
      const { x, y, z, giro } = this.sitio;
      void caminante.ir({ x, y, z }, giro);
    } else {
      const rumbo = Math.atan2(dx, dz) - grupo.rotation.y;
      if (this.saludo <= 0 && delante && lejos < VE && Math.cos(rumbo) > 0 && charla.puedeHablar && !charla.estaConOtro) {
        this.saludo = OTRA_VEZ;
        void charla.tomarLaPalabra('saludo');
      }
      if (!caminante.andando) this.queda -= dt;
      const toca = this.sitio;
      const fuera = Math.hypot(toca.x - grupo.position.x, toca.z - grupo.position.z) > 1;
      // Acabado el rato, al siguiente; y si ha cambiado la hora o no llegó, hacia donde toque.
      if (this.queda <= 0 || (fuera && !caminante.andando && this.queda < this.tramo.segundos - 5)) {
        if (this.queda <= 0) this.cual++;
        this.queda = this.tramo.segundos;
        const { x, y, z, giro } = this.sitio;
        void caminante.ir({ x, y, z }, giro);
      }
    }
    if (caminante.estorbado && this.pide <= 0) {
      this.pide = REPITE;
      void charla.pedirPaso();
    }
  }
}
