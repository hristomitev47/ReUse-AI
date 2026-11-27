import { contextBridge } from 'electron'

// Phase 1: няма IPC канали — само маркер, че приложението работи в Electron.
contextBridge.exposeInMainWorld('reuseAdmin', { isElectron: true })
