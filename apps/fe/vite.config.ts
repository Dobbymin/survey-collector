import { defineConfig, type Plugin } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'

const backend = process.env.SURVEY_DEV_API_URL ?? 'http://localhost:8000'

// Fetch the React entry in parallel with the lightweight initial screen.
const preloadApp: Plugin = {
  name: 'survey-preload-app',
  transformIndexHtml: {
    order: 'post',
    handler(_html, context) {
      const chunk = Object.values(context.bundle ?? {}).find(asset => asset.type === 'chunk' && asset.facadeModuleId?.replaceAll('\\', '/').endsWith('/src/main.tsx'))
      if (!chunk || chunk.type !== 'chunk') return []
      const files = new Set<string>()
      function visit(file: string) {
        if (files.has(file)) return
        const asset = context.bundle?.[file]
        if (!asset || asset.type !== 'chunk') return
        files.add(file)
        asset.imports.forEach(visit)
      }
      visit(chunk.fileName)
      return [...files].filter(file => file !== context.chunk?.fileName).map(file => ({
        tag: 'link', attrs: { rel: 'modulepreload', crossorigin: true, href: '/' + file }, injectTo: 'head' as const,
      }))
    },
  },
}

export default defineConfig({
  plugins: [react(), tailwindcss(), preloadApp],
  server: {
    proxy: {
      '/api': backend,
      '/agent.md': { target: backend, changeOrigin: false },
      '/event.json': { target: backend, changeOrigin: false },
      '/static': backend,
    },
  },
})
