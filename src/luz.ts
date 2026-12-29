import * as THREE from 'three/webgpu';
import { bordeLiso } from './escena';
import { luminance, mix, pmremTexture, uniform, vec3 } from 'three/tsl';
import { CENTRO_SALON, enMitadEste, enPisoAlto, piezas, rampas, SALON, SALON_ALTO } from './plano';

/** Sitios desde los que se fotografía la luz que recibe la gente. */
const SITIOS = {
  patio: new THREE.Vector3(4, 1.6, -8),
  oeste: new THREE.Vector3(CENTRO_SALON.x + 1.2, SALON.y0 + 1.5, CENTRO_SALON.z + 1.2),
  este: new THREE.Vector3(-CENTRO_SALON.x - 1.2, SALON.y0 + 1.5, CENTRO_SALON.z + 1.2),
  oesteAlto: new THREE.Vector3(CENTRO_SALON.x + 1.2, SALON_ALTO.y0 + 1.5, CENTRO_SALON.z + 1.2),
  esteAlto: new THREE.Vector3(-CENTRO_SALON.x - 1.2, SALON_ALTO.y0 + 1.5, CENTRO_SALON.z + 1.2),
};
type Sitio = keyof typeof SITIOS;
const LADO_FOTO = 256;

/** En cada salón el foco entra alto, desde las puertas, y cruza hasta el fondo. */
const foco = (centro: number, suelo: number) => ({
  desde: new THREE.Vector3(centro - 2.6, suelo + 3.1, SALON.z1 - 0.5),
  hacia: new THREE.Vector3(centro + 1.8, suelo + 0.2, SALON.z1 - 5.6),
});
const FOCOS: Record<Exclude<Sitio, 'patio'>, ReturnType<typeof foco>> = {
  oeste: foco(CENTRO_SALON.x, SALON.y0),
  este: foco(-CENTRO_SALON.x, SALON.y0),
  oesteAlto: foco(CENTRO_SALON.x, SALON_ALTO.y0),
  esteAlto: foco(-CENTRO_SALON.x, SALON_ALTO.y0),
};
const FOCO_FUERZA = 22;
const VEGETACION = ['arboles', 'ciudad', 'hierba', 'rio', 'montes', 'palacio2', 'palacio3', 'palacio5'];
const RELLENO = 0.75;
const REBOTE_COLOR = 0.45;
const LLAMA_FUERZA = 4;
const LLAMA_ALTURA = 1.38;
const CANDIL_ALCANCE = 3.9;

const salonDe = (p: THREE.Vector3) => {
  const lado = enMitadEste(p.x) ? 'este' : 'oeste';
  return enPisoAlto(p.y) ? (`${lado}Alto` as const) : lado;
};

/** Luz que rodea a alguien: mezcla de la del patio y la del salón que tenga más cerca. */
export class Ambiente {
  private readonly bajoTecho = uniform(0);
  private readonly fuera;
  private readonly dentro;
  readonly nodo;

  constructor(private readonly fotos: Record<Sitio, THREE.Texture>) {
    this.fuera = pmremTexture(fotos.patio);
    this.dentro = pmremTexture(fotos.oeste);
    // Bajo techo se rebaja: con más, la cara queda plana.
    // Y se le quita parte del naranja de las paredes, como hace el ojo: si no, la ropa gris sale marrón.
    const rebote = this.dentro.rgb.mul(RELLENO);
    this.nodo = mix(this.fuera.rgb, mix(vec3(luminance(rebote)), rebote, REBOTE_COLOR), this.bajoTecho);
  }

  /** `claridad`: 1 al aire libre y menos cuanto más dentro. */
  situar(p: THREE.Vector3, claridad: number) {
    const foto = this.fotos[salonDe(p)];
    if (this.dentro.value !== foto) this.dentro.value = foto;
    this.bajoTecho.value = THREE.MathUtils.clamp((1 - claridad) / 0.55, 0, 1);
  }
}

/**
 * La luz de la gente. El palacio lleva sus rebotes ya calculados, pero quien se mueve no:
 * se fotografía cada sitio en todas direcciones y esa foto es la que ilumina a las personas.
 */
export class Luces {
  private readonly camaras: Record<Sitio, THREE.CubeCamera>;
  readonly fotos: Record<Sitio, THREE.Texture>;
  private readonly foco = new THREE.SpotLight(0xffe2c6, FOCO_FUERZA, 18, 0.98, 1, 1.4);
  private readonly llamas: THREE.PointLight[] = [];
  private readonly soportes = piezas
    .filter((p) => p.forma === 'lampara')
    .map((p) => new THREE.Vector3((p.x0 + p.x1) / 2, p.y0 + LLAMA_ALTURA, (p.z0 + p.z1) / 2));
  private tiempo = 0;
  private salon = '';

  constructor(private readonly escena: THREE.Scene) {
    const camara = () =>
      new THREE.CubeCamera(0.1, 300, new THREE.CubeRenderTarget(LADO_FOTO, { type: THREE.HalfFloatType }));
    this.camaras = { patio: camara(), oeste: camara(), este: camara(), oesteAlto: camara(), esteAlto: camara() };
    const foto = (s: Sitio) => this.camaras[s].renderTarget.texture;
    this.fotos = { patio: foto('patio'), oeste: foto('oeste'), este: foto('este'), oesteAlto: foto('oesteAlto'), esteAlto: foto('esteAlto') };

    this.foco.castShadow = true;
    this.foco.shadow.mapSize.setScalar(2048);
    this.foco.shadow.camera.near = 1.5;
    this.foco.shadow.bias = -0.005;
    this.foco.shadow.normalBias = 0.05;
    (this.foco.shadow as unknown as { filterNode: unknown }).filterNode = bordeLiso; // Con el de serie, la sombra de una manga en la falda salía a puntos.
    escena.add(this.foco, this.foco.target);
    // Solo hay dos llamas a la vez: las del salón más cercano.
    for (let i = 0; i < 2; i++) {
      const llama = new THREE.PointLight(0xffa868, LLAMA_FUERZA, 7, 1.8);
      this.llamas.push(llama);
      escena.add(llama);
    }
    this.actualizar(new THREE.Vector3(), 1, 0);
  }

  /** Fotografía los sitios, con un respiro entre uno y otro. Antes hay que esconder a la gente. */
  async fotografiar(renderer: THREE.WebGPURenderer, respiro: () => Promise<void>) {
    // Las luces propias ya dan directamente a las personas: en la foto contarían dos veces.
    const propias = [this.foco, ...this.llamas];
    // Las hojas y las espigas son miles, y en estas fotos, que solo sirven de luz, no se notan: harían esperar de más.
    const plantas = VEGETACION.flatMap((n) => this.escena.getObjectByName(n) ?? []);
    for (const o of [...propias, ...plantas]) o.visible = false;
    for (const s of Object.keys(SITIOS) as Sitio[]) {
      this.camaras[s].position.copy(SITIOS[s]);
      this.camaras[s].update(renderer, this.escena);
      this.fotos[s].needsPMREMUpdate = true;
      await respiro();
    }
    for (const o of [...propias, ...plantas]) o.visible = true;
  }

  /** La próxima vez que se dibuje, el foco del salón vuelve a hacer sus sombras. */
  refrescar() {
    this.foco.shadow.needsUpdate = true;
  }

  /** `claridad`: la del sitio de la protagonista. Al aire libre la sombra del salón no cambia. */
  actualizar(p: THREE.Vector3, claridad: number, dt: number) {
    const salon = salonDe(p);
    const cambia = salon !== this.salon;
    this.salon = salon;
    this.foco.shadow.autoUpdate = claridad < 0.98;
    if (cambia) this.foco.shadow.needsUpdate = true;
    this.foco.position.copy(FOCOS[salon].desde);
    this.foco.target.position.copy(FOCOS[salon].hacia);
    this.tiempo += dt;
    const rampa = rampas.find((r) => p.x > r.x0 && p.x < r.x1 && p.z > r.z0 && p.z < r.z1 && p.y > SALON.y0 - 1);
    const lejos = (q: THREE.Vector3Like) => Math.abs(q.z - p.z);
    const cercanas = rampa ? [...rampa.candiles].sort((a, b) => lejos(a) - lejos(b)) : this.soportes.filter((q) => salonDe(q) === salon);
    this.llamas.forEach((llama, i) => {
      llama.position.copy(cercanas[i]);
      // Al cambiar de candil no debe notarse: cuando toca, los dos están casi apagados.
      const cerca = rampa ? THREE.MathUtils.smoothstep(-lejos(cercanas[i]), -CANDIL_ALCANCE, -1) : 1;
      const t = this.tiempo * 1.7 + i * 5;
      llama.intensity = LLAMA_FUERZA * cerca * (1 + 0.07 * Math.sin(t * 5.1) + 0.05 * Math.sin(t * 8.3 + 1) + 0.04 * Math.sin(t * 13.7));
    });
  }
}
