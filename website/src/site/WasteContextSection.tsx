import { ArrowUpRight } from 'lucide-react'
import type { CSSProperties } from 'react'
import { WASTE_COMPARISONS, WASTE_METRICS, WASTE_SOURCES } from '../content/wasteStats'
import { useReveal } from '../hooks/useReveal'
import { formatBgNumber } from '../lib/logic'

export default function WasteContextSection() {
  const { ref, visible } = useReveal<HTMLDivElement>()

  return (
    <section
      id="data"
      className="border-y border-line bg-card py-20 transition-colors duration-200 lg:py-24"
    >
      <div
        ref={ref}
        data-visible={visible}
        className="mx-auto max-w-6xl px-4 sm:px-6 reveal-block"
      >
        <div className="max-w-2xl">
          <p className="text-sm font-medium text-sage">Защо това има значение</p>
          <h2 className="mt-2 text-2xl font-bold tracking-tight text-ink sm:text-3xl">
            Отпадъците в България в цифри
          </h2>
          <p className="mt-3 text-base text-muted">
            България остава сред страните в ЕС с най-голям дял депонирани отпадъци. Всяка поправена
            или преправена вещ у дома намалява директно потока към сметищата.
          </p>
        </div>

        <div className="mt-10 grid gap-6 sm:grid-cols-2 lg:grid-cols-4">
          {WASTE_METRICS.map((metric, index) => (
            <article
              key={metric.id}
              style={{ '--stagger': index } as CSSProperties}
              className="apple-stagger-item flex flex-col justify-between rounded-xl border border-line bg-canvas p-5 hover:border-line-strong"
            >
              <div>
                <p className="font-display text-2xl font-bold tracking-tight text-ink tabular-nums sm:text-3xl">
                  {metric.value}
                </p>
                <h3 className="mt-2 text-sm font-semibold text-ink">{metric.label}</h3>
                <p className="mt-1.5 text-xs leading-relaxed text-muted">{metric.detail}</p>
              </div>
              <a
                href={metric.sourceUrl}
                target="_blank"
                rel="noopener noreferrer"
                className="mt-4 inline-flex items-center gap-1 text-xs font-medium text-sage hover:text-sage-dark"
              >
                {metric.sourceLabel}
                <ArrowUpRight size={13} aria-hidden="true" />
              </a>
            </article>
          ))}
        </div>

        <div className="mt-10 grid gap-6 lg:grid-cols-2">
          {WASTE_COMPARISONS.map((item, index) => {
            const bgWidth = Math.min(100, Math.round((item.bulgaria / item.maxValue) * 100))
            const euWidth = Math.min(100, Math.round((item.euAverage / item.maxValue) * 100))
            return (
              <div
                key={item.id}
                style={{ '--stagger': index + 2 } as CSSProperties}
                className="apple-stagger-item rounded-xl border border-line bg-canvas p-6"
              >
                <h3 className="text-base font-semibold text-ink">{item.title}</h3>
                <p className="mt-1 text-xs text-muted">{item.note}</p>

                <div className="mt-5 space-y-4">
                  <div>
                    <div className="flex items-baseline justify-between text-sm">
                      <span className="font-medium text-ink">България</span>
                      <span className="font-display font-semibold text-clay tabular-nums">
                        {formatBgNumber(item.bulgaria)}
                        {item.unit}
                      </span>
                    </div>
                    <div className="mt-1.5 h-2 w-full overflow-hidden rounded-sm bg-surface">
                      <div
                        className="bar-fill h-2 rounded-sm bg-clay"
                        style={{ width: `${bgWidth}%`, '--bar-delay': 1 } as CSSProperties}
                      />
                    </div>
                  </div>

                  <div>
                    <div className="flex items-baseline justify-between text-sm">
                      <span className="text-muted">Средно за ЕС</span>
                      <span className="font-display font-medium text-muted tabular-nums">
                        {formatBgNumber(item.euAverage)}
                        {item.unit}
                      </span>
                    </div>
                    <div className="mt-1.5 h-2 w-full overflow-hidden rounded-sm bg-surface">
                      <div
                        className="bar-fill h-2 rounded-sm bg-sage"
                        style={{ width: `${euWidth}%`, '--bar-delay': 2 } as CSSProperties}
                      />
                    </div>
                  </div>
                </div>
              </div>
            )
          })}
        </div>

        <p className="mt-8 text-xs text-muted">
          Източници:{' '}
          <a
            href={WASTE_SOURCES.nsi.url}
            target="_blank"
            rel="noopener noreferrer"
            className="font-medium text-ink underline decoration-line-strong underline-offset-4 hover:text-sage"
          >
            {WASTE_SOURCES.nsi.name}
          </a>{' '}
          ({WASTE_SOURCES.nsi.updated}) <span aria-hidden="true">·</span>{' '}
          <a
            href={WASTE_SOURCES.bglobal.url}
            target="_blank"
            rel="noopener noreferrer"
            className="font-medium text-ink underline decoration-line-strong underline-offset-4 hover:text-sage"
          >
            {WASTE_SOURCES.bglobal.name}
          </a>{' '}
          ({WASTE_SOURCES.bglobal.updated})
        </p>
      </div>
    </section>
  )
}
