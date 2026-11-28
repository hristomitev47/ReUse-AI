import { AlertTriangle, Image, Sparkles, Users, UserPlus, Clock } from 'lucide-react'
import { api } from '../api'
import { CATEGORY_BG, EmptyState, ErrorBanner, Spinner, ViewHeader, useLoad } from '../hooks'
import { Card } from '../ui'

interface AiUsage {
  calls_today: number; max_calls_per_day: number; calls_this_month: number
  est_spend_month_eur: number; max_monthly_spend_eur: number; max_user_scans_per_day: number; cost_per_call_eur: number
}
interface Dash {
  users: number; profiles: number; scans: number; ideas: number; hub_posts: number; pending_posts: number
  new_users_7d: number; new_scans_7d: number; new_applications: number
  top_categories: { category: string; count: number }[]
  active_cities: { city: string; count: number }[]
  ai_usage: AiUsage
}

const eur = (n: number) => `${n.toLocaleString('bg-BG', { minimumFractionDigits: 2, maximumFractionDigits: 2 })} €`

// Метър „стойност спрямо таван“: един цвят върху по-светла писта; предупреждението има и икона, и текст.
function Meter({ label, value, max, format }: { label: string; value: number; max: number; format: (n: number) => string }) {
  const ratio = max > 0 ? Math.min(1, value / max) : 1
  const state = ratio >= 1 ? 'full' : ratio >= 0.8 ? 'near' : 'ok'
  return (
    <div>
      <div className="mb-1 flex flex-wrap justify-between gap-2 text-xs">
        <span>{label}</span>
        <span className="text-muted">{format(value)} от {format(max)}</span>
      </div>
      <div role="meter" aria-label={label} aria-valuemin={0} aria-valuemax={max} aria-valuenow={Math.min(value, max)}
        className={`h-2 rounded-full ${state === 'ok' ? 'bg-sage-soft' : 'bg-clay-soft'}`}>
        <div className={`h-2 rounded-r-[4px] rounded-l-full ${state === 'ok' ? 'bg-sage' : 'bg-clay'}`} style={{ width: `${ratio * 100}%` }} />
      </div>
      {state !== 'ok' && (
        <p className="mt-1 flex items-center gap-1 text-xs font-medium text-ink">
          <AlertTriangle size={12} className="text-clay" />
          {state === 'full' ? 'Таванът е достигнат — новите AI анализи се отказват.' : 'Над 80% от тавана.'}
        </p>
      )}
    </div>
  )
}

function Bars({ rows, label }: { rows: { name: string; count: number }[]; label: string }) {
  const max = Math.max(1, ...rows.map((r) => r.count))
  return (
    <Card>
      <h3 className="mb-3 text-sm font-bold">{label}</h3>
      {rows.length === 0 && <EmptyState title="Още няма данни" hint="Графиката ще се появи след първите регистрации и сканирания." />}
      <ul className="space-y-2.5">
        {rows.map((r) => (
          <li key={r.name}>
            <div className="mb-1 flex justify-between text-xs"><span>{r.name}</span><span className="text-muted">{r.count}</span></div>
            <div className="h-1.5 rounded-full bg-surface"><div className="h-1.5 rounded-full bg-clay" style={{ width: `${(r.count / max) * 100}%` }} /></div>
          </li>
        ))}
      </ul>
    </Card>
  )
}

export default function Dashboard() {
  const { data, error, loading, reload } = useLoad(() => api.get<Dash>('/api/admin/dashboard'))
  const kpis = data && [
    { label: 'Профили в SQL', value: data.profiles, sub: `+${data.new_users_7d} за 7 дни`, icon: Users },
    { label: 'Сканирани снимки', value: data.scans, sub: `+${data.new_scans_7d} за 7 дни`, icon: Image },
    { label: 'Идеи в Хъба', value: data.hub_posts, sub: `${data.ideas} AI идеи общо`, icon: Sparkles },
    { label: 'Чакат одобрение', value: data.pending_posts, sub: 'публикации в Хъба', icon: Clock },
  ]
  return (
    <div>
      <ViewHeader title="Табло и Аналитика" desc="Живи данни от PostgreSQL (кеш до 30 s)." onRefresh={reload} loading={loading} />
      {error && <div className="mb-4"><ErrorBanner message={error} onRetry={reload} /></div>}
      {loading && !data && <Spinner />}
      {data && kpis && (
        <div className="space-y-4">
          <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
            {kpis.map(({ label, value, sub, icon: I }) => (
              <Card key={label}>
                <span className="grid h-10 w-10 place-items-center rounded-xl bg-sage-soft text-sage"><I size={20} /></span>
                <p className="mt-3 font-display text-3xl font-extrabold">{value}</p>
                <p className="text-sm text-muted">{label}</p>
                <p className="mt-1 flex items-center gap-1 text-xs font-medium text-sage"><UserPlus size={12} />{sub}</p>
              </Card>
            ))}
          </div>
          {data.new_applications > 0 && (
            <p className="rounded-2xl border border-line bg-clay-soft p-3 text-sm">
              Нови кандидатури за админ: <b>{data.new_applications}</b> — виж „Кандидатури“.
            </p>
          )}
          <Card>
            <h3 className="mb-3 text-sm font-bold">AI разход спрямо таваните</h3>
            <div className="grid gap-4 md:grid-cols-2">
              <Meter label="AI извиквания днес (всички потребители)" value={data.ai_usage.calls_today} max={data.ai_usage.max_calls_per_day} format={String} />
              <Meter label="Прогнозен разход този месец" value={data.ai_usage.est_spend_month_eur} max={data.ai_usage.max_monthly_spend_eur} format={eur} />
            </div>
            <p className="mt-3 text-xs text-muted">
              Лимит на потребител: {data.ai_usage.max_user_scans_per_day} анализа на ден · {data.ai_usage.calls_this_month} извиквания този месец ·
              разходът е оценка при {eur(data.ai_usage.cost_per_call_eur)} на извикване, не фактура. Дните са по UTC.
            </p>
          </Card>
          <div className="grid gap-4 lg:grid-cols-2">
            <Bars label="Топ категории сканирани вещи" rows={data.top_categories.map((c) => ({ name: CATEGORY_BG[c.category] ?? c.category, count: c.count }))} />
            <Bars label="Активни градове" rows={data.active_cities.map((c) => ({ name: c.city, count: c.count }))} />
          </div>
        </div>
      )}
    </div>
  )
}
