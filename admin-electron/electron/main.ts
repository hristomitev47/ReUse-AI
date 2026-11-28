import { app, BrowserWindow, session } from 'electron'
import path from 'node:path'

/** Dev сървър се приема само в неопакован билд и само ако е на този компютър. */
function localDevUrl(): string | undefined {
  const raw = process.env.VITE_DEV_SERVER_URL
  if (!raw || app.isPackaged) return undefined
  const { protocol, hostname } = new URL(raw)
  return protocol === 'http:' && (hostname === 'localhost' || hostname === '127.0.0.1') ? raw : undefined
}

const devUrl = localDevUrl()

function createWindow() {
  const win = new BrowserWindow({
    width: 1440,
    height: 900,
    backgroundColor: '#F5F6F0',
    title: 'ReUse AI — Админ панел',
    webPreferences: {
      preload: path.join(__dirname, 'preload.js'),
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: true,
      webviewTag: false,
    },
  })
  if (devUrl) win.loadURL(devUrl)
  else win.loadFile(path.join(__dirname, '../dist/index.html'))
}

// Същата политика се вгражда и като <meta> при билд (vite.config.mts) — за file:// важи именно тя.
const csp = [
  "default-src 'self'",
  "script-src 'self'",
  "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com",
  "font-src https://fonts.gstatic.com",
  "img-src 'self' data: blob: http://127.0.0.1:8000 http://localhost:8000",
  "connect-src http://127.0.0.1:8000 http://localhost:8000",
  "object-src 'none'",
  "base-uri 'none'",
  "form-action 'none'",
  "frame-src 'none'",
  "frame-ancestors 'none'",
].join('; ')

// Никакви нови прозорци, навигация навън или <webview>.
app.on('web-contents-created', (_event, contents) => {
  contents.setWindowOpenHandler(() => ({ action: 'deny' }))
  contents.on('will-navigate', (event, url) => {
    if (url !== contents.getURL()) event.preventDefault()
  })
  contents.on('will-attach-webview', (event) => event.preventDefault())
})

app.whenReady().then(() => {
  // Приложението не ползва камера, микрофон, известия, местоположение и т.н.
  session.defaultSession.setPermissionRequestHandler((_contents, _permission, callback) => callback(false))
  session.defaultSession.setPermissionCheckHandler(() => false)
  if (!devUrl) {
    session.defaultSession.webRequest.onHeadersReceived((details, cb) => {
      cb({ responseHeaders: { ...details.responseHeaders, 'Content-Security-Policy': [csp] } })
    })
  }
  createWindow()
})
app.on('window-all-closed', () => {
  if (process.platform !== 'darwin') app.quit()
})
