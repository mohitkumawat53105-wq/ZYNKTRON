import { useQuery } from '@tanstack/react-query'
import { AlertTriangle, Boxes, CheckCircle2, Cloud, Cpu, KeyRound, RefreshCw, Server, ShieldCheck } from 'lucide-react'
import { Link } from 'react-router-dom'

import { PageHeader } from '@/components/common/page-header'
import { EmptyState, ErrorState, LoadingState } from '@/components/common/states'
import { StatusDot } from '@/components/common/status'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { fetchModels, fetchSystemInfo, type ModelInfo } from '@/lib/api'
import { formatDateTime, formatNumber, titleCase } from '@/lib/format'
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
      {available && (
        <div className="pointer-events-none absolute -right-16 -top-16 size-40 rounded-full bg-brand/[0.05] blur-2xl" />
      )}
      <CardHeader className="flex-row items-start justify-between gap-3">
        <div className="flex items-start gap-3">
          <div
            className={cn(
              'flex size-9 shrink-0 items-center justify-center rounded-xl border',
              available
                ? 'border-brand/20 bg-brand/[0.06] text-brand/80'
                : 'border-foreground/[0.07] bg-white text-foreground/50',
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
            <CardDescription className="mt-0.5">{titleCase(model.provider)} · {model.kind}</CardDescription>
          </div>
        </div>
        <span
          className={cn(
            'inline-flex shrink-0 items-center gap-1.5 rounded-full border px-2 py-0.5 text-[10px] font-medium',
            available
              ? 'border-emerald-500/20 bg-emerald-500/[0.08] text-emerald-600'
              : model.enabled
                ? 'border-amber-500/20 bg-amber-500/[0.08] text-amber-600'
                : 'border-foreground/[0.07] bg-white text-foreground/50',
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

export function ModelsPage() {
  const modelsQuery = useQuery({ queryKey: ['models'], queryFn: fetchModels })
  const systemQuery = useQuery({ queryKey: ['system-info'], queryFn: fetchSystemInfo })

  const models = modelsQuery.data?.models ?? []
  const system = systemQuery.data
  const available = models.filter((model) => model.available).length
  const local = models.filter((model) => model.kind === 'local').length
  const cloud = models.filter((model) => model.kind === 'cloud').length

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Registry"
        title="Model Registry"
        description="Live availability for every configured target. Availability is verified server-side against the provider and the exact model tag."
        actions={
          <Button variant="outline" size="sm" onClick={() => modelsQuery.refetch()} disabled={modelsQuery.isFetching}>
            <RefreshCw className={cn('size-3.5', modelsQuery.isFetching && 'animate-spin')} />
            Refresh
          </Button>
        }
      />

      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        <div className="rounded-xl border border-foreground/[0.06] bg-white px-4 py-3">
          <div className="text-[9.5px] uppercase tracking-[0.14em] text-foreground/45">Targets</div>
          <div className="mt-1.5 text-[18px] font-medium text-foreground">{models.length || '—'}</div>
        </div>
        <div className="rounded-xl border border-foreground/[0.06] bg-white px-4 py-3">
          <div className="text-[9.5px] uppercase tracking-[0.14em] text-foreground/45">Available</div>
          <div className="mt-1.5 flex items-center gap-2 text-[18px] font-medium text-foreground">
            {models.length ? available : '—'}
            {models.length > 0 && available > 0 && <CheckCircle2 className="size-3.5 text-emerald-500/70" />}
          </div>
        </div>
        <div className="rounded-xl border border-foreground/[0.06] bg-white px-4 py-3">
          <div className="text-[9.5px] uppercase tracking-[0.14em] text-foreground/45">Local / Cloud</div>
          <div className="mt-1.5 font-mono text-[14px] text-foreground/80">
            {models.length ? `${local} / ${cloud}` : '—'}
          </div>
        </div>
        <div className="rounded-xl border border-foreground/[0.06] bg-white px-4 py-3">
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
          description="Set OLLAMA_MODEL and GEMINI_API_KEY in the server environment, then refresh."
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
              <KeyRound className="size-3.5 text-brand/60" /> Credentials stay server-side
            </CardTitle>
            <CardDescription>
              The browser never receives provider API keys. The UI can only read whether a key is configured.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-2 text-[11.5px] leading-relaxed text-foreground/55">
            <div className="flex items-center justify-between gap-3 rounded-lg border border-foreground/[0.05] bg-white px-3 py-2">
              <span>Gemini key configured</span>
              <Badge variant={system?.gemini_configured ? 'success' : 'muted'}>
                {system ? (system.gemini_configured ? 'yes' : 'no') : '—'}
              </Badge>
            </div>
            <div className="flex items-center justify-between gap-3 rounded-lg border border-foreground/[0.05] bg-white px-3 py-2">
              <span>OpenAI-compatible key configured</span>
              <Badge variant={system?.openai_configured ? 'success' : 'muted'}>
                {system ? (system.openai_configured ? 'yes' : 'no') : '—'}
              </Badge>
            </div>
            <div className="flex items-center justify-between gap-3 rounded-lg border border-foreground/[0.05] bg-white px-3 py-2">
              <span>Cloud generation enabled</span>
              <Badge variant={system?.gemini_active || system?.openai_active ? 'success' : 'warning'}>
                {system ? (system.gemini_active || system.openai_active ? 'enabled' : 'disabled') : '—'}
              </Badge>
            </div>
            <div className="flex items-center justify-between gap-3 rounded-lg border border-foreground/[0.05] bg-white px-3 py-2">
              <span>Active cloud target</span>
              <Badge variant={system?.cloud_provider ? 'accent' : 'muted'}>
                {system ? (system.cloud_provider ? system.cloud_provider : 'none') : '—'}
              </Badge>
            </div>
            <div className="flex items-center justify-between gap-3 rounded-lg border border-foreground/[0.05] bg-white px-3 py-2">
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
              <span className="text-foreground/65">Gemini</span> is available only when a key exists, cloud routing is
              explicitly enabled, and model metadata is reachable. A key alone does not imply usable quota.
            </p>
            <p>
              <span className="text-foreground/65">OpenAI-compatible</span> targets follow the same rule and can point at
              any <span className="font-mono text-foreground/55">/chat/completions</span> endpoint via{' '}
              <span className="font-mono text-foreground/55">OPENAI_BASE_URL</span> — OpenAI, OpenRouter, Groq, DeepSeek,
              Together, or a local vLLM/LM Studio server.
            </p>
            <div className="flex items-start gap-2 rounded-lg border border-amber-500/15 bg-amber-500/[0.035] px-3 py-2 text-[10.5px] text-amber-200/60">
              <AlertTriangle className="mt-0.5 size-3 shrink-0" />
              A configured key can still be rejected by the provider (403, no credit, wrong model tag). RouteLLM keeps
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
          href={`${import.meta.env.VITE_API_BASE_URL ?? 'http://127.0.0.1:8000'}/docs`}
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
