import { AlertTriangle, Armchair, Hammer, Lightbulb, Puzzle, Recycle } from 'lucide-react'
import { Badge, Btn, Card, Check, Mascot, Pill, SectionTitle, Thumb } from '../ui'

export default function Diagnosis() {
  return (
    <div className="space-y-4">
      <Card className="flex gap-3 p-3.5">
        <Thumb icon={Armchair} tone="clay" className="h-20 w-20" />
        <div>
          <h2 className="text-lg font-extrabold leading-tight">Винтидж дървен стол</h2>
          <p className="mt-0.5 text-xs text-muted">Сканирано днес · 09:12</p>
          <div className="mt-2 flex flex-wrap gap-1.5">
            <Badge tone="neutral">Масивен бук</Badge><Badge tone="neutral">Лак</Badge><Badge tone="neutral">Текстил</Badge>
          </div>
        </div>
      </Card>

      <div className="flex items-start gap-2.5">
        <span className="grid h-10 w-10 shrink-0 place-items-center overflow-hidden rounded-full bg-sage-soft">
          <Mascot className="h-10 w-10" />
        </span>
        <div className="rounded-2xl rounded-tl-md border border-line bg-card p-3.5 text-sm">
          Този стол си струва спасяването! Конструкцията е здрава — само ставите са разхлабени.
        </div>
      </div>

      <Card>
        <div className="flex items-center justify-between">
          <p className="text-sm font-semibold">Ремонтируемост</p>
          <span className="font-display text-xl font-extrabold text-sage">8/10</span>
        </div>
        <div className="mt-2 h-2.5 rounded-full bg-surface"><div className="h-2.5 w-[80%] rounded-full bg-sage" /></div>
        <div className="mt-3 flex items-start gap-2 rounded-xl bg-[#f3ecd2] p-3 text-xs text-[#6b5a1c]">
          <AlertTriangle size={16} className="mt-0.5 shrink-0" />
          Старият лак може да съдържа олово. Шлайфай с маска FFP2 и проветрявай.
        </div>
      </Card>

      <div>
        <SectionTitle icon={Lightbulb}>3 идеи за преправяне</SectionTitle>
        <div className="space-y-2">
          {['Градинска пейка от два стола', 'Стойка за растения', 'Детско столче с нова седалка'].map((t, i) => (
            <Card key={t} className="flex items-center gap-3 p-3">
              <span className="grid h-7 w-7 shrink-0 place-items-center rounded-full bg-clay-soft text-xs font-bold text-clay">{i + 1}</span>
              <span className="text-sm">{t}</span>
            </Card>
          ))}
        </div>
      </div>

      <Card>
        <SectionTitle icon={Hammer}>Стъпки за ремонт</SectionTitle>
        <p className="mb-2 text-xs text-muted">Филтрирано по твоите инструменти</p>
        <div className="mb-3 flex flex-wrap gap-1.5">
          <Pill active>Шкурка</Pill><Pill active>Отвертка</Pill><Pill active>Лепило</Pill>
        </div>
        <ol className="space-y-2.5 text-sm">
          {['Стегни разклатените съединения с отвертка.', 'Нанеси дърволепило и стегни за 12 часа.', 'Изшлайфай лака с шкурка P120, после P240.', 'Покрий с воден лак на 2 тънки слоя.'].map((s, i) => (
            <li key={s} className="flex gap-2.5">
              <span className="grid h-6 w-6 shrink-0 place-items-center rounded-full bg-sage text-xs font-bold text-white">{i + 1}</span>
              <span className="pt-0.5">{s}</span>
            </li>
          ))}
        </ol>
      </Card>

      <Card>
        <SectionTitle icon={Puzzle}>Части за спасяване</SectionTitle>
        <ul className="space-y-2 text-sm">
          {['Облегалка от масивно дърво', 'Метални винтове и накрайници', 'Текстилна седалка (за калъфи)'].map((p, i) => (
            <li key={p} className="flex items-center gap-2.5"><Check checked={i < 2} />{p}</li>
          ))}
        </ul>
      </Card>

      <div className="flex items-start gap-3 rounded-2xl bg-surface p-4 text-sm">
        <Recycle size={18} className="mt-0.5 shrink-0 text-sage" />
        <p className="text-muted"><b className="text-ink">Ако не стане за ремонт:</b> подари го на съсед или го предай при общинското събиране на едрогабаритни отпадъци — не го слагай в кофата.</p>
      </div>

      <Btn variant="clay" icon={Hammer} className="w-full">Запази ръководството</Btn>
    </div>
  )
}
