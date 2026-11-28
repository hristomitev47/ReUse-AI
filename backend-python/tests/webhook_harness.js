// Runs scripts/google-apps-script-email.js unchanged, with stand-ins for Google's services.
// POST /exec answers 302 -> GET /echo (as Apps Script does). GET /sent lists the "sent" mail.
'use strict'
const fs = require('node:fs')
const http = require('node:http')
const vm = require('node:vm')
const crypto = require('node:crypto')

const sent = []
const cache = new Map()
const replies = new Map()
let secret = process.env.WEBHOOK_SECRET || ''
let quota = Number(process.env.QUOTA ?? 100)

const sandbox = {
  console: { log() {}, error() {} },
  PropertiesService: { getScriptProperties: () => ({ getProperty: () => secret || null }) },
  Utilities: {
    Charset: { UTF_8: 'utf8' },
    // Google връща масив от байтове със знак (-128..127)
    computeHmacSha256Signature: (text, key) => Array.from(new Int8Array(crypto.createHmac('sha256', key).update(text, 'utf8').digest())),
  },
  LockService: { getScriptLock: () => ({ waitLock() {}, releaseLock() {} }) },
  CacheService: { getScriptCache: () => ({ get: (k) => cache.get(k) ?? null, put: (k, v) => cache.set(k, v) }) },
  MailApp: { getRemainingDailyQuota: () => quota, sendEmail: (m) => { sent.push(m); quota -= 1 } },
  ContentService: { MimeType: { JSON: 'json' }, createTextOutput: (text) => ({ text, setMimeType() { return this } }) },
}
vm.createContext(sandbox)
vm.runInContext(fs.readFileSync(process.argv[2], 'utf8'), sandbox)

const server = http.createServer((req, res) => {
  const chunks = []
  req.on('data', (c) => chunks.push(c))
  req.on('end', () => {
    if (req.method === 'POST' && req.url === '/exec') {
      const output = sandbox.doPost({ postData: { contents: Buffer.concat(chunks).toString('utf8') } })
      const id = String(replies.size + 1)
      replies.set(id, output.text)
      res.writeHead(302, { Location: `http://127.0.0.1:${server.address().port}/echo?id=${id}` }).end()
    } else if (req.url.startsWith('/echo?id=')) {
      res.writeHead(200, { 'Content-Type': 'application/json' }).end(replies.get(req.url.slice(9)))
    } else if (req.url === '/sent') {
      res.writeHead(200, { 'Content-Type': 'application/json' }).end(JSON.stringify(sent))
    } else {
      res.writeHead(404).end()
    }
  })
})
server.listen(0, '127.0.0.1', () => process.stdout.write(`${server.address().port}\n`))
