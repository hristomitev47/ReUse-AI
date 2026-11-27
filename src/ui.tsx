import { useState } from 'react'
import type { ReactNode } from 'react'
import { Hammer } from 'lucide-react'
import type { LucideIcon } from 'lucide-react'

const noop = () => {}

export function Card({ children, className = '' }: { children: ReactNode; className?: string }) {
  return <div className={`rounded-2xl border border-line bg-card p-5 ${className}`}>{children}</div>
}

type Tone = 'sage' | 'clay' | 'neutral' | 'amber' | 'rose'
const tones: Record<Tone, string> = {
  sage: 'bg-sage-soft text-sage',
  clay: 'bg-clay-soft text-[#9a5733]',
  neutral: 'bg-surface text-muted',
  amber: 'bg-[#f3ecd2] text-[#7a6420]',
  rose: 'bg-[#f3dcd8] text-[#9a4338]',
}

export function Badge({ tone = 'sage', icon: Icon, children }: { tone?: Tone; icon?: LucideIcon; children: ReactNode }) {
  return (
    <span className={`inline-flex items-center gap-1 rounded-full px-2.5 py-1 text-xs font-medium ${tones[tone]}`}>
      {Icon && <Icon size={12} />}
      {children}
    </span>
  )
}

export function Btn({
  children,
  icon: Icon,
  variant = 'primary',
  className = '',
}: {
  children: ReactNode
  icon?: LucideIcon
  variant?: 'primary' | 'clay' | 'ghost'
  className?: string
}) {
  const v = {
    primary: 'bg-sage text-white',
    clay: 'bg-clay text-white',
    ghost: 'bg-surface text-ink border border-line',
  }[variant]
  return (
    <button type="button" onClick={noop} className={`inline-flex items-center justify-center gap-2 rounded-xl px-4 py-2.5 text-sm font-semibold ${v} ${className}`}>
      {Icon && <Icon size={16} />}
      {children}
    </button>
  )
}

export function Pill({ children, active = false, icon: Icon }: { children: ReactNode; active?: boolean; icon?: LucideIcon }) {
  return (
    <button
      type="button"
      onClick={noop}
      className={`inline-flex items-center gap-1.5 whitespace-nowrap rounded-full border px-3.5 py-1.5 text-sm font-medium ${
        active ? 'border-sage bg-sage text-white' : 'border-line bg-card text-muted'
      }`}
    >
      {Icon && <Icon size={14} />}
      {children}
    </button>
  )
}

export function Toggle({ on = false }: { on?: boolean }) {
  return (
    <button type="button" onClick={noop} aria-pressed={on} className={`relative h-6 w-11 shrink-0 rounded-full ${on ? 'bg-sage' : 'bg-line'}`}>
      <span className={`absolute top-0.5 h-5 w-5 rounded-full bg-card shadow-sm ${on ? 'left-[22px]' : 'left-0.5'}`} />
    </button>
  )
}

export function Check({ checked = false }: { checked?: boolean }) {
  return (
    <span className={`grid h-5 w-5 shrink-0 place-items-center rounded-md border ${checked ? 'border-sage bg-sage text-white' : 'border-line bg-card'}`}>
      {checked && (
        <svg width="12" height="12" viewBox="0 0 12 12" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
          <path d="M2.5 6.5l2.5 2.5 4.5-5" />
        </svg>
      )}
    </span>
  )
}

export function Field({ label, value, icon: Icon }: { label?: string; value: string; icon?: LucideIcon }) {
  return (
    <label className="block">
      {label && <span className="mb-1 block text-xs font-medium text-muted">{label}</span>}
      <span className="flex items-center gap-2 rounded-xl border border-line bg-canvas px-3 py-2.5">
        {Icon && <Icon size={16} className="text-muted" />}
        <input readOnly tabIndex={-1} value={value} className="w-full bg-transparent text-sm text-ink outline-none" />
      </span>
    </label>
  )
}

export function SectionTitle({ icon: Icon, children, aside }: { icon?: LucideIcon; children: ReactNode; aside?: ReactNode }) {
  return (
    <div className="mb-3 flex items-center justify-between gap-3">
      <h3 className="flex items-center gap-2 text-base font-bold text-ink">
        {Icon && <Icon size={18} className="text-sage" />}
        {children}
      </h3>
      {aside}
    </div>
  )
}

export function ScreenHeader({ title, subtitle, action }: { title: string; subtitle?: string; action?: ReactNode }) {
  return (
    <header className="mb-6 flex flex-wrap items-start justify-between gap-3">
      <div>
        <h2 className="text-2xl font-extrabold tracking-tight text-ink">{title}</h2>
        {subtitle && <p className="mt-1 text-sm text-muted">{subtitle}</p>}
      </div>
      {action}
    </header>
  )
}

/** Image placeholder: soft tinted block with an icon */
export function Thumb({ icon: Icon, tone = 'sage', className = '' }: { icon: LucideIcon; tone?: 'sage' | 'clay' | 'neutral'; className?: string }) {
  const t = { sage: 'bg-sage-soft text-sage', clay: 'bg-clay-soft text-clay', neutral: 'bg-surface text-muted' }[tone]
  return (
    <div className={`grid shrink-0 place-items-center rounded-xl ${t} ${className}`}>
      <Icon size={26} strokeWidth={1.6} />
    </div>
  )
}

export function Mascot({ className = '' }: { className?: string }) {
  const [failed, setFailed] = useState(false)
  if (failed) {
    return (
      <div className={`grid place-items-center rounded-full bg-sage-soft text-sage ${className}`} aria-label="Майстор Ежко">
        <Hammer size={28} />
      </div>
    )
  }
  return <img src="/mascot.png" alt="Майстор Ежко" onError={() => setFailed(true)} className={`object-contain mix-blend-multiply ${className}`} />
}
