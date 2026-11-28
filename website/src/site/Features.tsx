import { Camera, Lightbulb, Recycle, ShieldAlert, Users, Wrench } from 'lucide-react'
import CardFlip from '../components/kokonutui/card-flip'
import SpotlightCard from '../components/SpotlightCard'

const FEATURES = [
  [Camera, 'Снимай вещ', 'AI разпознава материала и преценява ремонтируемостта от 0 до 10.'],
  [Wrench, 'Лесни стъпки', 'Ремонт, съобразен с инструментите, които имаш у дома.'],
  [Lightbulb, '3 идеи за преправяне', 'Когато поправката не си струва, вещта получава нова роля.'],
  [ShieldAlert, 'Безопасност', 'Предупреждения за ток, оловен лак и остри ръбове.'],
  [Users, 'Еко Хъб', 'Споделяй идеи; всяка публикация минава през модератор.'],
  [Recycle, 'Къде да предадеш', 'Кратък текстов съвет според материала и града.'],
] as const

const STEPS = [
  ['1', 'Снимай', 'Направи снимка или избери от галерията. GPS данните се махат още на телефона.'],
  ['2', 'Разбери', 'Получаваш диагноза: материали, ремонтируемост, рискове и стъпки.'],
  ['3', 'Действай', 'Поправи, преправи, сподели в Хъба или предай на правилното място.'],
] as const

export default function Features() {
  return (
    <section id="features" className="mx-auto max-w-6xl px-4 py-16">
      <h2 className="text-center text-3xl font-extrabold">Какво прави ReUse AI</h2>
      <div className="mt-8 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {FEATURES.map(([Icon, title, text]) => (
          <SpotlightCard key={title} theme="light" spotlightColor="#3b6e52" intensity={0.1} flare={false} className="rounded-2xl border border-line bg-card">
            <div className="p-5">
              <span className="grid h-11 w-11 place-items-center rounded-xl bg-sage-soft text-sage"><Icon size={22} /></span>
              <h3 className="mt-3 text-lg font-bold">{title}</h3>
              <p className="mt-1 text-sm text-muted">{text}</p>
            </div>
          </SpotlightCard>
        ))}
      </div>

      <h3 className="mt-14 text-center text-xl font-bold">Три стъпки <span className="font-normal text-muted">— докосни картата, за да я обърнеш</span></h3>
      <div className="mt-6 flex flex-wrap justify-center gap-8 pb-4">
        {STEPS.map(([n, title, text]) => (
          <CardFlip
            key={n}
            label={`Стъпка ${n}: ${title}`}
            className="!aspect-auto !h-56 !w-64"
            faceClassName="rounded-2xl border border-line bg-card"
            front={
              <div className="flex h-full flex-col items-center justify-center gap-3 p-5 text-center">
                <span className="grid h-14 w-14 place-items-center rounded-full bg-clay-soft font-display text-2xl font-extrabold text-clay-dark">{n}</span>
                <span className="text-xl font-bold">{title}</span>
              </div>
            }
            back={<div className="flex h-full items-center justify-center p-5 text-center text-sm">{text}</div>}
          />
        ))}
      </div>
    </section>
  )
}
