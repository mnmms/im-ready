/// <reference types="vitest/config" />
import { fileURLToPath } from 'node:url'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  resolve: {
    alias: {
      // the MediaPipe WASM engine shipped inside the npm package; its `exports` hide this folder, so it gets a name
      // here and src/vision/observer.ts imports the files as build assets (served by us, not a CDN)
      '@mediapipe-wasm': fileURLToPath(new URL('./node_modules/@mediapipe/tasks-vision/wasm', import.meta.url)),
    },
  },
  test: { environment: 'jsdom' },
})
