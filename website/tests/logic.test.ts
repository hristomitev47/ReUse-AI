import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { test } from 'node:test'
import {
  CONTACT_EMAIL, isApkResponse, isLocalOnlyApi, parseApkInfo, parseStats, requestErrorText, TURNSTILE_TEST_SITE_KEY, turnstileSiteKey, validateApplication,
} from '../src/lib/logic.ts'

const good = { full_name: 'Мария', email: 'maria@example.com', city: '', reason: 'Искам да помагам.', experience: '' }

test('stats are accepted only as three non-negative numbers', () => {
  assert.deepEqual(parseStats({ items_scanned: 6, co2_saved_kg: 12.5, hub_ideas: 3, extra: 'x' }), { items_scanned: 6, co2_saved_kg: 12.5, hub_ideas: 3 })
  for (const bad of [null, 'html', {}, { items_scanned: '6', co2_saved_kg: 1, hub_ideas: 1 }, { items_scanned: -1, co2_saved_kg: 1, hub_ideas: 1 }]) {
    assert.equal(parseStats(bad), null)
  }
})

test('application form validation mirrors the server limits', () => {
  assert.equal(validateApplication(good), null)
  for (const change of [{ full_name: 'a' }, { full_name: '<b>' }, { email: 'x' }, { email: 'a@b' }, { email: 'a b@c.bg' }, { city: 'a' }, { reason: 'кратко' }]) {
    assert.notEqual(validateApplication({ ...good, ...change }), null, JSON.stringify(change))
  }
})

test('error messages are readable Bulgarian and never technical', () => {
  assert.match(requestErrorText(0, null), /Няма връзка/)
  assert.match(requestErrorText(429, '3600'), /60 мин/)
  assert.match(requestErrorText(429, '45'), /45 сек/)
  assert.match(requestErrorText(500, null), /Сървърът не отговаря/)
})

test('a missing APK served as the SPA page is not offered for download', () => {
  assert.equal(isApkResponse(200, 'application/vnd.android.package-archive'), true)
  assert.equal(isApkResponse(200, 'text/html; charset=utf-8'), false)
  assert.equal(isApkResponse(404, null), false)
})

test('apk build info and development-only builds are recognised', () => {
  const info = { builtAt: '2026-11-28T10:00:00Z', sizeBytes: 1, sha256: 'ab', apiUrl: 'http://10.0.2.2:8000/' }
  assert.deepEqual(parseApkInfo(info), info)
  assert.equal(parseApkInfo({ ...info, sizeBytes: 'x' }), null)
  assert.equal(isLocalOnlyApi(info.apiUrl), true)
  assert.equal(isLocalOnlyApi('https://api.reuse-ai.example/'), true)
  assert.equal(isLocalOnlyApi('https://api.reuseai.bg/'), false)
})

test('the Turnstile test key is only a development fallback', () => {
  assert.equal(turnstileSiteKey('real-key', false), 'real-key')
  assert.equal(turnstileSiteKey('', true), TURNSTILE_TEST_SITE_KEY)
  assert.equal(turnstileSiteKey(undefined, false), null)
})

test('policies cover every website route and name the project address', () => {
  const policies = JSON.parse(readFileSync(new URL('../src/content/policies.json', import.meta.url), 'utf8'))
  assert.equal(policies.contact, CONTACT_EMAIL)
  const ids = policies.documents.map((d: { id: string }) => d.id)
  assert.deepEqual(ids, ['privacy', 'terms', 'refund', 'cookies', 'delete_data'])
  for (const document of policies.documents) {
    assert.ok(JSON.stringify(document).includes(CONTACT_EMAIL), `${document.id} lists the contact address`)
  }
})
