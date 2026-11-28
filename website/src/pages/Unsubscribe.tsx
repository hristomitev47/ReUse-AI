import { Loader2, MailX } from 'lucide-react'
import { useState } from 'react'
import type { FormEvent } from 'react'
import { useSearchParams } from 'react-router-dom'
import { postJson, RequestError } from '../lib/api'
import { CONTACT_EMAIL, LIMITS } from '../lib/logic'
import { Mascot } from '../site/Layout'

export default function Unsubscribe() {
  const token = useSearchParams()[0].get('token')
  const [email, setEmail] = useState('')
  const [busy, setBusy] = useState(false)
  const [done, setDone] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)

  async function send(path: string, body: unknown, success: string) {
    setBusy(true)
    setError(null)
    try {
      await postJson(path, body)
      setDone(success)
    } catch (e) {
      setError(e instanceof RequestError ? e.message : 'Неочаквана грешка.')
    } finally {
      setBusy(false)
    }
  }

  function requestLink(e: FormEvent) {
    e.preventDefault()
    void send('/api/public/unsubscribe-request', { email: email.trim() },
      'Ако този адрес е абониран, изпратихме до него линк за отписване. Провери и папка „Спам“.')
  }

  // Нарочно с бутон: скенерите на пощата отварят линкове, но не натискат бутони.
  const confirmToken = () => send('/api/auth/unsubscribe', { token }, 'Готово — няма да получаваш информационни имейли.')

  return (
    <div className="mx-auto max-w-md px-4 py-16 text-center">
      <Mascot className="mx-auto h-28 w-28" />
      <h1 className="mt-4 text-3xl font-extrabold">Отписване от имейли</h1>
      <p className="mt-2 text-sm text-muted">Спираме само информационните имейли. Кодовете за вход и важните известия за профила остават.</p>

      <div className="mt-8" aria-live="polite">
        {done ? (
          <p role="status" className="rounded-2xl bg-sage-soft p-4 text-sm">{done}</p>
        ) : token ? (
          <button type="button" onClick={confirmToken} disabled={busy} className="inline-flex items-center gap-2 rounded-2xl bg-sage px-6 py-3 font-semibold text-card disabled:opacity-60">
            {busy ? <Loader2 size={18} className="animate-spin" /> : <MailX size={18} />}Отпиши ме
          </button>
        ) : (
          <form onSubmit={requestLink} className="space-y-3 rounded-3xl border border-line bg-card p-6 text-left">
            <label className="block text-sm font-medium">Твоят имейл
              <input type="email" required maxLength={LIMITS.email} value={email} onChange={(e) => setEmail(e.target.value)}
                className="mt-1 w-full rounded-xl border border-line bg-canvas px-3.5 py-2.5 text-sm outline-none focus:border-sage" />
            </label>
            <button type="submit" disabled={busy} className="flex w-full items-center justify-center gap-2 rounded-2xl bg-sage px-5 py-3 font-semibold text-card disabled:opacity-60">
              {busy ? <Loader2 size={18} className="animate-spin" /> : <MailX size={18} />}Изпрати ми линк за отписване
            </button>
          </form>
        )}
        {error && <p role="alert" className="mt-3 rounded-xl bg-clay-soft p-3 text-sm">{error}</p>}
      </div>
      <p className="mt-6 text-xs text-muted">Можеш и от приложението (Профил → Имейл предпочитания) или на {CONTACT_EMAIL}.</p>
    </div>
  )
}
