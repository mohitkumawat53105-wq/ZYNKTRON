import { useQuery } from '@tanstack/react-query'
import {
  AlertTriangle,
  Boxes,
  CheckCircle2,
  Cloud,
  Cpu,
  Eye,
  EyeOff,
  KeyRound,
  Loader2,
  RefreshCw,
  Search,
  Server,
  ShieldCheck,
} from 'lucide-react'
import { useMemo, useState } from 'react'
import { Link } from 'react-router-dom'

import { PageHeader } from '@/components/common/page-header'
import { EmptyState, ErrorState, LoadingState } from '@/components/common/states'
import { StatusDot } from '@/components/common/status'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { API_ORIGIN, fetchModels, fetchSystemInfo, type ModelInfo, type SystemInfo } from '@/lib/api'
import { useByok } from '@/lib/byok'
import { cloudEndpointLabel, formatDateTime, formatNumber, providerLabel } from '@/lib/format'
import { cn } from '@/lib/utils'

function ModelCard({ model }: { model: ModelInfo }) {
  const available = model.available
  const ProviderIcon = model.provider === 'ollama' ? Cpu : Cloud
  return (
    <Card
      className={cn(
        'relative overflow-hidden transition-colors',
        available ? 'border-foreground/[0.09]' : 'border-foreground/[0.055]',
      )}
    >
      <CardHeader className="flex-row items-start justify-between gap-3">
        <div className="flex items-start gap-3">
          <div
            className={cn(
              'flex size-9 shrink-0 items-center justify-center rounded-xl border',
              available
                ? 'border-brand/20 bg-brand/[0.06] text-brand/80'
                : 'border-foreground/[0.07] bg-card text-foreground/50',
            )}
          >
            <ProviderIcon className="size-4" />
          </div>
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-1.5">
              <CardTitle className="font-mono text-[12.5px]">{model.model}</CardTitle>
              {model.is_default && <Badge variant="accent">default</Badge>}
              <Badge variant="muted">{model.role}</Badge>
            </div>
            <CardDescription className="mt-0.5">
              {model.provider === 'openai' ? cloudEndpointLabel(model.base_url) : providerLabel(model.provider)} ·{' '}
              {model.kind}
            </CardDescription>
          </div>
        </div>
        <span
          className={cn(
            'inline-flex shrink-0 items-center gap-1.5 rounded-full border px-2 py-0.5 text-[10px] font-medium',
            available
              ? 'border-emerald-500/20 bg-emerald-400/[0.08] text-emerald-400'
              : model.enabled
                ? 'border-amber-500/20 bg-amber-400/[0.08] text-amber-400'
                : 'border-foreground/[0.07] bg-card text-foreground/50',
          )}
        >
          <StatusDot ok={available} />
          {available ? 'available' : model.enabled ? 'unavailable' : 'disabled'}
        </span>
      </CardHeader>

      <CardContent className="space-y-4">
        <p className="text-[11.5px] leading-relaxed text-foreground/55">{model.detail}</p>

        <div className="grid grid-cols-2 gap-px overflow-hidden rounded-xl border border-foreground/[0.06] bg-foreground/[0.05]">
          <div className="bg-foreground/[0.04] px-3 py-2.5">
            <div className="text-[9px] uppercase tracking-[0.14em] text-foreground/45">Configured</div>
            <div className="mt-1 text-[11px] text-foreground/65">{model.configured ? 'Yes' : 'No'}</div>
          </div>
          <div className="bg-foreground/[0.04] px-3 py-2.5">
            <div className="text-[9px] uppercase tracking-[0.14em] text-foreground/45">Reachable</div>
            <div className="mt-1 text-[11px] text-foreground/65">{model.reachable ? 'Yes' : 'No'}</div>
          </div>
          <div className="bg-foreground/[0.04] px-3 py-2.5">
            <div className="text-[9px] uppercase tracking-[0.14em] text-foreground/45">Verification</div>
            <div className="mt-1 truncate font-mono text-[10.5px] text-foreground/55">{model.verification}</div>
          </div>
          <div className="bg-foreground/[0.04] px-3 py-2.5">
            <div className="text-[9px] uppercase tracking-[0.14em] text-foreground/45">Context</div>
            <div className="mt-1 font-mono text-[10.5px] text-foreground/55">
              {model.context_window ? formatNumber(model.context_window) : 'provider default'}
            </div>
          </div>
        </div>

        {model.base_url && (
          <div className="flex items-center gap-2 font-mono text-[10px] text-foreground/45">
            <Server className="size-3" />
            {model.base_url}
          </div>
        )}
      </CardContent>
    </Card>
  )
}

function ApiKeyCard({ system }: { system?: SystemInfo }) {
  const byok = useByok()
  const [keyInput, setKeyInput] = useState('')
  const [reveal, setReveal] = useState(false)
  const [search, setSearch] = useState('')
  const loading = byok.status === 'loading'
  const endpoint = cloudEndpointLabel(system?.cloud_base_url)

  const filteredModels = useMemo(() => {
    const query = search.trim().toLowerCase()
    if (!query) return byok.models
    return byok.models.filter(
      (model) =>
        model.id.toLowerCase().includes(query) ||
        (model.owned_by ?? '').toLowerCase().includes(query),
    )
  }, [byok.models, search])

  const submit = async () => {
    if (!keyInput.trim() || loading) return
    const connected = await byok.connect(keyInput)
    // Do not keep a second copy of a verified key in component state. On
    // failure the input stays populated so the user can correct it.
    if (connected) setKeyInput('')
  }

  const disconnect = () => {
    setKeyInput('')
    setSearch('')
    byok.clear()
  }

  return (
    <Card className="overflow-hidden">
      <CardHeader className="flex-row items-start justify-between gap-3">
        <div>
          <CardTitle className="flex items-center gap-2">
            <KeyRound className="size-3.5 text-brand/70" />
            Use your own provider API key
          </CardTitle>
          <CardDescription className="mt-1">
            Paste a key for the cloud endpoint this server is configured to use. A one-token test
            request confirms the key; discovered models are added to the Playground picker for this
            browser tab only.
          </CardDescription>
        </div>
        {byok.status === 'ready' && (
          <Badge variant={byok.validated ? 'success' : 'warning'} className="shrink-0">
            {byok.models.length} models · {byok.validated ? 'key verified' : 'unverified'}
          </Badge>
        )}
        {byok.status === 'loading' && (
          <Badge variant="muted" className="shrink-0">
            reading key…
          </Badge>
        )}
        {byok.status === 'error' && (
          <Badge variant="destructive" className="shrink-0">
            key rejected
          </Badge>
        )}
      </CardHeader>

      <CardContent className="space-y-4">
        <div className="flex flex-wrap items-center gap-2 rounded-lg border border-foreground/[0.06] bg-background/40 px-3 py-2 text-[10.5px] text-foreground/45">
          <Server className="size-3 shrink-0" />
          <span>Key is verified against</span>
          <span className="font-medium text-foreground/65">{endpoint}</span>
          {system?.cloud_base_url && (
            <span className="truncate font-mono text-foreground/35">{system.cloud_base_url}</span>
          )}
          <span className="text-foreground/30">· set CLOUD_BASE_URL to change it</span>
        </div>
        <div className="flex flex-col gap-2 sm:flex-row">
          <div className="relative flex-1">
            <KeyRound className="pointer-events-none absolute left-3 top-1/2 size-3.5 -translate-y-1/2 text-foreground/35" />
            <Input
              type={reveal ? 'text' : 'password'}
              value={keyInput}
              onChange={(event) => setKeyInput(event.target.value)}
              onKeyDown={(event) => {
                if (event.key === 'Enter') {
                  event.preventDefault()
                  submit()
                }
              }}
              placeholder="sk-… or provider key"
              autoComplete="new-password"
              autoCapitalize="none"
              spellCheck={false}
              aria-label="Provider API key"
              className="pl-9 pr-10 font-mono text-[12px]"
            />
            <button
              type="button"
              onClick={() => setReveal((value) => !value)}
              className="absolute right-2.5 top-1/2 -translate-y-1/2 rounded-md p-1 text-foreground/40 transition-colors hover:bg-foreground/[0.06] hover:text-foreground/70"
              aria-label={reveal ? 'Hide API key' : 'Show API key'}
            >
              {reveal ? <EyeOff className="size-3.5" /> : <Eye className="size-3.5" />}
            </button>
          </div>
          <Button
            variant="accent"
            onClick={submit}
            disabled={!keyInput.trim() || loading}
            className="sm:w-[132px]"
          >
            {loading ? <Loader2 className="size-3.5 animate-spin" /> : <Cloud className="size-3.5" />}
            {loading ? 'Reading key…' : 'Load models'}
          </Button>
          {(byok.apiKey || keyInput) && (
            <Button variant="outline" onClick={disconnect} disabled={loading}>
              Clear
            </Button>
          )}
        </div>

        {byok.status === 'error' && byok.error && (
          <div className="flex items-start gap-2 rounded-xl border border-red-500/20 bg-red-400/[0.05] px-3 py-2.5 text-[11px] leading-relaxed text-red-300/80">
            <AlertTriangle className="mt-0.5 size-3.5 shrink-0" />
            <span>{byok.error}</span>
          </div>
        )}

        {byok.status === 'idle' && (
          <p className="text-[11px] leading-relaxed text-foreground/45">
            The key is kept in this tab&apos;s memory only and must belong to the endpoint shown
            above. It is never written to localStorage, the database, or request history. Connecting
            sends one minimal test request to the provider to confirm the key. Server-configured
            keys remain separate and are never sent to the browser.
          </p>
        )}

        {byok.status === 'ready' && (
          <div className="space-y-3">
            <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
              <div className="flex flex-wrap items-center gap-2 text-[10.5px] text-foreground/45">
                <Server className="size-3" />
                <span className="font-mono">{byok.baseUrl}</span>
                <span className="text-foreground/20">·</span>
                <span>
                  {filteredModels.length} of {byok.models.length} shown
                </span>
                <span className="text-foreground/20">·</span>
                <span className={byok.validated ? 'text-emerald-400/80' : 'text-amber-300/80'}>
                  {byok.validated ? 'key verified by provider' : 'key not confirmed'}
                </span>
              </div>
              <div className="relative sm:w-64">
                <Search className="pointer-events-none absolute left-2.5 top-1/2 size-3.5 -translate-y-1/2 text-foreground/35" />
                <Input
                  value={search}
                  onChange={(event) => setSearch(event.target.value)}
                  placeholder="Filter models…"
                  aria-label="Filter discovered models"
                  className="h-8 pl-8 text-[11.5px]"
                />
              </div>
            </div>

            {byok.validationDetail && (
              <p
                className={cn(
                  'text-[10.5px] leading-relaxed',
                  byok.validated ? 'text-foreground/45' : 'text-amber-300/70',
                )}
              >
                {byok.validationDetail}
              </p>
            )}

            <div className="max-h-80 overflow-y-auto rounded-xl border border-foreground/[0.07] bg-background/50">
              {filteredModels.length === 0 ? (
                <p className="px-3 py-6 text-center text-[11px] text-foreground/45">
                  No models match “{search}”.
                </p>
              ) : (
                <ul className="divide-y divide-foreground/[0.05]">
                  {filteredModels.map((model) => (
                    <li
                      key={model.id}
                      className="flex items-center justify-between gap-3 px-3 py-2.5 transition-colors hover:bg-foreground/[0.03]"
                    >
                      <div className="min-w-0">
                        <div className="truncate font-mono text-[11.5px] text-foreground/75">
                          {model.id}
                        </div>
                        <div className="mt-0.5 text-[9.5px] uppercase tracking-[0.1em] text-foreground/35">
                          {model.owned_by ?? 'unknown owner'}
                        </div>
                      </div>
                      <CheckCircle2 className="size-3.5 shrink-0 text-emerald-500/60" />
                    </li>
                  ))}
                </ul>
              )}
            </div>

            <div className="flex flex-wrap items-center justify-between gap-2 text-[10.5px] leading-relaxed text-foreground/45">
              <span>
                Some catalog entries are embedding, safety, or vision endpoints. Chat-incompatible
                choices fail honestly at request time.
              </span>
              <Link
                to="/playground"
                className="shrink-0 text-foreground/65 underline-offset-4 hover:text-foreground hover:underline"
              >
                Open Playground →
              </Link>
            </div>
          </div>
        )}
      </CardContent>
    </Card>
  )
}


export function ModelsPage() {
  const modelsQuery = useQuery({ queryKey: ['models'], queryFn: fetchModels })
  const systemQuery = useQuery({ queryKey: ['system-info'], queryFn: fetchSystemInfo })

  const models = modelsQuery.data?.models ?? []
  const system = systemQuery.data
  const byok = useByok()
  const available = models.filter((model) => model.available).length
  const local = models.filter((model) => model.kind === 'local').length
  const cloud = models.filter((model) => model.kind === 'cloud').length

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Registry"
        title="Model Registry"
        description="Live availability for configured targets, plus any models your own API key can see. Availability is verified server-side — never assumed."
        actions={
          <Button variant="outline" size="sm" onClick={() => modelsQuery.refetch()} disabled={modelsQuery.isFetching}>
            <RefreshCw className={cn('size-3.5', modelsQuery.isFetching && 'animate-spin')} />
            Refresh
          </Button>
        }
      />

      <ApiKeyCard system={system} />

      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        <div className="rounded-xl border border-foreground/[0.06] bg-card px-4 py-3">
          <div className="text-[9.5px] uppercase tracking-[0.14em] text-foreground/45">Targets</div>
          <div className="mt-1.5 text-[18px] font-medium text-foreground">{models.length || '—'}</div>
        </div>
        <div className="rounded-xl border border-foreground/[0.06] bg-card px-4 py-3">
          <div className="text-[9.5px] uppercase tracking-[0.14em] text-foreground/45">Available</div>
          <div className="mt-1.5 flex items-center gap-2 text-[18px] font-medium text-foreground">
            {models.length ? available : '—'}
            {models.length > 0 && available > 0 && <CheckCircle2 className="size-3.5 text-emerald-500/70" />}
          </div>
        </div>
        <div className="rounded-xl border border-foreground/[0.06] bg-card px-4 py-3">
          <div className="text-[9.5px] uppercase tracking-[0.14em] text-foreground/45">Local / Cloud</div>
          <div className="mt-1.5 font-mono text-[14px] text-foreground/80">
            {models.length ? `${local} / ${cloud}` : '—'}
          </div>
        </div>
        <div className="rounded-xl border border-foreground/[0.06] bg-card px-4 py-3">
          <div className="text-[9.5px] uppercase tracking-[0.14em] text-foreground/45">Checked</div>
          <div className="mt-1.5 truncate text-[10.5px] text-foreground/55">
            {modelsQuery.data?.checked_at ? formatDateTime(modelsQuery.data.checked_at) : '—'}
          </div>
        </div>
      </div>

      {modelsQuery.isLoading && <LoadingState label="Checking provider targets" />}
      {modelsQuery.isError && (
        <ErrorState
          message={modelsQuery.error instanceof Error ? modelsQuery.error.message : 'Unknown error'}
          onRetry={() => modelsQuery.refetch()}
        />
      )}
      {!modelsQuery.isLoading && !modelsQuery.isError && models.length === 0 && (
        <EmptyState
          icon={Boxes}
          title="No model targets configured"
          description="Set OLLAMA_MODEL, CLOUD_API_KEY, and CLOUD_MODEL in the server environment, then refresh."
        />
      )}

      {models.length > 0 && (
        <div className="grid gap-3 md:grid-cols-2">
          {models.map((model) => (
            <ModelCard key={`${model.provider}-${model.model}`} model={model} />
          ))}
        </div>
      )}

      <div className="grid gap-3 md:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <KeyRound className="size-3.5 text-brand/60" /> Server credentials stay server-side
            </CardTitle>
            <CardDescription>
              The server&apos;s .env key is never sent to the browser. A key you paste above is held only
              in this tab&apos;s memory.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-2 text-[11.5px] leading-relaxed text-foreground/55">
            <div className="flex items-center justify-between gap-3 rounded-lg border border-foreground/[0.05] bg-card px-3 py-2">
              <span>Cloud API key configured (server)</span>
              <Badge variant={system?.cloud_configured ? 'success' : 'muted'}>
                {system ? (system.cloud_configured ? 'yes' : 'no') : '—'}
              </Badge>
            </div>
            <div className="flex items-center justify-between gap-3 rounded-lg border border-foreground/[0.05] bg-card px-3 py-2">
              <span>Cloud generation enabled (server)</span>
              <Badge variant={system?.cloud_active ? 'success' : 'warning'}>
                {system ? (system.cloud_active ? 'enabled' : 'disabled') : '—'}
              </Badge>
            </div>
            <div className="flex items-center justify-between gap-3 rounded-lg border border-foreground/[0.05] bg-card px-3 py-2">
              <span>Cloud endpoint (server)</span>
              <Badge
                variant={system?.cloud_active ? 'accent' : 'muted'}
                title={system?.cloud_base_url}
              >
                {system ? cloudEndpointLabel(system.cloud_base_url) : '—'}
              </Badge>
            </div>
            <div className="flex items-center justify-between gap-3 rounded-lg border border-foreground/[0.05] bg-card px-3 py-2">
              <span>Your key in this tab</span>
              <Badge variant={byok.apiKey ? 'success' : 'muted'}>
                {byok.apiKey ? `${byok.models.length} models` : 'not set'}
              </Badge>
            </div>
            <div className="flex items-center justify-between gap-3 rounded-lg border border-foreground/[0.05] bg-card px-3 py-2">
              <span>Prompt text stored</span>
              <Badge variant={system?.store_prompts ? 'accent' : 'muted'}>
                {system ? (system.store_prompts ? 'enabled' : 'disabled') : '—'}
              </Badge>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <ShieldCheck className="size-3.5 text-brand/60" /> How availability is decided
            </CardTitle>
            <CardDescription>Honest signals instead of optimistic labels.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-2.5 text-[11.5px] leading-relaxed text-foreground/55">
            <p>
              <span className="text-foreground/65">Ollama</span> is available only when the server responds to
              <span className="font-mono text-foreground/55"> /api/tags</span> and the configured model tag is installed.
            </p>
            <p>
              <span className="text-foreground/65">Cloud API</span> targets — NVIDIA NIM by default — are
              available only when a key exists, cloud routing is explicitly enabled, and model metadata is
              reachable. A key alone does not imply usable credit.
            </p>
            <p>
              <span className="text-foreground/65">Any provider</span> that implements the{' '}
              <span className="font-mono text-foreground/55">/chat/completions</span> protocol follows the
              same rule. Point <span className="font-mono text-foreground/55">CLOUD_BASE_URL</span> at its
              API — OpenRouter, Groq, DeepSeek, Together, or a local vLLM/LM Studio server — and set{' '}
              <span className="font-mono text-foreground/55">CLOUD_MODEL</span> to a model it serves.
            </p>
            <div className="flex items-start gap-2 rounded-lg border border-amber-500/15 bg-amber-400/[0.035] px-3 py-2 text-[10.5px] text-amber-200/60">
              <AlertTriangle className="mt-0.5 size-3 shrink-0" />
              A configured key can still be rejected by the provider (403, no credit, wrong model tag). ZYNKTRON keeps
              such a target disabled instead of routing traffic into a guaranteed failure.
            </div>
          </CardContent>
        </Card>
      </div>

      <div className="flex items-center justify-center gap-2 text-[10.5px] text-foreground/45">
        <Link to="/architecture" className="text-foreground/55 underline-offset-4 hover:text-foreground hover:underline">
          See the full request lifecycle
        </Link>
        <span>·</span>
        <a
          href={`${API_ORIGIN}/docs`}
          target="_blank"
          rel="noreferrer"
          className="text-foreground/55 underline-offset-4 hover:text-foreground hover:underline"
        >
          OpenAPI reference
        </a>
      </div>
    </div>
  )
}
