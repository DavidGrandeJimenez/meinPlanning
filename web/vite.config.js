import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react-swc'

// En desarrollo, /api va a la API local (uvicorn en el puerto 8000).
// En Cloudflare Pages lo atiende la función functions/api/[[path]].js.
export default defineConfig({
  plugins: [react()],
  server: {
    proxy: { '/api': 'http://127.0.0.1:8000' },
  },
  preview: {
    proxy: { '/api': 'http://127.0.0.1:8000' },
  },
})
