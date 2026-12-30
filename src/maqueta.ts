import * as THREE from 'three/webgpu';
import { CUARTO, DESPACHO } from './plano';
import { trocear } from './trocear';

// El cuarto de Yun es pequeño: la cámara atraviesa sus paredes y su techo, y lo que se pondría por delante no se dibuja, como en una casa de muñecas.
// Solo deja de verlo la cámara (capa 0): para las luces y las sombras sigue todo en su sitio.

type Lado = 'hojas' | 'sur' | 'norte' | 'oeste' | 'este' | 'techo' | 'dosel' | 'percha';
const PARED = 0.3;
/** Lo que se meten en el cuarto las hojas de la puerta, abiertas, y lo que se apartan de su eje. */
const HOJAS = { fondo: 0.85, medio: 0.96 };

/** Cada cuarto abierto: sus trozos por lados, lo que se puede salir la cámara y desde qué altura son vigas y techo. */
const casa = (plano: typeof CUARTO | typeof DESPACHO, arrimada: number, vigas: number) => ({
  ...plano,
  arrimada,
  vigas: plano.y0 + vigas,
  partes: { hojas: [], sur: [], norte: [], oeste: [], este: [], techo: [], dosel: [], percha: [] } as Record<Lado, THREE.Object3D[]>,
  /** La mitad del oeste entera: lo que rodea el cuarto. */
  alrededor: [] as THREE.Object3D[],
});
type Casa = ReturnType<typeof casa>;
const DE_YUN = casa(CUARTO, 2.9, 2.66);
const DE_SHEN = casa(DESPACHO, 4.6, 2.75);

const deCaja = ({ x0, x1, z0, z1, y0, vigas, puerta }: Casa, x: number, y: number, z: number): Lado | 'suelo' =>
  z < z1 - 0.06 && z > z1 - HOJAS.fondo && y > y0 + 0.03 && Math.abs(x - puerta.x) < HOJAS.medio ? 'hojas' : z > z1 - PARED ? 'sur' : z < z0 + PARED ? 'norte' : x < x0 + PARED ? 'oeste' : x > x1 - PARED ? 'este' : y > vigas ? 'techo' : 'suelo';

const mueble = (que: string, mas: number) => {
  const m = CUARTO.muebles.find((q) => q.que === que)!;
  return { x0: m.x0 - mas, x1: m.x1 + mas, z0: m.z0 - mas, z1: m.z1 + mas };
};
type Planta = ReturnType<typeof mueble>;
const en = (p: Planta, x: number, z: number) => x > p.x0 && x < p.x1 && z > p.z0 && z < p.z1;
const [CAMA, DOSEL, PERCHA] = [mueble('cama', 0), mueble('cama', 0.27), mueble('percha', 0.14)];
/** Por encima de los cojines y la baranda, todo lo de la cama es dosel; por debajo, solo lo que cuelga junto a los postes. */
const DOSEL_ALTO = CUARTO.y0 + 1;
const POSTE = 0.3;

function deMueble(x: number, y: number, z: number): Lado | 'suelo' {
  if (en(PERCHA, x, z)) return 'percha';
  if (!en(DOSEL, x, z)) return 'suelo';
  const esquina = Math.min(Math.abs(x - CAMA.x0), Math.abs(x - CAMA.x1)) < POSTE && Math.min(Math.abs(z - CAMA.z0), Math.abs(z - CAMA.z1)) < POSTE;
  // El paño del fondo, entero: cae pegado a la cama.
  return y > DOSEL_ALTO || z < CAMA.z0 + 0.02 || (esquina && !en(CAMA, x, z)) ? 'dosel' : 'suelo';
}

/** ¿Pasa por ahí la línea de la cámara a ella? */
function cruza(p: Planta, a: THREE.Vector3, b: THREE.Vector3) {
  let [desde, hasta] = [0, 1];
  for (const [o, d, min, max] of [[a.x, b.x - a.x, p.x0, p.x1], [a.z, b.z - a.z, p.z0, p.z1]] as const) {
    if (Math.abs(d) < 1e-6) {
      if (o < min || o > max) return false;
      continue;
    }
    const [t0, t1] = [(min - o) / d, (max - o) / d];
    desde = Math.max(desde, Math.min(t0, t1));
    hasta = Math.min(hasta, Math.max(t0, t1));
  }
  return desde < hasta;
}

/** Parte cada cuarto por sus lados, y el palacio por alturas. Los trozos comparten puntos y materiales: no hay nada más que descargar ni que preparar. */
export function desarmar(cuarto: THREE.Object3D, despacho: THREE.Object3D, palacio: THREE.Object3D) {
  const mallas = (de: THREE.Object3D, nombre: string) => {
    de.updateWorldMatrix(true, true);
    const lista: THREE.Mesh[] = [];
    de.getObjectByName(nombre)?.traverse((o) => o instanceof THREE.Mesh && lista.push(o));
    return lista;
  };
  /** Parte una malla según `lado` y reparte sus trozos. */
  const partir = (malla: THREE.Mesh, lado: (x: number, y: number, z: number) => string, poner: (cual: string, trozo: THREE.Mesh) => void) => {
    const p = new THREE.Vector3();
    const claves: string[] = [];
    const grupo = trocear(malla, (x, y, z) => {
      p.set(x, y, z).applyMatrix4(malla.matrixWorld);
      const cual = lado(p.x, p.y, p.z);
      if (!claves.includes(cual)) claves.push(cual);
      return cual;
    });
    const trozos = [...grupo.children] as THREE.Mesh[];
    trozos.forEach((trozo, i) => {
      trozo.name = malla.name;
      trozo.position.copy(malla.position);
      trozo.quaternion.copy(malla.quaternion);
      trozo.scale.copy(malla.scale);
      malla.parent!.add(trozo);
      poner(claves[i]!, trozo);
    });
    malla.removeFromParent();
  };
  const a = (casa: Casa) => (cual: string, trozo: THREE.Mesh) => casa.partes[cual as Lado]?.push(trozo);

  const yun = (x: number, y: number, z: number) => deCaja(DE_YUN, x, y, z);
  for (const malla of mallas(cuarto, 'cuarto')) partir(malla, yun, a(DE_YUN));
  for (const malla of mallas(cuarto, 'metal-cuarto')) partir(malla, (x, y, z) => (z > CUARTO.z1 - HOJAS.fondo ? yun(x, y, z) : y > DE_YUN.vigas ? 'techo' : deMueble(x, y, z)), a(DE_YUN));
  for (const adorno of ['telas-cuarto', 'cosas-cuarto']) for (const malla of mallas(cuarto, adorno)) partir(malla, deMueble, a(DE_YUN));
  for (const malla of mallas(cuarto, 'celosia-cuarto')) partir(malla, (x, y, z) => (yun(x, y, z) === 'hojas' ? 'hojas' : 'sur'), a(DE_YUN));
  // En el despacho, lo colgado de una pared y sus postes se van con ella; los muebles se quedan.
  const shen = (x: number, y: number, z: number) => deCaja(DE_SHEN, x, y, z);
  for (const nombre of ['despacho', 'cosas-despacho', 'telas-despacho', 'metal-despacho']) for (const malla of mallas(despacho, nombre)) partir(malla, shen, a(DE_SHEN));
  for (const malla of mallas(despacho, 'fachada-despacho')) partir(malla, (x, _, z) => (z > DESPACHO.z1 && x > DESPACHO.x0 ? 'sur' : 'oeste'), a(DE_SHEN));

  // El suelo del patio y el de los porches se quedan: se ven por la puerta. Lo demás del palacio está al lado o encima.
  palacio.updateWorldMatrix(true, true);
  const suyas: THREE.Mesh[] = [];
  palacio.traverse((o) => o instanceof THREE.Mesh && suyas.push(o));
  for (const malla of suyas) {
    const donde = malla.parent!.name;
    if (malla.name === 'patio' || donde === 'camino') continue;
    if (donde !== 'terraza') {
      DE_YUN.alrededor.push(malla);
      DE_SHEN.alrededor.push(malla);
      continue;
    }
    // La terraza, por alturas: del cuarto de Yun se ve su porche de ladrillo, y del despacho, la terraza entera por debajo.
    const ladrillo = (malla.material as THREE.Material).name === 'ladrillo';
    partir(
      malla,
      (_, y) => (y > DESPACHO.y0 + 0.1 ? 'arriba' : y > CUARTO.y0 + 0.1 ? 'medio' : 'abajo'),
      (cual, trozo) => {
        if (cual === 'arriba') DE_SHEN.alrededor.push(trozo);
        if (cual !== 'abajo' || !ladrillo) DE_YUN.alrededor.push(trozo);
      },
    );
  }
}

const esta = ({ x0, x1, z0, z1, y0, y1 }: Casa, { x, y, z }: THREE.Vector3) => x > x0 && x < x1 && z > z0 && z < z1 && y > y0 - 0.5 && y < y1;
/** Está dentro del todo, no en el umbral. */
export const dentro = (p: THREE.Vector3) => esta(DE_YUN, p);
export const dentroDelDespacho = (p: THREE.Vector3) => esta(DE_SHEN, p);

/** Dibuja sin lo que tapa: si ella está en un cuarto y la cámara se ha salido, ni ese lado ni el palacio que lo rodea. */
export function dibujarSinTapar(ella: THREE.Vector3, camara: THREE.Vector3, dibujar: () => void) {
  const { x, y, z } = camara;
  const tapa = (p: Planta) => cruza(p, camara, ella);
  const casa = dentroDelDespacho(ella) || dentroDelDespacho(camara) ? DE_SHEN : DE_YUN;
  const { x0, x1, z0, z1, vigas } = casa;
  const yun = casa === DE_YUN;
  const fuera: Record<Lado, boolean> = { hojas: z > z1 - HOJAS.fondo - 0.25, sur: z > z1 - 0.1, norte: z < z0 + 0.15, oeste: x < x0 + 0.15, este: x > x1 - 0.15, techo: y > vigas - 0.1, dosel: yun && tapa(DOSEL), percha: yun && tapa(PERCHA) };
  // Al salir ella, la cámara cruza el cuarto detrás: el dosel tampoco puede taparla.
  const [ellaDentro, camaraDentro] = [esta(casa, ella), esta(casa, camara)];
  // Al entrar por la puerta la cámara viene de más lejos: hasta que se arrima, el cuarto se vería como una caja en el vacío.
  const cerca = Math.hypot(Math.max(x0 - x, 0, x - x1), Math.max(z0 - z, 0, z - z1)) < casa.arrimada;
  const lados = (Object.keys(fuera) as Lado[]).filter((l) => fuera[l] && ((ellaDentro && cerca) || (camaraDentro && (l === 'dosel' || l === 'percha'))));
  const ocultas = lados.length ? [...(ellaDentro && cerca && (fuera.sur || fuera.norte || fuera.oeste || fuera.este || fuera.techo) ? casa.alrededor : []), ...lados.flatMap((l) => casa.partes[l])] : [];
  for (const o of ocultas) o.layers.disable(0);
  dibujar();
  for (const o of ocultas) o.layers.enable(0);
}
