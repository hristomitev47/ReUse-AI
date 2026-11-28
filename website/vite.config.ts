import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { readFileSync, writeFileSync } from 'node:fs'
import { fileURLToPath, URL } from 'node:url'
import { defineConfig, loadEnv } from 'vite'
import type { Plugin } from 'vite'

const TURNSTILE = 'https://challenges.cloudflare.com'

/** CSP само в билда (dev сървърът на Vite има нужда от inline скриптове). Попълва и dist/_headers. */
function contentSecurityPolicy(apiUrl: string): Plugin {
  const connect = ["'self'", ...(apiUrl ? [new URL(apiUrl).origin] : [])].join(' ')
  const policy = [
    "default-src 'self'",
    `script-src 'self' ${TURNSTILE}`,
    "style-src 'self' 'unsafe-inline'", // motion и Tailwind задават inline стилове
    "img-src 'self' data:",
    "font-src 'self'",
    `connect-src ${connect} ${TURNSTILE}`,
    "object-src 'none'",
    "base-uri 'self'",
    "form-action 'self'",
    `frame-src ${TURNSTILE}`,
  ].join('; ')
  return {
    name: 'reuseai-csp',
    apply: 'build',
    closeBundle() {
      const file = fileURLToPath(new URL('./dist/_headers', import.meta.url))
      writeFileSync(file, readFileSync(file, 'utf8').replaceAll('__API_ORIGIN__', apiUrl ? new URL(apiUrl).origin : ''))
    },
    transformIndexHtml: () => [
      { tag: 'meta', attrs: { 'http-equiv': 'Content-Security-Policy', content: policy }, injectTo: 'head-prepend' },
    ],
  }
}

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, '.', 'VITE_')
  // В разработка /api се препраща към локалния бекенд — без CORS настройки.
  const proxy = { '/api': { target: 'http://127.0.0.1:8000', changeOrigin: true } }
  return {
    plugins: [react(), tailwindcss(), contentSecurityPolicy(env.VITE_API_BASE_URL ?? '')],
    build: { assetsInlineLimit: 0 }, // вграждане като data: се блокира от CSP (font-src 'self')
    resolve: { alias: { '@': fileURLToPath(new URL('./src', import.meta.url)) } },
    server: { port: 5174, strictPort: true, proxy, fs: { allow: ['..'] } }, // '..' заради ../shared/policies.json
    preview: { port: 4174, strictPort: true, proxy },
  }
})
