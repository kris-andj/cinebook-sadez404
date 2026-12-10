import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

// V razvoju (npm run dev) gredo vse zahteve /api/* na API Gateway (vrata 8000)
export default defineConfig({
  plugins: [vue()],
  server: {
    port: 5173,
    proxy: {
      '/api': 'http://localhost:8000',
    },
  },
})
