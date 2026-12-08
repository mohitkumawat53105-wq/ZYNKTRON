import { Slot } from '@radix-ui/react-slot'
import { cva, type VariantProps } from 'class-variance-authority'
import * as React from 'react'

import { cn } from '@/lib/utils'

const buttonVariants = cva(
  'inline-flex items-center justify-center gap-2 whitespace-nowrap rounded-full text-[13px] font-medium transition-all duration-200 disabled:pointer-events-none disabled:opacity-45 [&_svg]:pointer-events-none [&_svg]:size-4 [&_svg]:shrink-0',
  {
    variants: {
      variant: {
        default:
          'border border-foreground/10 bg-card text-foreground shadow-[0_2px_10px_rgba(0,0,0,0.35)] hover:border-foreground/20 hover:bg-secondary active:scale-[0.98]',
        accent:
          'bg-brand-gradient font-semibold text-[#06121B] shadow-[0_14px_34px_-14px_rgba(34,211,238,0.55)] hover:brightness-110 active:scale-[0.98]',
        outline:
          'border border-foreground/10 bg-transparent text-foreground/80 hover:border-foreground/25 hover:bg-white/[0.05] hover:text-foreground active:scale-[0.98]',
        secondary: 'bg-secondary text-secondary-foreground hover:bg-accent active:scale-[0.98]',
        ghost: 'text-foreground/65 hover:bg-foreground/[0.06] hover:text-foreground',
        destructive: 'bg-red-400/15 text-red-300 hover:bg-red-400/25',
        link: 'rounded-md text-foreground/70 underline-offset-4 hover:text-foreground hover:underline',
      },
      size: {
        default: 'h-9 px-4',
        sm: 'h-8 px-3 text-[12px]',
        lg: 'h-11 px-6 text-[13.5px]',
        icon: 'h-9 w-9 p-0',
        'icon-sm': 'h-7 w-7 p-0',
      },
    },
    defaultVariants: {
      variant: 'default',
      size: 'default',
    },
  },
)

export interface ButtonProps
  extends React.ButtonHTMLAttributes<HTMLButtonElement>,
    VariantProps<typeof buttonVariants> {
  asChild?: boolean
}

const Button = React.forwardRef<HTMLButtonElement, ButtonProps>(
  ({ className, variant, size, asChild = false, ...props }, ref) => {
    const Comp = asChild ? Slot : 'button'
    return <Comp className={cn(buttonVariants({ variant, size, className }))} ref={ref} {...props} />
  },
)
Button.displayName = 'Button'

export { Button, buttonVariants }
