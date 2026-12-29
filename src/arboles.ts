import * as THREE from 'three/webgpu';
import { attribute, BRDF_Lambert, cameraPosition, diffuseColor, materialColor, mix, mrt, mx_noise_float, normalView, normalViewGeometry, positionLocal, positionView, positionViewDirection, positionWorld, smoothstep, texture, time, uniform, uv, vec3, vec4 } from 'three/tsl';
import { dado } from './azar';
import { HOJAS_NORMAL } from './acabado';
import { SOL_DIRECCION } from './escena';
import { cargarModelo, cargarTextura } from './modelos';
import { arboles, type Especie } from './plano';
import { CAMPO, terreno } from './terreno.ts';

// Los árboles: los modela blender/arboles.py y las hojas las dibuja blender/texturas/hojas.py.

type Vec3 = THREE.Node<'vec3'>;
type Num = THREE.Node<'float'>;
type Terna = readonly [number, number, number];

/** Lo que guarda cada vértice: la luz del cielo que le llega, su tono y cuánto lo mueve el viento. */
const datos = () => attribute('color', 'vec4') as unknown as THREE.Node<'vec4'>;

/** Cuánto se mueven las hojas (metros), cuánto se rellena la copa de lejos y de qué tono a qué tono van, por especie. Van como datos (`uniform`), para que las tres compartan programa. */
const FOLLAJE: Record<Especie, { mece: number; tiembla: number; llena: number; tonos: [Terna, Terna] }> = {
  sofora: { mece: 0.1, tiembla: 0.022, llena: 0.22, tonos: [[0.86, 0.94, 0.9], [1.3, 1.12, 0.85]] },
  sauce: { mece: 0.42, tiembla: 0.02, llena: 0.22, tonos: [[0.9, 0.98, 0.9], [1.22, 1.1, 0.88]] },
  cipres: { mece: 0.05, tiembla: 0.006, llena: 0.14, tonos: [[0.88, 0.92, 0.9], [1.15, 1.06, 0.85]] },
};

/** Una hoja es fina: la que tiene el sol detrás se enciende, más viva y amarilla. */
class LuzHoja extends THREE.PhysicalLightingModel {
  override direct(entrada: THREE.LightingModelDirectInput) {
    const direccion = entrada.lightDirection as Vec3;
    const luz = entrada.lightColor as Vec3;
    const difusa = entrada.reflectedLight.directDiffuse as Vec3 & { addAssign(valor: Vec3): void };
    const cara = normalView.dot(direccion);
    const color = diffuseColor.rgb;
    const lambert = (c: Vec3) => BRDF_Lambert({ diffuseColor: c }) as unknown as Vec3;
    difusa.addAssign(lambert(color).mul(luz).mul(cara.mul(0.75).add(0.25).clamp()));
    // Mirando hacia el sol es cuando más se nota.
    const contra = positionViewDirection.dot(direccion).negate().clamp().pow(3).mul(0.9).add(0.45);
    const viva = color.mul(vec3(1.25, 1.2, 0.45));
    difusa.addAssign(lambert(viva).mul(luz).mul(cara.mul(-0.6).add(0.4).clamp()).mul(contra));
  }
}

class MaterialHoja extends THREE.MeshStandardNodeMaterial {
  static override get type() {
    return 'MaterialHoja';
  }

  override setupLightingModel() {
    return new LuzHoja();
  }
}

/** El viento: el árbol entero cede un poco, más cuanto más arriba, y cada rama va a su aire. */
function viento(mece: number, tiembla: number) {
  const p = positionLocal;
  const q = positionWorld;
  const suelta = datos().z;
  const racha = mx_noise_float(vec3(q.x.mul(0.05).add(time.mul(0.28)), q.z.mul(0.05), time.mul(0.1))).add(0.35) as unknown as Num;
  const entero = p.y.max(0).mul(0.1).pow(1.6).mul(racha).mul(0.13);
  if (!mece) return p.add(vec3(entero, 0, entero.mul(-0.5)));
  const rama = vec3(
    mx_noise_float(q.mul(0.45).add(vec3(time.mul(0.45), 0, 0))),
    mx_noise_float(q.mul(0.45).add(vec3(31, time.mul(0.4), 0))).mul(0.35),
    mx_noise_float(q.mul(0.45).add(vec3(0, 57, time.mul(0.42)))),
  );
  const fase = q.x.mul(5).add(q.y.mul(7)).add(q.z.mul(6));
  const temblor = vec3(time.mul(4.3).add(fase).sin(), time.mul(5.1).add(fase.mul(1.3)).sin(), time.mul(3.7).add(fase.mul(0.7)).sin());
  const fuerza = racha.abs().add(0.45);
  return p
    .add(vec3(entero, 0, entero.mul(-0.5)))
    .add(rama.mul(suelta).mul(fuerza).mul(uniform(mece)))
    .add(temblor.mul(suelta).mul(fuerza).mul(uniform(tiembla)));
}

const tinte = (t: Terna) => uniform(new THREE.Vector3(...t));

function hojasDe(especie: Especie, dibujo: THREE.Texture, cielo: THREE.Texture, fuerza: number) {
  const { mece, tiembla, llena, tonos } = FOLLAJE[especie];
  const material = new MaterialHoja({ side: THREE.DoubleSide, roughness: 0.75, envMap: cielo, envMapIntensity: fuerza, alphaTest: 0.42 });
  material.alphaToCoverage = true;
  const lee = texture(dibujo, uv());
  // De lejos las hojas se funden con los huecos y la copa clarearía: se compensa.
  const medida = uv().mul(2048);
  const nivel = medida.dFdx().dot(medida.dFdx()).max(medida.dFdy().dot(medida.dFdy())).log2().mul(0.5).clamp(0, 7) as unknown as Num;
  // Las láminas que se ven de canto serían rayas: se desvanecen.
  const cara = positionView.dFdx().cross(positionView.dFdy()).normalize().dot(positionViewDirection).abs() as unknown as Num;
  const alfa = lee.a.mul(nivel.mul(uniform(llena)).add(1)).clamp().mul(smoothstep(0.06, 0.32, cara));
  const { x: luz, y: tono } = datos();
  const matiz = mix(tinte(tonos[0]), tinte(tonos[1]), tono.mul(tono)).mul(mx_noise_float(positionWorld.mul(0.35)).mul(0.16).add(1));
  material.colorNode = vec4(lee.rgb.mul(matiz).mul(luz.mul(0.45).add(0.55)), alfa);
  material.aoNode = luz;
  // Bajo la copa todo es luz que ha atravesado otras hojas: sin ella, la sombra saldría negra.
  const haciaSol = positionWorld.sub(cameraPosition).normalize().dot(vec3(...SOL_DIRECCION.toArray())).clamp().pow(2);
  material.emissiveNode = lee.rgb.mul(matiz).mul(vec3(0.95, 0.72, 0.2)).mul(luz.add(0.15)).mul(haciaSol.mul(0.42).add(0.2));
  // La normal ya viene suavizada de Blender: no se le da la vuelta por detrás.
  material.normalNode = normalViewGeometry;
  material.mrtNode = mrt({ normal: normalView.mul(HOJAS_NORMAL) });
  material.positionNode = viento(mece, tiembla);
  return material;
}

function cortezaDe(original: THREE.MeshStandardMaterial, cielo: THREE.Texture, fuerza: number) {
  const material = new THREE.MeshStandardNodeMaterial();
  THREE.MeshStandardMaterial.prototype.copy.call(material, original);
  material.name = original.name;
  material.vertexColors = false; // El color guarda otra cosa.
  material.envMap = cielo;
  material.envMapIntensity = fuerza;
  if (material.map) material.map.anisotropy = 8;
  const { x: luz } = datos();
  material.colorNode = materialColor.mul(luz.mul(0.5).add(0.5)).mul(mx_noise_float(positionWorld.mul(1.7)).mul(0.22).add(1));
  material.aoNode = luz;
  // Lo que rebota del suelo soleado, más cuanto más abajo.
  material.emissiveNode = materialColor.mul(vec3(0.34, 0.23, 0.13)).mul(luz.mul(0.7).add(0.3)).mul(positionWorld.y.mul(-0.12).exp());
  material.positionNode = viento(0, 0);
  return material;
}

/** Desde esta distancia se dibuja la versión sencilla. */
const LEJOS = 42;
const VARIANTES = [0, 1];

/** Los árboles, cada uno en su sitio de src/plano.ts, y los del campo. */
export async function plantarArboles(cielo: THREE.Texture, fuerza: number) {
  const [vivero, dibujo] = await Promise.all([cargarModelo('arboles.glb'), cargarTextura('hojas.webp', 'color-transparente')]);
  dibujo.flipY = false;
  dibujo.colorSpace = THREE.SRGBColorSpace;
  dibujo.anisotropy = 4;
  const cortezas = new Map<string, THREE.Material>();
  for (const especie of Object.keys(FOLLAJE) as Especie[]) {
    const hojas = hojasDe(especie, dibujo, cielo, fuerza);
    for (const v of VARIANTES) {
      for (const nombre of [`${especie}-${v}`, `${especie}-${v}-lejos`]) {
        vivero.scene.getObjectByName(nombre)!.traverse((o) => {
          if (!(o instanceof THREE.Mesh)) return;
          const { name } = o.material;
          if (!cortezas.has(name)) cortezas.set(name, cortezaDe(o.material, cielo, fuerza));
          o.material = o.name.endsWith('hojas') ? hojas : cortezas.get(name)!;
          o.castShadow = o.receiveShadow = true;
        });
      }
    }
  }
  const grupo = new THREE.Group();
  grupo.name = 'arboles';
  for (const { especie, variante, x, z, giro, talla } of arboles) {
    const arbol = new THREE.Group();
    arbol.add(...['', '-lejos'].map((cual) => vivero.scene.getObjectByName(`${especie}-${variante}${cual}`)!.clone()));
    arbol.position.set(x, terreno(x, z), z);
    arbol.rotation.y = giro;
    arbol.scale.setScalar(talla);
    grupo.add(arbol);
  }
  const lejanos = new THREE.Group();
  lejanos.name = 'arboleda';
  lejanos.add(...arboleda(vivero.scene));
  return [grupo, lejanos];
}

/** Cerca, el árbol entero; de lejos, el sencillo. */
export function podarArboles(escena: THREE.Scene, camara: THREE.Vector3) {
  for (const arbol of escena.getObjectByName('arboles')?.children ?? []) {
    const cerca = arbol.position.distanceTo(camara) < LEJOS;
    [arbol.children[0].visible, arbol.children[1].visible] = [cerca, !cerca];
  }
}

/** Corros de árboles sencillos entre los campos, hasta donde se pierden en la bruma. */
function arboleda(vivero: THREE.Object3D) {
  const azar = dado(19);
  const sitios = new Map<string, THREE.Matrix4[]>();
  const arriba = new THREE.Vector3(0, 1, 0);
  for (let corro = 0; corro < 50; corro++) {
    // Unos cierran el campo por los lados y otros están al otro lado del río o detrás del palacio.
    const donde = corro % 5;
    const lado = corro % 2 ? 1 : -1;
    const cx = donde < 2 ? lado * (CAMPO.x + 22 + azar() * 45) : (azar() * 2 - 1) * 230;
    const cz = donde < 2 ? 30 + azar() * 95 : donde < 4 ? 252 + azar() * 50 : -115 - azar() * 90;
    const especie = (['sofora', 'sauce', 'sofora', 'cipres'] as const)[Math.floor(azar() * 4)];
    for (let i = 2 + Math.floor(azar() * 5); i > 0; i--) {
      const x = cx + (azar() - 0.5) * 26;
      const z = cz + (azar() - 0.5) * 16;
      // Por zonas, para no dibujar los que quedan a la espalda.
      const zona = donde < 2 ? (lado > 0 ? 'este' : 'oeste') : donde < 4 ? (cx > 0 ? 'sureste' : 'suroeste') : 'norte';
      const nombre = `${especie}-${i % 2}-lejos/${zona}`;
      const matriz = new THREE.Matrix4().compose(
        new THREE.Vector3(x, terreno(x, z) - 0.1, z),
        new THREE.Quaternion().setFromAxisAngle(arriba, azar() * 7),
        new THREE.Vector3().setScalar(0.7 + azar() * 0.5),
      );
      sitios.set(nombre, [...(sitios.get(nombre) ?? []), matriz]);
    }
  }
  const mallas: THREE.InstancedMesh[] = [];
  for (const [nombre, matrices] of sitios) {
    vivero.getObjectByName(nombre.split('/')[0])!.traverse((o) => {
      if (!(o instanceof THREE.Mesh)) return;
      const malla = new THREE.InstancedMesh(o.geometry, o.material, matrices.length);
      matrices.forEach((m, i) => malla.setMatrixAt(i, m));
      malla.computeBoundingSphere();
      malla.receiveShadow = true;
      mallas.push(malla);
    });
  }
  return mallas;
}
