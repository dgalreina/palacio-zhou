import * as THREE from 'three/webgpu';

/**
 * Parte una malla grande en trozos que comparten sus puntos, para no dibujar los que quedan fuera de la vista: una sola
 * pieza de cientos de metros se dibuja entera siempre. `clave` dice a qué trozo va cada triángulo, por su centro.
 */
export function trocear(malla: THREE.Mesh, clave: (x: number, y: number, z: number) => string | number) {
  const { geometry: forma, material } = malla;
  const { position } = forma.attributes;
  const indice = forma.index;
  const cuantos = indice?.count ?? position.count;
  const vertice = (i: number) => (indice ? indice.getX(i) : i);
  const trozos = new Map<string | number, number[]>();
  for (let i = 0; i < cuantos; i += 3) {
    const [a, b, c] = [vertice(i), vertice(i + 1), vertice(i + 2)];
    const centro = (lee: (k: number) => number) => (lee(a) + lee(b) + lee(c)) / 3;
    const cual = clave(centro((k) => position.getX(k)), centro((k) => position.getY(k)), centro((k) => position.getZ(k)));
    if (!trozos.has(cual)) trozos.set(cual, []);
    trozos.get(cual)!.push(a, b, c);
  }
  const grupo = new THREE.Group();
  grupo.name = malla.name;
  const punto = new THREE.Vector3();
  for (const caras of trozos.values()) {
    const trozo = new THREE.BufferGeometry();
    for (const [nombre, datos] of Object.entries(forma.attributes)) trozo.setAttribute(nombre, datos);
    trozo.setIndex(new THREE.BufferAttribute(new Uint32Array(caras), 1));
    // Three.js mediría todos los puntos, también los de los otros trozos.
    const caja = new THREE.Box3();
    for (const k of caras) caja.expandByPoint(punto.fromBufferAttribute(position, k));
    trozo.boundingBox = caja;
    trozo.boundingSphere = caja.getBoundingSphere(new THREE.Sphere());
    const parte = new THREE.Mesh(trozo, material);
    parte.receiveShadow = malla.receiveShadow;
    parte.castShadow = malla.castShadow;
    grupo.add(parte);
  }
  return grupo;
}
