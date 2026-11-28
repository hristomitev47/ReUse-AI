import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { test } from 'node:test'
import {
  NSI_2024,
  RECYCLING_SHARE_PERCENT,
  WASTE_COMPARISONS,
  WASTE_METRICS,
} from '../src/content/wasteStats'
import {
  COOKIE_CONSENT_NAME,
  acceptAllPreferences,
  buildSetCookieString,
  canUseFunctionalStorage,
  createCookiePreferences,
  essentialOnlyPreferences,
  parseCookieConsent,
  readCookieFromHeader,
  serializeCookieConsent,
} from '../src/lib/cookies'
import {
  CONTACT_EMAIL,
  calculateSharePercent,
  formatBgNumber,
  isApkResponse,
  isLocalOnlyApi,
  parseApkInfo,
  parseStats,
  requestErrorText,
  validateApplication,
  validatePhone,
} from '../src/lib/logic'

const good = {
  full_name: 'Мария',
  email: 'maria@example.com',
  phone: '',
  city: '',
  reason: 'Искам да помагам.',
  experience: '',
}

test('stats are accepted only as three non-negative numbers', () => {
  assert.deepEqual(parseStats({ items_scanned: 6, co2_saved_kg: 12.5, hub_ideas: 3, extra: 'x' }), {
    items_scanned: 6,
    co2_saved_kg: 12.5,
    hub_ideas: 3,
  })
  for (const bad of [
    null,
    'html',
    {},
    { items_scanned: '6', co2_saved_kg: 1, hub_ideas: 1 },
    { items_scanned: -1, co2_saved_kg: 1, hub_ideas: 1 },
  ]) {
    assert.equal(parseStats(bad), null)
  }
})

test('application form validation mirrors the server limits', () => {
  assert.equal(validateApplication(good), null)
  assert.equal(validateApplication({ ...good, phone: '+359 888 123 456' }), null)
  assert.equal(validateApplication({ ...good, phone: '0888-123-456' }), null)
  assert.equal(validatePhone('(02) 987 6543'), null)
  for (const change of [
    { full_name: 'a' },
    { full_name: '<b>' },
    { email: 'x' },
    { email: 'a@b' },
    { email: 'a b@c.bg' },
    { phone: '123' },
    { phone: '+359 888 abc' },
    { phone: '088+1234567' },
    { phone: '1234567890123456' },
    { city: 'a' },
    { reason: 'кратко' },
  ]) {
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
  const info = {
    builtAt: '2026-11-28T10:00:00Z',
    sizeBytes: 1,
    sha256: 'ab',
    apiUrl: 'http://10.0.2.2:8000/',
  }
  assert.deepEqual(parseApkInfo(info), info)
  assert.equal(parseApkInfo({ ...info, sizeBytes: 'x' }), null)
  assert.equal(isLocalOnlyApi(info.apiUrl), true)
  assert.equal(isLocalOnlyApi('https://api.reuse-ai.example/'), true)
  assert.equal(isLocalOnlyApi('https://api.reuseai.bg/'), false)
})

test('policies cover every website route and name the project address', () => {
  const policies = JSON.parse(
    readFileSync(new URL('../src/content/policies.json', import.meta.url), 'utf8'),
  )
  assert.equal(policies.contact, CONTACT_EMAIL)
  const ids = policies.documents.map((d: { id: string }) => d.id)
  assert.deepEqual(ids, ['privacy', 'terms', 'refund', 'cookies', 'delete_data'])
  for (const document of policies.documents) {
    assert.ok(
      JSON.stringify(document).includes(CONTACT_EMAIL),
      `${document.id} lists the contact address`,
    )
  }
})

test('cookie consent round-trips cleanly and always enforces essential=true', () => {
  const fixedDate = new Date('2026-11-28T10:00:00.000Z')
  const custom = createCookiePreferences({ functional: true, analytics: false }, fixedDate)
  assert.equal(custom.essential, true)
  assert.equal(custom.functional, true)
  assert.equal(custom.analytics, false)

  const cookieLine = buildSetCookieString(custom, 3600)
  assert.match(cookieLine, new RegExp(`^${COOKIE_CONSENT_NAME}=`))
  assert.match(cookieLine, /SameSite=Lax/)
  assert.match(cookieLine, /Max-Age=3600/)

  const extracted = readCookieFromHeader(`other=1; ${COOKIE_CONSENT_NAME}=${serializeCookieConsent(custom)}`, COOKIE_CONSENT_NAME)
  assert.deepEqual(parseCookieConsent(extracted), custom)

  assert.equal(canUseFunctionalStorage(null), false)
  assert.equal(canUseFunctionalStorage(essentialOnlyPreferences(fixedDate)), false)
  assert.equal(canUseFunctionalStorage(acceptAllPreferences(fixedDate)), true)
})

test('malformed or outdated cookie consent values are safely rejected', () => {
  for (const invalid of [
    null,
    undefined,
    '',
    'not-json',
    JSON.stringify({ version: 99, essential: true, functional: true, analytics: true, updatedAt: '2026-11-28' }),
    JSON.stringify({ version: 1, essential: true, functional: 'yes', analytics: false, updatedAt: '2026-11-28' }),
    JSON.stringify({ version: 1, essential: true, functional: false, analytics: false, updatedAt: '' }),
  ]) {
    assert.equal(parseCookieConsent(invalid), null)
  }
})

test('Bulgarian waste statistics calculations match official NSI and Eurostat figures', () => {
  assert.equal(calculateSharePercent(281, 3192), 8.8)
  assert.equal(RECYCLING_SHARE_PERCENT, 8.8)
  assert.equal(NSI_2024.perCapitaKg, 496)
  assert.equal(WASTE_METRICS.length, 4)
  assert.equal(WASTE_COMPARISONS.length, 2)
  assert.equal(calculateSharePercent(10, 0), 0)
  assert.equal(formatBgNumber(2881), '2\u00A0881')
  assert.equal(formatBgNumber(91.4), '91,4')
})

test('theme helpers resolve saved preference, system fallback, and toggle cleanly', async () => {
  const { nextTheme, parseTheme, resolveInitialTheme } = await import('../src/lib/theme')
  assert.equal(parseTheme('dark'), 'dark')
  assert.equal(parseTheme('light'), 'light')
  assert.equal(parseTheme('sepia'), null)
  assert.equal(resolveInitialTheme('dark', false), 'dark')
  assert.equal(resolveInitialTheme(null, true), 'dark')
  assert.equal(resolveInitialTheme(null, false), 'light')
  assert.equal(nextTheme('light'), 'dark')
  assert.equal(nextTheme('dark'), 'light')
})

test('scroll progress math clamps cleanly and illuminates phrases sequentially', async () => {
  const {
    clamp01,
    computeHeroExitProgress,
    computePageProgress,
    computePhraseOpacity,
    computeSectionProgress,
  } = await import('../src/lib/scrollMath')
  assert.equal(clamp01(-0.5), 0)
  assert.equal(clamp01(1.5), 1)
  assert.equal(clamp01(Number.NaN), 0)
  assert.equal(computeHeroExitProgress(0, 600), 0)
  assert.equal(computeHeroExitProgress(-300, 600), 0.5)
  assert.equal(computeSectionProgress(900, 300, 900), 0)
  assert.equal(computeSectionProgress(-300, 300, 900), 1)
  assert.equal(computePageProgress(0, 2000, 900), 0)
  assert.equal(computePageProgress(1100, 2000, 900), 1)
  const firstAtMid = computePhraseOpacity(0.35, 0, 3)
  const lastAtMid = computePhraseOpacity(0.35, 2, 3)
  assert.ok(firstAtMid > lastAtMid, 'earlier phrases illuminate before later ones')
  assert.equal(computePhraseOpacity(1, 2, 3), 1)
})
