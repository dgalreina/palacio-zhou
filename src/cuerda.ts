// El sonido de las 25 cuerdas de la cítara: cuerdas de verdad, de un guzheng, afinadas a nuestra escala y llevadas del metal a la seda.
// Vienen seguidas en un solo archivo, que fabrica herramientas/cuerdas.py; estas medidas son las suyas.

export const CUERDAS = 25;
/** Muestras por segundo. */
export const FINURA = 32000;
/** Cada cuántos segundos empieza una. */
const CADA = 3;
const EMPIEZA = 0.1;
/** Dónde asoma la primera en el archivo tal como se hizo: al comprimirlo, cada navegador añade delante un silencio distinto. */
const ASOMA = 3371;
/** Un poco antes del golpe, para no comérselo. */
const MARGEN = 0.004;

export async function traerCuerdas(): Promise<Float32Array<ArrayBuffer>[]> {
  const r = await fetch(`${import.meta.env.BASE_URL}sonidos/citara.mp3`);
  if (!r.ok) throw new Error(`citara.mp3: ${r.status}`);
  const audio = await new OfflineAudioContext(1, 1, FINURA).decodeAudioData(await r.arrayBuffer());
  const todo = audio.getChannelData(0);
  let pico = 0;
  for (let i = 0; i < FINURA; i++) pico = Math.max(pico, Math.abs(todo[i]!));
  const corre = todo.findIndex((v) => Math.abs(v) > 0.2 * pico) - ASOMA;
  return Array.from({ length: CUERDAS }, (_, k) => {
    const desde = Math.max(0, corre + Math.round((EMPIEZA + k * CADA - MARGEN) * FINURA));
    let hasta = Math.min(todo.length, desde + (CADA - 0.1) * FINURA);
    while (hasta > desde + 1 && Math.abs(todo[hasta - 1]!) < 4e-4) hasta--; // Las agudas se callan antes.
    return todo.slice(desde, hasta);
  });
}
