import { defineConfig } from '@playwright/test'
import { delimiter, dirname, resolve } from 'node:path'

const baseURL = 'http://127.0.0.1:18591'
const executable = process.env.SYNTHDATA_API_EXECUTABLE

export default defineConfig({
  testDir: './tests',
  timeout: 100_000,
  expect: { timeout: 25_000 },
  workers: 1,
  use: { baseURL, channel: process.env.PLAYWRIGHT_CHANNEL },
  webServer: {
    command: 'synthdata-api --host 127.0.0.1 --port 18591',
    url: baseURL,
    reuseExistingServer: false,
    env: {
      PATH: [executable ? dirname(executable) : resolve('../.venv/bin'), process.env.PATH].join(delimiter),
      SYNTHDATA_OUTPUT_DIR: process.env.SYNTHDATA_OUTPUT_DIR || resolve('test-results/runs'),
    },
  },
})
