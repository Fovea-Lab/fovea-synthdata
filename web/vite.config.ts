import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

const api = process.env.SYNTHDATA_API_URL || 'http://127.0.0.1:8000'

export default defineConfig(({ mode }) => ({
  base: mode === 'gallery' ? './' : '/',
  plugins: [react()],
  build: {
    outDir: mode === 'gallery' ? 'dist-gallery' : 'dist',
    license: { fileName: 'assets/third-party-licenses.json' },
  },
  server: {
    proxy: Object.fromEntries(
      ['/catalog', '/generators', '/validate', '/preview', '/runs', '/docs', '/openapi.json']
        .map(path => [path, api]),
    ),
  },
}))
