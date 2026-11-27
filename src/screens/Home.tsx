import { Camera, ChevronRight, Flame, Leaf, Lamp, Wind, Wrench, Armchair } from 'lucide-react'
import { Badge, Btn, Card, Mascot, SectionTitle, Thumb } from '../ui'

export default function Home() {
  return (
    <div className="space-y-4">
      <Card className="flex items-center gap-3 bg-sage-soft/60 p-4">
        <Mascot className="h-24 w-24 shrink-0" />
        <div>
          <p className="text-xs font-medium text-sage">Майстор Ежко</p>
          <h2 className="text-lg font-extrabold leading-snug">Добро утро, Милена!</h2>
          <p className="mt-1 text-sm text-muted">Хайде да намерим втори живот за нещо днес.</p>
        </div>
      </Card>

      <div className="grid grid-cols-3 gap-2.5">
        {[
          { icon: Leaf, v: '14,8 кг', l: 'спасени' },
          { icon: Wind, v: '36 кг', l: 'CO₂' },
          { icon: Flame, v: '12 дни', l: 'серия' },
        ].map(({ icon: I, v, l }) => (
          <Card key={l} className="p-3 text-center">
            <I size={18} className="mx-auto text-sage" />
            <p className="mt-1.5 font-display text-base font-extrabold">{v}</p>
            <p className="text-[11px] text-muted">{l}</p>
          </Card>
        ))}
      </div>

      <Card className="border-sage/30 bg-sage p-5 text-white">
        <span className="grid h-12 w-12 place-items-center rounded-2xl bg-white/15"><Camera size={24} /></span>
        <h3 className="mt-3 text-lg font-bold">Снимай вещ с AI</h3>
        <p className="mt-1 text-sm text-white/80">Разбери от какво е направена, може ли да се поправи и какво да правиш с нея.</p>
        <Btn variant="ghost" icon={Camera} className="mt-4 w-full">Сканирай вещ</Btn>
      </Card>

      <div>
        <SectionTitle icon={Wrench} aside={<span className="text-xs font-medium text-sage">Всички</span>}>Продължи ремонта</SectionTitle>
        <Card className="flex items-center gap-3 p-3.5">
          <Thumb icon={Armchair} tone="clay" className="h-14 w-14" />
          <div className="min-w-0 flex-1">
            <p className="truncate text-sm font-semibold">Винтидж дървен стол</p>
            <p className="text-xs text-muted">Стъпка 2 от 4 · още ~1 ч</p>
            <div className="mt-2 h-1.5 rounded-full bg-surface"><div className="h-1.5 w-1/2 rounded-full bg-clay" /></div>
          </div>
          <ChevronRight size={18} className="text-muted" />
        </Card>
        <Card className="mt-2.5 flex items-center gap-3 p-3.5">
          <Thumb icon={Lamp} tone="sage" className="h-14 w-14" />
          <div className="min-w-0 flex-1">
            <p className="truncate text-sm font-semibold">Стар настолен абажур</p>
            <p className="text-xs text-muted">Идеи за преправяне</p>
            <div className="mt-2"><Badge tone="amber">Не е започнато</Badge></div>
          </div>
          <ChevronRight size={18} className="text-muted" />
        </Card>
      </div>
    </div>
  )
}
