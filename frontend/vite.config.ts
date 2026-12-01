import react from '@vitejs/plugin-react'
import { defineConfig } from 'vitest/config'

// The browser calls /api/...; the dev server forwards it to the backend.
// The frontend never talks to anything but this one address.
export default defineConfig({
  plugins: [react()],
  test: {
    environment: 'jsdom',
    setupFiles: ['./src/test/setup.ts'],
    globals: true,
  },
  server: {
    port: 5173,
    proxy: {
      '/api': {
        // A draft can take minutes on a local model; never cut the request.
        timeout: 0,
        proxyTimeout: 0,
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
        rewrite: (path) => path.replace(/^\/api/, ''),
      },
    },
  },
})
