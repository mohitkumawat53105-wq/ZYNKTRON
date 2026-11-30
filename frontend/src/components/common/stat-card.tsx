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
        'group relative overflow-hidden rounded-2xl border border-white/[0.07] bg-white/[0.023] p-4 transition-colors hover:border-white/[0.12]',
        accent && 'border-lime/15 bg-lime/[0.035]',
        className,
      )}
    >
      <div className="flex items-center justify-between gap-2">
        <span className="text-[10.5px] font-medium uppercase tracking-[0.14em] text-white/35">{label}</span>
        {Icon && <Icon className={cn('size-3.5 text-white/25', accent && 'text-lime/60')} />}
      </div>
      <div className="mt-3 text-[24px] font-medium leading-none tracking-[-0.03em] text-white">{value}</div>
      {hint && <div className="mt-2 text-[11.5px] leading-relaxed text-white/35">{hint}</div>}
    </div>
  )
}
