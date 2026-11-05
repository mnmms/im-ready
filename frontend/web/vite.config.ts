/// <reference types="vitest/config" />
import { createReadStream, readdirSync, readFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import react from '@vitejs/plugin-react'
import { defineConfig, type Plugin } from 'vite'

// The MediaPipe WASM engine ships inside the npm package (its `exports` hide the folder). It is served by us under
// /mediapipe-wasm/, not from a CDN, so it always matches the installed library (src/vision/observer.ts, F10-2).
const WASM_DIR = fileURLToPath(new URL('./node_modules/@mediapipe/tasks-vision/wasm', import.meta.url))
const WASM_PATH = 'mediapipe-wasm'

function mediapipeWasm(): Plugin {
  return {
    name: 'mediapipe-wasm',
    // dev: answer /mediapipe-wasm/<file> straight from node_modules
    configureServer(server) {
      server.middlewares.use(`/${WASM_PATH}/`, (req, res, next) => {
        const name = (req.url ?? '').split('?')[0].replace(/^\//, '')
        if (!readdirSync(WASM_DIR).includes(name)) return next()
        res.setHeader('Content-Type', name.endsWith('.wasm') ? 'application/wasm' : 'text/javascript')
        createReadStream(`${WASM_DIR}/${name}`).pipe(res)
      })
    },
    // build: copy the same files into the output under the same path
    generateBundle() {
      for (const name of readdirSync(WASM_DIR)) {
        this.emitFile({ type: 'asset', fileName: `${WASM_PATH}/${name}`, source: readFileSync(`${WASM_DIR}/${name}`) })
      }
    },
  }
}

// https://vite.dev/config/
export default defineConfig({
  plugins: [react(), mediapipeWasm()],
  // bundled when the dev server starts: found later (the upload screen preloads it), Vite would reload the page
  optimizeDeps: { include: ['@mediapipe/tasks-vision'] },
  test: { environment: 'jsdom' },
})
