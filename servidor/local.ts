import { readFile } from 'node:fs/promises';
import type { Plugin } from 'vite';
import { registro } from './registros.ts';
import { atender, conQuien, PeticionMala, type Claves } from './charla.ts';
import { atenderPartida, enMemoria, pidePartida } from './partida.ts';

const LETRAS_MAXIMAS = 400_000;
const leer = (archivo: string) => readFile(new URL(`../personajes/${archivo}`, import.meta.url), 'utf8');

/** En desarrollo, el propio vite atiende las conversaciones. Las claves se quedan aquí: no llegan al navegador. */
export function charlaLocal(claves: Claves): Plugin {
  const partida = enMemoria();
  return {
    name: 'charla-local',
    configureServer(vite) {
      vite.middlewares.use('/api/charla', async (peticion, respuesta) => {
        if (peticion.method === 'GET') return void respuesta.end();
        const corte = new AbortController();
        respuesta.on('close', () => corte.abort());
        try {
          if (!peticion.headers['content-type']?.startsWith('application/json')) throw new PeticionMala('Se espera JSON');
          let cuerpo = '';
          for await (const trozo of peticion) {
            cuerpo += trozo;
            if (cuerpo.length > LETRAS_MAXIMAS) throw new PeticionMala('Demasiado largo');
          }
          const datos: unknown = JSON.parse(cuerpo);
          const apunte = registro(datos);
          if (apunte) {
            vite.config.logger.info(apunte);
            return void respuesta.end();
          }
          const pide = pidePartida(datos);
          if (pide) return void respuesta.end(`${JSON.stringify(await atenderPartida(pide, partida))}\n`);
          // Se leen cada vez: así se retoca la ficha y se nota en la siguiente frase.
          const quien = conQuien(datos);
          const [ficha, mundo] = await Promise.all([leer(`${quien}.json`), leer('mundo.md')]);
          respuesta.setHeader('Content-Type', 'application/x-ndjson; charset=utf-8');
          for await (const frase of atender(datos, { quien, ficha, mundo }, claves, corte.signal)) respuesta.write(`${JSON.stringify(frase)}\n`);
          respuesta.end(`${JSON.stringify({ fin: true })}\n`);
        } catch (error) {
          if (corte.signal.aborted) return;
          vite.config.logger.error(`Charla: ${error instanceof Error ? error.message : error}`);
          if (!respuesta.headersSent) respuesta.statusCode = error instanceof PeticionMala || error instanceof SyntaxError ? 400 : 502;
          // Si ya había empezado, se corta sin el «fin»: el juego sabe así que no ha llegado entera.
          respuesta.end();
        }
      });
    },
  };
}
