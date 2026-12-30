// npm i --no-save draco3dgltf
// node blender/sentada.mjs carpeta   (la de blender/sentada.py)
// node blender/sentada.mjs carpeta cama   (las dos de blender/acostada.py)
// Junta las caídas en public/modelos/yun-sentada.bin o yun-cama.bin, con los puntos en el orden en que los lee el juego (src/sentada.ts).
import { readFileSync, writeFileSync } from 'node:fs';
import { createRequire } from 'node:module';
const draco3d = createRequire(import.meta.url)('draco3dgltf');
const dec = await draco3d.createDecoderModule();
/** Qué posturas van en cada uno, y cuántos metros es el número más grande: lo mismo en src/sentada.ts. */
const CUAL = process.argv[3] ?? 'sentada';
const { posturas: POSTURAS, tope: TOPE } = { sentada: { posturas: ['sentada'], tope: 1 }, cama: { posturas: ['borde', 'tumbada'], tope: 1.5 } }[CUAL];
const PIEZAS = ['falda', 'gasa', 'hilo', 'lazo', 'cuentas'];

const glb = readFileSync('public/modelos/yun.glb'), largo = glb.readUInt32LE(12);
const gltf = JSON.parse(glb.subarray(20, 20 + largo).toString()), bin = glb.subarray(28 + largo);
const prims = gltf.meshes.flatMap((m) => m.primitives);

function puntos(prim) {
  const { bufferView, attributes } = prim.extensions.KHR_draco_mesh_compression, v = gltf.bufferViews[bufferView];
  const datos = bin.subarray(v.byteOffset ?? 0, (v.byteOffset ?? 0) + v.byteLength), d = new dec.Decoder(), m = new dec.Mesh(), b = new dec.DecoderBuffer();
  b.Init(new Int8Array(datos), datos.length);
  if (!d.DecodeBufferToMesh(b, m).ok()) throw new Error('draco');
  const bytes = m.num_points() * 12, ptr = dec._malloc(bytes);
  d.GetAttributeDataArrayForAllPoints(m, d.GetAttributeByUniqueId(m, attributes.POSITION), dec.DT_FLOAT32, bytes, ptr);
  return new Float32Array(dec.HEAPF32.buffer.slice(ptr, ptr + bytes));
}
const clave = (x, y, z) => [x, y, z].map((c) => Math.round(c * 2e4)).join();
const trozos = [];
for (const postura of POSTURAS) {
  const sitios = [], normales = [];
for (const nombre of PIEZAS) {
  const f = readFileSync(`${process.argv[2]}/${postura}-${nombre}.f32`), d = new Float32Array(f.buffer.slice(f.byteOffset, f.byteOffset + f.length)), de = new Map();
  for (let i = 0; i < d.length; i += 9) de.set(clave(d[i], d[i + 2], -d[i + 1]), i);
  const p = puntos(prims.find((q) => gltf.materials[q.material].name === nombre));
  let peor = 0;
  for (let i = 0; i < p.length; i += 3) {
    let k = de.get(clave(p[i], p[i + 1], p[i + 2]));
    if (k === undefined) { // Por un redondeo: el más cercano.
      let cerca = Infinity;
      for (let j = 0; j < d.length; j += 9) { const l = Math.hypot(d[j] - p[i], d[j + 2] - p[i + 1], -d[j + 1] - p[i + 2]); if (l < cerca) [cerca, k] = [l, j]; }
      peor = Math.max(peor, cerca);
    }
    sitios.push(d[k + 3], d[k + 5], -d[k + 4]);
    normales.push(d[k + 6], d[k + 8], -d[k + 7]);
  }
  if (peor > 1e-3) throw new Error(`${nombre}: la caída no es de este modelo (${peor} m)`);
  console.log(nombre, p.length / 3, 'puntos; peor encaje', peor.toFixed(6));
}
if (sitios.some((v) => Math.abs(v) >= TOPE)) throw new Error('No cabe');
trozos.push(Buffer.from(Int16Array.from(sitios, (v) => Math.round((v / TOPE) * 32767)).buffer), Buffer.from(Int8Array.from(normales, (v) => Math.round(v * 127)).buffer));
if (sitios.length % 2) trozos.push(Buffer.alloc(1)); // Lo siguiente empieza en par.
}
const todo = Buffer.concat(trozos);
writeFileSync(`public/modelos/yun-${CUAL}.bin`, todo);
console.log(`yun-${CUAL}.bin`, todo.length, 'bytes');
