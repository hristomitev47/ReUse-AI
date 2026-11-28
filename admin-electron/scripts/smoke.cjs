// Стартира ИСТИНСКИЯ dist-electron/main.js и проверява защитите в живия прозорец:  npm run smoke
const path = require('node:path')
const { app } = require('electron')

const consoleErrors = []
const timeout = setTimeout(() => {
  console.error('SMOKE FAIL: timeout')
  app.exit(1)
}, 30000)

app.on('browser-window-created', (_event, win) => {
  win.hide()
  win.webContents.on('console-message', (event) => {
    if (event.level === 'error') consoleErrors.push(event.message)
  })
  win.webContents.once('did-finish-load', async () => {
    await new Promise((resolve) => setTimeout(resolve, 1500))
    const page = await win.webContents.executeJavaScript(`new Promise((resolve) => {
      const violations = []
      document.addEventListener('securitypolicyviolation', (e) => violations.push(e.effectiveDirective))
      const inline = document.createElement('script')
      inline.textContent = 'window.__inlineRan = true'
      document.body.appendChild(inline)
      fetch('https://example.com/').catch(() => {})
      const popupBlocked = window.open('https://example.com/') === null
      const before = location.href
      location.href = 'https://example.com/'
      setTimeout(() => resolve({
        loginShown: document.body.innerText.includes('ReUse AI'),
        requireType: typeof require,
        processType: typeof process,
        bridge: window.reuseAdmin?.isElectron === true,
        inlineScriptBlocked: window.__inlineRan !== true,
        externalFetchBlocked: violations.includes('connect-src'),
        popupBlocked,
        navigationBlocked: location.href === before,
        cspMeta: !!document.querySelector('meta[http-equiv="Content-Security-Policy"]'),
      }), 1000)
    })`)
    const prefs = win.webContents.getLastWebPreferences()
    const checks = {
      ...page,
      requireType: page.requireType === 'undefined',
      processType: page.processType === 'undefined',
      contextIsolation: prefs.contextIsolation === true,
      nodeIntegrationOff: prefs.nodeIntegration === false,
      sandbox: prefs.sandbox === true,
    }
    // Очакваните грешки в конзолата са само от умишлените нарушения по-горе.
    const unexpected = consoleErrors.filter((m) => !m.includes('Content Security Policy') && !m.includes('example.com'))
    const failed = Object.entries(checks).filter(([, ok]) => !ok).map(([name]) => name)
    for (const [name, ok] of Object.entries(checks)) console.log(`${ok ? 'PASS' : 'FAIL'} ${name}`)
    for (const message of unexpected) console.log('FAIL console:', message)
    clearTimeout(timeout)
    console.log(failed.length || unexpected.length ? 'SMOKE FAIL' : `SMOKE OK (${Object.keys(checks).length} checks)`)
    app.exit(failed.length || unexpected.length ? 1 : 0)
  })
})

require(path.join(__dirname, '..', 'dist-electron', 'main.js'))
