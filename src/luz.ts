import * as THREE from 'three/webgpu';
import { bordeLiso, CAPA_CUARTO } from './escena';
import { hogueras, pintar } from './hogueras';
import { brilla, HORA, LUZ, U } from './hora';
import { quitarLustre } from './lustre';
import { luminance, mix, pmremTexture, uniform, vec3 } from 'three/tsl';
import { CENTRO_SALON, CUARTO, DESPACHO, enCuarto, enDespacho, hastaDespacho, enMitadEste, enPisoAlto, hastaCuarto, piezas, rampas, SALON, SALON_ALTO } from './plano';

/** Sitios desde los que se fotografía la luz que recibe la gente. */
const SITIOS = {
  patio: new THREE.Vector3(4, 1.6, -8),
  oeste: new THREE.Vector3(CENTRO_SALON.x + 1.2, SALON.y0 + 1.5, CENTRO_SALON.z + 1.2),
  este: new THREE.Vector3(-CENTRO_SALON.x - 1.2, SALON.y0 + 1.5, CENTRO_SALON.z + 1.2),
  oesteAlto: new THREE.Vector3(CENTRO_SALON.x + 1.2, SALON_ALTO.y0 + 1.5, CENTRO_SALON.z + 1.2),
  esteAlto: new THREE.Vector3(-CENTRO_SALON.x - 1.2, SALON_ALTO.y0 + 1.5, CENTRO_SALON.z + 1.2),
  cuarto: new THREE.Vector3(CUARTO.puerta.x - 0.3, CUARTO.y0 + 1.45, CUARTO.z1 - 2.4),
  despacho: new THREE.Vector3(DESPACHO.puerta.x + 0.8, DESPACHO.y0 + 1.5, DESPACHO.z1 - 2),
};
type Sitio = keyof typeof SITIOS;
const LADO_FOTO = 256;

/** Centro y suelo de cada salón. */
const SALONES: Record<Exclude<Sitio, 'patio' | 'cuarto' | 'despacho'>, [centro: number, suelo: number]> = {
  oeste: [CENTRO_SALON.x, SALON.y0],
  este: [-CENTRO_SALON.x, SALON.y0],
  oesteAlto: [CENTRO_SALON.x, SALON_ALTO.y0],
  esteAlto: [-CENTRO_SALON.x, SALON_ALTO.y0],
};
const VEGETACION = ['arboles', 'ciudad', 'hierba', 'rio', 'montes', 'palacio2', 'palacio3', 'palacio5', 'hogueras'];
const RELLENO = 0.75;
const REBOTE_COLOR = 0.45;
/** Las antorchas del patio alumbran más y más lejos que un candil. */
const HOGUERA = { fuerza: 13, alcance: 15 };
const LLAMA_ALTURA = 1.38;
/** Cómo se abre el foco en los salones y cuando hace de sol tras la celosía. */
const ABIERTO = { angle: 0.98, penumbra: 1, distance: 18, decay: 1.4 };
const CERRADO = { angle: 0.34, penumbra: 0.1, distance: 30, decay: 0 };
const CANDIL_ALCANCE = 3.9;

/** Desde aquí, en metros, el foco del salón pasa a ser la luz que entra por la celosía del cuarto de Yun; y desde dónde alumbra del todo. */
const CUARTO_CERCA = 4;
const CUARTO_ENTERO = 1.6;
/** Metros a los que se pone esa luz: lejos, para que las sombras de la celosía salgan casi paralelas. */
const LEJOS_CELOSIA = 11;

/**
 * Por dónde entra la luz en el cuarto. De verdad, el tejado de la galería taparía el sol casi siempre: aquí se hace como si no
 * estuviera, y sin que el sol entre nunca rasante ni a plomo. blender/cuarto.py hace la misma cuenta (`por_donde`).
 */
export function porLaCelosia(hacia: THREE.Vector3) {
  const rumbo = THREE.MathUtils.clamp(Math.atan2(LUZ.x, LUZ.z), -0.8, 0.8);
  const alto = THREE.MathUtils.clamp(Math.asin(LUZ.y), (20 * Math.PI) / 180, (36 * Math.PI) / 180);
  return hacia.set(Math.sin(rumbo) * Math.cos(alto), Math.sin(alto), Math.cos(rumbo) * Math.cos(alto));
}

/** Igual por la celosía del despacho, que mira al oeste: siempre algo desde el sur. Como `por_donde`, en blender/despacho.py. */
export function porElOeste(hacia: THREE.Vector3) {
  const rumbo = THREE.MathUtils.clamp(Math.atan2(LUZ.z, Math.abs(LUZ.x)) * 0.5, 0.2, 0.6);
  const alto = THREE.MathUtils.clamp(Math.asin(LUZ.y), (20 * Math.PI) / 180, (36 * Math.PI) / 180);
  return hacia.set(-Math.cos(rumbo) * Math.cos(alto), Math.sin(alto), Math.sin(rumbo) * Math.cos(alto));
}

const salonDe = (p: THREE.Vector3): Sitio => {
  if (enCuarto(p)) return 'cuarto';
  if (enDespacho(p)) return 'despacho';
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
  private readonly foco = new THREE.SpotLight(0xffffff, 1, 18, 0.98, 1, 1.4);
  private readonly llamas: THREE.PointLight[] = [];
  private readonly soportes = piezas
    .filter((p) => p.forma === 'lampara')
    .map((p) => new THREE.Vector3((p.x0 + p.x1) / 2, p.y0 + LLAMA_ALTURA, (p.z0 + p.z1) / 2))
    .concat([...CUARTO.llamas, ...DESPACHO.llamas].map(({ x, y, z }) => new THREE.Vector3(x, y, z)));
  private tiempo = 0;
  private salon = '';

  constructor(private readonly escena: THREE.Scene) {
    const camara = () =>
      new THREE.CubeCamera(0.1, 300, new THREE.CubeRenderTarget(LADO_FOTO, { type: THREE.HalfFloatType }));
    this.camaras = { patio: camara(), oeste: camara(), este: camara(), oesteAlto: camara(), esteAlto: camara(), cuarto: camara(), despacho: camara() };
    const foto = (s: Sitio) => this.camaras[s].renderTarget.texture;
    this.fotos = { patio: foto('patio'), oeste: foto('oeste'), este: foto('este'), oesteAlto: foto('oesteAlto'), esteAlto: foto('esteAlto'), cuarto: foto('cuarto'), despacho: foto('despacho') };

    this.foco.castShadow = true;
    this.foco.shadow.mapSize.setScalar(2048);
    this.foco.shadow.camera.near = 1.5;
    this.foco.shadow.bias = -0.005;
    this.foco.shadow.normalBias = 0.05;
    (this.foco.shadow as unknown as { filterNode: unknown }).filterNode = bordeLiso; // Con el de serie, la sombra de una manga en la falda salía a puntos.
    escena.add(this.foco, this.foco.target);
    // Solo hay dos llamas a la vez: las del salón más cercano.
    for (let i = 0; i < 2; i++) {
      const llama = new THREE.PointLight(0xffa868, 1, 7, 1.8);
      this.llamas.push(llama);
      escena.add(llama);
    }
    this.actualizar(new THREE.Vector3(), 1, 0);
  }

  /** Hace algo con la escena como debe salir en las fotos. */
  private posar<T>(gente: THREE.Object3D[], hacer: () => T) {
    // Las luces propias ya dan directamente a las personas: en la foto contarían dos veces.
    // Las hojas y las espigas son miles, y en estas fotos, que solo sirven de luz, no se notan: harían esperar de más.
    const fuera = [this.foco, ...this.llamas, ...gente, ...VEGETACION.flatMap((n) => this.escena.getObjectByName(n) ?? [])].filter((o) => o.visible);
    for (const o of fuera) o.visible = false;
    quitarLustre(true);
    const hecho = hacer();
    quitarLustre(false);
    for (const o of fuera) o.visible = true;
    return hecho;
  }

  /** Fotografía los sitios, con un respiro entre uno y otro, durante la carga. */
  async fotografiar(renderer: THREE.WebGPURenderer, gente: THREE.Object3D[], respiro: () => Promise<void>) {
    for (const s of Object.keys(SITIOS) as Sitio[]) {
      this.camaras[s].position.copy(SITIOS[s]);
      this.posar(gente, () => this.camaras[s].update(renderer, this.escena));
      this.fotos[s].needsPMREMUpdate = true;
      await respiro();
    }
  }

  /** Vuelve a hacer una foto ya jugando, porque la luz cambia: una cara del cubo cada vez, para que no se note. */
  retocar(renderer: THREE.WebGPURenderer, gente: THREE.Object3D[], sitio: Sitio | 'aqui', cara: number) {
    const s = sitio === 'aqui' ? (this.salon as Sitio) : sitio;
    const { renderTarget, children } = this.camaras[s];
    const antes = renderer.getRenderTarget();
    const sol = this.escena.getObjectByName('sol') as THREE.DirectionalLight;
    sol.shadow.autoUpdate = false; // Vale la del fotograma de antes.
    renderTarget.texture.mipmapsAutoUpdate = cara === 5;
    renderer.setRenderTarget(renderTarget, cara);
    this.posar(gente, () => renderer.render(this.escena, children[cara] as THREE.Camera));
    renderer.setRenderTarget(antes);
    sol.shadow.autoUpdate = true;
    if (cara === 5) this.fotos[s].needsPMREMUpdate = true;
  }

  /** La próxima vez que se dibuje, el foco del salón vuelve a hacer sus sombras. */
  refrescar() {
    this.foco.shadow.needsUpdate = true;
  }

  /** El foco entra alto, desde las puertas, del lado del sol, y cruza hasta el fondo. */
  private entrarPorLasPuertas(centro: number, suelo: number) {
    const { foco } = this;
    const lado = THREE.MathUtils.clamp(LUZ.x * 2.5, -1, 1);
    foco.position.set(centro + 2.6 * lado, suelo + 3.1, SALON.z1 - 0.5);
    foco.target.position.set(centro - 1.8 * lado, suelo + 0.2, SALON.z1 - 5.6);
    foco.color.fromArray(HORA.foco.color);
    foco.intensity = HORA.foco.fuerza;
    Object.assign(foco, ABIERTO);
    this.enfocar(0, 1.5);
  }

  /** La luz del sol, o de la luna, que cruza la celosía y la dibuja en el suelo. */
  private entrarPorLaCelosia(cuanto: number, deShen: boolean) {
    const { foco } = this;
    if (deShen) foco.target.position.set(DESPACHO.x0 + 1.9, DESPACHO.y0 + 0.6, DESPACHO.z1 - 2.5);
    else foco.target.position.set(CUARTO.puerta.x, CUARTO.y0 + 1.1, CUARTO.puerta.z);
    (deShen ? porElOeste : porLaCelosia)(foco.position).multiplyScalar(LEJOS_CELOSIA).add(foco.target.position);
    foco.color.fromArray(HORA.color);
    foco.intensity = HORA.dentro * brilla * cuanto * 2.2;
    Object.assign(foco, CERRADO);
    this.enfocar(CAPA_CUARTO, LEJOS_CELOSIA - 4);
  }

  private enfocar(capa: number, cerca: number) {
    const camara = this.foco.shadow.camera;
    if (camara.near === cerca) return;
    camara.layers.set(capa);
    camara.near = cerca;
    camara.updateProjectionMatrix();
  }

  /** `claridad`: la del sitio de la protagonista. Al aire libre la sombra del salón no cambia. */
  actualizar(p: THREE.Vector3, claridad: number, dt: number) {
    const [aYun, aShen] = [hastaCuarto(p), hastaDespacho(p)];
    const falta = Math.min(aYun, aShen);
    const deYun = falta < CUARTO_CERCA; // En uno de los dos cuartos, o cerca.
    const salon = !deYun ? salonDe(p) : aShen < aYun ? 'despacho' : 'cuarto';
    const cambia = salon !== this.salon;
    this.salon = salon;
    this.foco.shadow.autoUpdate = claridad < 0.98;
    if (cambia) this.foco.shadow.needsUpdate = true;
    if (deYun) this.entrarPorLaCelosia(THREE.MathUtils.smoothstep(-falta, -CUARTO_CERCA, -CUARTO_ENTERO), salon === 'despacho');
    else this.entrarPorLasPuertas(...SALONES[salon as keyof typeof SALONES]);
    this.tiempo += dt;
    const rampa = rampas.find((r) => p.x > r.x0 && p.x < r.x1 && p.z > r.z0 && p.z < r.z1 && p.y > SALON.y0 - 1);
    const lejos = (q: THREE.Vector3Like) => Math.abs(q.z - p.z);
    const enPatio = U.fuego.value > 0 && !rampa && !deYun && p.y < SALON.y0 - 1;
    const cercanas = enPatio ? [...hogueras].sort((a, b) => a.distanceTo(p) - b.distanceTo(p)) : rampa ? [...rampa.candiles].sort((a, b) => lejos(a) - lejos(b)) : this.soportes.filter((q) => salonDe(q) === salon);
    const vivas = [0, 0, 0, 0];
    this.llamas.forEach((llama, i) => {
      llama.position.copy(cercanas[i]);
      // Al cambiar de candil no debe notarse: cuando toca, los dos están casi apagados.
      // En el patio pasa lo mismo: se apaga si la tercera está igual de cerca.
      const cerca = enPatio
        ? THREE.MathUtils.smoothstep(p.distanceTo(cercanas[2] as THREE.Vector3) - p.distanceTo(cercanas[i] as THREE.Vector3), 0, 4)
        : rampa ? THREE.MathUtils.smoothstep(-lejos(cercanas[i]), -CANDIL_ALCANCE, -1) : 1;
      if (enPatio) vivas[hogueras.indexOf(cercanas[i] as THREE.Vector3)] = cerca;
      const t = this.tiempo * 1.7 + i * 5;
      llama.distance = enPatio ? HOGUERA.alcance : 7;
      llama.intensity = (enPatio ? HOGUERA.fuerza * U.fuego.value : HORA.llama * (deYun ? 0.45 + 0.55 * HORA.noche : 1)) * cerca * (1 + 0.07 * Math.sin(t * 5.1) + 0.05 * Math.sin(t * 8.3 + 1) + 0.04 * Math.sin(t * 13.7));
    });
    pintar(vivas.map((v) => 1 - v));
  }
}
