import { useCallback, useEffect, useState } from 'react'
import type { ReactNode } from 'react'
import { AlertTriangle, Loader2, RefreshCw } from 'lucide-react'
import { Btn } from './ui'

export function useLoad<T>(loader: () => Promise<T>, deps: unknown[] = []) {
  const [data, setData] = useState<T | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(true)

  // eslint-disable-next-line react-hooks/exhaustive-deps
  const reload = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      setData(await loader())
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Неизвестна грешка')
    } finally {
      setLoading(false)
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps)

  useEffect(() => {
    void reload()
  }, [reload])

  return { data, error, loading, reload }
}

export function Spinner({ label = 'Зареждане…' }: { label?: string }) {
  return (
    <div className="flex items-center gap-2 py-10 text-sm text-muted">
      <Loader2 size={18} className="animate-spin text-sage" />
      {label}
    </div>
  )
}

export function ErrorBanner({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div className="flex items-start gap-3 rounded-2xl border border-[#e3bdb7] bg-[#f3dcd8] p-4 text-sm text-[#8a3b31]">
      <AlertTriangle size={18} className="mt-0.5 shrink-0" />
      <p className="flex-1">{message}</p>
      {onRetry && <Btn small icon={RefreshCw} onClick={onRetry}>Опитай пак</Btn>}
    </div>
  )
}

export function ViewHeader({ title, desc, onRefresh, loading, extra }: { title: string; desc: string; onRefresh: () => void; loading?: boolean; extra?: ReactNode }) {
  return (
    <header className="mb-6 flex flex-wrap items-start justify-between gap-3">
      <div>
        <h1 className="text-2xl font-extrabold tracking-tight">{title}</h1>
        <p className="text-sm text-muted">{desc}</p>
      </div>
      <div className="flex items-center gap-2">
        {extra}
        <Btn icon={RefreshCw} onClick={onRefresh} disabled={loading}>Обнови</Btn>
      </div>
    </header>
  )
}

export const fmtDate = (s: string | null) => (s ? new Date(s).toLocaleString('bg-BG', { dateStyle: 'short', timeStyle: 'short' }) : '—')

export const CATEGORY_BG: Record<string, string> = {
  furniture: 'Мебели', electronics: 'Електроника', textile: 'Текстил', kitchenware: 'Кухненски съдове',
  toys: 'Играчки', tools: 'Инструменти', other: 'Други',
}
