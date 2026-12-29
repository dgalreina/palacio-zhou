/**
 * Cuánto tarda cada cosa de la carga: qué se está haciendo, con su reloj; una lista de lo ya hecho; y los programas que monta la
 * gráfica, uno por uno. Se ve en la pantalla de carga, y luego en «Medir» (`resumen`) o copiándolo desde los ajustes (`informe`).
 */

/** Renglones de la lista que se ven. */
const RENGLONES = 12;
/** La página lleva todo este tiempo sin responder, en milisegundos: se apunta. */
const PARON = 1000;
const ANTERIORES = 'palacio-zhou:cargas';

type Cuanto = [nombre: string, segundos: number];
interface Programa {
  nombre: string;
  /** En qué paso de la carga se ha pedido. */
  paso: string;
  s: number;
  /** Se ha montado parando la página, no de fondo: su tiempo de verdad sale en la espera a la gráfica. */
  parando: boolean;
}

let total = 0;
let megas = 0;
let deLaRed = 0;
const pasos: Cuanto[] = [];
const cosas: Cuanto[] = [];
const programas: Programa[] = [];
const parones: Cuanto[] = [];
const fallos: string[] = [];
const renglones: string[] = [];

const ahora = () => performance.now() / 1000;
const coma = (n: number) => n.toFixed(1).replace('.', ',');
const $ = (id: string) => document.getElementById(id)!;

/** Lo que aún no ha salido para el servidor (src/caja.ts). */
let sinMandar: string[] = [];
export const sacarRenglones = () => sinMandar.splice(0);
/** Se avisa al acabar cada paso. */
let alPasar = () => {};
export const avisarPasos = (aviso: () => void) => void (alPasar = aviso);

let ultimoPaso = 0;
let pasoActual = 'bajar';
let actual = 'Abriendo';
let desdeActual = 0;

/** Un renglón en la lista, con lo que ha tardado si se sabe. */
export function anotar(texto: string, s?: number) {
  if (total) return;
  const renglon = `${coma(ahora()).padStart(6)}  ${texto}${s === undefined ? '' : ` · ${coma(s)} s`}`;
  renglones.push(renglon);
  sinMandar.push(renglon);
  $('registro').textContent = renglones.slice(-RENGLONES).join('\n');
}

/** Acaba un paso y empieza otro. */
export function paso(acaba: string, empieza = '') {
  if (total) return;
  const s = ahora() - ultimoPaso;
  ultimoPaso = ahora();
  pasos.push([acaba, s]);
  anotar(`— ${acaba}`, s);
  pasoActual = empieza;
  alPasar();
}

/** Lo que se está haciendo ahora mismo, con su propio reloj. */
export function empezarA(que: string) {
  actual = que;
  desdeActual = ahora();
}

/** Por dónde va, para apuntarlo por si el móvil cierra la página. */
export const porDonde = () => `${actual}, a los ${coma(ahora())} s`;

/** Mide algo. Lo que se hace a la vez que otra cosa cuenta también lo que ha esperado por ella. */
export async function medir<T>(que: string, hacer: () => T | Promise<T>): Promise<T> {
  empezarA(que);
  const desde = ahora();
  const algo = await hacer();
  const s = ahora() - desde;
  if (!total) cosas.push([que, s]);
  anotar(que, s);
  return algo;
}

/** Un archivo ya bajado. */
export function bajado(nombre: string, url: string, bytes: number, desde: number) {
  const red = performance.getEntriesByName(new URL(url, location.href).href).at(-1) as PerformanceResourceTiming | undefined;
  // Si no ha venido nada por la red, el aparato lo tenía guardado de otra vez.
  const guardado = !!red && red.encodedBodySize > 0 && red.transferSize < bytes / 10;
  megas += bytes / 1e6;
  if (!guardado) deLaRed += bytes / 1e6;
  const s = (performance.now() - desde) / 1000;
  const que = `${guardado ? 'Ya guardado' : 'Bajado'} ${nombre}, ${coma(bytes / 1e6)} MB`;
  cosas.push([que, s]);
  anotar(que, s);
}

// --- Programas de la gráfica ---------------------------------------------------

/** «renderPipeline_piel_344» es «piel». */
const corto = (nombre = '') => nombre.replace(/^(render|compute)Pipeline_/, '').replace(/_\d+$/, '') || 'sin nombre';

/** Lo que ocupa un punto de cada clase, en bytes. */
const PUNTO: Record<string, number> = { r8unorm: 1, rg8unorm: 2, rgba16float: 8, rg32float: 8, rgba32float: 16, 'astc-4x4-unorm': 1, 'astc-4x4-unorm-srgb': 1, 'bc7-rgba-unorm': 1, 'bc7-rgba-unorm-srgb': 1, 'etc2-rgba8unorm': 1, 'etc2-rgba8unorm-srgb': 1 };
const memoria = { texturas: 0, mallas: 0, pico: 0 };

/** Suma la memoria que se le pide a la gráfica, y resta la que se suelta. */
function contarMemoria(grafica: GPUDevice) {
  const suyo = new WeakMap<object, [clase: 'texturas' | 'mallas', bytes: number]>();
  const meter = <T extends { destroy(): void }>(cosa: T, clase: 'texturas' | 'mallas', bytes: number) => {
    suyo.set(cosa, [clase, bytes]);
    memoria[clase] += bytes;
    memoria.pico = Math.max(memoria.pico, memoria.texturas + memoria.mallas);
    const soltar = cosa.destroy;
    cosa.destroy = () => {
      const [de, cuanto] = suyo.get(cosa) ?? [clase, 0];
      suyo.delete(cosa);
      memoria[de] -= cuanto;
      soltar.call(cosa);
    };
    return cosa;
  };
  const textura = grafica.createTexture;
  grafica.createTexture = (receta) => {
    const cosa = textura.call(grafica, receta);
    let bytes = 0;
    for (let i = 0; i < cosa.mipLevelCount; i++) bytes += Math.max(1, cosa.width >> i) * Math.max(1, cosa.height >> i);
    return meter(cosa, 'texturas', bytes * cosa.depthOrArrayLayers * cosa.sampleCount * (PUNTO[cosa.format] ?? 4));
  };
  const deposito = grafica.createBuffer;
  grafica.createBuffer = (receta) => meter(deposito.call(grafica, receta), 'mallas', receta.size);
}

/** Copia la receta entera, por dentro también, salvo lo que ya es de la gráfica. */
function copiar<T>(cosa: T): T {
  if (Array.isArray(cosa)) return cosa.map(copiar) as T;
  if (typeof cosa !== 'object' || cosa === null || cosa instanceof GPUShaderModule || cosa instanceof GPUPipelineLayout) return cosa;
  return Object.fromEntries(Object.entries(cosa).map(([k, v]) => [k, copiar(v)])) as T;
}

/**
 * Cuenta y cronometra los programas que se le piden a la gráfica, y los pone en fila: Three.js los encarga todos a la vez y, con
 * cien a medias, el iPhone se quedaba sin memoria y cerraba la página. `vias` son los que se montan a la vez.
 */
export function contarProgramas(grafica: GPUDevice | undefined, vias: number) {
  if (!grafica) return;
  contarMemoria(grafica);
  let pedidos = 0;
  let hechos = 0;
  const filas: Promise<unknown>[] = Array.from({ length: vias }, () => Promise.resolve());
  const seguido = <R extends { label?: string }, P>(crear: (receta: R) => Promise<P>) => (receta: R) => {
    const mia = copiar(receta); // Three.js vacía la receta y la reutiliza, y esta tiene que esperar su turno.
    const fila = pedidos++ % vias;
    const turno = filas[fila].then(() => montar(crear, mia));
    filas[fila] = turno.catch(() => {});
    return turno;
  };
  const montar = async <R extends { label?: string }, P>(crear: (receta: R) => Promise<P>, receta: R) => {
    const nombre = corto(receta.label);
    const desde = ahora();
    const enPaso = pasoActual;
    empezarA(`Material ${hechos + 1} de ${pedidos}: ${nombre}`);
    try {
      return await crear.call(grafica, receta);
    } finally {
      const s = ahora() - desde;
      hechos++;
      if (!total) programas.push({ nombre, paso: enPaso, s, parando: false });
      anotar(`Material ${hechos} de ${pedidos}: ${nombre}`, s);
    }
  };
  const parando = <R extends { label?: string }, P>(crear: (receta: R) => P) => (receta: R) => {
    const desde = ahora();
    const programa = crear.call(grafica, receta);
    if (!total) programas.push({ nombre: corto(receta.label), paso: pasoActual, s: ahora() - desde, parando: true });
    return programa;
  };
  grafica.createRenderPipelineAsync = seguido(grafica.createRenderPipelineAsync);
  grafica.createComputePipelineAsync = seguido(grafica.createComputePipelineAsync);
  grafica.createRenderPipeline = parando(grafica.createRenderPipeline);
  grafica.createComputePipeline = parando(grafica.createComputePipeline);
}

// --- Reloj y fallos --------------------------------------------------------------

let latido = performance.now();
const reloj = setInterval(() => {
  const t = performance.now();
  if (t - latido > PARON && !document.hidden) {
    const s = (t - latido) / 1000;
    parones.push([`a los ${coma(t / 1000)} s`, s]);
    anotar('La página ha estado parada', s);
  }
  latido = t;
  $('reloj').textContent = `${coma(t / 1000)} s · ${actual} · ${coma(ahora() - desdeActual)} s`;
}, 100);
document.addEventListener('visibilitychange', () => {
  latido = performance.now();
  anotar(document.hidden ? 'Has salido del juego' : 'Has vuelto al juego');
});

// Three.js cuenta sus fallos por la consola, que en un móvil no se ve.
const consola = console.error;
console.error = (...que: unknown[]) => {
  consola(...que);
  if (total) return;
  const texto = que.map(String).join(' ').slice(0, 220);
  fallos.push(texto);
  anotar(`ERROR: ${texto}`);
};

/** Los totales de las cargas de antes en este aparato: la primera y las siguientes no se parecen. */
let anteriores: string[] = [];

/** Ya se puede jugar. */
export function acabar() {
  if (total) return;
  paso('primeros fotogramas');
  total = ahora();
  clearInterval(reloj);
  console.error = consola;
  try {
    anteriores = JSON.parse(localStorage.getItem(ANTERIORES) ?? '[]');
    const esta = `${new Date().toLocaleString('es')}: ${coma(total)} s, ${programas.length} programas, ${coma(deLaRed)} MB de la red`;
    localStorage.setItem(ANTERIORES, JSON.stringify([esta, ...anteriores].slice(0, 6)));
  } catch {
    // Sin almacén, solo se sabe la de ahora.
  }
}

const enMegas = (bytes: number) => Math.round(bytes / 1e6);
/** Cómo va, para la caja negra. */
export const estado = () => ({
  momento: total ? 'jugando' : 'cargando',
  s: Math.round(ahora() * 10) / 10,
  donde: total ? '' : `${pasoActual}: ${porDonde()}`,
  programas: programas.length,
  texturas: enMegas(memoria.texturas),
  mallas: enMegas(memoria.mallas),
  pico: enMegas(memoria.pico),
  parada: Math.round(parado() * 10) / 10,
});

// --- Lo que se enseña ----------------------------------------------------------------

const lista = (que: Cuanto[]) => que.map(([nombre, s]) => `${nombre} ${coma(s)}`).join(' · ');
const lentos = (que: Cuanto[], n: number) => [...que].sort((a, b) => b[1] - a[1]).slice(0, n);
const parado = () => parones.reduce((suma, [, s]) => suma + s, 0);
const deFondo = () => programas.filter((p) => !p.parando);

function porPaso() {
  const cuenta = new Map<string, number>();
  for (const { paso } of programas) cuenta.set(paso, (cuenta.get(paso) ?? 0) + 1);
  return [...cuenta].map(([nombre, n]) => `${nombre} ${n}`).join(' · ');
}

/** Lo principal, para «Medir». */
export function resumen() {
  return [
    `Carga: ${coma(total)} s · ${coma(megas)} MB${deLaRed < megas / 10 ? ', ya guardados' : ''}`,
    `  Pasos: ${lista(pasos)}`,
    `  Programas: ${programas.length || 'no se cuentan en WebGL'}${programas.length ? ` (${porPaso()})` : ''}`,
    `  Lo más lento: ${lista(lentos([...cosas, ...deFondo().map((p): Cuanto => [`material ${p.nombre}`, p.s])], 5))}`,
    `  Memoria pedida a la gráfica: ${enMegas(memoria.texturas + memoria.mallas)} MB (texturas ${enMegas(memoria.texturas)})`,
    `  Página parada: ${coma(parado())} s${fallos.length ? ` · ${fallos.length} fallos: ${fallos[0]}` : ''}`,
  ].join('\n');
}

/** Todo, para copiarlo y mandarlo. */
export function informe() {
  const filas = (que: Cuanto[]) => que.map(([nombre, s]) => `  ${s.toFixed(2).replace('.', ',').padStart(6)}  ${nombre}`).join('\n');
  return [
    resumen(),
    navigator.userAgent,
    `\nCargas anteriores:\n  ${anteriores.join('\n  ') || 'ninguna'}`,
    `\nArchivos y modelos:\n${filas(cosas)}`,
    `\nParones:\n${filas(parones)}`,
    `\nProgramas:\n${filas(programas.map((p) => [`${p.paso} · ${p.nombre}${p.parando ? ' (parando)' : ''}`, p.s]))}`,
    `\nFallos:\n  ${fallos.join('\n  ') || 'ninguno'}`,
  ].join('\n');
}
