import { useEffect, useState } from 'react'
import { Ban, BadgeCheck, RotateCcw, Search } from 'lucide-react'
import { api } from '../api'
import type { Page } from '../api'
import { EmptyState, ErrorBanner, Pager, Spinner, ViewHeader, fmtDate, useAction, useClampPage, useLoad } from '../hooks'
import { Badge, Btn, Td, Th } from '../ui'

interface U {
  user_id: string; email: string; role: string; status: string; is_verified: boolean; created_at: string
  display_name: string; city: string; eco_level: number; kg_saved: number; email_verified: boolean
}

export default function Users() {
  const [q, setQ] = useState('')
  const [debounced, setDebounced] = useState('')
  const [page, setPage] = useState(1)
  const action = useAction()
  useEffect(() => {
    const t = setTimeout(() => {
      setDebounced(q)
      setPage(1)
    }, 300)
    return () => clearTimeout(t)
  }, [q])

  const { data, error, loading, reload } = useLoad(
    () => api.get<Page<U>>(`/api/admin/users?q=${encodeURIComponent(debounced)}&page=${page}&limit=20`),
    [debounced, page],
  )
  useClampPage(data, setPage)

  const patch = (id: string, body: Record<string, unknown>) =>
    action.run(id, async () => {
      await api.send('PATCH', `/api/admin/users/${id}`, body)
      await reload()
    })

  return (
    <div>
      <ViewHeader title="Потребители и SQL Профили" desc="Редове от таблиците users и profiles. Нови регистрации от телефона се появяват след „Обнови“." onRefresh={reload} loading={loading} />
      <div className="mb-4 flex items-center gap-2 rounded-xl border border-line bg-card px-3 py-2.5">
        <Search size={16} className="text-muted" />
        <input value={q} maxLength={60} onChange={(e) => setQ(e.target.value)} placeholder="Търси по име, имейл или град…" className="w-full bg-transparent text-sm outline-none" />
      </div>
      {(error || action.error) && <div className="mb-4"><ErrorBanner message={(error ?? action.error)!} onRetry={reload} /></div>}
      {loading && !data && <Spinner />}
      {data && data.total === 0 && (
        <EmptyState title="Няма намерени потребители" hint={debounced ? 'Опитай с друго име, имейл или град.' : 'Регистрациите от мобилното приложение ще се появят тук.'} />
      )}
      {data && data.items.length > 0 && (
        <div className={`overflow-x-auto rounded-2xl border border-line bg-card ${loading ? 'opacity-60' : ''}`}>
          <table className="w-full min-w-[1000px]">
            <thead className="border-b border-line bg-surface/70">
              <tr><Th>Име</Th><Th>Имейл</Th><Th>Град</Th><Th>Ниво</Th><Th>кг</Th><Th>Роля</Th><Th>Статус</Th><Th>Регистриран</Th><Th>Действия</Th></tr>
            </thead>
            <tbody className="divide-y divide-line">
              {data.items.map((u) => (
                <tr key={u.user_id}>
                  <Td className="font-semibold">{u.display_name} {u.is_verified && <BadgeCheck size={14} className="ml-1 inline text-sage" />}</Td>
                  <Td className="text-muted">{u.email}{!u.email_verified && <span className="ml-2"><Badge tone="amber">непотвърден</Badge></span>}</Td>
                  <Td>{u.city || '—'}</Td>
                  <Td>
                    <select aria-label={`Еко ниво на ${u.display_name}`} value={u.eco_level} disabled={action.busy.has(u.user_id)}
                      onChange={(e) => patch(u.user_id, { eco_level: Number(e.target.value) })} className="rounded-lg border border-line bg-canvas px-1.5 py-1 text-sm">
                      {Array.from({ length: 10 }, (_, i) => i + 1).map((n) => <option key={n} value={n}>{n}</option>)}
                    </select>
                  </Td>
                  <Td>{u.kg_saved.toString().replace('.', ',')}</Td>
                  <Td><Badge tone={u.role === 'user' ? 'neutral' : 'clay'}>{u.role}</Badge></Td>
                  <Td><Badge tone={u.status === 'active' ? 'sage' : 'rose'}>{u.status}</Badge></Td>
                  <Td className="text-muted">{fmtDate(u.created_at)}</Td>
                  <Td>
                    <div className="flex gap-2">
                      <Btn small icon={BadgeCheck} disabled={action.busy.has(u.user_id)} onClick={() => patch(u.user_id, { is_verified: !u.is_verified })}>{u.is_verified ? 'Махни' : 'Верифицирай'}</Btn>
                      {u.status === 'active'
                        ? <Btn small variant="danger" icon={Ban} disabled={u.role === 'admin' || action.busy.has(u.user_id)} onClick={() => patch(u.user_id, { status: 'suspended', reason: 'Спрян от админ панела' })}>Спри</Btn>
                        : <Btn small variant="primary" icon={RotateCcw} disabled={action.busy.has(u.user_id)} onClick={() => patch(u.user_id, { status: 'active' })}>Върни</Btn>}
                    </div>
                  </Td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {data && <Pager page={data.page} pages={data.pages} total={data.total} loading={loading} onPage={setPage} />}
    </div>
  )
}
