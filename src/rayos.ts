import * as THREE from 'three/webgpu';
import {
  float,
  getViewPosition,
  instancedBufferAttribute,
  max,
  min,
  mrt,
  positionView,
  screenUV,
  smoothstep,
  time,
  uniform,
  uv,
  vec3,
  vec4,
} from 'three/tsl';
import { con } from './acabado';
import { alta } from './calidad';
import { LUZ, U } from './hora';
import { porElOeste, porLaCelosia } from './luz';
import { CUARTO, DESPACHO, enMitadEste, enPisoAlto, hastaCuarto, hastaDespacho, puertas, type Puerta } from './plano';

/** Luz que devuelve cada metro de aire iluminado. */
const AIRE = 0.019;
/** Metros que recorre un rayo dentro del salón antes de apagarse. */
const ALCANCE = 9;
const MOTAS_POR_METRO = 14;

/** Los cuatro salones: oeste y este, abajo y arriba. */
const salonEn = (x: number, y: number) => (enMitadEste(x) ? 1 : 0) + (enPisoAlto(y) ? 2 : 0);

type Fila = THREE.Vector4;

/** El cuarto de Yun va detrás de los cuatro salones. */
const DE_YUN = 4;
const porAqui = new THREE.Vector3();
/** Por dónde entra la luz en su cuarto. En normal, un solo haz para todo: cada uno cuesta en cada punto de la pantalla. */
const VENTANAS: Puerta[] = (alta ? CUARTO.vanos.map((v) => ({ ...v })) : [{ centro: 0, medio: 3.1, y0: 0.4, y1: 2.5 }]).map(({ centro, medio, y0, y1 }) => ({
  eje: 'x',
  centro: CUARTO.puerta.x + centro,
  ancho: 2 * medio,
  cara: CUARTO.puerta.z,
  y: CUARTO.y0 + y0,
  alto: y1 - y0,
  alero: { hasta: CUARTO.puerta.z, y: 99 },
}));

/** Y el del despacho de Shen, detrás: su celosía mira al oeste. */
const DE_SHEN = 5;
const DEL_DESPACHO: Puerta[] = DESPACHO.vanos
  .filter((v) => v.pared === 'oeste')
  .map(({ centro, medio, y0, y1 }) => ({ eje: 'z', centro: DESPACHO.z1 - centro, ancho: 2 * medio, cara: DESPACHO.x0, y: DESPACHO.y0 + y0, alto: y1 - y0, alero: { hasta: DESPACHO.x0, y: 99 } }));

/** Ninguna parte. */
const APAGADO = [new THREE.Vector4(0, 0, 0, -1), new THREE.Vector4(0, 0, 0, -1), new THREE.Vector4(0, 0, 0, -1)];

/**
 * El sol que cruza una puerta llena un prisma inclinado. Tres filas llevan cualquier punto
 * a sus medidas: a lo ancho y a lo alto de la puerta (de 0 a 1) y metros recorridos dentro.
 * Todas miran al sur, y por el sur van siempre el sol y la luna.
 */
function prisma(p: Puerta): Fila[] {
  const s = VENTANAS.includes(p) ? porLaCelosia(porAqui) : DEL_DESPACHO.includes(p) ? porElOeste(porAqui) : LUZ;
  const fondo = p.eje === 'x' ? s.z : s.x;
  // El alero tapa el sol de arriba.
  const lejos = Math.abs(p.alero.hasta - p.cara) / Math.abs(fondo);
  const alto = Math.min(p.alto, p.alero.y - lejos * s.y - p.y);
  if (alto < 0.05) return APAGADO;
  const metros = new THREE.Vector4(p.eje === 'x' ? 0 : -1 / s.x, 0, p.eje === 'x' ? -1 / s.z : 0, p.cara / fondo);
  const ancho = metros.clone().multiplyScalar(p.eje === 'x' ? s.x : s.z);
  ancho.add(new THREE.Vector4(p.eje === 'x' ? 1 : 0, 0, p.eje === 'x' ? 0 : 1, p.ancho / 2 - p.centro));
  const arriba = metros.clone().multiplyScalar(s.y).add(new THREE.Vector4(0, 1, 0, -p.y));
  return [ancho.divideScalar(p.ancho), arriba.divideScalar(alto), metros];
}

/** Rayos de sol por las puertas y el polvo que flota en ellos. */
export class Rayos {
  private readonly salones = [0, 1, 2, 3, DE_YUN, DE_SHEN].map((cual) => {
    const suyas = cual === DE_YUN ? VENTANAS : cual === DE_SHEN ? DEL_DESPACHO : puertas.filter((p) => salonEn(p.eje === 'x' ? p.centro : p.cara, p.y) === cual);
    // En el despacho, sin motas: flotan según el sol de verdad, y ahí la luz entra por otro lado.
    return { suyas, motas: cual === DE_SHEN ? undefined : this.crearMotas(suyas) };
  });
  /** Las del que más tiene; los demás dejan las que les sobran apagadas. */
  private readonly filas = Array.from({ length: 3 * Math.max(...this.salones.map((s) => s.suyas.length)) }, () => uniform(APAGADO[0].clone()));

  constructor(escena: THREE.Scene) {
    if (con('rayos')) escena.add(...this.salones.flatMap((s) => s.motas ?? []));
  }

  /** Luz que suma el aire entre la cámara y lo que se ve en cada punto de la pantalla. */
  luz(profundidad: THREE.TextureNode, camara: THREE.PerspectiveCamera) {
    const inversa = uniform(camara.projectionMatrixInverse);
    const mundo = uniform(camara.matrixWorld);
    const ojo = mundo.mul(vec4(0, 0, 0, 1)).xyz.toVar();
    const vista = getViewPosition(screenUV, profundidad.r, inversa);
    const hacia = mundo.mul(vec4(vista, 0)).xyz.toVar();
    const largo = hacia.length().toVar();
    // Lo que está cerca de la cámara se ve limpio: el polvo se nota con la distancia.
    const limpio = float(2.2);
    const rumbo = hacia.div(largo).toVar();
    let total: THREE.Node<'float'> = float(0);
    for (let i = 0; i < this.filas.length; i += 3) {
      const [ancho, alto, metros] = this.filas.slice(i, i + 3);
      let entra: THREE.Node<'float'> = limpio;
      let sale: THREE.Node<'float'> = largo;
      for (const [fila, tope] of [
        [ancho, 1],
        [alto, 1],
        [metros, ALCANCE],
      ] as const) {
        const desde = fila.xyz.dot(ojo).add(fila.w);
        const avance = fila.xyz.dot(rumbo);
        const paso = avance.abs().max(1e-5).mul(avance.lessThan(0).select(float(-1), float(1)));
        const a = desde.negate().div(paso);
        const b = float(tope).sub(desde).div(paso);
        entra = max(entra, min(a, b));
        sale = min(sale, max(a, b));
      }
      const dentro = sale.sub(entra).max(0);
      const medio = ojo.add(rumbo.mul(entra.add(sale).mul(0.5)));
      const en = (f: (typeof this.filas)[number]) => f.xyz.dot(medio).add(f.w);
      const borde = (x: THREE.Node<'float'>) => smoothstep(0, 0.16, min(x, x.oneMinus()));
      const apaga = smoothstep(ALCANCE, 0, en(metros));
      // Vetas dentro del rayo: el aire no es igual de denso en todas partes.
      const vetas = en(ancho).mul(23).add(time.mul(0.05)).sin().mul(en(ancho).mul(9).sub(en(alto).mul(5)).sin()).mul(0.22).add(0.85);
      total = total.add(dentro.mul(borde(en(ancho)).mul(0.6).add(0.4)).mul(borde(en(alto)).mul(0.6).add(0.4)).mul(apaga).mul(vetas));
    }
    // De cara al sol el polvo brilla mucho más que con el sol a la espalda.
    const contra = rumbo.dot(U.luz).mul(0.5).add(0.5);
    const fase = contra.pow(4).mul(1.6).add(0.45);
    return U.rayos.mul(total.mul(fase).mul(AIRE));
  }

  private crearMotas(suyas: Puerta[]) {
    const sitios: number[] = [];
    const azares: number[] = [];
    /** De su puerta: el suelo, el alero y lo que sale; y a cuántos metros de ella va la mota. */
    const marcos: number[] = [];
    for (const p of suyas) {
      const cuantas = Math.round(MOTAS_POR_METRO * p.ancho * p.alto * 4);
      for (let i = 0; i < cuantas; i++) {
        sitios.push(p.centro + (Math.random() - 0.5) * p.ancho, p.y + Math.random() * p.alto, p.cara);
        marcos.push(p.y, p.alero.y, Math.abs(p.alero.hasta - p.cara), Math.random() ** 1.3 * 6);
        azares.push(Math.random(), Math.random(), Math.random());
      }
    }
    const material = new THREE.SpriteNodeMaterial({ transparent: true, depthWrite: false, blending: THREE.AdditiveBlending });
    const sitio = instancedBufferAttribute(new THREE.InstancedBufferAttribute(new Float32Array(sitios), 3)) as unknown as THREE.Node<'vec3'>;
    const azar = instancedBufferAttribute(new THREE.InstancedBufferAttribute(new Float32Array(azares), 3)) as unknown as THREE.Node<'vec3'>;
    const marco = instancedBufferAttribute(new THREE.InstancedBufferAttribute(new Float32Array(marcos), 4)) as unknown as THREE.Node<'vec4'>;
    const cae = sitio.sub(U.luz.mul(marco.w));
    // Las que quedan a la sombra del alero o ya han tocado el suelo no se ven.
    const alSol = sitio.y.lessThan(marco.y.sub(marco.z.div(U.luz.z).mul(U.luz.y))).and(cae.y.greaterThan(marco.x.add(0.05)));
    // Flotan despacio, cada una a su aire.
    const lento = time.mul(azar.mul(0.12).add(0.06)).add(azar.mul(40));
    material.positionNode = cae.add(vec3(lento.x.sin(), lento.y.sin().mul(0.6), lento.z.cos()).mul(0.22));
    material.scaleNode = azar.x.pow(3).mul(0.008).add(0.006).mul(alSol.select(float(1), float(0)));
    const redonda = smoothstep(0.5, 0.1, uv().sub(0.5).length());
    // Al girar enseñan más o menos cara: titilan.
    const destello = time.mul(azar.z.mul(1.5).add(0.4)).add(azar.y.mul(60)).sin().mul(0.4).add(0.6);
    // Pegadas a la cámara serían bolas: ahí se apagan.
    const lejana = smoothstep(2, 4.5, positionView.z.negate());
    material.colorNode = vec4(U.rayos.min(1).mul(destello.mul(1.7)), redonda.mul(lejana));
    // No tienen relieve: no deben tocar el de lo que hay detrás.
    material.mrtNode = mrt(alta ? { normal: vec4(0), base: vec4(0) } : { normal: vec4(0) });
    const motas = new THREE.Sprite(material);
    motas.count = sitios.length / 3;
    motas.frustumCulled = false;
    return motas;
  }

  actualizar(camara: THREE.Vector3) {
    const salon = this.salones[hastaCuarto(camara) < 3 ? DE_YUN : hastaDespacho(camara) < 3 ? DE_SHEN : salonEn(camara.x, camara.y)];
    const suyas = salon.suyas.flatMap(prisma);
    this.filas.forEach((f, i) => f.value.copy(suyas[i] ?? APAGADO[0]));
    for (const s of this.salones) if (s.motas) s.motas.visible = s === salon;
  }
}
