import { MailX } from 'lucide-react'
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

  function requestLink(event: FormEvent) {
    event.preventDefault()
    void send(
      '/api/public/unsubscribe-request',
      { email: email.trim() },
      'Ако този адрес е абониран, изпратихме до него линк за отписване. Провери и папка „Спам“.',
    )
  }

  // Нарочно с бутон: скенерите на пощата отварят линкове, но не натискат бутони.
  const confirmToken = () =>
    send('/api/auth/unsubscribe', { token }, 'Готово — няма да получаваш информационни имейли.')

  return (
    <div className="mx-auto max-w-md px-4 py-16 text-center sm:px-6 animate-fade-up">
      <Mascot className="mx-auto h-24 w-24" />
      <h1 className="mt-5 text-2xl font-bold tracking-tight text-ink sm:text-3xl">
        Отписване от имейли
      </h1>
      <p className="mt-2 text-sm text-muted">
        Спираме само информационните имейли. Кодовете за вход и важните известия за профила остават.
      </p>

      <div className="mt-8" aria-live="polite">
        {done ? (
          <p role="status" className="rounded-xl border border-line bg-sage-soft p-4 text-sm text-ink">
            {done}
          </p>
        ) : token ? (
          <button
            type="button"
            onClick={confirmToken}
            disabled={busy}
            className="inline-flex items-center gap-2 rounded-lg bg-sage px-5 py-3 text-sm font-medium text-on-accent transition-all duration-150 hover:bg-sage-dark active:scale-[0.98] disabled:opacity-60"
          >
            <MailX size={16} aria-hidden="true" />
            {busy ? 'Обработвам…' : 'Отпиши ме'}
          </button>
        ) : (
          <form
            onSubmit={requestLink}
            className="space-y-4 rounded-xl border border-line bg-card p-6 text-left"
          >
            <label className="block text-sm font-medium text-ink">
              Твоят имейл
              <input
                type="email"
                required
                maxLength={LIMITS.email}
                value={email}
                onChange={(event) => setEmail(event.target.value)}
                disabled={busy}
                className="mt-1.5 w-full rounded-lg border border-line bg-canvas px-3.5 py-2.5 text-sm text-ink outline-none transition-colors focus:border-sage disabled:opacity-60"
              />
            </label>
            <button
              type="submit"
              disabled={busy}
              className="inline-flex w-full items-center justify-center gap-2 rounded-lg bg-sage px-5 py-2.5 text-sm font-medium text-on-accent transition-all duration-150 hover:bg-sage-dark active:scale-[0.98] disabled:opacity-60"
            >
              <MailX size={16} aria-hidden="true" />
              {busy ? 'Изпращам…' : 'Изпрати ми линк за отписване'}
            </button>
          </form>
        )}

        {error && (
          <p role="alert" className="mt-3 rounded-lg border border-line bg-clay-soft p-3 text-sm text-ink">
            {error}
          </p>
        )}
      </div>

      <p className="mt-6 text-xs text-muted">
        Можеш и от приложението (Профил → Имейл предпочитания) или на {CONTACT_EMAIL}.
      </p>
    </div>
  )
}
