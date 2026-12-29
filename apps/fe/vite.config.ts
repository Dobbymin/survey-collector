import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'

const backend = process.env.SURVEY_DEV_API_URL ?? 'http://localhost:8000'

export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    proxy: {
      '/api': backend,
      '/agent.md': { target: backend, changeOrigin: false },
      '/event.json': { target: backend, changeOrigin: false },
      '/static': backend,
    },
  },
})
