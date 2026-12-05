import { cn } from '@/lib/utils'

export function LogoMark({ className }: { className?: string }) {
  return (
    <svg
      viewBox="0 0 32 32"
      fill="none"
      aria-hidden="true"
      className={cn('size-7', className)}
    >
      <rect x="0.75" y="0.75" width="30.5" height="30.5" rx="9.25" fill="#314C3B" />
      <path
        d="M8.5 21.5V10.5h5.2a3.4 3.4 0 0 1 0 6.8h-3.4"
        stroke="#FFFFFF"
        strokeWidth="2.1"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      <path d="M14.6 18.1 19 21.5" stroke="#FFFFFF" strokeWidth="2.1" strokeLinecap="round" />
      <circle cx="23" cy="11" r="2.2" stroke="rgba(255,255,255,0.75)" strokeWidth="1.4" />
      <path
        d="M23 13.6v4.3"
        stroke="rgba(255,255,255,0.5)"
        strokeWidth="1.4"
        strokeLinecap="round"
        strokeDasharray="1.5 2.5"
      />
    </svg>
  )
}

export function Brand({ compact = false }: { compact?: boolean }) {
  return (
    <span className="flex items-center gap-2.5">
      <LogoMark />
      {!compact && (
        <span className="flex flex-col leading-none">
          <span className="text-[14.5px] font-semibold tracking-tight text-brand">RouteLLM</span>
          <span className="mt-1 text-[9.5px] uppercase tracking-[0.18em] text-foreground/45">Model Router</span>
        </span>
      )}
    </span>
  )
}
