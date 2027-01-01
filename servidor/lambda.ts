import { GetParametersCommand, SSMClient } from '@aws-sdk/client-ssm';
import type { Writable } from 'node:stream';
import dan from '../personajes/dan.json';
import douzi from '../personajes/douzi.json';
import miying from '../personajes/miying.json';
import mundo from '../personajes/mundo.md';
import shen from '../personajes/shen.json';
import shitou from '../personajes/shitou.json';
import { atender, conQuien, PeticionMala, type Claves } from './charla.ts';
import { atenderPartida, pidePartida } from './partida.ts';
import type { Quien } from './personas.ts';
import { registro } from './registros.ts';
import { enTabla } from './tabla.ts';

// Las conversaciones en internet: una Lambda con dirección propia que va soltando las frases según salen.

interface Peticion {
  requestContext: { http: { method: string } };
  headers: Record<string, string | undefined>;
  body?: string;
  isBase64Encoded?: boolean;
}

declare const awslambda: {
  streamifyResponse(atender: (peticion: Peticion, salida: Writable) => Promise<void>): unknown;
  HttpResponseStream: { from(salida: Writable, datos: { statusCode: number; headers?: Record<string, string> }): Writable };
};

const { ORIGEN, CLAVE_ANTHROPIC, CLAVE_GOOGLE, TABLA } = process.env as Record<string, string>;
const FICHAS: Record<Quien, object> = { dan, shen, douzi, shitou, miying };
const partida = enTabla(TABLA);
let claves: Promise<Claves> | undefined;

async function pedirClaves(): Promise<Claves> {
  const { Parameters = [] } = await new SSMClient().send(new GetParametersCommand({ Names: [CLAVE_ANTHROPIC, CLAVE_GOOGLE], WithDecryption: true }));
  const clave = (nombre: string) => {
    const valor = Parameters.find((p) => p.Name === nombre)?.Value;
    if (!valor) throw new Error(`Falta ${nombre}`);
    return valor;
  };
  return { anthropic: clave(CLAVE_ANTHROPIC), google: clave(CLAVE_GOOGLE) };
}

/** Se piden una vez y sirven mientras la Lambda siga despierta; si falla, se vuelve a intentar. */
const leerClaves = () =>
  (claves ??= pedirClaves().catch((error) => {
    claves = undefined;
    throw error;
  }));

export const handler = awslambda.streamifyResponse(async (peticion, salida) => {
  const responder = (statusCode: number) => {
    const respuesta = awslambda.HttpResponseStream.from(salida, { statusCode, headers: { 'Content-Type': 'application/x-ndjson; charset=utf-8' } });
    // El código y las cabeceras solo salen con un `write`; con `end` a secas se pierden.
    respuesta.write('');
    return respuesta;
  };
  let respuesta: Writable | undefined;
  try {
    if (peticion.headers.origin !== ORIGEN) throw new PeticionMala('Origen desconocido');
    // El juego llama al acercarse al personaje, para que esto ya esté despierto cuando le hablen.
    if (peticion.requestContext.http.method === 'GET') await leerClaves();
    else {
      const datos: unknown = JSON.parse(Buffer.from(peticion.body ?? '', peticion.isBase64Encoded ? 'base64' : 'utf8').toString());
      const apunte = registro(datos);
      if (apunte) {
        console.log(apunte);
        return void responder(200).end();
      }
      const pide = pidePartida(datos);
      if (pide) {
        const lista = await atenderPartida(pide, partida);
        respuesta = responder(200);
        return void respuesta.end(`${JSON.stringify(lista)}\n`);
      }
      const quien = conQuien(datos);
      for await (const frase of atender(datos, { quien, ficha: JSON.stringify(FICHAS[quien], null, 2), mundo }, await leerClaves())) {
        respuesta ??= responder(200);
        respuesta.write(`${JSON.stringify(frase)}\n`);
      }
    }
    respuesta ??= responder(200);
    respuesta.end(`${JSON.stringify({ fin: true })}\n`);
  } catch (error) {
    const mala = error instanceof PeticionMala || error instanceof SyntaxError;
    // Nunca lo que se ha dicho: solo qué ha fallado.
    if (!mala) console.error(error instanceof Error ? `${error.name}: ${error.message.slice(0, 300)}` : 'Fallo');
    // Si ya había empezado, se corta sin el «fin»: el juego sabe así que no ha llegado entera.
    (respuesta ?? responder(mala ? 400 : 502)).end();
  }
});
