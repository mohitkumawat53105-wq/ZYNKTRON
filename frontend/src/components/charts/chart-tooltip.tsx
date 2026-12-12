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
        'min-w-[130px] rounded-lg border border-foreground/10 bg-popover/95 px-3 py-2 shadow-float backdrop-blur',
        className,
      )}
    >
      {label !== undefined && (
        <div className="mb-1.5 font-mono text-[9px] uppercase tracking-[0.14em] text-foreground/45">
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
                <span className="size-1.5 rounded-full" style={{ background: entry.color ?? '#D6F35C' }} />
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

export const CHART_GRID_STROKE = 'rgba(160, 163, 145, 0.13)'
export const CHART_AXIS_TICK = { fontSize: 10, fill: 'rgba(231, 232, 216, 0.48)' }
export const CHART_COLORS = ['#D6F35C', '#8DB3A0', '#E2C275', '#C98B6B', '#7D8C80', '#6B7164']
