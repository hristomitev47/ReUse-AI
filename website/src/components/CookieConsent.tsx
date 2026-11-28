import { Cookie, X } from 'lucide-react'
import { createContext, useCallback, useContext, useEffect, useState } from 'react'
import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'
import {
  acceptAllPreferences,
  createCookiePreferences,
  essentialOnlyPreferences,
  loadSavedConsent,
  persistConsent,
} from '../lib/cookies'
import type { CookiePreferences } from '../lib/cookies'

interface CookieContextValue {
  consent: CookiePreferences | null
  openSettings: () => void
  acceptAll: () => void
  acceptEssential: () => void
  saveCustom: (options: { functional: boolean; analytics: boolean }) => void
}

const CookieConsentContext = createContext<CookieContextValue | null>(null)

export function useCookieConsent(): CookieContextValue {
  const ctx = useContext(CookieConsentContext)
  if (!ctx) {
    throw new Error('useCookieConsent must be used within CookieConsentProvider')
  }
  return ctx
}

export function CookieConsentProvider({ children }: { children: ReactNode }) {
  const [consent, setConsent] = useState<CookiePreferences | null>(() => loadSavedConsent())
  const [settingsOpen, setSettingsOpen] = useState(false)
  const [draftFunctional, setDraftFunctional] = useState<boolean>(() => consent?.functional ?? false)
  const [draftAnalytics, setDraftAnalytics] = useState<boolean>(() => consent?.analytics ?? false)

  const commit = useCallback((next: CookiePreferences) => {
    persistConsent(next)
    setConsent(next)
    setDraftFunctional(next.functional)
    setDraftAnalytics(next.analytics)
    setSettingsOpen(false)
  }, [])

  const acceptAll = useCallback(() => commit(acceptAllPreferences()), [commit])
  const acceptEssential = useCallback(() => commit(essentialOnlyPreferences()), [commit])
  const saveCustom = useCallback(
    (options: { functional: boolean; analytics: boolean }) =>
      commit(createCookiePreferences(options)),
    [commit],
  )

  const openSettings = useCallback(() => {
    setDraftFunctional(consent?.functional ?? false)
    setDraftAnalytics(consent?.analytics ?? false)
    setSettingsOpen(true)
  }, [consent])

  useEffect(() => {
    if (!settingsOpen) return
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') setSettingsOpen(false)
    }
    window.addEventListener('keydown', onKeyDown)
    return () => window.removeEventListener('keydown', onKeyDown)
  }, [settingsOpen])

  const showBanner = consent === null && !settingsOpen

  return (
    <CookieConsentContext.Provider
      value={{ consent, openSettings, acceptAll, acceptEssential, saveCustom }}
    >
      {children}

      {showBanner && (
        <aside
          aria-label="Известие за бисквитки"
          className="fixed inset-x-0 bottom-0 z-40 border-t border-line bg-card animate-slide-up"
        >
          <div className="mx-auto flex max-w-6xl flex-col gap-3 px-4 py-3 sm:px-6 lg:flex-row lg:items-center lg:justify-between lg:gap-6">
            <div className="flex items-center gap-2.5 text-xs text-muted sm:text-sm">
              <Cookie size={16} className="shrink-0 text-sage" aria-hidden="true" />
              <p className="leading-snug">
                Използваме необходими бисквитки за сайта и, с твое съгласие, функционални.{' '}
                <Link
                  to="/cookies"
                  className="font-medium text-ink underline decoration-line-strong underline-offset-4 hover:text-sage"
                >
                  Политика за бисквитки
                </Link>
              </p>
            </div>
            <div className="flex flex-wrap items-center gap-2 shrink-0">
              <button
                type="button"
                onClick={openSettings}
                className="rounded-lg border border-line bg-card px-3 py-1.5 text-xs font-medium text-ink transition-colors duration-150 hover:border-line-strong hover:bg-surface whitespace-nowrap shrink-0 sm:text-sm"
              >
                Настройки
              </button>
              <button
                type="button"
                onClick={acceptEssential}
                className="rounded-lg border border-line bg-surface px-3 py-1.5 text-xs font-medium text-ink transition-colors duration-150 hover:border-line-strong whitespace-nowrap shrink-0 sm:text-sm"
              >
                Само необходими
              </button>
              <button
                type="button"
                onClick={acceptAll}
                className="rounded-lg bg-sage px-3.5 py-1.5 text-xs font-medium text-on-accent transition-all duration-150 hover:bg-sage-dark active:scale-[0.98] whitespace-nowrap shrink-0 sm:text-sm"
              >
                Приеми всички
              </button>
            </div>
          </div>
        </aside>
      )}

      {settingsOpen && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4 backdrop-blur-[2px] animate-backdrop-in"
          onClick={(event) => {
            if (event.target === event.currentTarget) setSettingsOpen(false)
          }}
        >
          <div
            role="dialog"
            aria-modal="true"
            aria-labelledby="cookie-settings-title"
            className="w-full max-w-lg rounded-2xl border border-line bg-card p-6 shadow-lg animate-modal-in"
          >
            <div className="flex items-start justify-between gap-4 border-b border-line pb-4">
              <div>
                <h2 id="cookie-settings-title" className="text-lg font-semibold text-ink">
                  Настройки за бисквитки
                </h2>
                <p className="mt-1 text-sm text-muted">
                  Избери кои категории бисквитки разрешаваш. Можеш да промениш избора си по всяко
                  време.
                </p>
              </div>
              <button
                type="button"
                onClick={() => setSettingsOpen(false)}
                aria-label="Затвори настройките за бисквитки"
                className="rounded-lg p-1.5 text-muted transition-colors duration-150 hover:bg-surface hover:text-ink"
              >
                <X size={18} />
              </button>
            </div>

            <div className="divide-y divide-line py-2">
              <div className="flex items-start justify-between gap-4 py-4">
                <div>
                  <p className="text-sm font-semibold text-ink">Строго необходими бисквитки</p>
                  <p className="mt-0.5 text-xs text-muted">
                    Запазват избора ти за бисквитки и осигуряват основната работа на сайта.
                  </p>
                </div>
                <span className="shrink-0 pt-0.5 text-xs font-medium text-sage">
                  Винаги активни
                </span>
              </div>

              <label className="flex cursor-pointer items-start justify-between gap-4 py-4">
                <div>
                  <span className="block text-sm font-semibold text-ink">
                    Функционални бисквитки
                  </span>
                  <span className="mt-0.5 block text-xs text-muted">
                    Запомнят предпочитаната тема (светла или тъмна) и настройките ти за преглед.
                  </span>
                </div>
                <span className="flex shrink-0 items-center gap-2 pt-0.5">
                  <span className="text-xs text-muted">
                    {draftFunctional ? 'Включени' : 'Изключени'}
                  </span>
                  <input
                    type="checkbox"
                    checked={draftFunctional}
                    onChange={(event) => setDraftFunctional(event.target.checked)}
                    aria-label="Функционални бисквитки"
                    className="h-4 w-4 accent-sage"
                  />
                </span>
              </label>

              <label className="flex cursor-pointer items-start justify-between gap-4 py-4">
                <div>
                  <span className="block text-sm font-semibold text-ink">Анонимна статистика</span>
                  <span className="mt-0.5 block text-xs text-muted">
                    Обобщени данни за посещенията и изтеглянията без лично проследяване и без
                    реклами.
                  </span>
                </div>
                <span className="flex shrink-0 items-center gap-2 pt-0.5">
                  <span className="text-xs text-muted">
                    {draftAnalytics ? 'Включени' : 'Изключени'}
                  </span>
                  <input
                    type="checkbox"
                    checked={draftAnalytics}
                    onChange={(event) => setDraftAnalytics(event.target.checked)}
                    aria-label="Анонимна статистика"
                    className="h-4 w-4 accent-sage"
                  />
                </span>
              </label>
            </div>

            <div className="mt-4 flex flex-wrap items-center justify-end gap-2 border-t border-line pt-4">
              <button
                type="button"
                onClick={acceptEssential}
                className="rounded-lg border border-line bg-card px-4 py-2 text-sm font-medium text-ink transition-colors duration-150 hover:bg-surface whitespace-nowrap shrink-0"
              >
                Само необходими
              </button>
              <button
                type="button"
                onClick={() =>
                  saveCustom({ functional: draftFunctional, analytics: draftAnalytics })
                }
                className="rounded-lg border border-line bg-surface px-4 py-2 text-sm font-medium text-ink transition-colors duration-150 hover:border-line-strong whitespace-nowrap shrink-0"
              >
                Запази избора
              </button>
              <button
                type="button"
                onClick={acceptAll}
                className="rounded-lg bg-sage px-4 py-2 text-sm font-medium text-on-accent transition-all duration-150 hover:bg-sage-dark active:scale-[0.98] whitespace-nowrap shrink-0"
              >
                Приеми всички
              </button>
            </div>
          </div>
        </div>
      )}
    </CookieConsentContext.Provider>
  )
}
