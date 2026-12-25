// La voz buena: Gemini, que actúa según el tono que se le pida. Google da pocas peticiones (por modelo, unas 10 por minuto y 100 al
// día, a medias con streetfight), así que se le pide la respuesta entera de una vez; el sonido va llegando mientras lo genera.

const ENDPOINT = 'https://generativelanguage.googleapis.com/v1beta/interactions?alt=sse';
const LOCUTOR = 'Umbriel';
/** Primero la mejor; cuando no da más de sí, la otra. */
const MODELOS = ['gemini-3.8-flash-tts', 'gemini-3.8-flash-lite-tts'];
/** Hasta qué hora no hay que contar con cada una, porque Google ha dicho que ya vale. */
const cerrados = new Map<string, number>();
const ESTILO =
  'Español de España, acento de Madrid, natural, nada de locutor ni de teatro. Príncipe de veinticinco años, cautivo lejos de su tierra: voz grave y cercana, elegante y melancólica. Charla cara a cara con una amiga de la infancia';
/** Lo que se espera al primer sonido, en milisegundos: suele tardar dos segundos. */
const ESPERA = 5000;
const HZ = 24_000;
/** Por debajo de este volumen es silencio; lo que tiene que durar para cortar ahí, y lo mínimo que mide un trozo, en segundos. */
const SILENCIO = 0.012 * 32768;
const PAUSA = 0.14;
const TROZO = 0.7;
const VENTANA = Math.round(0.02 * HZ);

const libres = () => MODELOS.filter((m) => (cerrados.get(m) ?? 0) < Date.now());
export const hayActor = () => libres().length > 0;

/** Lo que Google pide esperar, en milisegundos. */
function plazo(mensaje: string) {
  const [, h = 0, m = 0, s = 0] = /retry in (?:(\d+)h)?(?:(\d+)m)?(?:([\d.]+)s)?/.exec(mensaje) ?? [];
  return (Number(h) * 3600 + Number(m) * 60 + Number(s)) * 1000 || (/per day/.test(mensaje) ? 3_600_000 : 60_000);
}

function wav(pcm: Buffer) {
  const cabecera = Buffer.alloc(44);
  cabecera.write('RIFF', 0, 'latin1');
  cabecera.writeUInt32LE(36 + pcm.length, 4);
  cabecera.write('WAVEfmt ', 8, 'latin1');
  cabecera.writeUInt32LE(16, 16);
  cabecera.writeUInt16LE(1, 20);
  cabecera.writeUInt16LE(1, 22);
  cabecera.writeUInt32LE(HZ, 24);
  cabecera.writeUInt32LE(HZ * 2, 28);
  cabecera.writeUInt16LE(2, 32);
  cabecera.writeUInt16LE(16, 34);
  cabecera.write('data', 36, 'latin1');
  cabecera.writeUInt32LE(pcm.length, 40);
  return Buffer.concat([cabecera, pcm]).toString('base64');
}

/** Dónde partir sin que se note: en mitad de la primera pausa que deje un trozo decente. En bytes; 0 si aún no se puede. */
function pausa(pcm: Buffer) {
  const ventanas = Math.floor(pcm.length / 2 / VENTANA);
  let callado = 0;
  for (let i = 0; i < ventanas; i++) {
    let suena = false;
    for (let k = 0; k < VENTANA && !suena; k++) suena = Math.abs(pcm.readInt16LE(2 * (i * VENTANA + k))) > SILENCIO;
    callado = suena ? 0 : callado + 1;
    const corte = i + 1 - Math.floor(callado / 2);
    if (callado * VENTANA >= PAUSA * HZ && corte * VENTANA >= TROZO * HZ) return corte * VENTANA * 2;
  }
  return 0;
}

async function abrir(texto: string, tono: string, clave: string, corte: AbortSignal) {
  for (const model of libres()) {
    const respuesta = await fetch(ENDPOINT, {
      method: 'POST',
      headers: { 'x-goog-api-key': clave, 'Content-Type': 'application/json' },
      signal: corte,
      body: JSON.stringify({
        model,
        stream: true,
        input: [{ type: 'user_input', content: [{ type: 'text', text: texto, annotations: [{ type: 'speech_metadata', style: tono ? `${ESTILO}. Ahora, ${tono}` : ESTILO }] }] }],
        response_format: { type: 'audio' },
        generation_config: { speech_config: [{ voice: LOCUTOR }] },
      }),
    });
    if (respuesta.ok && respuesta.body) return respuesta.body;
    const mensaje = (await respuesta.text()).slice(0, 600);
    if (respuesta.status !== 429) throw new Error(`Gemini respondió ${respuesta.status}`);
    cerrados.set(model, Date.now() + plazo(mensaje));
  }
  throw new Error('Gemini no da más de sí por ahora');
}

/** El sonido de una respuesta entera, en trozos (WAV en base64) con lo que duran, según van saliendo. */
export async function* actuar(texto: string, tono: string, clave: string, corte?: AbortSignal): AsyncGenerator<{ audio: string; segundos: number; ultimo?: boolean }> {
  const tarda = new AbortController();
  const reloj = setTimeout(() => tarda.abort(new Error('Gemini tarda demasiado')), ESPERA);
  let pcm: Buffer = Buffer.alloc(0);
  let algo = false;
  const trozo = (hasta: number) => {
    const parte = pcm.subarray(0, hasta);
    pcm = pcm.subarray(hasta);
    algo = true;
    return { audio: wav(parte), segundos: parte.length / 2 / HZ };
  };
  try {
    const cuerpo = await abrir(texto, tono, clave, corte ? AbortSignal.any([corte, tarda.signal]) : tarda.signal);
    let resto = '';
    let acabado = false;
    for await (const texto of cuerpo.pipeThrough(new TextDecoderStream())) {
      const lineas = (resto + texto).split('\n');
      resto = lineas.pop()!;
      for (const linea of lineas) {
        if (!linea.startsWith('data: {')) continue;
        const { event_type, delta } = JSON.parse(linea.slice(6)) as { event_type?: string; delta?: { type?: string; data?: string } };
        if (event_type === 'step.stop') acabado = true;
        if (delta?.type !== 'audio' || !delta.data) continue;
        clearTimeout(reloj);
        pcm = Buffer.concat([pcm, Buffer.from(delta.data, 'base64')]);
      }
      for (let hasta = pausa(pcm); hasta; hasta = pausa(pcm)) yield trozo(hasta);
      if (acabado) break; // El cierre de Google tarda un segundo más.
    }
    if (!acabado) throw new Error('Gemini se ha cortado');
    if (!algo && !pcm.length) throw new Error('Gemini no ha mandado sonido');
    // Se corta en mitad de las pausas, así que siempre queda una cola; si no, un poco de silencio.
    if (pcm.length < 2) pcm = Buffer.alloc(HZ / 10);
    yield { ...trozo(pcm.length & ~1), ultimo: true };
  } finally {
    clearTimeout(reloj);
  }
}
