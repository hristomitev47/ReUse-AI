import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'
import { defineConfig } from 'vite'

export default defineConfig({
  base: './', // нужно за file:// в Electron
  plugins: [react(), tailwindcss()],
})
