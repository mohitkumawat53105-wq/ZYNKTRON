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
        'group relative overflow-hidden rounded-2xl border border-foreground/[0.08] bg-card p-4 shadow-card transition-shadow hover:shadow-float',
        accent && 'border-brand/20 bg-brand-gradient-soft',
        className,
      )}
    >
      <div className="flex items-center justify-between gap-2">
        <span className="text-[10.5px] font-medium uppercase tracking-[0.14em] text-foreground/50">{label}</span>
        {Icon && <Icon className={cn('size-3.5 text-foreground/45', accent && 'text-brand/60')} />}
      </div>
      <div className="mt-3 text-[24px] font-medium leading-none tracking-[-0.03em] text-foreground">{value}</div>
      {hint && <div className="mt-2 text-[11.5px] leading-relaxed text-foreground/50">{hint}</div>}
    </div>
  )
}
