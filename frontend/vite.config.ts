import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// The browser calls /api/...; the dev server forwards it to the backend.
// The frontend never talks to anything but this one address.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
        rewrite: (path) => path.replace(/^\/api/, ''),
      },
    },
  },
})
