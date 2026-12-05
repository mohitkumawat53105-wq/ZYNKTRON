import { useQuery } from '@tanstack/react-query'
import {
  Activity,
  ArrowUpRight,
  Boxes,
  FlaskConical,
  LayoutDashboard,
  Network,
  ScrollText,
  Sparkles,
} from 'lucide-react'
import { Suspense } from 'react'
import { Link, NavLink, Outlet } from 'react-router-dom'

import { Brand } from '@/components/common/brand'
import { LoadingState } from '@/components/common/states'
import { StatusDot } from '@/components/common/status'
import { Button } from '@/components/ui/button'
import { Tooltip, TooltipContent, TooltipTrigger } from '@/components/ui/tooltip'
import { API_BASE_URL, fetchHealth } from '@/lib/api'
import { cn } from '@/lib/utils'

const NAV_ITEMS = [
  { to: '/', label: 'Overview', icon: LayoutDashboard, end: true },
  { to: '/playground', label: 'Playground', icon: Sparkles },
  { to: '/models', label: 'Models', icon: Boxes },
  { to: '/analytics', label: 'Analytics', icon: Activity },
  { to: '/history', label: 'History', icon: ScrollText },
  { to: '/experiments', label: 'Experiments', icon: FlaskConical },
  { to: '/architecture', label: 'Architecture', icon: Network },
]

function NavLinks({ compact = false }: { compact?: boolean }) {
  return (
    <>
      {NAV_ITEMS.map((item) => (
        <NavLink
          key={item.to}
          to={item.to}
          end={item.end}
          className={({ isActive }) =>
            cn(
              'inline-flex items-center gap-1.5 whitespace-nowrap rounded-full px-3 py-[7px] text-[11.5px] font-medium transition-all',
              isActive
                ? 'bg-brand text-white shadow-[0_2px_10px_-3px_rgba(49,76,59,0.55)]'
                : 'text-foreground/55 hover:bg-white/60 hover:text-foreground',
            )
          }
        >
          <item.icon className={cn('size-3.5', compact ? 'hidden sm:block' : 'hidden xl:block')} />
          {item.label}
        </NavLink>
      ))}
    </>
  )
}

export function AppShell() {
  const healthQuery = useQuery({
    queryKey: ['health'],
    queryFn: fetchHealth,
    refetchInterval: 30_000,
    retry: 1,
  })
  const online = healthQuery.isSuccess && healthQuery.data.status === 'ok'

  return (
    <div className="relative flex min-h-screen flex-col">
      {/* Ambient background */}
      <div className="pointer-events-none fixed inset-0 -z-10 overflow-hidden">
        <div className="dot-grid dot-grid-mask absolute inset-0 opacity-[0.55]" />
        <div className="absolute -top-48 left-1/2 h-[520px] w-[820px] -translate-x-1/2 rounded-full bg-brand/[0.05] blur-[140px]" />
      </div>

      <header className="sticky top-3 z-40 px-3 sm:px-4 lg:px-6">
        <div className="mx-auto flex w-full max-w-[1440px] flex-col overflow-hidden rounded-[26px] border border-foreground/[0.06] bg-white/90 shadow-[0_4px_24px_-6px_rgba(35,48,40,0.14),0_1px_2px_rgba(35,48,40,0.05)] backdrop-blur-xl lg:rounded-full">
          <div className="flex h-14 items-center gap-4 px-4 lg:px-5">
            <Link to="/" className="shrink-0" aria-label="RouteLLM home">
              <Brand />
            </Link>

            <nav className="mx-auto hidden lg:block">
              <div className="flex items-center gap-0.5 rounded-full bg-secondary/70 p-1">
                <NavLinks />
              </div>
            </nav>

            <div className="ml-auto flex items-center gap-2">
              <Tooltip>
                <TooltipTrigger asChild>
                  <span className="hidden items-center gap-2 rounded-full bg-secondary/70 px-2.5 py-1 text-[10.5px] text-foreground/65 sm:inline-flex">
                    <StatusDot ok={online} />
                    {online ? 'API online' : healthQuery.isLoading ? 'Connecting…' : 'API offline'}
                  </span>
                </TooltipTrigger>
                <TooltipContent>
                  <span className="font-mono">{API_BASE_URL}</span>
                </TooltipContent>
              </Tooltip>

              <Button asChild variant="outline" size="sm" className="hidden sm:inline-flex">
                <a href={`${API_BASE_URL}/docs`} target="_blank" rel="noreferrer">
                  API Platform
                  <ArrowUpRight className="size-3.5" />
                </a>
              </Button>
            </div>
          </div>

          {/* Mobile nav */}
          <div className="no-scrollbar flex items-center gap-0.5 overflow-x-auto border-t border-foreground/[0.06] px-3 py-2 lg:hidden">
            <NavLinks compact />
          </div>
        </div>
      </header>

      <main className="mx-auto w-full max-w-[1440px] flex-1 px-4 pb-16 pt-6 lg:px-6 lg:pt-8">
        <Suspense fallback={<LoadingState label="Loading view" />}>
          <Outlet />
        </Suspense>
      </main>

      <footer className="mx-auto w-full max-w-[1440px] px-4 pb-6 lg:px-6">
        <div className="flex flex-col gap-2 rounded-[24px] border border-foreground/[0.06] bg-white px-5 py-5 text-[10.5px] text-foreground/55 shadow-card sm:flex-row sm:items-center sm:justify-between">
          <span>
            <span className="font-medium text-brand">RouteLLM</span> · local-first model routing ·{' '}
            <span className="font-mono text-foreground/65">{API_BASE_URL}</span>
          </span>
          <span>All metrics are read directly from the API and SQLite store. Nothing is fabricated.</span>
        </div>
      </footer>
    </div>
  )
}
