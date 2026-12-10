// Browser tests. They start their own backend (with a throwaway database) and website,
// on different ports from the ones you use, so they never touch your data.
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { defineConfig } from '@playwright/test'

export default defineConfig({
  testDir: './tests',
  workers: 1,
  use: { baseURL: 'http://localhost:5174' },
  webServer: [
    {
      command: 'uv run uvicorn --factory exposure_check.api:create_app --port 8100',
      cwd: '..',
      url: 'http://127.0.0.1:8100/samples',
      env: {
        DATABASE_URL: `sqlite:///${join(tmpdir(), 'exposure-check-browser-tests.db')}`,
        AI_MODE: 'mock', // browser tests never call the real AI
      },
    },
    {
      // --bypass-lock lets this run while your own copy of the website is open.
      command: 'npm run dev -- --port 5174 --bypass-lock',
      url: 'http://localhost:5174',
      env: { BACKEND_URL: 'http://127.0.0.1:8100' },
    },
  ],
})
