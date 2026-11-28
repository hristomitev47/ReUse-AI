import { useState } from 'react'
import { Check, Clock, Trash2, X } from 'lucide-react'
import { api } from '../api'
import type { Page } from '../api'
import { EmptyState, ErrorBanner, Pager, Spinner, ViewHeader, fmtDate, useAction, useClampPage, useLoad } from '../hooks'
import { Badge, Btn, Card } from '../ui'

interface A {
  id: string; full_name: string; email: string; city: string; reason: string; experience: string; status: string; created_at: string
}
const STATUS: Record<string, { label: string; tone: 'amber' | 'sage' | 'clay' | 'rose' }> = {
  new: { label: 'Нова', tone: 'amber' },
  reviewing: { label: 'Разглежда се', tone: 'clay' },
  approved: { label: 'Одобрена', tone: 'sage' },
  rejected: { label: 'Отказана', tone: 'rose' },
}
const FILTERS = [['', 'Всички'], ['new', 'Нови'], ['reviewing', 'Разглеждат се'], ['approved', 'Одобрени'], ['rejected', 'Отказани']]

export default function Applications() {
  const [status, setStatus] = useState('')
  const [page, setPage] = useState(1)
  const [confirming, setConfirming] = useState<string | null>(null)
  const action = useAction()
  const { data, error, loading, reload } = useLoad(
    () => api.get<Page<A>>(`/api/admin/applications?page=${page}&limit=10${status ? `&status=${status}` : ''}`),
    [status, page],
  )
  useClampPage(data, setPage)

  const setApplicationStatus = (id: string, value: string) =>
    action.run(id, async () => {
      await api.send('PATCH', `/api/admin/applications/${id}`, { status: value })
      await reload()
    })
  const remove = (id: string) =>
    action.run(id, async () => {
      await api.send('DELETE', `/api/admin/applications/${id}`)
      setConfirming(null)
      await reload()
    })

  return (
    <div>
      <ViewHeader title="Кандидатури за админ" desc="Заявки от публичния сайт (admin_applications). Одобрението не дава права автоматично." onRefresh={reload} loading={loading} />
      <div className="mb-4 flex flex-wrap gap-2">
        {FILTERS.map(([v, l]) => (
          <button key={v} type="button" onClick={() => { setStatus(v); setPage(1) }}
            className={`rounded-full border px-3.5 py-1.5 text-sm font-medium ${status === v ? 'border-sage bg-sage text-white' : 'border-line bg-card text-muted'}`}>{l}</button>
        ))}
      </div>
      {(error || action.error) && <div className="mb-4"><ErrorBanner message={(error ?? action.error)!} onRetry={reload} /></div>}
      {loading && <Spinner />}
      {data && data.total === 0 && !loading && (
        <EmptyState title="Няма кандидатури тук" hint="Когато някой попълни „Стани Админ“ на сайта, заявката ще се появи тук и ще дойде на имейла на проекта." />
      )}
      <div className={`space-y-3 ${loading ? 'opacity-60' : ''}`}>
        {data?.items.map((a) => {
          const st = STATUS[a.status] ?? STATUS.new
          const busy = action.busy.has(a.id)
          return (
            <Card key={a.id}>
              <div className="flex flex-wrap items-start justify-between gap-2">
                <div>
                  <h3 className="text-base font-bold">{a.full_name}</h3>
                  <p className="select-text text-xs text-muted">{a.email}{a.city ? ` · ${a.city}` : ''} · {fmtDate(a.created_at)}</p>
                </div>
                <Badge tone={st.tone}>{st.label}</Badge>
              </div>
              <p className="mt-3 whitespace-pre-line break-words text-sm"><b>Защо:</b> {a.reason}</p>
              {a.experience && <p className="mt-2 whitespace-pre-line break-words text-sm text-muted"><b>Опит:</b> {a.experience}</p>}
              <div className="mt-4 flex flex-wrap gap-2">
                <Btn small icon={Clock} disabled={busy || a.status === 'reviewing'} onClick={() => setApplicationStatus(a.id, 'reviewing')}>Разглеждам</Btn>
                <Btn small variant="primary" icon={Check} disabled={busy || a.status === 'approved'} onClick={() => setApplicationStatus(a.id, 'approved')}>Одобри</Btn>
                <Btn small variant="danger" icon={X} disabled={busy || a.status === 'rejected'} onClick={() => setApplicationStatus(a.id, 'rejected')}>Откажи</Btn>
                {confirming === a.id
                  ? <>
                      <Btn small variant="danger" icon={Trash2} disabled={busy} onClick={() => remove(a.id)}>Да, изтрий завинаги</Btn>
                      <Btn small onClick={() => setConfirming(null)}>Отказ</Btn>
                    </>
                  : <Btn small icon={Trash2} disabled={busy} onClick={() => setConfirming(a.id)}>Изтрий (GDPR)</Btn>}
              </div>
            </Card>
          )
        })}
      </div>
      {data && <Pager page={data.page} pages={data.pages} total={data.total} loading={loading} onPage={setPage} />}
    </div>
  )
}
