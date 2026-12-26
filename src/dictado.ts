// El dictado del navegador: gratis y sin servidor propio. Chrome, Edge y Safari lo tienen; Firefox, no.

/** Lo que usamos de él (no está en los tipos de TypeScript). */
interface Reconocedor {
  lang: string;
  continuous: boolean;
  interimResults: boolean;
  onresult: ((e: { results: ArrayLike<ArrayLike<{ transcript: string }> & { isFinal?: boolean }> }) => void) | null;
  onerror: ((e: { error: string }) => void) | null;
  onend: (() => void) | null;
  start(): void;
  stop(): void;
  abort(): void;
}

/** Cuánto silencio da la frase por acabada. */
const PAUSA = 1200;
/** Con este silencio, puede que ya haya acabado: se va pensando la respuesta por si acaso. Como mucho, estas veces por frase. */
const PAUSITA = 500;
const INTENTOS = 3;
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

/** Lo dicho, sin mayúsculas ni puntuación: al darlo por bueno, el dictado suele retocar solo eso. */
export const llano = (texto: string) => texto.toLowerCase().replace(/[^\p{L}\p{N}]+/gu, ' ').trim();

function clase(): (new () => Reconocedor) | undefined {
  const w = window as unknown as Record<string, new () => Reconocedor>;
  return w.SpeechRecognition ?? w.webkitSpeechRecognition;
}

export class Dictado {
  static get posible() {
    return !!clase();
  }

  private actual?: { acabar(): void; cortar(): void; contar(): void };
  private apretado = false;
  /** Ella ya ha empezado a decir algo. */
  oyendo = false;
  /** Cuándo se le oyó la última palabra. */
  callada = 0;

  /** Ella tiene el botón apretado: puede callarse lo que quiera, que hasta que lo suelte no ha acabado. */
  get mantenido() {
    return this.apretado;
  }

  set mantenido(si: boolean) {
    if (si === this.apretado) return;
    this.apretado = si;
    this.actual?.contar();
  }

  /** Escucha hasta que se calla. Devuelve lo dicho, o nada si no ha dicho nada. `quizas`: puede que ya haya terminado, con eso. Hay que llamarla desde un toque. */
  escuchar(quizas: (texto: string) => void = () => {}): Promise<string> {
    this.cortar();
    this.oyendo = false;
    return new Promise((cumplir, fallar) => {
      const oido = new (clase()!)();
      oido.lang = 'es-ES';
      oido.continuous = true;
      oido.interimResults = true;
      let texto = '';
      /** Lo oído antes de que el navegador se cansara, si ella sigue con el botón apretado. */
      let previo = '';
      let acabando = false;
      let reloj = 0;
      let relojito = 0;
      let intentos = 0;
      const cerrar = (error?: Error) => {
        clearTimeout(reloj);
        clearTimeout(relojito);
        oido.onresult = oido.onerror = oido.onend = null;
        if (this.actual === esta) this.actual = undefined;
        if (error && !texto) fallar(error);
        else cumplir(texto);
      };
      const esta = {
        acabar: () => {
          if (acabando) return;
          acabando = true;
          clearTimeout(reloj);
          clearTimeout(relojito);
          // Mientras el dictado cierra la frase, él ya va pensando.
          if (texto) quizas(texto);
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
        contar: () => esperar(texto ? PAUSA : PACIENCIA),
      };
      const esperar = (ms: number) => {
        if (acabando) return;
        clearTimeout(reloj);
        clearTimeout(relojito);
        if (this.apretado) return;
        reloj = window.setTimeout(esta.acabar, ms);
      };
      oido.onresult = ({ results }) => {
        const nuevo = [previo, ...Array.from(results, (r) => r[0].transcript.trim())].join(' ').trim();
        // Ya había acabado y esto es lo definitivo: no hay más que esperar.
        const cierra = acabando && !!results[results.length - 1]?.isFinal;
        // Safari repite el mismo resultado: solo cuenta como hablar si cambia algo.
        if (nuevo === texto) return cierra ? cerrar() : undefined;
        this.oyendo = true;
        const igual = llano(nuevo) === llano(texto);
        texto = nuevo;
        if (cierra) return cerrar();
        if (igual) return;
        this.callada = performance.now();
        if (acabando) return quizas(texto);
        esperar(PAUSA);
        if (!this.apretado && intentos < INTENTOS) {
          relojito = window.setTimeout(() => {
            intentos++;
            quizas(texto);
          }, PAUSITA);
        }
      };
      oido.onerror = ({ error }) => {
        if (error === 'no-speech' && this.apretado) return; // Detrás viene el final, y se vuelve a abrir.
        if (error === 'aborted' || error === 'no-speech') cerrar();
        else cerrar(new Error(AVISOS[error] ?? 'El micrófono ha fallado. Prueba otra vez.'));
      };
      oido.onend = () => {
        if (!this.apretado || acabando) return cerrar();
        previo = texto;
        try {
          oido.start();
        } catch {
          cerrar();
        }
      };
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
