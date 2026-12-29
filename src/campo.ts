import * as THREE from 'three/webgpu';
import { attribute, float, materialColor, max, min, mix, mx_noise_float, positionLocal, positionWorld, smoothstep, time, transformNormalToView, vec2, vec3 } from 'three/tsl';
import { alta } from './calidad';
import { darRelieve } from './relieve';
import { dado } from './azar';
import { luzDelPatio } from './muralla';
import { trocear } from './trocear';
import { SOLARES, CAMINO, hierba, MURALLA, PATIO, RIO, SENDA, SENDAS, terreno } from './terreno.ts';

// La tierra de alrededor del palacio, dentro y fuera de la muralla: su forma, su color y las matas de hierba seca.

/** Lo que mide el dibujo de la tierra y el tono con que acaba el patio por los bordes: igual que en blender/palacio.py. */
const DIBUJO = 2.6;
const TONO = 0.9;
const LEJOS = 720;
const SOLAPE = 0.3;

/** La misma cuenta que `hierba`, en src/terreno.ts, para la tarjeta gráfica. */
function verdor() {
  const { x, z } = positionWorld;
  const lado = x.abs();
  const { x0, x1, z0, z1 } = MURALLA;
  const muro = min(min(x.sub(x0), float(x1).sub(x)), min(z.sub(z0), float(z1).sub(z)));
  const lejos = vec2(max(0, lado.sub(PATIO.x)), max(0, max(z.sub(PATIO.z1), float(PATIO.z0).sub(z)))).length();
  const patios = smoothstep(0, 16, lejos).mul(0.45).add(smoothstep(30, 52, z).mul(0.35));
  // En el llano, entre las casas, la tierra está pisada.
  const fuera = smoothstep(2, 15, muro).oneMinus().mul(smoothstep(112, 130, z).mul(0.6).oneMinus());
  const solar = SOLARES.map((s) => vec2(max(0, max(float(s.x0).sub(x), x.sub(s.x1))), max(0, max(float(s.z0).sub(z), z.sub(s.z1)))).length() as THREE.Node<'float'>).reduce((a, b) => min(a, b) as unknown as THREE.Node<'float'>);
  return max(fuera, patios.mul(smoothstep(112, 130, z).oneMinus())).mul(smoothstep(2, 4.5, lado)).mul(smoothstep(0, 5, solar));
}

/** 1 en medio de una senda y 0 fuera, con la orilla desigual. */
function pisada() {
  const p = positionWorld.xz.add(vec2(mx_noise_float(positionWorld.xz.mul(0.3)), mx_noise_float(positionWorld.xz.mul(0.3).add(40))).mul(0.8));
  const lejos = SENDAS.map(([[a, b], [c, d]]) => {
    const va = vec2(c - a, d - b);
    const de = p.sub(vec2(a, b));
    return de.sub(va.mul(de.dot(va).div((c - a) ** 2 + (d - b) ** 2).clamp())).length() as unknown as THREE.Node<'float'>;
  }).reduce((a, b) => min(a, b) as unknown as THREE.Node<'float'>);
  return smoothstep(SENDA.dentro, SENDA.fuera, lejos).oneMinus();
}

/** Tierra que se cubre de hierba seca a manchas. */
export function vestirTierra(original: THREE.MeshStandardMaterial) {
  const material = new THREE.MeshStandardNodeMaterial();
  THREE.MeshStandardMaterial.prototype.copy.call(material, original);
  material.name = original.name;
  const p = positionWorld.xz;
  const senda = pisada();
  const verde = verdor().mul(senda.oneMinus());
  const manchas = mx_noise_float(p.mul(0.23)).add(mx_noise_float(p.mul(0.9)).mul(0.5));
  const cubre = smoothstep(-0.25, 0.45, manchas.add(verde.sub(0.5))).mul(verde);
  const briznas = mx_noise_float(p.mul(11)).mul(0.28).add(mx_noise_float(p.mul(0.05)).mul(0.22)).add(1);
  const tono = mx_noise_float(p.mul(0.12)).mul(0.12).add(1);
  material.colorNode = materialColor.mul(tono).mul(senda.mul(0.24).add(1)).mul(mix(vec3(1), vec3(1.42, 1.38, 0.86).mul(briznas), cubre));
  if (alta) darRelieve(material, cubre);
  return material as unknown as THREE.MeshStandardMaterial;
}

/** Cortes de `a` a `b`, con un paso que crece `razon` veces de uno a otro. */
function cortes(a: number, b: number, paso: number, razon = 1) {
  const sitios = [a];
  const signo = Math.sign(b - a);
  while (Math.abs(b - sitios.at(-1)!) > paso * 1.4) {
    sitios.push(sitios.at(-1)! + signo * paso);
    paso *= razon;
  }
  sitios.push(b);
  return sitios;
}

/** Todo el suelo menos el del patio, hasta fundirse con las colinas del cielo. */
export function crearCampo(patio: THREE.Mesh) {
  const { x0, x1, z0, z1 } = MURALLA;
  // El borde se mete un poco por debajo del patio, para que en la junta no quede rendija.
  const lado = (fin: number) => [...cortes(0, 1.6, 0.08), ...cortes(1.6, 6, 0.45).slice(1), ...cortes(6, PATIO.x - SOLAPE, 4).slice(1), PATIO.x, ...cortes(PATIO.x, fin, 3).slice(1), ...cortes(fin, LEJOS, 3, 1.13).slice(1)];
  const xs = [...lado(-x0 + 4).slice(1).map((x) => -x).reverse(), ...lado(x1 + 4)];
  const zs = [
    ...cortes(z0 - 4, -LEJOS, 3, 1.14).reverse(),
    ...cortes(z0 - 4, PATIO.z0, 3).slice(1),
    ...cortes(PATIO.z0 + SOLAPE, PATIO.z1 - SOLAPE, 4),
    PATIO.z1,
    ...cortes(PATIO.z1, z1 + 4, 1.5).slice(1),
    ...cortes(z1 + 4, 128, 2).slice(1),
    ...cortes(128, RIO.z - RIO.medio - 14, 6).slice(1),
    ...cortes(RIO.z - RIO.medio - 14, RIO.z - 20, 2).slice(1),
    ...cortes(RIO.z - 20, LEJOS, 5, 1.1).slice(1),
  ];
  const cuantos = xs.length * zs.length;
  const posiciones = new Float32Array(cuantos * 3);
  const uvs = new Float32Array(cuantos * 2);
  const { x: rodada, ancho, hondo } = CAMINO.rodada;
  zs.forEach((z, j) =>
    xs.forEach((x, i) => {
      const k = j * xs.length + i;
      const huella = hondo * Math.exp(-(((Math.abs(x) - rodada) / ancho) ** 2));
      const debajo = Math.abs(x) < PATIO.x && z > PATIO.z0 && z < PATIO.z1 ? 0.04 : 0;
      posiciones.set([x, terreno(x, z) - huella - debajo, z], k * 3);
      uvs.set([x / DIBUJO, 1 + z / DIBUJO], k * 2);
    }),
  );
  const caras: number[] = [];
  const dentro = PATIO.x - SOLAPE - 0.01;
  for (let j = 0; j < zs.length - 1; j++) {
    for (let i = 0; i < xs.length - 1; i++) {
      // El patio ya tiene su suelo.
      if (xs[i] >= -dentro - 0.02 && xs[i + 1] <= dentro + 0.02 && zs[j] >= PATIO.z0 + SOLAPE - 0.01 && zs[j + 1] <= PATIO.z1 - SOLAPE + 0.01) continue;
      const a = j * xs.length + i;
      const b = a + xs.length;
      caras.push(a, b, b + 1, a, b + 1, a + 1);
    }
  }
  const forma = new THREE.BufferGeometry();
  forma.setAttribute('position', new THREE.BufferAttribute(posiciones, 3));
  forma.setAttribute('uv', new THREE.BufferAttribute(uvs, 2));
  // Recibe la misma luz del cielo que el patio en su borde: así no se nota dónde se juntan.
  const luz = luzDelPatio(patio);
  forma.setAttribute('uv1', new THREE.BufferAttribute(new Float32Array(cuantos * 2).map((_, i) => luz[i % 2]), 2));
  // Del mismo tipo que el del patio, para que compartan programa.
  forma.setAttribute('color', new THREE.BufferAttribute(new Uint16Array(cuantos * 4).map((_, i) => 65535 * [TONO, TONO * 0.985, TONO * 0.96, 1][i % 4]), 4, true));
  forma.setIndex(caras);
  forma.computeVertexNormals();
  const suelo = new THREE.Mesh(forma, patio.material);
  suelo.name = 'campo';
  suelo.receiveShadow = true;
  // Más menudo dentro de la muralla, que es de donde se mira.
  const banda = (v: number, cortes: number[]) => cortes.filter((c) => v > c).length;
  return trocear(suelo, (x, _, z) => `${banda(x, [x0, -208, -PATIO.x, 0, PATIO.x, x1])},${banda(z, [z0, PATIO.z0, PATIO.z1, z1, 180])}`);
}

// --- Las matas ---------------------------------------------------------------------------

const MATAS = 20000;
/** Lado de cada parcela: las que no se ven no se dibujan. */
const PARCELA = 45;

/** Una mata de hojas finas que se abren y se doblan. */
function mata(azar: () => number) {
  const puntos: number[] = [];
  const alturas: number[] = [];
  const caras: number[] = [];
  for (let h = 0; h < 8; h++) {
    const giro = azar() * Math.PI * 2;
    const [c, s] = [Math.cos(giro), Math.sin(giro)];
    const pie = azar() * 0.09;
    const alto = 0.5 + azar() * 0.5;
    const cae = 0.12 + azar() * 0.4;
    const n = puntos.length / 3;
    for (const [t, ancho] of [[0, 0.016], [0.5, 0.013], [1, 0]]) {
      const lejos = pie + cae * t * t;
      for (const lado of ancho ? [-1, 1] : [0]) {
        puntos.push(c * lejos - s * ancho * lado, alto * t * (1 - 0.18 * t * cae), s * lejos + c * ancho * lado);
        alturas.push(t);
      }
    }
    caras.push(n, n + 1, n + 3, n, n + 3, n + 2, n + 2, n + 3, n + 4);
  }
  const forma = new THREE.BufferGeometry();
  forma.setAttribute('position', new THREE.Float32BufferAttribute(puntos, 3));
  forma.setAttribute('altura', new THREE.Float32BufferAttribute(alturas, 1));
  forma.setIndex(caras);
  return forma;
}

/** Matas de hierba seca, que se mecen con el viento. */
export function crearHierba(cielo: THREE.Texture, fuerza: number) {
  const azar = dado(7);
  const material = new THREE.MeshStandardNodeMaterial({ side: THREE.DoubleSide, roughness: 1, envMap: cielo, envMapIntensity: fuerza });
  const altura = attribute('altura', 'float') as unknown as THREE.Node<'float'>;
  const racha = mx_noise_float(vec3(positionWorld.x.mul(0.12).add(time.mul(0.55)), positionWorld.z.mul(0.12), time.mul(0.12)));
  const temblor = time.mul(3.1).add(positionLocal.x.mul(5)).sin().mul(0.25);
  const mece = altura.mul(altura).mul(racha.add(0.25).add(temblor.mul(0.35)).mul(0.13));
  material.positionNode = positionLocal.add(vec3(mece, float(0), mece.mul(-0.5)));
  // Mira hacia arriba, como el suelo, por las dos caras: así no sale a rayas claras y oscuras.
  material.normalNode = transformNormalToView(vec3(0, 1, 0));
  const seca = mix(vec3(0.16, 0.115, 0.045), vec3(0.45, 0.335, 0.145), altura);
  material.colorNode = seca.mul(mx_noise_float(positionWorld.xz.mul(0.8)).mul(0.35).add(1));

  const formas = [mata(azar), mata(azar), mata(azar)];
  const parcelas = new Map<string, THREE.Matrix4[]>();
  const sitio = new THREE.Vector3();
  const giro = new THREE.Quaternion();
  const talla = new THREE.Vector3();
  const arriba = new THREE.Vector3(0, 1, 0);
  for (let puestas = 0; puestas < MATAS; ) {
    // Más cuanto más cerca del camino, que es de donde se mira; y en los otros patios, a corros.
    const cerca = azar() < 0.62;
    const x = cerca ? (azar() * 2 - 1) * (azar() < 0.35 ? 40 : 120) : MURALLA.x0 + 1.5 + azar() * (MURALLA.x1 - MURALLA.x0 - 3);
    const z = cerca ? 30 + azar() * 43.5 : MURALLA.z0 + 1.5 + azar() * (MURALLA.z1 - MURALLA.z0 - 3);
    const corro = Math.sin(x * 0.9 + Math.sin(z * 0.7) * 2) * Math.sin(z * 0.8 + Math.sin(x * 0.5) * 2);
    if (azar() > hierba(x, z) ** 1.5 * (0.6 + 0.6 * corro)) continue;
    puestas++;
    const tamano = (0.22 + azar() ** 2 * 0.55 + 0.12 * corro) * (0.5 + 0.5 * hierba(x, z));
    talla.set(tamano * 1.15, tamano, tamano * 1.15);
    const matriz = new THREE.Matrix4().compose(sitio.set(x, terreno(x, z) - 0.02, z), giro.setFromAxisAngle(arriba, azar() * 7), talla);
    const clave = `${Math.floor(x / PARCELA)},${Math.floor(z / PARCELA)}`;
    parcelas.set(clave, [...(parcelas.get(clave) ?? []), matriz]);
  }
  const grupo = new THREE.Group();
  grupo.name = 'hierba';
  let cual = 0;
  for (const matrices of parcelas.values()) {
    const malla = new THREE.InstancedMesh(formas[cual++ % 3], material, matrices.length);
    matrices.forEach((m, i) => malla.setMatrixAt(i, m));
    malla.computeBoundingSphere();
    malla.receiveShadow = true;
    grupo.add(malla);
  }
  return grupo;
}
