import { NavLink, Outlet } from 'react-router-dom'
import { useParticipationStore } from '../stores/participationStore'
const items = [{to:'/', label:'설문', end:true},{to:'/dashboard', label:'대시보드', end:true},{to:'/history', label:'내 참여 기록', end:true},{to:'/admin', label:'운영자', end:false}]
export function Layout() {
  const storageError = useParticipationStore(state => state.storageError)
  return <div className="min-h-dvh bg-[var(--surface-primary)] text-[var(--text-primary)]">
    <a href="#main-content" onClick={e=>{e.preventDefault(); document.getElementById('main-content')?.focus()}} className="sr-only focus:not-sr-only focus:fixed focus:z-50 focus:left-4 focus:top-2 focus:rounded focus:bg-white focus:p-3">본문으로 건너뛰기</a>
    <header className="sticky top-0 z-20 border-b border-[var(--border-subtle)] bg-white">
      <div className="survey-header mx-auto flex max-w-4xl flex-wrap items-center justify-between gap-2 px-4">
        <NavLink to="/" className="survey-brand">설문 모아보기</NavLink>
        <nav aria-label="주 내비게이션" className="survey-navigation flex flex-wrap">
          {items.map(({to,label,end})=><NavLink key={to} to={to} end={end} className={({isActive})=>`survey-nav-link ${isActive ? "is-current" : ""}`}>{label}</NavLink>)}
        </nav>
      </div>
    </header>
    <main id="main-content" tabIndex={-1} className="survey-main mx-auto w-full max-w-4xl px-4 sm:px-6">
      {storageError && <p role="alert" className="mb-3 rounded-lg border border-red-200 bg-white p-3 text-red-700 text-sm">{storageError}</p>}
      <Outlet />
    </main>
  </div>
}
