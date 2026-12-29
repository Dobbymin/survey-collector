import { Link, NavLink, Outlet, useLocation } from 'react-router-dom'
import { useParticipationStore } from '../stores/participationStore'
import { secondaryAction } from './design'

export function Layout() {
  const storageError = useParticipationStore(state => state.storageError)
  const { pathname } = useLocation()
  const path = pathname.replace(/\/+$/, '') || '/'
  const surveysActive = path === '/' || path === '/surveys' || path.startsWith('/surveys/')
  const historyActive = path === '/history'
  return <div className="min-h-dvh bg-[var(--surface-primary)] text-[var(--text-primary)]">
    <a href="#main-content" onClick={e=>{e.preventDefault(); document.getElementById('main-content')?.focus()}} className="sr-only focus:not-sr-only focus:fixed focus:z-50 focus:left-4 focus:top-2 focus:rounded focus:bg-white focus:p-3">본문으로 건너뛰기</a>
    <header className="sticky top-0 z-20 border-b border-[var(--border-subtle)] bg-white">
      <div className="survey-header mx-auto max-w-4xl px-4 sm:px-6">
        <Link to="/" className="survey-brand" aria-label="설문 모아보기 홈">설문 모아보기</Link>
        <nav aria-label="주 내비게이션" className="survey-navigation">
          <Link to="/" aria-current={surveysActive ? 'location' : undefined} className={`survey-nav-link ${surveysActive ? 'is-current' : ''}`}>설문</Link>
          <Link to="/history" aria-current={historyActive ? 'page' : undefined} className={`survey-nav-link ${historyActive ? 'is-current' : ''}`}>내 참여 기록</Link>
        </nav>
        <NavLink to="/admin" className={({isActive}) => secondaryAction + ` survey-admin-link ${isActive ? 'is-current' : ''}`}>운영자</NavLink>
      </div>
    </header>
    <main id="main-content" tabIndex={-1} className="survey-main mx-auto w-full max-w-4xl px-4 sm:px-6">
      {storageError && <p role="alert" className="mb-3 rounded-lg border border-red-200 bg-white p-3 text-red-700 text-sm">{storageError}</p>}
      <Outlet />
    </main>
  </div>
}
