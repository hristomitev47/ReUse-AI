import { Mail } from 'lucide-react'
import { useEffect } from 'react'
import { Link } from 'react-router-dom'
import policies from '../../../shared/policies.json'
import { POLICY_ROUTES } from '../site/Layout'

export default function Policy({ id }: { id: string }) {
  const document_ = policies.documents.find((d) => d.id === id)!
  useEffect(() => {
    document.title = `${document_.title} — ReUse AI`
    return () => { document.title = 'ReUse AI — дай втори живот на вещите си' }
  }, [document_.title])
  const mail = `mailto:${policies.contact}${id === 'delete_data' ? `?subject=${encodeURIComponent('Изтриване на данни')}` : ''}`
  return (
    <article className="mx-auto max-w-3xl px-4 py-12">
      <nav aria-label="Политики" className="flex flex-wrap gap-2">
        {POLICY_ROUTES.map(([to, label, policyId]) => (
          <Link key={to} to={to} aria-current={policyId === id ? 'page' : undefined}
            className={`rounded-full border px-3.5 py-1.5 text-sm font-medium ${policyId === id ? 'border-sage bg-sage text-card' : 'border-line bg-card text-muted'}`}>{label}</Link>
        ))}
      </nav>
      <h1 className="mt-8 text-3xl font-extrabold">{document_.title}</h1>
      <p className="mt-2 rounded-2xl bg-sage-soft p-4 font-semibold">{document_.summary}</p>
      <p className="mt-2 text-xs text-muted">Последна промяна: {policies.updated}</p>
      {document_.sections.map((section) => (
        <section key={section.heading} className="mt-8">
          <h2 className="text-lg font-bold">{section.heading}</h2>
          {section.body.map((paragraph) => <p key={paragraph} className="mt-2 text-sm">{paragraph}</p>)}
        </section>
      ))}
      <a href={mail} className="mt-10 inline-flex items-center gap-2 rounded-2xl border border-line bg-card px-5 py-3 font-semibold text-sage">
        <Mail size={18} />{policies.contact}
      </a>
    </article>
  )
}
