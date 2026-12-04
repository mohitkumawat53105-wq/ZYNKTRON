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
      <div className="space-y-1.5">
        {eyebrow && (
          <div className="text-[10px] font-medium uppercase tracking-[0.22em] text-brand/80">{eyebrow}</div>
        )}
        <h1 className="text-[26px] font-medium tracking-[-0.03em] text-foreground sm:text-[30px]">{title}</h1>
        {description && <p className="max-w-2xl text-[13px] leading-relaxed text-foreground/55">{description}</p>}
      </div>
      {actions && <div className="flex shrink-0 items-center gap-2">{actions}</div>}
    </div>
  )
}
