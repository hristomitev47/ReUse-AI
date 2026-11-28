import { Download, ShieldCheck, UserCheck } from 'lucide-react'
import { animate, useReducedMotion } from 'motion/react'
import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import BlurText from '../components/BlurText'
import DotGrid from '../components/DotGrid'
import TiltedCard from '../components/TiltedCard'
import { getJson } from '../lib/api'
import { parseStats } from '../lib/logic'
import type { Stats } from '../lib/logic'

function CountUp({ value, suffix = '' }: { value: number; suffix?: string }) {
  const reduce = useReducedMotion()
  const [shown, setShown] = useState(0)
  useEffect(() => {
    if (reduce) return setShown(value)
    const controls = animate(0, value, { duration: 1.2, ease: 'easeOut', onUpdate: setShown })
    return () => controls.stop()
  }, [value, reduce])
  return <>{Math.round(shown).toLocaleString('bg-BG')}{suffix}</>
}

function ImpactCounters() {
  const [stats, setStats] = useState<Stats | null>(null)
  const [state, setState] = useState<'loading' | 'ready' | 'offline'>('loading')
  const load = useCallback(async () => {
    setState('loading')
    try {
      const parsed = parseStats(await getJson('/api/public/stats'))
      setStats(parsed)
      setState(parsed ? 'ready' : 'offline')
    } catch {
      setState('offline')
    }
  }, [])
  useEffect(() => void load(), [load])

  const items: [string, number | undefined, string][] = [
    ['сканирани вещи', stats?.items_scanned, ''],
    ['спестени CO₂', stats?.co2_saved_kg, ' кг'],
    ['идеи в Еко Хъба', stats?.hub_ideas, ''],
  ]
  return (
    <div aria-live="polite">
      <dl className="grid grid-cols-3 gap-3">
        {items.map(([label, value, suffix]) => (
          <div key={label} className="flex flex-col rounded-2xl border border-line bg-card px-3 py-3 text-center">
            <dt className="order-2 text-xs text-muted">{label}</dt>
            <dd className="font-display text-2xl font-extrabold text-sage">
              {state === 'ready' && value !== undefined ? <CountUp value={value} suffix={suffix} />
                : state === 'loading' ? <span className="inline-block h-6 w-10 animate-pulse rounded bg-surface" /> : '—'}
            </dd>
          </div>
        ))}
      </dl>
      {state === 'offline' && (
        <p className="mt-2 text-xs text-muted">
          Статистиката временно не е достъпна. <button type="button" onClick={load} className="font-semibold text-sage underline">Опитай пак</button>
        </p>
      )}
    </div>
  )
}

export default function Hero() {
  const reduce = useReducedMotion() ?? false
  return (
    <section className="relative overflow-hidden">
      <div aria-hidden="true" className="absolute inset-0 opacity-70">
        <DotGrid dotSize={4} gap={24} baseColor="#dce2d5" activeColor="#3b6e52" glow={0} proximity={110} intro={false} paused={reduce} mouseInteraction={!reduce} clickShock={false} />
      </div>
      <div className="relative mx-auto grid max-w-6xl items-center gap-10 px-4 py-14 md:grid-cols-[1.2fr_1fr] md:py-20">
        <div className="space-y-6">
          <p className="inline-flex items-center gap-2 rounded-full border border-line bg-card px-4 py-1.5 text-sm font-semibold text-clay-dark">
            <ShieldCheck size={16} />100% Безплатно · Без скрити такси
          </p>
          <h1 className="font-display text-4xl font-extrabold md:text-5xl" aria-label="Не изхвърляй. Снимай, поправи, сподели.">
            <span aria-hidden="true">
              <BlurText text="Не изхвърляй. Снимай, поправи, сподели." animateBy="words" delay={90} stepDuration={0.3} blur={8} distance={20} />
            </span>
          </h1>
          <p className="max-w-xl text-lg text-muted">
            Снимаш вещ → Майстор Ежко разпознава материала, преценява дали може да се поправи и предлага идеи за ремонт, преправяне или предаване.
          </p>
          <div className="flex flex-wrap gap-3">
            <Link to="/#download" className="inline-flex items-center gap-2 rounded-2xl bg-sage px-5 py-3 font-semibold text-card hover:bg-sage-dark">
              <Download size={18} />Изтегли Android (.apk)
            </Link>
            <Link to="/#apply" className="inline-flex items-center gap-2 rounded-2xl border border-line bg-card px-5 py-3 font-semibold hover:border-sage">
              <UserCheck size={18} className="text-clay" />Кандидатствай за Админ
            </Link>
          </div>
          <ImpactCounters />
        </div>
        <div className="mx-auto w-full max-w-sm">
          <TiltedCard
            containerHeight={360} containerWidth="100%" imageHeight={360} imageWidth="100%" radius={28} rotateAmplitude={reduce ? 0 : 7}
            scaleOnHover={reduce ? 1 : 1.02} glare={0} shadow={0.15} showTooltip={false} flipOnClick={false} gyroscope={false} intro={!reduce}
          >
            <div className="grid h-full w-full place-items-center rounded-[28px] border border-line bg-card p-6">
              <img src="/mascot.png" alt="Майстор Ежко разглежда счупена чаша" className="max-h-full object-contain mix-blend-multiply" />
            </div>
          </TiltedCard>
        </div>
      </div>
    </section>
  )
}
