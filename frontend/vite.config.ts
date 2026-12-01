import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// QORVEX frontend build configuration.
// The dev server proxies /api to the FastAPI backend so the browser never needs
// to know a backend port, and the production build is served by FastAPI itself.
export default defineConfig({
  plugins: [react()],
  server: {
    host: '0.0.0.0',
    port: 5173,
    strictPort: true,
    proxy: {
      '/api': {
        target: process.env.QORVEX_API_URL || 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
    },
    allowedHosts: true,
  },
  preview: {
    host: '0.0.0.0',
    allowedHosts: true,
  },
  build: {
    outDir: 'dist',
    sourcemap: false,
    chunkSizeWarningLimit: 4000,
    rollupOptions: {
      output: {
        manualChunks: {
          plotly: ['plotly.js-basic-dist-min'],
          molstar: ['3dmol'],
          vendor: ['react', 'react-dom', 'react-router-dom'],
        },
      },
    },
  },
})
