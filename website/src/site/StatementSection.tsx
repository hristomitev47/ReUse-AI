import { useCallback, useRef } from 'react'
import { useSectionScroll } from '../hooks/useScrollProgress'
import { computePhraseOpacity } from '../lib/scrollMath'

const PHRASES = [
  'Повечето вещи, които изхвърляме, все още имат живот.',
  'Една снимка е достатъчна, за да видиш как да ги поправиш или преправиш.',
  'Малкият избор у дома променя голямата картина.',
] as const

export default function StatementSection() {
  const lineRefs = useRef<(HTMLParagraphElement | null)[]>([])

  const handleProgress = useCallback((progress: number) => {
    lineRefs.current.forEach((el, index) => {
      if (!el) return
      const opacity = computePhraseOpacity(progress, index, PHRASES.length)
      const shift = (1 - (opacity - 0.24) / 0.76) * 8
      el.style.opacity = String(opacity)
      el.style.transform = `translate3d(0, ${shift.toFixed(2)}px, 0)`
    })
  }, [])

  const sectionRef = useSectionScroll<HTMLElement>(handleProgress)

  return (
    <section
      ref={sectionRef}
      aria-label="Мисия на ReUse AI"
      className="border-t border-line bg-canvas py-20 sm:py-24 lg:py-28 transition-colors duration-200"
    >
      <div className="mx-auto max-w-4xl space-y-6 px-4 sm:px-6">
        {PHRASES.map((phrase, index) => (
          <p
            key={phrase}
            ref={(el) => {
              lineRefs.current[index] = el
            }}
            className="apple-statement-line font-display text-2xl font-bold tracking-tight text-ink sm:text-3xl lg:text-4xl"
          >
            {phrase}
          </p>
        ))}
      </div>
    </section>
  )
}
