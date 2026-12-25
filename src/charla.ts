import type * as THREE from 'three/webgpu';
import type { Frase, Turno } from '../servidor/charla';
import { Altavoz } from './altavoz';
import { Dictado } from './dictado';
import type { Animo } from './expresion';

/** El servidor de las conversaciones. El de la web publicada está en .env.production. */
const SERVIDOR: string = import.meta.env.VITE_CHARLA ?? (import.meta.env.DEV ? '/api/charla' : '');
/** A qué distancia se puede empezar a hablar y a cuál se corta la charla. */
const CERCA = 2.6;
const LEJOS = 4.5;
const RECUERDOS = 40;
const MEMORIA = 'charla-dan';

type Estado = Animo['estado'];
const ROTULOS: Record<Estado, string> = { libre: 'Hablar', escucha: 'Te escucha…', piensa: '…', habla: 'Interrumpir' };

function recordar(): Turno[] {
  try {
    const turnos: unknown = JSON.parse(localStorage.getItem(MEMORIA) ?? '[]');
    return Array.isArray(turnos) ? turnos : [];
  } catch {
    return [];
  }
}

/** Hablar de viva voz con el príncipe Dan: se le habla por el micrófono y contesta con su voz. */
export class Charla {
  private readonly boton = document.createElement('button');
  private readonly aviso = document.createElement('p');
  private readonly dictado = new Dictado();
  private readonly altavoz = new Altavoz();
  private readonly turnos = recordar();
  private estado: Estado = 'libre';
  private cerca = false;
  /** Corta la conversación en marcha. */
  private corte = new AbortController();
  private relojAviso = 0;

  constructor(private readonly sitio: THREE.Vector3) {
    this.boton.id = 'hablar';
    this.boton.type = 'button';
    this.aviso.id = 'aviso';
    this.aviso.setAttribute('role', 'status');
    this.boton.hidden = this.aviso.hidden = true;
    document.body.append(this.boton, this.aviso);
    this.poner('libre');
    if (!SERVIDOR) return;
    this.boton.addEventListener('click', () => this.pulsar());
    window.addEventListener('keydown', (e) => {
      if (e.code === 'KeyE' && !e.repeat && !e.ctrlKey && !e.metaKey && !e.altKey && this.cerca) this.pulsar();
    });
    document.addEventListener('visibilitychange', () => document.hidden && this.cortar());
  }

  /** En cada fotograma: enseña el botón al acercarse y corta la charla al alejarse. */
  actualizar(ella: THREE.Vector3) {
    if (!SERVIDOR) return;
    const distancia = ella.distanceTo(this.sitio);
    const cerca = distancia < (this.estado === 'libre' ? CERCA : LEJOS);
    if (cerca === this.cerca) return;
    this.cerca = cerca;
    this.boton.hidden = !cerca;
    if (!cerca) this.cortar();
    // Lo despierta ya, para que la primera respuesta no tarde más que las otras.
    else fetch(SERVIDOR).catch(() => {});
  }

  /** Cómo está el personaje ahora mismo, para mover su boca y sus gestos. */
  animo(): Animo {
    return { estado: this.estado, ...this.altavoz.voz() };
  }

  private poner(estado: Estado) {
    this.estado = estado;
    this.boton.dataset.estado = estado;
    this.boton.textContent = ROTULOS[estado];
  }

  private avisar(texto: string) {
    this.aviso.textContent = texto;
    this.aviso.hidden = false;
    clearTimeout(this.relojAviso);
    this.relojAviso = window.setTimeout(() => (this.aviso.hidden = true), 5000);
  }

  private cortar() {
    this.corte.abort();
    this.dictado.cortar();
    this.altavoz.callar();
    this.poner('libre');
  }

  private pulsar() {
    // Mientras escucha, pulsar es «ya he terminado»; mientras piensa o habla, callarlo.
    if (this.estado === 'escucha') return this.dictado.acabar();
    if (this.estado !== 'libre') return this.cortar();
    if (!Dictado.posible) return this.avisar('Este navegador no entiende la voz. Prueba con Chrome, Edge o Safari.');
    this.aviso.hidden = true;
    this.altavoz.preparar();
    this.corte = new AbortController();
    void this.conversar(this.corte.signal);
  }

  private async conversar(corte: AbortSignal) {
    this.poner('escucha');
    try {
      const dicho = await this.dictado.escuchar();
      if (corte.aborted) return;
      if (!dicho) this.avisar('No te he oído. Pulsa y habla.');
      else {
        this.poner('piensa');
        this.altavoz.despertar('playback');
        await this.responder(dicho, corte);
      }
    } catch (error) {
      if (corte.aborted) return;
      this.avisar(error instanceof Error ? error.message : String(error));
    }
    if (!corte.aborted) this.poner('libre');
  }

  private async responder(dicho: string, corte: AbortSignal) {
    const fallo = () => new Error('Ahora no puede contestarte. Prueba otra vez.');
    const respuesta = await fetch(SERVIDOR, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ turnos: [...this.turnos, { de: 'ella', texto: dicho }] }),
      signal: corte,
    }).catch(() => undefined);
    if (!respuesta?.ok || !respuesta.body) throw fallo();

    // Solo se recuerda lo que ha llegado a oírse: si lo interrumpe, el resto no se ha dicho.
    let contestado: Turno | undefined;
    const oida = (texto: string) => {
      if (corte.aborted) return;
      this.poner('habla');
      if (contestado) contestado.texto += ` ${texto}`;
      else this.turnos.push({ de: 'ella', texto: dicho }, (contestado = { de: 'personaje', texto }));
      this.turnos.splice(0, Math.max(0, this.turnos.length - RECUERDOS));
      try {
        localStorage.setItem(MEMORIA, JSON.stringify(this.turnos));
      } catch {
        // Sin sitio o en modo privado: lo recuerda solo mientras dure la partida.
      }
    };
    const sonando: Promise<void>[] = [];
    let entera = false;
    const lector = respuesta.body.pipeThrough(new TextDecoderStream()).getReader();
    let resto = '';
    while (true) {
      const { done, value } = await lector.read().catch(() => ({ done: true, value: undefined }));
      if (done) break;
      const lineas = (resto + value).split('\n');
      resto = lineas.pop()!;
      for (const linea of lineas) {
        const mensaje = JSON.parse(linea) as Frase | { fin: true };
        if ('fin' in mensaje) entera = true;
        else sonando.push(this.altavoz.decir(mensaje.audio, () => oida(mensaje.texto), corte));
      }
    }
    await Promise.all(sonando);
    if (!entera && !contestado && !corte.aborted) throw fallo();
  }
}
