import { keepPreviousData, useQuery } from '@tanstack/react-query'
import {
  ChevronLeft,
  ChevronRight,
  Copy,
  RefreshCw,
  ScrollText,
  Search,
  ShieldQuestion,
  X,
} from 'lucide-react'
import { useEffect, useState } from 'react'
import { toast } from 'sonner'

import { PageHeader } from '@/components/common/page-header'
import { EmptyState, ErrorState, LoadingState } from '@/components/common/states'
import { CategoryBadge, FallbackBadge, ProviderBadge, StatusBadge } from '@/components/common/status'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent } from '@/components/ui/card'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog'
import { Input } from '@/components/ui/input'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { fetchHistory, fetchModels, fetchSystemInfo, type HistoryRecord } from '@/lib/api'
import {
  formatDateTime,
  formatMs,
  formatNumber,
  formatRatio,
  formatRelative,
  providerLabel,
  titleCase,
  truncate,
} from '@/lib/format'

const PAGE_SIZE = 20
const CATEGORIES = ['general', 'coding', 'math', 'reasoning', 'summarization', 'unknown']

export function HistoryPage() {
  const [search, setSearch] = useState('')
  const [debouncedSearch, setDebouncedSearch] = useState('')
  const [category, setCategory] = useState('all')
  const [status, setStatus] = useState('all')
  const [provider, setProvider] = useState('all')
  const [mode, setMode] = useState('all')
  const [page, setPage] = useState(0)
  const [selected, setSelected] = useState<HistoryRecord | null>(null)

  useEffect(() => {
    const timer = window.setTimeout(() => setDebouncedSearch(search), 300)
    return () => window.clearTimeout(timer)
  }, [search])

  const historyQuery = useQuery({
    queryKey: ['history', { page, search: debouncedSearch, category, status, provider, mode }],
    queryFn: () =>
      fetchHistory({
        limit: PAGE_SIZE,
        offset: page * PAGE_SIZE,
        search: debouncedSearch || undefined,
        category: category === 'all' ? undefined : category,
        status: status === 'all' ? undefined : status,
        provider: provider === 'all' ? undefined : provider,
        mode: mode === 'all' ? undefined : mode,
      }),
    placeholderData: keepPreviousData,
  })

  const modelsQuery = useQuery({ queryKey: ['models'], queryFn: fetchModels })
  const systemQuery = useQuery({ queryKey: ['system-info'], queryFn: fetchSystemInfo })

  const data = historyQuery.data
  const records = data?.records ?? []
  const total = data?.total ?? 0
  const start = total === 0 ? 0 : page * PAGE_SIZE + 1
  const end = Math.min((page + 1) * PAGE_SIZE, total)
  const hasFilters =
    Boolean(search) || category !== 'all' || status !== 'all' || provider !== 'all' || mode !== 'all'
  // Current targets plus any legacy providers still present in the loaded
  // page of history (e.g. records from retired providers), so historical rows stay
  // filterable without naming retired providers in the UI.
  const providers = Array.from(
    new Set([
      ...(modelsQuery.data?.models ?? []).map((model) => model.provider),
      ...records.map((record) => record.final_provider).filter(Boolean),
    ]),
  )

  const updateFilter = (setter: (value: string) => void) => (value: string) => {
    setter(value)
    setPage(0)
  }

  const clearFilters = () => {
    setSearch('')
    setCategory('all')
    setStatus('all')
    setProvider('all')
    setMode('all')
    setPage(0)
  }

  const copyId = async (id: string) => {
    try {
      await navigator.clipboard.writeText(id)
      toast.success('Request ID copied')
    } catch {
      toast.error('Clipboard is not available.')
    }
  }

  return (
    <div className="space-y-5">
      <PageHeader
        eyebrow="Audit trail"
        title="Request History"
        description="Every routed request with its classification, selected target, final provider, latency, tokens, and error metadata."
        actions={
          <div className="flex items-center gap-2">
            <Badge variant="muted">
              {formatNumber(total)} {total === 1 ? 'record' : 'records'}
            </Badge>
            <Button
              variant="outline"
              size="sm"
              onClick={() => historyQuery.refetch()}
              disabled={historyQuery.isFetching}
            >
              <RefreshCw className={historyQuery.isFetching ? 'size-3.5 animate-spin' : 'size-3.5'} />
              Refresh
            </Button>
          </div>
        }
      />

      {systemQuery.data && !systemQuery.data.store_prompts && (
        <div className="flex items-start gap-2.5 rounded-xl border border-amber-500/15 bg-amber-400/[0.035] px-3.5 py-2.5 text-[11px] leading-relaxed text-amber-200/60">
          <ShieldQuestion className="mt-0.5 size-3.5 shrink-0" />
          Prompt text storage is disabled. History still records routing metadata, latency, tokens, and errors.
          Set <span className="font-mono">STORE_PROMPTS=true</span> on the server for a local demo to search prompts.
        </div>
      )}

      <Card>
        <CardContent className="space-y-3 p-4">
          <div className="flex flex-col gap-2 lg:flex-row lg:items-center">
            <div className="relative flex-1">
              <Search className="pointer-events-none absolute left-3 top-1/2 size-3.5 -translate-y-1/2 text-foreground/45" />
              <Input
                value={search}
                onChange={(event) => {
                  setSearch(event.target.value)
                  setPage(0)
                }}
                placeholder="Search prompt, request ID, model, or routing reason…"
                className="pl-9"
              />
            </div>
            <div className="grid grid-cols-2 gap-2 sm:grid-cols-4 lg:flex">
              <Select value={category} onValueChange={updateFilter(setCategory)}>
                <SelectTrigger className="lg:w-[132px]">
                  <SelectValue placeholder="Category" />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="all">All categories</SelectItem>
                  {CATEGORIES.map((value) => (
                    <SelectItem key={value} value={value}>
                      {titleCase(value)}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>

              <Select value={status} onValueChange={updateFilter(setStatus)}>
                <SelectTrigger className="lg:w-[116px]">
                  <SelectValue placeholder="Status" />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="all">All status</SelectItem>
                  <SelectItem value="success">Success</SelectItem>
                  <SelectItem value="failure">Failure</SelectItem>
                </SelectContent>
              </Select>

              <Select value={provider} onValueChange={updateFilter(setProvider)}>
                <SelectTrigger className="lg:w-[122px]">
                  <SelectValue placeholder="Provider" />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="all">All providers</SelectItem>
                  {(providers.length ? providers : ['ollama', 'openai']).map((value) => (
                    <SelectItem key={value} value={value}>
                      {providerLabel(value)}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>

              <Select value={mode} onValueChange={updateFilter(setMode)}>
                <SelectTrigger className="lg:w-[108px]">
                  <SelectValue placeholder="Mode" />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="all">All modes</SelectItem>
                  <SelectItem value="auto">Auto</SelectItem>
                  <SelectItem value="manual">Manual</SelectItem>
                </SelectContent>
              </Select>
            </div>

            {hasFilters && (
              <Button variant="ghost" size="sm" onClick={clearFilters} className="justify-start lg:justify-center">
                <X className="size-3.5" /> Clear
              </Button>
            )}
          </div>
        </CardContent>
      </Card>

      {historyQuery.isLoading && <LoadingState label="Loading request history" />}
      {historyQuery.isError && (
        <ErrorState
          message={historyQuery.error instanceof Error ? historyQuery.error.message : 'Unknown error'}
          onRetry={() => historyQuery.refetch()}
        />
      )}

      {!historyQuery.isLoading && !historyQuery.isError && (
        <Card>
          {records.length ? (
            <>
              <div className="overflow-x-auto">
                <table className="w-full min-w-[900px] text-left">
                  <thead>
                    <tr className="border-b border-foreground/[0.05] text-[9.5px] uppercase tracking-[0.14em] text-foreground/45">
                      <th className="px-4 py-2.5 font-medium">When</th>
                      <th className="px-3 py-2.5 font-medium">Prompt / Request</th>
                      <th className="px-3 py-2.5 font-medium">Category</th>
                      <th className="px-3 py-2.5 font-medium">Mode</th>
                      <th className="px-3 py-2.5 font-medium">Final target</th>
                      <th className="px-3 py-2.5 text-right font-medium">Latency</th>
                      <th className="px-3 py-2.5 text-right font-medium">Tokens</th>
                      <th className="px-3 py-2.5 font-medium">Status</th>
                    </tr>
                  </thead>
                  <tbody>
                    {records.map((record) => (
                      <tr
                        key={record.id}
                        className="cursor-pointer border-b border-foreground/[0.04] text-[11.5px] transition-colors last:border-0 hover:bg-foreground/[0.025]"
                        onClick={() => setSelected(record)}
                      >
                        <td className="whitespace-nowrap px-4 py-2.5 text-[10.5px] text-foreground/55">
                          <div className="text-foreground/55">{formatRelative(record.created_at)}</div>
                          <div className="mt-0.5 text-[9.5px] text-foreground/45" title={formatDateTime(record.created_at)}>
                            {formatDateTime(record.created_at)}
                          </div>
                        </td>
                        <td className="max-w-[320px] px-3 py-2.5">
                          <div className="truncate text-foreground/70">
                            {record.prompt ? (
                              truncate(record.prompt, 90)
                            ) : (
                              <span className="text-[10.5px] italic text-foreground/45">prompt not stored</span>
                            )}
                          </div>
                          <div className="mt-0.5 font-mono text-[9.5px] text-foreground/45">{record.id.slice(0, 13)}…</div>
                        </td>
                        <td className="px-3 py-2.5">
                          <CategoryBadge category={record.category} />
                        </td>
                        <td className="px-3 py-2.5 text-[10.5px] text-foreground/55">{titleCase(record.routing_mode)}</td>
                        <td className="px-3 py-2.5">
                          <div className="flex flex-wrap items-center gap-1">
                            <ProviderBadge provider={record.final_provider} model={record.final_model} />
                            <FallbackBadge used={record.fallback_used} />
                          </div>
                        </td>
                        <td className="whitespace-nowrap px-3 py-2.5 text-right font-mono text-[10.5px] text-foreground/50">
                          {formatMs(record.latency_ms)}
                        </td>
                        <td className="whitespace-nowrap px-3 py-2.5 text-right font-mono text-[10px] text-foreground/50">
                          {record.input_tokens ?? '—'} / {record.output_tokens ?? '—'}
                        </td>
                        <td className="px-3 py-2.5">
                          <StatusBadge status={record.status} />
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              <div className="flex flex-col gap-2 border-t border-foreground/[0.05] px-4 py-3 sm:flex-row sm:items-center sm:justify-between">
                <div className="text-[10.5px] text-foreground/45">
                  Showing <span className="text-foreground/55">{start}–{end}</span> of{' '}
                  <span className="text-foreground/55">{formatNumber(total)}</span>
                  {hasFilters && ' (filtered)'}
                </div>
                <div className="flex items-center gap-1.5">
                  <Button
                    variant="outline"
                    size="icon-sm"
                    disabled={page === 0}
                    onClick={() => setPage((current) => Math.max(0, current - 1))}
                    aria-label="Previous page"
                  >
                    <ChevronLeft className="size-3.5" />
                  </Button>
                  <span className="min-w-[64px] text-center font-mono text-[10.5px] text-foreground/55">
                    {page + 1} / {Math.max(1, Math.ceil(total / PAGE_SIZE))}
                  </span>
                  <Button
                    variant="outline"
                    size="icon-sm"
                    disabled={!data?.has_more}
                    onClick={() => setPage((current) => current + 1)}
                    aria-label="Next page"
                  >
                    <ChevronRight className="size-3.5" />
                  </Button>
                </div>
              </div>
            </>
          ) : (
            <div className="p-4">
              <EmptyState
                icon={hasFilters ? Search : ScrollText}
                title={hasFilters ? 'No requests match these filters' : 'No requests recorded yet'}
                description={
                  hasFilters
                    ? 'Try a broader search or clear one of the filters.'
                    : 'Send a prompt through the playground and its telemetry will appear here.'
                }
                action={
                  hasFilters ? (
                    <Button variant="outline" size="sm" onClick={clearFilters}>
                      Clear filters
                    </Button>
                  ) : undefined
                }
                compact
              />
            </div>
          )}
        </Card>
      )}

      <Dialog open={selected !== null} onOpenChange={(open) => !open && setSelected(null)}>
        <DialogContent className="max-w-2xl">
          {selected && (
            <>
              <DialogHeader>
                <DialogTitle className="flex items-center gap-2">
                  Request detail
                  <StatusBadge status={selected.status} />
                  {selected.fallback_used && <Badge variant="warning">fallback</Badge>}
                </DialogTitle>
                <DialogDescription>
                  {formatDateTime(selected.created_at)} · {selected.classifier_version}
                </DialogDescription>
              </DialogHeader>

              <div className="mt-5 space-y-4">
                <div>
                  <div className="mb-1.5 text-[9.5px] uppercase tracking-[0.16em] text-foreground/45">Prompt</div>
                  <div className="rounded-xl border border-foreground/[0.07] bg-card p-3 text-[12px] leading-relaxed text-foreground/70">
                    {selected.prompt ?? (
                      <span className="italic text-foreground/45">
                        Prompt text was not stored for this request.
                      </span>
                    )}
                  </div>
                </div>

                <div className="grid gap-2 sm:grid-cols-2">
                  <div className="rounded-xl border border-foreground/[0.06] bg-card p-3">
                    <div className="text-[9.5px] uppercase tracking-[0.16em] text-foreground/45">Classification</div>
                    <div className="mt-1.5 flex items-center gap-2">
                      <CategoryBadge category={selected.category} />
                      {selected.classification_confidence !== null && (
                        <span className="font-mono text-[10px] text-foreground/55">
                          {formatRatio(selected.classification_confidence)}
                        </span>
                      )}
                    </div>
                  </div>
                  <div className="rounded-xl border border-foreground/[0.06] bg-card p-3">
                    <div className="text-[9.5px] uppercase tracking-[0.16em] text-foreground/45">Mode</div>
                    <div className="mt-1.5 text-[11.5px] text-foreground/65">{titleCase(selected.routing_mode)}</div>
                  </div>
                  <div className="rounded-xl border border-foreground/[0.06] bg-card p-3">
                    <div className="text-[9.5px] uppercase tracking-[0.16em] text-foreground/45">Selected target</div>
                    <div className="mt-1.5 font-mono text-[10.5px] text-foreground/65">
                      {selected.selected_provider}:{selected.selected_model}
                    </div>
                  </div>
                  <div className="rounded-xl border border-foreground/[0.06] bg-card p-3">
                    <div className="text-[9.5px] uppercase tracking-[0.16em] text-foreground/45">Final target</div>
                    <div className="mt-1.5 font-mono text-[10.5px] text-foreground/65">
                      {selected.final_provider}:{selected.final_model}
                    </div>
                  </div>
                  <div className="rounded-xl border border-foreground/[0.06] bg-card p-3">
                    <div className="text-[9.5px] uppercase tracking-[0.16em] text-foreground/45">Latency</div>
                    <div className="mt-1.5 font-mono text-[11px] text-foreground/65">{formatMs(selected.latency_ms)}</div>
                  </div>
                  <div className="rounded-xl border border-foreground/[0.06] bg-card p-3">
                    <div className="text-[9.5px] uppercase tracking-[0.16em] text-foreground/45">Tokens</div>
                    <div className="mt-1.5 font-mono text-[11px] text-foreground/65">
                      {selected.input_tokens ?? '—'} in · {selected.output_tokens ?? '—'} out
                    </div>
                  </div>
                </div>

                <div>
                  <div className="mb-1.5 text-[9.5px] uppercase tracking-[0.16em] text-foreground/45">Routing reason</div>
                  <p className="rounded-xl border border-foreground/[0.06] bg-card p-3 text-[11.5px] leading-relaxed text-foreground/50">
                    {selected.routing_reason}
                  </p>
                </div>

                {selected.error_type && (
                  <div className="rounded-xl border border-red-500/15 bg-red-400/[0.035] p-3">
                    <div className="font-mono text-[10.5px] text-red-400/80">{selected.error_type}</div>
                    <p className="mt-1 text-[10.5px] leading-relaxed text-foreground/50">
                      This request failed at the provider layer. The error type is recorded exactly as raised
                      by the server.
                    </p>
                  </div>
                )}

                <div className="flex items-center justify-between gap-2 rounded-lg border border-foreground/[0.05] bg-card px-3 py-2">
                  <span className="truncate font-mono text-[10px] text-foreground/45">{selected.id}</span>
                  <Button variant="ghost" size="sm" onClick={() => copyId(selected.id)}>
                    <Copy className="size-3" /> Copy ID
                  </Button>
                </div>
              </div>
            </>
          )}
        </DialogContent>
      </Dialog>
    </div>
  )
}
