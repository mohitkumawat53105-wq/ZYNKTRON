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
        'group relative overflow-hidden rounded-2xl border border-foreground/[0.07] bg-white p-4 transition-colors hover:border-foreground/[0.12]',
        accent && 'border-brand/15 bg-brand/[0.035]',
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
