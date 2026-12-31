import { PASEO } from './andar';
import type { Lugar } from './lugares';
import type { Personaje } from './personaje';
import { SUELO_MINIMO, type Punto } from './rutas';

/** Con ella más lejos de lo primero, se para a esperarla; con ella a menos de lo segundo, sigue. */
const REZAGADA = 6.5;
const ALCANZADO = 3.8;
/** Acompañado anda algo más ligero. */
const BRIO = 1.35;
/** Segundos parado hasta decirle que venga, y hasta cansarse de esperar. */
const PROTESTA = 5;
const SE_CANSA = 30;

/**
 * El paso de quien va con ella y sabe correr: anda a la par y solo echa a correr si ella se le ha ido lejos por delante, hasta alcanzarla.
 * En partes de `PASEO`; los metros son los que ella le saca.
 */
export class Aguante {
  private suya = 0;
  private corre = false;

  /** `anda`: lo menos y lo más que anda. `alcanza` y `alarga`: a cuánto deja de correr y a cuánto empieza. */
  constructor(
    private readonly anda: readonly [number, number],
    private readonly carrera: number,
    private readonly alcanza: number,
    private readonly alarga: number,
  ) {}

  empezar() {
    this.corre = false;
  }

  /** `saca`: metros que ella va por delante. */
  brio(dt: number, rapidez: number, saca: number) {
    this.suya += (rapidez / PASEO - this.suya) * (1 - Math.exp(-3 * dt));
    this.corre = saca > (this.corre ? this.alcanza : this.alarga);
    // Corriendo no baja de un trote: a medio camino, ni anda ni corre.
    if (this.corre) return Math.min(this.carrera, Math.max(TROTE, this.suya + (saca - this.alcanza) * 0.5));
    const [menos, mas] = this.anda;
    return Math.min(mas, Math.max(menos, this.suya) + Math.max(0, saca - this.alcanza) * 0.4);
  }
}
const TROTE = 4.4;

/** Ir con ella a un sitio: si se queda atrás, la espera. */
export class Compania {
  private atras = 0;
  private quejado = false;
  private sinCamino = false;
  private orden = 0;

  /** `brio`: lo que aprieta el paso yendo con ella. `adelanta`: si, con ella más cerca de la meta que él, sigue en vez de esperarla. */
  constructor(
    private readonly persona: Personaje,
    private readonly brio = () => BRIO,
    private readonly adelanta: (meta: Lugar) => boolean = () => false,
  ) {}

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
    if ((lejos > REZAGADA || (this.atras > 0 && lejos > ALCANZADO)) && !this.adelanta(meta)) {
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
    caminante.brio = this.brio();
    return 'sigue';
  }

  private andar(meta: Lugar) {
    this.sinCamino = false;
    this.persona.caminante.brio = this.brio();
    const orden = ++this.orden;
    void this.persona.caminante.ir(meta, meta.giro).then((hay) => {
      if (!hay && orden === this.orden && this.atras === 0 && !this.persona.caminante.andando) this.sinCamino = true;
    });
  }
}

/** Detrás de ella: si se para, a cuánto se queda y cuánto tiene que alejarse para volver a andar. */
const ARRANCA = 0.95;
/** Lo más ligero que anda para no perderla. */
const DEPRISA = 2.4;
/** Cada cuánto corrige el camino, en segundos, y cuánto tiene que haberse movido ella, en metros. */
const CORRIGE = 0.45;
const MOVIDA = 0.6;
/** Con otro más cerca que esto, da unos pasos y se pone a este ángulo de él, alrededor de ella. */
const APRETADOS = 1.3;
const AL_LADO = 0.85;
/** Segundos parados y callados hasta cansarse, esperándola donde no puede seguirla y buscándola si la pierde. */
const HARTO = 90;
const AGUARDA = 120;
const LA_BUSCA = 20;
const PERDIDA = 45;
/** Por dónde ha pasado ella: cada cuánto se apunta un punto, cuántos se guardan y a cuánto de uno ya va por su rastro. */
const PISADA = 0.4;
const PISADAS = 200;
const EN_EL_RASTRO = 1.2;

/** Ir detrás de ella adonde vaya. */
export class Escolta {
  private meta?: Punto;
  private corrige = 0;
  private parados = 0;
  private aguarda = 0;
  private perdida = 0;
  private buscando = false;
  /** Ya se ha hecho a un lado en este alto, y se está haciendo. */
  private apartado = false;
  private apartandose = false;
  private alUmbral = false;
  /** Lo que ella ha andado: por ahí se puede pasar, y no hay que buscar camino (en lo alto de una escalera no salía). */
  private rastro: Punto[] = [];

  /** `deja`: a cuánto se queda de ella. `cede`: si la siguen dos, es él quien se hace a un lado. `deprisa`: lo más ligero que va; o cómo lo decide, si sabe correr. */
  constructor(
    private readonly persona: Personaje,
    private readonly deja: number,
    private readonly cede = false,
    private readonly deprisa: number | Aguante = DEPRISA,
    /** Dónde la espera si ella entra en lo que él tiene vedado; si no, donde lo pille. */
    private readonly umbral?: Lugar,
  ) {}

  empezar() {
    this.meta = undefined;
    this.rastro = [];
    this.alUmbral = false;
    if (typeof this.deprisa !== 'number') this.deprisa.empezar();
    this.corrige = this.parados = this.aguarda = this.perdida = 0;
  }

  /** `calla`: nadie habla. Qué ha pasado: la sigue, ha bajado adonde él no puede, llevan mucho parados o la ha perdido. */
  actualizar(dt: number, ella: Punto, rapidez: number, calla: boolean): 'sigue' | 'frontera' | 'harto' | 'perdida' {
    const { caminante, grupo } = this.persona;
    const { x, y, z } = grupo.position;
    const lejos = Math.hypot(ella.x - x, ella.y - y, ella.z - z);
    const haciaElla = Math.atan2(ella.x - x, ella.z - z);
    this.parados = calla && rapidez < 0.3 ? this.parados + dt : 0;
    if (ella.y < (caminante.minimo ?? SUELO_MINIMO) || caminante.veda(ella)) {
      this.rastro = [];
      const { umbral } = this;
      if (umbral && Math.hypot(umbral.x - x, umbral.y - y, umbral.z - z) > 0.4 && caminante.veda(ella)) {
        if (!this.alUmbral) void caminante.ir(umbral, umbral.giro);
        this.alUmbral = true;
        if (caminante.andando) return 'sigue';
      }
      if (caminante.andando) caminante.parar(haciaElla);
      caminante.mirar(haciaElla);
      this.aguarda = calla ? this.aguarda + dt : 0;
      return this.aguarda > AGUARDA ? 'perdida' : 'frontera';
    }
    this.aguarda = 0;
    this.alUmbral = false;
    this.apuntar(ella);
    if (this.apartandose && caminante.andando && lejos < this.deja + 2) return 'sigue';
    this.apartandose = false;
    if (lejos < this.deja + (caminante.andando ? 0 : ARRANCA)) {
      if (caminante.andando) caminante.parar(haciaElla);
      caminante.mirar(haciaElla);
      this.meta = undefined;
      this.perdida = 0;
      if (this.cede && rapidez < 0.1) this.apartarse(ella);
      return this.parados > HARTO ? 'harto' : 'sigue';
    }
    this.apartado = false;
    // A su paso, y más ligero cuanto más atrás.
    caminante.brio =
      typeof this.deprisa === 'number' ? Math.min(this.deprisa, Math.max(1, rapidez / PASEO) + Math.max(0, lejos - this.deja - 0.6) * 0.5) : this.deprisa.brio(dt, rapidez, lejos);
    this.perdida = lejos > PERDIDA || !caminante.andando ? this.perdida + dt : 0;
    if (this.perdida > LA_BUSCA) return 'perdida';
    this.corrige -= dt;
    const { meta } = this;
    if (this.corrige > 0 || this.buscando || (meta && caminante.andando && Math.hypot(ella.x - meta.x, ella.y - meta.y, ella.z - meta.z) < MOVIDA)) return 'sigue';
    this.corrige = CORRIGE;
    this.meta = { x: ella.x, y: ella.y, z: ella.z };
    // Si está en su rastro, por él, desde lo más adelante que le quede a mano.
    for (let k = this.rastro.length - 1; k >= 0; k--) {
      const p = this.rastro[k]!;
      if (Math.abs(p.y - y) > 0.8 || Math.hypot(p.x - x, p.z - z) > EN_EL_RASTRO) continue;
      caminante.seguir([...this.rastro.slice(k + 1), this.meta]);
      return 'sigue';
    }
    this.buscando = true;
    void caminante.ir(this.meta).finally(() => (this.buscando = false));
    return 'sigue';
  }

  private apuntar({ x, y, z }: Punto) {
    const ultimo = this.rastro.at(-1);
    if (ultimo && Math.hypot(x - ultimo.x, y - ultimo.y, z - ultimo.z) < PISADA) return;
    this.rastro.push({ x, y, z });
    if (this.rastro.length > PISADAS) this.rastro.shift();
  }

  private apartarse(ella: Punto) {
    const { caminante, grupo } = this.persona;
    const { x, z } = grupo.position;
    const otro = caminante.otros.find((o) => Math.hypot(o.x - x, o.z - z) < APRETADOS && Math.abs(o.y - ella.y) < 1);
    if (this.apartado || !otro) return;
    this.apartado = this.apartandose = true;
    const [suyo, mio] = [Math.atan2(otro.x - ella.x, otro.z - ella.z), Math.atan2(x - ella.x, z - ella.z)];
    const a = suyo + (Math.sin(mio - suyo) < 0 ? -AL_LADO : AL_LADO);
    caminante.brio = 1;
    void caminante.ir({ x: ella.x + Math.sin(a) * this.deja, y: ella.y, z: ella.z + Math.cos(a) * this.deja }, a + Math.PI);
  }
}
