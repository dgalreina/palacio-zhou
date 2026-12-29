// npm i --no-save draco3dgltf
// node blender/redondear.mjs entrada.glb [salida.glb]   (sin salida, solo mide)
// Redondea, sobre la malla ya hecha, el pico de los labios, la nariz y la barbilla: nada más del modelo cambia.
import { readFileSync, writeFileSync } from 'node:fs';
import { createRequire } from 'node:module';
const draco3d = createRequire(import.meta.url)('draco3dgltf');
const [, , ENTRADA, SALIDA] = process.argv;
const dec = await draco3d.createDecoderModule(), enc = await draco3d.createEncoderModule();

const glb = readFileSync(ENTRADA), largo = glb.readUInt32LE(12);
const gltf = JSON.parse(glb.subarray(20, 20 + largo).toString()), bin = glb.subarray(28 + largo);
const trozo = (i) => { const v = gltf.bufferViews[i]; return bin.subarray(v.byteOffset ?? 0, (v.byteOffset ?? 0) + v.byteLength); };
const TIPOS = { 5126: ['FLOAT32', Float32Array], 5121: ['UINT8', Uint8Array], 5123: ['UINT16', Uint16Array] };

function abrir(prim) {
  const { bufferView, attributes } = prim.extensions.KHR_draco_mesh_compression;
  const datos = trozo(bufferView), d = new dec.Decoder(), m = new dec.Mesh(), b = new dec.DecoderBuffer();
  b.Init(new Int8Array(datos), datos.length);
  if (!d.DecodeBufferToMesh(b, m).ok()) throw new Error('draco');
  const n = m.num_points(), caras = new Uint32Array(m.num_faces() * 3), ia = new dec.DracoInt32Array();
  for (let f = 0; f < m.num_faces(); f++) { d.GetFaceFromMesh(m, f, ia); for (let q = 0; q < 3; q++) caras[f * 3 + q] = ia.GetValue(q); }
  const atr = {};
  for (const [nombre, id] of Object.entries(attributes)) {
    const a = d.GetAttributeByUniqueId(m, id), k = a.num_components(), [dt, T] = TIPOS[gltf.accessors[prim.attributes[nombre]].componentType];
    const bytes = n * k * T.BYTES_PER_ELEMENT, ptr = dec._malloc(bytes);
    d.GetAttributeDataArrayForAllPoints(m, a, dec[`DT_${dt}`], bytes, ptr);
    atr[nombre] = { k, dt, v: new T(dec.HEAPF32.buffer.slice(ptr, ptr + bytes)) };
    dec._free(ptr);
  }
  return { bufferView, n, caras, atr };
}

function cerrar(prim, { n, caras, atr }) {
  const c = new enc.MeshBuilder(), m = new enc.Mesh(), e = new enc.ExpertEncoder(m), ids = {};
  c.AddFacesToMesh(m, caras.length / 3, caras);
  for (const [nombre, { k, dt, v }] of Object.entries(atr)) {
    const tipo = nombre === 'POSITION' ? enc.POSITION : nombre === 'NORMAL' ? enc.NORMAL : /^TEX/.test(nombre) ? enc.TEX_COORD : /^COLOR/.test(nombre) ? enc.COLOR : enc.GENERIC;
    ids[nombre] = c[{ FLOAT32: 'AddFloatAttribute', UINT8: 'AddUInt8Attribute', UINT16: 'AddUInt16Attribute' }[dt]](m, tipo, n, k, v);
  }
  const x = new enc.ExpertEncoder(m);
  x.SetSpeedOptions(4, 4);
  x.SetEncodingMethod(enc.MESH_EDGEBREAKER_ENCODING);
  for (const [nombre, id] of Object.entries(ids)) if (atr[nombre].dt === 'FLOAT32') x.SetAttributeQuantization(id, nombre === 'POSITION' ? 16 : /^TEX/.test(nombre) ? 15 : /NORMAL/.test(nombre) ? 12 : 14);
  const sal = new enc.DracoInt8Array(), bytes = x.EncodeToDracoBuffer(false, sal), b = Buffer.alloc(bytes);
  if (!bytes) throw new Error('no se ha podido comprimir');
  for (let i = 0; i < bytes; i++) b[i] = sal.GetValue(i);
  prim.extensions.KHR_draco_mesh_compression.attributes = ids;
  return { b, puntos: x.GetNumberOfEncodedPoints?.() };
}

// ---- Cómo tendría que caer hacia los lados cada altura de la cara (y en mm; x → mm por detrás del centro).
const EJE = [0, 2, 4, 6, 8, 10, 13, 16, 20, 24, 28, 34, 40];
const PERSONAS = {
  principe: { suelo: 1535, menton: 1567, forma: [
    [1656, null],
    [1646, [0, 0.25, 0.9, 1.9, 3.2, 4.9, 8.1, 13, 24, 27, 29, 32, 36]], // punta de la nariz
    [1639, [0, 0.3, 1.1, 2.4, 4.0, 5.8, 8.8, 13, 24, 27, 29, 32, 36]],
    [1634, null],
    [1629, [0, 0.1, 0.4, 0.9, 1.6, 2.4, 3.9, 5.9, 9.2, 12.8, 16.6, 22, 28]], // surco
    [1622, [0, 0.05, 0.3, 0.8, 1.4, 2.2, 3.7, 5.7, 9.0, 12.8, 16.8, 23, 30]],
    [1616, [0, 0.1, 0.3, 0.7, 1.2, 1.9, 3.4, 5.4, 8.9, 13.0, 17.4, 25, 33.5]], // labio de arriba
    [1602, [0, 0.1, 0.3, 0.6, 1.1, 1.8, 3.2, 5.2, 8.7, 12.8, 17.2, 24.5, 33]], // labio de abajo
    [1588, [0, 0.1, 0.3, 0.6, 1.0, 1.6, 2.8, 4.4, 7.4, 11.1, 15.5, 23, 33]],
    [1575, [0, 0.1, 0.3, 0.6, 1.1, 1.8, 3.1, 4.8, 8.0, 12.2, 17.5, 31, 47]], // barbilla
    [1567, [0, 0.1, 0.3, 0.6, 1.1, 1.8, 3.1, 4.9, 8.6, 14.5, 99, 99, 99]],
  ],
  // Lo que se retira el centro: [altura, alto de la campana, ancho, mm].
  retira: [[1615, 5.5, 11, 1.2], [1644, 7, 8, 0.8], [1574, 9, 12, 0.5]] },
  yun: { suelo: 1450, menton: 1484, forma: [
    [1554, null],
    [1546, [0, 0.3, 1.2, 2.5, 4.2, 6.3, 11, 19, 23, 24.8, 26.5, 29.5, 33.5]], // punta de la nariz
    [1541, [0, 0.35, 1.4, 2.8, 4.4, 6.1, 9.5, 17, 21, 23, 25, 28, 32.7]],
    [1537, null],
    [1533, [0, 0.1, 0.4, 0.9, 1.6, 2.4, 3.9, 5.8, 9, 12, 14.5, 18.5, 24.5]], // surco
    [1528, [0, 0.05, 0.3, 0.8, 1.5, 2.3, 4, 6.2, 9.7, 13.2, 16.6, 21.8, 28.5]],
    [1522, [0, 0.1, 0.3, 0.8, 1.4, 2.2, 3.9, 6.2, 9.9, 14, 18.5, 25.5, 34]], // labio de arriba
    [1508, [0, 0.1, 0.3, 0.8, 1.4, 2.2, 3.9, 6.2, 10, 14.3, 19, 27.3, 39.5]], // labio de abajo
    [1500, [0, 0.1, 0.3, 0.6, 1.1, 1.7, 3, 4.8, 8, 12, 17, 26.4, 42]],
    [1489, [0, 0.1, 0.35, 0.8, 1.4, 2.3, 4.1, 6.5, 10.8, 16.6, 24, 40, 80]], // barbilla
    [1484, [0, 0.1, 0.4, 0.9, 1.7, 2.8, 5.1, 8.2, 14.2, 22, 99, 99, 99]],
  ],
  retira: [[1522, 5, 10, 0.8], [1546, 6, 7, 0.3]] },
};
const cuerpo = gltf.meshes.flatMap((m) => m.primitives).find((q) => gltf.materials[q.material].name.endsWith('.body'));
const SUYO = PERSONAS[gltf.materials[cuerpo.material].name.split('.')[0]];

// ---- El relieve, visto de frente: lo más adelantado de la piel en cada (x, y), en milímetros.
const PASO = 0.5, ANCHO = 60, Y0 = SUYO.suelo, ALTO = 160, NX = 2 * ANCHO / PASO + 1, NY = ALTO / PASO + 1;
const en = (i, j) => j * NX + i;
function relieve(p, caras) {
  const h = new Float32Array(NX * NY).fill(-999);
  for (let f = 0; f < caras.length; f += 3) {
    const t = [0, 1, 2].map((q) => { const i = caras[f + q] * 3; return [(p[i] * 1000 + ANCHO) / PASO, (p[i + 1] * 1000 - Y0) / PASO, p[i + 2] * 1000]; });
    const [a, b, c] = t, area = (b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1]);
    if (area < 1e-7) continue;
    for (let j = Math.max(0, Math.ceil(Math.min(a[1], b[1], c[1]))); j <= Math.min(NY - 1, Math.max(a[1], b[1], c[1])); j++)
      for (let i = Math.max(0, Math.ceil(Math.min(a[0], b[0], c[0]))); i <= Math.min(NX - 1, Math.max(a[0], b[0], c[0])); i++) {
        const u = ((b[0] - i) * (c[1] - j) - (c[0] - i) * (b[1] - j)) / area, v = ((c[0] - i) * (a[1] - j) - (a[0] - i) * (c[1] - j)) / area, w = 1 - u - v;
        if (u < -1e-4 || v < -1e-4 || w < -1e-4) continue;
        const z = u * a[2] + v * b[2] + w * c[2];
        if (z > h[en(i, j)]) h[en(i, j)] = z;
      }
  }
  return h;
}
const hacia = (h, x, y) => h[en(Math.round((x + ANCHO) / PASO), Math.round((y - Y0) / PASO))];
function tabla(h, titulo) {
  const X = [0, 2, 4, 6, 8, 10, 13, 16, 20, 24, 28, 34, 40, 46];
  console.log(titulo); console.log('  y\\x ' + X.map((x) => String(x).padStart(6)).join(''));
  for (let y = Y0 + 129; y >= Y0 + 11; y -= 3) console.log(y + '  ' + X.map((x) => (hacia(h, 0, y) - (hacia(h, x, y) + hacia(h, -x, y)) / 2).toFixed(1).padStart(6)).join('') + '  | ' + hacia(h, 0, y).toFixed(1));
}

const piel = abrir(cuerpo), P = piel.atr.POSITION.v;
const antes = relieve(P, piel.caras);
tabla(antes, 'ANTES (mm por detrás del centro)');
if (!SALIDA) process.exit(0);
if (gltf.asset.extras?.redondeado) throw new Error('Esta cara ya está redondeada.');
gltf.asset.extras = { ...gltf.asset.extras, redondeado: true };

const { forma: FORMA, retira: RETIRA } = SUYO;
const suave = (t) => { t = Math.min(1, Math.max(0, t)); return t * t * (3 - 2 * t); };
const mezcla = (xs, ys, x) => { let k = 1; while (k < xs.length - 1 && x > xs[k]) k++; return ys[k - 1] + (ys[k] - ys[k - 1]) * Math.min(1, Math.max(0, (x - xs[k - 1]) / (xs[k] - xs[k - 1]))); };

let campo = new Float32Array(NX * NY);
for (let j = 0; j < NY; j++) {
  const y = Math.max(SUYO.menton, Y0 + j * PASO);
  if (y >= FORMA[0][0]) continue;
  let k = 1; while (k < FORMA.length - 1 && y < FORMA[k][0]) k++;
  const [y1, f1] = FORMA[k - 1], [y0, f0] = FORMA[k], t = suave((y1 - y) / (y1 - y0));
  for (let i = 0; i < NX; i++) {
    const x = Math.abs(i * PASO - ANCHO);
    if (x > 40) continue;
    const real = hacia(antes, 0, y) - (hacia(antes, x, y) + hacia(antes, -x, y)) / 2;
    const falta = (f) => f ? Math.min(6, Math.max(0, real - mezcla(EJE, f, x))) : 0;
    campo[en(i, j)] = (falta(f1) * (1 - t) + falta(f0) * t) * (1 - suave((x - 30) / 10));
  }
}
function difuminar(h, s, dx, dy) {
  const r = Math.ceil(3 * s / PASO), g = Array.from({ length: 2 * r + 1 }, (_, q) => Math.exp(-(((q - r) * PASO / s) ** 2) / 2)), o = new Float32Array(h.length);
  for (let j = 0; j < NY; j++) for (let i = 0; i < NX; i++) {
    let a = 0, b = 0;
    for (let q = -r; q <= r; q++) { const u = i + q * dx, v = j + q * dy; if (u < 0 || v < 0 || u >= NX || v >= NY) continue; a += h[en(u, v)] * g[q + r]; b += g[q + r]; }
    o[en(i, j)] = a / b;
  }
  return o;
}
campo = difuminar(difuminar(campo, 1.8, 1, 0), 2.6, 0, 1);
for (let j = 0; j < NY; j++) for (let i = 0; i < NX; i++) for (const [y, alto, ancho, mm] of RETIRA) campo[en(i, j)] -= mm * Math.exp(-(((Y0 + j * PASO - y) / alto) ** 2) - (((i * PASO - ANCHO) / ancho) ** 2));
// La hondura de la piel, sin la rendija de la boca, para que lo de dentro (paladar, garganta) no se mueva.
const fuera = difuminar(antes.map((v) => Math.max(v, 60)), 3, 0, 1);
// Por debajo del mentón lo que se ve es el cuello, que no se mueve: se sigue contando desde la barbilla.
const menton = Math.round((SUYO.menton + 3 - Y0) / PASO);
for (let j = 0; j < menton; j++) for (let i = 0; i < NX; i++) fuera[en(i, j)] = Math.max(fuera[en(ANCHO / PASO, menton)] - 24, fuera[en(i, menton)]);

/** Milímetros que se adelanta un punto. */
function sale(x, y, z) {
  const u = (x * 1000 + ANCHO) / PASO, v = (y * 1000 - Y0) / PASO;
  if (u < 0 || v < 0 || u >= NX - 1 || v >= NY - 1) return 0;
  const i = Math.floor(u), j = Math.floor(v), a = u - i, b = v - j;
  const lee = (h) => (h[en(i, j)] * (1 - a) + h[en(i + 1, j)] * a) * (1 - b) + (h[en(i, j + 1)] * (1 - a) + h[en(i + 1, j + 1)] * a) * b;
  return lee(campo) * (1 - suave((lee(fuera) - z * 1000 - 8) / 22));
}

/** Normales de la malla, cosidas por donde la textura la corta. */
function normales(p, caras) {
  const n = p.length / 3, de = new Int32Array(n), sitios = new Map(), s = new Float64Array(p.length);
  for (let i = 0; i < n; i++) { const c = [p[i * 3], p[i * 3 + 1], p[i * 3 + 2]].map((v) => Math.round(v * 4e4)).join(); if (!sitios.has(c)) sitios.set(c, i); de[i] = sitios.get(c); }
  return { de, calcula(q) {
    s.fill(0);
    for (let f = 0; f < caras.length; f += 3) {
      const [a, b, c] = [0, 1, 2].map((k) => caras[f + k] * 3), u = [0, 1, 2].map((k) => q[b + k] - q[a + k]), v = [0, 1, 2].map((k) => q[c + k] - q[a + k]);
      const m = [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]];
      for (const w of [a, b, c]) for (let k = 0; k < 3; k++) s[de[w / 3] * 3 + k] += m[k];
    }
    const o = new Float32Array(p.length);
    for (let i = 0; i < n; i++) { const w = de[i] * 3, l = Math.hypot(s[w], s[w + 1], s[w + 2]) || 1; for (let k = 0; k < 3; k++) o[i * 3 + k] = s[w + k] / l; }
    return o;
  } };
}

const cambios = new Map();
function mover(prim, abierto) {
  const { atr, n, caras } = abierto, p = atr.POSITION.v, viejo = p.slice(), N = atr.NORMAL.v;
  let movidos = 0, max = 0;
  for (let i = 0; i < n; i++) { const d = sale(p[i * 3], p[i * 3 + 1], p[i * 3 + 2]); if (Math.abs(d) > 0.01) { p[i * 3 + 2] += d / 1000; movidos++; max = Math.max(max, Math.abs(d)); } }
  const c = normales(viejo, caras), a = c.calcula(viejo), b = c.calcula(p);
  for (let i = 0; i < n * 3; i += 3) {
    const d = [0, 1, 2].map((k) => b[i + k] - a[i + k]);
    if (Math.hypot(...d) < 1e-5) continue;
    const m = d.map((v, k) => N[i + k] + v), l = Math.hypot(...m);
    for (let k = 0; k < 3; k++) N[i + k] = m[k] / l;
  }
  const { b: bytes } = cerrar(prim, abierto);
  cambios.set(abierto.bufferView, bytes);
  const ac = gltf.accessors[prim.attributes.POSITION];
  for (let k = 0; k < 3; k++) { ac.min[k] = Infinity; ac.max[k] = -Infinity; for (let i = 0; i < n; i++) { ac.min[k] = Math.min(ac.min[k], p[i * 3 + k]); ac.max[k] = Math.max(ac.max[k], p[i * 3 + k]); } }
  console.log(gltf.materials[prim.material].name, 'puntos', n, 'movidos', movidos, 'máx mm', max.toFixed(2), 'bytes', gltf.bufferViews[abierto.bufferView].byteLength, '→', bytes.length);
}
mover(cuerpo, piel);
const barba = gltf.meshes.flatMap((m) => m.primitives).find((q) => gltf.materials[q.material].name === 'barba');
if (barba) mover(barba, abrir(barba));
tabla(relieve(P, piel.caras), 'DESPUÉS');

// ---- El archivo, con lo demás tal cual estaba.
const partes = []; let pos = 0;
gltf.bufferViews.forEach((v, i) => {
  const d = cambios.get(i) ?? trozo(i), relleno = Buffer.alloc((4 - (d.length % 4)) % 4);
  v.byteOffset = pos; v.byteLength = d.length; partes.push(d, relleno); pos += d.length + relleno.length;
});
gltf.buffers[0].byteLength = pos;
let j = Buffer.from(JSON.stringify(gltf)); j = Buffer.concat([j, Buffer.alloc((4 - (j.length % 4)) % 4, 0x20)]);
const cab = (l, t) => { const b = Buffer.alloc(8); b.writeUInt32LE(l, 0); b.writeUInt32LE(t, 4); return b; };
const ini = Buffer.alloc(12); ini.write('glTF'); ini.writeUInt32LE(2, 4); ini.writeUInt32LE(28 + j.length + pos, 8);
writeFileSync(SALIDA, Buffer.concat([ini, cab(j.length, 0x4e4f534a), j, cab(pos, 0x004e4942), ...partes]));
