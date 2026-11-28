import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { fileURLToPath, URL } from 'node:url'
import { defineConfig, loadEnv } from 'vite'
import type { Plugin } from 'vite'

/** CSP само в билда (dev сървърът на Vite има нужда от inline скриптове). */
function contentSecurityPolicy(apiUrl: string): Plugin {
  const connect = ["'self'", ...(apiUrl ? [new URL(apiUrl).origin] : [])].join(' ')
  const policy = [
    "default-src 'self'",
    "script-src 'self'",
    "style-src 'self' 'unsafe-inline'", // motion и Tailwind задават inline стилове
    "img-src 'self' data:",
    "font-src 'self'",
    `connect-src ${connect}`,
    "object-src 'none'",
    "base-uri 'self'",
    "form-action 'self'",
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
  // В разработка /api се препраща към локалния бекенд — без CORS настройки.
  const proxy = { '/api': { target: 'http://127.0.0.1:8000', changeOrigin: true } }
  return {
    plugins: [react(), tailwindcss(), contentSecurityPolicy(env.VITE_API_URL ?? '')],
    build: { assetsInlineLimit: 0 }, // вграждане като data: се блокира от CSP (font-src 'self')
    resolve: { alias: { '@': fileURLToPath(new URL('./src', import.meta.url)) } },
    server: { port: 5174, strictPort: true, proxy, fs: { allow: ['..'] } }, // '..' заради ../shared/policies.json
    preview: { port: 4174, strictPort: true, proxy },
  }
})
