import { useState } from 'react'
import type { FormEvent } from 'react'
import { Loader2, LogIn } from 'lucide-react'
import { adminLogin } from '../api'
import { ErrorBanner } from '../hooks'
import { Mascot } from '../ui'

export default function Login({ onLoggedIn }: { onLoggedIn: (name: string) => void }) {
  const [email, setEmail] = useState('admin@reuseai.bg')
  const [password, setPassword] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function submit(e: FormEvent) {
    e.preventDefault()
    setBusy(true)
    setError(null)
    try {
      onLoggedIn(await adminLogin(email.trim(), password))
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Неуспешен вход')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="grid min-h-screen place-items-center p-6">
      <form onSubmit={submit} className="w-full max-w-sm space-y-4 rounded-3xl border border-line bg-card p-8">
        <div className="flex flex-col items-center text-center">
          <Mascot className="h-28 w-28" />
          <h1 className="mt-2 text-2xl font-extrabold">ReUse AI — Админ</h1>
          <p className="text-sm text-muted">Вход за администратори</p>
        </div>
        {error && <ErrorBanner message={error} />}
        <label className="block">
          <span className="mb-1 block text-xs font-medium text-muted">Имейл</span>
          <input type="email" required value={email} onChange={(e) => setEmail(e.target.value)} autoComplete="username"
            className="w-full rounded-xl border border-line bg-canvas px-3 py-2.5 text-sm outline-none focus:border-sage" />
        </label>
        <label className="block">
          <span className="mb-1 block text-xs font-medium text-muted">Парола</span>
          <input type="password" required value={password} onChange={(e) => setPassword(e.target.value)} autoComplete="current-password" autoFocus
            className="w-full rounded-xl border border-line bg-canvas px-3 py-2.5 text-sm outline-none focus:border-sage" />
        </label>
        <button type="submit" disabled={busy}
          className="flex w-full items-center justify-center gap-2 rounded-xl bg-sage px-4 py-3 text-sm font-semibold text-white disabled:opacity-60">
          {busy ? <Loader2 size={16} className="animate-spin" /> : <LogIn size={16} />}
          Вход
        </button>
      </form>
    </div>
  )
}
