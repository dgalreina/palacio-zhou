import * as THREE from 'three/webgpu';
import { attribute, positionLocal } from 'three/tsl';
import { PASEO } from './andar';
import { Empuje } from './empuje';
import { ALTO, FRENTE, LADO, type Huesos } from './huesos';

/** Metros que avanza con dos pasos, al ritmo de `PASEO`. */
const ZANCADA = 1.02;
/** Lo mismo en una escalera: un peldaño por paso, que son de 40 cm. */
const ZANCADA_ESCALERA = 0.8;
/** Parte de la zancada que cada pie pasa en el suelo. */
const PISA = 0.62;
/** Grados que levanta la punta al posar el talón, y el talón al despegar. */
const PUNTA = 15;
const TALON = 34;
/** Lo que el talón sigue subiendo nada más despegar. */
const RECOGE = 13;
/** Parte de la zancada que el cuerpo va por delante del centro de la pisada: el pie se posa cerca y se despega lejos. */
const DELANTERO = 0.045;
/** Lo que levanta el pie al pasarlo, y lo que se acercan los pies al centro, de pie y andando. */
const ALZA = 0.03;
const JUNTA = [0.022, 0.066] as const;
/** Grados que se vuelven las botas hacia dentro: están hechas con la punta hacia fuera y así andaba como un pato. */
const AL_FRENTE = 9;
/** Del tobillo, en el modelo: su altura, y lo que hay hasta el talón y hasta donde se dobla la suela. */
const [TOBILLO, ATRAS, DELANTE] = [0.067, 0.052, 0.13];
/** Cadera, rodilla y tobillo parados, vistos de lado: hacia delante y hacia arriba. */
const [CADERA, RODILLA, PIE] = [[-0.015, 0.93], [0.019, 0.499], [0.002, TOBILLO]] as const;
/** De la columna a cada cadera. */
const MEDIA = 0.111;
const MUSLO = Math.hypot(CADERA[0] - RODILLA[0], CADERA[1] - RODILLA[1]);
const CANILLA = Math.hypot(RODILLA[0] - PIE[0], RODILLA[1] - PIE[1]);
/** La pierna nunca se estira del todo. */
const LARGA = (MUSLO + CANILLA) * 0.9985;
/** Las telas que mueven las piernas, y lo que llevan colgado. */
const TELAS = /^(sayo|meandros|musgo|cosas)$/;
const { degToRad, radToDeg, damp, clamp, smoothstep } = THREE.MathUtils;
/** Lo que se inclina hacia delante un tramo de pierna que baja de `a` a `b`. */
const caida = (a: readonly [number, number], b: readonly [number, number]) => Math.atan2(b[0] - a[0], a[1] - b[1]);
const [MUSLO_RECTO, CANILLA_RECTA] = [caida(CADERA, RODILLA), caida(RODILLA, PIE)];

/** Pasos por segundo con que se recoloca sin avanzar, y desde cuántos metros fuera de sitio lo hace. */
const RECOLOCA = 0.95;
const SUELTO = 0.02;
/** Con un pie en el aire a medio pasar: así, al arrancar, ya sale andando. */
const LISTO = 0.81;

interface Pisada {
  /** Dónde queda el tobillo: hacia delante y hacia arriba. */
  z: number;
  y: number;
  /** Grados que levanta el talón; en negativo, la punta. */
  giro: number;
  enSuelo: boolean;
  /** Dónde pisa, sin contar el giro del tobillo, y cuánto lleva por el aire, de 0 a 1. */
  base: number;
  aire?: number;
}

/** La altura del suelo en un punto del palacio. */
type Suelo = (x: number, z: number) => number;
/** Cada cuánto se tantea el suelo bajo la suela, y a partir de qué salto es un peldaño y no una cuesta. */
const TANTEO = 0.09;
const PELDANO = 0.09;
/** Momento del ciclo en que la cadera va más baja y el cuerpo más deprisa: con los dos pies en el suelo. */
const HONDO = 0.045;
/** Metros por segundo a los que, como mucho, sube o baja un pie que cambia de peldaño. */
const ALZADA = 2.6;
/** Y a los que sube o baja la cadera. */
const HUNDE = 0.5;
/** Grados que adelanta la cadera de la pierna que avanza. */
const TUERCE = 4.5;
/** En una escalera, además, la cadera sube cuanto dé la pierna: el cuerpo llega con retraso y se subía en cuclillas. */
const ESTIRA = 0.35;
/** Metros por segundo a los que, como mucho, sube y baja el cuerpo en una escalera: lo justo para no ir a tirones. */
const [SUBE, CAE] = [0.36, 0.48];
/** De lo que la cadera tendría que bajar y subir con las piernas rectas, lo que hace: el resto lo absorben las rodillas. */
const BOTE = 0.62;
/** Metros que se adelanta y se atrasa el cuerpo: se frena al posar un pie y se impulsa al despegar el otro. */
const VAIVEN = 0.007;
/** Puntos de medio ciclo en que se mira cuánto hay que bajar. */
const MIRADAS = 12;
/** Lo que se puede adelantar o atrasar un pie para caber entero en su peldaño, y de dónde a dónde llega la suela. */
const ACOMODA = 0.3;
/** Lo que prefiere estirarse antes que poner los dos pies en el mismo peldaño, o saltarse uno. */
const REPITE = 0.25;
const SUELA = [-0.07, 0.2] as const;

/** Dónde se posó un pie, en el palacio, y lo que eso lo aparta de donde le tocaría según el paso. */
class Huella {
  x = 0;
  z = 0;
  gira = 0;
  /** Altura del suelo que pisa, o que va a pisar, y lo que sube por cada metro. */
  alto = 0;
  sube = 0;
  /** La altura con que cuenta la cadera: si el pie va a bajar un peldaño, ya empieza a bajar con él. */
  pesa = 0;
  private meta = { alto: 0, sube: 0 };
  /** Lo que adelanta el pie, sobre donde le tocaría, para caer entero en su peldaño. */
  corre = 0;
  private puesta = false;
  private readonly suelo = { x: 0, z: 0, gira: 0 };
  private readonly salida = { x: 0, z: 0, gira: 0, alto: 0, sube: 0 };

  constructor(private readonly bajo: Suelo) {}

  /** Tantea el suelo a lo largo de la suela. En una escalera, el pie se apoya entero en el peldaño más alto que toca. */
  private tantear(cuerpo: THREE.Object3D, lado: number, delante: number) {
    const [s, c] = [Math.sin(cuerpo.rotation.y), Math.cos(cuerpo.rotation.y)];
    const en = (d: number) => this.bajo(cuerpo.position.x + lado * c + (delante + d) * s, cuerpo.position.z - lado * s + (delante + d) * c);
    const alturas = [-2, -1, 0, 1, 2, 3].map((k) => en(k * TANTEO));
    const salta = alturas.some((h, k) => k > 0 && Math.abs(h - alturas[k - 1]!) > PELDANO);
    if (salta) return { alto: Math.max(en(-0.04), en(0.05), en(0.12)), sube: 0 };
    const sube = (alturas[5]! - alturas[0]!) / (5 * TANTEO);
    return { alto: alturas.reduce((a, b) => a + b) / 6 - sube * TANTEO * 0.5, sube };
  }

  /** Cuánto hay que adelantar el pie para que la suela no quede a caballo entre dos peldaños. */
  private encajar(cuerpo: THREE.Object3D, lado: number, cae: number, otro: number) {
    const [s, c] = [Math.sin(cuerpo.rotation.y), Math.cos(cuerpo.rotation.y)];
    const en = (d: number) => this.bajo(cuerpo.position.x + lado * c + d * s, cuerpo.position.z - lado * s + d * c);
    let [mejor, coste] = [0, Infinity];
    let escalones = false;
    for (let k = -15; k <= 15; k++) {
      const e = (k / 15) * ACOMODA;
      const [talon, punta] = [en(cae + e + SUELA[0]), en(cae + e + SUELA[1])];
      if (Math.abs(talon - punta) >= PELDANO) {
        escalones = true;
        continue;
      }
      const salto = Math.abs((talon + punta) / 2 - otro);
      const cuesta = Math.abs(e) + (salto < PELDANO || salto > PELDANO * 3.5 ? REPITE : 0);
      if (cuesta < coste) [mejor, coste] = [e, cuesta];
    }
    return escalones ? mejor : 0;
  }

  /** `cae`: cuánto más allá se posará, si va por el aire. `lado` y `delante`: el sitio que le tocaría. `aire`: de 0 a 1 mientras va por el aire. `gira`: hacia dónde caerá. */
  seguir(cuerpo: THREE.Object3D, lado: number, delante: number, aire: number | undefined, gira: number, cae: number, otro: number, dt: number) {
    const { x, y, z } = cuerpo.position;
    if (Math.abs(this.alto - y) > 0.8) {
      // Lo han llevado de golpe a otro piso.
      this.alto = this.salida.alto = this.meta.alto = y;
      this.puesta = false;
    }
    const rumbo = cuerpo.rotation.y;
    const [s, c] = [Math.sin(rumbo), Math.cos(rumbo)];
    if (aire !== undefined) {
      if (this.puesta) Object.assign(this.salida, { x: this.x, z: this.z, gira: this.gira, alto: this.alto, sube: this.sube });
      this.puesta = false;
      const queda = 1 - smoothstep(aire, 0, 0.9);
      this.x = this.salida.x * queda;
      this.z = this.salida.z * queda + this.corre * (1 - queda);
      this.gira = this.salida.gira * queda + gira * (1 - queda);
      // Ya se ve dónde va a caer: sube pronto y baja tarde, para no dar en el canto.
      if (aire < 0.6) {
        this.corre = this.encajar(cuerpo, lado, cae, otro);
        this.meta = this.tantear(cuerpo, lado, cae + this.corre);
      }
      const salva = this.meta.alto - this.salida.alto;
      const llega = salva > 0 ? smoothstep(aire, 0, 0.45) : smoothstep(aire, 0.35, 0.98);
      let alto = this.salida.alto + salva * llega + Math.min(0.05, Math.abs(salva) * 0.4) * Math.sin(Math.PI * aire);
      // Por el aire tampoco atraviesa el canto de los peldaños que pasa.
      const debajo = this.tantear(cuerpo, lado + this.x, delante + this.z);
      if (!debajo.sube) alto = Math.max(alto, debajo.alto);
      this.alto += clamp(alto - this.alto, -ALZADA * dt, ALZADA * dt);
      this.sube = this.salida.sube + (this.meta.sube - this.salida.sube) * aire;
      this.pesa = salva < 0 ? Math.min(this.alto, this.salida.alto + salva * smoothstep(aire, -0.1, 0.85)) : this.alto;
      return;
    }
    if (!this.puesta) {
      this.puesta = true;
      const [a, b] = [lado + this.x, delante + this.z];
      Object.assign(this.suelo, { x: x + a * c + b * s, z: z - a * s + b * c, gira: rumbo + this.gira });
      this.meta = this.tantear(cuerpo, a, b);
      this.sube = this.meta.sube;
    }
    this.alto += clamp(this.meta.alto - this.alto, -ALZADA * dt, ALZADA * dt);
    this.pesa = this.alto;
    const [dx, dz] = [this.suelo.x - x, this.suelo.z - z];
    const [ox, oz] = [dx * c - dz * s - lado, dx * s + dz * c - delante];
    const og = Math.atan2(Math.sin(this.suelo.gira - rumbo), Math.cos(this.suelo.gira - rumbo));
    // Más allá no llega la pierna: el pie cede. Si lo han llevado de golpe a otro sitio, vuelve a pisar.
    const lejos = Math.hypot(ox, oz) > 0.6;
    this.x = lejos ? 0 : clamp(ox, -0.22, 0.22);
    this.z = lejos ? 0 : clamp(oz, -0.4, 0.4);
    this.gira = lejos ? 0 : clamp(og, -0.95, 0.95);
    if (lejos) this.puesta = false;
  }

  /** Lo que le falta para estar en su sitio, en metros. */
  get fuera() {
    return Math.hypot(this.x, this.z) + Math.abs(this.gira) * 0.1;
  }

  /** De pie, lo poco que queda se deshace. */
  soltar(dt: number, cuerpo: THREE.Object3D) {
    this.alto = damp(this.alto, cuerpo.position.y, 8, dt);
    this.pesa = this.alto;
    this.sube = damp(this.sube, 0, 8, dt);
    this.x = damp(this.x, 0, 3, dt);
    this.z = damp(this.z, 0, 3, dt);
    this.gira = damp(this.gira, 0, 3, dt);
    this.puesta = false;
  }
}

/**
 * El andar de quien lleva la túnica por la rodilla y enseña las botas: primero se decide dónde pisa cada pie, que se
 * queda clavado mientras el cuerpo pasa por encima, y luego se dobla la pierna para que llegue.
 */
export class Paso {
  private fase = 0;
  private cuanto = 0;
  private brio = 0;
  private antes = 0;
  private baja = 0;
  private demas = 0;
  private alto?: number;
  private subiendo = 0;
  private readonly huellas: readonly [Huella, Huella];
  private readonly tela = new Empuje(0.24, 0.85);

  constructor(
    modelo: THREE.Object3D,
    private readonly huesos: Huesos,
    private readonly cuerpo: THREE.Object3D,
    suelo: Suelo,
  ) {
    this.huellas = [new Huella(suelo), new Huella(suelo)];
    const cadera = huesos.esqueleto.bones.findIndex((b) => /Hips$/.test(b.name));
    const vistos = new Set<THREE.Material>();
    modelo.traverse((o) => {
      if (!(o instanceof THREE.SkinnedMesh)) return;
      const material = o.material as THREE.MeshStandardNodeMaterial;
      if (!TELAS.test(material.name)) return;
      // Las perneras y las mangas son de la misma tela, pero ya siguen a su hueso: solo se empuja lo que cuelga de la cadera.
      const { skinIndex, skinWeight } = o.geometry.attributes;
      const cuelga = new Float32Array(skinIndex.count);
      for (let i = 0; i < cuelga.length; i++) {
        for (let k = 0; k < 4; k++) if (skinIndex.getComponent(i, k) === cadera) cuelga[i] += skinWeight.getComponent(i, k);
      }
      o.geometry.setAttribute('cuelga', new THREE.BufferAttribute(cuelga, 1));
      if (vistos.has(material)) return;
      vistos.add(material);
      material.positionNode = positionLocal.add(this.tela.nodo().mul(attribute<'float'>('cuelga', 'float')));
    });
  }

  /** Dónde está un pie en ese momento de la zancada, de 0 (posa el talón) a 1. */
  private pisada(t: number, largo: number, brio: number, escalera: number): Pisada {
    // En un peldaño se posa la suela plana.
    const punta = PUNTA * (1 - escalera);
    const abre = (largo * PISA) / 2;
    const enSuelo = t < PISA;
    let z: number;
    let giro: number;
    let y = 0;
    if (enSuelo) {
      const u = t / PISA;
      z = abre * (1 - 2 * u);
      giro = -punta * (1 - smoothstep(u, 0, 0.2)) + TALON * smoothstep(u, 0.6, 1.15) * 1.25;
    } else {
      // Sale con la velocidad del suelo y llega con la mitad, para no dar tirones ni pasarse de largo.
      const u = (t - PISA) / (1 - PISA);
      const m = -largo * (1 - PISA);
      const [u2, u3] = [u * u, u * u * u];
      z = -abre * (2 * u3 - 3 * u2 + 1) + m * (u3 - 2 * u2 + u) + abre * (3 * u2 - 2 * u3) + m * 0.5 * (u3 - u2);
      const despega = TALON * smoothstep(1, 0.6, 1.15) * 1.25;
      giro = despega * (1 - smoothstep(u, 0.02, 0.66)) + RECOGE * Math.sin(Math.PI * clamp(u / 0.5, 0, 1)) - punta * smoothstep(u, 0.5, 0.95);
      y = ALZA * Math.sin(Math.PI * u) ** 1.3 * brio;
    }
    giro *= brio;
    z -= DELANTERO * largo * (1 - escalera);
    // Gira sobre la punta o sobre el talón, que son los que tocan.
    const apoyo = giro > 0 ? -DELANTE : ATRAS;
    const [s, c] = [Math.sin(degToRad(giro)), Math.cos(degToRad(giro))];
    return { z: PIE[0] + z - apoyo + TOBILLO * s + apoyo * c, y: y + TOBILLO * c - apoyo * s, giro, enSuelo, base: z, aire: enSuelo ? undefined : (t - PISA) / (1 - PISA) };
  }

  /**
   * Lo que baja la cadera en llano: una onda suave, la más alta que deja llegar a las dos piernas en todo el ciclo.
   * Bajarla solo cuando hacía falta la dejaba caer de golpe y luego quieta arriba: parecía que se paraba a cada paso.
   */
  private onda(largo: number, brio: number, tuerce: number) {
    const faltan: number[] = [];
    for (let k = 0; k < MIRADAS; k++) {
      const t = k / MIRADAS / 2;
      const pie = [this.pisada(t, largo, brio, 0), this.pisada(t + 0.5, largo, brio, 0)];
      faltan.push(
        Math.max(
          ...pie.map((p, i) => {
            if (!p.enSuelo) return 0; // Por el aire da igual que no llegue del todo.
            const z = CADERA[0] + this.vaiven(t) * brio + (i ? 1 : -1) * MEDIA * Math.sin(degToRad(tuerce * brio * Math.cos(2 * Math.PI * t)));
            return CADERA[1] - p.y - Math.sqrt(LARGA ** 2 - (p.z - z) ** 2);
          }),
        ),
      );
    }
    const hondo = (BOTE / 2) * (Math.max(...faltan) - Math.min(...faltan));
    const ola = (t: number) => hondo * Math.cos(4 * Math.PI * (t - HONDO));
    const media = Math.max(...faltan.map((f, k) => f - ola(k / MIRADAS / 2)));
    return media + ola(this.fase);
  }

  private vaiven(t: number) {
    return VAIVEN * Math.sin(4 * Math.PI * (t - HONDO));
  }

  /** Metros por segundo, radianes por segundo y, de 0 a 1, si va por una escalera. La altura de cada pie la busca él. */
  actualizar(dt: number, rapidez: number, vuelta: number, escalera: number) {
    this.cuanto = damp(this.cuanto, clamp(rapidez / PASEO, 0, 1.6), 9, dt);
    const c = this.cuanto;
    const paso = THREE.MathUtils.lerp(ZANCADA * Math.max(0.45, Math.sqrt(c)), ZANCADA_ESCALERA, escalera);
    const anda = smoothstep(c, 0, 0.35);
    const largo = paso * anda;
    // Al frenar o al volverse sigue dando pasos hasta tener los dos pies debajo.
    const fuera = Math.max(...this.huellas.map((h) => h.fuera));
    const frena = rapidez < 0.02 || rapidez < this.antes - 1e-5;
    this.antes = rapidez;
    const recoloca = frena && fuera > SUELTO;
    const gira = Math.abs(vuelta) > 0.25;
    const quieto = rapidez < 0.02 && !recoloca && !gira;
    const ritmo = Math.max(rapidez / paso, recoloca ? RECOLOCA * (1 - smoothstep(c, 0.35, 0.85)) : 0, gira ? Math.max(RECOLOCA, Math.abs(vuelta) * 0.85) : 0);
    // En una escalera, el paso se atrasa o se adelanta hasta ir a la par de los peldaños.
    const corre = this.huellas[this.fase > PISA ? 0 : 1].corre;
    if (!quieto) this.fase = (this.fase + ritmo * (1 - clamp(corre * 1.5, -0.3, 0.3) * escalera) * dt) % 1;
    this.brio = damp(this.brio, quieto ? 0 : Math.max(anda, recoloca || gira ? 0.6 : 0), 10, dt);
    const { brio } = this;
    const junta = THREE.MathUtils.lerp(...JUNTA, brio);
    const { y } = this.cuerpo.position;
    if (dt > 0) this.subiendo = damp(this.subiendo, escalera * clamp((y - (this.alto ?? y)) / dt / 0.3, -1, 1), 4, dt);
    const antes = this.alto ?? y;
    this.alto = y;

    const { tela, huesos } = this;
    tela.rezago.value.x = damp(tela.rezago.value.x, clamp(-vuelta * 0.03, -0.05, 0.05), 5, dt);
    tela.rezago.value.y = damp(tela.rezago.value.y, -0.035 * c, 4, dt);
    tela.cuesta.value = 0;
    tela.onda.value.set(this.fase * 4 * Math.PI, 0.007 * brio);
    if (quieto && brio < 0.01 && fuera < 0.002) {
      this.fase = this.fase > 0.06 && this.fase < 0.56 ? LISTO - 0.5 : LISTO;
      this.baja = this.demas = 0;
      tela.izquierda.value.set(0, 0);
      tela.derecha.value.set(0, 0);
      for (const [nombre, s] of [['Left', 1], ['Right', -1]] as const) {
        const cierra = radToDeg(Math.atan((-s * junta) / 0.86));
        huesos.girar(`${nombre}UpLeg`, FRENTE, cierra);
        huesos.girar(`${nombre}Foot`, FRENTE, -cierra);
        huesos.girar(`${nombre}Foot`, ALTO, -s * AL_FRENTE);
      }
      return;
    }

    const f = this.fase * 2 * Math.PI;
    // Pasa el peso al pie que pisa y adelanta un poco la cadera de la pierna que avanza.
    const lado = 0.016 * Math.sin(f - 0.35) * brio;
    const tuerce = -TUERCE * Math.cos(f) * brio;
    const adelanta = this.vaiven(this.fase) * brio * (1 - escalera);
    const cae = 1.2 * Math.sin(f) * brio;
    const pies = ([1, -1] as const).map((s) => {
      const pie = this.pisada((this.fase + (s > 0 ? 0 : 0.5)) % 1, largo, brio, escalera);
      const huella = this.huellas[s > 0 ? 0 : 1];
      if (quieto) huella.soltar(dt, this.cuerpo);
      else huella.seguir(this.cuerpo, s * (MEDIA - junta), pie.base, pie.aire, clamp(vuelta * 0.18, -0.35, 0.35), largo * (PISA / 2 - DELANTERO * (1 - escalera)) + ((1 - (pie.aire ?? 1)) * (1 - PISA) * rapidez) / Math.max(ritmo, 0.1), this.huellas[s > 0 ? 1 : 0].alto, dt);
      pie.z += huella.z;
      pie.y += huella.alto - this.cuerpo.position.y;
      const cadera = [CADERA[0] + adelanta - s * MEDIA * Math.sin(degToRad(tuerce)), CADERA[1] + s * MEDIA * Math.sin(degToRad(cae))] as const;
      return { s, pie, cadera, huella, pesa: pie.y + huella.pesa - huella.alto };
    });
    // Baja la cadera lo justo para que lleguen los dos pies.
    const faltan = pies.map(({ pie, cadera, pesa }) => cadera[1] - pesa - Math.sqrt(LARGA ** 2 - (pie.z - cadera[0]) ** 2));
    const blando = THREE.MathUtils.lerp(220, 60, escalera);
    const junto = Math.log(Math.exp(faltan[0]! * blando) + Math.exp(faltan[1]! * blando)) / blando;
    const falta = Math.max(-ESTIRA, junto);
    const onda = this.onda(largo, brio, TUERCE);
    // Solo si una huella ha quedado a desmano, al girar o al parar, hace falta bajar más.
    this.demas = damp(this.demas, Math.max(0, Math.max(...faltan) - onda), 12, dt);
    // En la escalera se suaviza la altura de verdad, no lo que se aparta de un cuerpo que llega tarde.
    const llano = this.baja + clamp(onda + this.demas - this.baja, -HUNDE * dt, HUNDE * dt);
    const venia = this.baja + y - antes;
    const enEscalera = venia + clamp(damp(venia, falta, 14, dt) - venia, -SUBE * dt, CAE * dt);
    this.baja = THREE.MathUtils.lerp(llano, enEscalera, escalera);
    const { baja } = this;

    const hueso = huesos.get('Hips')!;
    hueso.position.x += lado;
    hueso.position.y -= baja;
    hueso.position.z += adelanta;
    huesos.girar('Hips', ALTO, tuerce);
    huesos.girar('Hips', FRENTE, cae);
    huesos.girar('Spine', FRENTE, -cae * 0.8);
    huesos.girar('Spine', ALTO, -tuerce * 0.7);
    huesos.girar('Spine1', ALTO, -tuerce * 0.7);
    // Algo echado hacia delante, y más si sube.
    const echa = 2.6 * Math.min(1, c) + 5 * Math.max(0, this.subiendo);
    huesos.girar('Spine', LADO, echa * 0.5);
    huesos.girar('Spine1', LADO, echa * 0.5);
    huesos.girar('Neck', LADO, -echa * 0.6);
    huesos.girar('Head', ALTO, tuerce * 0.4);
    // Las manos, juntas, suben y bajan apenas con cada paso.
    for (const brazo of ['LeftArm', 'RightArm']) huesos.girar(brazo, LADO, 0.9 * Math.sin(2 * f + 0.6) * brio);

    for (const { s, pie, cadera, huella } of pies) {
      const nombre = s > 0 ? 'Left' : 'Right';
      const [dz, dy] = [pie.z - cadera[0], cadera[1] - baja - pie.y];
      const d = Math.min(LARGA, Math.hypot(dz, dy));
      const muslo = Math.atan2(dz, dy) + Math.acos(clamp((MUSLO ** 2 + d ** 2 - CANILLA ** 2) / (2 * MUSLO * d), -1, 1));
      const rodilla = [cadera[0] + MUSLO * Math.sin(muslo), cadera[1] - baja - MUSLO * Math.cos(muslo)] as const;
      const canilla = caida(rodilla, [pie.z, pie.y]);
      const [a, b] = [radToDeg(muslo - MUSLO_RECTO), radToDeg(canilla - CANILLA_RECTA)];
      const cierra = radToDeg(Math.atan((huella.x - s * junta - lado) / 0.86));
      // La pierna no hereda los giros de la cadera. Hacia delante es un giro negativo sobre su lado.
      huesos.girar(`${nombre}UpLeg`, FRENTE, -cae);
      huesos.girar(`${nombre}UpLeg`, ALTO, -tuerce);
      // Si el pie quedó mirando a otro lado, la pierna se tuerce con él.
      const tuerto = radToDeg(huella.gira);
      huesos.girar(`${nombre}UpLeg`, ALTO, tuerto * 0.5);
      huesos.girar(`${nombre}UpLeg`, LADO, -a);
      huesos.girar(`${nombre}UpLeg`, FRENTE, cierra);
      huesos.girar(`${nombre}Leg`, LADO, a - b);
      const cuestaPie = -radToDeg(Math.atan(clamp(huella.sube, -0.5, 0.5)));
      huesos.girar(`${nombre}Foot`, LADO, b + pie.giro + cuestaPie);
      huesos.girar(`${nombre}Foot`, FRENTE, -cierra);
      huesos.girar(`${nombre}Foot`, ALTO, tuerto * 0.5 - s * AL_FRENTE);
      if (pie.giro > 0 && pie.enSuelo) huesos.girar(`${nombre}ToeBase`, LADO, -pie.giro * 0.9);
      (s > 0 ? tela.izquierda : tela.derecha).value.set(rodilla[0] - RODILLA[0], pie.z - PIE[0]);
    }
  }
}
