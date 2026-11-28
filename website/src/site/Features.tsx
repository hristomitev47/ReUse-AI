import {
  Camera,
  Download,
  Lightbulb,
  Recycle,
  ShieldAlert,
  UserCheck,
  Users,
  Wrench,
} from 'lucide-react'
import type { CSSProperties } from 'react'
import { Link } from 'react-router-dom'
import { useAdminApply } from '../components/AdminApplyModal'
import { useReveal } from '../hooks/useReveal'

const FEATURES = [
  [Camera, 'Снимай вещ', 'AI разпознава материала и оценява ремонтируемостта по скала от 0 до 10.'],
  [Wrench, 'Лесни стъпки', 'Инструкции за ремонт, съобразени с инструментите, които имаш у дома.'],
  [Lightbulb, '3 идеи за преправяне', 'Когато поправката не си струва, вещта получава нова практична роля.'],
  [ShieldAlert, 'Безопасност', 'Ясни предупреждения за електричество, оловен лак и остри ръбове.'],
  [Users, 'Еко Хъб', 'Споделяй идеи с общността; всяка публикация минава през модератор.'],
  [Recycle, 'Къде да предадеш', 'Кратък текстов съвет според материала и града, в който се намираш.'],
] as const

const STEPS = [
  ['01', 'Снимай', 'Направи снимка или избери от галерията. GPS и EXIF данните се премахват още на телефона.'],
  ['02', 'Разбери', 'Получаваш ясна диагноза: материали, ремонтируемост, рискове и конкретни стъпки.'],
  ['03', 'Действай', 'Поправи, преправи, сподели в Еко Хъба или предай на правилното място за рециклиране.'],
] as const

export default function Features() {
  const { openApplyModal } = useAdminApply()
  const featuresReveal = useReveal<HTMLDivElement>()
  const stepsReveal = useReveal<HTMLDivElement>()

  return (
    <section id="features" className="mx-auto max-w-6xl px-4 py-20 sm:px-6 lg:py-24">
      <div
        ref={featuresReveal.ref}
        data-visible={featuresReveal.visible}
        className="reveal-block"
      >
        <div className="max-w-2xl">
          <p className="text-sm font-medium text-sage">Възможности</p>
          <h2 className="mt-2 text-2xl font-bold tracking-tight text-ink sm:text-3xl">
            Какво прави ReUse AI
          </h2>
          <p className="mt-3 text-base text-muted">
            Практична помощ от снимката до завършения ремонт или отговорното предаване.
          </p>
        </div>

        <div className="mt-10 grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
          {FEATURES.map(([Icon, title, text], index) => (
            <article
              key={title}
              style={{ '--stagger': index } as CSSProperties}
              className="apple-stagger-item rounded-xl border border-line bg-card p-6 hover:border-line-strong"
            >
              <Icon size={20} className="text-sage" aria-hidden="true" />
              <h3 className="mt-4 text-base font-semibold text-ink">{title}</h3>
              <p className="mt-2 text-sm leading-relaxed text-muted">{text}</p>
            </article>
          ))}
        </div>
      </div>

      <div
        ref={stepsReveal.ref}
        data-visible={stepsReveal.visible}
        className="mt-20 border-t border-line pt-16 reveal-block"
      >
        <h3 className="text-xl font-bold text-ink sm:text-2xl">Как работи в три стъпки</h3>
        <div className="relative mt-8">
          <div
            aria-hidden="true"
            className="step-connector-line mb-6 hidden h-px w-full bg-sage/40 md:block"
          />
          <ol className="grid gap-8 md:grid-cols-3">
            {STEPS.map(([number, title, text], index) => (
              <li
                key={number}
                style={{ '--stagger': index } as CSSProperties}
                className="apple-stagger-item space-y-2"
              >
                <span className="font-mono text-sm font-semibold text-sage tabular-nums">
                  {number}.
                </span>
                <h4 className="text-lg font-semibold text-ink">{title}</h4>
                <p className="text-sm leading-relaxed text-muted">{text}</p>
              </li>
            ))}
          </ol>
        </div>

        <div
          style={{ '--stagger': 2 } as CSSProperties}
          className="apple-stagger-item mt-16 flex flex-col items-start justify-between gap-6 rounded-2xl border border-line bg-card p-6 sm:flex-row sm:items-center sm:p-8"
        >
          <div className="max-w-xl">
            <h3 className="text-lg font-semibold text-ink">Готов ли си да опиташ ReUse AI?</h3>
            <p className="mt-1 text-sm text-muted">
              Изтегли безплатното приложение за Android или се включи като модератор на Еко Хъба.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-3 shrink-0">
            <Link
              to="/download"
              className="inline-flex items-center gap-2 rounded-lg bg-sage px-5 py-2.5 text-sm font-medium text-on-accent transition-all duration-150 hover:-translate-y-0.5 hover:bg-sage-dark active:scale-[0.98] whitespace-nowrap shrink-0"
            >
              <Download size={16} aria-hidden="true" />
              Към изтеглянето
            </Link>
            <button
              type="button"
              onClick={openApplyModal}
              className="inline-flex items-center gap-2 rounded-lg border border-line bg-canvas px-4 py-2.5 text-sm font-medium text-ink transition-all duration-150 hover:border-line-strong hover:bg-surface active:scale-[0.98] whitespace-nowrap shrink-0"
            >
              <UserCheck size={16} className="text-sage" aria-hidden="true" />
              Стани Админ
            </button>
          </div>
        </div>
      </div>
    </section>
  )
}
