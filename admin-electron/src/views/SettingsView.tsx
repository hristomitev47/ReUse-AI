import { useEffect, useState } from 'react'
import { Plus, Save, X } from 'lucide-react'
import { api } from '../api'
import { EmptyState, ErrorBanner, Spinner, ViewHeader, loadCategoryNames, useAction, useLoad } from '../hooks'
import { Badge, Btn, Card, Toggle } from '../ui'

interface Cat { id: string; name: string }
interface Rule { id: string; text: string; enabled: boolean }
interface Guide { city: string; material: string; guidance: string }
interface Cfg { item_categories: Cat[]; safety_rules: Rule[]; cities: string[]; disposal_guidelines: Guide[] }

export default function SettingsView() {
  const { data, error, loading, reload } = useLoad(() => api.get<Cfg>('/api/admin/settings'))
  const [cfg, setCfg] = useState<Cfg | null>(null)
  const [newCity, setNewCity] = useState('')
  const action = useAction()
  const saving = action.busy.has('save')
  const [saved, setSaved] = useState(false)

  useEffect(() => { if (data) setCfg(structuredClone(data)) }, [data])

  const save = () =>
    action.run('save', async () => {
      if (!cfg) return
      setSaved(false)
      await api.send('PUT', '/api/admin/settings', { item_categories: cfg.item_categories, safety_rules: cfg.safety_rules, cities: cfg.cities, disposal_guidelines: cfg.disposal_guidelines })
      await loadCategoryNames()
      setSaved(true)
      await reload()
    })

  return (
    <div>
      <ViewHeader title="Настройки на системата" desc="Редактируема конфигурация от таблица system_settings." onRefresh={reload} loading={loading}
        extra={<Btn variant="primary" icon={Save} onClick={save} disabled={saving || !cfg}>{saving ? 'Записване…' : 'Запази'}</Btn>} />
      {error && <ErrorBanner message={error} onRetry={reload} />}
      {action.error && <div className="mb-4"><ErrorBanner message={action.error} onRetry={save} /></div>}
      {saved && !action.error && <p className="mb-4 rounded-xl bg-sage-soft p-3 text-sm text-sage">Записано в SQL.</p>}
      {loading && !cfg && <Spinner />}
      {cfg && (
        <div className="space-y-4">
          <div className="grid gap-4 lg:grid-cols-3">
            <Card>
              <h3 className="mb-3 text-sm font-bold">Категории вещи</h3>
              {cfg.item_categories.length === 0 && <EmptyState title="Няма категории" hint="Началните категории идват от database/seed.sql." />}
              <ul className="space-y-2">
                {cfg.item_categories.map((c, i) => (
                  <li key={c.id} className="flex items-center gap-2">
                    <input value={c.name} maxLength={40} onChange={(e) => setCfg({ ...cfg, item_categories: cfg.item_categories.map((x, j) => (j === i ? { ...x, name: e.target.value } : x)) })}
                      className="w-full rounded-lg border border-line bg-canvas px-2.5 py-1.5 text-sm outline-none focus:border-sage" />
                    <span className="font-mono text-[10px] text-muted">{c.id}</span>
                  </li>
                ))}
              </ul>
            </Card>
            <Card>
              <h3 className="mb-3 text-sm font-bold">Правила за безопасност</h3>
              {cfg.safety_rules.length === 0 && <EmptyState title="Няма правила" hint="Началните правила идват от database/seed.sql." />}
              <ul className="space-y-3 text-sm">
                {cfg.safety_rules.map((r, i) => r.id !== 'auto_review' && (
                  <li key={r.id} className="flex items-center justify-between gap-3">
                    <span>{r.text}</span>
                    <Toggle on={r.enabled} onChange={(v) => setCfg({ ...cfg, safety_rules: cfg.safety_rules.map((x, j) => (j === i ? { ...x, enabled: v } : x)) })} />
                  </li>
                ))}
              </ul>
            </Card>
            <Card>
              <h3 className="mb-3 text-sm font-bold">Градове в България</h3>
              {cfg.cities.length === 0 && <EmptyState title="Няма градове" hint="Добави първия град от полето по-долу и натисни „Запази“." />}
              <div className="flex flex-wrap gap-1.5">
                {cfg.cities.map((c) => (
                  <Badge key={c} tone="neutral">{c}
                    <button type="button" aria-label={`Премахни ${c}`} onClick={() => setCfg({ ...cfg, cities: cfg.cities.filter((x) => x !== c) })}><X size={12} /></button>
                  </Badge>
                ))}
              </div>
              <form className="mt-4 flex gap-2" onSubmit={(e) => { e.preventDefault(); const v = newCity.trim(); if (v && !cfg.cities.includes(v)) setCfg({ ...cfg, cities: [...cfg.cities, v] }); setNewCity('') }}>
                <input value={newCity} maxLength={80} onChange={(e) => setNewCity(e.target.value)} placeholder="Нов град"
                  className="w-full rounded-lg border border-line bg-canvas px-2.5 py-1.5 text-sm outline-none focus:border-sage" />
                <button type="submit" className="rounded-lg bg-surface px-3 text-sage"><Plus size={16} /></button>
              </form>
            </Card>
          </div>
          <Card>
            <h3 className="mb-1 text-sm font-bold">Правила за предаване по градове</h3>
            <p className="mb-3 text-xs text-muted">„*“ означава всички градове. Текстът се подава на AI при анализ. Натисни „Запази“ след промяна.</p>
            {cfg.disposal_guidelines.length === 0 && <EmptyState title="Няма правила за предаване" hint="Добави първото с бутона по-долу." />}
            <ul className="space-y-2">
              {cfg.disposal_guidelines.map((g, i) => (
                <li key={i} className="grid gap-2 md:grid-cols-[130px_180px_1fr_auto]">
                  {(['city', 'material', 'guidance'] as const).map((key) => (
                    <input key={key} aria-label={key === 'city' ? 'Град' : key === 'material' ? 'Материал' : 'Съвет'} value={g[key]} maxLength={key === 'guidance' ? 500 : 80}
                      onChange={(e) => setCfg({ ...cfg, disposal_guidelines: cfg.disposal_guidelines.map((x, j) => (j === i ? { ...x, [key]: e.target.value } : x)) })}
                      className="rounded-lg border border-line bg-canvas px-2.5 py-1.5 text-sm outline-none focus:border-sage" />
                  ))}
                  <button type="button" aria-label="Премахни правилото" onClick={() => setCfg({ ...cfg, disposal_guidelines: cfg.disposal_guidelines.filter((_, j) => j !== i) })} className="px-2 text-clay"><X size={16} /></button>
                </li>
              ))}
            </ul>
            <div className="mt-3">
              <Btn small icon={Plus} onClick={() => setCfg({ ...cfg, disposal_guidelines: [...cfg.disposal_guidelines, { city: '*', material: '', guidance: '' }] })}>Добави правило</Btn>
            </div>
          </Card>
        </div>
      )}
    </div>
  )
}
