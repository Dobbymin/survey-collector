import { NavLink, Outlet } from 'react-router-dom'
import { useUiStore } from '../stores/uiStore'

const NAV_ITEMS = [
  { to: '/', label: '대시보드', end: true },
  { to: '/surveys', label: '설문 목록', end: false },
]

export function Layout() {
  const sidebarOpen = useUiStore((state) => state.sidebarOpen)
  const toggleSidebar = useUiStore((state) => state.toggleSidebar)
  const openCollectModal = useUiStore((state) => state.openCollectModal)

  return (
    <div className="flex min-h-screen bg-slate-100">
      {sidebarOpen && (
        <aside className="w-56 shrink-0 border-r border-slate-200 bg-white">
          <div className="border-b border-slate-100 p-5">
            <p className="text-lg font-bold text-slate-800">Survey Collector</p>
            <p className="mt-1 text-xs text-slate-400">Hermes Agent 기반 설문 아카이브</p>
          </div>
          <nav className="p-3">
            {NAV_ITEMS.map(({ to, label, end }) => (
              <NavLink
                key={to}
                to={to}
                end={end}
                className={({ isActive }) =>
                  `block rounded-lg px-3 py-2 text-sm ${
                    isActive
                      ? 'bg-orange-50 font-medium text-orange-700'
                      : 'text-slate-600 hover:bg-slate-50'
                  }`
                }
              >
                {label}
              </NavLink>
            ))}
          </nav>
        </aside>
      )}
      <div className="min-w-0 flex-1">
        <header className="flex items-center justify-between border-b border-slate-200 bg-white px-4 py-3">
          <button
            onClick={toggleSidebar}
            aria-label="사이드바 토글"
            className="rounded-lg px-2 py-1 text-slate-500 hover:bg-slate-100"
          >
            ☰
          </button>
          <button
            onClick={openCollectModal}
            className="rounded-lg bg-orange-600 px-3 py-1.5 text-sm text-white hover:bg-orange-700"
          >
            설문 수집
          </button>
        </header>
        <main className="mx-auto max-w-5xl p-4">
          <Outlet />
        </main>
      </div>
    </div>
  )
}
