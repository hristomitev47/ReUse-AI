import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import { ArrowLeft, Loader2, LogIn, MailCheck } from 'lucide-react'
import { adminLogin, adminResendCode, adminVerifyCode } from '../api'
import { ErrorBanner, useAction } from '../hooks'
import { Mascot } from '../ui'

const field = 'w-full rounded-xl border border-line bg-canvas px-3 py-2.5 text-sm outline-none focus:border-sage'

export default function Login({ onLoggedIn }: { onLoggedIn: (name: string) => void }) {
  const [email, setEmail] = useState('admin@reuseai.bg')
  const [password, setPassword] = useState('')
  const [code, setCode] = useState('')
  const [step, setStep] = useState<'password' | 'code'>('password')
  const [cooldown, setCooldown] = useState(0)
  const action = useAction()
  const busy = action.busy.has('login')

  useEffect(() => {
    if (cooldown <= 0) return
    const t = setTimeout(() => setCooldown((s) => s - 1), 1000)
    return () => clearTimeout(t)
  }, [cooldown])

  function submit(e: FormEvent) {
    e.preventDefault()
    void action.run('login', async () => {
      if (step === 'password') {
        const result = await adminLogin(email.trim(), password)
        if (result.name !== null) return onLoggedIn(result.name)
        setCode('')
        setCooldown(result.resendAfter)
        setStep('code')
      } else {
        onLoggedIn(await adminVerifyCode(email.trim(), code))
      }
    })
  }

  const resend = () =>
    action.run('resend', async () => {
      setCooldown(await adminResendCode(email.trim()))
    })

  return (
    <div className="grid min-h-screen place-items-center p-6">
      <form onSubmit={submit} className="w-full max-w-sm space-y-4 rounded-3xl border border-line bg-card p-8">
        <div className="flex flex-col items-center text-center">
          <Mascot className="h-28 w-28" />
          <h1 className="mt-2 text-2xl font-extrabold">ReUse AI — Админ</h1>
          <p className="text-sm text-muted">{step === 'password' ? 'Вход за администратори' : 'Потвърди с код от имейла'}</p>
        </div>
        {action.error && <ErrorBanner message={action.error} />}
        {step === 'password' ? (
          <>
            <label className="block">
              <span className="mb-1 block text-xs font-medium text-muted">Имейл</span>
              <input type="email" required maxLength={254} value={email} onChange={(e) => setEmail(e.target.value)} autoComplete="username" className={field} />
            </label>
            <label className="block">
              <span className="mb-1 block text-xs font-medium text-muted">Парола</span>
              <input type="password" required maxLength={72} value={password} onChange={(e) => setPassword(e.target.value)} autoComplete="current-password" autoFocus className={field} />
            </label>
          </>
        ) : (
          <>
            <p className="flex items-start gap-2 rounded-xl bg-sage-soft p-3 text-xs text-ink">
              <MailCheck size={16} className="mt-0.5 shrink-0 text-sage" />
              <span>
                Изпратихме 6-цифрен код от reuseai.project@gmail.com до <b>{email}</b>. При локално тестване (и за демо адреса
                admin@reuseai.bg) кодът се изписва в прозореца на бекенда.
              </span>
            </p>
            <label className="block">
              <span className="mb-1 block text-xs font-medium text-muted">Код</span>
              <input required autoFocus inputMode="numeric" autoComplete="one-time-code" value={code} placeholder="000000"
                onChange={(e) => setCode([...e.target.value].filter((c) => c >= '0' && c <= '9').slice(0, 6).join(''))}
                className={`${field} text-center text-xl tracking-[0.5em]`} />
            </label>
          </>
        )}
        <button type="submit" disabled={busy || (step === 'code' && code.length !== 6)}
          className="flex w-full items-center justify-center gap-2 rounded-xl bg-sage px-4 py-3 text-sm font-semibold text-white disabled:opacity-60">
          {busy ? <Loader2 size={16} className="animate-spin" /> : <LogIn size={16} />}
          {step === 'password' ? 'Вход' : 'Потвърди'}
        </button>
        {step === 'code' && (
          <div className="flex items-center justify-between text-xs">
            <button type="button" onClick={() => { setStep('password'); setPassword('') }} className="flex items-center gap-1 font-semibold text-muted">
              <ArrowLeft size={13} />Назад
            </button>
            <button type="button" onClick={resend} disabled={cooldown > 0 || action.busy.has('resend')} className="font-semibold text-clay disabled:text-muted">
              {cooldown > 0 ? `Изпрати пак след ${cooldown} s` : 'Изпрати кода пак'}
            </button>
          </div>
        )}
      </form>
    </div>
  )
}
