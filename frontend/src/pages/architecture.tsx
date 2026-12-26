import { useQuery } from '@tanstack/react-query'
import {
  ArrowRight,
  BrainCircuit,
  Cloud,
  Database,
  ExternalLink,
  GitBranch,
  Globe,
  HardDrive,
  Lock,
  MonitorSmartphone,
  Server,
  ShieldCheck,
  TriangleAlert,
  Workflow,
} from 'lucide-react'

import { PageHeader } from '@/components/common/page-header'
import { ErrorState, LoadingState } from '@/components/common/states'
import { StatusDot } from '@/components/common/status'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { API_BASE_URL, API_ORIGIN, fetchModels, fetchSystemInfo } from '@/lib/api'
import { cloudEndpointLabel, formatNumber, providerLabel } from '@/lib/format'
import { cn } from '@/lib/utils'

const STAGES = [
  {
    icon: MonitorSmartphone,
    title: 'Client',
    description: 'React playground sends JSON to POST /route. Validation is enforced again server-side.',
  },
  {
    icon: ShieldCheck,
    title: 'Validation',
    description: 'Pydantic bounds the prompt length, token budget, temperature, and top-p before routing.',
  },
  {
    icon: BrainCircuit,
    title: 'Classifier',
    description: 'Rule-based or ML classifier assigns a task category and records its rationale.',
  },
  {
    icon: GitBranch,
    title: 'Routing policy',
    description:
      'Auto mode scores active cloud targets on capability, cost, latency, availability, and expected quality, with one distinct fallback. Manual mode overrides it.',
  },
  {
    icon: Workflow,
    title: 'Execution',
    description: 'The provider adapter generates a response. Eligible failures get at most one fallback attempt.',
  },
  {
    icon: Database,
    title: 'Telemetry',
    description: 'Metadata, tokens, latency, and status are written to SQLite and served by the analytics API.',
  },
]

const FALLBACK_ELIGIBLE = ['ProviderUnavailable', 'ProviderTimeout', 'ProviderRateLimited']
const FALLBACK_INELIGIBLE = ['ProviderAuthenticationError', 'ProviderBadRequest']

export function ArchitecturePage() {
  const systemQuery = useQuery({ queryKey: ['system-info'], queryFn: fetchSystemInfo })
  const modelsQuery = useQuery({ queryKey: ['models'], queryFn: fetchModels })

  const system = systemQuery.data
  const models = modelsQuery.data?.models ?? []

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="System design"
        title="Architecture"
        description="How a request moves through ZYNKTRON, which failures are retried, and what the running configuration actually is."
        actions={
          <Button asChild variant="outline" size="sm">
            <a href={`${API_BASE_URL}/docs`} target="_blank" rel="noreferrer">
              OpenAPI <ExternalLink className="size-3.5" />
            </a>
          </Button>
        }
      />

      {systemQuery.isError && (
        <ErrorState
          message={systemQuery.error instanceof Error ? systemQuery.error.message : 'Unknown error'}
          onRetry={() => systemQuery.refetch()}
        />
      )}
      {systemQuery.isLoading && <LoadingState label="Reading runtime configuration" />}

      <Card>
        <CardHeader>
          <CardTitle>Request lifecycle</CardTitle>
          <CardDescription>One synchronous pipeline from browser to provider and back to SQLite.</CardDescription>
        </CardHeader>
        <CardContent>
          <div className="grid gap-2 md:grid-cols-3 xl:grid-cols-6">
            {STAGES.map((stage, index) => (
              <div key={stage.title} className="relative">
                <div className="h-full rounded-xl border border-foreground/[0.07] bg-card p-3.5 transition-colors hover:border-foreground/[0.12]">
                  <div className="flex items-center justify-between">
                    <div className="flex size-8 items-center justify-center rounded-lg border border-foreground/[0.07] bg-card">
                      <stage.icon className="size-4 text-brand/70" />
                    </div>
                    <span className="font-mono text-[9.5px] text-foreground/40">0{index + 1}</span>
                  </div>
                  <div className="mt-3 text-[11.5px] font-medium text-foreground/75">{stage.title}</div>
                  <p className="mt-1 text-[10px] leading-relaxed text-foreground/45">{stage.description}</p>
                </div>
                {index < STAGES.length - 1 && (
                  <ArrowRight className="absolute -right-[7px] top-1/2 hidden size-3 -translate-y-1/2 text-foreground/40 xl:block" />
                )}
              </div>
            ))}
          </div>
        </CardContent>
      </Card>

      <div className="grid gap-3 md:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Server className="size-3.5 text-foreground/45" /> Provider adapters
            </CardTitle>
            <CardDescription>Actual targets reported by GET /models.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-2">
            {modelsQuery.isLoading &&
              [0, 1].map((index) => (
                <div
                  key={`model-skeleton-${index}`}
                  className="h-[62px] animate-pulse rounded-xl border border-foreground/[0.05] bg-card"
                />
              ))}
            {modelsQuery.isError && (
              <div className="rounded-xl border border-red-500/15 bg-red-400/[0.035] px-3.5 py-3 text-[10.5px] leading-relaxed text-foreground/55">
                Could not read provider targets. Check that the API is reachable, then refresh this page.
              </div>
            )}
            {models.map((model) => {
              const endpoint =
                model.provider === 'openai'
                  ? cloudEndpointLabel(model.base_url)
                  : providerLabel(model.provider)
              return (
                <div
                  key={`${model.provider}-${model.model}`}
                  className="flex items-start justify-between gap-3 rounded-xl border border-foreground/[0.06] bg-card px-3.5 py-3"
                >
                  <div className="flex min-w-0 items-start gap-2.5">
                    <div className="mt-0.5 flex size-7 shrink-0 items-center justify-center rounded-lg border border-foreground/[0.07] bg-card">
                      <Cloud className="size-3.5 text-sand/70" />
                    </div>
                    <div className="min-w-0">
                      <div className="flex flex-wrap items-center gap-1.5">
                        <span className="truncate font-mono text-[11px] text-foreground/70">{model.model}</span>
                        {model.tier && (
                          <Badge variant="muted" className="px-1.5 py-0 text-[9px]">
                            {model.tier}
                          </Badge>
                        )}
                      </div>
                      <div className="mt-0.5 text-[10px] text-foreground/45">
                        {endpoint} · {providerLabel(model.provider)} · {model.kind} · role {model.role}
                      </div>
                      {model.detail && (
                        <div className="mt-1 line-clamp-2 text-[9.5px] leading-relaxed text-foreground/45">{model.detail}</div>
                      )}
                    </div>
                  </div>
                  <span className="mt-1 flex shrink-0 items-center gap-1.5 text-[9.5px] text-foreground/50">
                    <StatusDot ok={model.available} />
                    {model.available ? 'ready' : model.enabled ? 'down' : 'off'}
                  </span>
                </div>
              )
            })}
            {!modelsQuery.isLoading && !modelsQuery.isError && models.length === 0 && (
              <p className="py-4 text-center text-[11px] text-foreground/45">No provider targets configured.</p>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Workflow className="size-3.5 text-foreground/45" /> Fallback policy
            </CardTitle>
            <CardDescription>Bounded to one retry, and only for transient failures.</CardDescription>
          </CardHeader>
          <CardContent className="grid gap-2 sm:grid-cols-2">
            <div className="rounded-xl border border-emerald-500/12 bg-emerald-400/[0.025] p-3">
              <div className="text-[9.5px] uppercase tracking-[0.14em] text-emerald-400/60">Eligible for retry</div>
              <ul className="mt-2 space-y-1.5">
                {FALLBACK_ELIGIBLE.map((type) => (
                  <li key={type} className="font-mono text-[9.5px] text-foreground/55">
                    {type}
                  </li>
                ))}
              </ul>
            </div>
            <div className="rounded-xl border border-red-500/12 bg-red-400/[0.025] p-3">
              <div className="text-[9.5px] uppercase tracking-[0.14em] text-red-400/60">Never retried</div>
              <ul className="mt-2 space-y-1.5">
                {FALLBACK_INELIGIBLE.map((type) => (
                  <li key={type} className="font-mono text-[9.5px] text-foreground/55">
                    {type}
                  </li>
                ))}
              </ul>
            </div>
            <div className="sm:col-span-2 rounded-lg border border-foreground/[0.05] bg-card px-3 py-2.5 text-[10px] leading-relaxed text-foreground/45">
              A fallback runs only when <span className="font-mono text-foreground/50">allow_fallback</span> is true and the
              fallback target differs from the primary. Retries are strictly capped at one attempt, so a failing
              chain cannot loop.
            </div>
          </CardContent>
        </Card>
      </div>

      {system && (
        <div className="grid gap-3 md:grid-cols-2">
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <HardDrive className="size-3.5 text-foreground/45" /> Runtime configuration
              </CardTitle>
              <CardDescription>Safe values from GET /system/info. No secrets are returned.</CardDescription>
            </CardHeader>
            <CardContent className="grid gap-x-5 gap-y-2 sm:grid-cols-2">
              {[
                ['Version', system.version],
                ['API bind', `${system.api_host}:${system.api_port}`],
                ['Timeout', `${system.request_timeout_seconds}s`],
                ['Max prompt', `${formatNumber(system.max_prompt_length)} chars`],
                ['Classifier', system.default_classifier],
                [
                  'Active providers',
                  system.active_providers.length ? system.active_providers.join(', ') : 'none',
                ],
                ['Providers configured', String(system.providers.length)],
                ['Temperature default', String(system.default_temperature)],
                ['Top-P default', String(system.default_top_p)],
                ['Max output', formatNumber(system.max_output_tokens)],
                ['Analytics window', `${system.analytics_default_days} days`],
              ].map(([label, value]) => (
                <div key={label} className="flex items-center justify-between gap-3 border-b border-foreground/[0.04] py-1.5 text-[10.5px]">
                  <span className="text-foreground/45">{label}</span>
                  <span className="truncate font-mono text-foreground/55">{value}</span>
                </div>
              ))}
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <Lock className="size-3.5 text-foreground/45" /> Data and secrets
              </CardTitle>
              <CardDescription>Privacy defaults and credential boundaries.</CardDescription>
            </CardHeader>
            <CardContent className="space-y-2">
              <div className="flex items-center justify-between gap-3 rounded-lg border border-foreground/[0.05] bg-card px-3 py-2.5 text-[11px]">
                <span className="flex items-center gap-2 text-foreground/55">
                  <Database className="size-3.5 text-foreground/45" /> Prompt storage
                </span>
                <Badge variant={system.store_prompts ? 'warning' : 'success'}>
                  {system.store_prompts ? 'enabled' : 'disabled'}
                </Badge>
              </div>
              <div className="flex items-center justify-between gap-3 rounded-lg border border-foreground/[0.05] bg-card px-3 py-2.5 text-[11px]">
                <span className="flex items-center gap-2 text-foreground/55">
                  <Database className="size-3.5 text-foreground/45" /> SQLite request log
                </span>
                <Badge variant="muted">{system.database_path_configured ? 'configured' : 'unknown'}</Badge>
              </div>
              {system.providers.map((provider) => (
                <div
                  key={provider.provider}
                  className="flex items-center justify-between gap-3 rounded-lg border border-foreground/[0.05] bg-card px-3 py-2.5 text-[11px]"
                >
                  <span className="flex min-w-0 items-center gap-2 text-foreground/55">
                    <Globe className="size-3.5 shrink-0 text-foreground/45" />
                    <span className="min-w-0">
                      <span className="block truncate">{cloudEndpointLabel(provider.base_url)}</span>
                      <span className="block truncate font-mono text-[9px] text-foreground/35">
                        {provider.provider} · {provider.credential_env} · {provider.enabled_env}
                      </span>
                    </span>
                  </span>
                  <span className="flex shrink-0 flex-wrap items-center justify-end gap-1.5">
                    <Badge variant={provider.configured ? 'success' : 'muted'}>
                      {provider.configured ? 'key set' : 'no key'}
                    </Badge>
                    <Badge variant={provider.active ? 'accent' : provider.enabled ? 'warning' : 'muted'}>
                      {provider.active ? 'active' : provider.enabled ? 'enabled · no key' : 'disabled'}
                    </Badge>
                  </span>
                </div>
              ))}
              <div className="flex items-start gap-2 rounded-lg border border-foreground/[0.05] bg-card px-3 py-2.5 text-[10px] leading-relaxed text-foreground/45">
                <TriangleAlert className="mt-0.5 size-3 shrink-0 text-amber-400/50" />
                Provider keys are read only by the backend. The React bundle uses {API_ORIGIN} and never sees
                credentials.
              </div>
              {!system.distinct_fallback_configured && (
                <div className="flex items-start gap-2 rounded-lg border border-amber-500/12 bg-amber-400/[0.025] px-3 py-2.5 text-[10px] leading-relaxed text-amber-100/45">
                  <TriangleAlert className="mt-0.5 size-3 shrink-0" />
                  No second distinct target is currently active. Fallback is configured but cannot rescue a
                  provider outage until another target or provider is enabled.
                </div>
              )}
            </CardContent>
          </Card>
        </div>
      )}

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <GitBranch className="size-3.5 text-foreground/45" /> API surface
          </CardTitle>
          <CardDescription>The endpoints this dashboard consumes, all served by the same FastAPI app.</CardDescription>
        </CardHeader>
        <CardContent className="px-0 pt-3">
          <div className="overflow-x-auto">
            <table className="w-full min-w-[560px] text-left">
              <thead>
                <tr className="border-b border-foreground/[0.05] text-[9.5px] uppercase tracking-[0.14em] text-foreground/45">
                  <th className="px-5 py-2 font-medium">Method</th>
                  <th className="px-3 py-2 font-medium">Path</th>
                  <th className="px-5 py-2 font-medium">Purpose</th>
                </tr>
              </thead>
              <tbody>
                {[
                  ['POST', '/route', 'Classify, route, generate, log, and return a full trace.'],
                  ['GET', '/models', 'Configured cloud targets with live one-token chat-probe availability.'],
                  ['POST', '/models/discover', 'Read one provider catalog with a caller-supplied key (never stored).'],
                  ['GET', '/system/info', 'Safe runtime configuration for the UI.'],
                  ['GET', '/history', 'Paginated request metadata with filters and search.'],
                  ['GET', '/analytics', 'Aggregates, latency percentiles, and daily series.'],
                  ['GET', '/experiments', 'On-disk benchmark reports with provenance.'],
                  ['GET', '/health', 'Liveness probe.'],
                ].map(([method, path, purpose]) => (
                  <tr key={path} className="border-b border-foreground/[0.04] text-[11px] last:border-0">
                    <td className="px-5 py-2.5">
                      <span
                        className={cn(
                          'inline-flex rounded-md border px-1.5 py-0.5 font-mono text-[9px]',
                          method === 'POST'
                            ? 'border-brand/20 bg-brand/[0.07] text-brand/85'
                            : 'border-foreground/10 bg-card text-foreground/55',
                        )}
                      >
                        {method}
                      </span>
                    </td>
                    <td className="px-3 py-2.5 font-mono text-[10.5px] text-foreground/60">{path}</td>
                    <td className="px-5 py-2.5 text-[10.5px] text-foreground/50">{purpose}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </CardContent>
      </Card>

      <div className="flex flex-wrap items-center justify-center gap-3 text-[10px] text-foreground/45">
        <span className="flex items-center gap-1.5">
          <Lock className="size-3" /> keys stay server-side
        </span>
        <span className="size-0.5 rounded-full bg-foreground/20" />
        <span>metadata-only observability when prompt storage is off</span>
        <span className="size-0.5 rounded-full bg-foreground/20" />
        <a
          href={`${API_BASE_URL}/redoc`}
          target="_blank"
          rel="noreferrer"
          className="text-foreground/55 underline-offset-4 hover:text-foreground hover:underline"
        >
          ReDoc reference
        </a>
      </div>
    </div>
  )
}
