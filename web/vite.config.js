import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

export default defineConfig({
  plugins: [react()],
  base: './', // relative asset paths: the page lives at the site root, and static checkers can follow them
  build: { outDir: '../dist', emptyOutDir: true },
  server: { port: 8766 },
});
