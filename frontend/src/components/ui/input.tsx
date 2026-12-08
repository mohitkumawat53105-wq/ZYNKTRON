import * as React from 'react'

import { cn } from '@/lib/utils'

const Input = React.forwardRef<HTMLInputElement, React.InputHTMLAttributes<HTMLInputElement>>(
  ({ className, type, ...props }, ref) => (
    <input
      type={type}
      className={cn(
        'flex h-9 w-full rounded-xl border border-foreground/10 bg-[#0A101A] px-3 py-1 text-[13px] text-foreground shadow-[inset_0_1px_2px_rgba(0,0,0,0.25)] transition-all',
        'placeholder:text-foreground/40 focus:border-primary/60 focus:shadow-[0_0_0_3px_rgba(34,211,238,0.12)] focus:outline-none',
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
        'flex min-h-[80px] w-full resize-none rounded-xl border border-foreground/10 bg-[#0A101A] px-3.5 py-3 text-[13px] leading-relaxed text-foreground shadow-[inset_0_1px_2px_rgba(0,0,0,0.25)] transition-all',
        'placeholder:text-foreground/40 focus:border-primary/60 focus:shadow-[0_0_0_3px_rgba(34,211,238,0.12)] focus:outline-none',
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
