import { Download, Mail, Menu, X } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Link, Outlet, useLocation } from 'react-router-dom'
import { CONTACT_EMAIL } from '../lib/logic'

export function Mascot({ className = '' }: { className?: string }) {
  return <img src="/mascot.png" alt="Майстор Ежко" className={`object-contain mix-blend-multiply ${className}`} />
}

const NAV = [
  ['/#features', 'Функции'],
  ['/#download', 'Изтегли Android'],
  ['/#apply', 'Стани Админ'],
  ['/privacy', 'Политики'],
] as const

export const POLICY_ROUTES = [
  ['/privacy', 'Поверителност', 'privacy'],
  ['/terms', 'Условия за ползване', 'terms'],
  ['/refund-policy', 'Възстановяване', 'refund'],
  ['/cookies', 'Бисквитки', 'cookies'],
  ['/delete-data', 'Изтриване на данни', 'delete_data'],
] as const

/** При смяна на страница: горе, или до секцията от #котвата. */
function useScrollToTarget() {
  const { pathname, hash, key } = useLocation()
  useEffect(() => {
    const target = hash ? document.getElementById(hash.slice(1)) : null
    if (target) target.scrollIntoView()
    else window.scrollTo(0, 0)
  }, [pathname, hash, key])
}

function Navbar() {
  const [open, setOpen] = useState(false)
  const { key } = useLocation()
  useEffect(() => setOpen(false), [key])
  return (
    <header className="sticky top-0 z-40 border-b border-line bg-canvas/95 backdrop-blur">
      <nav className="mx-auto flex max-w-6xl items-center gap-4 px-4 py-2.5" aria-label="Главна навигация">
        <Link to="/" className="flex items-center gap-2">
          <Mascot className="h-11 w-11" />
          <span className="font-display text-lg font-extrabold">ReUse AI</span>
        </Link>
        <ul className="ml-auto hidden items-center gap-6 text-sm font-medium text-muted md:flex">
          {NAV.map(([to, label]) => (
            <li key={to}><Link to={to} className="hover:text-sage">{label}</Link></li>
          ))}
        </ul>
        <Link to="/#download" className="ml-auto inline-flex items-center gap-1.5 rounded-xl bg-sage px-4 py-2 text-sm font-semibold text-card hover:bg-sage-dark md:ml-2">
          <Download size={16} />Изтегли
        </Link>
        <button type="button" className="rounded-lg p-2 md:hidden" aria-expanded={open} aria-label="Меню" onClick={() => setOpen(!open)}>
          {open ? <X size={20} /> : <Menu size={20} />}
        </button>
      </nav>
      {open && (
        <ul className="space-y-1 border-t border-line px-4 py-3 text-sm font-medium md:hidden">
          {NAV.map(([to, label]) => (
            <li key={to}><Link to={to} className="block rounded-lg px-2 py-2 hover:bg-surface">{label}</Link></li>
          ))}
        </ul>
      )}
    </header>
  )
}

function Footer() {
  return (
    <footer className="mt-24 border-t border-line bg-card">
      <div className="mx-auto grid max-w-6xl gap-8 px-4 py-10 text-sm md:grid-cols-3">
        <div>
          <p className="font-display text-base font-extrabold">ReUse AI</p>
          <p className="mt-1 text-muted">100% Безплатно · Без скрити такси</p>
          <a href={`mailto:${CONTACT_EMAIL}`} className="mt-3 inline-flex items-center gap-2 font-semibold text-sage">
            <Mail size={16} />{CONTACT_EMAIL}
          </a>
        </div>
        <ul className="space-y-1.5">
          {POLICY_ROUTES.map(([to, label]) => (
            <li key={to}><Link to={to} className="text-muted hover:text-sage">{label}</Link></li>
          ))}
          <li><Link to="/unsubscribe" className="text-muted hover:text-sage">Отписване от имейли</Link></li>
        </ul>
        <p className="text-muted">Дай втори живот на вещите си: снимай, поправи, преправи или предай на правилното място.</p>
      </div>
    </footer>
  )
}

export default function Layout() {
  useScrollToTarget()
  return (
    <div className="min-h-screen">
      <a href="#content" className="sr-only focus:not-sr-only focus:absolute focus:left-2 focus:top-2 focus:z-50 focus:rounded-lg focus:bg-card focus:px-3 focus:py-2">Към съдържанието</a>
      <Navbar />
      <main id="content"><Outlet /></main>
      <Footer />
    </div>
  )
}
