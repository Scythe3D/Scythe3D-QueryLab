import process from 'node:process'
import { defineConfig, devices } from '@playwright/test'

export default defineConfig({
  testDir: './tests',
  timeout: 60_000,
  expect: { timeout: 10_000 },
  fullyParallel: false,
  workers: 1,
  reporter: [['list']],
  use: {
    baseURL: process.env.QUERYLAB_E2E_URL || 'http://127.0.0.1:5176',
    channel: 'msedge',
    trace: 'retain-on-failure',
    screenshot: 'only-on-failure',
  },
  projects: [{ name: 'edge', use: { ...devices['Desktop Chrome'] } }],
  webServer: [
    {
      command: 'cmd /c ..\\scripts\\e2e-backend.bat',
      url: 'http://127.0.0.1:8021/api/health',
      reuseExistingServer: !process.env.CI,
      timeout: 60_000,
    },
    {
      command: 'cmd /c ..\\scripts\\e2e-frontend.bat',
      url: 'http://127.0.0.1:5176',
      reuseExistingServer: !process.env.CI,
      timeout: 60_000,
    },
  ],
})
