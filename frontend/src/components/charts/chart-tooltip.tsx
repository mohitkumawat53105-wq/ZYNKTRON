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
        'min-w-[130px] rounded-xl border border-border bg-white/95 px-3 py-2 shadow-xl shadow-black/10 backdrop-blur',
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
                <span className="size-1.5 rounded-full" style={{ background: entry.color ?? '#314C3B' }} />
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

export const CHART_GRID_STROKE = 'rgba(0,0,0,0.06)'
export const CHART_AXIS_TICK = { fontSize: 10, fill: 'rgba(0,0,0,0.35)' }
export const CHART_COLORS = ['#314C3B', '#4C6B55', '#6D8C73', '#92AA97', '#BDC9B8', '#DCE3D5']
