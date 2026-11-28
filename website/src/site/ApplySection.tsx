import { Turnstile } from '@marsidev/react-turnstile'
import type { TurnstileInstance } from '@marsidev/react-turnstile'
import { Loader2, Send } from 'lucide-react'
import { useRef, useState } from 'react'
import type { FormEvent } from 'react'
import { Link } from 'react-router-dom'
import { Toaster, usePromiseToast } from '../components/kokonutui/promise-toast'
import { postJson, RequestError } from '../lib/api'
import { CONTACT_EMAIL, LIMITS, turnstileSiteKey, validateApplication } from '../lib/logic'
import type { Application } from '../lib/logic'

const SITE_KEY = turnstileSiteKey(import.meta.env.VITE_TURNSTILE_SITE_KEY as string | undefined, import.meta.env.DEV)

const EMPTY: Application = { full_name: '', email: '', city: '', reason: '', experience: '' }
const field = 'w-full rounded-xl border border-line bg-canvas px-3.5 py-2.5 text-sm outline-none focus:border-sage disabled:opacity-60'

export default function ApplySection() {
  const [form, setForm] = useState<Application>(EMPTY)
  const [problem, setProblem] = useState<string | null>(null)
  const [status, setStatus] = useState<'idle' | 'sending' | 'sent' | 'failed'>('idle')
  const inFlight = useRef(false)
  const toaster = usePromiseToast()
  const sending = status === 'sending'
  const widget = useRef<TurnstileInstance>(null)
  const token = useRef<string | null>(null)
  const [verified, setVerified] = useState(false)
  const setToken = (value: string | null) => {
    token.current = value
    setVerified(value !== null)
  }

  /** Токенът е еднократен: при повторен опит изчакваме нов от джаджата. */
  async function takeToken(): Promise<string> {
    for (let i = 0; i < 100 && !token.current; i++) await new Promise((r) => setTimeout(r, 100))
    const value = token.current
    if (!value) throw new RequestError('Проверката „не съм робот“ още не е готова. Опитай пак.')
    return value
  }

  const set = (key: keyof Application) => (e: { target: { value: string } }) => setForm((f) => ({ ...f, [key]: e.target.value }))

  function submit(e: FormEvent) {
    e.preventDefault()
    if (inFlight.current) return
    const invalid = validateApplication(form)
    setProblem(invalid)
    if (invalid) return
    const payload = { ...form }
    // Бутонът „Опитай пак“ в известието изпълнява същата задача отново.
    const task = async () => {
      if (inFlight.current) return
      inFlight.current = true
      setStatus('sending')
      try {
        const turnstile_token = SITE_KEY ? await takeToken() : undefined
        await postJson('/api/public/admin-request', { ...payload, turnstile_token })
        setStatus('sent')
        setForm(EMPTY)
      } catch (error) {
        setStatus('failed')
        setProblem(error instanceof RequestError ? error.message : 'Неочаквана грешка.')
        throw error
      } finally {
        inFlight.current = false
        setToken(null)
        widget.current?.reset()
      }
    }
    setProblem(null)
    toaster.show(task, {
      loading: 'Изпращам кандидатурата…',
      waiting: `Към ${CONTACT_EMAIL}`,
      success: ['Получихме я!', 'Ще ти пишем на посочения имейл.'],
      error: (error) => ['Не се изпрати', error instanceof RequestError ? error.message : 'Опитай пак.'],
    })
  }

  return (
    <section id="apply" className="mx-auto max-w-3xl px-4 py-16">
      <h2 className="text-center text-3xl font-extrabold">Стани Админ / Модератор</h2>
      <p className="mt-2 text-center text-muted">
        Помагай да пазим Еко Хъба приятен и безопасен. Кандидатурата отива директно на {CONTACT_EMAIL}.
      </p>

      <form onSubmit={submit} noValidate className="mt-8 space-y-4 rounded-3xl border border-line bg-card p-6">
        <div className="grid gap-4 sm:grid-cols-2">
          <label className="block text-sm font-medium">Име
            <input name="full_name" required maxLength={LIMITS.full_name} value={form.full_name} onChange={set('full_name')} disabled={sending} autoComplete="name" className={`${field} mt-1`} />
          </label>
          <label className="block text-sm font-medium">Имейл
            <input name="email" type="email" required maxLength={LIMITS.email} value={form.email} onChange={set('email')} disabled={sending} autoComplete="email" className={`${field} mt-1`} />
          </label>
        </div>
        <label className="block text-sm font-medium">Град <span className="font-normal text-muted">(по желание)</span>
          <input name="city" maxLength={LIMITS.city} value={form.city} onChange={set('city')} disabled={sending} autoComplete="address-level2" className={`${field} mt-1`} />
        </label>
        <label className="block text-sm font-medium">Защо искаш да станеш админ?
          <textarea name="reason" required rows={4} maxLength={LIMITS.reason} value={form.reason} onChange={set('reason')} disabled={sending} className={`${field} mt-1`} />
        </label>
        <label className="block text-sm font-medium">Опит <span className="font-normal text-muted">(по желание)</span>
          <textarea name="experience" rows={3} maxLength={LIMITS.experience} value={form.experience} onChange={set('experience')} disabled={sending} className={`${field} mt-1`} />
        </label>
        <p className="text-xs text-muted">
          Данните се ползват само за разглеждане на кандидатурата. Виж <Link to="/privacy" className="font-semibold text-sage underline">Политиката за поверителност</Link>.
        </p>
        {SITE_KEY ? (
          <Turnstile ref={widget} siteKey={SITE_KEY} options={{ theme: 'light', language: 'bg', size: 'flexible' }}
            onSuccess={setToken} onExpire={() => setToken(null)} onError={() => setToken(null)} />
        ) : (
          <p className="rounded-xl bg-clay-soft p-3 text-sm">Защитата срещу ботове не е настроена — пиши ни на {CONTACT_EMAIL}.</p>
        )}
        {problem && <p role="alert" className="rounded-xl bg-clay-soft p-3 text-sm">{problem}</p>}
        {status === 'sent' && <p role="status" className="rounded-xl bg-sage-soft p-3 text-sm">Кандидатурата е получена. Благодарим ти!</p>}
        <button type="submit" disabled={sending || !SITE_KEY || (!verified && status === 'idle')} className="flex w-full items-center justify-center gap-2 rounded-2xl bg-sage px-5 py-3 font-semibold text-card hover:bg-sage-dark disabled:opacity-60">
          {sending ? <Loader2 size={18} className="animate-spin" /> : <Send size={18} />}
          {status === 'failed' ? 'Опитай пак' : sending ? 'Изпращам…' : 'Изпрати кандидатурата'}
        </button>
      </form>
      <div className="fixed bottom-4 right-4 z-50 w-[min(24rem,calc(100vw-2rem))]">
        <Toaster toaster={toaster} />
      </div>
    </section>
  )
}
