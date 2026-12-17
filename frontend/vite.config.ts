import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

const backendTarget = process.env.VITE_BACKEND_URL || 'http://127.0.0.1:8000'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      '/api': {
        target: backendTarget,
        changeOrigin: true,
      },
      '/customer': {
        target: backendTarget,
        changeOrigin: true,
      },
      '/static': {
        target: backendTarget,
        changeOrigin: true,
      },
      '/ingredients': {
        target: backendTarget,
        changeOrigin: true,
      },
      '/inventory': {
        target: backendTarget,
        changeOrigin: true,
      },
      '/inventory-transactions': {
        target: backendTarget,
        changeOrigin: true,
      },
      '/kitchen': {
        target: backendTarget,
        changeOrigin: true,
      },
      '/suppliers': {
        target: backendTarget,
        changeOrigin: true,
      },
      '/purchase-orders': {
        target: backendTarget,
        changeOrigin: true,
      },
      '/ai': {
        target: backendTarget,
        changeOrigin: true,
      },
    },
  },
})
