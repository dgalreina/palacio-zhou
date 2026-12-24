import { readdirSync, statSync } from 'node:fs';
import { defineConfig } from 'vite';

// La web comprime los archivos y no dice cuánto pesan: la barra de carga lo sabe por aquí.
const modelos = new URL('./public/modelos/', import.meta.url);
const pesos = Object.fromEntries(readdirSync(modelos).map((f) => [f, statSync(new URL(f, modelos)).size]));

// En GitHub Pages la web vive en /palacio-zhou/; en local, en la raíz.
export default defineConfig({
  base: process.env.BASE_PATH ?? '/',
  define: { __PESOS__: JSON.stringify(pesos) },
});
