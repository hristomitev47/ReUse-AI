import { useState } from 'react'
import type { ReactNode } from 'react'
import { Hammer } from 'lucide-react'
import type { LucideIcon } from 'lucide-react'

export function Mascot({ className = '' }: { className?: string }) {
  const [failed, setFailed] = useState(false)
  if (failed) return <div className={`grid place-items-center rounded-full bg-sage-soft text-sage ${className}`}><Hammer size={22} /></div>
  return <img src="./mascot.png" alt="Майстор Ежко" onError={() => setFailed(true)} className={`object-contain mix-blend-multiply ${className}`} />
}

export function Card({ children, className = '' }: { children: ReactNode; className?: string }) {
  return <div className={`rounded-2xl border border-line bg-card p-5 ${className}`}>{children}</div>
}

const tones = {
  sage: 'bg-sage-soft text-sage',
  clay: 'bg-clay-soft text-[#9a5733]',
  neutral: 'bg-surface text-muted',
  amber: 'bg-[#f3ecd2] text-[#7a6420]',
  rose: 'bg-[#f3dcd8] text-[#9a4338]',
}
export function Badge({ tone = 'sage', children }: { tone?: keyof typeof tones; children: ReactNode }) {
  return <span className={`inline-flex items-center gap-1 whitespace-nowrap rounded-full px-2.5 py-1 text-xs font-medium ${tones[tone]}`}>{children}</span>
}

export function Btn({ children, icon: Icon, variant = 'ghost', small = false, onClick, disabled = false }: { children: ReactNode; icon?: LucideIcon; variant?: 'primary' | 'clay' | 'ghost' | 'danger'; small?: boolean; onClick?: () => void; disabled?: boolean }) {
  const v = {
    primary: 'bg-sage text-white',
    clay: 'bg-clay text-white',
    ghost: 'border border-line bg-surface text-ink',
    danger: 'border border-[#e3bdb7] bg-[#f3dcd8] text-[#9a4338]',
  }[variant]
  return (
    <button type="button" onClick={onClick} disabled={disabled} className={`inline-flex items-center justify-center gap-1.5 rounded-xl font-semibold disabled:opacity-50 ${small ? 'px-3 py-1.5 text-xs' : 'px-4 py-2.5 text-sm'} ${v}`}>
      {Icon && <Icon size={small ? 14 : 16} />}
      {children}
    </button>
  )
}

export function Toggle({ on = false, onChange }: { on?: boolean; onChange?: (v: boolean) => void }) {
  return (
    <button type="button" onClick={() => onChange?.(!on)} aria-pressed={on} className={`relative h-6 w-11 shrink-0 rounded-full ${on ? 'bg-sage' : 'bg-line'}`}>
      <span className={`absolute top-0.5 h-5 w-5 rounded-full bg-card shadow-sm ${on ? 'left-[22px]' : 'left-0.5'}`} />
    </button>
  )
}

export function Module({ n, id, title, desc, icon: Icon, children }: { n: number; id: string; title: string; desc: string; icon: LucideIcon; children: ReactNode }) {
  return (
    <section id={id} className="scroll-mt-6">
      <div className="mb-4 flex items-start gap-3">
        <span className="grid h-10 w-10 shrink-0 place-items-center rounded-xl bg-sage text-white"><Icon size={20} /></span>
        <div>
          <p className="text-xs font-semibold uppercase tracking-wide text-sage">Модул {n}</p>
          <h2 className="text-xl font-extrabold">{title}</h2>
          <p className="text-sm text-muted">{desc}</p>
        </div>
      </div>
      {children}
    </section>
  )
}

export function Th({ children }: { children: ReactNode }) {
  return <th className="whitespace-nowrap px-4 py-3 text-left text-xs font-semibold uppercase tracking-wide text-muted">{children}</th>
}
export function Td({ children, className = '' }: { children: ReactNode; className?: string }) {
  return <td className={`px-4 py-3 text-sm ${className}`}>{children}</td>
}
