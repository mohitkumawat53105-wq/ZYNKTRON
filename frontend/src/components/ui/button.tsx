import { Slot } from '@radix-ui/react-slot'
import { cva, type VariantProps } from 'class-variance-authority'
import * as React from 'react'

import { cn } from '@/lib/utils'

const buttonVariants = cva(
  'inline-flex items-center justify-center gap-2 whitespace-nowrap rounded-full text-[13px] font-medium transition-all duration-200 disabled:pointer-events-none disabled:opacity-45 [&_svg]:pointer-events-none [&_svg]:size-4 [&_svg]:shrink-0',
  {
    variants: {
      variant: {
        default: 'bg-foreground text-background hover:bg-foreground/90 active:scale-[0.98]',
        accent:
          'bg-brand text-white hover:bg-brand/90 active:scale-[0.98] shadow-[0_8px_24px_-12px_rgba(234,88,12,0.55)]',
        outline:
          'border border-foreground/10 bg-white text-foreground/85 hover:border-foreground/20 hover:bg-foreground/[0.055] hover:text-foreground',
        secondary: 'bg-foreground/[0.07] text-foreground/90 hover:bg-foreground/[0.11] hover:text-foreground',
        ghost: 'text-foreground/60 hover:bg-foreground/[0.06] hover:text-foreground',
        destructive: 'bg-red-500/15 text-red-600 hover:bg-red-500/25',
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
