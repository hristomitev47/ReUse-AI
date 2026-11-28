// Чиста математика за scroll-базирани анимации (тества се в Node).

export function clamp01(value: number): number {
  if (!Number.isFinite(value)) return 0
  if (value <= 0) return 0
  if (value >= 1) return 1
  return value
}

/**
 * Изчислява прогреса (0..1) на секция при преминаването ѝ през прозореца.
 * 0 = горният ръб на секцията току-що влиза отдолу;
 * 1 = долният ръб на секцията достига горната част на екрана.
 */
export function computeSectionProgress(
  rectTop: number,
  rectHeight: number,
  viewportHeight: number,
): number {
  const totalTravel = viewportHeight + rectHeight
  if (!Number.isFinite(totalTravel) || totalTravel <= 0) return 0
  return clamp01((viewportHeight - rectTop) / totalTravel)
}

/**
 * Прогрес за Hero паралакс (0 в началото на страницата -> 1 когато Hero излиза отгоре).
 */
export function computeHeroExitProgress(rectTop: number, rectHeight: number): number {
  if (!Number.isFinite(rectHeight) || rectHeight <= 0) return 0
  return clamp01(-rectTop / rectHeight)
}

/**
 * Плавно осветяване на фрази по стил на Apple.com (от 0.24 до 1.0 според scroll прогреса).
 */
export function computePhraseOpacity(
  progress: number,
  index: number,
  total: number,
): number {
  if (total <= 0) return 1
  const clamped = clamp01(progress)
  const start = 0.12 + (index / total) * 0.42
  const end = start + 0.24
  const local = clamp01((clamped - start) / (end - start))
  return Math.round((0.24 + local * 0.76) * 1000) / 1000
}

/** Прогрес на скрола по цялата страница (0..1) за тънката лента в хедъра. */
export function computePageProgress(
  scrollY: number,
  documentHeight: number,
  viewportHeight: number,
): number {
  const maxScroll = documentHeight - viewportHeight
  if (!Number.isFinite(maxScroll) || maxScroll <= 0) return 0
  return clamp01(scrollY / maxScroll)
}
