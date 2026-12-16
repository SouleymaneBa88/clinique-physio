import react from '@vitejs/plugin-react';
import { defineConfig } from 'vitest/config';

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5175,
    strictPort: true,
    // Comme en production : le navigateur ne parle qu'à une seule origine.
    proxy: { '/api': process.env.API_PROXY_TARGET ?? 'http://127.0.0.1:8010' },
  },
  test: {
    environment: 'jsdom',
    setupFiles: './tests/setup.js',
  },
});
