import { Image, Sparkles, Users, UserPlus, Clock } from 'lucide-react'
import { api } from '../api'
import { CATEGORY_BG, ErrorBanner, Spinner, ViewHeader, useLoad } from '../hooks'
import { Card } from '../ui'

interface Dash {
  users: number; profiles: number; scans: number; ideas: number; hub_posts: number; pending_posts: number
  new_users_7d: number; new_scans_7d: number
  top_categories: { category: string; count: number }[]
  active_cities: { city: string; count: number }[]
}

function Bars({ rows, label }: { rows: { name: string; count: number }[]; label: string }) {
  const max = Math.max(1, ...rows.map((r) => r.count))
  return (
    <Card>
      <h3 className="mb-3 text-sm font-bold">{label}</h3>
      {rows.length === 0 && <p className="text-sm text-muted">Още няма данни.</p>}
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
      <ViewHeader title="Табло и Аналитика" desc="Живи данни от PostgreSQL." onRefresh={reload} loading={loading} />
      {error && <ErrorBanner message={error} onRetry={reload} />}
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
          <div className="grid gap-4 lg:grid-cols-2">
            <Bars label="Топ категории сканирани вещи" rows={data.top_categories.map((c) => ({ name: CATEGORY_BG[c.category] ?? c.category, count: c.count }))} />
            <Bars label="Активни градове" rows={data.active_cities.map((c) => ({ name: c.city, count: c.count }))} />
          </div>
        </div>
      )}
    </div>
  )
}
