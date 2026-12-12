import type { LucideIcon } from 'lucide-react'

import { cn } from '@/lib/utils'

interface StatCardProps {
  label: string
  value: string
  hint?: string
  icon?: LucideIcon
  accent?: boolean
  className?: string
}

export function StatCard({ label, value, hint, icon: Icon, accent, className }: StatCardProps) {
  return (
    <div
      className={cn(
        'group relative overflow-hidden rounded-xl border border-foreground/[0.08] bg-card p-4 transition-colors hover:border-foreground/[0.14]',
        accent && 'border-brand/20 bg-brand/[0.025]',
        className,
      )}
    >
      <div className="flex items-center justify-between gap-2">
        <span className="font-mono text-[9px] font-medium uppercase tracking-[0.14em] text-foreground/45">{label}</span>
        {Icon && <Icon className={cn('size-3.5 text-foreground/35', accent && 'text-brand/60')} />}
      </div>
      <div className="mt-3 font-display text-[27px] font-normal leading-none tracking-[-0.035em] text-foreground">{value}</div>
      {hint && <div className="mt-2 text-[11px] leading-relaxed text-foreground/45">{hint}</div>}
    </div>
  )
}
