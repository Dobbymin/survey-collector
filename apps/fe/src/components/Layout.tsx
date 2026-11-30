import { useEffect } from 'react'
import { NavLink, Outlet } from 'react-router-dom'
import { useUiStore } from '../stores/uiStore'

const NAV_ITEMS = [
  { to: '/', label: '대시보드', end: true },
  { to: '/surveys', label: '설문 목록', end: false },
]

export function Layout() {
  const sidebarOpen = useUiStore((state) => state.sidebarOpen)
  const toggleSidebar = useUiStore((state) => state.toggleSidebar)
  const closeSidebar = useUiStore((state) => state.closeSidebar)
  const openCollectModal = useUiStore((state) => state.openCollectModal)

  useEffect(() => {
    if (!sidebarOpen) return
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') closeSidebar()
    }
    window.addEventListener('keydown', handleKeyDown)
    return () => window.removeEventListener('keydown', handleKeyDown)
  }, [sidebarOpen, closeSidebar])

  return (
    <div className="flex h-dvh w-full overflow-hidden bg-[var(--surface-canvas)] text-[var(--text-primary)]">
      {sidebarOpen && (
        <div
          className="fixed inset-0 z-30 bg-black/40 md:hidden"
          onClick={closeSidebar}
          aria-hidden="true"
        />
      )}

      <aside
        id="app-sidebar"
        aria-label="주 내비게이션"
        className={`${
          sidebarOpen ? 'fixed inset-y-0 left-0 z-40 flex' : 'hidden'
        } h-full w-60 shrink-0 flex-col border-r border-[var(--border-subtle)] bg-[var(--surface-sidebar)] md:static md:z-auto md:flex`}
      >
        <div className="flex h-14 shrink-0 items-center justify-between border-b border-[var(--border-subtle)] px-4">
          <div className="min-w-0">
            <p className="truncate text-sm font-semibold tracking-tight text-[var(--text-primary)]">
              Survey Collector
            </p>
            <p className="truncate text-[11px] text-[var(--text-muted)]">설문 아카이브</p>
          </div>
          <button
            type="button"
            onClick={closeSidebar}
            aria-label="사이드바 닫기"
            className="cursor-pointer rounded-md border border-[var(--border-strong)] bg-white px-2 py-1 text-xs font-medium text-[var(--text-secondary)] hover:bg-[var(--surface-hover)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-zinc-900 md:hidden"
          >
            닫기
          </button>
        </div>

        <nav className="min-h-0 flex-1 space-y-1 overflow-y-auto p-3">
          {NAV_ITEMS.map(({ to, label, end }) => (
            <NavLink
              key={to}
              to={to}
              end={end}
              onClick={closeSidebar}
              className={({ isActive }) =>
                `block rounded-md px-3 py-2 text-sm transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-zinc-900 ${
                  isActive
                    ? 'bg-zinc-900 font-medium text-white'
                    : 'text-[var(--text-secondary)] hover:bg-zinc-200/70 hover:text-[var(--text-primary)]'
                }`
              }
            >
              {label}
            </NavLink>
          ))}
        </nav>
      </aside>

      <div className="flex min-h-0 min-w-0 flex-1 flex-col overflow-hidden">
        <header className="z-20 flex h-14 shrink-0 items-center justify-between border-b border-[var(--border-subtle)] bg-[var(--surface-primary)] px-4">
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={toggleSidebar}
              aria-label={sidebarOpen ? '사이드바 닫기' : '사이드바 열기'}
              aria-expanded={sidebarOpen}
              aria-controls="app-sidebar"
              className="cursor-pointer rounded-md border border-[var(--border-strong)] bg-white px-3 py-1 text-sm text-[var(--text-primary)] hover:bg-[var(--surface-hover)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-zinc-900 md:hidden"
            >
              ☰
            </button>
            <span className="text-sm font-semibold tracking-tight text-[var(--text-primary)] md:hidden">
              Survey Collector
            </span>
          </div>

          <button
            type="button"
            onClick={openCollectModal}
            className="cursor-pointer rounded-md bg-[var(--action-primary-bg)] px-3 py-2 text-xs font-medium text-[var(--action-primary-text)] hover:bg-[var(--action-primary-hover)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-zinc-900 focus-visible:ring-offset-2"
          >
            설문 수집
          </button>
        </header>

        <main className="min-h-0 flex-1 overflow-y-auto">
          <div className="mx-auto w-full max-w-6xl px-4 py-6 md:px-6">
            <Outlet />
          </div>
        </main>
      </div>
    </div>
  )
}
