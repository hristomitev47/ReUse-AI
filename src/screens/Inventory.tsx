import { Armchair, BookOpen, Flower2, Lamp, Package, Shirt, Plus } from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import { Badge, Card, Pill, Thumb } from '../ui'

type Tag = 'За ремонт' | 'За подаряване' | 'Части'
const tone = { 'За ремонт': 'clay', 'За подаряване': 'sage', 'Части': 'amber' } as const

const items: { icon: LucideIcon; name: string; room: string; tags: Tag[] }[] = [
  { icon: Armchair, name: 'Винтидж дървен стол', room: 'Килер', tags: ['За ремонт'] },
  { icon: Lamp, name: 'Стар настолен абажур', room: 'Килер', tags: ['Части', 'За ремонт'] },
  { icon: BookOpen, name: 'Кашон с учебници', room: 'Килер', tags: ['За подаряване'] },
  { icon: Flower2, name: 'Счупени керамични саксии', room: 'Балкон', tags: ['Части'] },
  { icon: Package, name: 'Дървени щайги', room: 'Балкон', tags: ['За подаряване'] },
  { icon: Shirt, name: 'Зимно палто, размер M', room: 'Гардероб', tags: ['За подаряване'] },
]

export default function Inventory() {
  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <h2 className="text-2xl font-extrabold">Моят инвентар</h2>
        <span className="grid h-9 w-9 place-items-center rounded-full bg-sage text-white"><Plus size={18} /></span>
      </div>
      <div className="flex gap-2 overflow-hidden"><Pill active>Всички</Pill><Pill>Килер</Pill><Pill>Балкон</Pill><Pill>Гардероб</Pill></div>
      <div className="space-y-2.5">
        {items.map(({ icon, name, room, tags }) => (
          <Card key={name} className="flex items-center gap-3 p-3">
            <Thumb icon={icon} tone={tags[0] === 'За ремонт' ? 'clay' : 'sage'} className="h-14 w-14" />
            <div className="min-w-0 flex-1">
              <p className="truncate text-sm font-semibold">{name}</p>
              <p className="text-xs text-muted">{room}</p>
              <div className="mt-1.5 flex flex-wrap gap-1.5">{tags.map((t) => <Badge key={t} tone={tone[t]}>{t}</Badge>)}</div>
            </div>
          </Card>
        ))}
      </div>
    </div>
  )
}
