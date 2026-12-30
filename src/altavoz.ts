import { FINURA } from './cuerda';

/** El temblor de una nota que se deja sonar: vueltas por segundo, cuánto sube y baja, y cuándo empieza. */
const TIEMBLA = { ritmo: 5.3, cuanto: 0.016, desde: 0.3 };

/** Cuánto se oye el eco del salón frente a la voz, y cuánto dura. */
const ECO = 0.16;
const DURACION_ECO = 1.1;
/** Volumen que se toma por silencio y por boca abierta del todo. */
const SILENCIO = 0.012;
const GRITO = 0.36;

/** Hace sonar las frases de un personaje una detrás de otra, con un poco de eco de salón. */
export class Altavoz {
  private contexto?: AudioContext;
  private salida?: AudioNode;
  private lejania?: GainNode;
  private oido?: AnalyserNode;
  private onda = new Float32Array(0);
  private tonos = new Uint8Array(0);
  private libreEn = 0;
  /** La última frase recibida: la siguiente no se coloca antes, aunque se descomprima más deprisa. */
  private ultima: Promise<unknown> = Promise.resolve();
  private readonly sonando = new Set<AudioBufferSourceNode>();
  /** Las cuerdas de la cítara: su sonido ya preparado y, si suena, cómo pararlo. */
  private readonly cuerdas = new Map<number, { audio: AudioBuffer; suena?: { fuente: AudioBufferSourceNode; nivel: GainNode } }>();
  private cuarto?: AudioNode;
  /** El temblor de la última pulsada: si enseguida viene otra, no llega a empezar. */
  private temblor?: { cuanto: AudioParam; empieza: number };

  /** El navegador solo deja sonar lo que se prepara dentro de un toque. */
  preparar(modo?: 'playback') {
    if (!this.contexto) {
      this.contexto = new AudioContext();
      this.salida = this.crearSalon(this.contexto);
    }
    this.despertar(modo);
  }

  get listo() {
    return this.contexto?.state === 'running';
  }

  /** Lo fuerte que llega a quien escucha, de 0 a 1: de lejos se oye menos. */
  alejar(volumen: number) {
    if (this.lejania) this.lejania.gain.setTargetAtTime(volumen, this.contexto!.currentTime, 0.1);
  }

  /** Al soltar el micrófono, el iPhone puede dejar el sonido parado o por el auricular de llamadas. */
  despertar(modo: 'play-and-record' | 'playback' = 'play-and-record') {
    const { audioSession } = navigator as Navigator & { audioSession?: { type: string } };
    if (audioSession) audioSession.type = modo;
    if (this.contexto?.state !== 'running') void this.contexto?.resume().catch(() => {});
  }

  private crearSalon(contexto: AudioContext) {
    const entrada = contexto.createGain();
    this.lejania = contexto.createGain();
    this.lejania.connect(contexto.destination);
    entrada.connect(this.lejania);
    // Se escucha la voz limpia, sin el eco: es lo que mueve la boca.
    this.oido = contexto.createAnalyser();
    this.oido.fftSize = 1024;
    this.oido.smoothingTimeConstant = 0.35;
    this.onda = new Float32Array(this.oido.fftSize);
    this.tonos = new Uint8Array(this.oido.frequencyBinCount);
    entrada.connect(this.oido);
    const largo = Math.round(contexto.sampleRate * DURACION_ECO);
    const impulso = contexto.createBuffer(2, largo, contexto.sampleRate);
    for (let canal = 0; canal < 2; canal++) {
      const datos = impulso.getChannelData(canal);
      for (let i = 0; i < largo; i++) datos[i] = (Math.random() * 2 - 1) * (1 - i / largo) ** 3;
    }
    const eco = contexto.createConvolver();
    eco.buffer = impulso;
    const nivel = contexto.createGain();
    nivel.gain.value = ECO;
    entrada.connect(eco).connect(nivel).connect(this.lejania);
    return entrada;
  }

  /** Pone una frase (MP3 o WAV, en base64) a la cola. Avisa cuando empieza a sonar y se cumple cuando acaba o se corta. `tono`: más de 1, más aguda y deprisa. */
  async decir(mp3: string, alEmpezar: () => void, corte: AbortSignal, tono = 1): Promise<void> {
    const contexto = this.contexto!;
    const bytes = Uint8Array.from(atob(mp3), (c) => c.charCodeAt(0));
    const anterior = this.ultima;
    // Si un trozo llega mal, se salta: no vale la pena callarlo todo.
    const lectura = contexto.decodeAudioData(bytes.buffer).catch(() => undefined);
    this.ultima = Promise.allSettled([anterior, lectura]);
    const [audio] = await Promise.all([lectura, anterior]);
    if (corte.aborted) return;
    if (!audio) return alEmpezar();
    const fuente = contexto.createBufferSource();
    fuente.buffer = audio;
    fuente.playbackRate.value = tono;
    fuente.connect(this.salida!);
    const empieza = Math.max(contexto.currentTime + 0.02, this.libreEn);
    this.libreEn = empieza + audio.duration / tono;
    this.sonando.add(fuente);
    const aviso = window.setTimeout(alEmpezar, (empieza - contexto.currentTime) * 1000);
    await new Promise<void>((acabada) => {
      fuente.onended = () => acabada();
      fuente.start(empieza);
    });
    clearTimeout(aviso);
    this.sonando.delete(fuente);
  }

  /** Dos dedos en la boca: una nota corta y otra larga que sube y cae. `volumen`, de 0 a 1, según lo lejos que suene. */
  silbar(volumen: number) {
    const { contexto } = this;
    if (!contexto || contexto.state !== 'running') return;
    const t = contexto.currentTime + 0.02;
    const nota = contexto.createOscillator();
    const aire = contexto.createBufferSource();
    const soplo = contexto.createBuffer(1, contexto.sampleRate, contexto.sampleRate);
    const datos = soplo.getChannelData(0);
    for (let i = 0; i < datos.length; i++) datos[i] = Math.random() * 2 - 1;
    aire.buffer = soplo;
    const banda = contexto.createBiquadFilter();
    banda.type = 'bandpass';
    banda.Q.value = 5;
    const fuerza = contexto.createGain();
    const deAire = contexto.createGain();
    deAire.gain.value = 0.35;
    for (const f of [nota.frequency, banda.frequency]) {
      f.setValueAtTime(1500, t);
      f.exponentialRampToValueAtTime(2350, t + 0.16);
      f.setValueAtTime(1750, t + 0.27);
      f.exponentialRampToValueAtTime(2900, t + 0.5);
      f.exponentialRampToValueAtTime(1650, t + 0.86);
    }
    const g = fuerza.gain;
    const pico = 0.2 * volumen;
    g.setValueAtTime(0, t);
    for (const [cuando, cuanto] of [[0.03, pico], [0.14, pico], [0.19, 0], [0.26, 0], [0.31, pico], [0.7, pico], [0.88, 0]] as const) g.linearRampToValueAtTime(cuanto, t + cuando);
    nota.connect(fuerza);
    aire.connect(banda).connect(deAire).connect(fuerza);
    fuerza.connect(contexto.destination);
    // Al aire libre, rebota en el muro del palacio.
    const rebote = contexto.createDelay();
    rebote.delayTime.value = 0.21;
    const flojo = contexto.createGain();
    flojo.gain.value = 0.16;
    fuerza.connect(rebote).connect(flojo).connect(contexto.destination);
    for (const f of [nota, aire]) {
      f.start(t);
      f.stop(t + 0.95);
    }
  }

  /** Un sonido de fondo ya grabado, que se oye de lejos. No mueve la boca de nadie. */
  async oir(datos: ArrayBuffer, volumen: number) {
    const { contexto } = this;
    if (!contexto) return;
    const fuente = contexto.createBufferSource();
    fuente.buffer = await contexto.decodeAudioData(datos);
    const nivel = contexto.createGain();
    nivel.gain.value = volumen;
    fuente.connect(nivel).connect(contexto.destination);
    fuente.start();
  }

  /** Pulsa la cuerda `k` de la cítara; si aún sonaba, el dedo la para antes. `fuerza`, de 0 a 1: floja suena también más apagada. */
  pulsar(k: number, muestras: Float32Array<ArrayBuffer>, fuerza: number) {
    const { contexto } = this;
    if (contexto?.state !== 'running') return;
    this.cuarto ??= this.crearCuarto(contexto);
    let cuerda = this.cuerdas.get(k);
    if (!cuerda) {
      const audio = contexto.createBuffer(1, muestras.length, FINURA);
      audio.copyToChannel(muestras, 0);
      this.cuerdas.set(k, (cuerda = { audio }));
    }
    const t = contexto.currentTime;
    if (cuerda.suena) {
      cuerda.suena.nivel.gain.setTargetAtTime(0, t, 0.012);
      cuerda.suena.fuente.stop(t + 0.08);
    }
    const fuente = contexto.createBufferSource();
    fuente.buffer = cuerda.audio;
    // La seda se estira al pulsarla y la nota nace una pizca alta.
    fuente.playbackRate.setValueAtTime(1 + 0.007 * fuerza, t);
    fuente.playbackRate.setTargetAtTime(1, t, 0.05);
    // Con el puente suelto, la otra mano puede apretar la cuerda al otro lado y hacerla temblar, como en el guzheng de hoy.
    if (this.temblor && this.temblor.empieza > t) this.temblor.cuanto.cancelScheduledValues(t);
    const onda = contexto.createOscillator();
    const cuanto = contexto.createGain();
    onda.frequency.value = TIEMBLA.ritmo;
    cuanto.gain.setValueAtTime(0, t);
    cuanto.gain.setTargetAtTime(TIEMBLA.cuanto * fuerza, t + TIEMBLA.desde, 0.15);
    cuanto.gain.setTargetAtTime(0, t + TIEMBLA.desde + 0.7, 0.6);
    onda.connect(cuanto).connect(fuente.playbackRate);
    onda.start(t);
    this.temblor = { cuanto: cuanto.gain, empieza: t + TIEMBLA.desde };
    const brillo = contexto.createBiquadFilter();
    brillo.type = 'lowpass';
    brillo.frequency.value = 900 + 7000 * fuerza ** 1.5;
    brillo.Q.value = 0.3;
    const nivel = contexto.createGain();
    nivel.gain.value = 0.8 * fuerza ** 1.3;
    fuente.connect(brillo).connect(nivel).connect(this.cuarto);
    fuente.start(t);
    const suena = { fuente, nivel };
    cuerda.suena = suena;
    fuente.onended = () => {
      onda.stop();
      nivel.disconnect();
      if (cuerda.suena === suena) cuerda.suena = undefined;
    };
  }

  /** El eco corto de un cuarto con sedas y esteras, y un tope para que muchas cuerdas a la vez no chasquen. */
  private crearCuarto(contexto: AudioContext) {
    const tope = contexto.createDynamicsCompressor();
    tope.threshold.value = -10;
    tope.ratio.value = 6;
    tope.attack.value = 0.004;
    tope.connect(contexto.destination);
    const entrada = contexto.createGain();
    entrada.connect(tope);
    const largo = Math.round(contexto.sampleRate * 0.7);
    const impulso = contexto.createBuffer(2, largo, contexto.sampleRate);
    for (let canal = 0; canal < 2; canal++) {
      const datos = impulso.getChannelData(canal);
      let sordo = 0;
      for (let i = 0; i < largo; i++) datos[i] = (sordo += 0.4 * (Math.random() * 2 - 1 - sordo)) * (1 - i / largo) ** 4;
    }
    const eco = contexto.createConvolver();
    eco.buffer = impulso;
    const cuanto = contexto.createGain();
    cuanto.gain.value = 0.2;
    entrada.connect(eco).connect(cuanto).connect(tope);
    return entrada;
  }

  /** Un golpe corto que resuena en `hercios`. Con `cae`, su nota baja o sube al apagarse. */
  private golpe(cuando: number, hercios: number, dura: number, volumen: number, cae = 1) {
    const contexto = this.contexto!;
    const nota = contexto.createOscillator();
    nota.frequency.setValueAtTime(hercios, cuando);
    nota.frequency.exponentialRampToValueAtTime(hercios * cae, cuando + dura);
    const fuerza = contexto.createGain();
    fuerza.gain.setValueAtTime(0.0001, cuando);
    fuerza.gain.exponentialRampToValueAtTime(volumen, cuando + 0.003);
    fuerza.gain.exponentialRampToValueAtTime(0.0001, cuando + dura);
    nota.connect(fuerza).connect(contexto.destination);
    nota.start(cuando);
    nota.stop(cuando + dura + 0.02);
  }

  /** Los dos maderos de la ronda de noche (柝), dos golpes huecos, y el eco en los muros. */
  maderos(volumen: number) {
    const { contexto } = this;
    if (contexto?.state !== 'running') return;
    for (const golpe of [0, 0.62]) {
      for (const [tarda, queda] of [[0, 1], [0.24, 0.22], [0.51, 0.1]]) {
        const t = contexto.currentTime + 0.02 + golpe + tarda;
        // La madera hueca suena en varias notas que no casan entre sí.
        for (const [hercios, dura, cuanto] of [[610, 0.13, 0.5], [1190, 0.07, 0.28], [1870, 0.035, 0.14]]) this.golpe(t, hercios, dura, cuanto * queda * volumen, 0.94);
      }
    }
  }

  /** Una gota que cae en un cuenco con agua. */
  gota(volumen: number) {
    const { contexto } = this;
    if (contexto?.state !== 'running' || volumen < 0.004) return;
    const t = contexto.currentTime + 0.01;
    const hercios = 780 + Math.random() * 260;
    this.golpe(t, hercios, 0.11, volumen, 1.75);
    this.golpe(t + 0.035, hercios * 1.5, 0.07, volumen * 0.35, 1.5);
  }

  /** Cómo suena ahora mismo: `fuerza` de 0 a 1 y `redonda` de -1 (una «i») a 1 (una «u»). */
  voz() {
    if (!this.oido || !this.sonando.size) return { fuerza: 0, redonda: 0 };
    this.oido.getFloatTimeDomainData(this.onda as Float32Array<ArrayBuffer>);
    let suma = 0;
    for (const v of this.onda) suma += v * v;
    const volumen = Math.sqrt(suma / this.onda.length);
    const fuerza = Math.min(1, Math.max(0, (volumen - SILENCIO) / (GRITO - SILENCIO))) ** 0.8;
    // En la «o» y la «u» casi todo es grave; en la «i» y la «e» hay mucho agudo.
    this.oido.getByteFrequencyData(this.tonos as Uint8Array<ArrayBuffer>);
    const hercios = this.contexto!.sampleRate / this.oido.fftSize;
    const media = (desde: number, hasta: number) => {
      const [a, b] = [Math.round(desde / hercios), Math.round(hasta / hercios)];
      let total = 0;
      for (let i = a; i < b; i++) total += this.tonos[i]!;
      return total / (b - a);
    };
    const agudo = media(1500, 3000) / (media(250, 900) + 1);
    return { fuerza, redonda: Math.min(1, Math.max(-1, (0.63 - agudo) * 3.5)) };
  }

  callar() {
    for (const fuente of this.sonando) fuente.stop();
    this.libreEn = 0;
  }
}
