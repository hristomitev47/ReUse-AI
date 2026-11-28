import { useState } from 'react'
import Stack from '../components/Stack'

// Истински екранни снимки от Android приложението (с демонстрационни данни).
const SCREENS = [
  { file: 'camera', title: 'Снимане', text: 'Камера или галерия — един бутон до анализа.' },
  { file: 'ideas', title: 'AI идеи и стъпки за ремонт', text: 'Ремонтируемост, предупреждения, идеи и стъпки с нужните инструменти.' },
  { file: 'hub', title: 'Еко Хъб', text: 'Идеи от други хора, харесвания и коментари.' },
  { file: 'profile', title: 'Профил (данни от SQL)', text: 'Еко паспорт, инструменти у дома, имейл предпочитания и изтриване.' },
  { file: 'settings', title: 'Настройки', text: '„Дневен лен“ и „Нощен мъх“ за комфорт на очите.' },
]

function Phone({ file, title }: { file: string; title: string }) {
  return (
    <div className="h-full w-full overflow-hidden rounded-[34px] border-[8px] border-ink bg-ink">
      <img src={`/screens/${file}.png`} alt={`Екран от приложението: ${title}`} className="h-full w-full rounded-[26px] object-cover object-top" draggable={false} />
    </div>
  )
}

export default function Showcase() {
  const [index, setIndex] = useState(0)
  return (
    <section id="screens" className="mx-auto max-w-6xl px-4 py-16">
      <h2 className="text-center text-3xl font-extrabold">Приложението отблизо</h2>
      <p className="mt-2 text-center text-muted">Плъзни или докосни телефона, за да прелистиш петте екрана. Данните на снимките са демонстрационни.</p>
      <div className="mt-10 grid items-center gap-10 md:grid-cols-2">
        <div className="mx-auto h-[520px] w-[250px]">
          <Stack
            cards={SCREENS.map((s) => <Phone key={s.file} file={s.file} title={s.title} />)}
            radius={34} frame={0} visible={3} sendToBackOnClick tilt={4} onChange={setIndex}
          />
        </div>
        <ol className="space-y-2" aria-live="polite">
          {SCREENS.map((s, i) => (
            <li key={s.file} aria-current={i === index} className={`rounded-2xl border p-4 transition-colors ${i === index ? 'border-sage bg-sage-soft' : 'border-line bg-card'}`}>
              <h3 className="font-bold">{i + 1}. {s.title}</h3>
              <p className="text-sm text-muted">{s.text}</p>
            </li>
          ))}
        </ol>
      </div>
    </section>
  )
}
