import * as THREE from 'three/webgpu';
import { diffuseColor, float, mix, mrt, normalView, output, sample, smoothstep, vec3, vec4, velocity } from 'three/tsl';
import { getViewPosition, screenUV, uniform } from 'three/tsl';
import { temporalDenoise } from 'three/addons/tsl/display/DenoiseNode.js';
import { ssgi } from 'three/addons/tsl/display/SSGINode.js';
import { ssr } from 'three/addons/tsl/display/SSRNode.js';
import { alta } from './calidad';
import { SOL_DIRECCION } from './escena';
import { SALON } from './plano';

// Lo que solo se hace en calidad alta: la luz que rebota de unas cosas a otras y los reflejos de lo que hay delante.

/** Fuerza de los rebotes. Los del palacio quieto ya están en su mapa de luz: esto suma los de la gente y los de cerca. */
const REBOTE = 1;
/** Metros de aire que cuentan como mucho: el cielo está así de lejos. */
const AIRE_LEJOS = 160;
/** Metros que recorre un reflejo buscando algo que reflejar. */
const REFLEJO_LEJOS = 14;

/** Además de su color, cada cosa dice cómo refleja: `fuerza` de frente (1, un metal) y `rugoso`. */
export function reflejar(material: THREE.MeshStandardNodeMaterial, fuerza: number, rugoso: number | THREE.Node<'float'>) {
  if (alta) material.mrtNode = mrt({ velocity: vec4(velocity, fuerza, rugoso) });
}

/** Las salidas que hacen falta del dibujo de la escena. */
export function salidasAltas() {
  const salidas = mrt({ output, normal: normalView, base: vec4(diffuseColor.rgb, 1), velocity: vec4(velocity, 0, 1) });
  salidas.setBlendMode('normal', new THREE.BlendMode(THREE.NormalBlending));
  salidas.setBlendMode('base', new THREE.BlendMode(THREE.NormalBlending));
  return salidas;
}

export function realzar(pase: THREE.PassNode, camara: THREE.PerspectiveCamera, color: THREE.Node<'vec3'>, con: (paso: string) => boolean) {
  const directo = pase.getTextureNode('output');
  const profundidad = pase.getTextureNode('depth');
  const relieve = pase.getTextureNode('normal');
  const base = pase.getTextureNode('base').rgb;
  const datos = pase.getTextureNode('velocity');
  // Las hojas acortan la suya para el sombreado de contacto: aquí hace falta entera.
  const normal = sample((uv) => {
    const n = relieve.sample(uv).rgb;
    return n.div(n.length().max(0.001));
  });
  const movimiento = sample((uv) => datos.sample(uv).xy);

  if (con('rebote')) {
    const luz = ssgi(directo, profundidad, normal as never, camara);
    luz.resolutionScale = 0.5;
    luz.sliceCount.value = 2;
    luz.stepCount.value = 10;
    luz.useScreenSpaceSampling.value = false;
    luz.radius.value = 3;
    luz.thickness.value = 0.4;
    luz.giIntensity.value = 4;
    const limpia = temporalDenoise(luz.getGINode(), { depth: profundidad, normal, camera: camara, velocity: movimiento });
    color = color.add(limpia.getTextureNode().rgb.mul(base).mul(REBOTE));
  }

  if (con('reflejos')) {
    const rugoso = sample((uv) => datos.sample(uv).w);
    // Lo soleado de fuera, por las puertas, solo se encuentra a trozos y dejaba manchas en el suelo: dentro se refleja lo de dentro.
    const deInversa = uniform(camara.projectionMatrixInverse);
    const deMundo = uniform(camara.matrixWorld);
    const enSalon = (p: THREE.Node<'vec3'>) => {
      const x = p.x.abs().add((SALON.x0 + SALON.x1) / 2).abs();
      const z = p.z.sub((SALON.z0 + SALON.z1) / 2).abs();
      return smoothstep(0.5, 0.2, x.sub((SALON.x1 - SALON.x0) / 2)).mul(smoothstep(0.5, 0.2, z.sub((SALON.z1 - SALON.z0) / 2)));
    };
    const visible = sample((uv) => {
      const lugar = deMundo.mul(vec4(getViewPosition(uv, profundidad.sample(uv).r, deInversa), 1)).xyz;
      return vec4(directo.sample(uv).rgb, enSalon(lugar).max(enSalon(deMundo.mul(vec4(0, 0, 0, 1)).xyz).oneMinus()));
    });
    const espejo = ssr(visible as never, profundidad as never, normal as never, { stochastic: true, roughnessNode: rugoso as never, binaryRefine: true, camera: camara });
    espejo.resolutionScale = 0.5;
    espejo.maxDistance.value = REFLEJO_LEJOS;
    espejo.thickness.value = 0.5;
    espejo.quality.value = 0.9;
    espejo.maxLuminance.value = 6;
    const hitDistance = (espejo as unknown as { getHitDistanceNode(): THREE.Node }).getHitDistanceNode();
    const limpio = temporalDenoise(espejo, { depth: profundidad, normal, camera: camara, velocity: movimiento, roughness: rugoso, hitDistance }).getTextureNode();
    const inversa = uniform(camara.projectionMatrixInverse);
    const haciaOjo = getViewPosition(screenUV, profundidad.r, inversa).normalize().negate();
    const rasante = (normal as unknown as THREE.Node<'vec3'>).dot(haciaOjo).clamp().oneMinus().pow(5);
    const fuerza = datos.z;
    const metal = fuerza.greaterThan(0.5).select(float(1), float(0));
    // El metal ya refleja la foto de su sitio: lo que se ve en vivo la sustituye. En la laca se suma, que es poco.
    const tinte = mix(vec3(1), base.mul(1.8), metal.mul(rasante.oneMinus()));
    const cuanto = metal.greaterThan(0.5).select(float(1), fuerza.add(rasante.mul(datos.w.oneMinus()).mul(0.6)).mul(fuerza.greaterThan(0.001).select(float(1), float(0))));
    color = color.mul(limpio.a.mul(metal).mul(0.85).oneMinus()).add(limpio.rgb.mul(tinte).mul(cuanto));
  }

  if (con('aire')) {
    // El aire de la tarde: cuanto más lejos y más hacia el sol, más dorado.
    const lejos = getViewPosition(screenUV, profundidad.r, uniform(camara.projectionMatrixInverse));
    const mundo = uniform(camara.matrixWorld).mul(vec4(lejos, 0)).xyz;
    const metros = mundo.length().min(AIRE_LEJOS);
    const contra = mundo.normalize().dot(vec3(...SOL_DIRECCION.toArray())).clamp();
    const brillo = contra.pow(3).mul(0.16).add(contra.pow(24).mul(0.5));
    const denso = metros.sub(4).max(0).mul(-0.011).exp().oneMinus();
    color = color.mul(denso.mul(contra.pow(2)).mul(0.25).oneMinus()).add(vec3(1, 0.68, 0.36).mul(brillo).mul(denso));
  }
  return color;
}
