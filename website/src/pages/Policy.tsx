import { Mail, SlidersHorizontal } from 'lucide-react'
import { useEffect } from 'react'
import { Link } from 'react-router-dom'
import { useCookieConsent } from '../components/CookieConsent'
import policies from '../content/policies.json'
import { POLICY_ROUTES } from '../site/Layout'

export default function Policy({ id }: { id: string }) {
  const document_ = policies.documents.find((d) => d.id === id)
  const { consent, openSettings } = useCookieConsent()

  useEffect(() => {
    if (!document_) return
    document.title = `${document_.title} — ReUse AI`
    return () => {
      document.title = 'ReUse AI — дай втори живот на вещите си'
    }
  }, [document_])

  if (!document_) return null

  const mail = `mailto:${policies.contact}${
    id === 'delete_data' ? `?subject=${encodeURIComponent('Изтриване на данни')}` : ''
  }`

  const consentSummary =
    consent === null
      ? 'Още не е избран'
      : [
          'Необходими',
          consent.functional ? 'Функционални' : null,
          consent.analytics ? 'Анонимна статистика' : null,
        ]
          .filter(Boolean)
          .join(' · ')

  return (
    <article className="mx-auto max-w-3xl px-4 py-14 sm:px-6 animate-fade-up">
      <nav
        aria-label="Политики"
        className="flex flex-wrap items-center gap-1 rounded-lg border border-line bg-surface p-1"
      >
        {POLICY_ROUTES.map(([to, label, policyId]) => (
          <Link
            key={to}
            to={to}
            aria-current={policyId === id ? 'page' : undefined}
            className={`rounded-md px-3 py-1.5 text-xs font-medium transition-colors duration-150 whitespace-nowrap shrink-0 sm:text-sm ${
              policyId === id
                ? 'bg-card text-ink shadow-xs'
                : 'text-muted hover:text-ink'
            }`}
          >
            {label}
          </Link>
        ))}
      </nav>

      <h1 className="mt-10 text-3xl font-bold tracking-tight text-ink">{document_.title}</h1>
      <p className="mt-2 text-xs text-muted">Последна промяна: {policies.updated}</p>

      <p className="mt-6 rounded-xl border border-line bg-card p-5 text-sm font-medium leading-relaxed text-ink">
        {document_.summary}
      </p>

      {id === 'cookies' && (
        <div className="mt-6 flex flex-wrap items-center justify-between gap-4 rounded-xl border border-line bg-surface p-4">
          <div className="text-sm">
            <p className="font-semibold text-ink">Твоят текущ избор за бисквитки</p>
            <p className="mt-0.5 text-xs text-muted">{consentSummary}</p>
          </div>
          <button
            type="button"
            onClick={openSettings}
            className="inline-flex items-center gap-2 rounded-lg bg-sage px-4 py-2 text-xs font-medium text-on-accent transition-all duration-150 hover:bg-sage-dark active:scale-[0.98] whitespace-nowrap shrink-0 sm:text-sm"
          >
            <SlidersHorizontal size={15} aria-hidden="true" />
            Отвори настройките за бисквитки
          </button>
        </div>
      )}

      <div className="mt-10 space-y-8">
        {document_.sections.map((section) => (
          <section key={section.heading}>
            <h2 className="text-lg font-semibold text-ink">{section.heading}</h2>
            {section.body.map((paragraph) => (
              <p key={paragraph} className="mt-2.5 text-sm leading-relaxed text-muted">
                {paragraph}
              </p>
            ))}
          </section>
        ))}
      </div>

      <a
        href={mail}
        className="mt-12 inline-flex items-center gap-2 rounded-lg border border-line bg-card px-4 py-2.5 text-sm font-medium text-sage transition-colors hover:border-line-strong hover:text-sage-dark"
      >
        <Mail size={16} aria-hidden="true" />
        {policies.contact}
      </a>
    </article>
  )
}
