import { useState } from 'react'
import { Download, Server } from 'lucide-react'
import { api } from '../api'
import { ErrorBanner, Spinner, ViewHeader, useLoad } from '../hooks'
import { Badge, Btn, Card, Td, Th } from '../ui'

interface St { version: string; tables: { table: string; rows: number }[] }

export default function DbStatus() {
  const { data, error, loading, reload } = useLoad(() => api.get<St>('/api/admin/db-status'))
  const [busy, setBusy] = useState(false)
  const [exportError, setExportError] = useState<string | null>(null)

  async function exportCsv() {
    setBusy(true)
    setExportError(null)
    try {
      const blob = await api.blob('/api/admin/export/csv')
      const url = URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = url
      a.download = `reuse-ai-export-${new Date().toISOString().slice(0, 10)}.csv`
      a.click()
      URL.revokeObjectURL(url)
    } catch (e) {
      setExportError(e instanceof Error ? e.message : 'Експортът не успя')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div>
      <ViewHeader title="SQL Статус и Експорт" desc="Брой редове по таблици и CSV експорт на профили и статистика на Хъба." onRefresh={reload} loading={loading} />
      {(error || exportError) && <div className="mb-4"><ErrorBanner message={(error ?? exportError)!} onRetry={reload} /></div>}
      {loading && !data && <Spinner />}
      {data && (
        <div className="grid gap-4 lg:grid-cols-[2fr_1fr]">
          <Card className="p-0">
            <table className="w-full">
              <thead className="border-b border-line bg-surface/70"><tr><Th>Таблица</Th><Th>Редове</Th><Th>Статус</Th></tr></thead>
              <tbody className="divide-y divide-line">
                {data.tables.map((t) => <tr key={t.table}><Td className="font-mono text-xs">{t.table}</Td><Td>{t.rows}</Td><Td><Badge>Наред</Badge></Td></tr>)}
              </tbody>
            </table>
          </Card>
          <div className="space-y-4 self-start">
            <Card>
              <p className="flex items-center gap-2 text-sm font-semibold"><Server size={16} className="text-sage" />PostgreSQL</p>
              <p className="mt-1 break-words text-xs text-muted">{data.version}</p>
            </Card>
            <Card>
              <p className="text-sm font-semibold">Експорт</p>
              <p className="mt-1 text-xs text-muted">Профили (users + profiles) и статистика на Хъба.</p>
              <div className="mt-4"><Btn variant="primary" icon={Download} onClick={exportCsv} disabled={busy}>{busy ? 'Изтегляне…' : 'Експорт в CSV'}</Btn></div>
            </Card>
          </div>
        </div>
      )}
    </div>
  )
}
