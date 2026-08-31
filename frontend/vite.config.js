import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

// Dev server proxies /api to FastAPI so the browser never deals with CORS
// or hardcoded hostnames during development.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      '/api': {
        target: 'http://localhost:8000',
        changeOrigin: true,
      },
    },
  },
});
