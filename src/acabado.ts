import * as THREE from 'three/webgpu';
import { float, mix, mrt, normalView, output, pass, screenSize, screenUV, smoothstep, vec2, vec3, vec4 } from 'three/tsl';
import { bloom } from 'three/addons/tsl/display/BloomNode.js';
import { denoise } from 'three/addons/tsl/display/DenoiseNode.js';
import { ao } from 'three/addons/tsl/display/GTAONode.js';

import { alta } from './calidad';
import type { Rayos } from './rayos';
import { realzar, salidasAltas } from './realce';

/** Solo en desarrollo: `?sin=contacto,brillo,piel` quita pasos para comparar y medir. */
const quitados = import.meta.env.DEV ? (new URLSearchParams(location.search).get('sin') ?? '').split(',') : [];
export const con = (paso: string) => !quitados.includes(paso);

/** Lo que mide la normal de lo que apenas quiere sombra de contacto; lo demás mide 1. */
export const HOJAS_NORMAL = 0.5;

/** Lo que se hace sobre la imagen: sombras de contacto, rayos de sol, resplandor y viñeta. */
export function crearAcabado(renderer: THREE.WebGPURenderer, escena: THREE.Scene, camara: THREE.PerspectiveCamera, rayos: Rayos) {
  const tuberia = new THREE.RenderPipeline(renderer);
  const pase = pass(escena, camara);
  let color: THREE.Node<'vec3'> = pase.getTextureNode('output').rgb;

  const profundidad = pase.getTextureNode('depth');
  if (alta) {
    pase.setMRT(salidasAltas());
    pase.getTexture('base').type = THREE.UnsignedByteType;
  }
  if (con('contacto')) {
    if (!alta) {
      const salidas = mrt({ output, normal: normalView });
      // Sin mezcla, lo transparente que no tiene relieve (el polvo) borraría el de detrás.
      salidas.setBlendMode('normal', new THREE.BlendMode(THREE.NormalBlending));
      pase.setMRT(salidas);
    }
    const normal = pase.getTextureNode('normal');
    const contacto = ao(profundidad, normal, camara);
    contacto.resolutionScale = alta ? 1 : 0.5;
    contacto.radius.value = 0.32;
    contacto.thickness.value = 0.6;
    contacto.scale.value = 1;
    contacto.samples.value = alta ? 16 : 12;
    const limpio = !con('limpieza') ? contacto.getTextureNode() : denoise(contacto.getTextureNode(), { depth: profundidad, normal, camera: camara });
    // La sombra de contacto conserva algo del color, como los rebotes de verdad.
    // Entre las hojas todo son huecos y la copa saldría negra: ellas la piden suave acortando su normal.
    // En el borde entre dos cosas la normal, mezclada, también sale corta: vale la más larga de alrededor.
    const largo = (x: number, y: number) => normal.sample(screenUV.add(vec2(x, y).div(screenSize))).rgb.length();
    const larga = con('orilla') ? largo(1, 1).max(largo(-1, 1)).max(largo(1, -1).max(largo(-1, -1))).max(normal.rgb.length()) : normal.rgb.length();
    const cuanta = smoothstep(HOJAS_NORMAL, 0.9, larga).mul(0.72).add(0.28);
    const sombra = mix(float(1), limpio.r, cuanta);
    color = color.mul(mix(vec3(sombra), vec3(sombra.pow(0.75), sombra, sombra.pow(1.1)), 0.6));
  }
  if (alta) color = realzar(pase, camara, color, con);
  if (con('rayos')) color = color.add(rayos.luz(profundidad, camara));
  if (con('brillo')) color = color.add(bloom(vec4(color, 1), 0.22, 0.55, 0.9).rgb);
  if (con('vineta')) {
    const lejos = screenUV.sub(0.5).length();
    color = color.mul(mix(float(1), float(0.72), smoothstep(0.35, 0.8, lejos)));
  }
  tuberia.outputNode = vec4(color, 1);
  return {
    render: () => tuberia.render(),
    /** Prepara los materiales de la escena sin parar la página, o solo los de `quien`. `avance` va de 0 a 1. */
    preparar: async (avance: (parte: number) => void, quien?: THREE.Object3D) => {
      // El pase no deja mirar cómo va: se le pasa el aviso al dibujante mientras dura.
      const original = renderer.compileAsync;
      renderer.compileAsync = (que, camara, donde) =>
        original.call(renderer, quien ?? que, camara, quien ? (que as THREE.Scene) : donde, (e: ProgressEvent) => avance(e.loaded / e.total));
      const preparado = pase.compileAsync(renderer);
      renderer.compileAsync = original;
      await preparado;
    },
  };
}
