import { Download, UserCheck } from 'lucide-react'
import { Link } from 'react-router-dom'
import { useAdminApply } from '../components/AdminApplyModal'
import ThemeMascot from '../components/ThemeMascot'
import { useHeroParallax } from '../hooks/useScrollProgress'

export default function Hero() {
  const { openApplyModal } = useAdminApply()
  const parallaxRef = useHeroParallax<HTMLElement>()

  return (
    <section
      ref={parallaxRef}
      className="mx-auto max-w-6xl overflow-x-clip px-4 pb-20 pt-16 sm:px-6 lg:pb-28 lg:pt-24"
    >
      <div className="grid items-center gap-12 lg:grid-cols-[1.25fr_0.95fr] lg:gap-16">
        <div className="hero-parallax-copy space-y-6">
          <p className="animate-fade-up text-sm font-medium text-muted">
            100% безплатно <span aria-hidden="true">·</span> Без скрити такси{' '}
            <span aria-hidden="true">·</span> Приложение за Android
          </p>

          <h1 className="animate-fade-up-delay-1 max-w-2xl text-4xl font-bold tracking-tight text-ink sm:text-5xl lg:text-[3.35rem]">
            Не изхвърляй. Снимай, поправи, сподели.
          </h1>

          <p className="animate-fade-up-delay-2 max-w-xl text-base leading-relaxed text-muted sm:text-lg">
            Снимаш вещ, а Майстор Ежко разпознава материала, оценява дали може да се поправи и
            предлага ясни стъпки за ремонт, идеи за преправяне или правилно предаване.
          </p>

          <div className="animate-fade-up-delay-2 flex flex-wrap items-center gap-3 pt-2">
            <Link
              to="/download"
              className="inline-flex items-center gap-2 rounded-lg bg-sage px-5 py-3 text-sm font-medium text-on-accent transition-all duration-150 hover:-translate-y-0.5 hover:bg-sage-dark active:scale-[0.98] whitespace-nowrap shrink-0"
            >
              <Download size={17} aria-hidden="true" />
              Изтегли Android (.apk)
            </Link>
            <button
              type="button"
              onClick={openApplyModal}
              className="inline-flex items-center gap-2 rounded-lg border border-line bg-card px-5 py-3 text-sm font-medium text-ink transition-all duration-150 hover:-translate-y-0.5 hover:border-line-strong hover:bg-surface active:scale-[0.98] whitespace-nowrap shrink-0"
            >
              <UserCheck size={17} className="text-sage" aria-hidden="true" />
              Кандидатствай за Админ
            </button>
          </div>
        </div>

        <div className="hero-parallax-media mx-auto w-full max-w-sm lg:ml-auto lg:mr-0 animate-fade-up-delay-1">
          <ThemeMascot className="aspect-square w-full" />
        </div>
      </div>
    </section>
  )
}
