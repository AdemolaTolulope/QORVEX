/** Application shell: collapsible sidebar, top bar and content region. */
import { clsx } from 'clsx'
import {
  Activity,
  Atom,
  BookOpen,
  Boxes,
  ChevronLeft,
  CircleDot,
  Database,
  Dna,
  FileText,
  FlaskConical,
  GitCompareArrows,
  LayoutDashboard,
  Menu,
  Microscope,
  Sparkles,
  TestTubeDiagonal,
  X,
} from 'lucide-react'
import { type ReactNode, useState } from 'react'
import { NavLink, useLocation } from 'react-router-dom'
import { useWorkspace } from '../store/workspace'
import { QorvexMark } from '../lib/brand'

export const MODULES = [
  { to: '/workspace/overview', label: 'Overview', icon: LayoutDashboard, key: 'overview' },
  { to: '/workspace/sequence', label: 'Sequence Intelligence', icon: Dna, key: 'sequence' },
  { to: '/workspace/transcription', label: 'Transcription & Translation', icon: GitCompareArrows, key: 'transcription' },
  { to: '/workspace/orf', label: 'ORF Explorer', icon: CircleDot, key: 'orf' },
  { to: '/workspace/protein', label: 'Protein Intelligence', icon: Atom, key: 'protein' },
  { to: '/workspace/variants', label: 'Variant Analysis', icon: TestTubeDiagonal, key: 'variants' },
  { to: '/workspace/ml', label: 'Machine Learning', icon: Sparkles, key: 'ml' },
  { to: '/workspace/benchmark', label: 'Model Benchmarking', icon: Activity, key: 'benchmark' },
  { to: '/workspace/reports', label: 'Research Reporting', icon: FileText, key: 'reports' },
  { to: '/workspace/docs', label: 'Documentation', icon: BookOpen, key: 'docs' },
] as const

export function AppShell({ children }: { children: ReactNode }) {
  const { sidebarCollapsed, toggleSidebar, sequence, sequenceName, activeProjectName } = useWorkspace()
  const [mobileOpen, setMobileOpen] = useState(false)
  const location = useLocation()
  const active = MODULES.find((module) => location.pathname.startsWith(module.to))

  return (
    <div className="flex min-h-screen bg-bg-primary">
      {/* Mobile overlay */}
      {mobileOpen && (
        <div
          className="fixed inset-0 z-40 bg-[#03080F]/80 backdrop-blur-sm lg:hidden"
          onClick={() => setMobileOpen(false)}
        />
      )}

      {/* Sidebar */}
      <aside
        className={clsx(
          'fixed inset-y-0 left-0 z-50 flex flex-col border-r border-line bg-bg-secondary/95 backdrop-blur-xl transition-all duration-200 lg:sticky lg:top-0 lg:h-screen lg:translate-x-0',
          sidebarCollapsed ? 'w-[68px]' : 'w-[264px]',
          mobileOpen ? 'translate-x-0' : '-translate-x-full',
        )}
      >
        {/* Brand */}
        <div className="flex h-16 items-center justify-between border-b border-line px-4">
          <NavLink to="/" className="flex min-w-0 items-center gap-2.5" onClick={() => setMobileOpen(false)}>
            <QorvexMark size={sidebarCollapsed ? 32 : 34} />
            {!sidebarCollapsed && (
              <div className="min-w-0">
                <div className="font-mono text-sm font-semibold tracking-[0.16em] text-ink-primary">QORVEX</div>
                <div className="truncate text-[0.5625rem] uppercase tracking-[0.14em] text-ink-muted">
                  Molecular Intelligence
                </div>
              </div>
            )}
          </NavLink>
          <button
            type="button"
            onClick={() => setMobileOpen(false)}
            className="qorvex-btn-ghost !p-1.5 lg:hidden"
            aria-label="Close navigation"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        {/* Sequence context */}
        {!sidebarCollapsed && (
          <div className="border-b border-line px-4 py-3">
            <div className="qorvex-stat-label mb-1">Active sequence</div>
            <div className="truncate font-mono text-2xs text-ink-primary" title={sequenceName}>
              {sequenceName}
            </div>
            <div className="mt-1 flex items-center gap-2 text-2xs text-ink-muted">
              <span className="font-mono">{sequence.replace(/[^A-Za-z]/g, '').length.toLocaleString()} nt</span>
              {activeProjectName && (
                <>
                  <span className="text-line-strong">·</span>
                  <span className="truncate">{activeProjectName}</span>
                </>
              )}
            </div>
          </div>
        )}

        {/* Navigation */}
        <nav className="flex-1 space-y-0.5 overflow-y-auto px-2.5 py-3">
          {!sidebarCollapsed && (
            <div className="px-2 pb-1.5 pt-1 text-[0.5625rem] font-semibold uppercase tracking-[0.16em] text-ink-muted/70">
              Scientific Workspace
            </div>
          )}
          {MODULES.map(({ to, label, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              onClick={() => setMobileOpen(false)}
              title={sidebarCollapsed ? label : undefined}
              className={({ isActive }) =>
                clsx(
                  'group relative flex items-center gap-2.5 rounded-lg px-2.5 py-2 text-[0.8125rem] transition-all',
                  isActive
                    ? 'bg-gradient-to-r from-cyan/[0.13] to-transparent font-medium text-cyan'
                    : 'text-ink-secondary hover:bg-white/[0.035] hover:text-ink-primary',
                  sidebarCollapsed && 'justify-center px-0',
                )
              }
            >
              {({ isActive }) => (
                <>
                  {isActive && (
                    <span className="absolute inset-y-1.5 left-0 w-[2px] rounded-full bg-cyan shadow-[0_0_8px_rgba(56,189,248,0.8)]" />
                  )}
                  <Icon className={clsx('h-[1.05rem] w-[1.05rem] shrink-0', isActive ? 'text-cyan' : 'text-ink-muted group-hover:text-ink-secondary')} />
                  {!sidebarCollapsed && <span className="truncate">{label}</span>}
                </>
              )}
            </NavLink>
          ))}
        </nav>

        {/* Footer */}
        <div className="border-t border-line p-2.5">
          <button
            type="button"
            onClick={toggleSidebar}
            className={clsx(
              'hidden w-full items-center gap-2 rounded-lg px-2.5 py-2 text-2xs text-ink-muted transition-colors hover:bg-white/[0.04] hover:text-ink-secondary lg:flex',
              sidebarCollapsed && 'justify-center px-0',
            )}
            title={sidebarCollapsed ? 'Expand sidebar' : 'Collapse sidebar'}
          >
            <ChevronLeft className={clsx('h-3.5 w-3.5 transition-transform', sidebarCollapsed && 'rotate-180')} />
            {!sidebarCollapsed && <span>Collapse</span>}
          </button>
          {!sidebarCollapsed && (
            <div className="mt-1 flex items-center gap-1.5 px-2.5 py-1 text-[0.5625rem] text-ink-muted/60">
              <Microscope className="h-3 w-3" />
              <span>v1.0.0 · research use</span>
            </div>
          )}
        </div>
      </aside>

      {/* Main */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 flex h-16 items-center justify-between gap-4 border-b border-line bg-bg-primary/85 px-4 backdrop-blur-xl sm:px-6">
          <div className="flex min-w-0 items-center gap-3">
            <button
              type="button"
              onClick={() => setMobileOpen(true)}
              className="qorvex-btn-ghost !p-2 lg:hidden"
              aria-label="Open navigation"
            >
              <Menu className="h-4 w-4" />
            </button>
            <div className="min-w-0">
              <div className="flex items-center gap-2">
                {active && <active.icon className="h-4 w-4 text-cyan" />}
                <h1 className="truncate text-sm font-semibold tracking-tight text-ink-primary">
                  {active?.label ?? 'Workspace'}
                </h1>
              </div>
              <p className="hidden truncate text-2xs text-ink-muted sm:block">
                Quality-aware Open Reading Frame and Variant Exploration Engine
              </p>
            </div>
          </div>
          <div className="flex items-center gap-1.5">
            <div className="hidden items-center gap-1.5 rounded-lg border border-line bg-surface/60 px-2.5 py-1.5 md:flex">
              <Dna className="h-3.5 w-3.5 text-teal" />
              <span className="font-mono text-2xs text-ink-secondary">
                {sequence.replace(/[^A-Za-z]/g, '').length.toLocaleString()} nt
              </span>
            </div>
            <div className="hidden items-center gap-1.5 rounded-lg border border-line bg-surface/60 px-2.5 py-1.5 md:flex">
              <Boxes className="h-3.5 w-3.5 text-violet" />
              <span className="font-mono text-2xs text-ink-secondary">10 modules</span>
            </div>
            <div className="flex items-center gap-1.5 rounded-lg border border-line bg-surface/60 px-2.5 py-1.5">
              <span className="relative flex h-1.5 w-1.5">
                <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-teal opacity-60" />
                <span className="relative inline-flex h-1.5 w-1.5 rounded-full bg-teal" />
              </span>
              <span className="text-2xs text-ink-secondary">API</span>
            </div>
          </div>
        </header>
        <main className="min-w-0 flex-1 px-4 py-5 sm:px-6 sm:py-6">{children}</main>
      </div>
    </div>
  )
}

export function ModuleFallbackIcon() {
  return <FlaskConical className="h-4 w-4" />
}

export function DatabaseIcon() {
  return <Database className="h-4 w-4" />
}
