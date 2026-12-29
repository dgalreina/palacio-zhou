import * as THREE from 'three/webgpu';
import { equirectDirection, normalWorldGeometry, screenUV, vec3, vec4 } from 'three/tsl';
import { pintarCielo } from './hora';

// El cielo lo pinta la gráfica en cada fotograma, con el sol por donde va (src/hora.ts). Para lo que recibe su luz y lo refleja se pinta
// además en una imagen pequeña, de vez en cuando.

type Color = THREE.Node<'vec3'>;

function imagen(ancho: number, color: (d: Color) => THREE.Node<'vec4'>) {
  const mapa = new THREE.RenderTarget(ancho, ancho / 2, { type: THREE.HalfFloatType, depthBuffer: false });
  mapa.texture.mapping = THREE.EquirectangularReflectionMapping;
  mapa.texture.wrapS = THREE.RepeatWrapping;
  const material = new THREE.NodeMaterial();
  material.depthTest = false;
  // `screenUV` empieza por arriba, igual que se lee luego la imagen.
  material.fragmentNode = color(equirectDirection(screenUV) as unknown as Color);
  return { mapa, lienzo: new THREE.QuadMesh(material) };
}

export class Cielo {
  /** Lo que se ve detrás de todo. */
  readonly fondo;
  private readonly entero;
  private readonly tibio;

  constructor(velo: THREE.Texture) {
    this.fondo = pintarCielo(velo, normalWorldGeometry as unknown as Color, true);
    this.entero = imagen(1024, (d) => pintarCielo(velo, d, false));
    // Sin su azul: lo que refleja la laca bajo techo, donde solo hay madera y llamas.
    this.tibio = imagen(256, (d) => {
      const c = pintarCielo(velo, d, false).rgb;
      return vec4(vec3(c.max(0).pow(1 / 2.2).dot(vec3(0.3, 0.6, 0.1)).pow(2.2)).mul(vec3(1, 0.604, 0.319)), 1);
    });
  }

  /** La luz que da a cada cosa. Ya lleva la fuerza de la hora. */
  get luz() {
    return this.entero.mapa.texture;
  }

  get templado() {
    return this.tibio.mapa.texture;
  }

  repintar(renderer: THREE.WebGPURenderer, cual: 'entero' | 'tibio') {
    const { mapa, lienzo } = this[cual];
    const antes = renderer.getRenderTarget();
    renderer.setRenderTarget(mapa);
    lienzo.render(renderer);
    renderer.setRenderTarget(antes);
    mapa.texture.needsPMREMUpdate = true;
  }
}
