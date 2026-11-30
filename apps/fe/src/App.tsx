import { Navigate, Route, Routes } from 'react-router-dom'
import { ReactQueryDevtools } from '@tanstack/react-query-devtools'
import { Layout } from './components/Layout'
import { CollectModal } from './features/collect/CollectModal'
import { DashboardPage } from './pages/DashboardPage'
import { SurveyListPage } from './pages/SurveyListPage'
import { SurveyDetailPage } from './pages/SurveyDetailPage'

export default function App() {
  return (
    <>
      <Routes>
        <Route element={<Layout />}>
          <Route index element={<DashboardPage />} />
          <Route path="surveys" element={<SurveyListPage />} />
          <Route path="surveys/:id" element={<SurveyDetailPage />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Route>
      </Routes>
      <CollectModal />
      {import.meta.env.DEV && <ReactQueryDevtools initialIsOpen={false} />}
    </>
  )
}
