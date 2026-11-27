import { Bell, Check, ChevronDown, Eye, MapPin, Moon, Sun, Volume2 } from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import { Card, SectionTitle, Toggle } from '../ui'

function ThemeCard({ name, hint, selected, dark }: { name: string; hint: string; selected?: boolean; dark?: boolean }) {
  const bg = dark ? '#1a211c' : '#f5f6f0'
  const card = dark ? '#232d26' : '#fcfdf9'
  const ink = dark ? '#e4eadf' : '#1f2922'
  const line = dark ? '#34413a' : '#dce2d5'
  const accent = dark ? '#7fb394' : '#3b6e52'
  return (
    <button type="button" onClick={() => {}} className={`rounded-2xl border-2 bg-card p-2.5 text-left ${selected ? 'border-sage' : 'border-line'}`}>
      <div className="rounded-xl p-2.5" style={{ background: bg, border: `1px solid ${line}` }}>
        <span className="mb-2 block h-1.5 w-10 rounded-full" style={{ background: ink, opacity: 0.7 }} />
        <div className="space-y-1.5 rounded-lg p-2" style={{ background: card, border: `1px solid ${line}` }}>
          <span className="block h-1.5 w-14 rounded-full" style={{ background: ink, opacity: 0.8 }} />
          <span className="block h-1.5 w-full rounded-full" style={{ background: ink, opacity: 0.25 }} />
          <span className="inline-block h-4 w-10 rounded-md" style={{ background: accent }} />
        </div>
      </div>
      <div className="mt-2.5 flex items-center justify-between">
        <div>
          <p className="flex items-center gap-1 text-sm font-semibold">{dark ? <Moon size={13} /> : <Sun size={13} />}{name}</p>
          <p className="text-[11px] text-muted">{hint}</p>
        </div>
        {selected && <span className="grid h-5 w-5 place-items-center rounded-full bg-sage text-white"><Check size={12} /></span>}
      </div>
    </button>
  )
}

function Row({ icon: I, title, desc, on }: { icon: LucideIcon; title: string; desc: string; on?: boolean }) {
  return (
    <li className="flex items-center gap-3 py-3">
      <span className="grid h-9 w-9 shrink-0 place-items-center rounded-lg bg-surface text-sage"><I size={16} /></span>
      <div className="min-w-0 flex-1">
        <p className="text-sm font-semibold">{title}</p>
        <p className="text-xs text-muted">{desc}</p>
      </div>
      <Toggle on={on} />
    </li>
  )
}

export default function Settings() {
  return (
    <div className="space-y-4">
      <div>
        <h2 className="text-2xl font-extrabold">Настройки</h2>
        <p className="text-sm text-muted">Комфорт за очите</p>
      </div>
      <Card>
        <SectionTitle icon={Eye}>Тема</SectionTitle>
        <div className="grid grid-cols-2 gap-2.5">
          <ThemeCard name="Warm Linen" hint="за деня" selected />
          <ThemeCard name="Dark Moss" hint="за вечерта" dark />
        </div>
      </Card>
      <Card>
        <SectionTitle icon={MapPin}>Град</SectionTitle>
        <span className="flex items-center justify-between rounded-xl border border-line bg-canvas px-3 py-2.5 text-sm">
          София, ж.к. Лозенец <ChevronDown size={16} className="text-muted" />
        </span>
      </Card>
      <Card>
        <SectionTitle icon={Bell}>Известия</SectionTitle>
        <ul className="divide-y divide-line">
          <Row icon={Bell} title="Нови съвпадения" desc="Когато някой подари нещо за теб" on />
          <Row icon={Moon} title="Автоматична тъмна тема" desc="След 20:00 вечерта" on />
          <Row icon={Volume2} title="Звуци" desc="Тихи тонове" />
        </ul>
      </Card>
    </div>
  )
}
