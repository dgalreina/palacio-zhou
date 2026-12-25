/**
 * El único sitio que sabe con qué voz se habla: la masculina de Google que usa también el proyecto trainer.
 */
const ENDPOINT = 'https://eu-texttospeech.googleapis.com/v1/text:synthesize';
const VOZ = { languageCode: 'es-ES', name: 'es-ES-Wavenet-E' };
/** Algo más pausada que la normal. */
const RITMO = 0.94;
const ESPERA = 12_000;

/** Una frase → MP3 en base64. */
export async function decir(texto: string, clave: string, corte?: AbortSignal): Promise<string> {
  const tope = AbortSignal.timeout(ESPERA);
  const respuesta = await fetch(ENDPOINT, {
    method: 'POST',
    headers: { 'X-Goog-Api-Key': clave, 'Content-Type': 'application/json' },
    body: JSON.stringify({ input: { text: texto }, voice: VOZ, audioConfig: { audioEncoding: 'MP3', speakingRate: RITMO } }),
    signal: corte ? AbortSignal.any([tope, corte]) : tope,
  });
  if (!respuesta.ok) throw new Error(`La voz de Google respondió ${respuesta.status}`);
  const { audioContent } = (await respuesta.json()) as { audioContent?: string };
  if (!audioContent) throw new Error('La voz de Google no devolvió audio');
  return audioContent;
}
