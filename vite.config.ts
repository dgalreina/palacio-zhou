import { execSync } from 'node:child_process';
import { readdirSync, statSync } from 'node:fs';
import { defineConfig, loadEnv } from 'vite';
import { charlaLocal } from './servidor/local.ts';

// La web comprime los archivos y no dice cuánto pesan: la barra de carga lo sabe por aquí.
const modelos = new URL('./public/modelos/', import.meta.url);
const pesos = Object.fromEntries(readdirSync(modelos).map((f) => [f, statSync(new URL(f, modelos)).size]));

/** Qué versión es, para los registros. */
function version() {
  try {
    return execSync('git rev-parse --short HEAD').toString().trim();
  } catch {
    return 'sin git';
  }
}

export default defineConfig(({ mode }) => {
  const { ANTHROPIC_API_KEY: anthropic = '', GOOGLE_TTS_API_KEY: google = '' } = loadEnv(mode, process.cwd(), ['ANTHROPIC_', 'GOOGLE_']);
  return {
    // En GitHub Pages la web vive en /palacio-zhou/; en local, en la raíz.
    base: process.env.BASE_PATH ?? '/',
    define: { __PESOS__: JSON.stringify(pesos), __VERSION__: JSON.stringify(version()) },
    plugins: [charlaLocal({ anthropic, google })],
  };
});
