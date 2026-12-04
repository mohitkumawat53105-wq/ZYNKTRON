import { useQuery } from '@tanstack/react-query'
import {
  ArrowRight,
  ArrowUpRight,
  Gauge,
  Layers,
  ShieldCheck,
  Sparkles,
  Timer,
  Zap,
} from 'lucide-react'
import { Link } from 'react-router-dom'
import { Area, AreaChart, CartesianGrid, Cell, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'

import { ChartTooltip, CHART_COLORS, CHART_GRID_STROKE } from '@/components/charts/chart-tooltip'
import { DistributionBars } from '@/components/charts/distribution-bars'
import { StatCard } from '@/components/common/stat-card'
import { EmptyState, ErrorState, LoadingState } from '@/components/common/states'
import { CategoryBadge, ProviderBadge, StatusDot } from '@/components/common/status'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { fetchAnalytics, fetchHistory, fetchModels, fetchSystemInfo } from '@/lib/api'
import {
  formatCompact,
  formatDateShort,
  formatMs,
  formatNumber,
  formatRatio,
  formatRelative,
  titleCase,
  truncate,
} from '@/lib/format'

const AXIS_TICK = { fontSize: 10, fill: 'rgba(0,0,0,0.35)' }

export function OverviewPage() {
  const analyticsQuery = useQuery({ queryKey: ['analytics', 14], queryFn: () => fetchAnalytics(14) })
  const historyQuery = useQuery({ queryKey: ['history', { limit: 6 }], queryFn: () => fetchHistory({ limit: 6 }) })
  const modelsQuery = useQuery({ queryKey: ['models'], queryFn: fetchModels })
  const systemQuery = useQuery({ queryKey: ['system-info'], queryFn: fetchSystemInfo })

  const analytics = analyticsQuery.data
  const models = modelsQuery.data?.models ?? []
  const system = systemQuery.data
  const recent = historyQuery.data?.records ?? []

  const chartData =
    analytics?.requests_by_day.slice(-14).map((day) => ({
      date: formatDateShort(day.date),
      success: day.success,
      failure: day.failure,
      total: day.total,
    })) ?? []

  const providerData = Object.entries(analytics?.requests_by_provider ?? {}).map(([name, value]) => ({
    name,
    value,
  }))
  const categoryData = Object.entries(analytics?.requests_by_category ?? {}).map(([label, value]) => ({
    label: titleCase(label),
    value,
  }))

  const isConnected = modelsQuery.isSuccess
  const isEmpty = analytics && analytics.total_requests === 0

  return (
    <div className="space-y-8">
      {/* Hero */}
      <section className="relative overflow-hidden rounded-[28px] border border-foreground/[0.06] bg-gradient-to-b from-brand/[0.06] via-brand/[0.015] to-transparent px-6 py-12 text-center shadow-card sm:py-16">
        <div className="dot-grid dot-grid-mask pointer-events-none absolute inset-0 opacity-40" />
        <div className="pointer-events-none absolute left-1/2 top-0 h-40 w-[560px] -translate-x-1/2 rounded-full bg-brand/[0.07] blur-[90px]" />

        <div className="relative">
          <span className="inline-flex items-center gap-2 rounded-full border border-foreground/[0.08] bg-white px-3 py-1 text-[10px] font-medium uppercase tracking-[0.2em] text-foreground/60 shadow-[0_1px_2px_rgba(0,0,0,0.04)]">
            <span className="size-1.5 animate-pulse-soft rounded-full bg-brand" />
            Local-first model routing
          </span>

          <h1 className="mx-auto mt-6 max-w-3xl text-balance text-[34px] font-medium leading-[1.04] tracking-[-0.05em] text-foreground sm:text-[44px] lg:text-[54px]">
            One endpoint.
            <br />
            <span className="text-foreground/50">The right model for every prompt.</span>
          </h1>

          <p className="mx-auto mt-5 max-w-xl text-[13px] leading-relaxed text-foreground/55 sm:text-[13.5px]">
            RouteLLM classifies each request, routes it to a local or cloud model, retries failures
            within a bounded fallback policy, and records honest telemetry for every call.
          </p>

          <div className="mt-8 flex flex-wrap items-center justify-center gap-2.5">
            <Button asChild variant="accent" size="lg">
              <Link to="/playground">
                <Sparkles className="size-4" />
                Open Playground
              </Link>
            </Button>
            <Button asChild variant="outline" size="lg">
              <Link to="/analytics">
                View Analytics <ArrowRight className="size-4" />
              </Link>
            </Button>
          </div>

          <div className="mt-8 flex flex-wrap items-center justify-center gap-x-5 gap-y-2">
            {modelsQuery.isLoading && <span className="text-[11px] text-foreground/45">Checking providers…</span>}
            {models.map((model) => (
              <span key={`${model.provider}-${model.model}`} className="inline-flex items-center gap-2 text-[11px] text-foreground/55">
                <StatusDot ok={model.available} />
                <span className="font-mono text-foreground/60">{model.model}</span>
                <span className="text-foreground/45">{model.available ? 'ready' : model.enabled ? 'unavailable' : 'disabled'}</span>
              </span>
            ))}
          </div>
        </div>
      </section>

      {analyticsQuery.isError && (
        <ErrorState
          message={analyticsQuery.error instanceof Error ? analyticsQuery.error.message : 'Unknown error'}
          onRetry={() => analyticsQuery.refetch()}
        />
      )}

      {analyticsQuery.isLoading && <LoadingState label="Loading live telemetry" />}

      {analytics && (
        <>
          <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
            <StatCard
              label="Total requests"
              value={formatNumber(analytics.total_requests)}
              hint={`${formatNumber(analytics.successful_requests)} success · ${formatNumber(analytics.failed_requests)} failed`}
              icon={Layers}
            />
            <StatCard
              label="Success rate"
              value={formatRatio(analytics.success_rate)}
              hint={
                analytics.last_request_at
                  ? `Last request ${formatRelative(analytics.last_request_at)}`
                  : 'No requests recorded yet'
              }
              icon={ShieldCheck}
              accent={analytics.total_requests > 0 && analytics.success_rate >= 0.95}
            />
            <StatCard
              label="P50 latency"
              value={formatMs(analytics.latency_p50_ms)}
              hint={`P90 ${formatMs(analytics.latency_p90_ms)} · P95 ${formatMs(analytics.latency_p95_ms)}`}
              icon={Timer}
            />
            <StatCard
              label="Fallback rate"
              value={formatRatio(analytics.fallback_rate)}
              hint={`${formatNumber(analytics.fallback_count)} fallbacks · ${formatCompact(
                analytics.total_input_tokens + analytics.total_output_tokens,
              )} tokens`}
              icon={Zap}
            />
          </div>

          {isEmpty ? (
            <EmptyState
              icon={Gauge}
              title="No requests recorded yet"
              description="Analytics populate as soon as the router handles a prompt. Every chart on this page reads from the SQLite request store."
              action={
                <Button asChild variant="accent">
                  <Link to="/playground">
                    Send the first prompt <ArrowRight className="size-4" />
                  </Link>
                </Button>
              }
            />
          ) : (
            <>
              <div className="grid gap-4 md:grid-cols-3">
                <Card className="md:col-span-2">
                  <CardHeader className="flex-row items-start justify-between">
                    <div>
                      <CardTitle>Requests over time</CardTitle>
                      <CardDescription>Daily volume for the last 14 days.</CardDescription>
                    </div>
                    <Badge variant="muted">14 days</Badge>
                  </CardHeader>
                  <CardContent className="pt-4">
                    <div className="h-[240px] w-full">
                      <ResponsiveContainer width="100%" height="100%">
                        <AreaChart data={chartData} margin={{ top: 4, right: 4, left: -18, bottom: 0 }}>
                          <defs>
                            <linearGradient id="successFill" x1="0" y1="0" x2="0" y2="1">
                              <stop offset="0%" stopColor="#314C3B" stopOpacity={0.28} />
                              <stop offset="100%" stopColor="#314C3B" stopOpacity={0} />
                            </linearGradient>
                            <linearGradient id="failureFill" x1="0" y1="0" x2="0" y2="1">
                              <stop offset="0%" stopColor="#ef4444" stopOpacity={0.22} />
                              <stop offset="100%" stopColor="#ef4444" stopOpacity={0} />
                            </linearGradient>
                          </defs>
                          <CartesianGrid strokeDasharray="3 3" stroke={CHART_GRID_STROKE} vertical={false} />
                          <XAxis
                            dataKey="date"
                            tickLine={false}
                            axisLine={false}
                            tick={AXIS_TICK}
                            minTickGap={28}
                          />
                          <YAxis tickLine={false} axisLine={false} tick={AXIS_TICK} allowDecimals={false} />
                          <Tooltip content={<ChartTooltip />} cursor={{ stroke: 'rgba(0,0,0,0.08)' }} />
                          <Area
                            type="monotone"
                            dataKey="success"
                            name="Success"
                            stroke="#314C3B"
                            strokeWidth={1.6}
                            fill="url(#successFill)"
                          />
                          <Area
                            type="monotone"
                            dataKey="failure"
                            name="Failure"
                            stroke="#ef4444"
                            strokeWidth={1.4}
                            fill="url(#failureFill)"
                          />
                        </AreaChart>
                      </ResponsiveContainer>
                    </div>
                  </CardContent>
                </Card>

                <Card>
                  <CardHeader>
                    <CardTitle>Provider share</CardTitle>
                    <CardDescription>Final target after fallback resolution.</CardDescription>
                  </CardHeader>
                  <CardContent className="pt-2">
                    {providerData.length ? (
                      <>
                        <div className="relative mx-auto h-[168px] w-full max-w-[240px]">
                          <ResponsiveContainer width="100%" height="100%">
                            <PieChart>
                              <Pie
                                data={providerData}
                                dataKey="value"
                                nameKey="name"
                                innerRadius={54}
                                outerRadius={74}
                                paddingAngle={3}
                                stroke="none"
                              >
                                {providerData.map((entry, index) => (
                                  <Cell key={entry.name} fill={CHART_COLORS[index % CHART_COLORS.length]} />
                                ))}
                              </Pie>
                              <Tooltip content={<ChartTooltip formatter={(value) => formatNumber(Number(value))} />} />
                            </PieChart>
                          </ResponsiveContainer>
                          <div className="pointer-events-none absolute inset-0 flex flex-col items-center justify-center">
                            <span className="text-[20px] font-medium tracking-tight text-foreground">
                              {formatNumber(analytics.total_requests)}
                            </span>
                            <span className="text-[9.5px] uppercase tracking-[0.16em] text-foreground/45">requests</span>
                          </div>
                        </div>
                        <div className="mt-2 space-y-2">
                          {providerData.map((entry, index) => (
                            <div key={entry.name} className="flex items-center justify-between text-[11.5px]">
                              <span className="flex items-center gap-2 text-foreground/55">
                                <span
                                  className="size-1.5 rounded-full"
                                  style={{ background: CHART_COLORS[index % CHART_COLORS.length] }}
                                />
                                {titleCase(entry.name)}
                              </span>
                              <span className="font-mono text-[10.5px] text-foreground/50">{formatNumber(entry.value)}</span>
                            </div>
                          ))}
                        </div>
                      </>
                    ) : (
                      <p className="py-10 text-center text-[11.5px] text-foreground/45">No provider data yet</p>
                    )}
                  </CardContent>
                </Card>
              </div>

              <div className="grid gap-4 md:grid-cols-3">
                <Card>
                  <CardHeader>
                    <CardTitle>Category mix</CardTitle>
                    <CardDescription>Classifier output distribution.</CardDescription>
                  </CardHeader>
                  <CardContent>
                    <DistributionBars data={categoryData} />
                  </CardContent>
                </Card>

                <Card className="md:col-span-2">
                  <CardHeader className="flex-row items-start justify-between">
                    <div>
                      <CardTitle>Recent activity</CardTitle>
                      <CardDescription>Latest routed requests, newest first.</CardDescription>
                    </div>
                    <Button asChild variant="ghost" size="sm">
                      <Link to="/history">
                        All history <ArrowUpRight className="size-3.5" />
                      </Link>
                    </Button>
                  </CardHeader>
                  <CardContent className="px-0 pb-2 pt-3">
                    {recent.length ? (
                      <div className="divide-y divide-white/[0.05]">
                        {recent.map((record) => (
                          <div
                            key={record.id}
                            className="grid grid-cols-[auto_1fr_auto] items-center gap-3 px-5 py-2.5 transition-colors hover:bg-foreground/[0.02] sm:grid-cols-[auto_1fr_auto_auto_auto]"
                          >
                            <StatusDot ok={record.status === 'success'} />
                            <div className="min-w-0">
                              <div className="truncate text-[12px] text-foreground/70">
                                {record.prompt ? truncate(record.prompt, 70) : (
                                  <span className="font-mono text-foreground/50">{record.id.slice(0, 8)}</span>
                                )}
                              </div>
                              <div className="mt-0.5 flex items-center gap-2 text-[10px] text-foreground/45">
                                <CategoryBadge category={record.category} />
                                <span className="hidden sm:inline">{titleCase(record.routing_mode)}</span>
                              </div>
                            </div>
                            <div className="hidden sm:block">
                              <ProviderBadge provider={record.final_provider} model={record.final_model} />
                            </div>
                            <div className="text-right font-mono text-[10.5px] text-foreground/55">
                              {formatMs(record.latency_ms)}
                            </div>
                            <div className="hidden text-right text-[10.5px] text-foreground/45 sm:block">
                              {formatRelative(record.created_at)}
                            </div>
                          </div>
                        ))}
                      </div>
                    ) : (
                      <div className="px-5 py-8 text-center text-[11.5px] text-foreground/45">No requests yet.</div>
                    )}
                  </CardContent>
                </Card>
              </div>
            </>
          )}
        </>
      )}

      {/* Runtime strip */}
      {system && (
        <div className="grid gap-3 sm:grid-cols-3">
          <div className="flex items-start gap-3 rounded-xl border border-foreground/[0.06] bg-white p-4">
            <Gauge className="mt-0.5 size-4 shrink-0 text-brand/60" />
            <div>
              <div className="text-[11.5px] font-medium text-foreground/70">Context window</div>
              <div className="mt-1 text-[11px] leading-relaxed text-foreground/50">
                Ollama is constrained to{' '}
                <span className="font-mono text-foreground/55">{formatNumber(system.ollama_num_ctx)}</span> tokens
                to keep the local GPU usable.
              </div>
            </div>
          </div>
          <div className="flex items-start gap-3 rounded-xl border border-foreground/[0.06] bg-white p-4">
            <Layers className="mt-0.5 size-4 shrink-0 text-sky-600/60" />
            <div>
              <div className="text-[11.5px] font-medium text-foreground/70">Cloud routing</div>
              <div className="mt-1 text-[11px] leading-relaxed text-foreground/50">
                {system.cloud_provider
                  ? `Active target: ${system.cloud_provider}`
                  : `Gemini key ${system.gemini_configured ? 'configured' : 'missing'} · OpenAI-compatible key ${
                      system.openai_configured ? 'configured' : 'missing'
                    }`}
                {' · cloud '}
                <span className="font-mono text-foreground/55">
                  {system.cloud_provider ? 'enabled' : 'disabled'}
                </span>
                . Failures never silently reroute into an unusable provider.
              </div>
            </div>
          </div>
          <div className="flex items-start gap-3 rounded-xl border border-foreground/[0.06] bg-white p-4">
            <Sparkles className="mt-0.5 size-4 shrink-0 text-violet-600/60" />
            <div>
              <div className="text-[11.5px] font-medium text-foreground/70">Classifier</div>
              <div className="mt-1 text-[11px] leading-relaxed text-foreground/50">
                Active policy: <span className="font-mono text-foreground/55">{system.default_classifier}</span>.
                Explore the benchmark provenance on the Experiments page.
              </div>
            </div>
          </div>
        </div>
      )}

      <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-foreground/[0.06] bg-white px-4 py-3 shadow-card">
        <div className="flex items-center gap-2 text-[11.5px] text-foreground/50">
          <StatusDot ok={isConnected} />
          {isConnected ? 'Provider registry reachable' : 'Checking the provider registry…'}
        </div>
        <div className="flex items-center gap-3">
          <Button asChild variant="ghost" size="sm">
            <Link to="/models">
              Model registry <ArrowRight className="size-3.5" />
            </Link>
          </Button>
          <Button asChild variant="ghost" size="sm">
            <Link to="/architecture">
              Architecture <ArrowRight className="size-3.5" />
            </Link>
          </Button>
        </div>
      </div>

      <div className="text-center text-[10px] text-foreground/40">
        Showing {analytics?.days ?? 14}-day window · {formatNumber(analytics?.total_requests ?? 0)} recorded requests
      </div>
    </div>
  )
}
