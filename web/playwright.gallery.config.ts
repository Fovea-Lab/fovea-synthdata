import { defineConfig } from '@playwright/test'
import { basename, dirname, resolve } from 'node:path'

const gallery = resolve(process.env.SYNTHDATA_GALLERY_OUTPUT || 'dist-gallery')
const baseURL = `http://127.0.0.1:18592/${encodeURIComponent(basename(gallery))}/`

export default defineConfig({
  testDir: './gallery-tests',
  outputDir: 'test-results/gallery',
  use: { baseURL, channel: process.env.PLAYWRIGHT_CHANNEL },
  workers: 1,
  webServer: {
    command: 'python3 -m http.server 18592 --bind 127.0.0.1 --directory "$SYNTHDATA_GALLERY_PARENT"',
    env: { SYNTHDATA_GALLERY_PARENT: dirname(gallery) },
    url: baseURL,
  },
})
