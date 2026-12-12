import { useQuery } from '@tanstack/react-query'
import {
  Activity,
  Boxes,
  FlaskConical,
  LayoutDashboard,
  Menu,
  MessageSquare,
  Network,
  Plus,
  ScrollText,
  Trash2,
  X,
} from 'lucide-react'
import { Suspense, useEffect, useState } from 'react'
import { Link, NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom'

import { Brand } from '@/components/common/brand'
import { LoadingState } from '@/components/common/states'
import { StatusDot } from '@/components/common/status'
import { Button } from '@/components/ui/button'
import { Tooltip, TooltipContent, TooltipTrigger } from '@/components/ui/tooltip'
import { API_ORIGIN, fetchHealth } from '@/lib/api'
import { useChat } from '@/lib/chat'
import { formatRelative } from '@/lib/format'
import { cn } from '@/lib/utils'

const WORKSPACE_NAV = [
  { to: '/playground', label: 'Playground', icon: MessageSquare },
  { to: '/overview', label: 'Overview', icon: LayoutDashboard },
  { to: '/analytics', label: 'Analytics', icon: Activity },
  { to: '/history', label: 'History', icon: ScrollText },
]

const SYSTEM_NAV = [
  { to: '/models', label: 'Models', icon: Boxes },
  { to: '/experiments', label: 'Experiments', icon: FlaskConical },
  { to: '/architecture', label: 'Architecture', icon: Network },
]

function NavItem({
  to,
  label,
  icon: Icon,
  onNavigate,
}: {
  to: string
  label: string
  icon: typeof MessageSquare
  onNavigate?: () => void
}) {
  return (
    <NavLink
      to={to}
      onClick={onNavigate}
      className={({ isActive }) =>
        cn(
          'group flex h-8 items-center gap-2.5 rounded-md px-2.5 text-[12px] font-medium transition-colors',
          isActive
            ? 'bg-foreground/[0.07] text-foreground'
            : 'text-foreground/48 hover:bg-foreground/[0.04] hover:text-foreground/85',
        )
      }
    >
      {({ isActive }) => (
        <>
          <Icon className={cn('size-3.5', isActive ? 'text-brand' : 'text-foreground/40')} />
          <span>{label}</span>
          {isActive && <span className="ml-auto size-1 rounded-full bg-brand" />}
        </>
      )}
    </NavLink>
  )
}

function SidebarContent({ onNavigate }: { onNavigate?: () => void }) {
  const navigate = useNavigate()
  const { threads, activeThreadId, newChat, selectThread, deleteThread, clearAll, sending } = useChat()

  const startNewChat = () => {
    newChat()
    navigate('/playground')
    onNavigate?.()
    requestAnimationFrame(() => window.dispatchEvent(new Event('zynktron:focus-composer')))
  }

  const openThread = (id: string) => {
    selectThread(id)
    navigate('/playground')
    onNavigate?.()
  }

  const recent = [...threads]
    .filter((thread) => thread.messages.length > 0)
    .sort((a, b) => new Date(b.updatedAt).getTime() - new Date(a.updatedAt).getTime())
    .slice(0, 8)

  return (
    <div className="flex h-full flex-col">
      <div className="flex h-[68px] shrink-0 items-center px-5">
        <Link
          to="/playground"
          onClick={onNavigate}
          className="rounded-md focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand/40"
          aria-label="ZYNKTRON home"
        >
          <Brand />
        </Link>
      </div>

      <div className="px-3">
        <Button variant="accent" className="h-9 w-full justify-start gap-2.5 px-3" onClick={startNewChat}>
          <Plus className="size-4" />
          New chat
        </Button>
      </div>

      <nav className="mt-5 space-y-5 px-3">
        <div>
          <div className="label-mono px-2.5 pb-1.5">Workspace</div>
          <div className="space-y-0.5">
            {WORKSPACE_NAV.map((item) => (
              <NavItem key={item.to} {...item} onNavigate={onNavigate} />
            ))}
          </div>
        </div>
        <div>
          <div className="label-mono px-2.5 pb-1.5">Configure</div>
          <div className="space-y-0.5">
            {SYSTEM_NAV.map((item) => (
              <NavItem key={item.to} {...item} onNavigate={onNavigate} />
            ))}
          </div>
        </div>
      </nav>

      <div className="mt-6 flex min-h-0 flex-1 flex-col px-3">
        <div className="flex items-center justify-between px-2.5 pb-1.5">
          <span className="label-mono">Recent chats</span>
          {recent.length > 0 && (
            <button
              type="button"
              onClick={() => {
                if (window.confirm('Clear all local chats in this tab?')) clearAll()
              }}
              disabled={sending}
              className="rounded p-1 text-foreground/35 transition-colors hover:bg-foreground/[0.06] hover:text-foreground/70 disabled:opacity-40"
              aria-label="Clear all local chats"
              title="Clear all local chats"
            >
              <Trash2 className="size-3" />
            </button>
          )}
        </div>
        <div className="no-scrollbar -mx-1 min-h-0 flex-1 overflow-y-auto px-1 pb-2">
          {recent.length === 0 ? (
            <p className="px-2.5 py-2 text-[11px] leading-relaxed text-foreground/30">
              Chats stay in this tab. Start a conversation to see it here.
            </p>
          ) : (
            <div className="space-y-0.5">
              {recent.map((thread) => (
                <div
                  key={thread.id}
                  className={cn(
                    'group flex items-center gap-1 rounded-md pr-1 transition-colors',
                    thread.id === activeThreadId
                      ? 'bg-foreground/[0.055]'
                      : 'hover:bg-foreground/[0.035]',
                  )}
                >
                  <button
                    type="button"
                    onClick={() => openThread(thread.id)}
                    className="min-w-0 flex-1 px-2.5 py-1.5 text-left"
                  >
                    <span
                      className={cn(
                        'block truncate text-[11.5px]',
                        thread.id === activeThreadId ? 'text-foreground/80' : 'text-foreground/50',
                      )}
                    >
                      {thread.title}
                    </span>
                    <span className="mt-0.5 block font-mono text-[9px] text-foreground/28">
                      {formatRelative(thread.updatedAt)}
                    </span>
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      if (window.confirm(`Delete “${thread.title}” from this tab?`)) deleteThread(thread.id)
                    }}
                    className="rounded p-1.5 text-foreground/40 opacity-100 transition-all hover:bg-foreground/[0.07] hover:text-foreground/75 focus-visible:opacity-100 lg:opacity-0 lg:group-hover:opacity-100"
                    aria-label={`Delete ${thread.title}`}
                    title="Delete chat"
                  >
                    <Trash2 className="size-3.5" />
                  </button>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      <SidebarFooter />
    </div>
  )
}

function SidebarFooter() {
  const healthQuery = useQuery({
    queryKey: ['health'],
    queryFn: fetchHealth,
    refetchInterval: 30_000,
    retry: 1,
  })
  const online = healthQuery.isSuccess && healthQuery.data.status === 'ok'

  return (
    <div className="shrink-0 border-t border-foreground/[0.07] px-4 py-3">
      <Tooltip>
        <TooltipTrigger asChild>
          <div className="flex cursor-default items-center gap-2 text-[10px] text-foreground/45">
            <StatusDot ok={online} />
            <span>{online ? 'API online' : healthQuery.isLoading ? 'Connecting…' : 'API offline'}</span>
            <span className="ml-auto font-mono text-[9px] text-foreground/30">
              {healthQuery.data?.version ?? '—'}
            </span>
          </div>
        </TooltipTrigger>
        <TooltipContent>
          <span className="font-mono">{API_ORIGIN}</span>
        </TooltipContent>
      </Tooltip>
      <p className="mt-2 text-[9.5px] leading-relaxed text-foreground/25">
        Chats are stored in this tab only. API keys never leave memory.
      </p>
    </div>
  )
}

export function AppShell() {
  const location = useLocation()
  const [mobileOpen, setMobileOpen] = useState(false)
  const isPlayground = location.pathname.startsWith('/playground')

  useEffect(() => {
    if (!mobileOpen) return
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') setMobileOpen(false)
    }
    const previousOverflow = document.body.style.overflow
    document.body.style.overflow = 'hidden'
    window.addEventListener('keydown', onKeyDown)
    return () => {
      document.body.style.overflow = previousOverflow
      window.removeEventListener('keydown', onKeyDown)
    }
  }, [mobileOpen])

  return (
    <div className="min-h-screen bg-background">
      <aside className="fixed inset-y-0 left-0 z-40 hidden w-[272px] border-r border-foreground/[0.07] bg-[#0B0C08] lg:block">
        <SidebarContent />
      </aside>

      <header className="sticky top-0 z-30 flex h-14 items-center justify-between border-b border-foreground/[0.07] bg-background/90 px-4 backdrop-blur lg:hidden">
        <Link
          to="/playground"
          className="rounded-md focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand/40"
          aria-label="ZYNKTRON home"
        >
          <Brand />
        </Link>
        <div className="flex items-center gap-1">
          <Button variant="ghost" size="icon" onClick={() => setMobileOpen(true)} aria-label="Open navigation">
            <Menu className="size-4" />
          </Button>
        </div>
      </header>

      {mobileOpen && (
        <div className="fixed inset-0 z-50 lg:hidden">
          <button
            type="button"
            className="absolute inset-0 bg-black/65 backdrop-blur-sm"
            onClick={() => setMobileOpen(false)}
            aria-label="Close navigation"
          />
          <div
            role="dialog"
            aria-modal="true"
            aria-label="Navigation"
            className="absolute inset-y-0 left-0 w-[292px] border-r border-foreground/[0.08] bg-[#0B0C08] shadow-float"
          >
            <button
              type="button"
              onClick={() => setMobileOpen(false)}
              className="absolute right-3 top-3 z-10 rounded-md p-1.5 text-foreground/45 hover:bg-foreground/[0.06] hover:text-foreground"
              aria-label="Close navigation"
              autoFocus
            >
              <X className="size-4" />
            </button>
            <SidebarContent onNavigate={() => setMobileOpen(false)} />
          </div>
        </div>
      )}

      <div className="lg:pl-[272px]">
        <main
          className={cn(
            'mx-auto w-full max-w-[1440px]',
            isPlayground
              ? 'h-[calc(100dvh-3.5rem)] overflow-hidden lg:h-dvh'
              : 'min-h-[calc(100dvh-3.5rem)] px-4 pb-10 pt-6 sm:px-6 lg:min-h-dvh lg:px-8 lg:pb-12 lg:pt-8',
          )}
        >
          <Suspense fallback={<LoadingState label="Loading view" />}>
            <Outlet />
          </Suspense>
          {!isPlayground && (
            <footer className="mt-12 flex flex-col gap-1.5 border-t border-foreground/[0.07] pt-5 text-[10px] text-foreground/35 sm:flex-row sm:items-center sm:justify-between">
              <span>
                <span className="font-mono tracking-[0.08em] text-foreground/55">ZYNKTRON</span>
                <span className="mx-2 text-foreground/20">/</span>
                Routing control plane
              </span>
              <span>
                Metrics read directly from the API and SQLite. Nothing is fabricated.
              </span>
            </footer>
          )}
        </main>
      </div>
    </div>
  )
}
