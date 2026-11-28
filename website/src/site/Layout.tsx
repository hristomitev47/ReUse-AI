import { Mail, Menu, Moon, Sun, X } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Link, Outlet, useLocation } from 'react-router-dom'
import { useAdminApply } from '../components/AdminApplyModal'
import { useCookieConsent } from '../components/CookieConsent'
import ThemeMascot from '../components/ThemeMascot'
import { useTheme } from '../components/ThemeProvider'
import { useReadingProgress } from '../hooks/useScrollProgress'
import { CONTACT_EMAIL } from '../lib/logic'

export function Mascot({ className = '' }: { className?: string }) {
  return <ThemeMascot alt="Майстор Ежко" className={className} />
}

const NAV_LINKS = [
  ['/#data', 'Данни'],
  ['/#features', 'Функции'],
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
  const { theme, toggleTheme } = useTheme()
  const progressRef = useReadingProgress<HTMLDivElement>()

  useEffect(() => setOpen(false), [key])

  const themeLabel = theme === 'dark' ? 'Превключи на светла тема' : 'Превключи на тъмна тема'

  return (
    <header className="sticky top-0 z-30 border-b border-line bg-canvas/90 backdrop-blur-md transition-colors duration-200">
      <div className="mx-auto flex max-w-6xl items-center justify-between gap-8 px-4 py-3 sm:px-6">
        <Link
          to="/"
          className="font-display text-lg font-bold tracking-tight text-ink whitespace-nowrap shrink-0"
        >
          ReUse AI
        </Link>

        <nav
          className="hidden md:flex items-center gap-8 text-sm font-medium text-muted"
          aria-label="Главна навигация"
        >
          {NAV_LINKS.map(([to, label]) => (
            <Link
              key={to}
              to={to}
              className="transition-colors duration-150 hover:text-ink whitespace-nowrap shrink-0"
            >
              {label}
            </Link>
          ))}
        </nav>

        <div className="flex items-center gap-2 shrink-0">
          <button
            type="button"
            onClick={toggleTheme}
            aria-label={themeLabel}
            title={themeLabel}
            className="inline-flex h-9 w-9 items-center justify-center rounded-lg border border-line bg-card text-muted transition-colors duration-150 hover:border-line-strong hover:text-ink"
          >
            {theme === 'dark' ? (
              <Sun size={16} aria-hidden="true" />
            ) : (
              <Moon size={16} aria-hidden="true" />
            )}
          </button>

          <button
            type="button"
            className="rounded-lg p-2 text-ink hover:bg-surface md:hidden"
            aria-expanded={open}
            aria-label="Отвори менюто"
            onClick={() => setOpen((prev) => !prev)}
          >
            {open ? <X size={20} /> : <Menu size={20} />}
          </button>
        </div>
      </div>

      <div
        ref={progressRef}
        aria-hidden="true"
        className="reading-progress-bar h-[2px] w-full bg-sage/80"
      />

      {open && (
        <nav
          aria-label="Мобилна навигация"
          className="border-t border-line bg-card px-4 py-3 md:hidden"
        >
          <ul className="space-y-1 text-sm font-medium">
            {NAV_LINKS.map(([to, label]) => (
              <li key={to}>
                <Link
                  to={to}
                  className="block rounded-lg px-3 py-2.5 text-ink hover:bg-surface"
                >
                  {label}
                </Link>
              </li>
            ))}
          </ul>
        </nav>
      )}
    </header>
  )
}

function Footer() {
  const { openSettings } = useCookieConsent()
  const { openApplyModal } = useAdminApply()
  const { theme, toggleTheme } = useTheme()

  return (
    <footer className="mt-24 border-t border-line bg-card transition-colors duration-200">
      <div className="mx-auto grid max-w-6xl gap-10 px-4 py-12 text-sm sm:px-6 md:grid-cols-3">
        <div>
          <p className="font-display text-base font-bold text-ink">ReUse AI</p>
          <p className="mt-2 text-muted">
            Дай втори живот на вещите си: снимай, поправи, преправи или предай на правилното място.
          </p>
          <a
            href={`mailto:${CONTACT_EMAIL}`}
            className="mt-4 inline-flex items-center gap-2 font-medium text-sage hover:text-sage-dark"
          >
            <Mail size={15} aria-hidden="true" />
            {CONTACT_EMAIL}
          </a>
        </div>

        <div>
          <p className="font-semibold text-ink">Страници и документи</p>
          <ul className="mt-3 space-y-2">
            <li>
              <Link to="/download" className="text-muted transition-colors hover:text-ink">
                Изтегли за Android
              </Link>
            </li>
            <li>
              <button
                type="button"
                onClick={openApplyModal}
                className="text-muted transition-colors hover:text-ink"
              >
                Стани Админ / Модератор
              </button>
            </li>
            {POLICY_ROUTES.map(([to, label]) => (
              <li key={to}>
                <Link to={to} className="text-muted transition-colors hover:text-ink">
                  {label}
                </Link>
              </li>
            ))}
            <li>
              <Link to="/unsubscribe" className="text-muted transition-colors hover:text-ink">
                Отписване от имейли
              </Link>
            </li>
          </ul>
        </div>

        <div>
          <p className="font-semibold text-ink">Предпочитания</p>
          <p className="mt-3 text-muted">
            100% безплатно · Без реклами · Без скрити такси. Шрифтовете се зареждат локално.
          </p>
          <div className="mt-4 flex flex-wrap gap-2">
            <button
              type="button"
              onClick={openSettings}
              className="rounded-lg border border-line bg-canvas px-3.5 py-2 text-xs font-medium text-ink transition-colors duration-150 hover:border-line-strong hover:bg-surface"
            >
              Настройки за бисквитки
            </button>
            <button
              type="button"
              onClick={toggleTheme}
              className="inline-flex items-center gap-1.5 rounded-lg border border-line bg-canvas px-3.5 py-2 text-xs font-medium text-ink transition-colors duration-150 hover:border-line-strong hover:bg-surface"
            >
              {theme === 'dark' ? (
                <>
                  <Sun size={13} aria-hidden="true" />
                  Светла тема
                </>
              ) : (
                <>
                  <Moon size={13} aria-hidden="true" />
                  Тъмна тема
                </>
              )}
            </button>
          </div>
        </div>
      </div>
    </footer>
  )
}

export default function Layout() {
  useScrollToTarget()
  return (
    <div className="min-h-screen bg-canvas text-ink transition-colors duration-200">
      <a
        href="#content"
        className="sr-only focus:not-sr-only focus:absolute focus:left-3 focus:top-3 focus:z-50 focus:rounded-lg focus:bg-card focus:px-3 focus:py-2 focus:text-sm focus:font-medium"
      >
        Към съдържанието
      </a>
      <Navbar />
      <main id="content">
        <Outlet />
      </main>
      <Footer />
    </div>
  )
}
