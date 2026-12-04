import { cn } from '@/lib/utils'

interface DistributionBarsProps {
  data: Array<{ label: string; value: number }>
  emptyLabel?: string
  barClassName?: string
  maxItems?: number
}

export function DistributionBars({
  data,
  emptyLabel = 'No data yet',
  barClassName,
  maxItems = 6,
}: DistributionBarsProps) {
  const entries = [...data].sort((a, b) => b.value - a.value).slice(0, maxItems)
  const max = Math.max(1, ...entries.map((entry) => entry.value))
  const total = entries.reduce((sum, entry) => sum + entry.value, 0)

  if (!entries.length) {
    return <p className="py-6 text-center text-[11.5px] text-foreground/45">{emptyLabel}</p>
  }

  return (
    <div className="space-y-3">
      {entries.map((entry) => {
        const share = total > 0 ? (entry.value / total) * 100 : 0
        return (
          <div key={entry.label} className="space-y-1.5">
            <div className="flex items-center justify-between gap-3 text-[11.5px]">
              <span className="truncate text-foreground/55">{entry.label}</span>
              <span className="shrink-0 font-mono text-[10.5px] text-foreground/50">
                {entry.value} · {share.toFixed(0)}%
              </span>
            </div>
            <div className="h-1 overflow-hidden rounded-full bg-foreground/[0.06]">
              <div
                className={cn('h-full rounded-full bg-brand/80 transition-all duration-500', barClassName)}
                style={{ width: `${Math.max(3, (entry.value / max) * 100)}%` }}
              />
            </div>
          </div>
        )
      })}
    </div>
  )
}
