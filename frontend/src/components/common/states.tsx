import { AlertTriangle, Inbox, Loader2, RefreshCw } from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import type { ReactNode } from 'react'

import { Button } from '@/components/ui/button'
import { cn } from '@/lib/utils'

interface EmptyStateProps {
  icon?: LucideIcon
  title: string
  description?: string
  action?: ReactNode
  className?: string
  compact?: boolean
}

export function EmptyState({ icon: Icon = Inbox, title, description, action, className, compact }: EmptyStateProps) {
  return (
    <div
      className={cn(
        'flex flex-col items-center justify-center rounded-xl border border-dashed border-foreground/[0.09] bg-card px-6 text-center',
        compact ? 'py-8' : 'py-14',
        className,
      )}
    >
      <div className="mb-4 flex size-10 items-center justify-center rounded-lg border border-foreground/[0.08] bg-foreground/[0.03]">
        <Icon className={cn('text-foreground/40', compact ? 'size-4' : 'size-[18px]')} />
      </div>
      <h3 className="text-[13px] font-medium text-foreground/80">{title}</h3>
      {description && <p className="mt-1.5 max-w-sm text-[12px] leading-relaxed text-foreground/45">{description}</p>}
      {action && <div className="mt-5">{action}</div>}
    </div>
  )
}

export function ErrorState({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div className="flex flex-col items-center justify-center rounded-xl border border-red-400/15 bg-red-400/[0.025] px-6 py-12 text-center">
      <div className="mb-4 flex size-10 items-center justify-center rounded-lg border border-red-400/20 bg-red-400/[0.06]">
        <AlertTriangle className="size-[18px] text-red-400/80" />
      </div>
      <h3 className="text-[13px] font-medium text-foreground/85">Could not load data</h3>
      <p className="mt-1.5 max-w-md text-[12px] leading-relaxed text-foreground/50">{message}</p>
      {onRetry && (
        <Button variant="outline" size="sm" className="mt-5" onClick={onRetry}>
          <RefreshCw className="size-3.5" /> Retry
        </Button>
      )}
    </div>
  )
}

export function LoadingState({ label = 'Loading data' }: { label?: string }) {
  return (
    <div className="flex items-center justify-center gap-2.5 py-14 text-[12px] text-foreground/45">
      <Loader2 className="size-4 animate-spin text-brand/60" />
      {label}
    </div>
  )
}
