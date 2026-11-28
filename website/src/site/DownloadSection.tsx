import { AlertTriangle, Download, RefreshCw, Smartphone } from 'lucide-react'
import { useCallback, useEffect, useState } from 'react'
import Loader from '../components/kokonutui/loader'
import { CONTACT_EMAIL, formatBytes, isApkResponse, isLocalOnlyApi, parseApkInfo } from '../lib/logic'
import type { ApkInfo } from '../lib/logic'

const APK = '/downloads/ReUseAI.apk'

const STEPS = [
  ['Изтегли файла', 'Отвори сайта от телефона и натисни бутона. Файлът се казва ReUseAI.apk.'],
  ['Разреши инсталирането', 'Android ще попита. Избери „Настройки“ и включи „Разреши от този източник“ за браузъра си.'],
  ['Отвори и се регистрирай', `Инсталирай, отвори ReUse AI и въведи кода, който ще получиш от ${CONTACT_EMAIL}.`],
] as const

export default function DownloadSection() {
  const [state, setState] = useState<'checking' | 'ready' | 'missing'>('checking')
  const [info, setInfo] = useState<ApkInfo | null>(null)

  const check = useCallback(async () => {
    setState('checking')
    try {
      const head = await fetch(APK, { method: 'HEAD', cache: 'no-store' })
      if (!isApkResponse(head.status, head.headers.get('Content-Type'))) return setState('missing')
      setState('ready')
      const meta = await fetch('/downloads/apk-info.json', { cache: 'no-store' })
      setInfo(meta.ok ? parseApkInfo(await meta.json().catch(() => null)) : null)
    } catch {
      setState('missing')
    }
  }, [])
  useEffect(() => void check(), [check])

  return (
    <section id="download" className="mx-auto max-w-6xl px-4 py-16">
      <div className="rounded-3xl border border-line bg-card p-6 md:p-10">
        <h2 className="flex items-center gap-3 text-3xl font-extrabold"><Smartphone className="text-sage" />Изтегли за Android</h2>
        <p className="mt-2 text-muted">Безплатно, без магазин и без акаунт в трета услуга. Нужен е Android 8.0 или по-нов.</p>

        <div className="mt-6" aria-live="polite">
          {state === 'checking' && <Loader size="sm" title="Проверявам файла…" subtitle="" className="text-sage" />}
          {state === 'ready' && (
            <>
              <a href={APK} download="ReUseAI.apk" className="inline-flex items-center gap-2 rounded-2xl bg-sage px-6 py-3.5 font-semibold text-card hover:bg-sage-dark">
                <Download size={18} />Изтегли Android (.apk)
              </a>
              {info && (
                <p className="mt-2 break-all text-xs text-muted">
                  {formatBytes(info.sizeBytes)} · билд от {new Date(info.builtAt).toLocaleDateString('bg-BG')} · SHA-256: {info.sha256}
                </p>
              )}
              <p className="mt-3 flex items-start gap-2 rounded-2xl bg-clay-soft p-3 text-sm">
                <AlertTriangle size={18} className="mt-0.5 shrink-0 text-clay-dark" />
                <span>
                  Тестова версия, подписана с ключ за разработка.
                  {info && isLocalOnlyApi(info.apiUrl) && ' Този билд се свързва само с локален сървър за разработка и няма да работи на обикновен телефон.'}
                </span>
              </p>
            </>
          )}
          {state === 'missing' && (
            <div className="rounded-2xl border border-dashed border-line bg-canvas p-5">
              <p className="font-semibold">Файлът за изтегляне още не е качен.</p>
              <p className="text-sm text-muted">Очаквай скоро или ни пиши на <a className="font-semibold text-sage" href={`mailto:${CONTACT_EMAIL}`}>{CONTACT_EMAIL}</a>.</p>
              {import.meta.env.DEV && <p className="mt-2 text-xs text-muted">За разработчици: пусни <code>build-apk.bat</code> в корена на проекта.</p>}
              <button type="button" onClick={check} className="mt-3 inline-flex items-center gap-1.5 rounded-xl border border-line bg-card px-4 py-2 text-sm font-semibold">
                <RefreshCw size={15} />Провери пак
              </button>
            </div>
          )}
        </div>

        <ol className="mt-8 grid gap-4 md:grid-cols-3">
          {STEPS.map(([title, text], i) => (
            <li key={title} className="rounded-2xl bg-surface p-4">
              <span className="grid h-8 w-8 place-items-center rounded-full bg-sage font-bold text-card">{i + 1}</span>
              <h3 className="mt-2 font-bold">{title}</h3>
              <p className="text-sm text-muted">{text}</p>
            </li>
          ))}
        </ol>
      </div>
    </section>
  )
}
