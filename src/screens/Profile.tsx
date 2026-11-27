import { Award, Coins, Flame, Gift, Hammer, Leaf, MapPin, Paintbrush, Recycle, Scissors, Sprout, Wind, Wrench } from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import { Badge, Card, Mascot, SectionTitle } from '../ui'

const impact: { icon: LucideIcon; value: string; label: string; tone: string }[] = [
  { icon: Leaf, value: '86,4 кг', label: 'Избегнати отпадъци', tone: 'bg-sage-soft text-sage' },
  { icon: Wind, value: '212 кг', label: 'CO₂ спестени', tone: 'bg-surface text-sage' },
  { icon: Coins, value: '340 €', label: 'Спестени пари', tone: 'bg-clay-soft text-clay' },
  { icon: Flame, value: '12 дни', label: 'Поредна серия', tone: 'bg-[#f3ecd2] text-[#7a6420]' },
]

export default function Profile() {
  return (
    <div className="space-y-4">
      <div className="flex items-center gap-3">
        <span className="grid h-16 w-16 place-items-center rounded-full bg-sage font-display text-xl font-extrabold text-white">МД</span>
        <div>
          <h2 className="text-xl font-extrabold">Милена Димитрова</h2>
          <p className="flex items-center gap-1 text-sm text-muted"><MapPin size={14} />София, ж.к. Лозенец</p>
        </div>
      </div>

      <Card className="bg-sage-soft/60 p-4">
        <div className="flex items-center gap-3">
          <Mascot className="h-20 w-20 shrink-0" />
          <div className="min-w-0 flex-1">
            <p className="text-xs font-medium text-sage">Твоят спътник</p>
            <p className="font-display text-base font-extrabold leading-tight">Ниво 4: Майстор на вещите</p>
            <p className="mt-0.5 text-xs text-muted">1 240 / 1 600 точки</p>
          </div>
        </div>
        <div className="mt-3 h-2.5 rounded-full bg-card"><div className="h-2.5 w-[77%] rounded-full bg-sage" /></div>
      </Card>

      <div className="grid grid-cols-2 gap-2.5">
        {impact.map(({ icon: I, value, label, tone }) => (
          <Card key={label} className="p-3.5">
            <span className={`grid h-9 w-9 place-items-center rounded-xl ${tone}`}><I size={18} /></span>
            <p className="mt-2 font-display text-xl font-extrabold">{value}</p>
            <p className="text-[11px] text-muted">{label}</p>
          </Card>
        ))}
      </div>

      <Card>
        <p className="mb-2 text-xs font-medium text-muted">Инструменти</p>
        <div className="flex flex-wrap gap-1.5"><Badge icon={Hammer}>Чук</Badge><Badge icon={Wrench}>Отвертки</Badge><Badge icon={Hammer}>Бормашина</Badge></div>
        <p className="mb-2 mt-3 text-xs font-medium text-muted">Умения</p>
        <div className="flex flex-wrap gap-1.5"><Badge tone="clay" icon={Scissors}>Шиене</Badge><Badge tone="clay" icon={Paintbrush}>Лакиране</Badge><Badge tone="clay" icon={Hammer}>Дърводелство</Badge></div>
      </Card>

      <div>
        <SectionTitle icon={Award}>Спечелени значки</SectionTitle>
        <div className="flex gap-3 overflow-hidden">
          {[{ i: Sprout, n: 'Първа стъпка' }, { i: Wrench, n: 'Поправяч' }, { i: Gift, n: 'Щедър съсед' }, { i: Recycle, n: 'Рециклатор' }].map(({ i: I, n }) => (
            <div key={n} className="w-16 shrink-0 text-center">
              <span className="mx-auto grid h-14 w-14 place-items-center rounded-2xl bg-sage-soft text-sage"><I size={24} /></span>
              <p className="mt-1 text-[11px] leading-tight">{n}</p>
            </div>
          ))}
        </div>
      </div>
    </div>
  )
}
