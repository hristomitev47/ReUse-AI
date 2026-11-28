import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'
import { defineConfig, loadEnv } from 'vite'
import type { Plugin } from 'vite'

/** CSP като <meta> само в билда (dev сървърът на Vite има нужда от inline скриптове). */
function contentSecurityPolicy(apiUrl: string): Plugin {
  const origins = [...new Set([new URL(apiUrl).origin, 'http://127.0.0.1:8000', 'http://localhost:8000'])].join(' ')
  const policy = [
    "default-src 'self'",
    "script-src 'self'",
    "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com",
    'font-src https://fonts.gstatic.com',
    `img-src 'self' data: blob: ${origins}`,
    `connect-src ${origins}`,
    "object-src 'none'",
    "base-uri 'none'",
    "form-action 'none'",
    "frame-src 'none'",
  ].join('; ')
  return {
    name: 'reuseai-csp',
    apply: 'build',
    transformIndexHtml: () => [
      { tag: 'meta', attrs: { 'http-equiv': 'Content-Security-Policy', content: policy }, injectTo: 'head-prepend' },
    ],
  }
}

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, '.', 'VITE_')
  return {
    base: './', // нужно за file:// в Electron
    plugins: [react(), tailwindcss(), contentSecurityPolicy(env.VITE_API_BASE_URL ?? 'http://127.0.0.1:8000')],
  }
})
