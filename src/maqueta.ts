import * as THREE from 'three/webgpu';
import { CUARTO } from './plano';
import { trocear } from './trocear';

// El cuarto de Yun es pequeño: la cámara atraviesa sus paredes y su techo, y lo que se pondría por delante no se dibuja, como en una casa de muñecas.
// Solo deja de verlo la cámara (capa 0): para las luces y las sombras sigue todo en su sitio.

type Lado = 'hojas' | 'sur' | 'norte' | 'oeste' | 'este' | 'techo' | 'dosel' | 'percha';
const PARED = 0.3;
/** Lo que se meten en el cuarto las hojas de la puerta, abiertas, y lo que se apartan de su eje. */
const HOJAS = { fondo: 0.85, medio: 0.96 };
/** Lo que se puede salir la cámara, en metros. */
const ARRIMADA = 2.9;
/** Desde aquí arriba, las vigas y el artesonado. */
const VIGAS = 3.6;

const partes: Record<Lado, THREE.Object3D[]> = { hojas: [], sur: [], norte: [], oeste: [], este: [], techo: [], dosel: [], percha: [] };
/** La mitad del oeste entera: lo que rodea el cuarto. */
const alrededor: THREE.Object3D[] = [];
const { x0, x1, z0, z1 } = CUARTO;

const deCaja = (x: number, y: number, z: number): Lado | 'suelo' =>
  z < z1 - 0.06 && z > z1 - HOJAS.fondo && y > CUARTO.y0 + 0.03 && Math.abs(x - CUARTO.puerta.x) < HOJAS.medio ? 'hojas' : z > z1 - PARED ? 'sur' : z < z0 + PARED ? 'norte' : x < x0 + PARED ? 'oeste' : x > x1 - PARED ? 'este' : y > VIGAS ? 'techo' : 'suelo';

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

/** Parte el cuarto por sus lados. Los trozos comparten puntos y materiales: no hay nada más que descargar ni que preparar. */
export function desarmar(cuarto: THREE.Object3D, palacio: THREE.Object3D) {
  cuarto.updateWorldMatrix(true, true);
  const mallas = (nombre: string) => {
    const lista: THREE.Mesh[] = [];
    cuarto.getObjectByName(nombre)?.traverse((o) => o instanceof THREE.Mesh && lista.push(o));
    return lista;
  };
  const partir = (malla: THREE.Mesh, lado: (x: number, y: number, z: number) => string) => {
    const p = new THREE.Vector3();
    const claves: string[] = [];
    const grupo = trocear(malla, (x, y, z) => {
      p.set(x, y, z).applyMatrix4(malla.matrixWorld);
      const cual = lado(p.x, p.y, p.z);
      if (!claves.includes(cual)) claves.push(cual);
      return cual;
    });
    const trozos = [...grupo.children];
    trozos.forEach((trozo, i) => {
      trozo.name = malla.name;
      trozo.position.copy(malla.position);
      trozo.quaternion.copy(malla.quaternion);
      trozo.scale.copy(malla.scale);
      malla.parent!.add(trozo);
      partes[claves[i] as Lado]?.push(trozo);
      if (claves[i] === 'encima') alrededor.push(trozo);
    });
    malla.removeFromParent();
  };
  for (const malla of mallas('cuarto')) partir(malla, deCaja);
  for (const malla of mallas('metal-cuarto')) partir(malla, (x, y, z) => (z > z1 - HOJAS.fondo ? deCaja(x, y, z) : y > VIGAS ? 'techo' : deMueble(x, y, z)));
  for (const adorno of ['telas-cuarto', 'cosas-cuarto']) for (const malla of mallas(adorno)) partir(malla, deMueble);
  for (const malla of mallas('celosia-cuarto')) partir(malla, (x, y, z) => (deCaja(x, y, z) === 'hojas' ? 'hojas' : 'sur'));
  // El suelo del patio y el de los porches se quedan: se ven por la puerta. Lo demás del palacio está al lado o encima.
  palacio.updateWorldMatrix(true, true);
  const suyas: THREE.Mesh[] = [];
  palacio.traverse((o) => o instanceof THREE.Mesh && suyas.push(o));
  for (const malla of suyas) {
    const donde = malla.parent!.name;
    if (malla.name === 'patio' || donde === 'camino') continue;
    if (donde === 'terraza' && (malla.material as THREE.Material).name === 'ladrillo') partir(malla, (_, y) => (y > CUARTO.y0 + 0.1 ? 'encima' : 'abajo'));
    else alrededor.push(malla);
  }
}

/** Está dentro del todo, no en el umbral. */
export const dentro = ({ x, y, z }: THREE.Vector3) => x > x0 && x < x1 && z > z0 && z < z1 && y > CUARTO.y0 - 0.5 && y < CUARTO.y1;

/** Dibuja sin lo que tapa: si ella está en su cuarto y la cámara se ha salido, ni ese lado ni el palacio que lo rodea. */
export function dibujarSinTapar(ella: THREE.Vector3, camara: THREE.Vector3, dibujar: () => void) {
  const { x, y, z } = camara;
  const tapa = (p: Planta) => cruza(p, camara, ella);
  const fuera: Record<Lado, boolean> = { hojas: z > z1 - HOJAS.fondo - 0.25, sur: z > z1 - 0.1, norte: z < z0 + 0.15, oeste: x < x0 + 0.15, este: x > x1 - 0.15, techo: y > VIGAS - 0.1, dosel: tapa(DOSEL), percha: tapa(PERCHA) };
  // Al salir ella, la cámara cruza el cuarto detrás: el dosel tampoco puede taparla.
  const [ellaDentro, camaraDentro] = [dentro(ella), dentro(camara)];
  // Al entrar por la puerta la cámara viene de más lejos: hasta que se arrima, el cuarto se vería como una caja en el vacío.
  const cerca = Math.hypot(Math.max(x0 - x, 0, x - x1), Math.max(z0 - z, 0, z - z1)) < ARRIMADA;
  const lados = (Object.keys(fuera) as Lado[]).filter((l) => fuera[l] && ((ellaDentro && cerca) || (camaraDentro && (l === 'dosel' || l === 'percha'))));
  const ocultas = lados.length ? [...(ellaDentro && cerca && (fuera.sur || fuera.norte || fuera.oeste || fuera.este || fuera.techo) ? alrededor : []), ...lados.flatMap((l) => partes[l])] : [];
  for (const o of ocultas) o.layers.disable(0);
  dibujar();
  for (const o of ocultas) o.layers.enable(0);
}
