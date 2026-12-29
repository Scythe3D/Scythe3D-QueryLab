import { defineConfig } from 'vitest/config'
import react from '@vitejs/plugin-react'

export default defineConfig({
  base: process.env.VITE_BASE_PATH || '/',
  plugins: [react()],
  server: {
    host: '127.0.0.1',
    port: 5175,
    proxy: {
      '/api': {
        target: process.env.QUERYLAB_API_TARGET || 'http://127.0.0.1:8020',
        changeOrigin: false,
      },
    },
  },
  preview: {
    host: '127.0.0.1',
    port: 5176,
    strictPort: true,
    proxy: {
      '/api': {
        target: process.env.QUERYLAB_API_TARGET || 'http://127.0.0.1:8021',
        changeOrigin: false,
      },
    },
  },
  test: {
    environment: 'jsdom',
    globals: true,
    setupFiles: './src/test/setup.ts',
    css: false,
    exclude: ['node_modules/**', 'dist/**', 'tests/**'],
  },
})
