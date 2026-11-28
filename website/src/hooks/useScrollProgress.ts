import { useEffect, useRef } from 'react'
import { computeHeroExitProgress, computePageProgress, computeSectionProgress } from '../lib/scrollMath'

function prefersReducedMotion(): boolean {
  return (
    typeof window !== 'undefined' &&
    typeof window.matchMedia === 'function' &&
    window.matchMedia('(prefers-reduced-motion: reduce)').matches
  )
}

/**
 * Задава CSS променлива `--p` (0..1) върху ref елемента при скрол, без React ре-рендери.
 */
export function useHeroParallax<T extends HTMLElement>() {
  const ref = useRef<T | null>(null)

  useEffect(() => {
    const node = ref.current
    if (!node) return
    if (prefersReducedMotion()) {
      node.style.setProperty('--p', '0')
      return
    }

    let rafId = 0
    const update = () => {
      rafId = 0
      const rect = node.getBoundingClientRect()
      const progress = computeHeroExitProgress(rect.top, rect.height)
      node.style.setProperty('--p', progress.toFixed(4))
    }

    const onScroll = () => {
      if (!rafId) rafId = window.requestAnimationFrame(update)
    }

    update()
    window.addEventListener('scroll', onScroll, { passive: true })
    window.addEventListener('resize', onScroll, { passive: true })
    return () => {
      if (rafId) window.cancelAnimationFrame(rafId)
      window.removeEventListener('scroll', onScroll)
      window.removeEventListener('resize', onScroll)
    }
  }, [])

  return ref
}

/**
 * Задава `--section-p` (0..1) и извиква callback за плавно осветяване на текст при скрол.
 */
export function useSectionScroll<T extends HTMLElement>(onProgress: (progress: number) => void) {
  const ref = useRef<T | null>(null)
  const callbackRef = useRef(onProgress)
  callbackRef.current = onProgress

  useEffect(() => {
    const node = ref.current
    if (!node) return
    if (prefersReducedMotion()) {
      node.style.setProperty('--section-p', '1')
      callbackRef.current(1)
      return
    }

    let rafId = 0
    const update = () => {
      rafId = 0
      const rect = node.getBoundingClientRect()
      const progress = computeSectionProgress(rect.top, rect.height, window.innerHeight)
      node.style.setProperty('--section-p', progress.toFixed(4))
      callbackRef.current(progress)
    }

    const onScroll = () => {
      if (!rafId) rafId = window.requestAnimationFrame(update)
    }

    update()
    window.addEventListener('scroll', onScroll, { passive: true })
    window.addEventListener('resize', onScroll, { passive: true })
    return () => {
      if (rafId) window.cancelAnimationFrame(rafId)
      window.removeEventListener('scroll', onScroll)
      window.removeEventListener('resize', onScroll)
    }
  }, [])

  return ref
}

/**
 * Задава `--page-scroll` (0..1) върху ref елемента за тънката лента за прогрес в хедъра.
 */
export function useReadingProgress<T extends HTMLElement>() {
  const ref = useRef<T | null>(null)

  useEffect(() => {
    const node = ref.current
    if (!node) return

    let rafId = 0
    const update = () => {
      rafId = 0
      const progress = computePageProgress(
        window.scrollY,
        document.documentElement.scrollHeight,
        window.innerHeight,
      )
      node.style.setProperty('--page-scroll', progress.toFixed(4))
    }

    const onScroll = () => {
      if (!rafId) rafId = window.requestAnimationFrame(update)
    }

    update()
    window.addEventListener('scroll', onScroll, { passive: true })
    window.addEventListener('resize', onScroll, { passive: true })
    return () => {
      if (rafId) window.cancelAnimationFrame(rafId)
      window.removeEventListener('scroll', onScroll)
      window.removeEventListener('resize', onScroll)
    }
  }, [])

  return ref
}
