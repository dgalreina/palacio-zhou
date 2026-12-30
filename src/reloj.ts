import type { Altavoz } from './altavoz';
import { cualEs, DIA, delDia, MOMENTOS, PRISA, PUESTA } from './momentos';
import sello from './sello.json';

// El reloj del juego: por dónde va el día, el arco del sol que se ve en la esquina y lo que se oye a ciertas horas.

const SVG = 'http://www.w3.org/2000/svg';
/** El arco, en su dibujo: centro y radios. */
const ARCO = { x: 70, y: 62, ancho: 52, alto: 46 };
/** Casillas de 100 en que vienen las letras (src/sello.json, letra de sello), y lo que miden aquí. */
const LETRA = { casilla: 100, lado: 25, paso: 27 };

/** Lo que se oye de lejos, sin que se vea a nadie. */
const SONIDOS = `${import.meta.env.BASE_URL}sonidos/`;
/** El gallo canta antes de clarear. Minutos del día. */
const GALLO = [54.7, 56.4, 57.9];
/** Al acabar la noche, el tambor, para levantarse; al acabar el día, la campana, para recogerse (蔡邕, 獨斷: es de época Han, algo posterior). */
const TAMBOR = 59;
const CAMPANA = 41;
/** De noche, los maderos de la ronda. */
const MADEROS = [43, 47.5, 52];

const clamp = (x: number, a: number, b: number) => Math.min(b, Math.max(a, x));
const nuevo = <K extends keyof SVGElementTagNameMap>(que: K, atributos: Record<string, string | number>) => {
  const e = document.createElementNS(SVG, que);
  for (const [k, v] of Object.entries(atributos)) e.setAttribute(k, String(v));
  return e;
};

export class Reloj {
  private readonly caja = document.createElement('div');
  private readonly astro = nuevo('g', {});
  private readonly sol = nuevo('circle', { r: 8, class: 'sol' });
  private readonly luna = nuevo('path', { d: 'M3.6 -7.6 A8.4 8.4 0 1 0 3.6 7.6 A6.6 6.6 0 1 1 3.6 -7.6 Z', class: 'luna' });
  private readonly puntos = nuevo('g', { class: 'puntos' });
  private readonly letras = nuevo('svg', { class: 'letras', height: LETRA.lado });
  private readonly nombre = document.createElement('p');
  private cual = -1;
  private deDia?: boolean;
  private readonly sonidos = new Map<string, Promise<ArrayBuffer>>();

  /** `minuto`: por dónde va el día; no vuelve a cero, sigue contando. */
  constructor(public minuto: number, private readonly altavoz: Altavoz) {
    this.caja.id = 'camino';
    this.caja.setAttribute('role', 'img');
    const dibujo = nuevo('svg', { viewBox: '0 0 140 72', class: 'arco' });
    const { x, y, ancho, alto } = ARCO;
    this.astro.append(this.sol, this.luna);
    dibujo.append(nuevo('path', { d: `M${x - ancho} ${y} A${ancho} ${alto} 0 0 1 ${x + ancho} ${y}`, class: 'curva' }), nuevo('line', { x1: 8, x2: 132, y1: y, y2: y, class: 'horizonte' }), this.puntos, this.astro);
    this.caja.append(dibujo, this.letras, this.nombre);
    document.body.append(this.caja);
    this.pintar();
  }

  /** El minuto dentro del día. */
  get hora() {
    return delDia(this.minuto);
  }

  actualizar(dt: number) {
    const antes = this.minuto;
    this.minuto += (dt / 60) * PRISA;
    const toca = (m: number) => delDia(m - antes) < this.minuto - antes;
    if (GALLO.some(toca)) void this.sonar('gallo.mp3', 0.6);
    if (toca(TAMBOR)) void this.sonar('tambor.mp3', 1);
    if (toca(CAMPANA)) void this.sonar('campana.mp3', 0.6);
    if (MADEROS.some(toca)) this.altavoz.maderos(0.3);
    this.pintar();
  }

  /** Se ha pasado la noche durmiendo: a ese minuto del día siguiente, y suenan el gallo y el tambor. Devuelve los minutos que han pasado. */
  amanecer(minuto: number) {
    const pasan = DIA - this.hora + minuto;
    this.minuto += pasan;
    this.pintar();
    void this.sonar('gallo.mp3', 0.6);
    setTimeout(() => void this.sonar('tambor.mp3', 1), 3500);
    return pasan;
  }

  private pintar() {
    const m = this.hora;
    const dia = m < PUESTA;
    const [desde, hasta] = dia ? [0, PUESTA] : [PUESTA, DIA];
    const en = (minuto: number) => {
      const a = Math.PI * (1 - clamp((minuto - desde) / (hasta - desde), 0, 1));
      return [ARCO.x + ARCO.ancho * Math.cos(a), ARCO.y - ARCO.alto * Math.sin(a)];
    };
    const [x, y] = en(m);
    this.astro.setAttribute('transform', `translate(${x.toFixed(1)} ${y.toFixed(1)})`);
    if (dia !== this.deDia) {
      this.deDia = dia;
      this.sol.style.display = dia ? '' : 'none';
      this.luna.style.display = dia ? 'none' : '';
      this.puntos.replaceChildren(...MOMENTOS.filter((q) => q.desde > desde && q.desde < hasta).map((q) => {
        const [cx, cy] = en(q.desde);
        return nuevo('circle', { cx, cy, r: 1.7 });
      }));
    }
    const cual = cualEs(m);
    if (cual === this.cual) return;
    this.cual = cual;
    const { chino, nombre } = MOMENTOS[cual];
    const ancho = LETRA.paso * (chino.length - 1) + LETRA.lado;
    this.letras.setAttribute('width', String(ancho));
    this.letras.setAttribute('viewBox', `0 0 ${ancho} ${LETRA.lado}`);
    this.letras.replaceChildren(...[...chino].map((c, i) => nuevo('path', { d: sello[c as keyof typeof sello], transform: `translate(${i * LETRA.paso} 0) scale(${LETRA.lado / LETRA.casilla})` })));
    this.nombre.textContent = nombre;
    this.caja.setAttribute('aria-label', nombre);
  }

  private async sonar(archivo: string, volumen: number) {
    if (!this.altavoz.listo) return;
    if (!this.sonidos.has(archivo)) this.sonidos.set(archivo, fetch(SONIDOS + archivo).then((r) => (r.ok ? r.arrayBuffer() : Promise.reject(new Error(String(r.status))))));
    try {
      await this.altavoz.oir((await this.sonidos.get(archivo)!).slice(0), volumen);
    } catch {
      this.sonidos.delete(archivo); // Sin conexión no se oye, y ya está.
    }
  }
}
