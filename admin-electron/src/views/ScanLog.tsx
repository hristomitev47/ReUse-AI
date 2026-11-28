import { useState } from 'react'
import { Flag, Image } from 'lucide-react'
import { api, photoUrl } from '../api'
import type { Page } from '../api'
import { CATEGORY_BG, EmptyState, ErrorBanner, Pager, Spinner, ViewHeader, fmtDate, useClampPage, useLoad } from '../hooks'
import { Badge, Td, Th } from '../ui'

interface S {
  id: string; title: string; category: string; materials: string[]; repairability: number | null; safety_flags: string[]
  photo_url: string | null; ai_summary: string | null; ai_model: string | null; created_at: string; user_name: string; user_city: string
  ideas: { kind: string; title: string; difficulty: string }[]
}

export default function ScanLog() {
  const [page, setPage] = useState(1)
  const { data, error, loading, reload } = useLoad(() => api.get<Page<S>>(`/api/admin/scans?page=${page}&limit=20`), [page])
  useClampPage(data, setPage)
  return (
    <div>
      <ViewHeader title="Журнал на AI сканиранията" desc="Редове от scanned_items и свързаните ai_ideas." onRefresh={reload} loading={loading} />
      {error && <div className="mb-4"><ErrorBanner message={error} onRetry={reload} /></div>}
      {loading && <Spinner />}
      {data && data.total === 0 && !loading && (
        <EmptyState title="Още няма сканирания" hint="Снимай вещ от мобилното приложение — анализът на Майстор Ежко ще се появи тук." />
      )}
      {data && data.items.length > 0 && (
        <div className={`overflow-x-auto rounded-2xl border border-line bg-card ${loading ? 'opacity-60' : ''}`}>
          <table className="w-full min-w-[1000px]">
            <thead className="border-b border-line bg-surface/70">
              <tr><Th>Снимка</Th><Th>Вещ</Th><Th>Потребител</Th><Th>Материали</Th><Th>Ремонт</Th><Th>Безопасност</Th><Th>AI идеи</Th><Th>Кога</Th></tr>
            </thead>
            <tbody className="divide-y divide-line">
              {data.items.map((s) => {
                const img = photoUrl(s.photo_url)
                return (
                  <tr key={s.id} className="align-top">
                    <Td>{img ? <img src={img} alt="" className="h-11 w-11 rounded-lg object-cover" /> : <span className="grid h-11 w-11 place-items-center rounded-lg bg-surface text-muted"><Image size={18} /></span>}</Td>
                    <Td><p className="font-semibold">{s.title}</p><p className="text-xs text-muted">{CATEGORY_BG[s.category] ?? s.category}</p></Td>
                    <Td>{s.user_name}<p className="text-xs text-muted">{s.user_city}</p></Td>
                    <Td className="text-muted">{s.materials.join(', ') || '—'}</Td>
                    <Td><b>{s.repairability ?? '—'}</b>/10</Td>
                    <Td><div className="flex flex-wrap gap-1.5">{s.safety_flags.length ? s.safety_flags.map((f) => <Badge key={f} tone="rose"><Flag size={11} />{f}</Badge>) : <Badge>Няма</Badge>}</div></Td>
                    <Td><ul className="space-y-0.5 text-xs">{s.ideas.map((i, n) => <li key={n}><span className="text-muted">{i.kind === 'repair' ? 'ремонт' : 'идея'} · </span>{i.title}</li>)}</ul></Td>
                    <Td className="text-muted">{fmtDate(s.created_at)}</Td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      )}
      {data && <Pager page={data.page} pages={data.pages} total={data.total} loading={loading} onPage={setPage} />}
    </div>
  )
}
