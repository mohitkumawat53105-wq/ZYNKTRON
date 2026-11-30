import { cva, type VariantProps } from 'class-variance-authority'
import * as React from 'react'

import { cn } from '@/lib/utils'

const badgeVariants = cva(
  'inline-flex items-center gap-1.5 whitespace-nowrap rounded-full border px-2 py-0.5 text-[10.5px] font-medium tracking-wide transition-colors',
  {
    variants: {
      variant: {
        default: 'border-white/10 bg-white/[0.055] text-white/70',
        outline: 'border-white/10 bg-transparent text-white/55',
        accent: 'border-lime/25 bg-lime/10 text-lime',
        success: 'border-emerald-400/20 bg-emerald-400/[0.09] text-emerald-300',
        warning: 'border-amber-400/20 bg-amber-400/[0.09] text-amber-300',
        destructive: 'border-red-400/20 bg-red-400/[0.09] text-red-300',
        muted: 'border-white/[0.06] bg-white/[0.03] text-white/40',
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
