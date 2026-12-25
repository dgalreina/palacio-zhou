// El dictado del navegador: gratis y sin servidor propio. Chrome, Edge y Safari lo tienen; Firefox, no.

/** Lo que usamos de él (no está en los tipos de TypeScript). */
interface Reconocedor {
  lang: string;
  continuous: boolean;
  interimResults: boolean;
  onresult: ((e: { results: ArrayLike<ArrayLike<{ transcript: string }>> }) => void) | null;
  onerror: ((e: { error: string }) => void) | null;
  onend: (() => void) | null;
  start(): void;
  stop(): void;
  abort(): void;
}

/** Cuánto silencio da la frase por acabada. */
const PAUSA = 1200;
/** Cuánto espera a que empiece a hablar. */
const PACIENCIA = 9000;
/** Safari a veces no avisa de que ha terminado: pasado esto, se sigue sin él. */
const CIERRE = 1200;

const AVISOS: Record<string, string> = {
  'not-allowed': 'Da permiso al micrófono para poder hablar.',
  'service-not-allowed': 'Activa el dictado y el micrófono en los ajustes del móvil.',
  'audio-capture': 'No encuentro ningún micrófono.',
  network: 'El dictado necesita conexión.',
};

function clase(): (new () => Reconocedor) | undefined {
  const w = window as unknown as Record<string, new () => Reconocedor>;
  return w.SpeechRecognition ?? w.webkitSpeechRecognition;
}

export class Dictado {
  static get posible() {
    return !!clase();
  }

  private actual?: { acabar(): void; cortar(): void };
  /** Ella ya ha empezado a decir algo. */
  oyendo = false;

  /** Escucha hasta que se calla. Devuelve lo dicho, o nada si no ha dicho nada. Hay que llamarla desde un toque. */
  escuchar(): Promise<string> {
    this.cortar();
    this.oyendo = false;
    return new Promise((cumplir, fallar) => {
      const oido = new (clase()!)();
      oido.lang = 'es-ES';
      oido.continuous = true;
      oido.interimResults = true;
      let texto = '';
      let reloj = 0;
      const cerrar = (error?: Error) => {
        clearTimeout(reloj);
        oido.onresult = oido.onerror = oido.onend = null;
        if (this.actual === esta) this.actual = undefined;
        if (error && !texto) fallar(error);
        else cumplir(texto);
      };
      const esta = {
        acabar: () => {
          clearTimeout(reloj);
          reloj = window.setTimeout(() => {
            oido.abort();
            cerrar();
          }, CIERRE);
          oido.stop();
        },
        cortar: () => {
          texto = '';
          oido.abort();
          cerrar();
        },
      };
      const esperar = (ms: number) => {
        clearTimeout(reloj);
        reloj = window.setTimeout(esta.acabar, ms);
      };
      oido.onresult = ({ results }) => {
        const nuevo = Array.from(results, (r) => r[0].transcript.trim()).join(' ').trim();
        // Safari repite el mismo resultado: solo cuenta como hablar si cambia algo.
        if (nuevo === texto) return;
        this.oyendo = true;
        texto = nuevo;
        esperar(PAUSA);
      };
      oido.onerror = ({ error }) => {
        if (error === 'aborted' || error === 'no-speech') cerrar();
        else cerrar(new Error(AVISOS[error] ?? 'El micrófono ha fallado. Prueba otra vez.'));
      };
      oido.onend = () => cerrar();
      this.actual = esta;
      esperar(PACIENCIA);
      try {
        oido.start();
      } catch {
        cerrar(new Error('El micrófono ha fallado. Prueba otra vez.'));
      }
    });
  }

  /** Da por acabada la frase y se queda con lo dicho. */
  acabar() {
    this.actual?.acabar();
  }

  /** Lo deja y olvida lo dicho. */
  cortar() {
    this.actual?.cortar();
  }
}
