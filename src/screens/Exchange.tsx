import { Armchair, Bike, GraduationCap, HeartHandshake, MapPin, Shirt, Sparkles } from 'lucide-react'
import { Badge, Card, Pill, SectionTitle, Thumb } from '../ui'

const listings = [
  { icon: Armchair, title: 'Фотьойл от 90-те, добро състояние', where: 'Лозенец · 300 м', who: 'Ивайла К.', match: 94 },
  { icon: Bike, title: 'Детско колело 16"', where: 'Лозенец · 800 м', who: 'Георги П.', match: 88 },
  { icon: Shirt, title: 'Зимни якета, детски 6–8 г.', where: 'Хладилника · 1,4 км', who: 'Десислава М.', match: 81 },
]

export default function Exchange() {
  return (
    <div className="space-y-4">
      <h2 className="text-2xl font-extrabold">Подарявам и Търся</h2>
      <div className="grid grid-cols-2 rounded-xl bg-surface p-1">
        <button type="button" onClick={() => {}} className="rounded-lg bg-card py-2 text-sm font-semibold text-sage shadow-sm">Подарявам</button>
        <button type="button" onClick={() => {}} className="rounded-lg py-2 text-sm font-medium text-muted">Търся</button>
      </div>
      <div className="flex gap-2 overflow-hidden"><Pill active icon={MapPin}>Лозенец</Pill><Pill>Мебели</Pill><Pill>Дрехи</Pill><Pill>Детски</Pill></div>

      <div className="space-y-2.5">
        {listings.map(({ icon, title, where, who, match }) => (
          <Card key={title} className="flex gap-3 p-3.5">
            <Thumb icon={icon} tone="neutral" className="h-16 w-16" />
            <div className="min-w-0 flex-1">
              <p className="text-sm font-semibold leading-snug">{title}</p>
              <p className="mt-0.5 text-xs text-muted">{where} · {who}</p>
              <div className="mt-2"><Badge icon={Sparkles}>AI съвпадение {match}%</Badge></div>
            </div>
          </Card>
        ))}
      </div>

      <div>
        <SectionTitle icon={HeartHandshake}>Търсят в района</SectionTitle>
        <Card className="border-clay/30 bg-clay-soft/50">
          <div className="flex gap-3">
            <Thumb icon={GraduationCap} tone="clay" className="h-14 w-14" />
            <div>
              <p className="text-sm font-semibold">ЦДГ „Слънчице“, Лозенец</p>
              <p className="text-xs text-muted">Дървени конструктори, пъзели и детски книги</p>
            </div>
          </div>
          <div className="mt-3 flex items-center gap-2">
            <Badge tone="amber">5 от 15 събрани</Badge>
            <Badge icon={Sparkles}>Съвпада с твой инвентар</Badge>
          </div>
        </Card>
      </div>
    </div>
  )
}
