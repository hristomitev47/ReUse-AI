import { Send, X } from 'lucide-react'
import { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react'
import type { FormEvent, ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { postJson, RequestError } from '../lib/api'
import { CONTACT_EMAIL, LIMITS, validateApplication } from '../lib/logic'
import type { Application } from '../lib/logic'

const EMPTY: Application = {
  full_name: '',
  email: '',
  phone: '',
  city: '',
  reason: '',
  experience: '',
}

const fieldClass =
  'mt-1.5 w-full rounded-lg border border-line bg-canvas px-3.5 py-2.5 text-sm text-ink outline-none transition-colors duration-150 focus:border-sage disabled:opacity-60'

interface AdminApplyContextValue {
  openApplyModal: () => void
  closeApplyModal: () => void
  isOpen: boolean
}

const AdminApplyContext = createContext<AdminApplyContextValue | null>(null)

export function useAdminApply(): AdminApplyContextValue {
  const ctx = useContext(AdminApplyContext)
  if (!ctx) {
    throw new Error('useAdminApply must be used within AdminApplyProvider')
  }
  return ctx
}

export function AdminApplyProvider({ children }: { children: ReactNode }) {
  const [isOpen, setIsOpen] = useState(false)
  const [form, setForm] = useState<Application>(EMPTY)
  const [problem, setProblem] = useState<string | null>(null)
  const [status, setStatus] = useState<'idle' | 'sending' | 'sent' | 'failed'>('idle')
  const inFlight = useRef(false)
  const sending = status === 'sending'

  const openApplyModal = useCallback(() => {
    setIsOpen(true)
  }, [])

  const closeApplyModal = useCallback(() => {
    if (inFlight.current) return
    setIsOpen(false)
  }, [])

  useEffect(() => {
    if (!isOpen) return
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') closeApplyModal()
    }
    const previousOverflow = document.body.style.overflow
    document.body.style.overflow = 'hidden'
    window.addEventListener('keydown', onKeyDown)
    return () => {
      document.body.style.overflow = previousOverflow
      window.removeEventListener('keydown', onKeyDown)
    }
  }, [isOpen, closeApplyModal])

  const set = (key: keyof Application) => (event: { target: { value: string } }) =>
    setForm((current) => ({ ...current, [key]: event.target.value }))

  async function submit(event: FormEvent) {
    event.preventDefault()
    if (inFlight.current) return

    const invalid = validateApplication(form)
    setProblem(invalid)
    if (invalid) return

    inFlight.current = true
    setStatus('sending')
    setProblem(null)

    try {
      await postJson('/api/public/admin-request', { ...form, phone: form.phone.trim() })
      setStatus('sent')
      setForm(EMPTY)
    } catch (error) {
      setStatus('failed')
      setProblem(error instanceof RequestError ? error.message : 'Неочаквана грешка. Опитай пак.')
    } finally {
      inFlight.current = false
    }
  }

  return (
    <AdminApplyContext.Provider value={{ openApplyModal, closeApplyModal, isOpen }}>
      {children}

      {isOpen && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4 backdrop-blur-[2px] animate-backdrop-in"
          onClick={(event) => {
            if (event.target === event.currentTarget) closeApplyModal()
          }}
        >
          <div
            role="dialog"
            aria-modal="true"
            aria-labelledby="admin-apply-title"
            className="max-h-[90vh] w-full max-w-xl overflow-y-auto rounded-2xl border border-line bg-card p-6 shadow-lg sm:p-7 animate-modal-in"
          >
            <div className="flex items-start justify-between gap-4 border-b border-line pb-4">
              <div>
                <p className="text-xs font-medium text-sage">Общност</p>
                <h2 id="admin-apply-title" className="mt-1 text-xl font-bold text-ink">
                  Стани Админ / Модератор
                </h2>
                <p className="mt-1 text-sm text-muted">
                  Помагай да пазим Еко Хъба приятен и безопасен. Кандидатурата отива директно на{' '}
                  {CONTACT_EMAIL}.
                </p>
              </div>
              <button
                type="button"
                onClick={closeApplyModal}
                aria-label="Затвори формата за кандидатура"
                className="rounded-lg p-1.5 text-muted transition-colors duration-150 hover:bg-surface hover:text-ink"
              >
                <X size={18} />
              </button>
            </div>

            <form onSubmit={submit} noValidate className="mt-5 space-y-4">
              <div className="grid gap-4 sm:grid-cols-2">
                <label className="block text-sm font-medium text-ink">
                  Име
                  <input
                    name="full_name"
                    required
                    maxLength={LIMITS.full_name}
                    value={form.full_name}
                    onChange={set('full_name')}
                    disabled={sending}
                    autoComplete="name"
                    className={fieldClass}
                  />
                </label>

                <label className="block text-sm font-medium text-ink">
                  Имейл
                  <input
                    name="email"
                    type="email"
                    required
                    maxLength={LIMITS.email}
                    value={form.email}
                    onChange={set('email')}
                    disabled={sending}
                    autoComplete="email"
                    className={fieldClass}
                  />
                </label>
              </div>

              <div className="grid gap-4 sm:grid-cols-2">
                <label className="block text-sm font-medium text-ink">
                  Телефонен номер <span className="font-normal text-muted">(по желание)</span>
                  <input
                    name="phone"
                    type="tel"
                    inputMode="tel"
                    maxLength={LIMITS.phone}
                    placeholder="+359 888 123 456"
                    value={form.phone}
                    onChange={set('phone')}
                    disabled={sending}
                    autoComplete="tel"
                    className={fieldClass}
                  />
                </label>

                <label className="block text-sm font-medium text-ink">
                  Град <span className="font-normal text-muted">(по желание)</span>
                  <input
                    name="city"
                    maxLength={LIMITS.city}
                    value={form.city}
                    onChange={set('city')}
                    disabled={sending}
                    autoComplete="address-level2"
                    className={fieldClass}
                  />
                </label>
              </div>

              <label className="block text-sm font-medium text-ink">
                Защо искаш да станеш админ?
                <textarea
                  name="reason"
                  required
                  rows={3}
                  maxLength={LIMITS.reason}
                  value={form.reason}
                  onChange={set('reason')}
                  disabled={sending}
                  className={fieldClass}
                />
              </label>

              <label className="block text-sm font-medium text-ink">
                Опит <span className="font-normal text-muted">(по желание)</span>
                <textarea
                  name="experience"
                  rows={2}
                  maxLength={LIMITS.experience}
                  value={form.experience}
                  onChange={set('experience')}
                  disabled={sending}
                  className={fieldClass}
                />
              </label>

              <p className="text-xs text-muted">
                Данните се ползват само за разглеждане на кандидатурата. Виж{' '}
                <Link
                  to="/privacy"
                  onClick={closeApplyModal}
                  className="font-medium text-sage underline underline-offset-4"
                >
                  Политиката за поверителност
                </Link>
                .
              </p>

              {problem && (
                <p
                  role="alert"
                  className="rounded-lg border border-line bg-clay-soft p-3 text-sm text-ink"
                >
                  {problem}
                </p>
              )}

              {status === 'sent' && (
                <p
                  role="status"
                  className="rounded-lg border border-line bg-sage-soft p-3 text-sm text-ink"
                >
                  Кандидатурата е получена. Благодарим ти! Ще ти пишем на посочения имейл.
                </p>
              )}

              <div className="flex flex-wrap items-center justify-end gap-2.5 border-t border-line pt-4">
                <button
                  type="button"
                  onClick={closeApplyModal}
                  disabled={sending}
                  className="rounded-lg border border-line bg-canvas px-4 py-2.5 text-sm font-medium text-ink transition-colors duration-150 hover:bg-surface disabled:opacity-60"
                >
                  Затвори
                </button>
                <button
                  type="submit"
                  disabled={sending}
                  className="inline-flex items-center justify-center gap-2 rounded-lg bg-sage px-5 py-2.5 text-sm font-medium text-on-accent transition-all duration-150 hover:bg-sage-dark active:scale-[0.98] disabled:opacity-60"
                >
                  <Send size={15} aria-hidden="true" />
                  {sending
                    ? 'Изпращам…'
                    : status === 'failed'
                      ? 'Опитай пак'
                      : 'Изпрати кандидатурата'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </AdminApplyContext.Provider>
  )
}
