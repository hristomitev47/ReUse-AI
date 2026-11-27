import { BookOpen, Clock, Drill, Hammer, Paintbrush, Plus, Ruler, Scissors, Wrench } from 'lucide-react'
import { Badge, Card, Mascot, Pill, SectionTitle, Thumb } from '../ui'

const guides = [
  { title: 'Ремонт на разклатен дървен стол', time: '1 ч 30 м', level: 'Лесно', tone: 'sage' as const },
  { title: 'Нов кабел за настолна лампа', time: '45 мин', level: 'Средно', tone: 'amber' as const },
  { title: 'Лавица от дървена палета', time: '3 ч', level: 'Трудно', tone: 'rose' as const },
  { title: 'Саксия от стар буркан', time: '20 мин', level: 'Лесно', tone: 'sage' as const },
]

export default function Workshop() {
  return (
    <div className="space-y-4">
      <h2 className="text-2xl font-extrabold">Работилница</h2>

      <div>
        <SectionTitle icon={Hammer} aside={<Pill icon={Plus}>Добави</Pill>}>Моите инструменти</SectionTitle>
        <div className="-mx-4 flex gap-2 overflow-hidden px-4">
          <Pill active icon={Hammer}>Чук</Pill>
          <Pill active icon={Wrench}>Отвертки</Pill>
          <Pill active icon={Drill}>Бормашина</Pill>
          <Pill active icon={Ruler}>Ролетка</Pill>
          <Pill icon={Scissors}>Ножица</Pill>
          <Pill icon={Paintbrush}>Четки</Pill>
        </div>
      </div>

      <div className="flex items-center gap-3 rounded-2xl bg-clay-soft p-3">
        <Mascot className="h-16 w-16 shrink-0" />
        <p className="text-sm text-[#7a4527]"><b>Ежко:</b> Показвам само стъпки, които можеш да направиш с твоите инструменти.</p>
      </div>

      <div>
        <SectionTitle icon={BookOpen} aside={<Badge tone="neutral">4</Badge>}>Запазени ръководства</SectionTitle>
        <div className="space-y-2.5">
          {guides.map((g) => (
            <Card key={g.title} className="flex items-center gap-3 p-3.5">
              <Thumb icon={BookOpen} tone="clay" className="h-12 w-12" />
              <div className="min-w-0 flex-1">
                <p className="text-sm font-semibold leading-snug">{g.title}</p>
                <div className="mt-1.5 flex items-center gap-2">
                  <Badge tone="neutral" icon={Clock}>{g.time}</Badge>
                  <Badge tone={g.tone}>{g.level}</Badge>
                </div>
              </div>
            </Card>
          ))}
        </div>
      </div>
    </div>
  )
}
