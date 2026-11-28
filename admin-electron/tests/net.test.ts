import assert from 'node:assert/strict'
import { test } from 'node:test'
import { TimeoutError, TtlCache, errorMessage, fetchWithTimeout, safeJsonParse } from '../src/net.ts'

test('safeJsonParse drops prototype-polluting keys', () => {
  const parsed = safeJsonParse<Record<string, unknown>>(
    '{"ok":1,"__proto__":{"polluted":true},"a":{"constructor":{"x":1},"prototype":2,"keep":[{"__proto__":1,"y":2}]}}',
  )
  assert.deepEqual(Object.keys(parsed).sort(), ['a', 'ok'])
  assert.deepEqual(Object.keys(parsed.a as object), ['keep'])
  assert.equal(({} as Record<string, unknown>).polluted, undefined)
  assert.equal(Object.getPrototypeOf(parsed), Object.prototype)
  const merged = Object.assign({}, parsed) as Record<string, unknown>
  assert.equal(merged.polluted, undefined)
})

const hanging: typeof fetch = (_url, init) =>
  new Promise((_resolve, reject) => init?.signal?.addEventListener('abort', () => reject(new Error('aborted'))))

test('fetchWithTimeout aborts a request that never answers', async () => {
  await assert.rejects(fetchWithTimeout('http://x', {}, 30, async (r) => r, hanging), TimeoutError)
})

test('fetchWithTimeout also covers a body that never finishes', async () => {
  const slowBody: typeof fetch = async (_url, init) =>
    new Response(new ReadableStream({
      start(controller) {
        init?.signal?.addEventListener('abort', () => controller.error(new Error('aborted')))
      },
    }))
  await assert.rejects(fetchWithTimeout('http://x', {}, 30, (r) => r.text(), slowBody), TimeoutError)
})

test('fetchWithTimeout returns the body and passes through network errors', async () => {
  const ok: typeof fetch = async () => new Response('hello')
  assert.equal(await fetchWithTimeout('http://x', {}, 1000, (r) => r.text(), ok), 'hello')
  const down: typeof fetch = async () => { throw new TypeError('ECONNREFUSED') }
  await assert.rejects(fetchWithTimeout('http://x', {}, 1000, (r) => r.text(), down), TypeError)
})

test('TtlCache shares in-flight requests, expires and clears', async () => {
  let now = 0
  let calls = 0
  const cache = new TtlCache(100, () => now)
  const load = async () => ++calls
  const [a, b] = await Promise.all([cache.get('k', load), cache.get('k', load)])
  assert.deepEqual([a, b, calls], [1, 1, 1])
  now = 99
  assert.equal(await cache.get('k', load), 1)
  now = 101
  assert.equal(await cache.get('k', load), 2)
  cache.clear()
  assert.equal(await cache.get('k', load), 3)
})

test('TtlCache does not cache failures', async () => {
  const cache = new TtlCache(1000)
  await assert.rejects(cache.get('k', async () => { throw new Error('boom') }))
  assert.equal(await cache.get('k', async () => 'fine'), 'fine')
})

test('errorMessage maps API error shapes to readable text', () => {
  assert.equal(errorMessage(403, '{"detail":"Нужни са администраторски права."}', null), 'Нужни са администраторски права.')
  assert.equal(errorMessage(429, '{"detail":"Твърде много заявки."}', '30'), 'Твърде много заявки. (опитай след 30 s)')
  assert.equal(errorMessage(503, '{"detail":{"message":"AI не е настроено"}}', null), 'AI не е настроено')
  assert.equal(errorMessage(422, '{"detail":"Невалидни данни.","errors":[{"field":"cities","message":"x"}]}', null), 'Невалидни данни. cities: x')
  assert.equal(errorMessage(502, '<html>proxy</html>', null), 'Грешка 502')
})
