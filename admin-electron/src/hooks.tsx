import { useCallback, useEffect, useRef, useState } from 'react'
import type { ReactNode } from 'react'
import { AlertTriangle, ChevronLeft, ChevronRight, Loader2, RefreshCw } from 'lucide-react'
import { api } from './api'
import { Btn, Mascot } from './ui'

export function useLoad<T>(loader: () => Promise<T>, deps: unknown[] = []) {
  const [data, setData] = useState<T | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(true)
  const sequence = useRef(0)

  // eslint-disable-next-line react-hooks/exhaustive-deps
  const load = useCallback(async () => {
    const mine = ++sequence.current // бавен стар отговор не бива да презапише по-новия
    setLoading(true)
    setError(null)
    try {
      const result = await loader()
      if (mine === sequence.current) setData(result)
    } catch (e) {
      if (mine === sequence.current) setError(e instanceof Error ? e.message : 'Неизвестна грешка')
    } finally {
      if (mine === sequence.current) setLoading(false)
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps)

  useEffect(() => {
    void load()
  }, [load])

  const reload = useCallback(async () => {
    api.invalidate() // „Обнови“ и „Опитай пак“ винаги четат от сървъра
    await load()
  }, [load])

  return { data, error, loading, reload }
}

/** Действия с бутони: докато едно с даден ключ тече, повторно натискане не прави нищо. */
export function useAction() {
  const running = useRef(new Set<string>())
  const [busy, setBusy] = useState<ReadonlySet<string>>(new Set())
  const [error, setError] = useState<string | null>(null)

  const run = useCallback(async (key: string, action: () => Promise<void>) => {
    if (running.current.has(key)) return
    running.current.add(key)
    setBusy(new Set(running.current))
    setError(null)
    try {
      await action()
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Грешка')
    } finally {
      running.current.delete(key)
      setBusy(new Set(running.current))
    }
  }, [])

  return { busy, error, run }
}

export function Spinner({ label = 'Зареждане…' }: { label?: string }) {
  return (
    <div role="status" className="flex items-center gap-2 py-10 text-sm text-muted">
      <Loader2 size={18} className="animate-spin text-sage" />
      {label}
    </div>
  )
}

export function EmptyState({ title, hint, action }: { title: string; hint: string; action?: ReactNode }) {
  return (
    <div className="flex flex-col items-center gap-2 rounded-2xl border border-dashed border-line bg-card p-8 text-center">
      <Mascot className="h-20 w-20" />
      <p className="text-sm font-bold">{title}</p>
      <p className="max-w-md text-sm text-muted">{hint}</p>
      {action && <div className="mt-2">{action}</div>}
    </div>
  )
}

export function ErrorBanner({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div role="alert" className="flex items-start gap-3 rounded-2xl border border-[#e3bdb7] bg-[#f3dcd8] p-4 text-sm text-[#8a3b31]">
      <AlertTriangle size={18} className="mt-0.5 shrink-0" />
      <p className="flex-1">{message}</p>
      {onRetry && <Btn small icon={RefreshCw} onClick={onRetry}>Опитай пак</Btn>}
    </div>
  )
}

export function Pager({ page, pages, total, loading, onPage }: { page: number; pages: number; total: number; loading: boolean; onPage: (p: number) => void }) {
  if (total === 0) return null
  return (
    <div className="mt-4 flex items-center justify-between gap-3 text-sm text-muted">
      <span>Общо: {total}</span>
      <div className="flex items-center gap-2">
        <Btn small icon={ChevronLeft} disabled={loading || page <= 1} onClick={() => onPage(page - 1)}>Предишна</Btn>
        <span>Страница {page} от {Math.max(pages, 1)}</span>
        <Btn small icon={ChevronRight} disabled={loading || page >= pages} onClick={() => onPage(page + 1)}>Следваща</Btn>
      </div>
    </div>
  )
}

/** Ако страницата остане празна след действие (напр. последният ред изчезне от филтъра), връщаме се назад. */
export function useClampPage(data: { items: unknown[]; page: number; pages: number } | null, setPage: (p: number) => void) {
  useEffect(() => {
    if (data && data.items.length === 0 && data.page > 1) setPage(Math.max(1, data.pages))
  }, [data, setPage])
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

/** Имената на категориите са редактируеми в „Настройки“. */
export async function loadCategoryNames() {
  const config = await api.get<{ categories: { id: string; name: string }[] }>('/api/public/config')
  for (const c of config.categories) CATEGORY_BG[c.id] = c.name
}

export const fmtDate = (s: string | null) => (s ? new Date(s).toLocaleString('bg-BG', { dateStyle: 'short', timeStyle: 'short' }) : '—')

export const CATEGORY_BG: Record<string, string> = {
  furniture: 'Мебели', electronics: 'Електроника', textile: 'Текстил', kitchenware: 'Кухненски съдове',
  toys: 'Играчки', tools: 'Инструменти', other: 'Други',
}
