import { useMutation, useQuery } from '@tanstack/react-query'
import {
  AlertCircle,
  ArrowUp,
  BarChart3,
  Check,
  Code2,
  Copy,
  Eraser,
  Info,
  Lightbulb,
  Loader2,
  RotateCcw,
  Sparkles,
} from 'lucide-react'
import { useEffect, useMemo, useRef, useState } from 'react'
import Markdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import { toast } from 'sonner'

import { LogoMark } from '@/components/common/brand'
import { StatusDot } from '@/components/common/status'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { Label } from '@/components/ui/label'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { Slider } from '@/components/ui/slider'
import { Switch } from '@/components/ui/switch'
import { Tabs, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { Textarea } from '@/components/ui/input'
import {
  routePrompt,
  fetchModels,
  fetchSystemInfo,
  type ModelInfo,
  type RouteRequest,
  type RouteResponse,
  type RoutingMode,
} from '@/lib/api'
import { useByok } from '@/lib/byok'
import { cn } from '@/lib/utils'
import { formatMs, formatNumber, formatRatio, formatUsd, providerLabel, titleCase } from '@/lib/format'

const PRESETS = [
  {
    icon: Lightbulb,
    title: 'Explain a concept',
    description: 'Break down an idea in plain language.',
    prompt: 'Explain how a hash table works, including how collisions are handled, in plain language.',
  },
  {
    icon: Code2,
    title: 'Write code',
    description: 'Generate a small, documented function.',
    prompt:
      'Write a Python function that merges two sorted lists into one sorted list. Include a short docstring and one example.',
  },
  {
    icon: BarChart3,
    title: 'Analyze tradeoffs',
    description: 'Compare options with a recommendation.',
    prompt:
      'Compare SQLite and PostgreSQL for a small local analytics application. Summarize the tradeoffs and give a concise recommendation.',
  },
]

function SliderRow({
  label,
  value,
  display,
  min,
  max,
  step,
  onChange,
}: {
  label: string
  value: number
  display: string
  min: number
  max: number
  step: number
  onChange: (value: number) => void
}) {
  return (
    <div className="space-y-2">
      <div className="flex items-center justify-between">
        <Label>{label}</Label>
        <span className="rounded-md bg-foreground/[0.05] px-1.5 py-0.5 font-mono text-[10px] text-foreground/60">{display}</span>
      </div>
      <Slider
        value={[value]}
        min={min}
        max={max}
        step={step}
        onValueChange={(next) => onChange(next[0] ?? value)}
      />
    </div>
  )
}

function RoutingTrace({ result }: { result: RouteResponse }) {
  const confidence = result.classification_confidence
  const dims = result.dimensions
  return (
    <div className="rounded-xl border border-foreground/[0.07] bg-card">
      <div className="flex items-center gap-2 border-b border-foreground/[0.06] px-4 py-2.5">
        <Info className="size-3.5 text-foreground/45" />
        <span className="text-[10.5px] font-medium uppercase tracking-[0.16em] text-foreground/50">Routing trace</span>
      </div>
      <div className="grid gap-px bg-foreground/[0.05] sm:grid-cols-3">
        <div className="bg-foreground/[0.04] px-4 py-3">
          <div className="text-[9.5px] uppercase tracking-[0.16em] text-foreground/45">Classification</div>
          <div className="mt-1.5 flex items-center gap-2">
            <span className="text-[12px] font-medium text-foreground/80">{titleCase(result.category)}</span>
            {confidence !== null && (
              <span className="font-mono text-[10px] text-foreground/50">{formatRatio(confidence)}</span>
            )}
          </div>
          {dims && (
            <div className="mt-1.5 flex flex-wrap gap-1">
              <Badge variant="muted">{dims.complexity} complexity</Badge>
              <Badge variant="muted">accuracy {dims.required_accuracy}</Badge>
              <Badge variant="muted">{dims.context_length} context</Badge>
              {dims.reasoning_required && <Badge variant="muted">reasoning</Badge>}
              {dims.coding_required && <Badge variant="muted">code</Badge>}
            </div>
          )}
          <p className="mt-1.5 text-[10.5px] leading-relaxed text-foreground/50">{result.classification_rationale}</p>
        </div>
        <div className="bg-foreground/[0.04] px-4 py-3">
          <div className="text-[9.5px] uppercase tracking-[0.16em] text-foreground/45">Routing</div>
          <div className="mt-1.5 font-mono text-[11px] text-foreground/75">
            {providerLabel(result.selected_provider)}:{result.selected_model}
          </div>
          <p className="mt-1.5 text-[10.5px] leading-relaxed text-foreground/50">{result.routing_reason}</p>
          <div className="mt-2 flex flex-wrap items-center gap-1.5">
            <Badge variant="muted">{titleCase(result.routing_mode)}</Badge>
            {result.fallback_used && <Badge variant="warning">fallback used</Badge>}
            {result.escalation_used && <Badge variant="warning">escalated</Badge>}
          </div>
        </div>
        <div className="bg-foreground/[0.04] px-4 py-3">
          <div className="text-[9.5px] uppercase tracking-[0.16em] text-foreground/45">Execution</div>
          <dl className="mt-1.5 space-y-1 text-[10.5px]">
            <div className="flex justify-between gap-3">
              <dt className="text-foreground/45">Final</dt>
              <dd className="truncate font-mono text-foreground/65">{result.final_model}</dd>
            </div>
            <div className="flex justify-between gap-3">
              <dt className="text-foreground/45">Latency</dt>
              <dd className="font-mono text-foreground/65">{formatMs(result.latency_ms)}</dd>
            </div>
            <div className="flex justify-between gap-3">
              <dt className="text-foreground/45">Tokens</dt>
              <dd className="font-mono text-foreground/65">
                {result.input_tokens ?? '—'} in · {result.output_tokens ?? '—'} out
              </dd>
            </div>
            <div className="flex justify-between gap-3">
              <dt className="text-foreground/45">Cost</dt>
              <dd className="font-mono text-foreground/65">
                {result.cost_usd !== null ? formatUsd(result.cost_usd) : '—'}
                {result.estimated_cost_usd !== null && result.cost_usd !== null && (
                  <span className="text-foreground/40"> (est {formatUsd(result.estimated_cost_usd)})</span>
                )}
              </dd>
            </div>
            <div className="flex justify-between gap-3">
              <dt className="text-foreground/45">Router</dt>
              <dd className="font-mono text-foreground/65">
                {result.routing_overhead_ms !== null ? `${result.routing_overhead_ms.toFixed(1)} ms` : '—'}
              </dd>
            </div>
            <div className="flex justify-between gap-3">
              <dt className="text-foreground/45">Request</dt>
              <dd className="truncate font-mono text-foreground/55">{result.request_id.slice(0, 8)}</dd>
            </div>
          </dl>
          <p className="mt-2 text-[10px] leading-relaxed text-foreground/45">
            Classifier {result.classifier_version} · temp {result.temperature} · top-p {result.top_p}
          </p>
        </div>
      </div>
    </div>
  )
}

export function PlaygroundPage() {
  const modelsQuery = useQuery({ queryKey: ['models'], queryFn: fetchModels })
  const systemQuery = useQuery({ queryKey: ['system-info'], queryFn: fetchSystemInfo })
  const byok = useByok()

  const configuredModels = modelsQuery.data?.models
  const models = useMemo(() => {
    const base = configuredModels ?? []
    const seen = new Set(base.map((model) => `${model.provider}::${model.model}`))
    const discovered = byok.models
      .filter((model) => !seen.has(`openai::${model.id}`))
      .map<ModelInfo>((model) => ({
        provider: 'openai',
        model: model.id,
        available: true,
        kind: 'cloud',
        configured: true,
        enabled: true,
        reachable: true,
        verification: 'provider_model_listing',
        role: 'your key',
        is_default: false,
        context_window: null,
        base_url: byok.baseUrl,
        detail:
          'Listed for your API key. Chat compatibility is verified when you run a request.',
      }))
    return [...base, ...discovered]
  }, [configuredModels, byok.models, byok.baseUrl])

  const system = systemQuery.data
  const defaultModel =
    models.find((model) => model.is_default) ?? models.find((model) => model.available) ?? models[0]

  const [mode, setMode] = useState<RoutingMode>('auto')
  const [provider, setProvider] = useState<string | null>(null)
  const [modelName, setModelName] = useState<string | null>(null)
  const [temperature, setTemperature] = useState(0.2)
  const [maxTokens, setMaxTokens] = useState(512)
  const [topP, setTopP] = useState(0.9)
  const [systemPrompt, setSystemPrompt] = useState('')
  const [allowFallback, setAllowFallback] = useState(true)
  const [prompt, setPrompt] = useState('')
  const [result, setResult] = useState<RouteResponse | null>(null)
  const resultRef = useRef<HTMLDivElement>(null)
  const defaultsApplied = useRef(false)

  useEffect(() => {
    if (!system || defaultsApplied.current) return
    defaultsApplied.current = true
    setTemperature(system.default_temperature)
    setTopP(system.default_top_p)
    setMaxTokens(system.default_max_tokens)
  }, [system])

  const effectiveModel = mode === 'manual' && provider && modelName ? { provider, model: modelName } : defaultModel
  const selectedValue = mode === 'manual' && provider && modelName ? `${provider}::${modelName}` : 'auto'
  const activeModel = models.find(
    (entry) => entry.provider === effectiveModel?.provider && entry.model === effectiveModel?.model,
  )

  // If a discovered BYOK model disappears (key cleared), fall back to Auto
  // instead of leaving a manual target that no longer exists.
  useEffect(() => {
    if (mode !== 'manual' || !provider || !modelName) return
    if (models.some((entry) => entry.provider === provider && entry.model === modelName)) return
    setMode('auto')
    setProvider(null)
    setModelName(null)
  }, [mode, provider, modelName, models])

  const mutation = useMutation({
    mutationFn: (request: RouteRequest) => routePrompt(request, byok.apiKey),
    onSuccess: (data) => {
      setResult(data)
      if (data.status === 'success') {
        toast.success(`Answered by ${data.final_model} in ${formatMs(data.latency_ms)}`)
      } else {
        toast.error(data.error_message ? data.error_message.slice(0, 140) : 'Generation failed.')
      }
      requestAnimationFrame(() => resultRef.current?.scrollIntoView({ behavior: 'smooth', block: 'start' }))
    },
    onError: (error) => {
      toast.error(error instanceof Error ? error.message : 'Request failed.')
    },
  })

  const changeMode = (next: string) => {
    const nextMode = next as RoutingMode
    setMode(nextMode)
    if (nextMode === 'manual' && (!provider || !modelName)) {
      const target = defaultModel
      if (target) {
        setProvider(target.provider)
        setModelName(target.model)
      }
    }
  }

  const changeModel = (value: string) => {
    if (value === 'auto') {
      setMode('auto')
      setProvider(null)
      setModelName(null)
      return
    }
    const [nextProvider, ...rest] = value.split('::')
    setMode('manual')
    setProvider(nextProvider)
    setModelName(rest.join('::'))
  }

  const reset = () => {
    setMode('auto')
    setProvider(null)
    setModelName(null)
    setTemperature(system?.default_temperature ?? 0.2)
    setTopP(system?.default_top_p ?? 0.9)
    setMaxTokens(system?.default_max_tokens ?? 512)
    setSystemPrompt('')
    setAllowFallback(true)
    setPrompt('')
    setResult(null)
  }

  const submit = () => {
    const trimmed = prompt.trim()
    if (!trimmed || mutation.isPending) return
    mutation.mutate({
      prompt: trimmed,
      mode,
      provider: mode === 'manual' ? provider : null,
      model: mode === 'manual' ? modelName : null,
      allow_fallback: allowFallback,
      system_prompt: systemPrompt.trim() || null,
      temperature,
      max_tokens: maxTokens,
      top_p: topP,
    })
  }

  const copyResponse = async () => {
    if (!result) return
    try {
      await navigator.clipboard.writeText(result.response_text)
      toast.success('Response copied to clipboard')
    } catch {
      toast.error('Clipboard is not available in this browser.')
    }
  }

  const availableCount = models.filter((model) => model.available).length
  const maxPromptLength = system?.max_prompt_length ?? 4000

  return (
    <div className="space-y-4">
      <div className="grid gap-4 md:grid-cols-[280px_minmax(0,1fr)] md:items-start">
        <aside className="space-y-3 lg:sticky lg:top-[76px] lg:self-start">
          <Card className="p-4">
            <div className="mb-4 flex items-center justify-between">
              <span className="text-[10px] font-medium uppercase tracking-[0.18em] text-foreground/50">Configuration</span>
              <button
                type="button"
                onClick={reset}
                className="rounded-full p-1 text-foreground/45 transition-colors hover:bg-foreground/[0.06] hover:text-foreground/70"
                aria-label="Reset configuration"
              >
                <RotateCcw className="size-3.5" />
              </button>
            </div>

            <div className="space-y-4">
              <div className="space-y-1.5">
                <Label>Routing mode</Label>
                <Tabs value={mode} onValueChange={changeMode} className="w-full">
                  <TabsList className="mt-1 w-full">
                    <TabsTrigger value="auto" className="flex-1">
                      Auto
                    </TabsTrigger>
                    <TabsTrigger value="manual" className="flex-1">
                      Manual
                    </TabsTrigger>
                  </TabsList>
                </Tabs>
                <p className="text-[10px] leading-relaxed text-foreground/45">
                  {mode === 'auto'
                    ? 'The classifier and routing policy choose the target.'
                    : 'Your target overrides the routing policy.'}
                </p>
              </div>

              <div className="space-y-1.5">
                <Label>Model</Label>
                <Select value={selectedValue} onValueChange={changeModel}>
                  <SelectTrigger>
                    <SelectValue placeholder="Select a model" />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="auto">Auto — router decides</SelectItem>
                    {models.map((entry) => (
                      <SelectItem
                        key={`${entry.provider}::${entry.model}`}
                        value={`${entry.provider}::${entry.model}`}
                      >
                        {providerLabel(entry.provider)} · {entry.model} {entry.available ? '' : '· unavailable'}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
                <div className="flex items-center gap-2 text-[10px] text-foreground/45">
                  <span
                    className={cn(
                      'size-1.5 rounded-full',
                      activeModel?.available ? 'bg-emerald-400' : 'bg-amber-400',
                    )}
                  />
                  {activeModel
                    ? activeModel.available
                      ? `${activeModel.kind} · reachable`
                      : activeModel.detail
                    : 'Checking targets…'}
                </div>
                {byok.apiKey && (
                  <p className="text-[10px] leading-relaxed text-brand/65">
                    Your API key is {byok.validated ? 'verified' : 'loaded'} for this tab
                    {byok.models.length ? ` · ${byok.models.length} discovered models` : ''}. Cloud
                    requests use it instead of the server key.
                  </p>
                )}
              </div>

              <div className="h-px bg-foreground/[0.06]" />

              <SliderRow
                label="Temperature"
                value={temperature}
                display={temperature.toFixed(2)}
                min={0}
                max={2}
                step={0.05}
                onChange={setTemperature}
              />
              <SliderRow
                label="Max tokens"
                value={maxTokens}
                display={formatNumber(maxTokens)}
                min={16}
                max={2048}
                step={16}
                onChange={setMaxTokens}
              />
              <SliderRow
                label="Top-P"
                value={topP}
                display={topP.toFixed(2)}
                min={0}
                max={1}
                step={0.01}
                onChange={setTopP}
              />

              <div className="h-px bg-foreground/[0.06]" />

              <div className="space-y-1.5">
                <Label htmlFor="system-prompt">System prompt</Label>
                <Textarea
                  id="system-prompt"
                  value={systemPrompt}
                  onChange={(event) => setSystemPrompt(event.target.value)}
                  placeholder="Optional instructions for the model…"
                  maxLength={4000}
                  className="min-h-[64px] text-[12px]"
                />
              </div>

              <div className="flex items-center justify-between gap-3 rounded-xl border border-foreground/[0.06] bg-card px-3 py-2.5">
                <div>
                  <div className="text-[11.5px] text-foreground/65">Allow fallback</div>
                  <div className="mt-0.5 text-[10px] text-foreground/45">One bounded retry on eligible failures.</div>
                </div>
                <Switch checked={allowFallback} onCheckedChange={setAllowFallback} aria-label="Allow fallback" />
              </div>
            </div>
          </Card>

          <div className="rounded-2xl border border-foreground/[0.06] bg-card p-3.5 text-[10px] leading-relaxed text-foreground/45">
            <div className="flex items-center gap-1.5 text-foreground/55">
              <Info className="size-3" />
              Runtime notes
            </div>
            <ul className="mt-2 space-y-1.5">
              <li>
                Context window is capped at{' '}
                <span className="font-mono text-foreground/55">{formatNumber(system?.ollama_num_ctx ?? 4096)}</span>{' '}
                tokens for the local model.
              </li>
              <li>
                Prompts {system?.store_prompts ? 'are stored locally' : 'are not stored'} in the SQLite request log.
              </li>
              <li>
                {byok.apiKey
                  ? 'Cloud requests use the API key connected in this tab.'
                  : 'Cloud requests use the server-side API key when one is configured.'}
              </li>
              <li>Local generation can take several seconds on a 4 GB GPU.</li>
              <li>Provider failures return HTTP 200 with <span className="font-mono">status: failure</span>.</li>
            </ul>
          </div>
        </aside>

        {/* ── Playground surface ────────────────────────── */}
        <section className="relative flex min-h-[calc(100vh-150px)] flex-col overflow-hidden rounded-[24px] border border-foreground/[0.06] bg-card shadow-card">
          <div className="dot-grid dot-grid-mask pointer-events-none absolute inset-0 opacity-25" />

          <div className="relative flex items-center justify-between border-b border-foreground/[0.06] px-4 py-2.5">
            <div className="flex items-center gap-1 rounded-full border border-foreground/[0.07] bg-card p-0.5">
              <span className="rounded-full bg-foreground/[0.08] px-3 py-1 text-[11px] font-medium text-foreground">Text</span>
              <span className="cursor-not-allowed px-3 py-1 text-[11px] text-foreground/45" title="Only text generation is implemented">
                Image
              </span>
            </div>
            <div className="flex items-center gap-3 text-[10px] text-foreground/45">
              <span className="inline-flex items-center gap-1.5">
                <StatusDot ok={availableCount > 0} />
                {modelsQuery.isLoading
                  ? 'checking targets…'
                  : modelsQuery.isError
                    ? 'registry unreachable'
                    : `${availableCount} of ${models.length} targets ready`}
              </span>
              <span className="h-3 w-px bg-foreground/10" />
              <span className="inline-flex items-center gap-1.5 font-mono">
                <Sparkles className="size-3 text-brand/50" />
                {mode === 'auto' ? 'auto-route' : `${providerLabel(provider)} · ${modelName}`}
              </span>
            </div>
          </div>

          <div ref={resultRef} className="relative flex-1 overflow-y-auto px-4 py-6 sm:px-6">
            <div className="mx-auto w-full max-w-3xl">
              {mutation.isPending && (
                <div className="flex min-h-[420px] flex-col items-center justify-center text-center">
                  <div className="relative flex size-14 items-center justify-center rounded-2xl border border-brand/20 bg-brand/[0.06]">
                    <Loader2 className="size-5 animate-spin text-brand" />
                    <div className="absolute inset-0 -z-10 rounded-2xl bg-brand/20 blur-2xl" />
                  </div>
                  <h2 className="mt-5 text-[16px] font-medium text-foreground/85">Routing your prompt</h2>
                  <p className="mt-1.5 max-w-xs text-[11.5px] leading-relaxed text-foreground/50">
                    Classifying the task, selecting a target, and generating a response. Local inference
                    may take several seconds.
                  </p>
                  <div className="mt-6 flex items-center gap-2 text-[10px] text-foreground/45">
                    <span className="size-1.5 animate-pulse rounded-full bg-brand/70" />
                    <span className="size-1.5 animate-pulse rounded-full bg-brand/45 [animation-delay:200ms]" />
                    <span className="size-1.5 animate-pulse rounded-full bg-brand/25 [animation-delay:400ms]" />
                  </div>
                </div>
              )}

              {!mutation.isPending && mutation.isError && (
                <div className="flex min-h-[420px] flex-col items-center justify-center text-center">
                  <div className="flex size-12 items-center justify-center rounded-2xl border border-red-500/20 bg-red-400/[0.06]">
                    <AlertCircle className="size-5 text-red-400/80" />
                  </div>
                  <h2 className="mt-4 text-[15px] font-medium text-foreground/85">The request did not complete</h2>
                  <p className="mt-1.5 max-w-md text-[12px] leading-relaxed text-foreground/55">
                    {mutation.error instanceof Error ? mutation.error.message : 'Unknown transport error.'}
                  </p>
                  <Button variant="outline" size="sm" className="mt-5" onClick={submit}>
                    Try again
                  </Button>
                </div>
              )}

              {!mutation.isPending && !mutation.isError && !result && (
                <div className="flex min-h-[420px] flex-col items-center justify-center text-center">
                  <div className="relative mb-5 flex size-14 items-center justify-center rounded-2xl border border-foreground/[0.08] bg-card">
                    <LogoMark className="size-8" />
                  </div>
                  <h2 className="text-[30px] font-medium tracking-[-0.04em] text-foreground sm:text-[36px]">Playground</h2>
                  <p className="mt-2 max-w-sm text-[12.5px] leading-relaxed text-foreground/55">
                    Send a prompt to watch MavRoutiq classify it, pick a model, and generate a response.
                  </p>

                  <div className="mt-9 grid w-full gap-2.5 sm:grid-cols-3">
                    {PRESETS.map((preset) => (
                      <button
                        key={preset.title}
                        type="button"
                        onClick={() => setPrompt(preset.prompt)}
                        className="group rounded-2xl border border-foreground/[0.07] bg-card p-4 text-left transition-all hover:-translate-y-0.5 hover:border-foreground/[0.14] hover:bg-foreground/[0.04]"
                      >
                        <div className="flex size-8 items-center justify-center rounded-lg border border-foreground/[0.07] bg-card transition-colors group-hover:border-brand/25 group-hover:bg-brand/[0.06]">
                          <preset.icon className="size-4 text-foreground/55 transition-colors group-hover:text-brand/80" />
                        </div>
                        <div className="mt-3 text-[12px] font-medium text-foreground/75">{preset.title}</div>
                        <div className="mt-1 text-[10.5px] leading-relaxed text-foreground/45">{preset.description}</div>
                      </button>
                    ))}
                  </div>

                  <div className="mt-8 flex items-center gap-2 text-[10px] text-foreground/40">
                    <span>Auto-routed by default</span>
                    <span className="size-0.5 rounded-full bg-foreground/20" />
                    <span>Stateless requests</span>
                    <span className="size-0.5 rounded-full bg-foreground/20" />
                    <span>No fabricated metrics</span>
                  </div>
                </div>
              )}

              {!mutation.isPending && !mutation.isError && result && (
                <div className="space-y-4">
                  <div className="flex items-start justify-between gap-3">
                    <div className="flex items-center gap-2.5">
                      <div className="flex size-8 items-center justify-center rounded-full border border-foreground/[0.08] bg-card">
                        <LogoMark className="size-5" />
                      </div>
                      <div>
                        <div className="flex items-center gap-2">
                          <span className="text-[12.5px] font-medium text-foreground/85">MavRoutiq</span>
                          <Badge variant={result.status === 'success' ? 'success' : 'destructive'}>
                            {result.status}
                          </Badge>
                          {result.fallback_used && <Badge variant="warning">fallback</Badge>}
                        </div>
                        <div className="mt-0.5 flex items-center gap-2 text-[10px] text-foreground/45">
                          <span className="font-mono">{providerLabel(result.final_provider)} · {result.final_model}</span>
                          <span className="size-0.5 rounded-full bg-foreground/20" />
                          <span>{formatMs(result.latency_ms)}</span>
                          <span className="size-0.5 rounded-full bg-foreground/20" />
                          <span>{titleCase(result.category)}</span>
                        </div>
                      </div>
                    </div>
                    <div className="flex shrink-0 items-center gap-1">
                      <Button variant="ghost" size="icon-sm" onClick={copyResponse} aria-label="Copy response">
                        <Copy className="size-3.5" />
                      </Button>
                      <Button
                        variant="ghost"
                        size="icon-sm"
                        onClick={() => {
                          setResult(null)
                          setPrompt('')
                        }}
                        aria-label="Clear response"
                      >
                        <Eraser className="size-3.5" />
                      </Button>
                    </div>
                  </div>

                  {result.status === 'failure' && (
                    <div className="rounded-xl border border-red-500/15 bg-red-400/[0.04] p-4">
                      <div className="flex items-center gap-2 text-[12px] font-medium text-red-400/90">
                        <AlertCircle className="size-4" />
                        {result.error_type ?? 'Provider error'}
                      </div>
                      <p className="mt-1.5 text-[11.5px] leading-relaxed text-foreground/55">
                        {result.error_message ?? result.response_text}
                      </p>
                      <p className="mt-2 text-[10px] leading-relaxed text-foreground/45">
                        Provider failures are intentionally surfaced instead of being masked as success. Check
                        the Models page for live target availability.
                      </p>
                    </div>
                  )}

                  {result.status === 'success' && (
                    <div className="rounded-2xl border border-foreground/[0.07] bg-card p-4 sm:p-5">
                      <div className="markdown">
                        <Markdown remarkPlugins={[remarkGfm]}>{result.response_text}</Markdown>
                      </div>
                    </div>
                  )}

                  <RoutingTrace result={result} />

                  <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-foreground/[0.06] bg-card px-3.5 py-2.5">
                    <div className="flex flex-wrap items-center gap-2 text-[10px] text-foreground/45">
                      <Badge variant="muted">{titleCase(result.routing_mode)}</Badge>
                      <span>{result.input_tokens ?? '—'} input tokens</span>
                      <span className="size-0.5 rounded-full bg-foreground/15" />
                      <span>{result.output_tokens ?? '—'} output tokens</span>
                      <span className="size-0.5 rounded-full bg-foreground/15" />
                      <span className="font-mono">{result.request_id.slice(0, 8)}</span>
                    </div>
                    <Button variant="outline" size="sm" onClick={() => setResult(null)}>
                      <RotateCcw className="size-3.5" /> New prompt
                    </Button>
                  </div>

                  <p className="text-center text-[9.5px] leading-relaxed text-foreground/40">
                    This is a single, stateless request. Previous prompts are not sent as conversation context.
                  </p>
                </div>
              )}
            </div>
          </div>

          {/* Composer */}
          <div className="relative border-t border-foreground/[0.06] bg-background/80 p-3 backdrop-blur sm:p-4">
            <div className="mx-auto w-full max-w-3xl">
              <div className="rounded-2xl border border-foreground/[0.09] bg-card p-2 transition-colors focus-within:border-foreground/[0.18]">
                <Textarea
                  value={prompt}
                  onChange={(event) => setPrompt(event.target.value.slice(0, maxPromptLength))}
                  onKeyDown={(event) => {
                    if (event.key === 'Enter' && !event.shiftKey) {
                      event.preventDefault()
                      submit()
                    }
                  }}
                  placeholder="Ask anything. Enter to send, Shift+Enter for a new line."
                  className="min-h-[56px] resize-none border-0 bg-transparent px-2 py-2 text-[13px] focus:border-0 focus:bg-transparent"
                  disabled={mutation.isPending}
                />
                <div className="flex items-center justify-between gap-2 px-1 pt-1">
                  <div className="flex items-center gap-2 text-[9.5px] text-foreground/45">
                    <span className="font-mono">
                      {prompt.length}/{maxPromptLength}
                    </span>
                    <span className="hidden sm:inline">·</span>
                    <span className="hidden sm:inline">
                      {mode === 'auto' ? 'router selects target' : 'manual target'}
                    </span>
                  </div>
                  <Button
                    variant="accent"
                    size="icon"
                    onClick={submit}
                    disabled={!prompt.trim() || mutation.isPending}
                    aria-label="Send prompt"
                    className="size-8"
                  >
                    {mutation.isPending ? (
                      <Loader2 className="size-4 animate-spin" />
                    ) : (
                      <ArrowUp className="size-4" />
                    )}
                  </Button>
                </div>
              </div>
              <div className="mt-2 flex items-center justify-between gap-2 px-1 text-[9.5px] text-foreground/40">
                <span className="flex items-center gap-1.5">
                  <StatusDot ok={availableCount > 0} />
                  {mode === 'auto' ? 'Automatic routing' : 'Manual override'} · fallback{' '}
                  {allowFallback ? 'enabled' : 'disabled'}
                </span>
                <span className="font-mono">{modelName ?? defaultModel?.model ?? 'no model'}</span>
              </div>
            </div>
          </div>
        </section>
      </div>

      <div className="flex items-center justify-center gap-2 pb-1 text-[9.5px] text-foreground/40">
        <Check className="size-3" />
        Responses are generated by configured providers. MavRoutiq does not fabricate model output.
      </div>
    </div>
  )
}
