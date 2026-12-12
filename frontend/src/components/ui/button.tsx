import { Slot } from '@radix-ui/react-slot'
import { cva, type VariantProps } from 'class-variance-authority'
import * as React from 'react'

import { cn } from '@/lib/utils'

const buttonVariants = cva(
  'inline-flex items-center justify-center gap-2 whitespace-nowrap rounded-lg text-[12.5px] font-medium transition-colors duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand/35 focus-visible:ring-offset-2 focus-visible:ring-offset-background disabled:pointer-events-none disabled:opacity-40 [&_svg]:pointer-events-none [&_svg]:size-4 [&_svg]:shrink-0',
  {
    variants: {
      variant: {
        default:
          'border border-foreground/10 bg-secondary text-foreground hover:border-foreground/20 hover:bg-accent active:scale-[0.99]',
        accent:
          'bg-brand font-semibold text-[#111506] hover:bg-brand/90 active:scale-[0.99]',
        outline:
          'border border-foreground/10 bg-transparent text-foreground/80 hover:border-foreground/20 hover:bg-foreground/[0.05] hover:text-foreground active:scale-[0.99]',
        secondary: 'bg-secondary text-secondary-foreground hover:bg-accent active:scale-[0.99]',
        ghost: 'text-foreground/60 hover:bg-foreground/[0.06] hover:text-foreground',
        destructive: 'bg-red-400/12 text-red-300 hover:bg-red-400/20',
        link: 'rounded-md text-foreground/65 underline-offset-4 hover:text-foreground hover:underline',
      },
      size: {
        default: 'h-9 px-3.5',
        sm: 'h-8 px-3 text-[11.5px]',
        lg: 'h-11 px-5 text-[13px]',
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
