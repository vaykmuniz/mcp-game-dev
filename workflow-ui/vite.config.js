import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import { readFile, realpath } from 'node:fs/promises'
import path from 'node:path'

function spriteAssets() {
  const root = path.resolve('..')
  return {
    name: 'sprite-assets',
    configureServer(server) {
      server.middlewares.use('/asset', async (req, res) => {
        try {
          const url = new URL(req.url, 'http://127.0.0.1')
          const requested = decodeURIComponent(url.searchParams.get('path') || '')
          const base = requested.startsWith('outputs/') ? path.join(root, 'outputs') : path.join(root, 'exemples', 'game-assets')
          const relative = requested.startsWith('outputs/') ? requested.slice('outputs/'.length) : requested
          const file = await realpath(path.resolve(base, relative))
          const safeBase = await realpath(base)
          if (!file.startsWith(`${safeBase}${path.sep}`) || !file.toLowerCase().endsWith('.png')) throw new Error('Caminho de PNG inválido.')
          const data = await readFile(file)
          res.statusCode = 200
          res.setHeader('Content-Type', 'image/png')
          res.setHeader('Cache-Control', 'no-store')
          res.end(data)
        } catch (error) {
          res.statusCode = 404
          res.setHeader('Content-Type', 'text/plain; charset=utf-8')
          res.end(error.message || 'PNG não encontrado.')
        }
      })
    },
  }
}

export default defineConfig({
  plugins: [react(), spriteAssets()],
  server: {
    host: '127.0.0.1',
    proxy: {
      '/mcp': {
        target: 'http://127.0.0.1:8766',
        changeOrigin: false,
        // Vite's proxy defaults to a 2-minute upstream timeout, shorter than
        // some local SDXL generations.
        proxyTimeout: 30 * 60 * 1000,
      },
      '/aseprite': {
        target: 'http://127.0.0.1:8765',
        changeOrigin: false,
        proxyTimeout: 30 * 60 * 1000,
        rewrite: (requestPath) => requestPath.replace(/^\/aseprite/, '/mcp'),
      },
    },
  },
})
