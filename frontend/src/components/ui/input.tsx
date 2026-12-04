import * as React from 'react'

import { cn } from '@/lib/utils'

const Input = React.forwardRef<HTMLInputElement, React.InputHTMLAttributes<HTMLInputElement>>(
  ({ className, type, ...props }, ref) => (
    <input
      type={type}
      className={cn(
        'flex h-9 w-full rounded-xl border border-foreground/10 bg-white px-3 py-1 text-[13px] text-foreground shadow-[0_1px_2px_rgba(35,48,40,0.04)] transition-all',
        'placeholder:text-foreground/45 focus:border-primary/60 focus:shadow-[0_0_0_3px_rgba(49,76,59,0.10)] focus:outline-none',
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
        'flex min-h-[80px] w-full resize-none rounded-xl border border-foreground/10 bg-white px-3.5 py-3 text-[13px] leading-relaxed text-foreground shadow-[0_1px_2px_rgba(35,48,40,0.04)] transition-all',
        'placeholder:text-foreground/45 focus:border-primary/60 focus:shadow-[0_0_0_3px_rgba(49,76,59,0.10)] focus:outline-none',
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
