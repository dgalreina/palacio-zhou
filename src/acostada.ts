import * as THREE from 'three/webgpu';
import { alcanzar, type Brazo } from './alcance';
import { guardarCaida, leerCaida, piezasDe, type Caida } from './sentada';

// Yun en su cama: se sienta en el borde, apoya la mano y se deja caer de lado hacia la almohada mientras sube las piernas, todo de una vez: queda boca arriba, con la cabeza en el almohadón.
// La falda cayó de las dos maneras (blender/acostada.py). Entre una y otra va recta: es la tumbada, girada por la cadera, y se pasa por varios
// pasos intermedios. No la llevan los huesos de las piernas: parte de la tela cuelga de la cadera y del ruedo, y se hundía en la cama.

/** Medidas desde donde está de pie, mirando a la habitación: las de blender/acostada.py. La cadera, de pie, sentada y tumbada. */
const DE_PIE = new THREE.Vector3(0, 0.894, 0.018);
const BORDE = new THREE.Vector3(0, 0.518, -0.57);
const TUMBADA = new THREE.Vector3(0, 0.578, -1.04);
/** Lo que doblan la cadera y la rodilla en el borde, en grados. */
const DOBLA = 84;
/** Lo que lleva las piernas por encima de la cama al pasarlas, ya rectas, y lo que se inclina hacia delante al sentarse y al levantarse. */
const ALZA = 13;
const SE_INCLINA = 26;
/** Lo que se ladea cada hueso hacia la almohada a medio camino: el tronco va por delante y la cabeza se resiste. */
const LADEA: Record<string, number> = { Spine: 5, Spine1: 6, Spine2: 5, Neck: -7, Head: -9 };
/** Lo que dobla cada hueso hacia delante a medio recostarse y ya tumbada: la cabeza la sube el almohadón. */
const ENCORVA: Record<string, readonly [number, number]> = { Spine: [8, 0], Spine1: [8, 3], Spine2: [6, 5], Neck: [2, 13], Head: [0, 10] };
/** La muñeca izquierda, vista desde el modelo: sobre el muslo, sentada, y junto a la cadera, tumbada. Y lo que se separa de la colcha. */
const EN_EL_MUSLO = new THREE.Vector3(0.125, 0.995, 0.225);
const AL_LADO = new THREE.Vector3(0.27, 0.915, -0.035);
/** Y la otra mano mientras se echa: en el vientre, para que no se quede en el aire. */
const EN_EL_VIENTRE = new THREE.Vector3(0.09, 1.03, 0.185);
/** Dónde apoya la mano derecha para echarse y para incorporarse, desde donde estaba de pie: no se mueve de ahí mientras carga con ella. */
const APOYO = new THREE.Vector3(-0.4, 0, -0.6);
const SOBRE_LA_COLCHA = 0.06;
const COLCHA = 0.455;
/** Los huesos que toca. */
const MUEVE = /(Hips|Spine\d?|Neck|Head|(Left|Right)(UpLeg|Leg|Arm|ForeArm|Hand))$/;
/** El número más grande de yun-cama.bin, en metros. */
const TOPE = 1.5;
/** Los pasos de sentada a tumbada: lo que doblan la cadera y la rodilla. El primero es la caída del borde y el último, la tumbada tal cual. */
const PASOS = [[DOBLA, DOBLA], [80, 42], [73, 0], [50, 0], [25, 0], [0, 0]] as const;
const RECTAS = 2;
/** La rodilla, de pie. */
const RODILLA = new THREE.Vector3(0, 0.485, 0.028);
const { clamp, degToRad, lerp, radToDeg, smootherstep, smoothstep } = THREE.MathUtils;
const DE_LADO = new THREE.Vector3(1, 0, 0);
const DE_FRENTE = new THREE.Vector3(0, 0, 1);
/** De mirar a la habitación a boca arriba con la cabeza en la almohada: por el camino más corto, que es echarse de lado y hacia atrás a la vez. */
const ECHADA = new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(0, 1, 0), Math.PI / 2).multiply(new THREE.Quaternion().setFromAxisAngle(DE_LADO, -Math.PI / 2));

/** La falda tumbada con las piernas dobladas: gira lo que hay de la cadera para abajo y, de la rodilla para abajo, lo contrario. */
function doblar({ sitios, normales }: Caida, cadera: number, rodilla: number): Caida {
  const caida = { sitios: sitios.slice(), normales: normales.slice() };
  for (let i = 0; i < sitios.length; i += 3) {
    const alto = sitios[i + 1]!;
    for (const [eje, grados, desde, hasta] of [[RODILLA, -rodilla, 0.09, -0.09], [DE_PIE, cadera, 0.06, -0.12]] as const) {
      const a = degToRad(grados) * (1 - smoothstep(alto - eje.y, hasta, desde));
      const [sen, cos] = [Math.sin(a), Math.cos(a)];
      for (const [v, y0, z0] of [[caida.sitios, eje.y, eje.z], [caida.normales, 0, 0]] as const) {
        const [y, z] = [v[i + 1]! - y0, v[i + 2]! - z0];
        v[i + 1] = y0 + y * cos + z * sen;
        v[i + 2] = z0 - y * sen + z * cos;
      }
    }
  }
  return caida;
}

export class Acostada {
  private readonly huesos = new Map<string, { hueso: THREE.Object3D; giro: THREE.Quaternion }>();
  /** Una por paso. */
  private readonly formas: { cuanto: number[]; cual: number }[][];
  private readonly brazos: Brazo[];
  private readonly suyos = new Map<THREE.Object3D, THREE.Quaternion>();
  private readonly giro = new THREE.Quaternion();
  private readonly punto = new THREE.Vector3();

  /** Con ella derecha, como al vestirse. */
  constructor(
    private readonly modelo: THREE.Object3D,
    datos: ArrayBuffer,
  ) {
    modelo.traverse((o) => {
      if (o instanceof THREE.Bone) this.huesos.set(o.name.replace(/^mixamorig:?/, ''), { hueso: o, giro: o.quaternion.clone() });
    });
    const h = (nombre: string) => this.huesos.get(nombre)!.hueso;
    this.brazos = ([['Left', 1], ['Right', -1]] as const).map(([l, s]) => ({ s, brazo: h(`${l}Arm`), antebrazo: h(`${l}ForeArm`), mano: h(`${l}Hand`), medio: h(`${l}HandMiddle1`), indice: h(`${l}HandIndex1`), menique: h(`${l}HandPinky1`) }));
    const mitad = datos.byteLength / 2;
    const piezas = piezasDe(modelo);
    this.piernas(1, DOBLA, DOBLA);
    const borde = leerCaida(piezas, datos.slice(0, mitad), TOPE, new THREE.Vector3().subVectors(BORDE, DE_PIE));
    const tumbada = leerCaida(piezas, datos.slice(mitad), TOPE);
    this.formas = PASOS.map(([cadera, rodilla], i) => guardarCaida(modelo, piezas, i ? doblar(tumbada, cadera, rodilla) : borde));
    this.piernas(1, 0, 0);
  }

  /** Lleva las piernas (con `k`, de la animación a esto) a doblar esos grados por la cadera y por la rodilla. */
  private piernas(k: number, cadera: number, rodilla: number) {
    const { hueso, giro } = this.huesos.get('Hips')!;
    hueso.quaternion.slerp(giro, k);
    for (const lado of ['Left', 'Right']) {
      for (const [nombre, grados] of [[`${lado}UpLeg`, -cadera], [`${lado}Leg`, rodilla]] as const) {
        const h = this.huesos.get(nombre)!;
        h.hueso.quaternion.slerp(h.giro, k);
        this.girar(h.hueso, grados);
      }
    }
    this.modelo.updateWorldMatrix(true, true);
  }

  /** Gira un hueso alrededor de un eje de ella: si no se dice otro, el que va de lado a lado. */
  private girar(hueso: THREE.Object3D, grados: number, eje = DE_LADO) {
    this.modelo.updateWorldMatrix(true, true);
    this.punto.copy(eje).transformDirection(this.modelo.matrixWorld).applyQuaternion(hueso.parent!.getWorldQuaternion(this.giro).invert());
    hueso.quaternion.premultiply(this.giro.setFromAxisAngle(this.punto, degToRad(grados)));
  }

  /** Antes de la animación, que solo escribe lo que cambia: le devuelve los huesos como los dejó. */
  retirar() {
    for (const [hueso, giro] of this.suyos) hueso.quaternion.copy(giro);
    this.suyos.clear();
  }

  /** Después de la animación. `sienta`: de 0, de pie, a 1, en el borde; `tumba`: de ahí a 1, tumbada. */
  aplicar(sienta: number, tumba: number) {
    // Todo a la vez, sin paradas; pero las rodillas acaban de estirarse antes de que las piernas lleguen a la cama: dobladas, pasaban por dentro.
    const echa = smoothstep(1 - (1 - tumba) ** 1.25, 0.04, 1);
    const estira = smoothstep(tumba, 0, 0.42);
    const reposa = smootherstep(tumba, 0.5, 1);
    const enMedio = Math.sin(Math.PI * echa);
    const { modelo, punto } = this;
    modelo.position.set(0, 0, 0);
    modelo.quaternion.identity().slerp(ECHADA, echa);
    // Lo que dobla la cadera para que las piernas vayan `ALZA` por encima de la cama, esté ella como esté: de ahí, entre qué dos pasos va la falda.
    const arriba = this.eje.set(0, 1, 0).applyQuaternion(modelo.quaternion).y;
    const frente = this.eje.copy(DE_FRENTE).applyQuaternion(modelo.quaternion).y;
    const alza = Math.sin(degToRad(ALZA * (1 - smootherstep(tumba, 0.45, 0.9)))) / Math.hypot(arriba, frente);
    const dobla = clamp(radToDeg(Math.atan2(arriba, frente) + Math.asin(clamp(alza, -1, 1))), 0, PASOS[RECTAS]![0]);
    let recta = RECTAS;
    while (recta < PASOS.length - 2 && PASOS[recta + 1]![0] >= dobla) recta++;
    recta += (PASOS[recta]![0] - dobla) / (PASOS[recta]![0] - PASOS[recta + 1]![0]);
    const va = RECTAS * estira;
    this.formas.forEach((forma, i) => {
      const peso = i < RECTAS ? Math.max(0, 1 - Math.abs(va - i)) : Math.max(0, va - 1) * Math.max(0, 1 - Math.abs(recta - i));
      for (const { cuanto, cual } of forma) cuanto[cual] = sienta * peso;
    });
    modelo.position.set(0, 0, 0);
    modelo.quaternion.identity();
    if (sienta <= 0) return;
    for (const { hueso } of this.huesos.values()) if (MUEVE.test(hueso.name)) this.suyos.set(hueso, hueso.quaternion.clone());
    const doblado = DOBLA * sienta;
    this.piernas(sienta, doblado, doblado); // Ya sentada no se mueven: la falda lo lleva todo.
    for (const [nombre, [medio, final]] of Object.entries(ENCORVA)) {
      const alSentarse = nombre.startsWith('Spine') ? (SE_INCLINA / 3) * Math.sin(Math.PI * sienta) : 0;
      this.girar(this.huesos.get(nombre)!.hueso, alSentarse + medio * enMedio + final * reposa);
      this.girar(this.huesos.get(nombre)!.hueso, LADEA[nombre]! * enMedio, DE_FRENTE);
    }
    // Los pies no se mueven del sitio: la cadera va por donde la deja la pierna al doblarse.
    const a = degToRad(doblado);
    const llega = degToRad(DOBLA);
    punto.set(0, lerp(DE_PIE.y, BORDE.y, (1 - Math.cos(a)) / (1 - Math.cos(llega))), lerp(DE_PIE.z, BORDE.z, Math.sin(a) / Math.sin(llega)));
    punto.y = lerp(punto.y, TUMBADA.y, echa);
    punto.z = lerp(punto.z, TUMBADA.z, echa);
    modelo.quaternion.identity().slerp(ECHADA, echa);
    modelo.position.copy(punto).sub(this.eje.copy(DE_PIE).applyQuaternion(modelo.quaternion));
    modelo.updateWorldMatrix(true, true);
    this.bajarBrazos(smootherstep(sienta, 0.1, 1), tumba);
  }

  /** Las manos, de recogidas delante a los muslos, y de ahí a los lados, apoyadas en la cama. */
  private bajarBrazos(k: number, tumba: number) {
    const { modelo } = this;
    const suelo = modelo.parent!.getWorldPosition(this.punto).y + COLCHA + SOBRE_LA_COLCHA;
    const apoyo = modelo.parent!.localToWorld(APOYO.clone()).setY(suelo);
    const vientre = smootherstep(tumba, 0.05, 0.45);
    const carga = smootherstep(tumba, 0, 0.2) * (1 - smootherstep(tumba, 0.6, 0.98));
    const gira = modelo.getWorldQuaternion(new THREE.Quaternion());
    const hacia = (x: number, y: number, z: number) => new THREE.Vector3(x, y, z).normalize().applyQuaternion(gira);
    for (const que of this.brazos) {
      const { s } = que;
      const sube = s > 0 ? smootherstep(tumba, 0.55, 1) : smootherstep(tumba, 0, 0.3);
      // Del muslo al lado, por fuera y por encima: en línea recta la mano cruzaba la falda.
      const rodea = Math.sin(Math.PI * sube);
      const meta = modelo.localToWorld(EN_EL_MUSLO.clone().lerp(EN_EL_VIENTRE, s > 0 ? vientre : 0).lerp(AL_LADO, sube).add(this.eje.set(0.09 * rodea, 0.05 * rodea, 0)).multiply(this.eje.set(s, 1, 1)));
      if (s < 0) meta.lerp(apoyo, carga);
      if (sube > 0) meta.y = Math.max(meta.y, suelo);
      const [dedos, pulgar] = [hacia((s > 0 ? lerp(-0.25, -0.9, vientre) : 0.25) * (1 - sube), -0.25 - 0.75 * sube, (1 - sube) * (s > 0 ? 1 - 0.9 * vientre : 1)), hacia(-s * (s > 0 ? 1 - vientre * (1 - sube) : 1), s > 0 ? vientre * (1 - sube) : 0, 0.35 * sube)];
      alcanzar(que, k, meta, hacia(0.8 * s, 0, -0.6), dedos, pulgar);
    }
  }

  private readonly eje = new THREE.Vector3();
}
