import * as THREE from 'three/webgpu';
import { attribute, float, materialColor, max, mix, mx_noise_float, positionLocal, positionWorld, smoothstep, step, time, transformNormalToView, vec3 } from 'three/tsl';
import { CAMINO, hierba, PATIO, terreno } from './terreno.ts';

// La tierra: el color del patio y del campo, y las matas de hierba seca.

/** Lo que mide el dibujo de la tierra y el tono con que acaba el patio al sur: igual que en blender/palacio.py. */
const DIBUJO = 2.6;
const TONO = 0.9;
const LEJOS = 320;
const SOLAPE = 0.3;

/** La misma cuenta que `hierba`, en src/terreno.ts, para la tarjeta gráfica. */
function verdor() {
  const { x, z } = positionWorld;
  const lado = x.abs();
  const lados = smoothstep(PATIO.x - 9, PATIO.x, lado).mul(smoothstep(-14, -4, z));
  const sur = smoothstep(PATIO.z1 - 9, PATIO.z1, z);
  const norte = smoothstep(PATIO.z0, PATIO.z0 + 6, z).oneMinus();
  return max(max(lados, sur), max(norte, step(PATIO.x, lado))).mul(smoothstep(2, 4.5, lado));
}

/** Tierra que se cubre de hierba seca a manchas. */
export function vestirTierra(original: THREE.MeshStandardMaterial) {
  const material = new THREE.MeshStandardNodeMaterial();
  THREE.MeshStandardMaterial.prototype.copy.call(material, original);
  material.name = original.name;
  const p = positionWorld.xz;
  const verde = verdor();
  const manchas = mx_noise_float(p.mul(0.23)).add(mx_noise_float(p.mul(0.9)).mul(0.5));
  const cubre = smoothstep(-0.25, 0.45, manchas.add(verde.sub(0.5))).mul(verde);
  const briznas = mx_noise_float(p.mul(11)).mul(0.28).add(mx_noise_float(p.mul(0.05)).mul(0.22)).add(1);
  const tono = mx_noise_float(p.mul(0.12)).mul(0.12).add(1);
  material.colorNode = materialColor.mul(tono).mul(mix(vec3(1), vec3(1.42, 1.38, 0.86).mul(briznas), cubre));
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

/** Todo lo que hay fuera del recinto, hasta fundirse con las colinas del cielo. */
export function crearCampo(patio: THREE.Mesh) {
  const mitad = [...cortes(0, 1.6, 0.08), ...cortes(1.6, 6, 0.45).slice(1), ...cortes(6, PATIO.x, 2).slice(1), ...cortes(PATIO.x, LEJOS, 2, 1.12).slice(1)];
  const xs = [...mitad.slice(1).map((x) => -x).reverse(), ...mitad];
  const zs = [
    ...cortes(PATIO.z0, -LEJOS, 2, 1.12).reverse(),
    // Se mete un poco por debajo del patio, para que en la junta no quede rendija.
    ...cortes(PATIO.z0, PATIO.z1 - SOLAPE, 4).slice(1),
    PATIO.z1,
    ...cortes(PATIO.z1, 32, 0.35).slice(1),
    ...cortes(32, LEJOS, 0.7, 1.08).slice(1),
  ];
  const posiciones = new Float32Array(xs.length * zs.length * 3);
  const uvs = new Float32Array(xs.length * zs.length * 2);
  const { x: rodada, ancho, hondo } = CAMINO.rodada;
  zs.forEach((z, j) =>
    xs.forEach((x, i) => {
      const k = j * xs.length + i;
      const huella = hondo * Math.exp(-(((Math.abs(x) - rodada) / ancho) ** 2));
      posiciones.set([x, terreno(x, z) - huella - (z < PATIO.z1 ? 0.04 : 0), z], k * 3);
      uvs.set([x / DIBUJO, 1 + z / DIBUJO], k * 2);
    }),
  );
  const caras: number[] = [];
  for (let j = 0; j < zs.length - 1; j++) {
    for (let i = 0; i < xs.length - 1; i++) {
      // El recinto ya tiene su suelo.
      if (xs[i] >= -PATIO.x && xs[i + 1] <= PATIO.x && zs[j] >= PATIO.z0 && zs[j + 1] < PATIO.z1) continue;
      const a = j * xs.length + i;
      const b = a + xs.length;
      caras.push(a, b, b + 1, a, b + 1, a + 1);
    }
  }
  const forma = new THREE.BufferGeometry();
  forma.setAttribute('position', new THREE.BufferAttribute(posiciones, 3));
  forma.setAttribute('uv', new THREE.BufferAttribute(uvs, 2));
  forma.setAttribute('uv1', new THREE.BufferAttribute(luzDelPatio(patio, xs.length * zs.length), 2));
  forma.setAttribute('color', new THREE.BufferAttribute(new Float32Array(xs.length * zs.length * 3).map((_, i) => TONO * [1, 0.985, 0.96][i % 3]), 3));
  forma.setIndex(caras);
  forma.computeVertexNormals();
  const suelo = new THREE.Mesh(forma, patio.material);
  suelo.name = 'campo';
  suelo.receiveShadow = true;
  return suelo;
}

/** El campo recibe la misma luz del cielo que el patio en su borde sur: así no se nota dónde se juntan. */
function luzDelPatio(patio: THREE.Mesh, cuantos: number) {
  const { position, uv1 } = patio.geometry.attributes;
  let mejor = 0;
  let distancia = Infinity;
  for (let i = 0; i < position.count; i++) {
    const d = Math.hypot(position.getX(i) + 30, position.getZ(i) - PATIO.z1 + 2);
    if (d < distancia) [mejor, distancia] = [i, d];
  }
  const sitio = [uv1.getX(mejor), uv1.getY(mejor)];
  return new Float32Array(cuantos * 2).map((_, i) => sitio[i % 2]);
}

// --- Las matas ---------------------------------------------------------------------------

const MATAS = 15000;
/** Lado de cada parcela: las que no se ven no se dibujan. */
const PARCELA = 45;

/** Azar que sale siempre igual. */
function dado(semilla: number) {
  return () => {
    semilla = (semilla + 0x6d2b79f5) | 0;
    let t = Math.imul(semilla ^ (semilla >>> 15), 1 | semilla);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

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
    // Más cuanto más cerca del camino, que es de donde se mira.
    const x = (azar() < 0.5 ? -1 : 1) * 2 + (azar() * 2 - 1) * (azar() < 0.55 ? 34 : 98);
    const z = azar() < 0.88 ? PATIO.z1 - 9 + azar() ** 1.3 * 55 : PATIO.z0 + azar() * 90;
    const corro = Math.sin(x * 0.9 + Math.sin(z * 0.7) * 2) * Math.sin(z * 0.8 + Math.sin(x * 0.5) * 2);
    if (azar() > hierba(x, z) ** 1.5 * (0.35 + 0.9 * corro)) continue;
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
