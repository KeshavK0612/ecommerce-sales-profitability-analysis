import { defineConfig } from 'vite';

export default defineConfig({
  base: './', // Ensures assets are loaded relatively, crucial for hosting on GitHub Pages subpaths
});
