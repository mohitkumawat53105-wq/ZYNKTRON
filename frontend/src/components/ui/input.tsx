import * as React from 'react'

import { cn } from '@/lib/utils'

const Input = React.forwardRef<HTMLInputElement, React.InputHTMLAttributes<HTMLInputElement>>(
  ({ className, type, ...props }, ref) => (
    <input
      type={type}
      className={cn(
        'flex h-9 w-full rounded-lg border border-foreground/10 bg-background/60 px-3 py-1 text-[13px] text-foreground transition-colors',
        'placeholder:text-foreground/35 focus:border-brand/50 focus:outline-none focus:ring-2 focus:ring-brand/10',
        'disabled:cursor-not-allowed disabled:opacity-50',
        className,
      )}
      ref={ref}
      {...props}
    />
  ),
)
Input.displayName = 'Input'

const Textarea = React.forwardRef<HTMLTextAreaElement, React.TextareaHTMLAttributes<HTMLTextAreaElement>>(
  ({ className, ...props }, ref) => (
    <textarea
      className={cn(
        'flex min-h-[80px] w-full resize-none rounded-lg border border-foreground/10 bg-background/60 px-3.5 py-3 text-[13px] leading-relaxed text-foreground transition-colors',
        'placeholder:text-foreground/35 focus:border-brand/50 focus:outline-none focus:ring-2 focus:ring-brand/10',
        'disabled:cursor-not-allowed disabled:opacity-50',
        className,
      )}
      ref={ref}
      {...props}
    />
  ),
)
Textarea.displayName = 'Textarea'

export { Input, Textarea }
