import { limitar, terreno } from './terreno.ts';

/** Bloque macizo alineado con los ejes, en metros. */
export interface Bloque {
  x0: number;
  x1: number;
  y0: number;
  y1: number;
  z0: number;
  z1: number;
  /** La cámara lo ignora (columnas: taparían la vista a cada paso). */
  dejaVer?: boolean;
}

interface Punto {
  x: number;
  y: number;
  z: number;
}

/** Desnivel que se sube o baja andando, sin saltar. */
export const ESCALON = 0.35;
const ALTURA_CUERPO = 1.65;
const TRAMO_MAXIMO = 0.1;

/** Altura del suelo bajo un punto: lo construido o, si no hay nada, la tierra. */
export function alturaSuelo(bloques: readonly Bloque[], p: Punto) {
  let altura = terreno(p.x, p.z);
  for (const b of bloques) {
    if (p.x < b.x0 || p.x > b.x1 || p.z < b.z0 || p.z > b.z1) continue;
    if (b.y1 <= p.y + ESCALON && b.y1 > altura) altura = b.y1;
  }
  return altura;
}

function separar(bloques: readonly Bloque[], p: Punto, radio: number) {
  for (const b of bloques) {
    // Lo que se puede pisar y lo que queda por encima de la cabeza no estorba.
    if (b.y1 <= p.y + ESCALON || b.y0 >= p.y + ALTURA_CUERPO) continue;
    const dx = p.x - Math.min(Math.max(p.x, b.x0), b.x1);
    const dz = p.z - Math.min(Math.max(p.z, b.z0), b.z1);
    const d2 = dx * dx + dz * dz;
    if (d2 >= radio * radio) continue;
    if (d2 > 0) {
      const d = Math.sqrt(d2);
      p.x += (dx / d) * (radio - d);
      p.z += (dz / d) * (radio - d);
    } else {
      // El centro está dentro: sale por la cara más cercana.
      const salidas = [p.x - b.x0, b.x1 - p.x, p.z - b.z0, b.z1 - p.z];
      const menor = salidas.indexOf(Math.min(...salidas));
      if (menor === 0) p.x = b.x0 - radio;
      else if (menor === 1) p.x = b.x1 + radio;
      else if (menor === 2) p.z = b.z0 - radio;
      else p.z = b.z1 + radio;
    }
  }
}

/** Mueve `p` en planta deslizándolo por los muros y lo sube a los escalones. */
export function desplazar(
  bloques: readonly Bloque[],
  p: Punto,
  dx: number,
  dz: number,
  radio: number,
) {
  const tramos = Math.max(1, Math.ceil(Math.hypot(dx, dz) / TRAMO_MAXIMO));
  for (let i = 0; i < tramos; i++) {
    p.x += dx / tramos;
    p.z += dz / tramos;
    // Dos pasadas: en una esquina, salir de un muro puede meterla en el otro.
    separar(bloques, p, radio);
    separar(bloques, p, radio);
    limitar(p);
    p.y = Math.max(p.y, alturaSuelo(bloques, p));
  }
}

function corteRayo(b: Bloque, o: Punto, d: Punto, margen: number) {
  let entra = -Infinity;
  let sale = Infinity;
  for (const [origen, dir, min, max] of [
    [o.x, d.x, b.x0, b.x1],
    [o.y, d.y, b.y0, b.y1],
    [o.z, d.z, b.z0, b.z1],
  ]) {
    if (Math.abs(dir) < 1e-9) {
      if (origen < min - margen || origen > max + margen) return null;
      continue;
    }
    const a = (min - margen - origen) / dir;
    const c = (max + margen - origen) / dir;
    entra = Math.max(entra, Math.min(a, c));
    sale = Math.min(sale, Math.max(a, c));
  }
  return entra <= sale && sale >= 0 ? entra : null;
}

const PASO_RAYO = 0.2;

/** Distancia desde `o` hasta que el rayo toca la tierra. */
function hastaTierra(o: Punto, d: Punto, maxima: number, margen: number) {
  let antes = 1;
  for (let t = 0; t < maxima + PASO_RAYO; t += PASO_RAYO) {
    const aire = o.y + d.y * t - margen - terreno(o.x + d.x * t, o.z + d.z * t);
    if (aire <= 0) return t ? Math.min(maxima, t - (PASO_RAYO * aire) / (aire - antes)) : 0;
    antes = aire;
  }
  return maxima;
}

/** Distancia libre desde `o` en la dirección unitaria `d`, hasta `maxima`. */
export function distanciaLibre(
  bloques: readonly Bloque[],
  o: Punto,
  d: Punto,
  maxima: number,
  margen: number,
) {
  let libre = hastaTierra(o, d, maxima, margen);
  for (const b of bloques) {
    if (b.dejaVer) continue;
    let corte = corteRayo(b, o, d, margen);
    // El origen ya está dentro del margen: se mide contra el bloque real.
    if (corte !== null && corte < 0) corte = corteRayo(b, o, d, 0);
    if (corte !== null) libre = Math.min(libre, Math.max(corte, 0));
  }
  return libre;
}
