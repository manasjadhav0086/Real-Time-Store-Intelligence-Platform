import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      // Use 127.0.0.1 — localhost:8000 is taken by Supabase Kong (Docker) on IPv6
      '/api': { target: 'http://127.0.0.1:8000', changeOrigin: true, rewrite: (p) => p.replace(/^\/api/, '') },
      '/streams': { target: 'http://127.0.0.1:8000', changeOrigin: true },
      '/live': { target: 'http://127.0.0.1:8000', changeOrigin: true },
      '/stores': { target: 'http://127.0.0.1:8000', changeOrigin: true },
      '/shelf-zones': { target: 'http://127.0.0.1:8000', changeOrigin: true },
      '/health': { target: 'http://127.0.0.1:8000', changeOrigin: true },
      '/assets': { target: 'http://127.0.0.1:8000', changeOrigin: true },
      '/ws': { target: 'ws://127.0.0.1:8000', ws: true },
    },
  },
})
