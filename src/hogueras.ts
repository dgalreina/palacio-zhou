import * as THREE from 'three/webgpu';
import { attribute, dot, float, instancedBufferAttribute, mix, mrt, mx_noise_float, positionLocal, smoothstep, time, uniform, uv, vec2, vec3, vec4 } from 'three/tsl';
import { alta } from './calidad';
import { U } from './hora';
import { dado } from './azar';
import { HOGUERAS } from './plano';
import { terreno } from './terreno.ts';

// Las 庭燎, las antorchas del patio: haces de cañas y leña atados y clavados en tierra, que ardían de noche en los palacios
// (Libro de las Odas, «Tingliao»; Ritos de Zhou). Hallado, en los textos; inventado, cuántas son y dónde están.

const SITIOS = HOGUERAS;
const ALTO = 1.75;
/** De dónde sale la luz de cada una. */
export const hogueras = SITIOS.map(([x, z]) => new THREE.Vector3(x, terreno(x, z) + ALTO + 0.35, z));
/** Las que no alumbran de verdad (solo hay dos luces) pintan su claridad en el suelo. */
const pintada = uniform(new THREE.Vector4(1, 1, 1, 1));
export const pintar = (cuanto: number[]) => pintada.value.fromArray(cuanto);

const FUEGO = vec3(1, 0.42, 0.1);

function haces(cielo: THREE.Texture) {
  const azar = dado(5);
  const puntos: number[] = [];
  const colores: number[] = [];
  const poner = (p: number[], c: number[]) => (puntos.push(...p), colores.push(...c));
  for (const [x, z] of SITIOS) {
    const y = terreno(x, z) - 0.15;
    const cana = (a: number, r: number, gordo: number, largo: number) => {
      // Más juntas por las ataduras que por la punta.
      const en = (t: number, giro: number) => {
        const abre = r * (0.8 + 0.5 * Math.abs(t - 0.45) + 0.35 * t * t);
        return [x + Math.cos(a) * abre + Math.cos(giro) * gordo, y + t * largo, z + Math.sin(a) * abre + Math.sin(giro) * gordo];
      };
      const tono = 0.7 + azar() * 0.6;
      const color = (t: number) => { const q = tono * (1 - 0.93 * THREE.MathUtils.smoothstep(t, 0.74, 0.95)); return [0.3 * q, 0.2 * q, 0.1 * q]; };
      for (let k = 0; k < 5; k++) {
        const [g, h] = [(k / 5) * 6.2832, ((k + 1) / 5) * 6.2832];
        for (let j = 0; j < 4; j++) {
          const [t, s] = [j / 4, (j + 1) / 4];
          for (const [u, w] of [[t, g], [s, g], [s, h], [t, g], [s, h], [t, h]]) poner(en(u, w), color(u));
        }
      }
    };
    for (let i = 0; i < 26; i++) cana(azar() * 6.2832, 0.17 * Math.sqrt(azar()), 0.022 + azar() * 0.012, ALTO * (0.92 + azar() * 0.16));
    // Las ataduras de cuerda.
    for (const alto of [0.35, 0.8, 1.22]) {
      const aro = (k: number, d: number) => [x + Math.cos((k / 14) * 6.2832) * 0.2, y + 0.15 + alto + d, z + Math.sin((k / 14) * 6.2832) * 0.2];
      for (let k = 0; k < 14; k++) for (const [i, d] of [[k, 0], [k, 0.05], [k + 1, 0.05], [k, 0], [k + 1, 0.05], [k + 1, 0]]) poner(aro(i, d), [0.2, 0.14, 0.08]);
    }
  }
  const forma = new THREE.BufferGeometry();
  forma.setAttribute('position', new THREE.Float32BufferAttribute(puntos, 3));
  forma.setAttribute('color', new THREE.Float32BufferAttribute(colores, 3));
  forma.computeVertexNormals();
  const malla = new THREE.Mesh(forma, new THREE.MeshStandardNodeMaterial({ vertexColors: true, roughness: 1, side: THREE.DoubleSide, envMap: cielo, envMapIntensity: 0.8 }));
  malla.castShadow = malla.receiveShadow = true;
  return malla;
}

const sinRelieve = () => mrt(alta ? { normal: vec4(0), base: vec4(0) } : { normal: vec4(0) });

function llamas() {
  const material = new THREE.SpriteNodeMaterial({ transparent: true, depthWrite: false, blending: THREE.AdditiveBlending });
  const sitio = instancedBufferAttribute(new THREE.InstancedBufferAttribute(new Float32Array(SITIOS.flatMap(([x, z]) => [x, terreno(x, z) + ALTO + 0.42, z])), 3)) as unknown as THREE.Node<'vec3'>;
  material.positionNode = sitio;
  material.scaleNode = vec2(1.25, 1.45);
  const p = uv();
  const sube = time.mul(1.9);
  const semilla = sitio.x.add(sitio.z.mul(3));
  // Lenguas que suben, más sueltas cuanto más arriba.
  const lame = mx_noise_float(vec3(p.x.mul(4.2).add(semilla), p.y.mul(2.6).sub(sube), time.mul(0.6))).add(mx_noise_float(vec3(p.x.mul(9).add(semilla), p.y.mul(5.5).sub(sube.mul(1.8)), time)).mul(0.5));
  const x = p.x.sub(0.5).add(lame.mul(p.y).mul(0.3)).abs();
  const ancho = smoothstep(-0.05, 0.2, p.y).mul(smoothstep(0.96, 0.3, p.y)).mul(0.27).max(0.0001);
  const cuerpo = smoothstep(ancho, ancho.mul(0.25), x.add(lame.mul(p.y).mul(0.12))).mul(smoothstep(0, 0.1, p.y)).mul(smoothstep(0.96, 0.75, p.y));
  const halo = smoothstep(0.5, 0, vec2(p.x.sub(0.5), p.y.sub(0.36).mul(1.1)).length()).pow(2.5).mul(0.22);
  const calor = cuerpo.mul(smoothstep(0.95, 0.1, p.y));
  material.colorNode = vec4(mix(vec3(1, 0.2, 0.03), vec3(1, 0.66, 0.26), calor).mul(cuerpo.mul(3.6)).add(FUEGO.mul(halo)).mul(U.fuego), 1);
  material.mrtNode = sinRelieve();
  const malla = new THREE.Sprite(material);
  malla.count = SITIOS.length;
  malla.frustumCulled = false;
  return malla;
}

/** La claridad en la tierra. */
function charcos() {
  const RADIO = 7;
  const N = 10;
  const puntos: number[] = [];
  const uvs: number[] = [];
  const cual: number[] = [];
  SITIOS.forEach(([x, z], i) => {
    for (let a = 0; a < N; a++) {
      for (let b = 0; b < N; b++) {
        for (const [u, v] of [[a, b], [a, b + 1], [a + 1, b + 1], [a, b], [a + 1, b + 1], [a + 1, b]]) {
          const [s, t] = [(u / N) * 2 - 1, (v / N) * 2 - 1];
          puntos.push(x + s * RADIO, terreno(x + s * RADIO, z + t * RADIO) + 0.05, z + t * RADIO);
          uvs.push(s, t);
          cual.push(...[0, 1, 2, 3].map((k) => +(k === i)));
        }
      }
    }
  });
  const forma = new THREE.BufferGeometry();
  forma.setAttribute('position', new THREE.Float32BufferAttribute(puntos, 3));
  forma.setAttribute('uv', new THREE.Float32BufferAttribute(uvs, 2));
  forma.setAttribute('cual', new THREE.Float32BufferAttribute(cual, 4));
  const material = new THREE.MeshBasicNodeMaterial({ transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, fog: false });
  const lejos = uv().length();
  const cae = smoothstep(1, 0, lejos).pow(2.2);
  const grano = mx_noise_float(positionLocal.mul(3)).mul(0.25).add(1);
  material.colorNode = FUEGO.mul(cae).mul(grano).mul(0.3).mul(dot(attribute('cual', 'vec4') as unknown as THREE.Node<'vec4'>, pintada)).mul(float(1).add(time.mul(8).sin().mul(0.05))).mul(U.fuego);
  material.mrtNode = sinRelieve();
  return new THREE.Mesh(forma, material);
}

export function crearHogueras(cielo: THREE.Texture) {
  const grupo = new THREE.Group();
  grupo.name = 'hogueras';
  grupo.add(haces(cielo), charcos(), llamas());
  return grupo;
}
