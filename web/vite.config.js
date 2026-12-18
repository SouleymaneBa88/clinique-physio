import { readFileSync } from 'node:fs';

import react from '@vitejs/plugin-react';
import { defineConfig } from 'vitest/config';

// Les mêmes en-têtes que Vercel (vercel.json), pour essayer la version construite comme en ligne.
// Le serveur de développement s'en passe : son rechargement à chaud injecte du script en ligne.
const securityHeaders = JSON.parse(
  readFileSync(new URL('./security-headers.json', import.meta.url)),
);

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5175,
    strictPort: true,
    // Comme en production : le navigateur ne parle qu'à une seule origine.
    proxy: { '/api': process.env.API_PROXY_TARGET ?? 'http://127.0.0.1:8010' },
  },
  preview: {
    port: 5175,
    strictPort: true,
    headers: securityHeaders,
    proxy: { '/api': process.env.API_PROXY_TARGET ?? 'http://127.0.0.1:8010' },
  },
  test: {
    environment: 'jsdom',
    setupFiles: './tests/setup.js',
  },
});
