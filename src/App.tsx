import type { ReactNode } from 'react'
import { Camera, Gift, Home as HomeIcon, Recycle, User, Wrench, BatteryFull, Signal, Wifi } from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import Home from './screens/Home'
import Diagnosis from './screens/Diagnosis'
import Workshop from './screens/Workshop'
import Exchange from './screens/Exchange'
import Inventory from './screens/Inventory'
import Profile from './screens/Profile'
import Settings from './screens/Settings'

const noop = () => {}

type Tab = 'home' | 'workshop' | 'scan' | 'exchange' | 'profile'

const screens: { n: number; title: string; tab: Tab; Comp: () => ReactNode }[] = [
  { n: 1, title: 'Начало', tab: 'home', Comp: Home },
  { n: 2, title: 'AI Диагноза', tab: 'scan', Comp: Diagnosis },
  { n: 3, title: 'Работилница', tab: 'workshop', Comp: Workshop },
  { n: 4, title: 'Подарявам и Търся', tab: 'exchange', Comp: Exchange },
  { n: 5, title: 'Моят инвентар', tab: 'profile', Comp: Inventory },
  { n: 6, title: 'Профил и Еко-Паспорт', tab: 'profile', Comp: Profile },
  { n: 7, title: 'Настройки за комфорт', tab: 'profile', Comp: Settings },
]

const tabs: { id: Tab; label: string; icon: LucideIcon }[] = [
  { id: 'home', label: 'Начало', icon: HomeIcon },
  { id: 'workshop', label: 'Работилница', icon: Wrench },
  { id: 'scan', label: 'Сканирай', icon: Camera },
  { id: 'exchange', label: 'Подарявам', icon: Gift },
  { id: 'profile', label: 'Профил', icon: User },
]

function BottomNav({ active }: { active: Tab }) {
  return (
    <nav className="relative grid grid-cols-5 items-end border-t border-line bg-card px-1 pb-5 pt-2">
      {tabs.map(({ id, label, icon: I }) =>
        id === 'scan' ? (
          <button key={id} type="button" onClick={noop} className="flex flex-col items-center gap-0.5 text-[10px] font-semibold text-sage">
            <span className="-mt-8 grid h-14 w-14 place-items-center rounded-full border-4 border-canvas bg-sage text-white shadow-lg">
              <I size={24} />
            </span>
            {label}
          </button>
        ) : (
          <button key={id} type="button" onClick={noop} className={`flex flex-col items-center gap-0.5 py-1 text-[10px] font-medium ${id === active ? 'text-sage' : 'text-muted'}`}>
            <I size={21} />
            {label}
          </button>
        ),
      )}
    </nav>
  )
}

function Phone({ tab, children }: { tab: Tab; children: ReactNode }) {
  return (
    <div className="flex h-[820px] w-[386px] max-w-full flex-col overflow-hidden rounded-[36px] border-[7px] border-ink/80 bg-canvas shadow-[0_18px_40px_-20px_rgba(31,41,34,0.45)]">
      <div className="flex items-center justify-between px-6 pb-1 pt-3 text-xs font-semibold">
        <span>9:41</span>
        <span className="h-5 w-24 rounded-full bg-ink/85" />
        <span className="flex items-center gap-1"><Signal size={13} /><Wifi size={13} /><BatteryFull size={15} /></span>
      </div>
      <div className="flex items-center gap-2 px-4 py-2">
        <span className="grid h-7 w-7 place-items-center rounded-lg bg-sage text-white"><Recycle size={14} /></span>
        <span className="font-display text-sm font-extrabold">ReUse AI</span>
      </div>
      <div className="min-h-0 flex-1 overflow-y-auto px-4 pb-6 pt-1 [scrollbar-width:none]">{children}</div>
      <BottomNav active={tab} />
    </div>
  )
}

export default function App() {
  return (
    <div className="min-h-screen bg-[#ecefe6] px-4 py-10">
      <header className="mx-auto mb-10 max-w-3xl text-center">
        <h1 className="text-2xl font-extrabold sm:text-3xl">ReUse AI — Мобилен визуален макет</h1>
        <p className="mt-2 text-sm text-muted">7 екрана · бутоните са статични · интелигентен помощник за повторна употреба на вещи</p>
      </header>
      <div className="mx-auto grid max-w-[1800px] justify-center gap-x-8 gap-y-12 [grid-template-columns:repeat(auto-fit,minmax(min(386px,100%),386px))]">
        {screens.map(({ n, title, tab, Comp }) => (
          <figure key={n} className="flex flex-col items-center">
            <figcaption className="mb-3 flex items-center gap-2 text-sm font-semibold">
              <span className="grid h-6 w-6 place-items-center rounded-full bg-sage text-xs font-bold text-white">{n}</span>
              {title}
            </figcaption>
            <Phone tab={tab}><Comp /></Phone>
          </figure>
        ))}
      </div>
    </div>
  )
}
