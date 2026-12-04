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
          'bg-white text-foreground shadow-[0_2px_10px_rgba(35,48,40,0.10)] hover:shadow-[0_4px_16px_rgba(35,48,40,0.16)] active:scale-[0.98]',
        accent:
          'bg-primary text-primary-foreground hover:bg-primary/90 active:scale-[0.98] shadow-[0_10px_24px_-10px_rgba(49,76,59,0.55)]',
        outline:
          'border border-foreground/10 bg-white text-foreground/85 shadow-[0_1px_4px_rgba(35,48,40,0.06)] hover:border-foreground/25 hover:text-foreground active:scale-[0.98]',
        secondary: 'bg-secondary text-secondary-foreground hover:bg-[#D9D3C5] active:scale-[0.98]',
        ghost: 'text-foreground/65 hover:bg-foreground/[0.06] hover:text-foreground',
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
