import * as THREE from 'three/webgpu';
import { cameraPosition, float, mix, mrt, mx_noise_float, normalize, positionLocal, smoothstep, time, uniform, uv, vec2, vec3, vec4 } from 'three/tsl';
import { U } from './hora';
import { CUARTO } from './plano';

// El hilo de humo del incensario de Yun. Solo en la calidad alta.

const ALTO = 1.5;
/** Por donde sale: la bola calada, bajo el ave. */
const BOCA = 0.43;

export function crearIncienso() {
  const quemador = CUARTO.muebles.find((m) => m.que === 'incensario')!;
  const forma = new THREE.PlaneGeometry(1, 1, 6, 36).translate(0, 0.5, 0);
  const material = new THREE.MeshBasicNodeMaterial({ transparent: true, depthWrite: false, side: THREE.DoubleSide });
  material.forceSinglePass = true;
  const pie = uniform(new THREE.Vector3((quemador.x0 + quemador.x1) / 2, CUARTO.y0 + BOCA, (quemador.z0 + quemador.z1) / 2));
  const t = positionLocal.y;
  const sube = t.mul(3.1).sub(time.mul(0.42));
  // Sale recto y, según sube, ondea más y se abre.
  const vaiven = (semilla: number) => mx_noise_float(vec2(sube, time.mul(0.11).add(semilla))).mul(t.pow(1.4)).mul(0.26);
  const mira = cameraPosition.sub(pie);
  const lado = normalize(vec3(mira.z, 0, mira.x.negate()));
  const ancho = mix(float(0.035), float(0.3), t);
  material.positionNode = pie.add(lado.mul(positionLocal.x.mul(ancho).add(vaiven(3)))).add(vec3(0, t.mul(ALTO), 0));
  // Dos o tres hebras que se enroscan, no una mancha.
  const x = uv().x.sub(0.5).mul(2);
  const hebra = (semilla: number, grueso: number) => {
    const donde = mx_noise_float(vec2(sube.mul(1.3), time.mul(0.07).add(semilla))).mul(0.75);
    return smoothstep(grueso, 0, x.sub(donde).abs());
  };
  const borde = smoothstep(1, 0.55, x.abs());
  const alto = smoothstep(0, 0.06, uv().y).mul(smoothstep(1, 0.3, uv().y));
  material.opacityNode = hebra(11, 0.34).mul(0.55).add(hebra(23, 0.2).mul(0.5)).add(hebra(37, 0.6).mul(0.22)).mul(borde).mul(alto).mul(0.3);
  material.colorNode = mix(vec3(0.62, 0.56, 0.5), vec3(0.26, 0.19, 0.14), U.noche);
  // Sin relieve: si no, la sombra de contacto lo ennegrece.
  material.mrtNode = mrt({ normal: vec4(0), base: vec4(0) });
  const humo = new THREE.Mesh(forma, material);
  humo.name = 'incienso';
  humo.renderOrder = 3;
  // La forma se coloca en la gráfica: aquí, solo para saber si se ve.
  forma.boundingSphere = new THREE.Sphere(pie.value.clone().add(new THREE.Vector3(0, ALTO / 2, 0)), ALTO * 0.7);
  return humo;
}
