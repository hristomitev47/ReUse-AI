import { useState } from 'react'
import { Check, Heart, Image, MessageCircle, RotateCcw, Star, Trash2 } from 'lucide-react'
import { api, photoUrl } from '../api'
import { CATEGORY_BG, ErrorBanner, Spinner, ViewHeader, useLoad } from '../hooks'
import { Badge, Btn, Card } from '../ui'

interface P {
  id: string; status: string; category: string; caption: string | null; author_name: string; author_city: string
  idea_title: string; idea_kind: string; difficulty: string; est_minutes: number | null; item_title: string
  photo_url: string | null; likes_count: number; comments_count: number
}
const STATUS: Record<string, { label: string; tone: 'amber' | 'sage' | 'clay' | 'rose' }> = {
  pending: { label: 'Чака одобрение', tone: 'amber' },
  approved: { label: 'Одобрена', tone: 'sage' },
  featured: { label: 'Избор на Ежко', tone: 'clay' },
  removed: { label: 'Премахната', tone: 'rose' },
}
const FILTERS = [['', 'Всички'], ['pending', 'Чакащи'], ['approved', 'Одобрени'], ['featured', 'Избор на Ежко'], ['removed', 'Премахнати']]

export default function Moderation() {
  const [status, setStatus] = useState('')
  const [actionError, setActionError] = useState<string | null>(null)
  const { data, error, loading, reload } = useLoad(() => api.get<P[]>(`/api/admin/hub-posts${status ? `?status=${status}` : ''}`), [status])

  async function act(id: string, action: 'approve' | 'feature' | 'remove' | 'restore') {
    setActionError(null)
    try {
      await api.send('PATCH', `/api/admin/hub-posts/${id}`, { action })
      await reload()
    } catch (e) {
      setActionError(e instanceof Error ? e.message : 'Грешка')
    }
  }

  return (
    <div>
      <ViewHeader title="Модерация на Еко Хъба" desc="Публикации с AI идеи от потребителите. Всяко действие се записва в admin_moderation_logs." onRefresh={reload} loading={loading} />
      <div className="mb-4 flex flex-wrap gap-2">
        {FILTERS.map(([v, l]) => (
          <button key={v} type="button" onClick={() => setStatus(v)}
            className={`rounded-full border px-3.5 py-1.5 text-sm font-medium ${status === v ? 'border-sage bg-sage text-white' : 'border-line bg-card text-muted'}`}>{l}</button>
        ))}
      </div>
      {(error || actionError) && <div className="mb-4"><ErrorBanner message={(error ?? actionError)!} onRetry={reload} /></div>}
      {loading && !data && <Spinner />}
      {data && data.length === 0 && <p className="text-sm text-muted">Няма публикации в този филтър.</p>}
      <div className="grid gap-4 xl:grid-cols-3 md:grid-cols-2">
        {data?.map((p) => {
          const st = STATUS[p.status] ?? STATUS.pending
          const img = photoUrl(p.photo_url)
          return (
            <Card key={p.id} className="flex flex-col">
              <div className="mb-3 grid h-32 place-items-center overflow-hidden rounded-xl bg-surface text-muted">
                {img ? <img src={img} alt="" className="h-full w-full object-cover" /> : <Image size={32} strokeWidth={1.5} />}
              </div>
              <div className="flex items-center justify-between"><Badge tone="neutral">{CATEGORY_BG[p.category] ?? p.category}</Badge><Badge tone={st.tone}>{st.label}</Badge></div>
              <h3 className="mt-2 text-base font-bold leading-snug">{p.idea_title}</h3>
              <p className="text-xs text-muted">{p.author_name}, {p.author_city} · {p.item_title}</p>
              {p.caption && <p className="mt-3 text-sm text-muted">„{p.caption}“</p>}
              <p className="mt-2 flex items-center gap-3 text-xs text-muted">
                <span className="flex items-center gap-1"><Heart size={12} />{p.likes_count}</span>
                <span className="flex items-center gap-1"><MessageCircle size={12} />{p.comments_count}</span>
              </p>
              <div className="mt-4 flex flex-wrap gap-2">
                {p.status === 'removed'
                  ? <Btn small variant="primary" icon={RotateCcw} onClick={() => act(p.id, 'restore')}>Върни</Btn>
                  : <>
                      <Btn small variant="primary" icon={Check} disabled={p.status === 'approved'} onClick={() => act(p.id, 'approve')}>Одобри</Btn>
                      <Btn small variant="clay" icon={Star} disabled={p.status === 'featured'} onClick={() => act(p.id, 'feature')}>Избор на Ежко</Btn>
                      <Btn small variant="danger" icon={Trash2} onClick={() => act(p.id, 'remove')}>Премахни</Btn>
                    </>}
              </div>
            </Card>
          )
        })}
      </div>
    </div>
  )
}
