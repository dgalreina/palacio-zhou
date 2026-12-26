import * as THREE from 'three/webgpu';
import { cameraPosition, cameraViewMatrix, materialNormal, mix, mx_noise_float, positionWorld, rotate, smoothstep, texture, vec2, vec3, vec4 } from 'three/tsl';

// El relieve menudo de la tierra, solo en calidad alta: guijarros, terrones y pisadas. Se dibuja al cargar, así no se descarga nada.

/** Metros y puntos de cada repetición. */
const LADO = 2.4;
const PUNTOS = 1024;
const GUIJARROS = 2600;
const HUELLAS = 60;
/** Con el sol tan bajo, un relieve entero daría una sombra a cada grano. */
const FUERZA = 0.8;
/** Metros a los que ya no se distingue. */
const LEJOS = 26;

function dado(semilla: number) {
  let s = semilla;
  return () => {
    s = (s + 0x6d2b79f5) | 0;
    let t = Math.imul(s ^ (s >>> 15), 1 | s);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

/** Rojo y verde, hacia dónde se inclina; azul, lo alto que está respecto a lo que lo rodea; alfa, si es piedra. */
function dibujar() {
  const azar = dado(239);
  const alto = new Float32Array(PUNTOS * PUNTOS); // En metros.
  const piedra = new Float32Array(PUNTOS * PUNTOS);
  // Terrones: ruido de varios tamaños que casa por los bordes.
  for (const [celdas, fuerza] of [[7, 0.006], [19, 0.0035], [53, 0.0018], [131, 0.0009]]) {
    const malla = Float32Array.from({ length: celdas * celdas }, () => azar() - 0.5);
    for (let j = 0; j < PUNTOS; j++) {
      const v = (j / PUNTOS) * celdas;
      const b = Math.floor(v);
      const fv = (v - b) ** 2 * (3 - 2 * (v - b));
      const [f0, f1] = [b * celdas, ((b + 1) % celdas) * celdas];
      for (let i = 0; i < PUNTOS; i++) {
        const u = (i / PUNTOS) * celdas;
        const a = Math.floor(u);
        const fu = (u - a) ** 2 * (3 - 2 * (u - a));
        const c = (a + 1) % celdas;
        const n = (malla[f0 + a] * (1 - fu) + malla[f0 + c] * fu) * (1 - fv) + (malla[f1 + a] * (1 - fu) + malla[f1 + c] * fu) * fv;
        alto[j * PUNTOS + i] += n * fuerza * 2;
      }
    }
  }
  const estampar = (radio: number, forma: (d: number, k: number) => void) => {
    const [cx, cy, giro, largo] = [azar() * PUNTOS, azar() * PUNTOS, azar() * Math.PI, 0.6 + azar() * 0.4];
    const r = (radio / LADO) * PUNTOS;
    const [c, s] = [Math.cos(giro), Math.sin(giro)];
    for (let y = Math.floor(cy - r); y <= cy + r; y++) {
      for (let x = Math.floor(cx - r); x <= cx + r; x++) {
        const [dx, dy] = [(x - cx) / r, (y - cy) / r];
        const d = Math.hypot(dx * c + dy * s, (dy * c - dx * s) / largo);
        if (d < 1) forma(d, ((y + PUNTOS) % PUNTOS) * PUNTOS + ((x + PUNTOS) % PUNTOS));
      }
    }
  };
  for (let n = 0; n < HUELLAS; n++) {
    const hondo = 0.003 + azar() * 0.004;
    estampar(0.06 + azar() * 0.08, (d, k) => (alto[k] -= hondo * (1 - d * d) ** 2));
  }
  for (let n = 0; n < GUIJARROS; n++) {
    const radio = 0.0035 + azar() ** 5 * 0.017;
    const tono = 0.5 + azar() * 0.5;
    const asoma = radio * (0.35 + azar() * 0.35);
    estampar(radio, (d, k) => {
      alto[k] += asoma * Math.sqrt(1 - d * d);
      piedra[k] = Math.max(piedra[k], tono * Math.min(1, (1 - d) * 5));
    });
  }
  const datos = new Uint8Array(PUNTOS * PUNTOS * 4);
  const metro = PUNTOS / LADO;
  const en = (i: number, j: number) => alto[((j + PUNTOS) % PUNTOS) * PUNTOS + ((i + PUNTOS) % PUNTOS)];
  for (let j = 0; j < PUNTOS; j++) {
    for (let i = 0; i < PUNTOS; i++) {
      const k = j * PUNTOS + i;
      const cerca = (en(i - 5, j) + en(i + 5, j) + en(i, j - 5) + en(i, j + 5)) / 4;
      const inclina = (a: number, b: number) => Math.round(127.5 + 127.5 * Math.max(-1, Math.min(1, ((a - b) * metro) / 2)));
      datos[k * 4] = inclina(en(i - 1, j), en(i + 1, j));
      datos[k * 4 + 1] = inclina(en(i, j - 1), en(i, j + 1));
      datos[k * 4 + 2] = Math.round(255 * Math.max(0, Math.min(1, 0.5 + (alto[k] - cerca) * 70)));
      datos[k * 4 + 3] = Math.round(255 * piedra[k]);
    }
  }
  const mapa = new THREE.DataTexture(datos, PUNTOS, PUNTOS);
  mapa.wrapS = mapa.wrapT = THREE.RepeatWrapping;
  mapa.magFilter = THREE.LinearFilter;
  mapa.minFilter = THREE.LinearMipmapLinearFilter;
  mapa.generateMipmaps = true;
  mapa.anisotropy = 16;
  mapa.needsUpdate = true;
  return mapa;
}

/** Le pone el relieve a la tierra. `cubre`: dónde hay hierba, que lo tapa. */
export function darRelieve(material: THREE.MeshStandardNodeMaterial, cubre: THREE.Node<'float'>) {
  const mapa = dibujar();
  const p = positionWorld.xz.div(LADO);
  // Dos capas giradas y de distinto tamaño, a manchas: así no se ve que se repite.
  const giro = 0.9;
  const una = texture(mapa, p).toVar();
  const otra = texture(mapa, (rotate(p, giro) as unknown as THREE.Node<'vec2'>).mul(0.73).add(0.37)).toVar();
  const cual = smoothstep(-0.25, 0.25, mx_noise_float(positionWorld.xz.mul(0.7))).toVar();
  const inclina = mix(una.xy.sub(0.5), rotate(otra.xy.sub(0.5), -giro) as unknown as THREE.Node<'vec2'>, cual).mul(2);
  const seVe = smoothstep(LEJOS, 5, positionWorld.distance(cameraPosition)).mul(cubre.mul(-0.6).add(1)).toVar();
  const empuja = vec2(inclina).mul(seVe).mul(FUERZA);
  material.normalNode = materialNormal.add(cameraViewMatrix.mul(vec4(empuja.x, 0, empuja.y, 0)).xyz).normalize();
  const alto = mix(una.z, otra.z, cual);
  const piedra = mix(una.w, otra.w, cual).mul(seVe);
  const hueco = alto.sub(0.5).mul(0.7).mul(seVe).add(1).clamp(0.45, 1.35);
  material.colorNode = (material.colorNode as THREE.Node<'vec3'>).mul(hueco).mul(mix(vec3(1), vec3(1.35, 1.38, 1.42), piedra));
}
