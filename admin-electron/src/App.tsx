import { useEffect, useState } from 'react'
import type { ComponentType } from 'react'
import { ClipboardList, Database, LayoutDashboard, LogOut, Settings, ShieldAlert, UserCheck, Users as UsersIcon } from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import { api, session, setUnauthorizedHandler } from './api'
import { loadCategoryNames } from './hooks'
import { Mascot } from './ui'
import ErrorBoundary from './ErrorBoundary'
import Login from './views/Login'
import Applications from './views/Applications'
import Dashboard from './views/Dashboard'
import Users from './views/Users'
import Moderation from './views/Moderation'
import ScanLog from './views/ScanLog'
import SettingsView from './views/SettingsView'
import DbStatus from './views/DbStatus'

const nav: { id: string; label: string; icon: LucideIcon; View: ComponentType }[] = [
  { id: 'dashboard', label: 'Табло и Аналитика', icon: LayoutDashboard, View: Dashboard },
  { id: 'users', label: 'Потребители и профили', icon: UsersIcon, View: Users },
  { id: 'moderation', label: 'Модерация на Еко Хъба', icon: ShieldAlert, View: Moderation },
  { id: 'applications', label: 'Кандидатури', icon: UserCheck, View: Applications },
  { id: 'scans', label: 'Журнал на AI', icon: ClipboardList, View: ScanLog },
  { id: 'settings', label: 'Настройки на системата', icon: Settings, View: SettingsView },
  { id: 'db', label: 'SQL статус и Експорт', icon: Database, View: DbStatus },
]

export default function App() {
  const [authed, setAuthed] = useState(() => session.get() !== null)
  const [name, setName] = useState('Администратор')
  const [email, setEmail] = useState('')
  const [active, setActive] = useState('dashboard')

  const logout = () => {
    session.clear()
    setAuthed(false)
  }
  useEffect(() => setUnauthorizedHandler(logout), [])
  useEffect(() => {
    if (!authed) return
    // Кой е влязъл — от сървъра (оцелява и след презареждане). Грешките тук се показват от самите екрани.
    api.get<{ display_name: string; email: string }>('/api/auth/me').then((me) => { setName(me.display_name); setEmail(me.email) }).catch(() => {})
    loadCategoryNames().catch(() => {})
  }, [authed])

  if (!authed) {
    return <Login onLoggedIn={(n) => { setName(n); setAuthed(true) }} />
  }

  const { View } = nav.find((n) => n.id === active) ?? nav[0]
  return (
    <div className="flex min-h-screen">
      <aside className="sticky top-0 flex h-screen w-64 shrink-0 flex-col border-r border-line bg-card p-4">
        <div className="mb-6 flex items-center gap-3 rounded-2xl bg-sage-soft/60 p-3">
          <Mascot className="h-14 w-14 shrink-0" />
          <div>
            <p className="font-display text-base font-extrabold leading-tight">ReUse AI</p>
            <p className="text-xs text-muted">Админ · Майстор Ежко</p>
          </div>
        </div>
        <nav className="flex flex-col gap-1">
          {nav.map(({ id, label, icon: I }) => (
            <button key={id} type="button" onClick={() => setActive(id)}
              className={`flex items-center gap-3 rounded-xl px-3 py-2.5 text-left text-sm font-medium transition-colors ${id === active ? 'bg-sage-soft text-sage' : 'text-muted hover:bg-surface'}`}>
              <I size={18} />{label}
            </button>
          ))}
        </nav>
        <div className="mt-auto space-y-2 rounded-xl bg-surface p-3 text-xs">
          <div><p className="font-semibold">{name}</p><p className="break-all text-muted">{email}</p></div>
          <button type="button" onClick={logout} className="flex items-center gap-1.5 font-semibold text-clay"><LogOut size={14} />Изход</button>
        </div>
      </aside>
      <main className="min-w-0 flex-1 p-8"><ErrorBoundary key={active}><View /></ErrorBoundary></main>
    </div>
  )
}
