import type { ReactNode } from 'react'

import { cn } from '@/lib/utils'

interface PageHeaderProps {
  title: string
  description?: string
  eyebrow?: string
  actions?: ReactNode
  className?: string
}

export function PageHeader({ title, description, eyebrow, actions, className }: PageHeaderProps) {
  return (
    <div className={cn('flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between', className)}>
      <div className="max-w-3xl space-y-2">
        {eyebrow && (
          <div className="font-mono text-[9.5px] font-medium uppercase tracking-[0.18em] text-brand/70">{eyebrow}</div>
        )}
        <h1 className="font-display text-[30px] font-normal leading-[1.05] tracking-[-0.035em] text-foreground sm:text-[34px]">
          {title}
        </h1>
        {description && <p className="max-w-2xl text-[12.5px] leading-relaxed text-foreground/50">{description}</p>}
      </div>
      {actions && <div className="flex shrink-0 items-center gap-2">{actions}</div>}
    </div>
  )
}
