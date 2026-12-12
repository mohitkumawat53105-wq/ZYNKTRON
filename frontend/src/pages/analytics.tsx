import { useQuery } from '@tanstack/react-query'
import {
  Activity,
  BarChart3,
  Clock,
  Coins,
  Gauge,
  GitBranch,
  RefreshCw,
  ShieldCheck,
  Timer,
  TrendingDown,
  TriangleAlert,
  Zap,
} from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import {
  Bar,
  CartesianGrid,
  Cell,
  ComposedChart,
  Line,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'

import { ChartTooltip, CHART_AXIS_TICK, CHART_COLORS, CHART_GRID_STROKE } from '@/components/charts/chart-tooltip'
import { DistributionBars } from '@/components/charts/distribution-bars'
import { PageHeader } from '@/components/common/page-header'
import { StatCard } from '@/components/common/stat-card'
import { EmptyState, ErrorState, LoadingState } from '@/components/common/states'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Tabs, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { fetchAnalytics } from '@/lib/api'
import {
  formatCompact,
  formatDateShort,
  formatMs,
  formatNumber,
  formatRatio,
  formatRelative,
  formatUsd,
  providerLabel,
  titleCase,
} from '@/lib/format'

const AXIS_TICK = CHART_AXIS_TICK

export function AnalyticsPage() {
  const [days, setDays] = useState(30)
  const analyticsQuery = useQuery({ queryKey: ['analytics', days], queryFn: () => fetchAnalytics(days) })
  const analytics = analyticsQuery.data

  const chartData =
    analytics?.requests_by_day.map((day) => ({
      date: formatDateShort(day.date),
      success: day.success,
      failure: day.failure,
      latency: day.average_latency_ms,
    })) ?? []

  const categoryData = Object.entries(analytics?.requests_by_category ?? {}).map(([label, value]) => ({
    label: titleCase(label),
    value,
  }))

  const providerData = Object.entries(analytics?.requests_by_provider ?? {}).map(([name, value]) => ({
    name,
    value,
  }))

  const modelLatency = Object.entries(analytics?.latency_by_model ?? {})
    .map(([model, summary]) => ({ model, ...summary }))
    .sort((a, b) => b.p90_ms - a.p90_ms)

  const spendByModel = Object.entries(analytics?.spend_by_model ?? {})
    .map(([model, usd]) => ({ model, usd }))
    .sort((a, b) => b.usd - a.usd)
  const maxSpend = spendByModel.length ? spendByModel[0].usd : 0

  const isEmpty = analytics && analytics.total_requests === 0
  const autoCount = analytics?.auto_vs_manual.auto ?? 0
  const manualCount = analytics?.auto_vs_manual.manual ?? 0
  const hasSpend = analytics !== undefined && analytics.actual_spend_usd !== null

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Observability"
        title="Observability Analytics"
        description="Aggregated from the SQLite request log. Latency percentiles use successful requests only, so provider failures cannot flatter the numbers."
        actions={
          <div className="flex items-center gap-2">
            <Tabs value={String(days)} onValueChange={(next) => setDays(Number(next))}>
              <TabsList>
                <TabsTrigger value="7">7d</TabsTrigger>
                <TabsTrigger value="30">30d</TabsTrigger>
                <TabsTrigger value="90">90d</TabsTrigger>
              </TabsList>
            </Tabs>
            <Button
              variant="outline"
              size="icon-sm"
              onClick={() => analyticsQuery.refetch()}
              disabled={analyticsQuery.isFetching}
              aria-label="Refresh analytics"
            >
              <RefreshCw className={analyticsQuery.isFetching ? 'size-3.5 animate-spin' : 'size-3.5'} />
            </Button>
          </div>
        }
      />

      {analyticsQuery.isLoading && <LoadingState label="Aggregating request telemetry" />}
      {analyticsQuery.isError && (
        <ErrorState
          message={analyticsQuery.error instanceof Error ? analyticsQuery.error.message : 'Unknown error'}
          onRetry={() => analyticsQuery.refetch()}
        />
      )}

      {analytics && (
        <>
          <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
            <StatCard
              label="Requests"
              value={formatNumber(analytics.total_requests)}
              hint={`${formatNumber(autoCount)} auto · ${formatNumber(manualCount)} manual`}
              icon={Activity}
            />
            <StatCard
              label="Success rate"
              value={formatRatio(analytics.success_rate)}
              hint={`${formatNumber(analytics.successful_requests)} success · ${formatNumber(analytics.failed_requests)} failed`}
              icon={ShieldCheck}
              accent={analytics.total_requests > 0 && analytics.success_rate >= 0.95}
            />
            <StatCard
              label="P95 latency"
              value={formatMs(analytics.latency_p95_ms)}
              hint={`P50 ${formatMs(analytics.latency_p50_ms)} · mean ${formatMs(analytics.average_latency_ms)}`}
              icon={Timer}
            />
            <StatCard
              label="Fallback rate"
              value={formatRatio(analytics.fallback_rate)}
              hint={`${formatNumber(analytics.fallback_count)} fallback attempts`}
              icon={Zap}
            />
          </div>

          <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
            <StatCard
              label="Actual spend"
              value={hasSpend ? formatUsd(analytics.actual_spend_usd) : '—'}
              hint={
                analytics.pricing_complete
                  ? `${formatNumber(analytics.unpriced_requests)} unpriced · list prices`
                  : `${formatNumber(analytics.unpriced_requests)} rows unpriced · partial`
              }
              icon={Coins}
            />
            <StatCard
              label="Cost savings"
              value={
                analytics.savings_usd !== null && analytics.savings_usd !== undefined
                  ? formatUsd(analytics.savings_usd)
                  : '—'
              }
              hint={
                analytics.savings_pct !== null && analytics.savings_pct !== undefined
                  ? `${formatRatio(analytics.savings_pct)} vs always-strong baseline`
                  : 'needs priced baseline traffic'
              }
              icon={TrendingDown}
              accent={
                analytics.savings_usd !== null &&
                analytics.savings_usd !== undefined &&
                analytics.savings_usd > 0
              }
            />
            <StatCard
              label="Router overhead"
              value={
                analytics.router_avg_overhead_ms !== null && analytics.router_avg_overhead_ms !== undefined
                  ? formatMs(analytics.router_avg_overhead_ms)
                  : '—'
              }
              hint="classify + decide, measured per request"
              icon={Timer}
            />
            <StatCard
              label="Escalation rate"
              value={formatRatio(analytics.escalation_rate)}
              hint={`${formatNumber(analytics.escalation_count)} quality-gate retries`}
              icon={GitBranch}
            />
          </div>

          {isEmpty ? (
            <EmptyState
              icon={BarChart3}
              title="No telemetry in this window"
              description="Analytics are derived entirely from recorded requests. Send a prompt through the playground to populate this view."
              action={
                <Button asChild variant="accent">
                  <Link to="/playground">Open Playground</Link>
                </Button>
              }
            />
          ) : (
            <>
              <div className="grid gap-3 md:grid-cols-3">
                <Card className="md:col-span-2">
                  <CardHeader className="flex-row items-start justify-between">
                    <div>
                      <CardTitle>Volume and latency</CardTitle>
                      <CardDescription>Daily success / failure volume against average latency.</CardDescription>
                    </div>
                    <div className="hidden items-center gap-3 text-[10px] text-foreground/50 sm:flex">
                      <span className="flex items-center gap-1.5">
                        <span className="size-1.5 rounded-full bg-brand" /> success
                      </span>
                      <span className="flex items-center gap-1.5">
                        <span className="size-1.5 rounded-full bg-red-400" /> failure
                      </span>
                      <span className="flex items-center gap-1.5">
                        <span className="size-1.5 rounded-full bg-[#A3B18A]" /> latency
                      </span>
                    </div>
                  </CardHeader>
                  <CardContent className="pt-4">
                    <div className="h-[280px] w-full">
                      <ResponsiveContainer width="100%" height="100%">
                        <ComposedChart data={chartData} margin={{ top: 4, right: -6, left: -22, bottom: 0 }}>
                          <CartesianGrid strokeDasharray="3 3" stroke={CHART_GRID_STROKE} vertical={false} />
                          <XAxis
                            dataKey="date"
                            tickLine={false}
                            axisLine={false}
                            tick={AXIS_TICK}
                            minTickGap={24}
                          />
                          <YAxis yAxisId="left" tickLine={false} axisLine={false} tick={AXIS_TICK} allowDecimals={false} />
                          <YAxis
                            yAxisId="right"
                            orientation="right"
                            tickLine={false}
                            axisLine={false}
                            tick={AXIS_TICK}
                            tickFormatter={(value: number) => `${Math.round(value / 1000)}s`}
                          />
                          <Tooltip
                            content={
                              <ChartTooltip
                                formatter={(value, name) =>
                                  name === 'Avg latency' ? formatMs(Number(value)) : formatNumber(Number(value))
                                }
                              />
                            }
                            cursor={{ fill: 'rgba(160,163,145,0.06)' }}
                          />
                          <Bar
                            yAxisId="left"
                            dataKey="success"
                            name="Success"
                            stackId="requests"
                            fill="#D6F35C"
                            fillOpacity={0.8}
                            radius={[0, 0, 0, 0]}
                            maxBarSize={26}
                          />
                          <Bar
                            yAxisId="left"
                            dataKey="failure"
                            name="Failure"
                            stackId="requests"
                            fill="#E0715A"
                            fillOpacity={0.75}
                            radius={[3, 3, 0, 0]}
                            maxBarSize={26}
                          />
                          <Line
                            yAxisId="right"
                            type="monotone"
                            dataKey="latency"
                            name="Avg latency"
                            stroke="#A3B18A"
                            strokeWidth={1.5}
                            dot={false}
                            connectNulls
                          />
                        </ComposedChart>
                      </ResponsiveContainer>
                    </div>
                  </CardContent>
                </Card>

                <Card>
                  <CardHeader>
                    <CardTitle>Provider share</CardTitle>
                    <CardDescription>Resolved final provider per request.</CardDescription>
                  </CardHeader>
                  <CardContent>
                    {providerData.length ? (
                      <>
                        <div className="relative mx-auto h-[170px] w-full max-w-[240px]">
                          <ResponsiveContainer width="100%" height="100%">
                            <PieChart>
                              <Pie
                                data={providerData}
                                dataKey="value"
                                nameKey="name"
                                innerRadius={52}
                                outerRadius={72}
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
                            <span className="text-[19px] font-medium text-foreground">{formatNumber(analytics.total_requests)}</span>
                            <span className="text-[9px] uppercase tracking-[0.16em] text-foreground/45">requests</span>
                          </div>
                        </div>
                        <div className="mt-2 space-y-2">
                          {providerData.map((entry, index) => {
                            const summary = analytics.latency_by_provider[entry.name]
                            return (
                              <div key={entry.name} className="rounded-lg border border-foreground/[0.05] bg-card px-2.5 py-2">
                                <div className="flex items-center justify-between text-[11px]">
                                  <span className="flex items-center gap-1.5 text-foreground/60">
                                    <span
                                      className="size-1.5 rounded-full"
                                      style={{ background: CHART_COLORS[index % CHART_COLORS.length] }}
                                    />
                                    {providerLabel(entry.name)}
                                  </span>
                                  <span className="font-mono text-[10px] text-foreground/50">
                                    {summary ? `${summary.count} ok` : '0 ok'} / {formatNumber(entry.value)}
                                  </span>
                                </div>
                                <div className="mt-1 flex items-center justify-between text-[10px] text-foreground/45">
                                  {summary ? (
                                    <>
                                      <span>avg {formatMs(summary.average_ms)}</span>
                                      <span>p90 {formatMs(summary.p90_ms)}</span>
                                    </>
                                  ) : (
                                    <span className="text-foreground/45">no successful requests in this window</span>
                                  )}
                                </div>
                              </div>
                            )
                          })}
                        </div>
                      </>
                    ) : (
                      <p className="py-10 text-center text-[11px] text-foreground/45">No provider data in this window.</p>
                    )}
                  </CardContent>
                </Card>
              </div>

              <div className="grid gap-3 md:grid-cols-3">
                <Card>
                  <CardHeader>
                    <CardTitle>Task categories</CardTitle>
                    <CardDescription>Classifier distribution across all requests.</CardDescription>
                  </CardHeader>
                  <CardContent>
                    <DistributionBars data={categoryData} />
                  </CardContent>
                </Card>

                <Card>
                  <CardHeader>
                    <CardTitle>Token usage</CardTitle>
                    <CardDescription>Reported by providers, not estimated.</CardDescription>
                  </CardHeader>
                  <CardContent className="space-y-3">
                    <div className="flex items-center justify-between rounded-lg border border-foreground/[0.05] bg-card px-3 py-2.5">
                      <span className="flex items-center gap-2 text-[11.5px] text-foreground/50">
                        <Gauge className="size-3.5 text-foreground/45" /> Input tokens
                      </span>
                      <span className="font-mono text-[12px] text-foreground/80">
                        {formatCompact(analytics.total_input_tokens)}
                      </span>
                    </div>
                    <div className="flex items-center justify-between rounded-lg border border-foreground/[0.05] bg-card px-3 py-2.5">
                      <span className="flex items-center gap-2 text-[11.5px] text-foreground/50">
                        <Gauge className="size-3.5 text-foreground/45" /> Output tokens
                      </span>
                      <span className="font-mono text-[12px] text-foreground/80">
                        {formatCompact(analytics.total_output_tokens)}
                      </span>
                    </div>
                    <div className="flex items-center justify-between rounded-lg border border-foreground/[0.05] bg-card px-3 py-2.5">
                      <span className="flex items-center gap-2 text-[11.5px] text-foreground/50">
                        <Clock className="size-3.5 text-foreground/45" /> Last request
                      </span>
                      <span className="text-[10.5px] text-foreground/55">
                        {analytics.last_request_at ? formatRelative(analytics.last_request_at) : '—'}
                      </span>
                    </div>
                    <p className="text-[10px] leading-relaxed text-foreground/45">
                      Providers may omit token counts. Missing values are never imputed.
                    </p>
                  </CardContent>
                </Card>

                <Card>
                  <CardHeader>
                    <CardTitle>Error breakdown</CardTitle>
                    <CardDescription>Recorded provider error types.</CardDescription>
                  </CardHeader>
                  <CardContent>
                    {Object.keys(analytics.error_breakdown).length ? (
                      <div className="space-y-2">
                        {Object.entries(analytics.error_breakdown)
                          .sort((a, b) => b[1] - a[1])
                          .map(([type, count]) => (
                            <div
                              key={type}
                              className="flex items-center justify-between gap-3 rounded-lg border border-red-500/10 bg-red-400/[0.025] px-3 py-2"
                            >
                              <span className="flex min-w-0 items-center gap-2 text-[11px] text-foreground/55">
                                <TriangleAlert className="size-3 shrink-0 text-red-400/60" />
                                <span className="truncate font-mono text-[10.5px]">{type}</span>
                              </span>
                              <Badge variant="destructive">{count}</Badge>
                            </div>
                          ))}
                      </div>
                    ) : (
                      <div className="flex flex-col items-center py-8 text-center">
                        <ShieldCheck className="size-5 text-emerald-500/40" />
                        <p className="mt-3 text-[11px] text-foreground/50">No provider errors recorded in this window.</p>
                      </div>
                    )}
                  </CardContent>
                </Card>
              </div>

              <Card>
                <CardHeader className="flex-row items-start justify-between">
                  <div>
                    <CardTitle>Expenditure at list prices</CardTitle>
                    <CardDescription>
                      Actual spend vs the always-strong baseline — the same tokens re-priced on the
                      strongest configured target.
                    </CardDescription>
                  </div>
                  <Badge variant="muted">{analytics.pricing_complete ? 'complete' : 'partial'}</Badge>
                </CardHeader>
                <CardContent className="space-y-3">
                  {hasSpend ? (
                    <>
                      <div className="grid grid-cols-3 gap-2">
                        <div className="rounded-lg border border-foreground/[0.05] bg-card px-3 py-2.5">
                          <div className="text-[9.5px] uppercase tracking-[0.14em] text-foreground/45">Actual</div>
                          <div className="mt-1 font-mono text-[13px] text-foreground/80">
                            {formatUsd(analytics.actual_spend_usd)}
                          </div>
                        </div>
                        <div className="rounded-lg border border-foreground/[0.05] bg-card px-3 py-2.5">
                          <div className="text-[9.5px] uppercase tracking-[0.14em] text-foreground/45">Baseline</div>
                          <div className="mt-1 font-mono text-[13px] text-foreground/80">
                            {formatUsd(analytics.baseline_spend_usd)}
                          </div>
                        </div>
                        <div className="rounded-lg border border-foreground/[0.05] bg-card px-3 py-2.5">
                          <div className="text-[9.5px] uppercase tracking-[0.14em] text-foreground/45">Estimated</div>
                          <div className="mt-1 font-mono text-[13px] text-foreground/80">
                            {formatUsd(analytics.estimated_spend_usd)}
                          </div>
                        </div>
                      </div>

                      {spendByModel.length ? (
                        <div className="space-y-2">
                          {spendByModel.map((entry) => (
                            <div key={entry.model} className="rounded-lg border border-foreground/[0.05] bg-card px-3 py-2">
                              <div className="flex items-center justify-between text-[11px]">
                                <span className="truncate font-mono text-[10.5px] text-foreground/65">{entry.model}</span>
                                <span className="font-mono text-[11px] text-foreground/75">{formatUsd(entry.usd)}</span>
                              </div>
                              <div className="mt-1.5 h-1 w-full overflow-hidden rounded-full bg-foreground/[0.06]">
                                <div
                                  className="h-full rounded-full bg-brand"
                                  style={{ width: `${maxSpend > 0 ? Math.max(3, (entry.usd / maxSpend) * 100) : 0}%` }}
                                />
                              </div>
                            </div>
                          ))}
                        </div>
                      ) : (
                        <p className="py-4 text-center text-[11px] text-foreground/45">
                          No priced requests in this window.
                        </p>
                      )}

                      <p className="text-[10px] leading-relaxed text-foreground/45">
                        {analytics.pricing_complete
                          ? 'All successful requests carry provider-reported tokens and a known price. Local targets price at $0 API spend.'
                          : `${formatNumber(analytics.unpriced_requests)} successful request(s) lacked tokens or a known price; savings are withheld until pricing is complete.`}
                      </p>
                    </>
                  ) : (
                    <p className="py-8 text-center text-[11px] text-foreground/45">
                      Spend appears once a successful request reports token counts.
                    </p>
                  )}
                </CardContent>
              </Card>

              <Card>
                <CardHeader className="flex-row items-start justify-between">
                  <div>
                    <CardTitle>Latency by model</CardTitle>
                    <CardDescription>Successful requests only, sorted by P90.</CardDescription>
                  </div>
                  <Badge variant="muted">{modelLatency.length} models</Badge>
                </CardHeader>
                <CardContent className="px-0 pb-1 pt-4">
                  {modelLatency.length ? (
                    <div className="overflow-x-auto">
                      <table className="w-full min-w-[560px] text-left">
                        <thead>
                          <tr className="border-y border-foreground/[0.05] text-[9.5px] uppercase tracking-[0.14em] text-foreground/45">
                            <th className="px-5 py-2 font-medium">Model</th>
                            <th className="px-3 py-2 text-right font-medium">Requests</th>
                            <th className="px-3 py-2 text-right font-medium">Average</th>
                            <th className="px-3 py-2 text-right font-medium">Median</th>
                            <th className="px-5 py-2 text-right font-medium">P90</th>
                            <th className="px-5 py-2 text-right font-medium">P95</th>
                          </tr>
                        </thead>
                        <tbody>
                          {modelLatency.map((entry) => (
                            <tr
                              key={entry.model}
                              className="border-b border-foreground/[0.04] text-[11.5px] transition-colors last:border-0 hover:bg-foreground/[0.02]"
                            >
                              <td className="px-5 py-2.5 font-mono text-[10.5px] text-foreground/65">{entry.model}</td>
                              <td className="px-3 py-2.5 text-right font-mono text-[10.5px] text-foreground/55">
                                {formatNumber(entry.count)}
                              </td>
                              <td className="px-3 py-2.5 text-right font-mono text-[10.5px] text-foreground/55">
                                {formatMs(entry.average_ms)}
                              </td>
                              <td className="px-3 py-2.5 text-right font-mono text-[10.5px] text-foreground/55">
                                {formatMs(entry.median_ms)}
                              </td>
                              <td className="px-5 py-2.5 text-right font-mono text-[10.5px] text-foreground/55">
                                {formatMs(entry.p90_ms)}
                              </td>
                              <td className="px-5 py-2.5 text-right font-mono text-[10.5px] text-foreground/55">
                                {formatMs(entry.p95_ms)}
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  ) : (
                    <p className="px-5 py-8 text-center text-[11px] text-foreground/45">No successful requests yet.</p>
                  )}
                </CardContent>
              </Card>

              <div className="text-center text-[9.5px] text-foreground/40">
                Window: last {analytics.days} days · latency percentiles exclude failed requests ·
                {formatNumber(analytics.total_requests)} total records
              </div>
            </>
          )}
        </>
      )}
    </div>
  )
}
