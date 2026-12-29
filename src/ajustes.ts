import type * as THREE from 'three/webgpu';
import { contarCaja } from './caja';
import { alta, elegirCalidad } from './calidad';
import { compatible } from './carga';
import type { Charlas } from './charla';
import type { Nitidez } from './nitidez';
import type { Mozos } from './mozos';
import { informe, resumen } from './registro';
import type { Ronda } from './ronda';
import type { Vida } from './vida';

const GUARDADO = 'medir';
/** Cada cuánto cambian los números, en segundos: más deprisa no se leen. */
const CADA = 0.5;

/** Qué gráfica está dibujando: en un portátil con dos, Chrome puede coger la floja. */
function grafica(renderer: THREE.WebGPURenderer) {
  const { device, gl } = renderer.backend as { device?: { adapterInfo?: GPUAdapterInfo }; gl?: WebGL2RenderingContext };
  if (gl) {
    const extra = gl.getExtension('WEBGL_debug_renderer_info');
    const nombre = extra ? String(gl.getParameter(extra.UNMASKED_RENDERER_WEBGL)) : 'sin nombre';
    // Chrome lo da como «ANGLE (marca, tarjeta (número) versiones…)»: basta con la tarjeta.
    return `WebGL · ${/^ANGLE \([^,]*, (?:ANGLE Metal Renderer: )?([^(,]+)/.exec(nombre)?.[1].trim() ?? nombre}`;
  }
  const { vendor, architecture, description } = device?.adapterInfo ?? {};
  return `WebGPU · ${description || [vendor, architecture].filter(Boolean).join(' ') || 'sin nombre'}`;
}

/** Botón pequeño de ajustes y su ventana, como en streetfight, y el letrero con las medidas. */
export class Ajustes {
  private readonly boton = document.createElement('button');
  private readonly fondo = document.createElement('div');
  private readonly interruptor: HTMLInputElement;
  private readonly letrero = document.createElement('div');
  private tiempo = 0;
  private imagenes = 0;
  private peor = 0;

  constructor(
    private readonly renderer: THREE.WebGPURenderer,
    private readonly nitidez: Nitidez,
    private readonly charlas: Charlas,
    private readonly vida: Vida,
    private readonly ronda: Ronda,
    private readonly mozos: Mozos,
  ) {
    this.boton.className = 'engranaje';
    this.boton.type = 'button';
    this.boton.tabIndex = -1; // Que el teclado siga siendo del juego.
    this.boton.setAttribute('aria-label', 'Ajustes');
    this.boton.innerHTML = '<svg viewBox="0 0 24 24"><path d="M4 7h9M19 7h1M4 17h1M11 17h9"/><circle cx="16" cy="7" r="2.6"/><circle cx="8" cy="17" r="2.6"/></svg>';
    this.fondo.className = 'ajustes';
    this.fondo.innerHTML = `<div role="dialog" aria-label="Ajustes"><header><strong>Ajustes</strong><button type="button" aria-label="Cerrar">✕</button></header>
      <label${compatible ? ' hidden' : ''}>Calidad alta<input id="calidad" type="checkbox" role="switch" /></label>
      <p${compatible ? ' hidden' : ''}>Reflejos, sombras y luz más reales. Pensada para ordenador: en un móvil puede ir lento o gastar mucha batería. Al cambiarla se vuelve a cargar el juego.</p>
      <label>Medir<input id="medir" type="checkbox" role="switch" /></label>
      <p>Enseña en pantalla cómo va el juego: imágenes por segundo, resolución, gráfica, lo que tardan en contestar y lo que ha tardado la carga.</p>
      <label>La carga<button id="copiar-carga" type="button">Copiar</button></label>
      <p>Copia lo que ha tardado cada archivo, cada modelo y cada programa de la gráfica.</p>
      <label>Lo hablado<button id="copiar" type="button">Copiar</button></label>
      <p>Copia las últimas conversaciones y lo que recuerda cada uno. Solo están en este aparato.</p>
      <p><a href="https://ludicon.com/sparkjs/" target="_blank" rel="noopener">Powered by spark.js⚡️</a> · Letra de sello: CNS11643 (全字庫)</p></div>`;
    this.interruptor = this.fondo.querySelector('#medir')!;
    const calidad = this.fondo.querySelector<HTMLInputElement>('#calidad')!;
    calidad.checked = alta;
    calidad.addEventListener('change', () => elegirCalidad(calidad.checked ? 'alta' : 'normal'));
    const copiable = (boton: string, texto: () => string) => {
      const copiar = this.fondo.querySelector<HTMLButtonElement>(boton)!;
      copiar.addEventListener('click', async () => {
        const bien = await navigator.clipboard.writeText(texto()).then(() => true, () => false);
        copiar.textContent = bien ? 'Copiado' : 'No se ha podido';
        window.setTimeout(() => (copiar.textContent = 'Copiar'), 2500);
      });
    };
    copiable('#copiar', () => this.charlas.transcripcion);
    copiable('#copiar-carga', informe);
    this.letrero.id = 'medidas';
    document.body.append(this.boton, this.fondo, this.letrero);

    this.boton.addEventListener('click', () => this.abrir());
    this.fondo.addEventListener('click', ({ target }) => {
      if (target === this.fondo || (target as Element).closest('header button')) this.cerrar();
    });
    this.interruptor.addEventListener('change', () => this.poner(this.interruptor.checked));
    // Con la ventana abierta las teclas no llegan al juego.
    window.addEventListener(
      'keydown',
      (e) => {
        if (!this.abierto) return;
        e.stopImmediatePropagation();
        if (e.code === 'Escape') this.cerrar();
      },
      { capture: true },
    );
    window.addEventListener('mando-ajustes', () => (this.abierto ? this.cerrar() : this.abrir()));
    window.addEventListener('mando-marcar', () => this.poner(!this.interruptor.checked));

    let medir = new URLSearchParams(location.search).has('medir');
    try {
      medir ||= localStorage.getItem(GUARDADO) === '1';
    } catch {
      // Sin almacén, empieza apagado.
    }
    this.poner(medir);
    contarCaja({ calidad: compatible ? 'compatible' : alta ? 'alta' : 'normal', grafica: grafica(renderer) });
  }

  get abierto() {
    return this.fondo.classList.contains('visible');
  }

  private abrir() {
    this.fondo.classList.add('visible');
  }

  private cerrar() {
    this.fondo.classList.remove('visible');
    this.interruptor.blur();
  }

  private poner(medir: boolean) {
    this.interruptor.checked = medir;
    this.letrero.hidden = !medir;
    this.tiempo = this.imagenes = this.peor = 0;
    try {
      localStorage.setItem(GUARDADO, medir ? '1' : '0');
    } catch {
      // Dura lo que la partida.
    }
  }

  /** En cada fotograma, con lo que ha tardado de verdad. */
  actualizar(dt: number) {
    this.tiempo += dt;
    this.imagenes++;
    this.peor = Math.max(this.peor, dt);
    if (this.tiempo < CADA) return;
    contarCaja({ fps: Math.round(this.imagenes / this.tiempo) });
    if (this.letrero.hidden) return void (this.tiempo = this.imagenes = this.peor = 0);
    const { triangles, drawCalls } = this.renderer.info.render;
    const { width, height } = this.renderer.domElement;
    const { espera } = this.charlas;
    this.letrero.textContent = [
      `${Math.round(this.imagenes / this.tiempo)} fps · peor ${Math.round(this.peor * 1000)} ms`,
      resumen(),
      `Calidad: ${alta ? 'alta' : 'normal'}`,
      `Imagen: ${width}×${height} (${Math.round(this.nitidez.parte * 100)} %)`,
      `Gráfica: ${grafica(this.renderer)}`,
      `Escena: ${(triangles / 1e6).toFixed(1).replace('.', ',')} M triángulos · ${drawCalls} piezas`,
      `Última respuesta: ${espera === undefined ? 'aún no han hablado' : `tardó ${espera.toFixed(1).replace('.', ',')} s`}`,
      `Dan: ${this.vida.resumen}`,
      `Shen: ${this.ronda.resumen}`,
      `Douzi y Shitou: ${this.mozos.resumen}`,
    ].join('\n');
    this.tiempo = this.imagenes = this.peor = 0;
  }
}
