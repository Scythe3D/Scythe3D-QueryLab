import process from 'node:process'
import { defineConfig, devices } from '@playwright/test'

const isCI = !!process.env.CI

export default defineConfig({
  testDir: './tests',
  timeout: 60_000,
  expect: { timeout: 10_000 },
  fullyParallel: false,
  workers: 1,
  reporter: [['list']],
  use: {
    baseURL: process.env.QUERYLAB_E2E_URL || 'http://127.0.0.1:5176',
    channel: isCI ? undefined : 'msedge',
    trace: 'retain-on-failure',
    screenshot: 'only-on-failure',
  },
  projects: [{ name: 'edge', use: { ...devices['Desktop Chrome'] } }],
  webServer: [
    {
      command: isCI
        ? 'cd ../backend && QUERYLAB_BACKEND_PORT=8021 QUERYLAB_DATA_DIRECTORY=./data-e2e python -m uvicorn app.main:app --host 127.0.0.1 --port 8021'
        : 'cmd /c ..\\scripts\\e2e-backend.bat',
      url: 'http://127.0.0.1:8021/api/health',
      reuseExistingServer: !process.env.CI,
      timeout: 60_000,
    },
    {
      command: isCI
        ? 'npm run build && QUERYLAB_API_TARGET=http://127.0.0.1:8021 npx vite preview --host 127.0.0.1 --port 5176 --strictPort'
        : 'cmd /c ..\\scripts\\e2e-frontend.bat',
      url: 'http://127.0.0.1:5176',
      reuseExistingServer: !process.env.CI,
      timeout: 60_000,
    },
  ],
})
