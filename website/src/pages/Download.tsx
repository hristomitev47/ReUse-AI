import { AlertTriangle, ArrowLeft, Download as DownloadIcon, RefreshCw, Smartphone } from 'lucide-react'
import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  CONTACT_EMAIL,
  formatBytes,
  isApkResponse,
  isLocalOnlyApi,
  parseApkInfo,
} from '../lib/logic'
import type { ApkInfo } from '../lib/logic'

const APK = '/downloads/ReUseAI.apk'

const STEPS = [
  ['01', 'Изтегли файла', 'Отвори страницата от телефона и натисни бутона. Файлът се казва ReUseAI.apk.'],
  [
    '02',
    'Разреши инсталирането',
    'Android ще попита за разрешение. Избери „Настройки“ и включи „Разреши от този източник“ за браузъра си.',
  ],
  [
    '03',
    'Отвори и се регистрирай',
    `Инсталирай, отвори ReUse AI и въведи кода за потвърждение, който ще получиш от ${CONTACT_EMAIL}.`,
  ],
] as const

export default function DownloadPage() {
  const [state, setState] = useState<'checking' | 'ready' | 'missing'>('checking')
  const [info, setInfo] = useState<ApkInfo | null>(null)

  useEffect(() => {
    document.title = 'Изтегли за Android — ReUse AI'
    return () => {
      document.title = 'ReUse AI — дай втори живот на вещите си'
    }
  }, [])

  const check = useCallback(async () => {
    setState('checking')
    try {
      const head = await fetch(APK, { method: 'HEAD', cache: 'no-store' })
      if (!isApkResponse(head.status, head.headers.get('Content-Type'))) {
        setState('missing')
        return
      }
      setState('ready')
      const meta = await fetch('/downloads/apk-info.json', { cache: 'no-store' })
      setInfo(meta.ok ? parseApkInfo(await meta.json().catch(() => null)) : null)
    } catch {
      setState('missing')
    }
  }, [])

  useEffect(() => {
    void check()
  }, [check])

  return (
    <section className="mx-auto max-w-4xl px-4 py-14 sm:px-6 lg:py-20">
      <Link
        to="/"
        className="inline-flex items-center gap-1.5 text-sm font-medium text-muted transition-colors duration-150 hover:text-ink"
      >
        <ArrowLeft size={15} aria-hidden="true" />
        Обратно към началото
      </Link>

      <div className="mt-6 rounded-2xl border border-line bg-card p-6 sm:p-10 animate-fade-up">
        <div className="flex items-center gap-2 text-sage">
          <Smartphone size={18} aria-hidden="true" />
          <span className="text-sm font-medium">Android 8.0 или по-нов</span>
        </div>

        <h1 className="mt-2 text-3xl font-bold tracking-tight text-ink sm:text-4xl">
          Изтегли ReUse AI за Android
        </h1>
        <p className="mt-3 max-w-2xl text-base text-muted">
          100% безплатно, без магазин за приложения и без акаунт в трета услуга. Изтегли файла
          директно и следвай трите стъпки по-долу.
        </p>

        <div className="mt-8" aria-live="polite">
          {state === 'checking' && (
            <p className="text-sm text-muted">Проверявам наличността на файла…</p>
          )}

          {state === 'ready' && (
            <div className="space-y-5">
              <div>
                <a
                  href={APK}
                  download="ReUseAI.apk"
                  className="inline-flex items-center gap-2 rounded-lg bg-sage px-6 py-3 text-sm font-medium text-on-accent transition-all duration-150 hover:-translate-y-0.5 hover:bg-sage-dark active:scale-[0.98] whitespace-nowrap shrink-0"
                >
                  <DownloadIcon size={17} aria-hidden="true" />
                  Изтегли Android (.apk)
                </a>
                {info && (
                  <p className="mt-3 break-all font-mono text-xs text-muted tabular-nums">
                    {formatBytes(info.sizeBytes)} · билд от{' '}
                    {new Date(info.builtAt).toLocaleDateString('bg-BG')} · SHA-256: {info.sha256}
                  </p>
                )}
              </div>

              <div className="flex items-start gap-3 rounded-xl border border-line bg-clay-soft p-4 text-sm text-ink">
                <AlertTriangle size={18} className="mt-0.5 shrink-0 text-clay" aria-hidden="true" />
                <p className="leading-relaxed">
                  Тестова версия, подписана с ключ за разработка.
                  {info &&
                    isLocalOnlyApi(info.apiUrl) &&
                    ' Този билд се свързва само с локален сървър за разработка и няма да работи на обикновен телефон.'}
                </p>
              </div>
            </div>
          )}

          {state === 'missing' && (
            <div className="rounded-xl border border-dashed border-line-strong bg-canvas p-5">
              <p className="font-semibold text-ink">Файлът за изтегляне още не е качен.</p>
              <p className="mt-1 text-sm text-muted">
                Очаквай скоро или ни пиши на{' '}
                <a className="font-medium text-sage underline" href={`mailto:${CONTACT_EMAIL}`}>
                  {CONTACT_EMAIL}
                </a>
                .
              </p>
              <button
                type="button"
                onClick={check}
                className="mt-4 inline-flex items-center gap-1.5 rounded-lg border border-line bg-card px-4 py-2 text-sm font-medium text-ink transition-colors duration-150 hover:bg-surface"
              >
                <RefreshCw size={15} aria-hidden="true" />
                Провери пак
              </button>
            </div>
          )}
        </div>

        <div className="mt-10 border-t border-line pt-8">
          <h2 className="text-lg font-semibold text-ink">Инструкции за инсталиране</h2>
          <ol className="mt-6 grid gap-6 md:grid-cols-3">
            {STEPS.map(([number, title, text]) => (
              <li key={number} className="space-y-1.5">
                <span className="font-mono text-xs font-semibold text-sage tabular-nums">
                  {number}.
                </span>
                <h3 className="text-base font-semibold text-ink">{title}</h3>
                <p className="text-sm leading-relaxed text-muted">{text}</p>
              </li>
            ))}
          </ol>
        </div>
      </div>
    </section>
  )
}
