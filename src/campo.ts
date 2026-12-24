import * as THREE from 'three/webgpu';
import { attribute, cameraPosition, float, materialColor, max, mix, mrt, mx_noise_float, normalView, positionLocal, positionWorld, smoothstep, step, texture, time, transformNormalToView, uv, vec2, vec3, vec4 } from 'three/tsl';
import { HOJAS_NORMAL } from './acabado';
import { dado } from './azar';
import { SOL_DIRECCION } from './escena';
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

const MATAS = 27000;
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
    // Más cuanto más cerca del camino, que es de donde se mira.
    const x = (azar() * 2 - 1) * (azar() < 0.35 ? 34 : 100);
    const z = azar() < 0.93 ? PATIO.z1 - 8 + azar() * 14.5 : PATIO.z0 + azar() * 90;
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

// --- El mijo -----------------------------------------------------------------------------

/** Cada lámina es una franja de cañas, en metros. */
const MIES = { ancho: 2.3, alto: 1.3 };
const PASTO = { ancho: 0.8, alto: 0.72 };
const PASTOS = 9000;
/** De cerca y desde arriba se vería que son láminas: solo en la orilla de allá. En la de aquí hay matas. */
const ORILLA = 30;
/** El campo empieza pasado el foso y sus sauces. */
const LINDE = { sur: 36, lados: PATIO.x + 8 };

/** ¿En qué parcela cae? Entre una y otra queda un paso. */
function parcela(x: number, z: number) {
  const [a, b] = [Math.abs(x) - 4, z - LINDE.sur];
  const paso = (d: number, lado: number) => ((d % lado) + lado) % lado < 1.6;
  if (a < 0 || (a > 2 && paso(a, 47)) || (b > 2 && paso(b, 39))) return null;
  const n = Math.sin(Math.floor(a / 47) * 12.9 + Math.sign(x) * 5.3 + Math.floor(b / 39) * 78.2) * 43758.5;
  return n - Math.floor(n);
}

/** Campos de mijo maduro y hierba alta en la orilla, en láminas que se tapan unas a otras: denso a la vista y barato. */
export function crearMies(dibujo: THREE.Texture, cielo: THREE.Texture, fuerza: number) {
  const azar = dado(23);
  dibujo.colorSpace = THREE.SRGBColorSpace;
  dibujo.wrapS = THREE.RepeatWrapping;
  dibujo.anisotropy = 4;
  const material = new THREE.MeshStandardNodeMaterial({ side: THREE.DoubleSide, roughness: 1, envMap: cielo, envMapIntensity: fuerza, alphaTest: 0.4 });
  material.alphaToCoverage = true;
  const alto = uv().y;
  const corre = attribute('corre', 'float') as unknown as THREE.Node<'float'>;
  const pasto = attribute('pasto', 'float') as unknown as THREE.Node<'float'>;
  // El mijo es la mitad de arriba del dibujo y la hierba, la de abajo; sin llegar al borde, para que no se mezclen.
  const lee = texture(dibujo, vec2(uv().x.mul(pasto.mul(-0.5).add(1)).add(corre), alto.mul(0.49).add(0.004).add(pasto.oneMinus().mul(0.5))));
  // Las rachas cruzan el campo en olas.
  const q = positionWorld;
  const ola = mx_noise_float(vec3(q.x.mul(0.07).add(time.mul(0.4)), q.z.mul(0.07).sub(time.mul(0.15)), time.mul(0.08)));
  const mece = alto.mul(alto).mul(pasto.mul(-0.55).add(1)).mul(ola.add(0.2).mul(0.42).add(time.mul(2.3).add(q.x.mul(1.7)).add(q.z.mul(2.1)).sin().mul(0.03)));
  material.positionNode = positionLocal.add(vec3(mece, mece.abs().mul(-0.25), mece.mul(-0.4)));
  material.normalNode = transformNormalToView(vec3(0, 1, 0));
  const nivel = uv().mul(1024).dFdx().length().max(uv().mul(1024).dFdy().length()).log2().clamp(0, 6);
  const maduro = attribute('maduro', 'float') as unknown as THREE.Node<'float'>;
  const tono = mix(vec3(0.8, 1.04, 0.72), vec3(0.98, 1.06, 0.7), maduro).mul(mx_noise_float(q.xz.mul(0.16)).mul(0.2).add(1)).mul(ola.mul(alto).mul(0.3).add(1));
  material.colorNode = vec4(lee.rgb.mul(tono), lee.a.mul(nivel.mul(0.25).add(1)).clamp());
  // A contraluz las espigas se encienden.
  const haciaSol = q.sub(cameraPosition).normalize().dot(vec3(...SOL_DIRECCION.toArray())).clamp().pow(2);
  material.emissiveNode = lee.rgb.mul(tono).mul(vec3(0.85, 0.72, 0.26)).mul(alto).mul(haciaSol.mul(0.5).add(0.08));
  material.mrtNode = mrt({ normal: normalView.mul(HOJAS_NORMAL) });

  type Lamina = { matriz: THREE.Matrix4; maduro: number };
  const parcelas = new Map<string, Lamina[]>();
  const arriba = new THREE.Vector3(0, 1, 0);
  const poner = (que: 'mijo' | 'pasto', x: number, z: number, giro: number, ancho: number, alta: number, maduro: number) => {
    const matriz = new THREE.Matrix4().compose(
      new THREE.Vector3(x, terreno(x, z), z),
      new THREE.Quaternion().setFromAxisAngle(arriba, giro + (azar() < 0.5 ? Math.PI : 0)),
      new THREE.Vector3(ancho, alta, 1),
    );
    const clave = `${que},${Math.floor(x / 60)},${Math.floor(z / 60)}`;
    if (!parcelas.has(clave)) parcelas.set(clave, []);
    parcelas.get(clave)!.push({ matriz, maduro: THREE.MathUtils.clamp(maduro, 0, 1) });
  };
  const sembrar = (x: number, z: number, ancho: number) => {
    const cual = parcela(x, z);
    if (cual === null) return;
    poner('mijo', x, z, (azar() - 0.5) * 1.3, ancho, 0.86 + cual * 0.2 + (azar() - 0.5) * 0.16, cual + (azar() - 0.5) * 0.3);
  };
  // Al sur, hileras cada vez más separadas: de lejos unas tapan los huecos de otras.
  for (let z = LINDE.sur, paso = 0.55; z < 190; z += paso, paso = Math.min(3, paso * 1.022)) {
    const ancho = 1 + (z - LINDE.sur) * 0.008;
    for (let x = -LINDE.lados - 60; x < LINDE.lados + 60; x += MIES.ancho * ancho * 0.85) sembrar(x + azar(), z + (azar() - 0.5) * paso, ancho);
  }
  // A los lados solo se ve desde la terraza, por encima del muro.
  for (const lado of [-1, 1]) {
    for (let z = PATIO.z0; z < LINDE.sur; z += 1.5) {
      for (let x = LINDE.lados; x < 170; x += MIES.ancho) sembrar(lado * (x + azar()), z + azar(), 1.25);
    }
  }
  // Hierba alta entre el foso y el mijo.
  for (let puestas = 0; puestas < PASTOS; ) {
    const x = (azar() * 2 - 1) * (PATIO.x + 30);
    const z = ORILLA + azar() * (LINDE.sur + 0.8 - ORILLA);
    const espesa = hierba(x, z) ** 2 * (Math.sin(x * 0.5 + Math.sin(z * 0.6) * 2) * 0.3 + 0.7);
    if (azar() > espesa || Math.abs(x) < 3.2) continue;
    puestas++;
    poner('pasto', x, z, azar() * Math.PI, 0.8 + azar() * 0.5, (0.45 + azar() * 0.75) * (0.4 + 0.6 * espesa), azar());
  }
  const lamina = ({ ancho, alto }: typeof MIES) => new THREE.PlaneGeometry(ancho, alto, 1, 3).translate(0, alto / 2 - 0.04, 0);
  const formas = { mijo: lamina(MIES), pasto: lamina(PASTO) };
  const grupo = new THREE.Group();
  grupo.name = 'mies';
  for (const [clave, laminas] of parcelas) {
    const que = clave.split(',')[0] as keyof typeof formas;
    const suya = formas[que].clone();
    suya.setAttribute('pasto', new THREE.InstancedBufferAttribute(new Float32Array(laminas.length).fill(que === 'pasto' ? 1 : 0), 1));
    suya.setAttribute('maduro', new THREE.InstancedBufferAttribute(new Float32Array(laminas.map((l) => l.maduro)), 1));
    suya.setAttribute('corre', new THREE.InstancedBufferAttribute(new Float32Array(laminas.map(() => azar())), 1));
    const malla = new THREE.InstancedMesh(suya, material, laminas.length);
    malla.receiveShadow = que === 'pasto';
    laminas.forEach((l, i) => malla.setMatrixAt(i, l.matriz));
    malla.computeBoundingSphere();
    grupo.add(malla);
  }
  return grupo;
}
