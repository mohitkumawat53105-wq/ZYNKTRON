import { Slot } from '@radix-ui/react-slot'
import { cva, type VariantProps } from 'class-variance-authority'
import * as React from 'react'

import { cn } from '@/lib/utils'

const buttonVariants = cva(
  'inline-flex items-center justify-center gap-2 whitespace-nowrap rounded-full text-[13px] font-medium transition-all duration-200 disabled:pointer-events-none disabled:opacity-45 [&_svg]:pointer-events-none [&_svg]:size-4 [&_svg]:shrink-0',
  {
    variants: {
      variant: {
        default: 'bg-white text-black hover:bg-white/90 active:scale-[0.98]',
        accent: 'bg-lime text-black hover:bg-lime/90 active:scale-[0.98] shadow-[0_0_28px_-10px_rgba(215,255,62,0.65)]',
        outline:
          'border border-white/10 bg-white/[0.02] text-white/85 hover:border-white/20 hover:bg-white/[0.055] hover:text-white',
        secondary: 'bg-white/[0.07] text-white/90 hover:bg-white/[0.11] hover:text-white',
        ghost: 'text-white/60 hover:bg-white/[0.06] hover:text-white',
        destructive: 'bg-red-500/15 text-red-300 hover:bg-red-500/25',
        link: 'rounded-md text-white/70 underline-offset-4 hover:text-white hover:underline',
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
