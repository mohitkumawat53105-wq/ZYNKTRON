import { lazy } from 'react'
import { Toaster } from 'sonner'
import { Navigate, Route, Routes } from 'react-router-dom'

import { AppShell } from '@/components/layout/app-shell'

const OverviewPage = lazy(() => import('@/pages/overview').then((module) => ({ default: module.OverviewPage })))
const PlaygroundPage = lazy(() =>
  import('@/pages/playground').then((module) => ({ default: module.PlaygroundPage })),
)
const ModelsPage = lazy(() => import('@/pages/models').then((module) => ({ default: module.ModelsPage })))
const AnalyticsPage = lazy(() =>
  import('@/pages/analytics').then((module) => ({ default: module.AnalyticsPage })),
)
const HistoryPage = lazy(() => import('@/pages/history').then((module) => ({ default: module.HistoryPage })))
const ExperimentsPage = lazy(() =>
  import('@/pages/experiments').then((module) => ({ default: module.ExperimentsPage })),
)
const ArchitecturePage = lazy(() =>
  import('@/pages/architecture').then((module) => ({ default: module.ArchitecturePage })),
)
const NotFoundPage = lazy(() =>
  import('@/pages/not-found').then((module) => ({ default: module.NotFoundPage })),
)

export default function App() {
  return (
    <>
      <Routes>
        <Route element={<AppShell />}>
          {/* Playground is the default landing page; "/" redirects there so a
              browser refresh or a shared root URL opens the Playground. */}
          <Route index element={<Navigate to="/playground" replace />} />
          <Route path="overview" element={<OverviewPage />} />
          <Route path="playground" element={<PlaygroundPage />} />
          <Route path="models" element={<ModelsPage />} />
          <Route path="analytics" element={<AnalyticsPage />} />
          <Route path="history" element={<HistoryPage />} />
          <Route path="experiments" element={<ExperimentsPage />} />
          <Route path="architecture" element={<ArchitecturePage />} />
          <Route path="*" element={<NotFoundPage />} />
        </Route>
      </Routes>
      <Toaster
        theme="light"
        position="bottom-right"
        toastOptions={{
          style: {
            background: '#ffffff',
            border: '1px solid rgba(0,0,0,0.08)',
            color: 'rgba(0,0,0,0.85)',
            boxShadow: '0 12px 32px -16px rgba(35, 48, 40, 0.3)',
            fontSize: '12.5px',
            borderRadius: '12px',
          },
        }}
      />
    </>
  )
}
