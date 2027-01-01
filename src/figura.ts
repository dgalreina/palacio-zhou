import * as THREE from 'three/webgpu';
import { uniform, float, attribute, cameraPosition, faceDirection, mix, modelWorldMatrix, modelWorldMatrixInverse, mrt, normalMap, normalView, normalViewGeometry, normalWorldGeometry, positionGeometry, positionLocal, positionView, positionViewDirection, positionWorld, smoothstep, step, texture, uv, vec2, vec3, vec4 } from 'three/tsl';
import { con, HOJAS_NORMAL } from './acabado';
import { arrugar } from './arrugas';
import type { Ambiente } from './luz';
import { MaterialPelo, MaterialPiel } from './vivo';

const DISTANCIA_PUNTAS = 5;
/** El pelo de ella y el de Shen es casi negro: ver `hebras` y `lustre` en vivo.ts. */
const HEBRAS_NEGRO = 24;
const LUSTRE_NEGRO = 0.55;
/** El de ella, menos: al sol, el reflejo blanco pesaba más que su color y salía a franjas grises. */
const LUSTRE_YUN = 0.26;
/** Y el de él, castaño oscuro. */
const HEBRAS_CASTANO = 7;
/** El color que gana, por dentro, el pelo castaño que cuelga: algo más claro y cálido. */
const TRASLUZ = [1.75, 1.42, 1.2] as const;
/** El tono de esas tiras de dentro y lo que les llega del sol, que la cabeza y el cuello tapan en parte. */
const TINTE_DENTRO = 1.3;
const SOL_DENTRO = 0.6;
/** Más lejos basta el pelo liso que hay debajo de los mechones. */
const DISTANCIA_MECHONES = 14;
/** Repeticiones de la trama en la textura de la ropa: hilos de medio milímetro. */
const TRAMA_REPITE = 170;
/** Lo mismo en las telas de la protagonista, que se repiten: cuántas veces cabe la trama en cada una. */
const TRAMA_TELAS: Record<string, readonly [number, number]> = { ropa: [TRAMA_REPITE, TRAMA_REPITE], seda: [80, 80], falda: [80, 80], lazo: [80, 80], brocado: [70, 50], manto: [110, 110], tunica: [42, 42], rombos: [30, 30], nubes: [41, 178] };
const TRAMA_FUERZA = 0.55;
let trama: THREE.DataTexture | undefined;
/** Repeticiones de los poros en la textura de la piel: uno cada medio milímetro. */
const POROS_REPITE = 34;
const POROS_FUERZA = 0.13;
let poros: THREE.DataTexture | undefined;

/** Relieve de un tejido liso: hilos que pasan por encima y por debajo, uno sí y otro no. */
function crearTrama() {
  const lado = 64;
  const hilos = 8;
  const altura = (x: number, y: number) => {
    const u = ((x + lado) % lado) / lado * hilos;
    const v = ((y + lado) % lado) / lado * hilos;
    const encima = (Math.floor(u) + Math.floor(v)) % 2 === 0;
    const [ancho, largo] = encima ? [u % 1, v % 1] : [v % 1, u % 1];
    return Math.sqrt(Math.max(1 - (2 * ancho - 1) ** 2, 0)) * (0.55 + 0.45 * Math.sin(Math.PI * largo));
  };
  const datos = new Uint8Array(lado * lado * 4);
  for (let y = 0; y < lado; y++) {
    for (let x = 0; x < lado; x++) {
      const n = new THREE.Vector3(altura(x - 1, y) - altura(x + 1, y), altura(x, y - 1) - altura(x, y + 1), 1).normalize();
      datos.set([n.x, n.y, n.z, 1].map((c) => Math.round((c * 0.5 + 0.5) * 255)), (y * lado + x) * 4);
    }
  }
  return repetida(datos, lado);
}

function repetida(datos: Uint8Array, lado: number) {
  const textura = new THREE.DataTexture(datos, lado, lado);
  textura.wrapS = textura.wrapT = THREE.RepeatWrapping;
  textura.magFilter = THREE.LinearFilter;
  textura.minFilter = THREE.LinearMipmapLinearFilter;
  textura.generateMipmaps = true;
  textura.anisotropy = 4;
  textura.needsUpdate = true;
  return textura;
}

/** Relieve de la piel: poros repartidos sin orden. En rojo y verde, la inclinación; en azul, lo hondo. */
function crearPoros() {
  const lado = 256;
  const celdas = 16;
  const azar = (a: number, b: number, c: number) => {
    const s = Math.sin(a * 127.1 + b * 311.7 + c * 74.7) * 43758.5453;
    return s - Math.floor(s);
  };
  const hondo = new Float32Array(lado * lado);
  for (let y = 0; y < lado; y++) {
    for (let x = 0; x < lado; x++) {
      const u = (x / lado) * celdas;
      const v = (y / lado) * celdas;
      let suma = 0;
      for (let j = Math.floor(v) - 1; j <= Math.floor(v) + 1; j++) {
        for (let i = Math.floor(u) - 1; i <= Math.floor(u) + 1; i++) {
          const a = (i + celdas) % celdas;
          const b = (j + celdas) % celdas;
          const d = Math.hypot(u - i - azar(a, b, 1), v - j - azar(a, b, 2));
          const ancho = 0.16 + 0.12 * azar(a, b, 3);
          suma = Math.max(suma, (0.35 + 0.65 * azar(a, b, 4)) * Math.exp(-((d / ancho) ** 2)));
        }
      }
      hondo[y * lado + x] = suma;
    }
  }
  const en = (x: number, y: number) => hondo[((y + lado) % lado) * lado + ((x + lado) % lado)];
  const datos = new Uint8Array(lado * lado * 4);
  for (let y = 0; y < lado; y++) {
    for (let x = 0; x < lado; x++) {
      const inclina = [en(x + 1, y) - en(x - 1, y), en(x, y + 1) - en(x, y - 1)].map((d) => Math.round((d + 0.5) * 255));
      datos.set([...inclina, Math.round(en(x, y) * 255), 255], (y * lado + x) * 4);
    }
  }
  return repetida(datos, lado);
}

/** El pelo de Shen de lejos, con sus canas ya mezcladas. */
const CANAS_LEJOS = 0.066;
/** La cara de Shen, de años al sol: arrugas más hondas y casi sin brillo. */
const CURTIDA = /^funcionario/;

/** La de los porteadores: mate, de estar al aire y sin afeites. */
const CAMPESINA = /^(douzi|shitou)/;

/** La ropa negra de Shen y la de los porteadores, oscura y mate: en ellas se nota cualquier brillo suelto. */
const OSCURAS = /^(sayo|meandros|musgo|cosas|canamo)$/;

/** Las telas de Dan, que llevan trama y tienen el mismo defecto. */
const DEL_PRINCIPE = /^(rombos|nubes|granate)$/;

/** Poros finos sobre la piel, que solo se ven de cerca: en los labios no hay. */
function darPoros(piel: MaterialPiel, seca: number) {
  poros ??= crearPoros();
  const color = texture(piel.map!);
  const poro = texture(poros, uv().mul(POROS_REPITE));
  const enPiel = smoothstep(0.18, 0.42, color.g.div(color.r.add(0.001)));
  const relieve = texture(piel.normalMap!).xyz.mul(2).sub(1);
  const suma = vec3(relieve.xy.add(poro.xy.sub(0.5).mul(2 * POROS_FUERZA).mul(enPiel)), relieve.z).normalize();
  piel.normalNode = normalMap(suma.mul(0.5).add(0.5), vec2(piel.normalScale.x, piel.normalScale.y));
  piel.colorNode = color.mul(poro.b.mul(enPiel).mul(0.07).oneMinus());
  piel.roughnessNode = texture(piel.roughnessMap!).g.mul(piel.roughness).add(poro.b.mul(enPiel).mul(0.12)).add(enPiel.mul(uniform(seca)));
}

/** Suma la trama del tejido, que solo se ve de cerca, al relieve de los pliegues. */
function tejer(material: THREE.MeshStandardMaterial) {
  trama ??= crearTrama();
  const tejido = new THREE.MeshStandardNodeMaterial();
  THREE.MeshStandardMaterial.prototype.copy.call(tejido, material);
  tejido.name = material.name;
  const pliegues = texture(material.normalMap!).xyz.mul(2).sub(1);
  const hilos = texture(trama, uv().mul(uniform(new THREE.Vector2(...TRAMA_TELAS[material.name]!)))).xyz.mul(2).sub(1);
  const suma = vec3(pliegues.xy.add(hilos.xy.mul(TRAMA_FUERZA)), pliegues.z).normalize();
  tejido.normalNode = normalMap(suma.mul(0.5).add(0.5), vec2(material.normalScale.x, material.normalScale.y));
  return tejido;
}

/** Lo que tapa la gasa vista de frente, en la cintura y en el bajo, y lo que suma cuando se ve de canto. */
const GASA = { cintura: 0.07, bajo: 0.3, canto: 0.5 } as const;

/** La gasa: arriba deja ver la seda roja de debajo, y hacia el bajo y en los bordes se va poniendo blanca. */
function velar(gasa: THREE.MeshStandardNodeMaterial) {
  const baja = smoothstep(0.98, 0.1, positionGeometry.y);
  const canto = normalView.dot(positionViewDirection).abs().oneMinus();
  gasa.opacityNode = mix(GASA.cintura, GASA.bajo, baja).add(canto.pow(2.5).mul(mix(GASA.canto * 0.4, GASA.canto, baja)));
  gasa.transparent = true;
  gasa.depthWrite = false;
  // No deja su relieve para las sombras de contacto: con la profundidad de la falda de detrás saldrían manchas negras.
  gasa.mrtNode = mrt({ normal: vec4(0) });
}

/** Lo que se retira de la cámara cada capa de la falda, en metros: lo que la roza (mangas, manos, joyas) queda siempre por encima. */
const DETRAS: Record<string, number> = { falda: 0.045, gasa: 0.034, hilo: 0.0325, lazo: 0.025 };
/** Lo que se retiran de más las de Mi Ying: su sarta de jades es rígida y, al adelantar la pierna, la falda y el cabo se la comían por un lado. */
const SARTA = 0.03;
/** Sentada, estos metros menos: tanto metería la falda en el suelo y en el cojín. */
const RETIRA = uniform(0);
const RETIRA_SENTADA = 0.032;
/** El bajo tapa los zapatos desde aquí: por encima no se dibujan, que al levantar el talón atravesarían la tela. */
const ALTO_ZAPATO = 0.065;
/** Con el pie en el aire no se dibuja nada: quedaba una rodaja de suela flotando. Alturas del tobillo y de la punta, en metros. */
const TOBILLO_ALTO = [0.13, 0.17] as const;
const PUNTA_ALTA = [0.095, 0.125] as const;

/** La cama frena la ropa: lo que baje de la colcha, o de la manta de los pies, se queda posado encima. De 0 a 1, si está en ella; y sus medidas. */
export const FRENA = uniform(0);
const COLCHA = { x0: uniform(0), x1: uniform(0), z0: uniform(0), z1: uniform(0), y: uniform(0) };
export function ponerCama(x0: number, x1: number, z0: number, z1: number, y: number) {
  for (const [n, v] of Object.entries({ x0, x1, z0, z1, y })) COLCHA[n as keyof typeof COLCHA].value = v;
}
/** Lo que asoma cada capa sobre la colcha: aplastadas, la de encima sigue encima. */
const POSA: Record<string, number> = { falda: 0.012, gasa: 0.017, hilo: 0.0175, lazo: 0.021, seda: 0.016, brocado: 0.02 };
/** Desde la cabecera, dónde empieza y acaba la manta doblada, y lo que abulta (blender/acostada.py). */
const MANTA = [1.66, 1.7, 2.09, 2.13] as const;
const MANTA_ALTO = 0.037;

function frenar(material: THREE.MeshStandardNodeMaterial) {
  const p = (material.positionNode ?? positionLocal) as typeof positionLocal;
  const w = modelWorldMatrix.mul(vec4(p, 1)).xyz;
  const d = w.x.sub(COLCHA.x0);
  const manta = smoothstep(MANTA[0], MANTA[1], d).sub(smoothstep(MANTA[2], MANTA[3], d)).mul(MANTA_ALTO);
  const encima = step(COLCHA.x0, w.x).mul(step(w.x, COLCHA.x1)).mul(step(COLCHA.z0, w.z)).mul(step(w.z, COLCHA.z1));
  const hundido = COLCHA.y.add(manta).add(uniform(POSA[material.name]!)).sub(w.y).max(0);
  // Junto al filo, lo que está muy por debajo es lo que cuelga por delante: subirlo dejaba un jirón encima de la cama.
  const cuelga = smoothstep(0.16, 0.24, COLCHA.z1.sub(w.z)).oneMinus().mul(smoothstep(0.07, 0.14, hundido));
  const falta = hundido.mul(encima).mul(cuelga.oneMinus()).mul(FRENA);
  material.positionNode = p.add(modelWorldMatrixInverse.mul(vec4(0, falta, 0, 0)).xyz);
}

/** Aleja la tela a lo largo de la mirada: se ve en el mismo sitio y solo cambia quién tapa a quién. */
function retirar(material: THREE.MeshStandardNodeMaterial, metros: number) {
  const ojo = modelWorldMatrixInverse.mul(vec4(cameraPosition, 1)).xyz;
  // Los cabos nacen encima de la faja: solo se retiran al dejarla atrás.
  const cuanto = mix(1, smoothstep(1.07, 0.98, positionGeometry.y), uniform(material.name === 'lazo' ? 1 : 0)).mul(uniform(metros).sub(RETIRA).max(0));
  material.positionNode = positionLocal.add(positionLocal.sub(ojo).normalize().mul(cuanto));
}

/** Las costuras y el dobladillo de la gasa: igual de ligeros, pero más blancos. */
function hilvanar(hilo: THREE.MeshStandardNodeMaterial) {
  hilo.opacity = 0.7;
  hilo.side = THREE.BackSide; // La cara de fuera (viene del revés): por la otra no le da la luz y salía como un trazo de lápiz.
  hilo.transparent = true;
  hilo.depthWrite = false;
  hilo.mrtNode = mrt({ normal: vec4(0) });
}

function ennegrecer(pelo: MaterialPelo) {
  pelo.hebras = HEBRAS_NEGRO;
  pelo.lustre = LUSTRE_NEGRO;
}

/**
 * Las tiras de pelo vistas por detrás cogerían la luz del lado contrario y saldrían
 * manchas de otro tono: su luz es la de la melena, vuelta hacia la cámara.
 */
function peinar(material: THREE.MeshStandardMaterial, negro: boolean, canoso: boolean) {
  const pelo = con('pelo') ? new MaterialPelo() : new THREE.MeshStandardNodeMaterial();
  THREE.MeshStandardMaterial.prototype.copy.call(pelo, material);
  pelo.name = material.name;
  if (pelo instanceof MaterialPelo) {
    if (negro) {
      ennegrecer(pelo);
      if (!canoso) pelo.lustre = LUSTRE_YUN;
    } else {
      // Como lo peinado (`pelo-capa`): si no, la coleta salía rubia al sol y negra a la sombra.
      pelo.hebras = HEBRAS_CASTANO;
      pelo.lustre = 0.45;
      pelo.vuelta = 0.22;
    }
  }
  const normal = normalMap(texture(material.normalMap!), vec2(material.normalScale.x, material.normalScale.y)).mul(faceDirection);
  pelo.normalNode = vec3(normal.xy, normal.z.abs());
  if (!negro && material.map) {
    // Vista de frente, de la coleta se ve la cara de dentro, a la sombra de la cabeza: el pelo claro deja pasar algo de luz, y sin ella salía negra.
    const dentro = smoothstep(0.25, -0.35, normalViewGeometry.z);
    const mapa = texture(material.map);
    pelo.vertexColors = false;
    // Y las tiras de dentro se igualan de tono: donde se cruzan se veía el corte, y al sol parecían tablones.
    const tinte = mix(attribute<'vec4'>('color').rgb, vec3(TINTE_DENTRO), dentro.mul(0.85));
    const dibujo = mix(mapa.rgb, texture(material.map).bias(float(3)).rgb, dentro.mul(0.35));
    const aclara = mix(vec3(1), vec3(...TRASLUZ), dentro);
    pelo.colorNode = vec4(dibujo.mul(tinte).mul(aclara), mapa.a);
    if (pelo instanceof MaterialPelo) pelo.alSol = vec3(mix(float(1), float(SOL_DENTRO), dentro)).div(aclara);
    pelo.mrtNode = mrt({ normal: normalView.mul(HOJAS_NORMAL) }); // Entre tira y tira, la sombra de contacto hacía manchas.
  }
  if (negro && material.map) {
    // Una cana es más fina que un píxel: de lejos saldría a puntitos blancos y se funde en el tono medio del pelo.
    const lejos = smoothstep(1, 2.4, positionView.z.negate()).mul(uniform(canoso ? 0.93 : 0));
    const mapa = texture(material.map);
    pelo.vertexColors = false;
    pelo.colorNode = vec4(mapa.rgb.mul(mix(attribute<'vec4'>('color').rgb, vec3(CANAS_LEJOS), lejos)), mapa.a);
  }
  return pelo;
}

/**
 * A contraluz, el sol roza el filo de cada pliegue en una franja más fina que un píxel, que salía como una raya clara
 * a trazos: ahí la tela se vuelve hacia la cámara y ya no lo coge.
 */
function apagarCanto(tela: THREE.MeshStandardNodeMaterial, tejida?: THREE.Node<'vec3'>) {
  const normal = tejida ? tejida : tela.normalMap
    ? normalMap(texture(tela.normalMap), vec2(tela.normalScale.x, tela.normalScale.y))
    : normalViewGeometry.mul(faceDirection);
  const canto = smoothstep(0.4, 0.05, normal.dot(positionViewDirection));
  tela.normalNode = normal.add(positionViewDirection.mul(canto.mul(1.5))).normalize();
}

/** El mismo material, pero en su versión programable, que admite la luz del sitio. */
function programable(material: THREE.MeshStandardMaterial, maquillada: boolean, negro: boolean) {
  if (material instanceof THREE.MeshStandardNodeMaterial) return material;
  const nuevo =
    /body$/.test(material.name) && con('piel')
      ? new MaterialPiel()
      : /^pelo/.test(material.name) && con('pelo')
        ? new MaterialPelo()
        : maquillada && material.name === 'ojo'
          ? new THREE.MeshPhysicalNodeMaterial()
          : new THREE.MeshStandardNodeMaterial();
  THREE.MeshStandardMaterial.prototype.copy.call(nuevo, material);
  nuevo.name = material.name;
  if (negro && nuevo instanceof MaterialPelo) {
    ennegrecer(nuevo);
    if (maquillada) nuevo.lustre = LUSTRE_YUN;
  }
  // Junto a la patilla, que va pintada en la piel, al sol salía rubio, y seguía claro donde la piel ya está en sombra.
  else if (material.name === 'pelo-capa' && nuevo instanceof MaterialPelo) {
    nuevo.lustre = 0.3;
    nuevo.vuelta = 0.15;
  }
  let seca = 0;
  if (nuevo instanceof MaterialPiel) {
    nuevo.empolvada = maquillada;
    if (CURTIDA.test(nuevo.name)) {
      nuevo.grasa = 0.3;
      nuevo.normalScale.multiplyScalar(1.5);
      seca = 0.14;
    }
    if (/^(principe|yun|miying)/.test(nuevo.name)) nuevo.grasa = 0.55; // Con el brillo entero salía gris y de cera.
    if (CAMPESINA.test(nuevo.name)) {
      nuevo.grasa = 0.4;
      seca = 0.1;
    }
    if (nuevo.map && nuevo.normalMap && nuevo.roughnessMap) darPoros(nuevo, seca);
  }
  // Junto a una tela oscura, el lino saldría manchado: su sombra de contacto ya va calculada en él.
  if (material.name === 'panuelo') nuevo.mrtNode = mrt({ normal: normalView.mul(HOJAS_NORMAL + 0.1) });
  if (OSCURAS.test(material.name)) apagarCanto(nuevo);
  if (material.name === 'gasa') velar(nuevo);
  if (material.name === 'hilo') hilvanar(nuevo);
  if (material.name === 'ojo') {
    // La sombra se mira un poco por delante del ojo: si no, el párpado lo corta a franjas.
    nuevo.receivedShadowPositionNode = positionWorld.add(normalWorldGeometry.mul(0.03));
    // De lejos, el blanco y los reflejos se comían el iris y la mirada salía clara.
    if (nuevo instanceof THREE.MeshPhysicalNodeMaterial && nuevo.map) {
      const lejos = smoothstep(1.8, 4.5, positionWorld.distance(cameraPosition));
      nuevo.colorNode = texture(nuevo.map).mul(mix(1, 0.7, lejos));
      nuevo.specularIntensityNode = mix(0.75, 0.1, lejos);
    }
  }
  return nuevo;
}

/** Lo que no da sombra porque no se vería: va pegado a la piel o al pelo, que ya la dan. */
const SIN_SOMBRA = /(eyelashes02|^ojo|^pelo-raiz|^raya)$/;

const sitio = new THREE.Vector3();

/** Materiales de una persona, iluminados por el sitio donde está. */
export class Figura {
  /** Pelos sueltos semitransparentes: solo se aprecian de cerca. */
  private readonly puntas: THREE.Object3D[] = [];
  private readonly mechones: THREE.Object3D[] = [];
  /** La melena del príncipe cuelga sin nada debajo: de lejos no se puede quitar. */
  private suelta = false;
  /** Hasta dónde se dibuja cada zapato de ella, izquierdo y derecho. */
  private readonly zapatos = ['Left', 'Right'].map((lado) => ({ lado, alto: uniform(ALTO_ZAPATO), tobillo: undefined as THREE.Object3D | undefined, punta: undefined as THREE.Object3D | undefined }));

  constructor(private readonly modelo: THREE.Object3D, ambiente: Ambiente, maquillada = false, pliegues?: THREE.Texture) {
    const pelo: THREE.Mesh[] = [];
    let negro = maquillada;
    modelo.traverse((o) => (negro ||= o instanceof THREE.Mesh && CURTIDA.test((o.material as THREE.Material).name)));
    let sarta = 0;
    modelo.traverse((o) => o instanceof THREE.Mesh && /^miying/.test((o.material as THREE.Material).name) && (sarta = SARTA));
    const hechos = new Map<THREE.Material, THREE.MeshStandardNodeMaterial>();
    modelo.traverse((o) => {
      o.castShadow = o.receiveShadow = true;
      // El volumen de una malla animada no se actualiza y desaparecería a ratos.
      o.frustumCulled = false;
      if (o instanceof THREE.Mesh) {
        const original = o.material as THREE.MeshStandardMaterial;
        let material = hechos.get(original);
        if (!material) {
          if (original.name in TRAMA_TELAS && original.normalMap) {
            material = tejer(original);
            const tejida = material.normalNode as THREE.Node<'vec3'>;
            if (DEL_PRINCIPE.test(material.name)) apagarCanto(material, pliegues && o.geometry.hasAttribute('uv1') && material.name !== 'granate' ? arrugar(material, tejida, pliegues) : tejida);
          } else if (original.name === 'melena' && original.normalMap) material = peinar(original, negro, negro && !maquillada);
          else material = programable(original, maquillada, negro);
          if (material.name in DETRAS) retirar(material, DETRAS[material.name]! + sarta);
          if (maquillada && material.name in POSA) frenar(material);
          if (maquillada && material.name === 'zapato') material.maskNode = positionLocal.y.lessThan(mix(this.zapatos[1]!.alto, this.zapatos[0]!.alto, step(0, positionGeometry.x)));
          material.envNode = ambiente.nodo;
          material.forceSinglePass = true; // Por delante y por detrás de una vez: si no, lo transparente se prepara y se dibuja dos.
          hechos.set(original, material);
        }
        o.material = material;
        // Es casi transparente: con sombra entera apagaría la falda que lleva debajo.
        if (/^(gasa|hilo)$/.test(material.name) || SIN_SOMBRA.test(material.name) || (maquillada && material.name === 'lazo')) o.castShadow = false; // La de los cabos, al andar, salía a motas.
        // El tupé se hacía a sí mismo una sombra de borde duro; la cabeza ya la da el cráneo que hay debajo.
        if (material.name === 'pelo-capa') {
          o.castShadow = false;
          o.geometry.computeTangents(); // Es una capa lisa: sin esto brillaba a triángulos.
        }
        if (/^(melena|pelo-capa)$/.test(o.material.name)) pelo.push(o);
        this.suelta ||= o.material.name === 'pelo-capa';
        // La textura del pelo se repite a lo ancho, pero de la punta no se pasa a la raíz.
        if (/^(pelo|melena)/.test(o.material.name) && o.material.map) {
          o.material.map.wrapT = THREE.ClampToEdgeWrapping;
          o.material.map.anisotropy = 8;
        }
      }
    });
    for (const malla of pelo) this.suavizar(malla);
    if (maquillada) for (const z of this.zapatos) modelo.traverse((o) => {
      if (o.name.endsWith(`${z.lado}Foot`)) z.tobillo = o;
      if (o.name.endsWith(`${z.lado}ToeBase`)) z.punta = o;
    });
  }

  /** Tras cada paso: esconde el zapato que va por el aire, y los dos si está sentada encima (`sentada`, de 0 a 1; sin decirlo, no se toca lo que comparten todas las faldas). `suelo`: en el borde de la cama, con los pies en el suelo, lo que ha bajado ella. */
  pisar(sentada?: number, suelo?: number) {
    if (sentada !== undefined) RETIRA.value = RETIRA_SENTADA * sentada;
    const alza = (hueso: THREE.Object3D, [de, a]: readonly [number, number]) => THREE.MathUtils.smoothstep(this.modelo.worldToLocal(hueso.getWorldPosition(sitio)).y, de, a);
    for (const { alto, tobillo, punta } of this.zapatos) {
      if (tobillo && punta) alto.value = suelo !== undefined ? suelo + ALTO_ZAPATO : (sentada ?? 0) > 0.1 ? -1 : ALTO_ZAPATO * (1 - alza(tobillo, TOBILLO_ALTO)) * (1 - alza(punta, PUNTA_ALTA));
    }
  }

  /**
   * El pelo son cientos de tiras con transparencia. Se dibuja dos veces: el
   * núcleo opaco, que sí ordena bien por profundidad, y encima las puntas finas.
   */
  private suavizar(malla: THREE.Mesh) {
    const nucleo = malla.material as THREE.MeshStandardMaterial;
    const puntas = nucleo.clone();
    Object.assign(nucleo, { transparent: false, depthWrite: true, alphaTest: nucleo.name === 'pelo-capa' ? 0.7 : 0.38, alphaToCoverage: true });
    Object.assign(puntas, { transparent: true, depthWrite: false, alphaTest: 0.02 });
    const copia = malla.clone();
    copia.material = puntas;
    copia.castShadow = false;
    copia.renderOrder = 1;
    malla.parent!.add(copia);
    this.puntas.push(copia);
    this.mechones.push(malla);
  }

  /** Quita lo que a esa distancia no se nota. */
  detallar(distancia: number) {
    for (const malla of this.puntas) malla.visible = distancia < DISTANCIA_PUNTAS;
    for (const malla of this.mechones) malla.visible = this.suelta || distancia < DISTANCIA_MECHONES;
  }
}
