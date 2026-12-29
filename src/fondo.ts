import * as THREE from 'three/webgpu';
import { attribute, cameraPosition, float, Fn, mix, mrt, mx_noise_float, output, positionLocal, positionWorld, smoothstep, time, transformNormalToView, uv, vec3, vec4 } from 'three/tsl';
import { dado } from './azar';
import { alta as realzado } from './calidad';
import { trocear } from './trocear';
import { U } from './hora';
import { RIO } from './terreno.ts';

// Lo que cierra el paisaje por el sur: el río Wei y, detrás, los montes Qinling.

/** El sol en el agua, a media fuerza: entero deslumbraría y taparía lo que hay delante. */
class LuzAgua extends THREE.PhysicalLightingModel {
  override direct(entrada: THREE.LightingModelDirectInput, builder: THREE.NodeBuilder) {
    super.direct({ ...entrada, lightColor: (entrada.lightColor as THREE.Node<'vec3'>).mul(0.13) }, builder);
  }
}

class MaterialAgua extends THREE.MeshStandardNodeMaterial {
  static override get type() {
    return 'MaterialAgua';
  }

  override setupLightingModel() {
    return new LuzAgua();
  }
}

/** El agua, ancha y mansa, que refleja el cielo y centellea hacia el sol. */
export function crearRio(cielo: THREE.Texture) {
  const material = new MaterialAgua({ fog: false, envMap: cielo, metalness: 0 });
  const p = positionWorld;
  const lejos = p.sub(cameraPosition).length();
  // El Wei baja cargado de loess: agua ocre, más clara donde es somera.
  material.colorNode = mix(vec3(0.16, 0.125, 0.07), vec3(0.075, 0.075, 0.05), smoothstep(0.1, 0.6, mx_noise_float(p.xz.mul(vec3(0.012, 0.05, 0).xy)).add(0.4)));
  const olas = Fn(() => {
    const corre = time.mul(0.35);
    const onda = (escala: number, ritmo: number) => {
      const q = vec3(p.x.mul(escala * 0.55).add(corre.mul(ritmo)), p.z.mul(escala), time.mul(0.25 * ritmo));
      return vec3(mx_noise_float(q), 0, mx_noise_float(q.add(vec3(17, 5, 9))));
    };
    // De lejos las olas chicas no se distinguen y solo harían chispas.
    const cerca = smoothstep(170, 20, lejos);
    const suma = onda(0.35, 1).mul(0.05).add(onda(1.6, 1.6).mul(0.075)).add(onda(5, 2.4).mul(cerca.mul(0.08)));
    return transformNormalToView(vec3(0, 1, 0).add(suma).normalize());
  });
  // Con la bruma del campo se perdería de vista: la suya es más clara, como el cielo que refleja.
  material.outputNode = vec4(mix(output.rgb, U.rio, smoothstep(140, 620, lejos).mul(0.6)), 1);
  material.normalNode = olas();
  material.roughnessNode = mix(float(0.09), float(0.2), smoothstep(20, 200, lejos));
  const agua = new THREE.Mesh(new THREE.PlaneGeometry(1500, RIO.medio * 2 + 50).rotateX(-Math.PI / 2), material);
  agua.position.set(0, RIO.agua, RIO.z);
  agua.name = 'rio';
  return agua;
}

type Terna3 = [number, number, number];
/** Donde van la luna y las estrellas: por detrás de todo. */
const CIELO = 850;
/** Radio al que se dibujan los montes; como van con la cámara, parecen estar a decenas de kilómetros. */
const LEJOS = 700;
const CADENAS = [
  // De la más lejana y alta a la más cercana: grados de alto, tamaño de los picos y cuánto las tapa la bruma.
  { alto: 12.5, picos: 9, bruma: 0.58 },
  { alto: 8.4, picos: 13, bruma: 0.4 },
  { alto: 4.8, picos: 20, bruma: 0.24 },
];
/** Abarcan el sur entero y se pierden hacia los lados. */
const ABARCA = 1.75;

/** Ruido de crestas: afilado arriba, como la roca. */
function crestas(semilla: number) {
  const azar = dado(semilla);
  const tabla = Array.from({ length: 512 }, () => azar());
  const valor = (x: number, y: number) => {
    const [i, j] = [Math.floor(x), Math.floor(y)];
    const suave = (t: number) => t * t * (3 - 2 * t);
    const [u, v] = [suave(x - i), suave(y - j)];
    const en = (a: number, b: number) => tabla[(((a * 73 + b * 151) % 512) + 512) % 512];
    return (en(i, j) * (1 - u) + en(i + 1, j) * u) * (1 - v) + (en(i, j + 1) * (1 - u) + en(i + 1, j + 1) * u) * v;
  };
  return (x: number, y: number) => {
    let suma = 0;
    let peso = 0.5;
    let antes = 1;
    for (let o = 0; o < 6; o++) {
      const filo = 1 - Math.abs(2 * valor(x * 2 ** o + o * 19.7, y * 2 ** o + o * 7.3) - 1);
      suma += filo * peso * antes;
      antes = 0.35 + 0.65 * filo;
      peso *= 0.56;
    }
    return suma;
  };
}

/** Los Qinling: tres cadenas de roca que la bruma aclara cuanto más lejos y más abajo. */
export function crearMontes() {
  const material = new THREE.MeshBasicNodeMaterial({ fog: false, side: THREE.DoubleSide });
  // El sol viene de detrás y de un lado: solo se encienden las laderas que lo miran.
  const mira = attribute('mira', 'vec3') as unknown as THREE.Node<'vec3'>;
  const luz = mira.dot(vec3(U.luz.x.mul(1.6), U.luz.y.mul(0.6), -0.15).normalize()).mul(1.1).add(0.12).clamp();
  const velo = attribute('velo', 'float') as unknown as THREE.Node<'float'>;
  const { sombra, luz: soleada, alta, baja } = U.montes;
  const roca = mix(sombra, soleada, luz);
  // La bruma: azul en lo alto y dorada abajo, donde se junta con la del campo.
  const falda = attribute('falda', 'float') as unknown as THREE.Node<'float'>;
  material.colorNode = mix(roca, mix(alta, baja, falda), velo);
  const COLUMNAS = 760;
  const FILAS = 26;
  const montes = new THREE.Group();
  montes.name = 'montes';
  CADENAS.forEach(({ alto, picos, bruma }, cual) => {
    const relieve = crestas(40 + cual);
    const radio = LEJOS - cual * 45;
    const puntos: THREE.Vector3[] = [];
    const velos: number[] = [];
    const faldas: number[] = [];
    for (let j = 0; j <= FILAS; j++) {
      for (let i = 0; i <= COLUMNAS; i++) {
        const a = ((i / COLUMNAS) * 2 - 1) * ABARCA;
        const t = j / FILAS;
        // La ladera sube de la falda (t = 0) a la cumbre (t = 1); el perfil lo pone el relieve.
        const borde = THREE.MathUtils.smoothstep(ABARCA - Math.abs(a), 0, 0.7);
        const cumbre = 0.30 + 0.72 * relieve((a * picos) / 2, 3.1);
        const ladera = t ** 1.15 * (0.72 + 0.28 * t) + (relieve((a * picos) / 2 + (1 - t) * 0.9 * Math.sin(a * picos * 0.8 + cual), 3.1 + (1 - t) * 3.4) - 0.6) * 0.6 * Math.sin(Math.PI * t);
        const grados = alto * borde * cumbre * Math.max(0, ladera);
        const r = radio + t * 38;
        puntos.push(new THREE.Vector3(Math.sin(a) * r, Math.tan((grados * Math.PI) / 180) * radio - (j ? 0 : 40), Math.cos(a) * r));
        faldas.push(Math.exp(-((Math.max(0, grados) / 2.6) ** 2)));
        velos.push(THREE.MathUtils.clamp(bruma + (1 - bruma) * Math.exp(-grados / 1.5) + (1 - borde) * 0.25, 0, 1));
      }
    }
    const caras: number[] = [];
    for (let j = 0; j < FILAS; j++) {
      for (let i = 0; i < COLUMNAS; i++) {
        const k = j * (COLUMNAS + 1) + i;
        caras.push(k, k + 1, k + COLUMNAS + 2, k, k + COLUMNAS + 2, k + COLUMNAS + 1);
      }
    }
    const forma = new THREE.BufferGeometry().setFromPoints(puntos);
    forma.setIndex(caras);
    forma.computeVertexNormals();
    const { normal } = forma.attributes;
    const miran = puntos.flatMap((_, i) => {
      const n = new THREE.Vector3().fromBufferAttribute(normal, i);
      return [...(n.y < 0 ? n.negate() : n)];
    });
    forma.setAttribute('mira', new THREE.Float32BufferAttribute(miran, 3));
    forma.setAttribute('velo', new THREE.Float32BufferAttribute(velos, 1));
    forma.setAttribute('falda', new THREE.Float32BufferAttribute(faldas, 1));
    montes.add(trocear(new THREE.Mesh(forma, material), (x, _, z) => Math.floor(Math.atan2(x, z) / 0.35)));
  });
  montes.add(...crearEstrellas());
  return montes;
}

const ESTRELLAS = 1500;
/** Un poco mayor que la de verdad, que en una pantalla parece un botón. En radianes, el radio. */
const LUNA = 0.0085;

/** Pone la luna en su sitio. De día no se dibujan ni ella ni las estrellas. */
export function moverAstros(montes: THREE.Object3D) {
  const luna = montes.getObjectByName('luna')!;
  luna.quaternion.setFromUnitVectors(new THREE.Vector3(0, 0, 1), U.luna.value);
  luna.visible = montes.getObjectByName('estrellas')!.visible = U.noche.value > 0.002;
}

/** Las estrellas y la luna. Van con la cámara, por detrás de los montes. */
function crearEstrellas() {
  const azar = dado(19);
  const puntos: number[] = [];
  const uvs: number[] = [];
  const colores: number[] = [];
  const hacia = new THREE.Vector3();
  const [lado, alto] = [new THREE.Vector3(), new THREE.Vector3()];
  /** Un cuadrado que mira al centro, que acaba en `puntos`. El azul del color negativo dice que es la luna. */
  const poner = (d: THREE.Vector3, radio: number, color: Terna3) => {
    lado.set(0, 1, 0).cross(d).normalize();
    alto.copy(d).cross(lado);
    for (const [a, b] of [[-1, -1], [1, -1], [1, 1], [-1, -1], [1, 1], [-1, 1]]) {
      const p = d.clone().addScaledVector(lado, a * radio).addScaledVector(alto, b * radio).multiplyScalar(CIELO);
      puntos.push(...p);
      uvs.push(a, b);
      colores.push(...color);
    }
  };
  for (let i = 0; i < ESTRELLAS; i++) {
    const y = 0.05 + azar() * 0.93;
    const a = azar() * Math.PI * 2;
    hacia.set(Math.cos(a) * Math.sqrt(1 - y * y), y, Math.sin(a) * Math.sqrt(1 - y * y));
    // Muchas apenas se ven y pocas brillan. La luna y la bruma del horizonte las apagan.
    const brillo = azar() ** 7;
    const queda = THREE.MathUtils.smoothstep(y, 0.03, 0.3);
    const luz = (0.1 + 1.3 * brillo) * queda;
    const calor = azar();
    poner(hacia, 0.0011 + 0.0011 * brillo, [luz * (0.75 + 0.3 * calor), luz * 0.88, luz * (1.1 - 0.3 * calor)]);
  }
  const cerrar = () => {
    const forma = new THREE.BufferGeometry();
    forma.setAttribute('position', new THREE.Float32BufferAttribute(puntos.splice(0), 3));
    forma.setAttribute('uv', new THREE.Float32BufferAttribute(uvs.splice(0), 2));
    forma.setAttribute('color', new THREE.Float32BufferAttribute(colores.splice(0), 3));
    return forma;
  };
  const estrellas = cerrar();
  poner(new THREE.Vector3(0, 0, 1), LUNA * 1.25, [1, 1, -1]);
  const material = new THREE.MeshBasicNodeMaterial({ fog: false, transparent: true, side: THREE.DoubleSide, depthWrite: false, blending: THREE.AdditiveBlending });
  material.forceSinglePass = true;
  const color = attribute('color', 'vec3') as unknown as THREE.Node<'vec3'>;
  const p = uv();
  const lejos = p.length();
  const mares = smoothstep(-0.1, 0.45, mx_noise_float(vec3(p.mul(1.9).add(3.3), 0)).add(mx_noise_float(vec3(p.mul(5), 4)).mul(0.35)));
  const disco = smoothstep(0.82, 0.78, lejos).mul(mares.mul(-0.45).add(1)).mul(1.5);
  const junto = smoothstep(0.75, 0.998, positionLocal.normalize().dot(U.luna)).oneMinus();
  material.colorNode = mix(color.mul(smoothstep(1, 0.1, lejos)).mul(junto), vec3(1, 0.95, 0.84).mul(disco), color.b.lessThan(0).select(float(1), float(0))).mul(U.noche);
  material.mrtNode = mrt(realzado ? { normal: vec4(0), base: vec4(0) } : { normal: vec4(0) });
  return [estrellas, cerrar()].map((forma, i) => {
    const malla = new THREE.Mesh(forma, material);
    malla.name = i ? 'luna' : 'estrellas';
    malla.frustumCulled = false;
    return malla;
  });
}
