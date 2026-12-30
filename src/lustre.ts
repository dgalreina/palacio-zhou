import * as THREE from 'three/webgpu';
import {
  abs,
  float,
  luminance,
  materialColor,
  mix,
  mx_noise_float,
  normalView,
  pmremTexture,
  positionViewDirection,
  positionWorld,
  reflectVector,
  smoothstep,
  uniform,
  vec3,
} from 'three/tsl';
import { con } from './acabado';
import { alta } from './calidad';
import type { Luces } from './luz';
import { reflejar } from './realce';
import { CENTRO_SALON, rampas, SALON, SALON_ALTO } from './plano';

/** Lo pulido del palacio: rugosidad del reflejo y cuánto refleja de frente. */
const PULIDOS: Record<string, { rugoso: number; fuerza: number }> = {
  laca: { rugoso: 0.2, fuerza: 0.038 },
  negro: { rugoso: 0.24, fuerza: 0.03 },
  bronce: { rugoso: 0.3, fuerza: 1 },
  oro: { rugoso: 0.28, fuerza: 1 },
  herraje: { rugoso: 0.34, fuerza: 1 },
  placa: { rugoso: 0.3, fuerza: 1 },
  friso: { rugoso: 0.3, fuerza: 0.03 },
  seda: { rugoso: 0.55, fuerza: 0.012 },
  // Lo del cuarto de Yun.
  'c-bandas': { rugoso: 0.2, fuerza: 0.038 },
  'c-biombo': { rugoso: 0.2, fuerza: 0.038 },
  'c-tabla': { rugoso: 0.16, fuerza: 0.05 },
  'c-jade': { rugoso: 0.2, fuerza: 0.05 },
  'c-espejo': { rugoso: 0.1, fuerza: 1 },
  'c-seda': { rugoso: 0.5, fuerza: 0.016 },
  'c-carmin': { rugoso: 0.5, fuerza: 0.014 },
  'c-marfil': { rugoso: 0.6, fuerza: 0.01 },
  'c-jin': { rugoso: 0.6, fuerza: 0.01 },
  // El suelo rojo de los salones. En alta, laca pulida: se ven en él las llamas y quien está de pie.
  cinabrio: alta ? { rugoso: 0.13, fuerza: 0.06 } : { rugoso: 0.35, fuerza: 0.022 },
};

const pulidas: [pieza: THREE.Mesh, mate: THREE.Material, pulida: THREE.Material][] = [];
/** Para las fotos que se hacen ya jugando, todo sale como en las primeras: sin sus reflejos, que se verían a sí mismos. */
export function quitarLustre(quitar: boolean) {
  for (const [pieza, mate, pulida] of pulidas) pieza.material = quitar ? mate : pulida;
}

/**
 * Da reflejos a la laca y los metales con las fotos de cada sitio.
 * Hay que llamarla después de hacer las fotos: en ellas no puede salir su propio reflejo.
 */
export function lustrar(escena: THREE.Scene, fotos: Luces['fotos']) {
  if (!con('lustre')) return;
  const hechos = new Map<THREE.Material, THREE.Material>();
  // Lo del cuarto de Yun refleja siempre su cuarto. Con el mismo programa: solo cambian las fotos.
  const suyo = new Set<THREE.Object3D>();
  escena.getObjectByName('cuarto-yun')!.traverse((o) => suyo.add(o));
  const deCuarto = { ...fotos, patio: fotos.cuarto, oeste: fotos.cuarto, este: fotos.cuarto };
  const deShen = new Set<THREE.Object3D>();
  escena.getObjectByName('despacho-shen')!.traverse((o) => deShen.add(o));
  const deDespacho = { ...fotos, patio: fotos.despacho, oeste: fotos.despacho, este: fotos.despacho };
  escena.traverse((o) => {
    if (!(o instanceof THREE.Mesh) || o instanceof THREE.SkinnedMesh) return;
    const original = o.material as THREE.MeshStandardMaterial;
    const pulido = PULIDOS[original.name];
    if (!pulido) return;
    let material = hechos.get(original);
    if (!material) hechos.set(original, (material = pulir(original, pulido, suyo.has(o) ? deCuarto : deShen.has(o) ? deDespacho : fotos)));
    o.material = material;
    pulidas.push([o, original, material]);
  });
}

// Lo que cambia de un material a otro va como dato (`uniform`) y no escrito en el programa: así la gráfica prepara uno para todos.
function pulir(original: THREE.MeshStandardMaterial, { rugoso, fuerza }: { rugoso: number; fuerza: number }, fotos: Luces['fotos']) {
  const material = new THREE.MeshStandardNodeMaterial();
  THREE.MeshStandardMaterial.prototype.copy.call(material, original);
  material.name = original.name;
  material.colorNode = (original as unknown as THREE.MeshStandardNodeMaterial).colorNode ?? null;
  const aspereza = uniform(rugoso);
  const foto = (t: THREE.Texture) => pmremTexture(t, reflectVector, aspereza).rgb;
  // Cada pieza refleja el sitio donde está: el aire libre o su salón, que mide igual en las dos mitades.
  // Arriba se usa la foto del salón de abajo: apenas se nota y ahorra dos lecturas por píxel.
  const lejos = (medida: THREE.Node<'float'>, centro: number, medio: number) => smoothstep(medio + 0.6, medio, abs(medida.sub(centro)));
  // La rampa, al otro lado de la pared, cuenta como parte del salón.
  const oeste = Math.min(...rampas.map((r) => r.x0));
  const dentro = lejos(abs(positionWorld.x), -(oeste + SALON.x1) / 2, (SALON.x1 - oeste) / 2)
    .mul(lejos(positionWorld.z, CENTRO_SALON.z, (SALON.z1 - SALON.z0) / 2))
    .mul(lejos(positionWorld.y, (SALON.y0 + SALON_ALTO.cumbre) / 2, (SALON_ALTO.cumbre - SALON.y0) / 2 + 0.05));
  // Bajo los aleros, lo que mira hacia arriba refleja vigas y no el azul del cielo.
  const cielo = foto(fotos.patio).toVar();
  const techado = vec3(luminance(cielo)).mul(vec3(1, 0.86, 0.68)).mul(0.25);
  const fuera = mix(
    mix(cielo, vec3(luminance(cielo)).mul(vec3(1, 0.9, 0.78)), 0.6),
    mix(cielo, techado, smoothstep(-0.45, 0.05, reflectVector.y)),
    uniform(original.userData.cubierto ? 1 : 0),
  );
  const suSitio = mix(fuera, mix(foto(fotos.oeste), foto(fotos.este), positionWorld.x.greaterThan(0).select(1, 0)), dentro).toVar();
  // Junto al suelo rojo, un metal grande se vería rojo entero: se le quita el color que se pida.
  const reflejo = mix(suSitio, vec3(luminance(suSitio)).mul(vec3(1.12, 1, 0.82)), uniform((original.userData.neutro as number) ?? 0));
  const rasante = normalView.dot(positionViewDirection).clamp().oneMinus().pow(5);
  if (fuerza === 1) {
    // Metal: todo lo que se ve de él es reflejo, teñido de su color.
    material.envMap = null;
    material.emissiveNode = reflejo.mul(mix(materialColor.rgb.mul(1.8), vec3(1), rasante));
  } else {
    material.emissiveNode = reflejo.mul(rasante.mul(uniform(0.25 * (1 - rugoso))).add(uniform(fuerza)));
  }
  if (alta && material.name === 'cinabrio') {
    // Pisado durante años: unas partes brillan más que otras.
    const gastado = mx_noise_float(positionWorld.mul(1.7)).mul(0.5).add(mx_noise_float(positionWorld.mul(6)).mul(0.25)).toVar();
    material.roughness = 0.24;
    reflejar(material, 0.11, gastado.mul(0.04).add(rugoso));
  } else reflejar(material, fuerza, rugoso);
  return material;
}
