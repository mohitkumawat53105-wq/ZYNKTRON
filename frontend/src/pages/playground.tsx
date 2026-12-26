import { useQuery } from '@tanstack/react-query'
import {
  AlertCircle,
  ArrowUp,
  BarChart3,
  Code2,
  Copy,
  Lightbulb,
  Loader2,
  Plus,
  RotateCcw,
  SlidersHorizontal,
  Sparkles,
  Trash2,
} from 'lucide-react'
import { useEffect, useMemo, useRef, useState } from 'react'
import Markdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import { toast } from 'sonner'

import { LogoMark } from '@/components/common/brand'
import { StatusDot } from '@/components/common/status'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog'
import { Label } from '@/components/ui/label'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { Slider } from '@/components/ui/slider'
import { Switch } from '@/components/ui/switch'
import { Tabs, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { Textarea } from '@/components/ui/input'
import { fetchModels, fetchSystemInfo, type ModelInfo, type RoutingMode, type SystemInfo } from '@/lib/api'
import { useByok } from '@/lib/byok'
import { useChat } from '@/lib/chat'
import type { ChatMessage, ChatSettings } from '@/lib/chat-store'
import { formatMs, formatNumber, providerLabel, titleCase } from '@/lib/format'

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
    <div className="space-y-2.5">
      <div className="flex items-center justify-between">
        <Label>{label}</Label>
        <span className="rounded bg-foreground/[0.05] px-1.5 py-0.5 font-mono text-[9.5px] text-foreground/55">
          {display}
        </span>
      </div>
      <Slider value={[value]} min={min} max={max} step={step} onValueChange={(next) => onChange(next[0] ?? value)} />
    </div>
  )
}

function ParameterDialog({
  open,
  onOpenChange,
  models,
  system,
  settings,
  updateSettings,
  resetSettings,
  changeMode,
  changeModel,
  selectedValue,
}: {
  open: boolean
  onOpenChange: (open: boolean) => void
  models: ModelInfo[]
  system?: SystemInfo
  settings: ChatSettings
  updateSettings: (patch: Partial<ChatSettings>) => void
  resetSettings: () => void
  changeMode: (next: string) => void
  changeModel: (value: string) => void
  selectedValue: string
}) {
  const byok = useByok()

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-xl">
        <DialogHeader>
          <DialogTitle>Run parameters</DialogTitle>
          <DialogDescription>
            These settings apply to new messages in this tab. They are not sent as conversation history.
          </DialogDescription>
        </DialogHeader>

        <div className="mt-6 space-y-6">
          <div className="space-y-3">
            <div className="label-mono">Routing</div>
            <Tabs value={settings.mode} onValueChange={changeMode} className="w-full">
              <TabsList className="w-full">
                <TabsTrigger value="auto" className="flex-1">
                  Auto
                </TabsTrigger>
                <TabsTrigger value="manual" className="flex-1">
                  Manual
                </TabsTrigger>
              </TabsList>
            </Tabs>
            <Select value={selectedValue} onValueChange={changeModel}>
              <SelectTrigger>
                <SelectValue placeholder="Select a model" />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="auto">Auto — router decides</SelectItem>
                {models.map((entry) => (
                  <SelectItem key={`${entry.provider}::${entry.model}`} value={`${entry.provider}::${entry.model}`}>
                    {providerLabel(entry.provider)} · {entry.model} {entry.available ? '' : '· unavailable'}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
            <p className="text-[10.5px] leading-relaxed text-foreground/40">
              {settings.mode === 'auto'
                ? byok.apiKey && byok.provider
                  ? `The classifier and decision engine choose among ${providerLabel(byok.provider)} targets while your tab key is connected.`
                  : 'The classifier and decision engine choose among the active cloud targets.'
                : 'Your target overrides the routing policy.'}
              {byok.apiKey && byok.provider && (
                <>
                  {' '}
                  Your {providerLabel(byok.provider)} tab key is {byok.validated ? 'verified' : 'loaded'} and is
                  forwarded only to {providerLabel(byok.provider)} targets.
                </>
              )}
            </p>
          </div>

          <div className="h-px bg-foreground/[0.07]" />

          <div className="space-y-5">
            <div className="label-mono">Generation</div>
            <SliderRow
              label="Temperature"
              value={settings.temperature}
              display={settings.temperature.toFixed(2)}
              min={0}
              max={2}
              step={0.05}
              onChange={(temperature) => updateSettings({ temperature })}
            />
            <SliderRow
              label="Max tokens"
              value={settings.maxTokens}
              display={formatNumber(settings.maxTokens)}
              min={16}
              max={2048}
              step={16}
              onChange={(maxTokens) => updateSettings({ maxTokens })}
            />
            <SliderRow
              label="Top-P"
              value={settings.topP}
              display={settings.topP.toFixed(2)}
              min={0}
              max={1}
              step={0.01}
              onChange={(topP) => updateSettings({ topP })}
            />
          </div>

          <div className="h-px bg-foreground/[0.07]" />

          <div className="space-y-2">
            <Label htmlFor="system-prompt">System prompt</Label>
            <Textarea
              id="system-prompt"
              value={settings.systemPrompt}
              onChange={(event) => updateSettings({ systemPrompt: event.target.value.slice(0, 4000) })}
              placeholder="Optional instructions for the model…"
              maxLength={4000}
              className="min-h-[76px] text-[12px]"
            />
          </div>

          <div className="flex items-center justify-between gap-3 rounded-lg border border-foreground/[0.07] bg-foreground/[0.02] px-3.5 py-3">
            <div>
              <div className="text-[11.5px] text-foreground/65">Allow fallback</div>
              <div className="mt-0.5 text-[10px] text-foreground/40">One bounded retry on eligible failures.</div>
            </div>
            <Switch
              checked={settings.allowFallback}
              onCheckedChange={(allowFallback) => updateSettings({ allowFallback })}
              aria-label="Allow fallback"
            />
          </div>

          <div className="rounded-lg border border-foreground/[0.07] bg-foreground/[0.02] px-3.5 py-3 text-[10px] leading-relaxed text-foreground/40">
            <div className="mb-1.5 flex items-center gap-1.5 text-foreground/60">
              <Sparkles className="size-3" />
              Runtime notes
            </div>
            <p>
              Defaults are capped at {formatNumber(system?.default_max_tokens ?? 512)} output tokens per
              request (server max {formatNumber(system?.max_output_tokens ?? 2048)}). Prompts are{' '}
              {system?.store_prompts ? 'stored in SQLite on this server' : 'not stored in SQLite'}.
              {byok.apiKey && byok.provider
                ? ` Your ${providerLabel(byok.provider)} tab key is forwarded only to ${providerLabel(byok.provider)} targets; other providers use server credentials when configured.`
                : ' Cloud requests use server credentials when configured.'}
            </p>
          </div>
        </div>

        <DialogFooter>
          <Button variant="ghost" size="sm" onClick={resetSettings}>
            <RotateCcw className="size-3.5" />
            Reset defaults
          </Button>
          <Button variant="outline" size="sm" onClick={() => onOpenChange(false)}>
            Done
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}

function PendingAnswer() {
  return (
    <div className="space-y-2.5 py-1" aria-live="polite">
      <div className="flex items-center gap-2 text-[11.5px] text-foreground/45">
        <Loader2 className="size-3.5 animate-spin text-brand/70" />
        Classifying, routing, and generating…
      </div>
      <div className="space-y-1.5">
        <div className="h-2 w-[78%] rounded bg-foreground/[0.05]" />
        <div className="h-2 w-[62%] rounded bg-foreground/[0.04]" />
        <div className="h-2 w-[44%] rounded bg-foreground/[0.03]" />
      </div>
    </div>
  )
}

function ChatMessageView({
  message,
  sending,
  onCopy,
  onRetry,
}: {
  message: ChatMessage
  sending: boolean
  onCopy: (text: string) => void
  onRetry: () => void
}) {
  if (message.role === 'user') {
    return (
      <div className="flex justify-end">
        <div className="max-w-[88%] whitespace-pre-wrap rounded-2xl rounded-br-md border border-foreground/[0.08] bg-secondary px-4 py-3 text-[13px] leading-relaxed text-foreground/85">
          {message.content}
        </div>
      </div>
    )
  }

  const response = message.response
  const providerFailure = response?.status === 'failure'
  const answerText = response?.response_text ?? message.content

  return (
    <div className="flex gap-3">
      <div className="mt-0.5 flex size-7 shrink-0 items-center justify-center rounded-md border border-foreground/[0.08] bg-card">
        <LogoMark className="size-4" />
      </div>
      <div className="min-w-0 flex-1">
        <div className="flex flex-wrap items-center gap-x-2 gap-y-1">
          <span className="text-[11px] font-medium tracking-[0.01em] text-foreground/70">ZYNKTRON</span>
          {message.status === 'pending' && <Badge variant="muted">routing</Badge>}
          {message.status === 'error' && <Badge variant="destructive">failed</Badge>}
          {response?.fallback_used && <Badge variant="warning">fallback</Badge>}
          {response && (
            <span className="text-[10px] text-foreground/30">
              {providerLabel(response.final_provider)} · {response.final_model} · {formatMs(response.latency_ms)} ·{' '}
              {titleCase(response.category)}
            </span>
          )}
        </div>

        <div className="mt-2.5">
          {message.status === 'pending' ? (
            <PendingAnswer />
          ) : message.status === 'error' ? (
            <div className="rounded-lg border border-red-400/15 bg-red-400/[0.03] p-3.5">
              <div className="flex items-center gap-2 text-[11.5px] font-medium text-red-300/90">
                <AlertCircle className="size-3.5" />
                {response?.error_type ?? 'Request failed'}
              </div>
              <p className="mt-1.5 text-[11.5px] leading-relaxed text-foreground/55">
                {message.error ?? response?.error_message ?? 'The provider did not return a response.'}
              </p>
              <div className="mt-3 flex items-center gap-2">
                <Button variant="outline" size="sm" onClick={onRetry} disabled={sending}>
                  <RotateCcw className="size-3" />
                  Retry
                </Button>
                <span className="text-[9.5px] text-foreground/30">Retries the same prompt with the current settings.</span>
              </div>
            </div>
          ) : providerFailure ? (
            <div className="rounded-lg border border-red-400/15 bg-red-400/[0.03] p-3.5 text-[11.5px] leading-relaxed text-foreground/55">
              {answerText}
            </div>
          ) : (
            <div className="markdown">
              <Markdown remarkPlugins={[remarkGfm]}>{answerText}</Markdown>
            </div>
          )}
        </div>

        {message.status === 'done' && !providerFailure && (
          <div className="mt-2 flex items-center gap-1">
            <Button
              variant="ghost"
              size="icon-sm"
              onClick={() => onCopy(answerText)}
              aria-label="Copy response"
              title="Copy response"
            >
              <Copy className="size-3" />
            </Button>
            <span className="font-mono text-[9px] text-foreground/20">
              {response?.input_tokens ?? '—'} in · {response?.output_tokens ?? '—'} out
            </span>
          </div>
        )}
      </div>
    </div>
  )
}

export function PlaygroundPage() {
  const modelsQuery = useQuery({ queryKey: ['models'], queryFn: fetchModels })
  const systemQuery = useQuery({ queryKey: ['system-info'], queryFn: fetchSystemInfo })
  const byok = useByok()
  const {
    activeThread,
    activeThreadId,
    draft,
    settings,
    sending,
    newChat,
    deleteThread,
    setDraft,
    updateSettings,
    applyDefaults,
    resetSettings,
    sendPrompt,
    retryAssistant,
  } = useChat()

  const [settingsOpen, setSettingsOpen] = useState(false)
  const textareaRef = useRef<HTMLTextAreaElement>(null)
  const bottomRef = useRef<HTMLDivElement>(null)
  const defaultsApplied = useRef(false)

  const configuredModels = modelsQuery.data?.models
  const discoveredProvider = byok.provider ?? 'openai'
  const models = useMemo(() => {
    const base = configuredModels ?? []
    const seen = new Set(base.map((model) => `${model.provider}::${model.model}`))
    const discovered = byok.models
      .filter((model) => !seen.has(`${discoveredProvider}::${model.id}`))
      .map<ModelInfo>((model) => ({
        provider: discoveredProvider,
        model: model.id,
        available: true,
        kind: 'cloud',
        configured: true,
        enabled: true,
        reachable: true,
        verification: 'provider_model_listing',
        role: 'your key',
        tier: null,
        is_default: false,
        context_window: null,
        base_url: byok.baseUrl,
        detail: 'Listed for your API key. Chat compatibility is verified when you run a request.',
      }))
    return [...base, ...discovered]
  }, [configuredModels, byok.models, byok.baseUrl, discoveredProvider])

  const system = systemQuery.data
  const defaultModel =
    models.find((model) => model.is_default) ?? models.find((model) => model.available) ?? models[0]

  useEffect(() => {
    if (!system || defaultsApplied.current) return
    defaultsApplied.current = true
    applyDefaults({
      temperature: system.default_temperature,
      maxTokens: system.default_max_tokens,
      topP: system.default_top_p,
    })
  }, [system, applyDefaults])

  const selectedValue =
    settings.mode === 'manual' && settings.provider && settings.model
      ? `${settings.provider}::${settings.model}`
      : 'auto'

  const activeModel = models.find(
    (entry) =>
      entry.provider === (settings.mode === 'manual' && settings.provider ? settings.provider : defaultModel?.provider) &&
      entry.model === (settings.mode === 'manual' && settings.model ? settings.model : defaultModel?.model),
  )

  useEffect(() => {
    if (!modelsQuery.isSuccess || !models.length) return
    if (settings.mode !== 'manual' || !settings.provider || !settings.model) return
    if (models.some((entry) => entry.provider === settings.provider && entry.model === settings.model)) return
    updateSettings({ mode: 'auto', provider: null, model: null })
  }, [settings.mode, settings.provider, settings.model, models, modelsQuery.isSuccess, updateSettings])

  const messageCount = activeThread?.messages.length ?? 0
  const lastThreadId = useRef<string | null>(null)
  useEffect(() => {
    const node = bottomRef.current
    if (!node) return
    const threadChanged = lastThreadId.current !== activeThreadId
    lastThreadId.current = activeThreadId
    node.scrollIntoView({ behavior: threadChanged ? 'auto' : 'smooth', block: 'end' })
  }, [messageCount, activeThreadId, sending])

  useEffect(() => {
    const focus = () => textareaRef.current?.focus()
    window.addEventListener('zynktron:focus-composer', focus)
    return () => window.removeEventListener('zynktron:focus-composer', focus)
  }, [])

  useEffect(() => {
    const textarea = textareaRef.current
    if (!textarea) return
    textarea.style.height = '0px'
    textarea.style.height = `${Math.min(textarea.scrollHeight, 180)}px`
  }, [draft])

  const changeMode = (next: string) => {
    const nextMode = next as RoutingMode
    if (nextMode === 'manual' && (!settings.provider || !settings.model)) {
      if (defaultModel) {
        updateSettings({ mode: 'manual', provider: defaultModel.provider, model: defaultModel.model })
      } else {
        updateSettings({ mode: 'manual' })
      }
      return
    }
    updateSettings({ mode: nextMode })
  }

  const changeModel = (value: string) => {
    if (value === 'auto') {
      updateSettings({ mode: 'auto', provider: null, model: null })
      return
    }
    const [nextProvider, ...rest] = value.split('::')
    updateSettings({ mode: 'manual', provider: nextProvider, model: rest.join('::') })
  }

  const submit = () => {
    const trimmed = draft.trim()
    if (!trimmed || sending) return
    sendPrompt(trimmed)
  }

  const copyText = async (text: string) => {
    try {
      await navigator.clipboard.writeText(text)
      toast.success('Response copied to clipboard')
    } catch {
      toast.error('Clipboard is not available in this browser.')
    }
  }

  const maxPromptLength = system?.max_prompt_length ?? 4000
  const availableCount = models.filter((model) => model.available).length
  const hasMessages = Boolean(activeThread && activeThread.messages.length > 0)

  return (
    <div className="flex h-full flex-col">
      <div className="flex h-14 shrink-0 items-center justify-between gap-3 border-b border-foreground/[0.07] px-4 sm:px-6">
        <div className="flex min-w-0 items-center gap-2.5">
          <span className="truncate text-[12px] font-medium text-foreground/75" title={activeThread?.title ?? 'New chat'}>
            {activeThread?.title ?? 'New chat'}
          </span>
          <Badge variant="muted">{settings.mode === 'auto' ? 'Auto' : 'Manual'}</Badge>
          {sending && (
            <span className="inline-flex items-center gap-1.5 text-[10px] text-brand/80">
              <Loader2 className="size-3 animate-spin" />
              routing
            </span>
          )}
        </div>
        <div className="flex shrink-0 items-center gap-1">
          <Button
            variant="ghost"
            size="sm"
            onClick={() => setSettingsOpen(true)}
            className="hidden px-2 text-[10.5px] text-foreground/45 sm:inline-flex"
          >
            <SlidersHorizontal className="size-3.5" />
            Parameters
          </Button>
          <Button
            variant="ghost"
            size="icon-sm"
            onClick={() => setSettingsOpen(true)}
            aria-label="Run parameters"
            className="sm:hidden"
          >
            <SlidersHorizontal className="size-3.5" />
          </Button>
          <Button variant="ghost" size="icon-sm" onClick={newChat} aria-label="New chat" className="lg:hidden">
            <Plus className="size-3.5" />
          </Button>
          {hasMessages && activeThread && (
            <Button
              variant="ghost"
              size="icon-sm"
              onClick={() => {
                if (window.confirm(`Delete “${activeThread.title}” from this tab?`)) {
                  deleteThread(activeThread.id)
                }
              }}
              aria-label="Delete this chat"
              title="Delete this chat"
            >
              <Trash2 className="size-3.5" />
            </Button>
          )}
        </div>
      </div>

      <div className="min-h-0 flex-1 overflow-y-auto">
        <div className="mx-auto w-full max-w-3xl px-4 py-8 sm:px-6">
          {!hasMessages ? (
            <div className="flex min-h-[calc(100dvh-19rem)] flex-col items-center justify-center text-center">
              <div className="mb-5 flex size-12 items-center justify-center rounded-xl border border-foreground/[0.09] bg-card">
                <LogoMark className="size-6" />
              </div>
              <div className="label-mono text-brand/70">Playground</div>
              <h1 className="mt-3 max-w-lg font-display text-[34px] font-normal leading-[1.03] tracking-[-0.04em] text-foreground sm:text-[42px]">
                Ask once.
                <br />
                <span className="text-foreground/40">Route well.</span>
              </h1>
              <p className="mt-4 max-w-md text-[12.5px] leading-relaxed text-foreground/50">
                Send a prompt. ZYNKTRON classifies it, chooses a target, and returns the answer with the model and
                latency attached.
              </p>

              <div className="mt-8 grid w-full gap-2.5 sm:grid-cols-3">
                {PRESETS.map((preset) => (
                  <button
                    key={preset.title}
                    type="button"
                    onClick={() => {
                      setDraft(preset.prompt)
                      requestAnimationFrame(() => textareaRef.current?.focus())
                    }}
                    className="group rounded-xl border border-foreground/[0.08] bg-card p-4 text-left transition-all hover:-translate-y-0.5 hover:border-foreground/[0.16] hover:bg-foreground/[0.025]"
                  >
                    <div className="flex size-7 items-center justify-center rounded-md border border-foreground/[0.08] bg-foreground/[0.03]">
                      <preset.icon className="size-3.5 text-foreground/45 transition-colors group-hover:text-brand/80" />
                    </div>
                    <div className="mt-3 text-[11.5px] font-medium text-foreground/70">{preset.title}</div>
                    <div className="mt-1 text-[10.5px] leading-relaxed text-foreground/40">{preset.description}</div>
                  </button>
                ))}
              </div>

              <div className="mt-7 flex flex-wrap items-center justify-center gap-x-3 gap-y-1.5 font-mono text-[9px] uppercase tracking-[0.1em] text-foreground/28">
                <span className="inline-flex items-center gap-1.5">
                  <StatusDot ok={availableCount > 0} />
                  {modelsQuery.isLoading
                    ? 'checking targets'
                    : modelsQuery.isError
                      ? 'registry unreachable'
                      : `${availableCount} of ${models.length} targets ready`}
                </span>
                <span className="size-0.5 rounded-full bg-foreground/20" />
                <span>stateless per message</span>
                <span className="size-0.5 rounded-full bg-foreground/20" />
                <span>no fabricated metrics</span>
              </div>
            </div>
          ) : (
            <div className="space-y-7">
              {activeThread?.messages.map((message) => (
                <ChatMessageView
                  key={message.id}
                  message={message}
                  sending={sending}
                  onCopy={copyText}
                  onRetry={() => retryAssistant(activeThread.id, message.id)}
                />
              ))}
              <div ref={bottomRef} className="h-px" />
            </div>
          )}
        </div>
      </div>

      <div className="shrink-0 border-t border-foreground/[0.07] bg-background">
        <div className="mx-auto w-full max-w-3xl px-4 py-3.5 sm:px-6 sm:py-4">
          <div className="rounded-xl border border-foreground/[0.1] bg-card p-2 transition-colors focus-within:border-brand/30">
            <Textarea
              ref={textareaRef}
              value={draft}
              onChange={(event) => setDraft(event.target.value.slice(0, maxPromptLength))}
              onKeyDown={(event) => {
                if (event.key === 'Enter' && !event.shiftKey) {
                  event.preventDefault()
                  submit()
                }
              }}
              placeholder="Ask anything. Enter to send, Shift+Enter for a new line."
              className="max-h-[180px] min-h-[52px] resize-none overflow-y-auto border-0 bg-transparent px-2 py-2 text-[13px] leading-relaxed focus:border-0 focus:ring-0"
              disabled={sending}
              rows={1}
            />
            <div className="flex items-center justify-between gap-2 px-1 pt-1">
              <div className="flex min-w-0 items-center gap-1">
                <Select value={selectedValue} onValueChange={changeModel}>
                  <SelectTrigger className="h-7 w-auto max-w-[240px] gap-1.5 border-0 bg-transparent px-2 text-[10.5px] text-foreground/50 hover:bg-foreground/[0.05] focus:border-0 focus:ring-0 [&>span]:truncate">
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="auto">Auto — router decides</SelectItem>
                    {models.map((entry) => (
                      <SelectItem
                        key={`${entry.provider}::${entry.model}`}
                        value={`${entry.provider}::${entry.model}`}
                      >
                        {providerLabel(entry.provider)} · {entry.model}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
                <span className="hidden h-3 w-px bg-foreground/10 sm:block" />
                <span className="hidden truncate font-mono text-[9px] text-foreground/25 sm:block">
                  {settings.mode === 'manual'
                    ? activeModel?.available
                      ? `${activeModel.tier ?? activeModel.kind} · ready`
                      : activeModel?.detail ?? 'checking targets'
                    : modelsQuery.isLoading
                      ? 'checking targets'
                      : modelsQuery.isError
                        ? 'registry unreachable'
                        : `${availableCount} of ${models.length} targets ready`}
                </span>
              </div>
              <div className="flex shrink-0 items-center gap-2">
                <span className="hidden font-mono text-[9px] text-foreground/25 sm:inline">
                  {draft.length}/{maxPromptLength}
                </span>
                <Button
                  variant="accent"
                  size="icon"
                  onClick={submit}
                  disabled={!draft.trim() || sending}
                  aria-label="Send prompt"
                  className="size-8"
                >
                  {sending ? <Loader2 className="size-4 animate-spin" /> : <ArrowUp className="size-4" />}
                </Button>
              </div>
            </div>
          </div>
          <p className="mt-2 text-center text-[9px] leading-relaxed text-foreground/25">
            Each message is routed independently. Earlier turns stay in this tab and are not sent as context.
            {byok.apiKey &&
              byok.provider &&
              ` ${providerLabel(byok.provider)} calls use the API key connected in this tab (other providers use server credentials).`}
          </p>
        </div>
      </div>

      <ParameterDialog
        open={settingsOpen}
        onOpenChange={setSettingsOpen}
        models={models}
        system={system}
        settings={settings}
        updateSettings={updateSettings}
        resetSettings={resetSettings}
        changeMode={changeMode}
        changeModel={changeModel}
        selectedValue={selectedValue}
      />
    </div>
  )
}
