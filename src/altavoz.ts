/** Cuánto se oye el eco del salón frente a la voz, y cuánto dura. */
const ECO = 0.16;
const DURACION_ECO = 1.1;

/** Hace sonar las frases de un personaje una detrás de otra, con un poco de eco de salón. */
export class Altavoz {
  private contexto?: AudioContext;
  private salida?: AudioNode;
  private libreEn = 0;
  /** La última frase recibida: la siguiente no se coloca antes, aunque se descomprima más deprisa. */
  private ultima: Promise<unknown> = Promise.resolve();
  private readonly sonando = new Set<AudioBufferSourceNode>();

  /** El navegador solo deja sonar lo que se prepara dentro de un toque. */
  preparar() {
    if (!this.contexto) {
      this.contexto = new AudioContext();
      this.salida = this.crearSalon(this.contexto);
    }
    this.despertar();
  }

  /** Al soltar el micrófono, el iPhone puede dejar el sonido parado o por el auricular de llamadas. */
  despertar(modo: 'play-and-record' | 'playback' = 'play-and-record') {
    const { audioSession } = navigator as Navigator & { audioSession?: { type: string } };
    if (audioSession) audioSession.type = modo;
    if (this.contexto?.state !== 'running') void this.contexto?.resume().catch(() => {});
  }

  private crearSalon(contexto: AudioContext) {
    const entrada = contexto.createGain();
    entrada.connect(contexto.destination);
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
    entrada.connect(eco).connect(nivel).connect(contexto.destination);
    return entrada;
  }

  /** Pone una frase (MP3 en base64) a la cola. Avisa cuando empieza a sonar y se cumple cuando acaba o se corta. */
  async decir(mp3: string, alEmpezar: () => void, corte: AbortSignal): Promise<void> {
    const contexto = this.contexto!;
    const bytes = Uint8Array.from(atob(mp3), (c) => c.charCodeAt(0));
    const anterior = this.ultima;
    const lectura = contexto.decodeAudioData(bytes.buffer);
    this.ultima = Promise.allSettled([anterior, lectura]);
    const [audio] = await Promise.all([lectura, anterior]);
    if (corte.aborted) return;
    const fuente = contexto.createBufferSource();
    fuente.buffer = audio;
    fuente.connect(this.salida!);
    const empieza = Math.max(contexto.currentTime + 0.02, this.libreEn);
    this.libreEn = empieza + audio.duration;
    this.sonando.add(fuente);
    const aviso = window.setTimeout(alEmpezar, (empieza - contexto.currentTime) * 1000);
    await new Promise<void>((acabada) => {
      fuente.onended = () => acabada();
      fuente.start(empieza);
    });
    clearTimeout(aviso);
    this.sonando.delete(fuente);
  }

  callar() {
    for (const fuente of this.sonando) fuente.stop();
    this.libreEn = 0;
  }
}
