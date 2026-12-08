import { cn } from '@/lib/utils'

export interface TooltipEntry {
  name?: string | number
  value?: number | string
  color?: string
  dataKey?: string | number
}

interface ChartTooltipProps {
  active?: boolean
  payload?: TooltipEntry[]
  label?: string | number
  formatter?: (value: number | string, name: string) => string
  labelFormatter?: (label: string | number) => string
  className?: string
}

export function ChartTooltip({
  active,
  payload,
  label,
  formatter,
  labelFormatter,
  className,
}: ChartTooltipProps) {
  if (!active || !payload?.length) return null
  return (
    <div
      className={cn(
        'min-w-[130px] rounded-xl border border-white/10 bg-[rgba(13,19,32,0.96)] px-3 py-2 shadow-xl shadow-black/50 backdrop-blur',
        className,
      )}
    >
      {label !== undefined && (
        <div className="mb-1.5 text-[10px] uppercase tracking-wider text-foreground/55">
          {labelFormatter ? labelFormatter(label) : label}
        </div>
      )}
      <div className="space-y-1">
        {payload.map((entry, index) => {
          const name = String(entry.name ?? entry.dataKey ?? '')
          const raw = entry.value ?? 0
          return (
            <div key={`${name}-${index}`} className="flex items-center justify-between gap-4 text-[11.5px]">
              <span className="flex items-center gap-1.5 text-foreground/50">
                <span className="size-1.5 rounded-full" style={{ background: entry.color ?? '#22D3EE' }} />
                {name}
              </span>
              <span className="font-mono text-foreground/85">
                {formatter ? formatter(raw, name) : String(raw)}
              </span>
            </div>
          )
        })}
      </div>
    </div>
  )
}

export const CHART_GRID_STROKE = 'rgba(148,163,184,0.12)'
export const CHART_AXIS_TICK = { fontSize: 10, fill: 'rgba(226,232,240,0.55)' }
export const CHART_COLORS = ['#22D3EE', '#4F8DFF', '#8B5CF6', '#A78BFA', '#67E8F9', '#64748B']
