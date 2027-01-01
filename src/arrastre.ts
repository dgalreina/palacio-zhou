import * as THREE from 'three/webgpu';

/** Lo que se deja atrás el ruedo de la falda antes de que ella tire de él, por detrás y por delante, en metros. */
const HOLGURA = { detras: 0.16, delante: 0.05 } as const;
/** Si de una imagen a otra salta más que esto, se recoloca sin arrastrarse. */
const SALTO = 1.2;
/** Lo más que sube o baja el ruedo, en una escalera, desde los pies de ella. */
const DESNIVEL = 0.4;
/** Al bajarla, la cola no se queda en el filo del peldaño de detrás, con la punta en el aire: hasta estos metros más allá, cae por delante de él. */
const FILO = 0.16;
/** Y cuelga más corta: lo que se le quita de rezagarse. */
const ACORTA = 0.7;
/** Lo que empuja la falda cada pie que va por delante, y lo que mece la cola el paso, por cada metro entre un pie y otro; y lo deprisa que le llega. */
const EMPUJA = 0.32;
const MECE = 0.17;
const TARDA = 3.2;
const { clamp, damp } = THREE.MathUtils;

interface Punto {
  hueso: THREE.Object3D;
  /** Su sitio en reposo, visto desde el modelo. */
  sitio: THREE.Vector3;
  holgura: number;
  /** Dónde está ahora, en el mundo. */
  punto: THREE.Vector3;
  /** Lo que lo sube o lo baja el peldaño en que descansa. */
  alza: number;
  /** Lo que lo mete hacia ella para librar el filo de un peldaño. */
  mete: number;
}

const meta = new THREE.Vector3();
const lejos = new THREE.Vector3();
const giro = new THREE.Quaternion();

/**
 * El ruedo de la falda, que descansa en el suelo: un anillo de huesos que se quedan donde
 * están hasta que la tela se tensa. Así al andar arrastra por detrás y al girar barre.
 */
export class Arrastre {
  private readonly puntos: Punto[] = [];
  private colocado = false;
  /** Lo que va meciendo la cola, y los pies que empujan la falda, izquierdo y derecho; solo si se pide (`empujar`). */
  private mecida = 0;
  private pies: THREE.Object3D[] = [];
  private readonly delante = [0, 0];

  constructor(private readonly modelo: THREE.Object3D) {
    modelo.updateWorldMatrix(true, true);
    modelo.traverse((hueso) => {
      if (!/Arrastre\d+$/.test(hueso.name)) return;
      const sitio = modelo.worldToLocal(hueso.getWorldPosition(new THREE.Vector3()));
      // Mira hacia +Z: lo de atrás tiene más tela y se queda más rezagado.
      const atras = (1 - sitio.z / Math.hypot(sitio.x, sitio.z)) / 2;
      this.puntos.push({ hueso, sitio, holgura: THREE.MathUtils.lerp(HOLGURA.delante, HOLGURA.detras, atras), punto: new THREE.Vector3(), alza: 0, mete: 0 });
    });
  }

  /** Desde ahora, las piernas empujan el bajo por delante y la cola se mece con el paso. */
  empujar() {
    this.modelo.traverse((o) => {
      if (/LeftFoot$/.test(o.name)) this.pies[0] = o;
      if (/RightFoot$/.test(o.name)) this.pies[1] = o;
    });
  }

  /**
   * Después de mover el cuerpo. `sentada`, de 0 a 1: entonces no arrastra nada y el ruedo se queda en su sitio.
   * `suelo`, en una escalera: la altura en cada punto, para que se pose en su peldaño.
   */
  actualizar(sentada = 0, dt = 0, suelo?: (x: number, z: number) => number) {
    this.modelo.updateWorldMatrix(true, false);
    if (this.pies.length === 2) {
      this.pies.forEach((pie, i) => (this.delante[i] = this.modelo.worldToLocal(pie.getWorldPosition(meta)).z));
      this.mecida = damp(this.mecida, (this.delante[0]! - this.delante[1]!) * MECE, TARDA, dt);
    }
    for (const p of this.puntos) {
      this.modelo.localToWorld(meta.copy(p.sitio));
      lejos.subVectors(p.punto, meta).setY(0);
      if (!this.colocado || lejos.length() > SALTO) lejos.set(0, 0, 0);
      p.punto.copy(meta).add(lejos.clampLength(0, p.holgura * (1 - sentada) * (1 - ACORTA * clamp(p.alza / 0.15, 0, 1))));
      // Pasa de un peldaño a otro escurriéndose, no de golpe.
      if (suelo || p.alza) {
        let [alto, mete] = [0, 0];
        if (suelo) {
          this.modelo.getWorldPosition(lejos).sub(p.punto).setY(0).setLength(FILO);
          const [aqui, dentro] = [suelo(p.punto.x, p.punto.z), suelo(p.punto.x + lejos.x, p.punto.z + lejos.z)];
          if (aqui > meta.y + 0.05 && aqui - dentro > 0.05) mete = 1;
          alto = clamp((mete ? dentro : aqui) - meta.y, -DESNIVEL, DESNIVEL);
        }
        p.alza = damp(p.alza, alto, 9, dt);
        p.mete = damp(p.mete, mete, 7, dt);
      }
      p.punto.y += p.alza;
      meta.copy(p.punto);
      if (p.mete > 0.001) meta.add(this.modelo.getWorldPosition(lejos).sub(p.punto).setY(0).setLength(FILO * p.mete));
      if (this.pies.length === 2) {
        // Cada pie, a lo suyo: por delante y por su lado. La cola, al revés que el bajo de delante, tarda en enterarse.
        const frente = clamp(p.sitio.z / Math.hypot(p.sitio.x, p.sitio.z), -1, 1);
        const zurda = clamp(0.5 + p.sitio.x / 0.4, 0, 1);
        const empuje = Math.max(0, this.delante[0]!) * zurda + Math.max(0, this.delante[1]!) * (1 - zurda);
        lejos.set(this.mecida * (0.4 - 0.6 * frente), 0, EMPUJA * empuje * Math.max(0, frente)).applyQuaternion(this.modelo.getWorldQuaternion(giro));
        meta.add(lejos);
      }
      p.hueso.position.copy(p.hueso.parent!.worldToLocal(meta));
    }
    this.colocado = true;
  }
}
