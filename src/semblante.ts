import * as THREE from 'three/webgpu';
import { abs, attribute, exp, float, mix, positionGeometry, smoothstep as paso, texture, uniform, vec2, vec3 } from 'three/tsl';
import type { Semblante } from '../servidor/charla';
import { medidasCara } from './boca';

const { damp, smoothstep } = THREE.MathUtils;

/** Lo que se le mueve de la cara, de 0 a 1 (la media sonrisa y la ceja sola, a su derecha). */
const RASGOS = ['sonrie', 'media', 'apena', 'aprieta', 'cejas', 'ceja', 'frunce', 'arquea'] as const;
type Rasgo = (typeof RASGOS)[number];
interface Cara extends Partial<Record<Rasgo, number>> {
  /** De 0 a 1, lo que cierra los ojos; en negativo, lo que los abre de más. */
  entorna?: number;
  /** De 0 a 1, lo que se le abre la boca sin hablar. */
  boca?: number;
  /** De 0 a 1, lo que saca los labios, como en una «o». */
  redonda?: number;
  /** Grados que baja la cabeza, que la ladea y que la aparta. */
  baja?: number;
  ladea?: number;
  aparta?: number;
}
const CANALES = [...RASGOS, 'entorna', 'boca', 'redonda', 'baja', 'ladea', 'aparta'] as const;

/** Las que puede pedir la IA. Cuándo toca cada una se lo dice el servidor (`CARAS`, en servidor/charla.ts). */
export const CARAS_ANIMO: Record<Semblante, Cara> = {
  calma: {},
  // Contento, el entrecejo se abre: los retratos lo traen algo arrugado y sin eso parecían enfadados hasta riéndose.
  alegre: { sonrie: 0.85, cejas: 0.35, frunce: -0.55, entorna: 0.14, ladea: 2 },
  risa: { sonrie: 1.25, cejas: 0.45, frunce: -0.6, entorna: 0.42, boca: 0.42, baja: -4, ladea: 3 },
  sorpresa: { cejas: 1.7, frunce: -0.7, entorna: -0.1, boca: 0.62, redonda: 0.95, baja: -3 },
  pena: { arquea: 1.1, apena: 0.85, entorna: 0.24, baja: 6, ladea: 2 },
  preocupado: { arquea: 0.8, frunce: 0.4, apena: 0.35, aprieta: 0.3, baja: 2 },
  enfado: { frunce: 1.1, aprieta: 0.65, apena: 0.35, entorna: 0.16, baja: 3 },
  picaro: { media: 1.1, sonrie: 0.2, ceja: 1.1, frunce: -0.2, entorna: 0.16, ladea: -5, aparta: 4 },
  verguenza: { sonrie: 0.6, aprieta: 0.6, arquea: 0.7, frunce: -0.35, entorna: 0.46, baja: 10, aparta: -9, ladea: 3 },
};

/**
 * Las de Dan. Sus cejas ya nacen caídas hacia la nariz: con las de todos parecía enfadado hasta contento, así que para
 * alegrarse o apenarse abre antes el entrecejo. Y es contenido: sonríe con los ojos más que con la boca.
 */
const CARAS_DAN: Partial<Record<Semblante, Cara>> = {
  alegre: { sonrie: 0.95, cejas: 0.65, frunce: -0.65, entorna: 0.2, boca: 0.12, ladea: 3 },
  risa: { sonrie: 1.25, cejas: 0.75, frunce: -0.7, entorna: 0.34, boca: 0.42, baja: -4, ladea: 4 },
  sorpresa: { cejas: 1.55, frunce: -0.75, entorna: -0.06, boca: 0.45, redonda: 0.5, baja: -3 },
  pena: { arquea: 1.75, frunce: -0.3, apena: 1.25, entorna: 0.24, baja: 7, ladea: 4 },
  preocupado: { arquea: 1.45, frunce: 0.4, apena: 0.6, aprieta: 0.4, baja: 3 },
  picaro: { sonrie: 0.5, media: 0.35, cejas: 0.25, ceja: 0.4, frunce: -0.45, entorna: 0.24, ladea: -3, aparta: 3 },
  enfado: { frunce: 1.45, aprieta: 0.9, apena: 0.7, entorna: 0.14, baja: 4 },
};
/**
 * Las de Mi Ying: guapa, orgullosa y en guardia. Todo pequeño y con los párpados a medio caer; se le escapa sobre todo por la ceja y
 * una comisura. No abre la boca de par en par ni al reírse, y el enfado es frío: se estira en vez de agachar la cabeza.
 */
const CARAS_MIYING: Partial<Record<Semblante, Cara>> = {
  alegre: { sonrie: 0.7, cejas: 0.25, frunce: -0.35, entorna: 0.12, baja: -2, ladea: 2 },
  risa: { sonrie: 1.05, cejas: 0.35, frunce: -0.4, entorna: 0.3, boca: 0.24, baja: 3, ladea: 4, aparta: 5 },
  sorpresa: { cejas: 1.15, frunce: -0.45, entorna: -0.12, boca: 0.34, redonda: 0.45, baja: -3 },
  pena: { arquea: 1.2, frunce: -0.15, apena: 0.75, entorna: 0.24, baja: 6, aparta: -5, ladea: 2 },
  preocupado: { arquea: 0.95, frunce: 0.35, apena: 0.3, aprieta: 0.45, entorna: -0.04, baja: 1, aparta: -3 },
  enfado: { frunce: 0.3, cejas: -0.35, aprieta: 1.05, apena: 0.7, entorna: 0.3, baja: -4 },
  picaro: { media: 0.25, sonrie: 0.35, ceja: 0.55, frunce: -0.35, entorna: 0.12, baja: -2, ladea: -4, aparta: 5 },
  verguenza: { sonrie: 0.35, aprieta: 0.6, arquea: 0.55, frunce: -0.25, entorna: 0.4, baja: 8, aparta: -10, ladea: 2 },
};
export const PROPIAS: Record<string, Partial<Record<Semblante, Cara>>> = { principe: CARAS_DAN, miying: CARAS_MIYING };
/** Lo que se oscurecen los pliegues del gesto en una piel empolvada: con los de Dan parecían tiznados. */
const SURCO_EMPOLVADA = 0.35;

/** Cuántas veces a la mitad se reduce el dibujo de la piel para borrarle una arruga. */
const BORRA = 4.5;
/** Lo que se adelanta el bigote por cada metro que se mueve: si no, al sonreír asomaba la piel entre los pelos. */
const PEINA = 0.45;
/** Dónde está la comisura, desde el centro. */
const COMISURA = 0.0205;
const campana = (d: number, ancho: number) => Math.exp(-((d / ancho) ** 2));

/** Lo que arrastra cada rasgo a un punto de la cara, en metros: `x`, desde el centro; `b`, sobre la línea de los labios; `c`, sobre las cejas. `franca`: la sonrisa le estira la boca y le sube las mejillas y el párpado de abajo, y la ceja se mueve entera, sin engordar. */
function arrastre(x: number, b: number, c: number, franca = false): Record<Rasgo, readonly [number, number, number]> {
  const s = x < 0 ? -1 : 1;
  const a = Math.abs(x);
  const centro = smoothstep(a, 0, 0.012);
  // Tira de la comisura hacia arriba y afuera, y el pómulo se hincha encima.
  const comisura = campana(Math.hypot(a - 0.0215, b * 0.9), 0.0135);
  const pomulo = campana(Math.hypot(a - 0.037, (b - 0.0235) * 1.05), 0.0135);
  const labios = campana(a, 0.024) * campana(b, 0.011);
  const corto = [s * (0.0048 * comisura + 0.001 * pomulo), 0.0054 * comisura + 0.0026 * pomulo, -0.0026 * comisura + 0.0026 * pomulo - 0.0012 * labios] as const;
  const boca = campana(b, 0.0125) * campana(Math.max(0, a - COMISURA), 0.0135);
  const mejilla = campana(Math.hypot(a - 0.038, (b - 0.027) * 0.95), 0.0155);
  const ojera = campana(a - 0.032, 0.0135) * campana(c + 0.0335, 0.0055);
  const tira = Math.min(1, a / COMISURA);
  const larga = [
    s * (0.0056 * tira * boca + 0.0012 * mejilla),
    0.0066 * tira ** 1.6 * boca - 0.0008 * Math.sign(b) * smoothstep(Math.abs(b), 0.001, 0.006) * labios + 0.0034 * mejilla + 0.0012 * ojera,
    -0.0024 * tira ** 2 * boca - 0.0012 * labios + 0.0034 * mejilla + 0.0008 * ojera,
  ] as const;
  const sonrisa = franca ? larga : corto;
  if (franca) c = Math.sign(c) * Math.max(0, Math.abs(c) - 0.0045);
  const derecha = smoothstep(-x, -0.006, 0.012);
  // La punta de dentro de la ceja y la ceja entera, con la frente que va detrás.
  const dentro = campana(a - 0.0125, 0.0115) * campana(c, c > 0 ? 0.017 : 0.0095);
  const toda = campana(a - 0.029, 0.021) * campana(c, c > 0 ? 0.018 : franca ? 0.0075 : 0.0135); // Más abajo tiraría del párpado.
  const cola = campana(a - 0.043, 0.014) * campana(c, c > 0 ? 0.015 : 0.009);
  return {
    sonrie: sonrisa,
    media: [sonrisa[0] * derecha, sonrisa[1] * derecha, sonrisa[2] * derecha],
    apena: [s * 0.0008 * comisura, -0.0042 * comisura + 0.0007 * campana(a, 0.01) * campana(b + 0.004, 0.007), -0.0006 * comisura],
    // Los labios se meten hacia dentro y se juntan.
    aprieta: [s * 0.0014 * comisura, -0.0011 * Math.sign(b) * labios * smoothstep(Math.abs(b), 0, 0.006), -0.0022 * labios],
    cejas: [0, 0.0036 * toda, 0],
    ceja: [0, 0.0052 * toda * derecha, 0],
    frunce: [-s * 0.0026 * dentro * centro, -0.0036 * dentro - 0.0012 * toda, 0.0012 * dentro],
    arquea: [-s * 0.0012 * dentro * centro, 0.0046 * dentro - 0.0014 * cola, 0.0004 * dentro],
  };
}

/** La cara de alguien, que cambia con lo que siente. Se calcula sobre su malla, como la boca (src/boca.ts), y se suma a ella. */
export class Rostro {
  /** La que toca ahora. */
  semblante: Semblante = 'calma';
  /** Lo que se mueve: la piel y, si la lleva, la barba. Los gestos van detrás de los que ya tuviera cada una, y la barba no parpadea. */
  private readonly formas: { lista: number[]; desde: number }[];
  /** De 0 a 1, lo que se le alisa el entrecejo. */
  private readonly liso = uniform(0);
  /** De 0 a 1, lo que se le marcan el pliegue de la nariz a la boca y las dos rayas del entrecejo. */
  private readonly surcos = uniform(new THREE.Vector2());
  /** Lo que se le oscurecen: 1 es lo normal. */
  private readonly marca: number;
  private readonly pose = Object.fromEntries(CANALES.map((c) => [c, 0])) as Record<(typeof CANALES)[number], number>;

  constructor(
    modelo: THREE.Object3D,
    /** Lo que se le nota: 1 es lo normal. */
    private readonly viveza = 1,
    /** Las caras que pone a su manera. */
    private readonly suyas?: Partial<Record<Semblante, Cara>>,
  ) {
    const { cuerpo, barba, cara, ceja } = medidasCara(modelo)!;
    this.marca = /^miying/.test((cuerpo.material as THREE.Material).name) ? SURCO_EMPOLVADA : 1;
    const entrecejo = new Float32Array(cuerpo.geometry.attributes.position!.count);
    const mallas = barba ? [cuerpo, barba] : [cuerpo];
    const desde = mallas.map((malla) => malla.geometry.morphAttributes.position!.length);
    for (const malla of mallas) {
      const p = malla.geometry.attributes.position!;
      const formas = RASGOS.map(() => new Float32Array(p.count * 3));
      for (let i = 0; i < p.count; i++) {
        const [x, y, z] = [p.getX(i) * cara.estrecha, p.getY(i) + cara.sube, p.getZ(i) + cara.adelanta];
        if (y < 1.57 || y > 1.74 || z < 0.075) continue;
        // Hacia las sienes se apaga: que no tire de las orejas.
        const k = smoothstep(z, 0.075, 0.11);
        const suyo = arrastre(x, y - 1.6095, y - ceja, !!suyas);
        if (malla === cuerpo) entrecejo[i] = k * smoothstep(0.0115 - Math.abs(x), 0, 0.005) * campana(y - ceja - 0.004, 0.0135);
        RASGOS.forEach((r, f) => formas[f]!.set([(suyo[r][0] * k) / cara.estrecha, suyo[r][1] * k, (suyo[r][2] + (malla === cuerpo ? 0 : PEINA * Math.hypot(...suyo[r]))) * k], i * 3));
      }
      for (const f of formas) malla.geometry.morphAttributes.position!.push(new THREE.Float32BufferAttribute(f, 3));
    }
    alumbrar(cuerpo.geometry);
    // Las arrugas del entrecejo vienen pintadas en el retrato: al alegrarse se borran, cogiendo ahí el color desenfocado.
    cuerpo.geometry.setAttribute('entrecejo', new THREE.Float32BufferAttribute(entrecejo, 1));
    const material = cuerpo.material as THREE.MeshStandardNodeMaterial;
    const cuanto = this.liso.mul(attribute<'float'>('entrecejo', 'float'));
    const [nitido, suave] = [texture(material.map!), texture(material.map!).bias(float(BORRA))];
    material.colorNode = (material.colorNode as THREE.Node<'vec4'>).add(suave.sub(nitido).mul(cuanto));
    if (suyas) material.colorNode = (material.colorNode as THREE.Node<'vec4'>).mul(surcar(cara, ceja, this.surcos));
    for (const malla of mallas) malla.updateMorphTargets();
    this.formas = mallas.map((malla, i) => ({ lista: malla.morphTargetInfluences!, desde: desde[i]! }));
  }

  /** De 0 a 1, lo que cierra los ojos, lo que abre la boca y lo que saca los labios. */
  get entorna() {
    return this.pose.entorna;
  }
  get boca() {
    return this.pose.boca;
  }
  get redonda() {
    return this.pose.redonda;
  }
  get cabeza() {
    return this.pose;
  }

  /** `habla`: lo que se le abre la boca al hablar. Entonces no la aprieta. `hablando`: la boca la lleva la voz, y la cara la deja casi libre. */
  actualizar(dt: number, habla: number, hablando: boolean) {
    const cara = this.suyas?.[this.semblante] ?? CARAS_ANIMO[this.semblante];
    for (const c of CANALES) this.pose[c] = damp(this.pose[c], (cara[c] ?? 0) * this.viveza * (hablando && /boca|redonda/.test(c) ? 0.2 : 1), /baja|ladea|aparta/.test(c) ? 3.2 : 6.5, dt);
    this.liso.value = THREE.MathUtils.clamp(-1.8 * this.pose.frunce, 0, 1);
    this.surcos.value.set(THREE.MathUtils.clamp(this.pose.sonrie, 0, 1.5), THREE.MathUtils.clamp(this.pose.frunce * 0.6, 0, 1.2)).multiplyScalar(this.marca);
    for (const { lista, desde } of this.formas) RASGOS.forEach((r, f) => (lista[desde + f] = this.pose[r] * (r === 'aprieta' ? 1 - Math.min(1, habla * 3) : 1)));
  }
}

/** Los pliegues que hace la piel con el gesto, más finos que su malla: se oscurecen punto a punto y se mueven con ella. */
function surcar(cara: { sube: number; estrecha: number }, ceja: number, cuanto: THREE.Node<'vec2'>) {
  const a = abs(positionGeometry.x.mul(cara.estrecha));
  const y = positionGeometry.y.add(cara.sube);
  const raya = (d: THREE.Node<'float'>, ancho: number) => exp(d.div(ancho).pow(2).negate());
  // De la aleta de la nariz a un lado de la comisura, algo curvo.
  const t = y.sub(1.6095 + 0.027).div(-0.029);
  const sitio = mix(float(0.0165), float(0.0315), t).add(t.mul(t.oneMinus()).mul(0.008));
  const d = a.sub(sitio);
  // Nítido por el lado de la mejilla y difuminado hacia el labio.
  const nariz = mix(raya(d, 0.0034), raya(d, 0.0016), paso(-0.0003, 0.0003, d)).mul(paso(-0.05, 0.22, t)).mul(paso(1.08, 0.6, t));
  const c = y.sub(ceja);
  const entrecejo = raya(a.sub(0.0062).sub(c.mul(0.12)), 0.0011).mul(raya(c.sub(0.003), 0.0075));
  const sombra = vec2(nariz, entrecejo).mul(cuanto);
  const delante = paso(0.075, 0.1, positionGeometry.z);
  return mix(vec3(1), vec3(0.62, 0.45, 0.38), sombra.x.mul(0.26).add(sombra.y.mul(0.55)).mul(delante).clamp(0, 1));
}

/** Con la piel movida, la luz tiene que dar en ella de otra manera: sin esto, la sonrisa parecía pintada. */
function alumbrar(g: THREE.BufferGeometry) {
  const p = g.attributes.position!;
  const n = g.attributes.normal!;
  const indice = g.index!;
  const iguales = new Map<string, number>();
  const junto = Int32Array.from({ length: p.count }, (_, i) => {
    const clave = [p.getX(i), p.getY(i), p.getZ(i)].map((c) => Math.round(c * 5e4)).join();
    return iguales.get(clave) ?? (iguales.set(clave, i), i);
  });
  const [a, b, c, u, v] = Array.from({ length: 5 }, () => new THREE.Vector3()) as [THREE.Vector3, THREE.Vector3, THREE.Vector3, THREE.Vector3, THREE.Vector3];
  const normales = (mueve?: THREE.BufferAttribute | THREE.InterleavedBufferAttribute) => {
    const suma = new Float32Array(p.count * 3);
    const en = (w: THREE.Vector3, i: number) => {
      w.fromBufferAttribute(p, i);
      if (mueve) w.add(v.fromBufferAttribute(mueve, i));
    };
    for (let k = 0; k < indice.count; k += 3) {
      const t = [indice.getX(k), indice.getX(k + 1), indice.getX(k + 2)] as const;
      en(a, t[0]), en(b, t[1]), en(c, t[2]);
      u.subVectors(b, a).cross(v.subVectors(c, a));
      for (const i of t) for (let e = 0; e < 3; e++) suma[junto[i]! * 3 + e]! += u.getComponent(e);
    }
    for (let i = 0; i < p.count; i++) u.fromArray(suma, i * 3).normalize().toArray(suma, i * 3);
    return suma;
  };
  const quieta = normales();
  g.morphAttributes.normal = g.morphAttributes.position!.map((mueve) => {
    const movida = normales(mueve);
    const cambia = new Float32Array(p.count * 3);
    for (let i = 0; i < p.count; i++) {
      // Dentro de la boca y en los párpados hay capas pegadas que miran al revés: esas se dejan.
      const j = junto[i]! * 3;
      if (quieta[j]! * n.getX(i) + quieta[j + 1]! * n.getY(i) + quieta[j + 2]! * n.getZ(i) < 0.6) continue;
      for (let e = 0; e < 3; e++) cambia[i * 3 + e] = movida[j + e]! - quieta[j + e]!;
    }
    return new THREE.Float32BufferAttribute(cambia, 3);
  });
}
