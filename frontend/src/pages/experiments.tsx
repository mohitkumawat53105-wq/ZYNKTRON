import { useQuery } from '@tanstack/react-query'
import { BadgeCheck, Cpu, FileJson, FlaskConical, Gauge, Info, Trophy, TriangleAlert } from 'lucide-react'

import { PageHeader } from '@/components/common/page-header'
import { EmptyState, ErrorState, LoadingState } from '@/components/common/states'
import { Badge } from '@/components/ui/badge'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { fetchExperiments } from '@/lib/api'
import { formatDateTime, formatMs, formatNumber, formatPercent, formatRatio, formatUsd, titleCase } from '@/lib/format'
import { cn } from '@/lib/utils'

interface ClassificationMetrics {
  accuracy: number
  macro_precision: number
  macro_recall: number
  macro_f1: number
  confusion_matrix: number[][]
}

interface ClassificationReport {
  experiment: string
  dataset_size: number
  train_size: number
  test_size: number
  classes: string[]
  rule_based: ClassificationMetrics
  ml_classifier: ClassificationMetrics
}

interface RoutingConfig {
  configuration: string
  strategy: string
  sample_count: number
  mean_latency_ms: number
  median_latency_ms: number
  avg_quality_score: number
  success_rate_pct: number
  fallback_rate_pct: number
}

interface RoutingReport {
  experiment: string
  benchmark_prompts_count: number
  hardware_environment: Record<string, string>
  configurations: RoutingConfig[]
}

/** One strategy row from experiment3_strategy_benchmark.json. */
interface StrategySummary {
  strategy: string
  label: string
  sample_count: number
  successful_calls: number
  failed_calls: number
  total_input_tokens: number
  total_output_tokens: number
  total_cost_usd: number | null
  priced_calls: number
  unpriced_calls: number
  avg_latency_ms: number
  median_latency_ms: number
  p95_latency_ms: number
  avg_quality_score: number | null
  avg_judge_score: number | null
  judge_scored: number
  success_rate_pct: number
  fallback_rate_pct: number
  escalation_rate_pct: number
  classification_accuracy: number | null
  router_overhead_avg_ms: number
  cost_reduction_pct_vs_strong: number | null
}

interface StrategyReport {
  experiment: string
  generated_at: string
  benchmark_prompts_count: number
  judge: string
  evaluation_spend_usd: number | null
  router_inference: { cost_usd: number; note: string }
  cost_basis: string
  pricing: Array<{
    target: string
    cost_in_usd_per_mtok: number | null
    cost_out_usd_per_mtok: number | null
    source: string
  }>
  strategies: StrategySummary[]
  caveats: string[]
  wall_clock_seconds?: number
}

const METRIC_ROWS: Array<{ key: keyof Omit<ClassificationMetrics, 'confusion_matrix'>; label: string }> = [
  { key: 'accuracy', label: 'Accuracy' },
  { key: 'macro_precision', label: 'Macro precision' },
  { key: 'macro_recall', label: 'Macro recall' },
  { key: 'macro_f1', label: 'Macro F1' },
]

function ConfusionMatrix({ title, report }: { title: string; report: ClassificationMetrics }) {
  const classes = ['coding', 'general', 'math', 'reasoning', 'summarization', 'unknown']
  const matrix = report.confusion_matrix
  const max = Math.max(1, ...matrix.flat())
  return (
    <div className="rounded-xl border border-foreground/[0.06] bg-card p-4">
      <div className="flex items-center justify-between">
        <span className="text-[11.5px] font-medium text-foreground/65">{title}</span>
        <span className="font-mono text-[9.5px] text-foreground/45">actual ↓ / predicted →</span>
      </div>
      <div className="mt-3 overflow-x-auto">
        <div className="inline-block min-w-full">
          <div className="grid" style={{ gridTemplateColumns: `44px repeat(${classes.length}, minmax(32px, 1fr))` }}>
            <div />
            {classes.map((label) => (
              <div key={`head-${label}`} className="px-1 pb-1 text-center text-[8.5px] text-foreground/45" title={label}>
                {label.slice(0, 3)}
              </div>
            ))}
            {matrix.map((row, rowIndex) => (
              <div key={`row-${classes[rowIndex]}`} className="contents">
                <div
                  className="flex items-center pr-1.5 text-right text-[8.5px] text-foreground/45"
                  title={classes[rowIndex]}
                >
                  <span className="ml-auto">{classes[rowIndex].slice(0, 3)}</span>
                </div>
                {row.map((value, columnIndex) => (
                  <div
                    key={`${rowIndex}-${columnIndex}`}
                    className={cn(
                      'm-[1px] flex aspect-square items-center justify-center rounded-[4px] border border-foreground/[0.03] font-mono text-[9.5px]',
                      rowIndex === columnIndex ? 'text-brand' : 'text-foreground/50',
                    )}
                    style={{ background: `rgba(79,141,255,${(value / max) * 0.22})` }}
                    title={`${classes[rowIndex]} → ${classes[columnIndex]}: ${value}`}
                  >
                    {value}
                  </div>
                ))}
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  )
}

export function ExperimentsPage() {
  const experimentsQuery = useQuery({ queryKey: ['experiments'], queryFn: fetchExperiments })
  const data = experimentsQuery.data

  const classification = data?.classification.report as unknown as ClassificationReport | null
  const routing = data?.routing.report as unknown as RoutingReport | null
  const strategy = data?.strategy.report as unknown as StrategyReport | null

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Evaluation"
        title="Experiments"
        description="Benchmark reports loaded directly from disk. Missing or partial reports are shown as unavailable — never reconstructed from memory."
        actions={<Badge variant="muted">read-only</Badge>}
      />

      {experimentsQuery.isLoading && <LoadingState label="Loading experiment reports" />}
      {experimentsQuery.isError && (
        <ErrorState
          message={experimentsQuery.error instanceof Error ? experimentsQuery.error.message : 'Unknown error'}
          onRetry={() => experimentsQuery.refetch()}
        />
      )}

      {data && (
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <div className="rounded-xl border border-foreground/[0.06] bg-card p-3.5">
            <div className="flex items-center gap-1.5 text-[9.5px] uppercase tracking-[0.14em] text-foreground/45">
              <FileJson className="size-3" /> Dataset
            </div>
            <div className="mt-1.5 text-[16px] font-medium text-foreground">
              {data.dataset_size !== null ? `${formatNumber(data.dataset_size)} prompts` : 'Unavailable'}
            </div>
            <div className="mt-1 font-mono text-[9.5px] text-foreground/45">data/evaluation/dataset.json</div>
          </div>
          <div className="rounded-xl border border-foreground/[0.06] bg-card p-3.5">
            <div className="flex items-center gap-1.5 text-[9.5px] uppercase tracking-[0.14em] text-foreground/45">
              <FlaskConical className="size-3" /> Classification report
            </div>
            <div className="mt-1.5 flex items-center gap-2 text-[16px] font-medium text-foreground">
              {data.classification.available ? 'Loaded' : 'Unavailable'}
              {data.classification.available && <BadgeCheck className="size-3.5 text-emerald-500/70" />}
            </div>
            <div className="mt-1 truncate font-mono text-[9.5px] text-foreground/45">{data.classification.relative_path}</div>
          </div>
          <div className="rounded-xl border border-foreground/[0.06] bg-card p-3.5">
            <div className="flex items-center gap-1.5 text-[9.5px] uppercase tracking-[0.14em] text-foreground/45">
              <FlaskConical className="size-3" /> Routing report
            </div>
            <div className="mt-1.5 flex items-center gap-2 text-[16px] font-medium text-foreground">
              {data.routing.available ? 'Loaded' : 'Unavailable'}
              {data.routing.available && (
                <Badge variant="warning" className="ml-0.5">
                  caveats
                </Badge>
              )}
            </div>
            <div className="mt-1 truncate font-mono text-[9.5px] text-foreground/45">{data.routing.relative_path}</div>
          </div>
          <div className="rounded-xl border border-foreground/[0.06] bg-card p-3.5">
            <div className="flex items-center gap-1.5 text-[9.5px] uppercase tracking-[0.14em] text-foreground/45">
              <Trophy className="size-3" /> Strategy benchmark
            </div>
            <div className="mt-1.5 flex items-center gap-2 text-[16px] font-medium text-foreground">
              {data.strategy.available ? 'Loaded' : 'Unavailable'}
              {data.strategy.available && <BadgeCheck className="size-3.5 text-emerald-500/70" />}
            </div>
            <div className="mt-1 truncate font-mono text-[9.5px] text-foreground/45">{data.strategy.relative_path}</div>
          </div>
        </div>
      )}

      {data && !data.classification.available && (
        <EmptyState
          icon={FlaskConical}
          title="Classification report is not available"
          description={data.classification.error ?? `Expected report at ${data.classification.relative_path}.`}
          compact
        />
      )}

      {classification && (
        <div className="space-y-3">
          <div className="flex items-center gap-2">
            <h2 className="text-[15px] font-medium tracking-tight text-foreground">Classification benchmark</h2>
            <Badge variant="muted">Experiment 1</Badge>
          </div>

          <div className="grid gap-3 md:grid-cols-3">
            <Card className="md:col-span-2">
              <CardHeader>
                <CardTitle>{classification.experiment}</CardTitle>
                <CardDescription>
                  {formatNumber(classification.dataset_size)} labelled prompts ·{' '}
                  {formatNumber(classification.train_size)} train / {formatNumber(classification.test_size)} test ·{' '}
                  {classification.classes.length} classes
                </CardDescription>
              </CardHeader>
              <CardContent className="px-0 pt-4">
                <div className="overflow-x-auto">
                  <table className="w-full min-w-[460px] text-left">
                    <thead>
                      <tr className="border-b border-foreground/[0.05] text-[9.5px] uppercase tracking-[0.14em] text-foreground/45">
                        <th className="px-5 py-2 font-medium">Metric</th>
                        <th className="px-4 py-2 text-right font-medium">Rule-based</th>
                        <th className="px-5 py-2 text-right font-medium">ML classifier</th>
                      </tr>
                    </thead>
                    <tbody>
                      {METRIC_ROWS.map((row) => {
                        const rule = classification.rule_based[row.key]
                        const ml = classification.ml_classifier[row.key]
                        const ruleWins = rule >= ml
                        return (
                          <tr key={row.key} className="border-b border-foreground/[0.04] last:border-0">
                            <td className="px-5 py-2.5 text-[11.5px] text-foreground/50">{row.label}</td>
                            <td
                              className={cn(
                                'px-4 py-2.5 text-right font-mono text-[12px]',
                                ruleWins ? 'text-brand' : 'text-foreground/55',
                              )}
                            >
                              {formatRatio(rule, 2)}
                            </td>
                            <td
                              className={cn(
                                'px-5 py-2.5 text-right font-mono text-[12px]',
                                !ruleWins ? 'text-brand' : 'text-foreground/55',
                              )}
                            >
                              {formatRatio(ml, 2)}
                            </td>
                          </tr>
                        )
                      })}
                    </tbody>
                  </table>
                </div>
                <p className="px-5 pt-3 text-[10px] leading-relaxed text-foreground/45">
                  Values come from the stored report and are rounded for display. The rule-based classifier
                  scores the higher macro F1 on this held-out split.
                </p>
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle>Report metadata</CardTitle>
                <CardDescription>Provenance from the file on disk.</CardDescription>
              </CardHeader>
              <CardContent className="space-y-2.5 text-[11px]">
                <div className="flex items-center justify-between gap-3">
                  <span className="text-foreground/45">Generated</span>
                  <span className="text-right text-foreground/55">
                    {data?.classification.generated_at ? formatDateTime(data.classification.generated_at) : '—'}
                  </span>
                </div>
                <div className="flex items-center justify-between gap-3">
                  <span className="text-foreground/45">Classes</span>
                  <span className="text-right text-foreground/55">{classification.classes.join(', ')}</span>
                </div>
                <div className="flex items-center justify-between gap-3">
                  <span className="text-foreground/45">Path</span>
                  <span className="max-w-[180px] break-all text-right font-mono text-[9.5px] text-foreground/55">
                    {data?.classification.relative_path ?? '—'}
                  </span>
                </div>
                <div className="mt-1 rounded-lg border border-foreground/[0.05] bg-card p-2.5 text-[10px] leading-relaxed text-foreground/45">
                  This report evaluates the classifier stage only. It does not measure generation quality or
                  routing savings.
                </div>
              </CardContent>
            </Card>
          </div>

          <div className="grid gap-3 md:grid-cols-2">
            <ConfusionMatrix title="Rule-based classifier" report={classification.rule_based} />
            <ConfusionMatrix title="ML classifier" report={classification.ml_classifier} />
          </div>
        </div>
      )}

      {data && (
        <div className="space-y-3">
          <div className="flex flex-wrap items-center gap-2">
            <h2 className="text-[15px] font-medium tracking-tight text-foreground">Routing evaluation</h2>
            <Badge variant="muted">Experiment 2</Badge>
            {data.routing.available && <Badge variant="warning">smoke test — read caveats</Badge>}
          </div>

          {!data.routing.available ? (
            <EmptyState
              icon={FlaskConical}
              title="Routing report is not available"
              description={data.routing.error ?? `Expected report at ${data.routing.relative_path}.`}
              compact
            />
          ) : routing ? (
            <>
              <div className="flex items-start gap-2.5 rounded-xl border border-amber-500/15 bg-amber-400/[0.035] px-4 py-3">
                <TriangleAlert className="mt-0.5 size-4 shrink-0 text-amber-400/70" />
                <div className="space-y-1.5 text-[11px] leading-relaxed text-amber-100/60">
                  <p className="font-medium text-amber-200/80">
                    This is a {routing.benchmark_prompts_count}-prompt plumbing test, not a comparative routing benchmark.
                  </p>
                  <ul className="list-disc space-y-1 pl-4 text-foreground/55">
                    <li>
                      Every configuration routed all prompts to <span className="font-mono">ollama:{routing.hardware_environment?.ollama_model ?? 'local model'}</span>.
                      With no enabled cloud target at the time, the strategies had no distinct targets to choose between.
                    </li>
                    <li>Every recorded quality score is {formatNumber(routing.configurations[0]?.avg_quality_score)}/5, so no quality difference is observable.</li>
                    <li>The evaluation script used a small token budget; these latencies do not represent the API default configuration.</li>
                    <li>Do not cite this report as evidence that routing beats a fixed baseline.</li>
                  </ul>
                </div>
              </div>

              <Card>
                <CardHeader className="flex-row items-start justify-between">
                  <div>
                    <CardTitle>Configuration comparison</CardTitle>
                    <CardDescription>Values exactly as stored in {data.routing.relative_path}.</CardDescription>
                  </div>
                  <Badge variant="muted">{routing.configurations.length} configs</Badge>
                </CardHeader>
                <CardContent className="px-0 pt-4">
                  <div className="overflow-x-auto">
                    <table className="w-full min-w-[720px] text-left">
                      <thead>
                        <tr className="border-b border-foreground/[0.05] text-[9.5px] uppercase tracking-[0.14em] text-foreground/45">
                          <th className="px-5 py-2 font-medium">Configuration</th>
                          <th className="px-3 py-2 text-right font-medium">Samples</th>
                          <th className="px-3 py-2 text-right font-medium">Mean latency</th>
                          <th className="px-3 py-2 text-right font-medium">Median</th>
                          <th className="px-3 py-2 text-right font-medium">Quality</th>
                          <th className="px-3 py-2 text-right font-medium">Success</th>
                          <th className="px-5 py-2 text-right font-medium">Fallback</th>
                        </tr>
                      </thead>
                      <tbody>
                        {routing.configurations.map((config) => (
                          <tr
                            key={config.configuration}
                            className="border-b border-foreground/[0.04] text-[11.5px] last:border-0 hover:bg-foreground/[0.02]"
                          >
                            <td className="px-5 py-2.5">
                              <div className="text-foreground/65">{config.configuration}</div>
                              <div className="mt-0.5 font-mono text-[9.5px] text-foreground/45">{config.strategy}</div>
                            </td>
                            <td className="px-3 py-2.5 text-right font-mono text-[10.5px] text-foreground/55">
                              {formatNumber(config.sample_count)}
                            </td>
                            <td className="px-3 py-2.5 text-right font-mono text-[10.5px] text-foreground/55">
                              {formatMs(config.mean_latency_ms)}
                            </td>
                            <td className="px-3 py-2.5 text-right font-mono text-[10.5px] text-foreground/55">
                              {formatMs(config.median_latency_ms)}
                            </td>
                            <td className="px-3 py-2.5 text-right font-mono text-[10.5px] text-foreground/55">
                              {config.avg_quality_score}/5
                            </td>
                            <td className="px-3 py-2.5 text-right font-mono text-[10.5px] text-foreground/55">
                              {formatPercent(config.success_rate_pct)}
                            </td>
                            <td className="px-5 py-2.5 text-right font-mono text-[10.5px] text-foreground/55">
                              {formatPercent(config.fallback_rate_pct)}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                  <p className="px-5 pt-3 text-[10px] leading-relaxed text-foreground/45">
                    Mean and median latencies are reported by the evaluation script. Because all targets were
                    identical, differences here reflect run-to-run variance, not routing quality.
                  </p>
                </CardContent>
              </Card>

              <div className="grid gap-3 sm:grid-cols-2">
                <Card>
                  <CardHeader>
                    <CardTitle className="flex items-center gap-2">
                      <Cpu className="size-3.5 text-foreground/45" /> Hardware environment
                    </CardTitle>
                    <CardDescription>As recorded by the evaluation run.</CardDescription>
                  </CardHeader>
                  <CardContent className="space-y-2">
                    {Object.entries(routing.hardware_environment ?? {}).map(([key, value]) => (
                      <div key={key} className="flex items-start justify-between gap-3 text-[11px]">
                        <span className="text-foreground/45">{titleCase(key)}</span>
                        <span className="max-w-[65%] text-right font-mono text-[10px] text-foreground/55">{value}</span>
                      </div>
                    ))}
                  </CardContent>
                </Card>

                <Card>
                  <CardHeader>
                    <CardTitle className="flex items-center gap-2">
                      <Info className="size-3.5 text-foreground/45" /> Provenance
                    </CardTitle>
                    <CardDescription>Report file and generation time.</CardDescription>
                  </CardHeader>
                  <CardContent className="space-y-2 text-[11px]">
                    <div className="flex items-start justify-between gap-3">
                      <span className="text-foreground/45">Path</span>
                      <span className="max-w-[70%] break-all text-right font-mono text-[9.5px] text-foreground/55">
                        {data.routing.relative_path}
                      </span>
                    </div>
                    <div className="flex items-center justify-between gap-3">
                      <span className="text-foreground/45">Generated</span>
                      <span className="text-right text-foreground/55">
                        {data.routing.generated_at ? formatDateTime(data.routing.generated_at) : '—'}
                      </span>
                    </div>
                    <div className="mt-1 rounded-lg border border-foreground/[0.05] bg-card p-2.5 text-[10px] leading-relaxed text-foreground/45">
                      Re-run the evaluation after enabling a genuinely distinct second target before treating
                      these results as a routing comparison.
                    </div>
                  </CardContent>
                </Card>
              </div>
            </>
          ) : null}
        </div>
      )}

      {data && (
        <div className="space-y-3">
          <div className="flex flex-wrap items-center gap-2">
            <h2 className="text-[15px] font-medium tracking-tight text-foreground">Strategy benchmark</h2>
            <Badge variant="muted">Experiment 3</Badge>
            {data.strategy.available && <Badge variant="success">comparative</Badge>}
          </div>

          {!data.strategy.available ? (
            <EmptyState
              icon={Trophy}
              title="Strategy benchmark is not available"
              description={
                data.strategy.error ??
                `Expected report at ${data.strategy.relative_path}. Run: python scripts/benchmark_strategies.py`
              }
              compact
            />
          ) : strategy ? (
            <>
              <div className="grid gap-3 sm:grid-cols-3">
                <div className="rounded-xl border border-foreground/[0.06] bg-card p-3.5">
                  <div className="flex items-center gap-1.5 text-[9.5px] uppercase tracking-[0.14em] text-foreground/45">
                    <Gauge className="size-3" /> Sample
                  </div>
                  <div className="mt-1.5 text-[16px] font-medium text-foreground">
                    {formatNumber(strategy.benchmark_prompts_count)} prompts
                  </div>
                  <div className="mt-1 font-mono text-[9.5px] text-foreground/45">
                    {strategy.strategies.length} strategies · judge: {strategy.judge}
                  </div>
                </div>
                <div className="rounded-xl border border-foreground/[0.06] bg-card p-3.5">
                  <div className="flex items-center gap-1.5 text-[9.5px] uppercase tracking-[0.14em] text-foreground/45">
                    <Cpu className="size-3" /> Router inference
                  </div>
                  <div className="mt-1.5 text-[16px] font-medium text-foreground">
                    ${strategy.router_inference.cost_usd.toFixed(2)} API cost
                  </div>
                  <div className="mt-1 text-[9.5px] leading-tight text-foreground/45">{strategy.router_inference.note}</div>
                </div>
                <div className="rounded-xl border border-foreground/[0.06] bg-card p-3.5">
                  <div className="flex items-center gap-1.5 text-[9.5px] uppercase tracking-[0.14em] text-foreground/45">
                    <Info className="size-3" /> Cost basis
                  </div>
                  <div className="mt-1.5 text-[12.5px] font-medium leading-snug text-foreground">{strategy.cost_basis}</div>
                  <div className="mt-1 font-mono text-[9.5px] text-foreground/45">
                    {formatDateTime(strategy.generated_at)}
                  </div>
                </div>
              </div>

              {strategy.strategies.some((row) => row.success_rate_pct < 50) && (
                <div className="flex items-start gap-2.5 rounded-xl border border-amber-500/15 bg-amber-400/[0.035] px-4 py-3">
                  <TriangleAlert className="mt-0.5 size-4 shrink-0 text-amber-400/70" />
                  <div className="space-y-1 text-[11px] leading-relaxed text-amber-100/60">
                    <p className="font-medium text-amber-200/80">This run includes strategies that failed most calls.</p>
                    <p className="text-foreground/55">
                      Provider availability can dominate the comparison. Read the success column before citing
                      latency, cost, or quality.
                    </p>
                  </div>
                </div>
              )}

              <Card>
                <CardHeader className="flex-row items-start justify-between">
                  <div>
                    <CardTitle>Five-strategy comparison</CardTitle>
                    <CardDescription>
                      Same prompts, five policies. Cost reduction is measured against the strong-only
                      baseline; the router&apos;s own inference is reported separately.
                    </CardDescription>
                  </div>
                  <Badge variant="muted">{formatNumber(strategy.benchmark_prompts_count)} prompts</Badge>
                </CardHeader>
                <CardContent className="px-0 pt-4">
                  <div className="overflow-x-auto">
                    <table className="w-full min-w-[940px] text-left">
                      <thead>
                        <tr className="border-b border-foreground/[0.05] text-[9.5px] uppercase tracking-[0.14em] text-foreground/45">
                          <th className="px-5 py-2 font-medium">Strategy</th>
                          <th className="px-3 py-2 text-right font-medium">Cost</th>
                          <th className="px-3 py-2 text-right font-medium">vs strong</th>
                          <th className="px-3 py-2 text-right font-medium">Avg latency</th>
                          <th className="px-3 py-2 text-right font-medium">P95</th>
                          <th className="px-3 py-2 text-right font-medium">Quality</th>
                          <th className="px-3 py-2 text-right font-medium">Success</th>
                          <th className="px-3 py-2 text-right font-medium">Accuracy</th>
                          <th className="px-3 py-2 text-right font-medium">Fallback</th>
                          <th className="px-5 py-2 text-right font-medium">Escalation</th>
                        </tr>
                      </thead>
                      <tbody>
                        {strategy.strategies.map((row) => {
                          const isProposed = row.strategy === 'ml_router'
                          const reduction = row.cost_reduction_pct_vs_strong
                          return (
                            <tr
                              key={row.strategy}
                              className={cn(
                                'border-b border-foreground/[0.04] text-[11.5px] last:border-0 hover:bg-foreground/[0.02]',
                                isProposed && 'bg-brand/[0.03]',
                              )}
                            >
                              <td className="px-5 py-2.5">
                                <div className="flex items-center gap-1.5 text-foreground/70">
                                  {isProposed && <Trophy className="size-3 text-brand" />}
                                  {row.label}
                                </div>
                                <div className="mt-0.5 font-mono text-[9.5px] text-foreground/45">
                                  {row.strategy} · {row.sample_count} samples
                                </div>
                              </td>
                              <td className="px-3 py-2.5 text-right font-mono text-[10.5px] text-foreground/65">
                                {row.total_cost_usd !== null ? formatUsd(row.total_cost_usd) : '—'}
                                {row.unpriced_calls > 0 && (
                                  <div className="mt-0.5 text-[9px] font-normal text-amber-300/60">
                                    {row.priced_calls}/{row.successful_calls} priced
                                  </div>
                                )}
                              </td>
                              <td
                                className={cn(
                                  'px-3 py-2.5 text-right font-mono text-[10.5px]',
                                  reduction !== null && reduction > 0 ? 'text-brand' : 'text-foreground/55',
                                )}
                              >
                                {reduction !== null ? `${reduction > 0 ? '−' : ''}${formatPercent(Math.abs(reduction))}` : '—'}
                              </td>
                              <td className="px-3 py-2.5 text-right font-mono text-[10.5px] text-foreground/55">
                                {formatMs(row.avg_latency_ms)}
                              </td>
                              <td className="px-3 py-2.5 text-right font-mono text-[10.5px] text-foreground/55">
                                {formatMs(row.p95_latency_ms)}
                              </td>
                              <td className="px-3 py-2.5 text-right font-mono text-[10.5px] text-foreground/55">
                                {row.avg_quality_score !== null ? `${row.avg_quality_score}/5` : '—'}
                                {row.avg_judge_score !== null && (
                                  <span className="ml-1 text-foreground/40">·J{row.avg_judge_score}</span>
                                )}
                              </td>
                              <td className="px-3 py-2.5 text-right font-mono text-[10.5px] text-foreground/55">
                                {formatPercent(row.success_rate_pct, 1)}
                              </td>
                              <td className="px-3 py-2.5 text-right font-mono text-[10.5px] text-foreground/55">
                                {row.classification_accuracy !== null
                                  ? formatRatio(row.classification_accuracy)
                                  : '—'}
                              </td>
                              <td className="px-3 py-2.5 text-right font-mono text-[10.5px] text-foreground/55">
                                {formatPercent(row.fallback_rate_pct, 0)}
                              </td>
                              <td className="px-5 py-2.5 text-right font-mono text-[10.5px] text-foreground/55">
                                {formatPercent(row.escalation_rate_pct, 0)}
                              </td>
                            </tr>
                          )
                        })}
                      </tbody>
                    </table>
                  </div>
                  <div className="space-y-1.5 px-5 pt-3 text-[10px] leading-relaxed text-foreground/45">
                    {strategy.caveats.slice(0, 5).map((caveat) => (
                      <p key={caveat}>• {caveat}</p>
                    ))}
                  </div>
                </CardContent>
              </Card>

              <div className="grid gap-3 sm:grid-cols-2">
                <Card>
                  <CardHeader>
                    <CardTitle>Pricing table</CardTitle>
                    <CardDescription>Unit prices and their provenance, exactly as recorded.</CardDescription>
                  </CardHeader>
                  <CardContent className="space-y-2">
                    {strategy.pricing.map((entry) => (
                      <div key={entry.target} className="rounded-lg border border-foreground/[0.05] bg-card px-3 py-2">
                        <div className="flex items-center justify-between gap-3 text-[11px]">
                          <span className="truncate font-mono text-[10.5px] text-foreground/65">{entry.target}</span>
                          <span className="shrink-0 font-mono text-[10.5px] text-foreground/70">
                            ${entry.cost_in_usd_per_mtok ?? '—'} / ${entry.cost_out_usd_per_mtok ?? '—'} per MTok
                          </span>
                        </div>
                        <p className="mt-1 text-[9.5px] leading-snug text-foreground/45">{entry.source}</p>
                      </div>
                    ))}
                  </CardContent>
                </Card>

                <Card>
                  <CardHeader>
                    <CardTitle className="flex items-center gap-2">
                      <Info className="size-3.5 text-foreground/45" /> Full caveats
                    </CardTitle>
                    <CardDescription>Read before citing these numbers.</CardDescription>
                  </CardHeader>
                  <CardContent>
                    <ul className="list-disc space-y-1.5 pl-4 text-[10.5px] leading-relaxed text-foreground/55">
                      {strategy.caveats.map((caveat) => (
                        <li key={caveat}>{caveat}</li>
                      ))}
                    </ul>
                  </CardContent>
                </Card>
              </div>
            </>
          ) : null}
        </div>
      )}
    </div>
  )
}
