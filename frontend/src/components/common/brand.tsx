import { useId } from 'react'

import { cn } from '@/lib/utils'

export function LogoMark({ className }: { className?: string }) {
  const uid = useId().replace(/:/g, '')
  const clipId = `zyn-clip-${uid}`

  return (
    <svg
      viewBox="0 0 32 32"
      fill="none"
      aria-hidden="true"
      className={cn('size-8 text-brand', className)}
    >
      <defs>
        <clipPath id={clipId}>
          <rect width="32" height="32" rx="8" />
        </clipPath>
      </defs>
      <g clipPath={`url(#${clipId})`} stroke="currentColor" strokeWidth="1.7" strokeLinecap="round">
        <path d="M4 7h3.6c2.5 0 4.2 1.3 5.6 3.4l2.2 3.2c1.3 1.9 2.9 2.4 4.7 2.4H28" />
        <path d="M4 25h3.6c2.5 0 4.2-1.3 5.6-3.4l2.2-3.2c1.3-1.9 2.9-2.4 4.7-2.4H28" />
        <path d="M4 16h9.5" opacity="0.45" />
      </g>
      <circle cx="4" cy="7" r="1.35" fill="currentColor" />
      <circle cx="4" cy="16" r="1.35" fill="currentColor" opacity="0.45" />
      <circle cx="4" cy="25" r="1.35" fill="currentColor" />
      <circle cx="28" cy="16" r="1.8" fill="currentColor" />
    </svg>
  )
}

export function Brand({ compact = false, className }: { compact?: boolean; className?: string }) {
  return (
    <span className={cn('flex items-center gap-2.5', className)}>
      <LogoMark />
      {!compact && (
        <span className="flex flex-col leading-none">
          <span className="font-display text-[15px] font-semibold leading-none tracking-[0.16em] text-foreground">
            ZYNKTRON
          </span>
          <span className="mt-1.5 font-mono text-[7px] font-medium uppercase tracking-[0.24em] text-foreground/40">
            Routing control plane
          </span>
        </span>
      )}
    </span>
  )
}
