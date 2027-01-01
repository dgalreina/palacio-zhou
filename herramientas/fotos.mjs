// Fotos de un personaje dentro del juego, siempre con las mismas tomas:
//   node herramientas/fotos.mjs yun|dan|shen|douzi|shitou|miying carpeta [--gris] [--calidad alta] [--hora manana] [--anda] [--caras]
// Con el juego en marcha (npx vite --port 5187 --strictPort). `--gris`: solo él, con fondo gris y luz pareja, como los retratos, para
// ponerlos lado a lado con lamina.py. Sin eso, en su sitio y con la luz del juego. `--anda`: doce fotos seguidas andando, de lado y de frente.
// `--caras` (menos Yun): las nueve de src/semblante.ts y tres hablando.
import { mkdirSync, writeFileSync } from 'node:fs';
import { chromium } from 'playwright-core';

const [quien, carpeta, ...resto] = process.argv.slice(2);
const dato = (n, si) => (resto.includes(n) ? resto[resto.indexOf(n) + 1] : si);
const opciones = { quien, gris: resto.includes('--gris'), anda: resto.includes('--anda'), caras: resto.includes('--caras') };
const puerto = dato('--puerto', '5187');
mkdirSync(carpeta, { recursive: true });
setTimeout(() => { console.log('Se acabó el tiempo'); process.exit(1); }, 110_000);

const navegador = await chromium.launch({ channel: 'msedge', headless: true, args: ['--enable-unsafe-webgpu', '--force_high_performance_gpu', '--mute-audio'] });
const pagina = await (await navegador.newContext({ viewport: { width: 1000, height: 1000 } })).newPage();
pagina.on('pageerror', (e) => console.log('ERROR', e.message));
await pagina.goto(`http://localhost:${puerto}/?calidad=${dato('--calidad', 'normal')}&hora=${dato('--hora', 'manana')}`);
await pagina.waitForFunction(() => window.juego && document.getElementById('carga').hidden, null, { timeout: 90_000 });

const fotos = await pagina.evaluate(async ({ quien, gris, anda, caras }) => {
  let animo;
  const J = window.juego;
  for (const k of ['palanquin', 'salida', 'ronda', 'vida', 'encuentro', 'reloj']) J[k].actualizar = () => {};
  const persona = { yun: J.jugadora, dan: J.gente[0], shen: J.gente[1], douzi: J.mozos[0], shitou: J.mozos[1], miying: J.quietos[0] }[quien];
  const { grupo } = persona;
  const fotogramas = (n) => new Promise((ya) => { const f = () => (n-- ? requestAnimationFrame(f) : ya()); f(); });
  const sitio = { x: -20, y: 0, z: -4 };
  if (persona !== J.jugadora) {
    for (const p of [...J.gente, ...J.mozos, ...J.quietos]) p.ausente = p !== persona;
    persona.atiende = false;
    const mirar = persona.mirarDesde.bind(persona);
    persona.mirarDesde = (...x) => { mirar(...x); grupo.visible = true; };
    J.jugadora.grupo.position.set(-34, 0, -4); // Lejos, para que no salga ni lo mire.
    // Nadie más lo mueve: el juego lo actualiza desde sus rutinas, que están paradas.
    const mover = persona.actualizar.bind(persona);
    persona.actualizar = (_, dt) => mover(J.jugadora.grupo.position, dt, animo);
    persona.caminante.poner(sitio, 0.6);
  } else {
    persona.levantarse(true); // La partida nueva empieza con ella dormida.
    grupo.position.set(sitio.x, sitio.y, sitio.z);
  }

  const cabeza = grupo.getObjectByName('mixamorigHead');
  const punto = grupo.position.clone();
  let toma = [0, 7, 'cuerpo', 16];
  J.camara.actualizar = () => {
    const [giro, lejos, donde, angulo] = toma;
    const k = J.camara.camara, a = grupo.rotation.y + giro;
    grupo.updateWorldMatrix(true, true);
    cabeza.getWorldPosition(punto);
    if (donde === 'cuerpo') punto.set(grupo.position.x, grupo.position.y + 0.92, grupo.position.z);
    else punto.y += donde;
    k.fov = angulo;
    k.position.set(punto.x + lejos * Math.sin(a), punto.y, punto.z + lejos * Math.cos(a));
    k.lookAt(punto);
    k.updateProjectionMatrix();
    k.updateMatrixWorld();
  };

  if (gris) {
    const T = await import('/node_modules/.vite/deps/three_webgpu.js');
    let raiz = grupo;
    while (raiz.parent) raiz = raiz.parent;
    raiz.traverse((o) => { if (o.isLight) o.visible = false; });
    for (const c of raiz.children) {
      let suyo = false;
      for (let a = grupo; a; a = a.parent) suyo ||= a === c;
      if (!suyo) c.visible = false;
    }
    const fondo = new T.Mesh(new T.SphereGeometry(9, 32, 16), new T.MeshBasicNodeMaterial({ color: 0x5c5c5c, side: T.BackSide, fog: false }));
    fondo.position.copy(grupo.position);
    const cielo = new T.HemisphereLight(0xffffff, 0xb8b4b0, 2.6), foco = new T.DirectionalLight(0xfff6ee, 1.5);
    const a = grupo.rotation.y + 0.55;
    foco.position.set(grupo.position.x + 4 * Math.sin(a), grupo.position.y + 5, grupo.position.z + 4 * Math.cos(a));
    foco.target = grupo;
    raiz.add(fondo, cielo, foco);
    raiz.environmentIntensity = 0;
    grupo.traverse((o) => { if (o.material?.envNode) { o.material.envNode = null; o.material.needsUpdate = true; } });
  }
  await fotogramas(90);

  const pantalla = document.querySelector('canvas'), salen = {};
  const foto = async (nombre, t, espera = 8) => {
    toma = t;
    await fotogramas(espera);
    const copia = document.createElement('canvas');
    copia.width = copia.height = 1000;
    await new Promise((ya) => requestAnimationFrame(() => { copia.getContext('2d').drawImage(pantalla, 0, 0, 1000, 1000); ya(); }));
    salen[nombre] = copia.toDataURL('image/png').split(',')[1];
  };
  if (caras) {
    const cara = (nombre, espera) => foto(`cara-${nombre}`, [0.3, 2.2, 0.05, 8], espera);
    for (const c of ['calma', 'alegre', 'risa', 'sorpresa', 'pena', 'preocupado', 'enfado', 'picaro', 'verguenza']) {
      animo = { estado: 'libre', fuerza: 0, redonda: 0, cara: c };
      await cara(c, 110);
    }
    for (const [nombre, redonda] of [['a', 0], ['i', -0.8], ['o', 0.9]]) {
      animo = { estado: 'habla', fuerza: 0.6, redonda, cara: 'calma' };
      await cara(`habla-${nombre}`, 40);
    }
  } else if (anda) {
    if (persona === J.jugadora) {
      const mover = persona.actualizar.bind(persona);
      persona.actualizar = (_, dt) => mover(0, dt);
      window.dispatchEvent(new KeyboardEvent('keydown', { code: 'KeyS', key: 's', bubbles: true }));
    } else persona.caminante.ir({ x: sitio.x + 9, y: 0, z: sitio.z });
    await fotogramas(50);
    for (let i = 0; i < 12; i++) await foto(`anda-${String(i).padStart(2, '0')}`, i < 6 ? [Math.PI / 2, 7, 'cuerpo', 16] : [0.35, 7, 'cuerpo', 16], 5);
  } else {
    const [frente, tres, lado, tras] = [0, 0.7, Math.PI / 2, 2.6];
    await foto('cara-frente', [frente, 2.2, 0.07, 9.4]);
    await foto('cara-tres', [tres, 2.2, 0.07, 9.4]);
    await foto('cara-lado', [lado, 2.2, 0.07, 9.4]);
    await foto('nuca', [tras, 2.2, 0.07, 9.4]);
    await foto('cuerpo-frente', [frente, 7, 'cuerpo', 16]);
    await foto('cuerpo-tres', [tres, 7, 'cuerpo', 16]);
    await foto('cuerpo-lado', [lado, 7, 'cuerpo', 16]);
    await foto('cuerpo-tras', [Math.PI, 7, 'cuerpo', 16]);
  }
  return salen;
}, opciones);
for (const [n, d] of Object.entries(fotos)) writeFileSync(`${carpeta}/${quien}-${n}.png`, Buffer.from(d, 'base64'));
console.log(Object.keys(fotos).length, 'fotos en', carpeta);
await navegador.close();
process.exit(0);
