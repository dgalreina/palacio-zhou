import { defineConfig } from 'vite';

// En GitHub Pages la web vive en /palacio-zhou/; en local, en la raíz.
export default defineConfig({
  base: process.env.BASE_PATH ?? '/',
});
