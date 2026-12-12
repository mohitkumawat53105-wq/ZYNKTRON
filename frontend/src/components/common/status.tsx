import { AlertCircle, CheckCircle2, CircleDashed } from 'lucide-react'

import { Badge } from '@/components/ui/badge'
import { cn } from '@/lib/utils'

export function StatusDot({ ok, className }: { ok: boolean; className?: string }) {
  return (
    <span className={cn('relative flex size-2', className)}>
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
  math: 'border-sand/25 bg-sand/10 text-sand',
  reasoning: 'border-clay/25 bg-clay/10 text-clay',
  summarization: 'border-sage/25 bg-sage/10 text-sage',
  general: 'border-foreground/10 bg-foreground/[0.05] text-foreground/65',
  unknown: 'border-foreground/[0.08] bg-foreground/[0.03] text-foreground/45',
}

export function CategoryBadge({ category }: { category: string }) {
  return (
    <span
      className={cn(
        'inline-flex items-center rounded-md border px-1.5 py-0.5 text-[10px] font-medium',
        CATEGORY_STYLES[category] ?? CATEGORY_STYLES.unknown,
      )}
    >
      {category}
    </span>
  )
}

export function ProviderBadge({ provider, model }: { provider: string; model?: string }) {
  return (
    <span className="inline-flex max-w-full items-center gap-1.5 rounded-md border border-foreground/[0.08] bg-foreground/[0.03] px-2 py-0.5 text-[10px] text-foreground/60">
      <span
        className={cn(
          'size-1.5 shrink-0 rounded-full',
          provider === 'ollama' ? 'bg-sage' : provider === 'openai' ? 'bg-brand' : 'bg-foreground/40',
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
