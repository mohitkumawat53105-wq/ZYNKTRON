import { cva, type VariantProps } from 'class-variance-authority'
import * as React from 'react'

import { cn } from '@/lib/utils'

const badgeVariants = cva(
  'inline-flex items-center gap-1.5 whitespace-nowrap rounded-full border px-2 py-0.5 text-[10.5px] font-medium tracking-wide transition-colors',
  {
    variants: {
      variant: {
        default: 'border-foreground/10 bg-foreground/[0.055] text-foreground/70',
        outline: 'border-foreground/10 bg-transparent text-foreground/55',
        accent: 'border-brand/25 bg-brand/10 text-brand',
        success: 'border-emerald-500/20 bg-emerald-500/[0.09] text-emerald-600',
        warning: 'border-amber-500/20 bg-amber-500/[0.09] text-amber-600',
        destructive: 'border-red-500/20 bg-red-500/[0.09] text-red-600',
        muted: 'border-foreground/[0.06] bg-white text-foreground/55',
      },
    },
    defaultVariants: {
      variant: 'default',
    },
  },
)

export interface BadgeProps
  extends React.HTMLAttributes<HTMLSpanElement>,
    VariantProps<typeof badgeVariants> {}

function Badge({ className, variant, ...props }: BadgeProps) {
  return <span className={cn(badgeVariants({ variant }), className)} {...props} />
}

export { Badge, badgeVariants }
