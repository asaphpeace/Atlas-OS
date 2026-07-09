import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

// PROXY_TARGET lets this run unchanged both bare-metal (localhost:8000) and
// inside docker-compose, where the backend is reached by service name, not
// localhost.
const proxyTarget = process.env.PROXY_TARGET || 'http://localhost:8000'

// USE_POLLING enables polling-based file watching — Docker Desktop's bind
// mounts on Windows don't reliably forward inotify events into the Linux
// container, so without this, host-side edits silently don't trigger HMR.
const usePolling = process.env.USE_POLLING === 'true'

export default defineConfig({
  plugins: [vue()],
  server: {
    host: true, // bind 0.0.0.0 so the container is reachable from outside itself
    port: 5180,
    proxy: {
      '/api': proxyTarget,
    },
    watch: usePolling ? { usePolling: true, interval: 300 } : undefined,
  },
})
