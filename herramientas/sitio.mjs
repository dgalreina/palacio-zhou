// Foto de un sitio del juego, y cómo va allí:
//   node herramientas/sitio.mjs salida.jpg x y z [--giro 0] [--hora noche] [--calidad alta] [--ancho 1280] [--alto 720] [--mide]
// Pone allí a Yun, con la cámara detrás. `--mide`: fps (con tope de 60 en algunos equipos), triángulos, dibujados y programas de la gráfica.
// Sitios: patio -20 0 -4 · porche -40.6 .94 -17.4 · cuarto de Yun -40.6 .94 -20.8 · los demás, en src/lugares.ts.
import { chromium } from 'playwright-core';

const [salida, x, y, z, ...resto] = process.argv.slice(2);
const dato = (n, si) => (resto.includes(n) ? resto[resto.indexOf(n) + 1] : si);
const mide = resto.includes('--mide');
setTimeout(() => { console.log('Se acabó el tiempo'); process.exit(1); }, 110_000);
const args = ['--enable-unsafe-webgpu', '--force_high_performance_gpu', '--mute-audio', ...(mide ? ['--disable-frame-rate-limit', '--disable-gpu-vsync'] : [])];
const navegador = await chromium.launch({ channel: 'msedge', headless: true, args });
const pagina = await (await navegador.newContext({ viewport: { width: +dato('--ancho', 1280), height: +dato('--alto', 720) } })).newPage();
pagina.on('pageerror', (e) => console.log('ERROR', e.message));
pagina.on('console', (m) => m.type() === 'error' && console.log('consola:', m.text().slice(0, 300)));
await pagina.goto(`http://localhost:${dato('--puerto', '5187')}/?medir&calidad=${dato('--calidad', 'normal')}&hora=${dato('--hora', 'manana')}`);
await pagina.waitForFunction(() => window.juego && document.getElementById('carga').hidden, null, { timeout: 95_000 });
await pagina.evaluate(([x, y, z, giro]) => {
  const J = window.juego;
  J.reloj.actualizar = () => {}; // La hora, quieta.
  J.jugadora.grupo.position.set(x, y, z);
  J.camara.saltar(giro);
  J.ponerseAlDia();
}, [+x, +y, +z, +dato('--giro', 0)]);
await pagina.waitForTimeout(2500);
await pagina.screenshot({ path: salida, type: 'jpeg', quality: 90 });
if (mide) {
  console.log(await pagina.evaluate(async () => {
    const { programas } = (await import('/src/registro.ts')).estado();
    return new Promise((ya) => {
    const J = window.juego, t = performance.now();
    let n = 0;
    const sigue = () => {
      n++;
      if (performance.now() - t < 2500) return requestAnimationFrame(sigue);
      const { triangles, drawCalls } = J.renderer.info.render;
      ya(JSON.stringify({ fps: Math.round(n / 2.5), triangulos: triangles, dibujados: drawCalls, programas }));
    };
    requestAnimationFrame(sigue);
    });
  }));
}
console.log('foto', salida);
await navegador.close();
process.exit(0);
