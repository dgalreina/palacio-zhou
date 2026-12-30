// Pide una imagen a OpenAI: node herramientas/imagen.mjs salida.png 1024x1024 encargo.txt [referencia.png …]
// La clave se lee de OPENAI_API_KEY o del archivo .env que diga OPENAI_ENV. No se enseña nunca ni se copia al repositorio.
// Cada llamada cuesta dinero: una imagen por intento, y mirarla antes de pedir otra.
import { readFileSync, writeFileSync } from 'node:fs';
import { basename } from 'node:path';

const [salida, tamaño, encargo, ...referencias] = process.argv.slice(2);
if (!encargo) throw new Error('Uso: imagen.mjs salida.png 1024x1024|1536x1024|1024x1536 encargo.txt [referencias…]');
const deArchivo = () => readFileSync(process.env.OPENAI_ENV ?? '', 'utf8').match(/^OPENAI_API_KEY=["']?([^"'\r\n]+)/m)?.[1].trim();
const clave = process.env.OPENAI_API_KEY ?? deArchivo();
if (!clave) throw new Error('Falta la clave de OpenAI');

const datos = { model: 'gpt-image-2.5-sunburst', size: tamaño, quality: 'high', prompt: readFileSync(encargo, 'utf8') };
const tipo = (r) => (/\.png$/i.test(r) ? 'image/png' : /\.webp$/i.test(r) ? 'image/webp' : 'image/jpeg');
let cuerpo = JSON.stringify(datos);
const cabeceras = { Authorization: `Bearer ${clave}` };
if (referencias.length) {
  cuerpo = new FormData();
  for (const [k, v] of Object.entries(datos)) cuerpo.set(k, v);
  for (const r of referencias) cuerpo.append('image[]', new Blob([readFileSync(r)], { type: tipo(r) }), basename(r));
} else cabeceras['Content-Type'] = 'application/json';

const t = Date.now();
const r = await fetch(`https://api.openai.com/v1/images/${referencias.length ? 'edits' : 'generations'}`, { method: 'POST', headers: cabeceras, body: cuerpo });
const j = await r.json();
if (!r.ok) throw new Error(`${r.status} ${String(j.error?.message).replaceAll(clave, '***')}`);
writeFileSync(salida, Buffer.from(j.data[0].b64_json, 'base64'));
console.log('hecha', salida, `${((Date.now() - t) / 1000).toFixed(0)} s`);
