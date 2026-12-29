import { lazy, Suspense } from 'react'
import { SurveyDetailSkeleton, HistoryRouteSkeleton, AdminRouteSkeleton } from './components/Skeleton'
import { RouteLoadBoundary } from './components/RouteLoadBoundary'
import { Navigate, Route, Routes } from 'react-router-dom'
import { ReactQueryDevtools } from '@tanstack/react-query-devtools'
import { Layout } from './components/Layout'
import { SurveyListPage } from './pages/SurveyListPage'
const AdminPage = lazy(() => import('./pages/AdminPage').then(module => ({default: module.AdminPage})))
const HistoryPage = lazy(() => import('./pages/HistoryPage').then(module => ({default: module.HistoryPage})))
const SurveyDetailPage = lazy(() => import('./pages/SurveyDetailPage').then(module => ({default: module.SurveyDetailPage})))

export default function App() {
  return (
    <>
      <Routes>
        <Route element={<Layout />}>
          <Route index element={<SurveyListPage />} />
          <Route path="dashboard" element={<Navigate to="/" replace />} />
          <Route path="history" element={<RouteLoadBoundary key="history"><Suspense fallback={<HistoryRouteSkeleton />}><HistoryPage /></Suspense></RouteLoadBoundary>} />
          <Route path="admin" element={<RouteLoadBoundary key="admin"><Suspense fallback={<AdminRouteSkeleton />}><AdminPage /></Suspense></RouteLoadBoundary>} />
          <Route path="surveys" element={<SurveyListPage />} />
          <Route path="surveys/:id" element={<RouteLoadBoundary key="surveys/:id"><Suspense fallback={<SurveyDetailSkeleton />}><SurveyDetailPage /></Suspense></RouteLoadBoundary>} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Route>
      </Routes>
      {import.meta.env.DEV && <ReactQueryDevtools initialIsOpen={false} />}
    </>
  )
}
