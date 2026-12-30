import * as THREE from 'three/webgpu';

/** Lo que se deja atrás el ruedo de la falda antes de que ella tire de él, por detrás y por delante, en metros. */
const HOLGURA = { detras: 0.16, delante: 0.05 } as const;
/** Si de una imagen a otra salta más que esto, se recoloca sin arrastrarse. */
const SALTO = 1.2;

interface Punto {
  hueso: THREE.Object3D;
  /** Su sitio en reposo, visto desde el modelo. */
  sitio: THREE.Vector3;
  holgura: number;
  /** Dónde está ahora, en el mundo. */
  punto: THREE.Vector3;
}

const meta = new THREE.Vector3();
const lejos = new THREE.Vector3();

/**
 * El ruedo de la falda, que descansa en el suelo: un anillo de huesos que se quedan donde
 * están hasta que la tela se tensa. Así al andar arrastra por detrás y al girar barre.
 */
export class Arrastre {
  private readonly puntos: Punto[] = [];
  private colocado = false;

  constructor(private readonly modelo: THREE.Object3D) {
    modelo.updateWorldMatrix(true, true);
    modelo.traverse((hueso) => {
      if (!/Arrastre\d+$/.test(hueso.name)) return;
      const sitio = modelo.worldToLocal(hueso.getWorldPosition(new THREE.Vector3()));
      // Mira hacia +Z: lo de atrás tiene más tela y se queda más rezagado.
      const atras = (1 - sitio.z / Math.hypot(sitio.x, sitio.z)) / 2;
      this.puntos.push({ hueso, sitio, holgura: THREE.MathUtils.lerp(HOLGURA.delante, HOLGURA.detras, atras), punto: new THREE.Vector3() });
    });
  }

  /** Después de mover el cuerpo. `sentada`, de 0 a 1: entonces no arrastra nada y el ruedo se queda en su sitio. */
  actualizar(sentada = 0) {
    this.modelo.updateWorldMatrix(true, false);
    for (const p of this.puntos) {
      this.modelo.localToWorld(meta.copy(p.sitio));
      lejos.subVectors(p.punto, meta).setY(0);
      if (!this.colocado || lejos.length() > SALTO) lejos.set(0, 0, 0);
      p.punto.copy(meta).add(lejos.clampLength(0, p.holgura * (1 - sentada)));
      p.hueso.position.copy(p.hueso.parent!.worldToLocal(meta.copy(p.punto)));
    }
    this.colocado = true;
  }
}
