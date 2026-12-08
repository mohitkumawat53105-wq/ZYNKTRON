import { AlertCircle, CheckCircle2, CircleDashed } from 'lucide-react'

import { Badge } from '@/components/ui/badge'
import { cn } from '@/lib/utils'

export function StatusDot({ ok, className }: { ok: boolean; className?: string }) {
  return (
    <span className={cn('relative flex size-2', className)}>
      {ok && <span className="absolute inline-flex size-full animate-ping rounded-full bg-emerald-400/45" />}
      <span className={cn('relative inline-flex size-2 rounded-full', ok ? 'bg-emerald-400' : 'bg-foreground/25')} />
    </span>
  )
}

export function StatusBadge({ status }: { status: string }) {
  if (status === 'success') {
    return (
      <Badge variant="success">
        <CheckCircle2 className="size-2.5" /> success
      </Badge>
    )
  }
  if (status === 'failure') {
    return (
      <Badge variant="destructive">
        <AlertCircle className="size-2.5" /> failure
      </Badge>
    )
  }
  return (
    <Badge variant="muted">
      <CircleDashed className="size-2.5" /> {status}
    </Badge>
  )
}

const CATEGORY_STYLES: Record<string, string> = {
  coding: 'border-brand/25 bg-brand/10 text-brand',
  math: 'border-violet-400/20 bg-violet-400/[0.08] text-violet-300',
  reasoning: 'border-amber-400/20 bg-amber-400/[0.08] text-amber-300',
  summarization: 'border-teal-400/20 bg-teal-300/[0.08] text-teal-300',
  general: 'border-foreground/10 bg-foreground/[0.05] text-foreground/65',
  unknown: 'border-foreground/[0.08] bg-white/[0.03] text-foreground/50',
}

export function CategoryBadge({ category }: { category: string }) {
  return (
    <span
      className={cn(
        'inline-flex items-center rounded-full border px-2 py-0.5 text-[10.5px] font-medium tracking-wide',
        CATEGORY_STYLES[category] ?? CATEGORY_STYLES.unknown,
      )}
    >
      {category}
    </span>
  )
}

export function ProviderBadge({ provider, model }: { provider: string; model?: string }) {
  return (
    <span className="inline-flex max-w-full items-center gap-1.5 rounded-full border border-foreground/[0.08] bg-white/[0.03] px-2 py-0.5 text-[10.5px] text-foreground/60">
      <span
        className={cn(
          'size-1.5 shrink-0 rounded-full',
          provider === 'ollama' ? 'bg-brand' : provider === 'gemini' ? 'bg-brand-violet' : provider === 'openai' ? 'bg-brand-blue' : 'bg-foreground/40',
        )}
      />
      <span className="truncate">{model || provider}</span>
    </span>
  )
}

export function FallbackBadge({ used }: { used: boolean }) {
  if (!used) return null
  return (
    <Badge variant="warning" className="px-2">
      fallback
    </Badge>
  )
}
