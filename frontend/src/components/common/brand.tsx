import { useId } from 'react'

import { cn } from '@/lib/utils'

export function LogoMark({ className }: { className?: string }) {
  const uid = useId().replace(/:/g, '')
  const gradientId = `mav-mark-${uid}`

  return (
    <svg
      viewBox="0 0 40 40"
      fill="none"
      aria-hidden="true"
      className={cn('size-8', className)}
    >
      <defs>
        <linearGradient
          id={gradientId}
          x1="5.5"
          y1="34"
          x2="35"
          y2="6"
          gradientUnits="userSpaceOnUse"
        >
          <stop stopColor="#22D3EE" />
          <stop offset="0.5" stopColor="#4F8DFF" />
          <stop offset="1" stopColor="#8B5CF6" />
        </linearGradient>
      </defs>
      <path
        d="M6.8 32.6V13.9c0-1.6 1.3-2.9 2.9-2.9h.5c.9 0 1.8.5 2.2 1.3l7.6 13 7.6-13c.4-.8 1.3-1.3 2.2-1.3h.5c1.6 0 2.9 1.3 2.9 2.9v18.7"
        stroke={`url(#${gradientId})`}
        strokeWidth="3.1"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      <path
        d="M20 25.9v6.7"
        stroke={`url(#${gradientId})`}
        strokeWidth="3.1"
        strokeLinecap="round"
        opacity="0.55"
      />
    </svg>
  )
}

export function Brand({ compact = false, className }: { compact?: boolean; className?: string }) {
  return (
    <span className={cn('flex items-center gap-2.5', className)}>
      <LogoMark className="drop-shadow-[0_0_12px_rgba(79,141,255,0.45)]" />
      {!compact && (
        <span className="flex flex-col leading-none">
          <span className="font-display text-[17px] font-semibold leading-none tracking-[-0.025em]">
            <span className="text-foreground">Mav</span>
            <span className="brand-gradient-text">RoutiQ</span>
          </span>
          <span className="mt-1.5 text-[7.5px] font-medium uppercase tracking-[0.26em] text-foreground/40">
            Intelligent LLM Routing
          </span>
        </span>
      )}
    </span>
  )
}
