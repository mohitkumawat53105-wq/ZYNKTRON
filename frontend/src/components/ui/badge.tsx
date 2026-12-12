import { cva, type VariantProps } from 'class-variance-authority'
import * as React from 'react'

import { cn } from '@/lib/utils'

const badgeVariants = cva(
  'inline-flex items-center gap-1.5 whitespace-nowrap rounded-md border px-1.5 py-0.5 text-[10px] font-medium tracking-[0.01em] transition-colors',
  {
    variants: {
      variant: {
        default: 'border-foreground/10 bg-foreground/[0.055] text-foreground/70',
        outline: 'border-foreground/10 bg-transparent text-foreground/55',
        accent: 'border-brand/25 bg-brand/10 text-brand',
        success: 'border-emerald-400/20 bg-emerald-400/[0.08] text-emerald-300',
        warning: 'border-sand/25 bg-sand/10 text-sand',
        destructive: 'border-red-400/20 bg-red-400/[0.09] text-red-300',
        muted: 'border-foreground/[0.08] bg-foreground/[0.035] text-foreground/55',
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
