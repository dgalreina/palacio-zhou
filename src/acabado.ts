import * as THREE from 'three/webgpu';
import { float, mix, mrt, normalView, output, pass, screenUV, smoothstep, vec3, vec4 } from 'three/tsl';
import { bloom } from 'three/addons/tsl/display/BloomNode.js';
import { denoise } from 'three/addons/tsl/display/DenoiseNode.js';
import { ao } from 'three/addons/tsl/display/GTAONode.js';

/** Solo en desarrollo: `?sin=contacto,brillo,piel` quita pasos para comparar y medir. */
const quitados = import.meta.env.DEV ? (new URLSearchParams(location.search).get('sin') ?? '').split(',') : [];
export const con = (paso: string) => !quitados.includes(paso);

/** Lo que se hace sobre la imagen: sombras de contacto, resplandor y viñeta. */
export function crearAcabado(renderer: THREE.WebGPURenderer, escena: THREE.Scene, camara: THREE.PerspectiveCamera) {
  const tuberia = new THREE.RenderPipeline(renderer);
  const pase = pass(escena, camara);
  let color: THREE.Node<'vec3'> = pase.getTextureNode('output').rgb;

  if (con('contacto')) {
    pase.setMRT(mrt({ output, normal: normalView }));
    const profundidad = pase.getTextureNode('depth');
    const normal = pase.getTextureNode('normal');
    const contacto = ao(profundidad, normal, camara);
    contacto.resolutionScale = 0.5;
    contacto.radius.value = 0.32;
    contacto.thickness.value = 0.6;
    contacto.scale.value = 1;
    contacto.samples.value = 12;
    const limpio = denoise(contacto.getTextureNode(), { depth: profundidad, normal, camera: camara });
    // La sombra de contacto conserva algo del color, como los rebotes de verdad.
    const sombra = limpio.r;
    color = color.mul(mix(vec3(sombra), vec3(sombra.pow(0.75), sombra, sombra.pow(1.1)), 0.6));
  }
  if (con('brillo')) color = color.add(bloom(vec4(color, 1), 0.22, 0.55, 0.9).rgb);
  if (con('vineta')) {
    const lejos = screenUV.sub(0.5).length();
    color = color.mul(mix(float(1), float(0.72), smoothstep(0.35, 0.8, lejos)));
  }
  tuberia.outputNode = vec4(color, 1);
  return tuberia;
}
