import * as THREE from 'three/webgpu';

/** Paso más largo de la simulación, en segundos: cada imagen se reparte en pasos iguales que la llenan justa. */
const PASO_MAXIMO = 1 / 90;
const PASOS_MAXIMOS = 6;
/** Qué parte de la velocidad del cuerpo arrastra el aire consigo. */
const ARRASTRE = 0.88;
/** Cuánto puede entrar un punto hacia la espalda, y separarse de lado, en metros. */
const HUNDE = 0.004;
const LADO = 0.13;
/** Altura de los hombros sobre el hueso del pecho, en metros: de ahí abajo hay espalda en que apoyarse. */
const HOMBROS = 0.22;
/** Lo que se dejan separar dos mechones vecinos, en veces su distancia de reposo. */
const ABRE = 1.7;
/** Si de una imagen a otra salta más que esto, se recoloca sin columpiarse. */
const SALTO = 1.2;
/** Lo que separa de la falda el centro de la manga, en metros: lo que tenía al coserla, entre estos dos. */
const GROSOR = [0.03, 0.06] as const;
/** La falda, medida por rumbos y alturas. */
const RUMBOS = 36;
const PISO = 0.04;
const PISOS = 30;

export interface Caida {
  /** Cómo se llaman sus huesos, con el número de cadena y el de tramo. */
  huesos: RegExp;
  /** Lo que tira de cada punto hacia su sitio, arriba y en la punta (1/s²): poco es muy suelto. */
  firme: readonly [number, number];
  /** Lo que frena el aire (1/s): poco se columpia, mucho se posa. */
  freno: number;
  /** Lo que puede apartarse cada tramo de su caída, arriba y en la punta (radianes). */
  dobla: readonly [number, number];
  /** Cuánto sigue colgando a plomo cuando gira aquello de lo que cuelga, de 0 a 1. */
  aplomo: number;
  /** Dónde descansa: ni lo atraviesa ni se sale por el costado. */
  apoya?: 'espalda' | 'pecho';
}

export const PELO: readonly Caida[] = [
  { huesos: /Melena(\d+)_(\d+)$/, firme: [170, 34], freno: 5, dobla: [0.3, 0.75], aplomo: 0, apoya: 'espalda' },
  // La de encima sale de debajo del lazo: arriba apenas cede y se va soltando hacia las puntas.
  { huesos: /Coleta(\d+)_(\d+)$/, firme: [520, 34], freno: 5.5, dobla: [0.05, 0.6], aplomo: 0.85, apoya: 'espalda' },
];
/** La del príncipe: por la espalda y, a cada lado, lo que cae ante el hombro. */
export const PELO_DAN: readonly Caida[] = [
  { huesos: /Melena(\d+)_(\d+)$/, firme: [170, 40], freno: 5, dobla: [0.2, 0.6], aplomo: 0.5, apoya: 'espalda' },
  { huesos: /Frente(\d+)_(\d+)$/, firme: [200, 60], freno: 6, dobla: [0.12, 0.4], aplomo: 0.6, apoya: 'pecho' },
];
const MANGA = { firme: [130, 48], freno: 11, dobla: [0.2, 0.4], aplomo: 0.8 } as const;
export const MANGAS: readonly Caida[] = [
  { huesos: /MangaLeft(\d+)_(\d+)$/, ...MANGA },
  { huesos: /MangaRight(\d+)_(\d+)$/, ...MANGA },
];
interface Eslabon {
  /** El hueso que va de este punto al siguiente; la punta no tiene. */
  hueso?: THREE.Object3D;
  /** Sitio y giro en reposo, vistos desde el pecho. */
  sitio: THREE.Vector3;
  giro: THREE.Quaternion;
  largo: number;
  firme: number;
  dobla: number;
  /** Lo separado que está de la falda al coserla. */
  aparte: number;
  /** Su sitio en reposo visto desde la espalda, si cuelga de más arriba. */
  posado?: THREE.Vector3;
  punto: THREE.Vector3;
  velocidad: THREE.Vector3;
  meta: THREE.Vector3;
  metaPrevia: THREE.Vector3;
}

const v1 = new THREE.Vector3();
const v2 = new THREE.Vector3();
const v3 = new THREE.Vector3();
const q1 = new THREE.Quaternion();
const q2 = new THREE.Quaternion();
const q3 = new THREE.Quaternion();

/**
 * Lo que cuelga suelto, la melena o una manga: cadenas de huesos que siguen al cuerpo con
 * inercia. Al girar o frenar cada una se queda atrás, se abre y vuelve a su sitio.
 */
export class Colgante {
  private readonly cadenas: Eslabon[][] = [];
  private readonly pecho?: THREE.Object3D;
  /** La espalda en que descansa, cuando cuelga de la cabeza: al inclinarse el cuerpo, el pelo a plomo se metería en ella. */
  private espalda?: THREE.Object3D;
  private reloj = 0;
  /** De 0 a 1, una manga que descansa en la forma que ya trae: no cuelga a plomo ni la aparta la falda. */
  posada = 0;
  private colocada = false;
  private suelto = false;
  /** Giro que tiene en reposo aquello de lo que cuelga, visto desde el modelo. */
  private readonly plomo = new THREE.Quaternion();
  /** Hasta dónde llega la falda en cada piso y rumbo, para que las mangas resbalen por fuera. */
  private bulto?: Float32Array;

  constructor(
    private readonly modelo: THREE.Object3D,
    private readonly caida: Caida,
  ) {
    const huesos = new Map<string, THREE.Object3D>();
    modelo.updateWorldMatrix(true, true);
    modelo.traverse((o) => {
      const [, cadena, tramo] = caida.huesos.exec(o.name) ?? [];
      if (cadena) huesos.set(`${cadena}_${tramo}`, o);
    });
    this.pecho = huesos.get('0_0')?.parent ?? undefined;
    if (!this.pecho) return;
    if (!caida.apoya) this.bulto = this.medirFalda();
    const alPecho = this.pecho.matrixWorld.clone().invert();
    if (caida.apoya === 'espalda' && !/Spine2$/.test(this.pecho.name)) modelo.traverse((o) => {
      if (/Spine2$/.test(o.name)) this.espalda = o;
    });
    const aLaEspalda = this.espalda?.matrixWorld.clone().invert().multiply(this.pecho.matrixWorld);
    for (let c = 0; huesos.has(`${c}_0`); c++) {
      const cadena: Eslabon[] = [];
      for (let i = 0; huesos.has(`${c}_${i}`); i++) {
        const hueso = huesos.get(`${c}_${i}`)!;
        const sitio = new THREE.Vector3();
        const giro = new THREE.Quaternion();
        alPecho.clone().multiply(hueso.matrixWorld).decompose(sitio, giro, v1);
        cadena.push(this.eslabon(sitio, giro, hueso));
      }
      const n = cadena.length;
      const punta = cadena[n - 1]!.sitio.clone().multiplyScalar(2).sub(cadena[n - 2]!.sitio);
      cadena.push(this.eslabon(punta, cadena[n - 1]!.giro));
      cadena.forEach((e, i) => {
        e.largo = i > 0 ? e.sitio.distanceTo(cadena[i - 1]!.sitio) : 0;
        e.dobla = THREE.MathUtils.lerp(...caida.dobla, i / n);
        e.firme = THREE.MathUtils.lerp(...caida.firme, (i / n) ** 0.6);
        if (aLaEspalda) e.posado = e.sitio.clone().applyMatrix4(aLaEspalda);
      });
      this.cadenas.push(cadena);
    }
  }

  private eslabon(sitio: THREE.Vector3, giro: THREE.Quaternion, hueso?: THREE.Object3D): Eslabon {
    const [punto, velocidad, meta, metaPrevia] = [0, 0, 0, 0].map(() => new THREE.Vector3()) as [
      THREE.Vector3,
      THREE.Vector3,
      THREE.Vector3,
      THREE.Vector3,
    ];
    return { hueso, sitio, giro, largo: 0, firme: 0, dobla: 0, aparte: 0, punto, velocidad, meta, metaPrevia };
  }

  /** Ha estado sin moverse un rato (fuera de la vista): que vuelva a su sitio sin columpiarse. */
  recolocar() {
    this.suelto = true;
  }

  /** Después de mover el cuerpo y aplicar su animación. */
  actualizar(dt: number) {
    if (!this.pecho || dt <= 0) return;
    this.pecho.updateWorldMatrix(true, false);
    this.espalda?.updateWorldMatrix(true, false);
    const raiz = this.cadenas[0]![0]!;
    const giroModelo = this.modelo.getWorldQuaternion(q1);
    // La primera vez está en la postura en que se cosió la ropa: así es como cuelga a plomo.
    if (!this.colocada) this.plomo.copy(giroModelo).invert().multiply(this.pecho.getWorldQuaternion(q2));
    const aPlomo = q2.copy(giroModelo).multiply(this.plomo);
    const salta = v1.copy(raiz.sitio).applyMatrix4(this.pecho.matrixWorld).distanceTo(raiz.meta) > SALTO || this.suelto;
    this.suelto = false;
    for (const cadena of this.cadenas) {
      for (const [i, e] of cadena.entries()) {
        e.metaPrevia.copy(e.meta);
        e.meta.copy(e.sitio).applyMatrix4(this.pecho.matrixWorld);
        const aplomo = this.caida.aplomo * (this.caida.apoya ? 1 : 1 - this.posada);
        if (aplomo && i > 0) {
          v2.subVectors(e.sitio, cadena[0]!.sitio).applyQuaternion(aPlomo).add(cadena[0]!.meta);
          e.meta.lerp(v2, aplomo * Math.sqrt(i / (cadena.length - 1)));
        }
        if (this.espalda && i > 0) this.descansar(e.meta, cadena);
        if (!this.colocada && !this.caida.apoya) {
          const p = this.modelo.worldToLocal(v2.copy(e.meta));
          e.aparte = THREE.MathUtils.clamp(Math.hypot(p.x, p.z) - this.hastaFalda(p), ...GROSOR);
        }
        if (salta || !this.colocada) {
          e.metaPrevia.copy(e.meta);
          e.punto.copy(e.meta);
          e.velocidad.set(0, 0, 0);
        }
      }
    }
    this.colocada = true;

    // El modelo mira hacia +Z: la espalda queda detrás.
    const atras = new THREE.Vector3(0, 0, this.caida.apoya === 'pecho' ? 1 : -1).applyQuaternion(this.modelo.getWorldQuaternion(q1));
    const lado = new THREE.Vector3(-atras.z, 0, atras.x);
    const pasos = Math.min(Math.ceil(dt / PASO_MAXIMO), PASOS_MAXIMOS);
    const h = Math.min(dt, PASOS_MAXIMOS * PASO_MAXIMO) / pasos;
    for (let k = 1; k <= pasos; k++) this.paso(k / pasos, h, dt, atras, lado);
    this.orientar();
  }

  private paso(avance: number, h: number, dt: number, atras: THREE.Vector3, lado: THREE.Vector3) {
    this.reloj += h;
    const meta = v1;
    const antes = v2;
    this.cadenas.forEach((cadena, c) => {
      cadena.forEach((e, i) => {
        meta.lerpVectors(e.metaPrevia, e.meta, avance);
        if (i === 0) {
          e.punto.copy(meta);
          return;
        }
        antes.copy(e.punto);
        const brisa = 0.35 * Math.sin(this.reloj * 1.3 + c * 1.7) * Math.sin(this.reloj * 0.47 + i * 0.4);
        for (const eje of ['x', 'y', 'z'] as const) {
          const aire = ((e.meta[eje] - e.metaPrevia[eje]) / dt) * ARRASTRE;
          const fuerza = e.firme * (meta[eje] - e.punto[eje]) - this.caida.freno * (e.velocidad[eje] - aire) + brisa * lado[eje];
          e.velocidad[eje] += fuerza * h;
          e.punto[eje] += e.velocidad[eje] * h;
        }
        const vecina = this.cadenas[c - 1]?.[i];
        if (vecina) this.juntar(e, vecina);
        // Ni atraviesa la espalda ni se sale por el costado.
        if (this.caida.apoya) {
          const dentro = e.punto.dot(atras) - meta.dot(atras) + HUNDE;
          if (dentro < 0) e.punto.addScaledVector(atras, -dentro);
          const fuera = e.punto.dot(lado) - meta.dot(lado);
          if (Math.abs(fuera) > LADO) e.punto.addScaledVector(lado, Math.sign(fuera) * LADO - fuera);
        }
        else this.apartar(e);
        // No se estira.
        const arriba = cadena[i - 1]!.punto;
        e.punto.sub(arriba).normalize();
        const caida = v3.lerpVectors(cadena[i - 1]!.metaPrevia, cadena[i - 1]!.meta, avance).subVectors(meta, v3).normalize();
        const angulo = caida.angleTo(e.punto);
        if (angulo > e.dobla) e.punto.lerpVectors(caida, e.punto, e.dobla / angulo).normalize();
        e.punto.multiplyScalar(e.largo).add(arriba);
        e.velocidad.copy(e.punto).sub(antes).divideScalar(h);
      });
    });
  }

  /** Saca de la espalda un punto que cuelga de la cabeza, hasta la hondura que tiene su cadena en reposo a esa altura. */
  private descansar(punto: THREE.Vector3, cadena: Eslabon[]) {
    const p = this.espalda!.worldToLocal(punto);
    const k = cadena.findIndex((e) => e.posado!.y < p.y);
    // Por encima del primer punto cuelga de la nuca, no de la espalda.
    if (k !== 0) {
      const abajo = cadena[k < 0 ? cadena.length - 1 : k]!.posado!;
      const arriba = cadena[(k < 0 ? cadena.length - 1 : k) - 1]!.posado!;
      const t = THREE.MathUtils.clamp((p.y - abajo.y) / (arriba.y - abajo.y), 0, 1);
      const fondo = THREE.MathUtils.lerp(abajo.z, arriba.z, t);
      if (p.z > fondo) p.z += (fondo - p.z) * THREE.MathUtils.smoothstep(HOMBROS - p.y, 0, 0.08);
    }
    this.espalda!.localToWorld(p);
  }

  /** Lo que sobresale la capa de fuera, la gasa de ella o el manto de él, alrededor del cuerpo. */
  private medirFalda() {
    const bulto = new Float32Array(RUMBOS * PISOS);
    // Quien no lleva gasa ni manto, como Mi Ying, tiene la falda por fuera.
    let capa = /^falda$/;
    this.modelo.traverse((o) => {
      if (o instanceof THREE.Mesh && /^(gasa|manto)$/.test((o.material as THREE.Material).name)) capa = /^(gasa|manto)$/;
    });
    this.modelo.traverse((o) => {
      if (!(o instanceof THREE.Mesh) || !capa.test((o.material as THREE.Material).name)) return;
      const p = o.geometry.getAttribute('position');
      const { skinIndex, skinWeight } = o.geometry.attributes;
      // Las mangas del manto son de la misma pieza: no cuentan.
      const brazo = o instanceof THREE.SkinnedMesh ? o.skeleton.bones.map((b) => /Arm|Manga|Hand/.test(b.name)) : [];
      const deManga = (i: number) => [0, 1, 2, 3].some((k) => brazo[skinIndex!.getComponent(i, k)] && skinWeight!.getComponent(i, k) > 0.05);
      for (let i = 0; i < p.count; i++) {
        if (brazo.length && deManga(i)) continue;
        const piso = Math.floor(p.getY(i) / PISO);
        if (piso < 0 || piso >= PISOS) continue;
        const k = piso * RUMBOS + (Math.floor((Math.atan2(p.getX(i), p.getZ(i)) / (2 * Math.PI) + 1) * RUMBOS) % RUMBOS);
        bulto[k] = Math.max(bulto[k]!, Math.hypot(p.getX(i), p.getZ(i)));
      }
    });
    return bulto;
  }

  /** Radio de la falda a la altura y en el rumbo de un punto, visto desde el modelo; sobre la faja, cero. */
  private hastaFalda(p: THREE.Vector3) {
    const rumbo = (Math.atan2(p.x, p.z) / (2 * Math.PI) + 1) * RUMBOS - 0.5;
    const alto = THREE.MathUtils.clamp(p.y / PISO - 0.5, 0, PISOS - 1.001);
    const [r, a] = [Math.floor(rumbo), Math.floor(alto)];
    const en = (piso: number) =>
      THREE.MathUtils.lerp(this.bulto![piso * RUMBOS + (r % RUMBOS)]!, this.bulto![piso * RUMBOS + ((r + 1) % RUMBOS)]!, rumbo - r);
    return THREE.MathUtils.lerp(en(a), en(a + 1), alto - a);
  }

  /** La manga resbala por fuera de la cadera y de la falda. */
  private apartar(e: Eslabon) {
    const p = this.modelo.worldToLocal(v3.copy(e.punto));
    const tope = this.hastaFalda(p) + e.aparte;
    const lejos = Math.hypot(p.x, p.z);
    if (lejos >= tope || lejos < 0.01) return;
    // Poco a poco: de golpe rebotaría en cada paso.
    const empuje = 1 + (tope / lejos - 1) * 0.35 * (1 - this.posada);
    p.x *= empuje;
    p.z *= empuje;
    e.punto.copy(this.modelo.localToWorld(p));
  }

  private juntar(a: Eslabon, b: Eslabon) {
    const tope = a.sitio.distanceTo(b.sitio) * ABRE;
    const separa = a.punto.distanceTo(b.punto);
    if (separa > tope) a.punto.lerp(b.punto, (1 - tope / separa) * 0.5);
  }

  /** Gira cada hueso para que apunte al punto siguiente. */
  private orientar() {
    const pecho = this.pecho!.getWorldQuaternion(q1);
    for (const cadena of this.cadenas) {
      const padre = q2.copy(pecho);
      for (let i = 0; i < cadena.length - 1; i++) {
        const [e, abajo] = [cadena[i]!, cadena[i + 1]!];
        v1.copy(abajo.sitio).sub(e.sitio).normalize().applyQuaternion(pecho);
        v2.copy(abajo.punto).sub(e.punto).normalize();
        const mundo = q3.setFromUnitVectors(v1, v2).multiply(pecho).multiply(e.giro);
        e.hueso!.quaternion.copy(padre.invert().multiply(mundo));
        padre.copy(mundo);
      }
    }
  }
}
