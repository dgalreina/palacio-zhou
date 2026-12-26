import type { Locutor } from './personas.ts';

/**
 * La voz de todos: Chirp 3 HD de Google, rápida y sin cupo diario. Hubo otra que actuaba, de Gemini, pero tardaba dos segundos más.
 */
const ENDPOINT = 'https://eu-texttospeech.googleapis.com/v1/text:synthesize';
const IDIOMA = 'es-ES';
/** Algo más pausada que la normal, si no se dice otra cosa. */
const RITMO = 0.94;
/** Lo normal es medio segundo o uno. A veces una petición se queda colgada: se vuelve a pedir en vez de esperarla. */
const ESPERA = 5000;
const INTENTOS = 3;

/** Google ha contestado que no. */
class Rechazo extends Error {}

/** Una frase → MP3 en base64. */
async function pedir(texto: string, { nombre, ritmo = RITMO }: Locutor, clave: string, corte?: AbortSignal): Promise<string> {
  const tope = AbortSignal.timeout(ESPERA);
  const respuesta = await fetch(ENDPOINT, {
    method: 'POST',
    headers: { 'X-Goog-Api-Key': clave, 'Content-Type': 'application/json' },
    body: JSON.stringify({ input: { text: texto }, voice: { languageCode: IDIOMA, name: `${IDIOMA}-Chirp3-HD-${nombre}` }, audioConfig: { audioEncoding: 'MP3', speakingRate: ritmo } }),
    signal: corte ? AbortSignal.any([tope, corte]) : tope,
  });
  if (!respuesta.ok) throw new Rechazo(`La voz de Google respondió ${respuesta.status}`, { cause: respuesta.status });
  const { audioContent } = (await respuesta.json()) as { audioContent?: string };
  if (!audioContent) throw new Error('La voz de Google no devolvió audio');
  return audioContent;
}

/** Lo mismo, con reintentos si se cuelga, se corta la conexión o Google tiene un fallo suyo. */
export async function decir(texto: string, locutor: Locutor, clave: string, corte?: AbortSignal): Promise<string> {
  for (let intento = 1; ; intento++) {
    try {
      return await pedir(texto, locutor, clave, corte);
    } catch (error) {
      const inutil = error instanceof Rechazo && (error.cause as number) < 500;
      if (intento === INTENTOS || inutil || corte?.aborted) throw error;
    }
  }
}
