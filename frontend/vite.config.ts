import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// In dev, the browser talks only to Vite (port 5173), and Vite forwards /api
// to FastAPI on port 8000. Same origin for the browser = no CORS problems,
// and it works inside GitHub Codespaces where each port has its own URL.
export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    host: true,
    proxy: {
      '/api': 'http://localhost:8000',
    },
  },
})
