import { AlertCircle, CheckCircle2, CircleDashed } from 'lucide-react'

import { Badge } from '@/components/ui/badge'
import { cn } from '@/lib/utils'

export function StatusDot({ ok, className }: { ok: boolean; className?: string }) {
  return (
    <span className={cn('relative flex size-2', className)}>
      {ok && <span className="absolute inline-flex size-full animate-ping rounded-full bg-[#4C6B55]/45" />}
      <span className={cn('relative inline-flex size-2 rounded-full', ok ? 'bg-[#4C6B55]' : 'bg-foreground/25')} />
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
  coding: 'border-[#6D8C73]/25 bg-[#6D8C73]/10 text-[#4C6B55]',
  math: 'border-violet-500/20 bg-violet-500/[0.08] text-violet-600',
  reasoning: 'border-amber-500/20 bg-amber-500/[0.08] text-amber-600',
  summarization: 'border-teal-500/20 bg-teal-500/[0.08] text-teal-600',
  general: 'border-foreground/10 bg-foreground/[0.05] text-foreground/65',
  unknown: 'border-foreground/[0.07] bg-white text-foreground/50',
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
    <span className="inline-flex max-w-full items-center gap-1.5 rounded-full border border-foreground/[0.08] bg-white px-2 py-0.5 text-[10.5px] text-foreground/55">
      <span
        className={cn(
          'size-1.5 shrink-0 rounded-full',
          provider === 'ollama' ? 'bg-[#314C3B]' : provider === 'gemini' ? 'bg-[#4C6B55]' : provider === 'openai' ? 'bg-[#6D8C73]' : 'bg-foreground/40',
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
