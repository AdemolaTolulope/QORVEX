/** Shared UI primitives for the QORVEX scientific interface. */
import { clsx } from 'clsx'
import { AlertTriangle, ArrowRight, Check, ChevronDown, Info, Loader2, X } from 'lucide-react'
import { type ReactNode, useState } from 'react'

/* ------------------------------------------------------------------ Panel -- */

export function Panel({
  title,
  subtitle,
  actions,
  children,
  className,
  bodyClassName,
  flush,
  icon,
}: {
  title?: ReactNode
  subtitle?: ReactNode
  actions?: ReactNode
  children: ReactNode
  className?: string
  bodyClassName?: string
  flush?: boolean
  icon?: ReactNode
}) {
  return (
    <section className={clsx('qorvex-panel', className)}>
      {(title || actions) && (
        <header className="qorvex-panel-header">
          <div className="flex min-w-0 items-center gap-2.5">
            {icon && <span className="text-cyan">{icon}</span>}
            <div className="min-w-0">
              {title && <h2 className="qorvex-panel-title truncate">{title}</h2>}
              {subtitle && <p className="mt-0.5 truncate text-xs text-ink-muted">{subtitle}</p>}
            </div>
          </div>
          {actions && <div className="flex shrink-0 items-center gap-2">{actions}</div>}
        </header>
      )}
      <div className={flush ? undefined : clsx('qorvex-panel-body', bodyClassName)}>{children}</div>
    </section>
  )
}

/* ------------------------------------------------------------------ Stats -- */

export function Stat({
  label,
  value,
  hint,
  tone = 'default',
  mono = true,
}: {
  label: string
  value: ReactNode
  hint?: ReactNode
  tone?: 'default' | 'cyan' | 'teal' | 'violet' | 'amber'
  mono?: boolean
}) {
  const tones = {
    default: 'text-ink-primary',
    cyan: 'text-cyan',
    teal: 'text-teal',
    violet: 'text-violet',
    amber: 'text-amber',
  }
  return (
    <div className="qorvex-stat">
      <div className="qorvex-stat-label">{label}</div>
      <div className={clsx('qorvex-stat-value', tones[tone], !mono && 'font-sans')}>{value}</div>
      {hint && <div className="mt-0.5 truncate text-2xs text-ink-muted">{hint}</div>}
    </div>
  )
}

export function StatGrid({ children, cols = 4 }: { children: ReactNode; cols?: 2 | 3 | 4 | 5 | 6 }) {
  const grid = {
    2: 'grid-cols-2',
    3: 'grid-cols-2 lg:grid-cols-3',
    4: 'grid-cols-2 lg:grid-cols-4',
    5: 'grid-cols-2 lg:grid-cols-5',
    6: 'grid-cols-2 lg:grid-cols-3 xl:grid-cols-6',
  }[cols]
  return <div className={clsx('grid gap-2.5', grid)}>{children}</div>
}

/* ----------------------------------------------------------------- Badges -- */

export function Badge({
  children,
  tone = 'slate',
  className,
}: {
  children: ReactNode
  tone?: 'cyan' | 'teal' | 'violet' | 'amber' | 'slate'
  className?: string
}) {
  const tones = {
    cyan: 'qorvex-badge-cyan',
    teal: 'qorvex-badge-teal',
    violet: 'qorvex-badge-violet',
    amber: 'qorvex-badge-amber',
    slate: 'qorvex-badge-slate',
  }
  return <span className={clsx(tones[tone], className)}>{children}</span>
}

/* ----------------------------------------------------------------- Alerts -- */

export function Alert({
  tone = 'info',
  title,
  children,
  className,
}: {
  tone?: 'info' | 'warning' | 'error' | 'success'
  title?: string
  children: ReactNode
  className?: string
}) {
  const config = {
    info: { border: 'border-cyan/25', bg: 'bg-cyan/[0.055]', text: 'text-cyan', Icon: Info },
    warning: { border: 'border-amber/25', bg: 'bg-amber/[0.06]', text: 'text-amber', Icon: AlertTriangle },
    error: { border: 'border-red-400/30', bg: 'bg-red-400/[0.06]', text: 'text-red-300', Icon: AlertTriangle },
    success: { border: 'border-teal/25', bg: 'bg-teal/[0.06]', text: 'text-teal', Icon: Check },
  }[tone]
  return (
    <div className={clsx('flex gap-2.5 rounded-lg border px-3.5 py-3', config.border, config.bg, className)}>
      <config.Icon className={clsx('mt-0.5 h-4 w-4 shrink-0', config.text)} />
      <div className="min-w-0 text-xs leading-relaxed text-ink-secondary">
        {title && <div className={clsx('mb-0.5 font-semibold', config.text)}>{title}</div>}
        {children}
      </div>
    </div>
  )
}

export function Disclaimer({ children, className }: { children: ReactNode; className?: string }) {
  return (
    <div className={clsx('qorvex-disclaimer flex gap-2', className)}>
      <Info className="mt-0.5 h-3.5 w-3.5 shrink-0 opacity-80" />
      <span>{children}</span>
    </div>
  )
}

/* ------------------------------------------------------------------ Empty -- */

export function EmptyState({
  icon,
  title,
  description,
  action,
}: {
  icon: ReactNode
  title: string
  description: string
  action?: ReactNode
}) {
  return (
    <div className="flex flex-col items-center justify-center px-6 py-14 text-center">
      <div className="mb-4 flex h-12 w-12 items-center justify-center rounded-xl border border-line-strong bg-surface text-cyan/70">
        {icon}
      </div>
      <h3 className="text-sm font-semibold text-ink-primary">{title}</h3>
      <p className="mt-1.5 max-w-sm text-xs leading-relaxed text-ink-secondary">{description}</p>
      {action && <div className="mt-5">{action}</div>}
    </div>
  )
}

/* ------------------------------------------------------------------- Load -- */

export function LoadingBlock({ label = 'Running analysis…' }: { label?: string }) {
  return (
    <div className="flex flex-col items-center justify-center px-6 py-14">
      <Loader2 className="h-6 w-6 animate-spin text-cyan" />
      <p className="mt-3 text-xs text-ink-secondary">{label}</p>
      <div className="mt-5 w-full max-w-md space-y-2">
        <div className="qorvex-skeleton h-2 w-full" />
        <div className="qorvex-skeleton h-2 w-4/5" />
        <div className="qorvex-skeleton h-2 w-2/3" />
      </div>
    </div>
  )
}

export function Spinner({ className }: { className?: string }) {
  return <Loader2 className={clsx('h-4 w-4 animate-spin', className)} />
}

/* ----------------------------------------------------------------- Toggle -- */

export function Toggle({
  checked,
  onChange,
  label,
  description,
}: {
  checked: boolean
  onChange: (value: boolean) => void
  label: string
  description?: string
}) {
  return (
    <label className="flex cursor-pointer items-start justify-between gap-3 py-1.5">
      <span className="min-w-0">
        <span className="block text-xs font-medium text-ink-primary">{label}</span>
        {description && <span className="mt-0.5 block text-2xs leading-relaxed text-ink-muted">{description}</span>}
      </span>
      <button
        type="button"
        role="switch"
        aria-checked={checked}
        aria-label={label}
        onClick={() => onChange(!checked)}
        className={clsx(
          'relative mt-0.5 h-5 w-9 shrink-0 rounded-full border transition-colors',
          checked ? 'border-cyan/50 bg-cyan/25' : 'border-line-strong bg-surface',
        )}
      >
        <span
          className={clsx(
            'absolute top-0.5 h-3.5 w-3.5 rounded-full transition-all',
            checked ? 'left-[1.1rem] bg-cyan' : 'left-0.5 bg-ink-muted',
          )}
        />
      </button>
    </label>
  )
}

/* ---------------------------------------------------------------- Section -- */

export function SectionHeading({
  index,
  title,
  description,
  actions,
}: {
  index?: string
  title: string
  description?: string
  actions?: ReactNode
}) {
  return (
    <div className="mb-4 flex flex-wrap items-start justify-between gap-3">
      <div className="min-w-0">
        <div className="flex items-center gap-2.5">
          {index && (
            <span className="font-mono text-2xs font-medium tracking-widest text-cyan/70">{index}</span>
          )}
          <h2 className="text-[0.9375rem] font-semibold tracking-tight text-ink-primary">{title}</h2>
        </div>
        {description && <p className="mt-1 max-w-3xl text-xs leading-relaxed text-ink-secondary">{description}</p>}
      </div>
      {actions && <div className="flex shrink-0 items-center gap-2">{actions}</div>}
    </div>
  )
}

/* --------------------------------------------------------------- Accordion -- */

export function Accordion({
  title,
  subtitle,
  children,
  defaultOpen = false,
  badge,
}: {
  title: string
  subtitle?: string
  children: ReactNode
  defaultOpen?: boolean
  badge?: ReactNode
}) {
  const [open, setOpen] = useState(defaultOpen)
  return (
    <div className="overflow-hidden rounded-lg border border-line bg-[#0A1524]/50">
      <button
        type="button"
        onClick={() => setOpen(!open)}
        className="flex w-full items-center justify-between gap-3 px-4 py-3 text-left transition-colors hover:bg-white/[0.025]"
      >
        <div className="min-w-0">
          <div className="flex items-center gap-2">
            <span className="text-xs font-semibold text-ink-primary">{title}</span>
            {badge}
          </div>
          {subtitle && <div className="mt-0.5 text-2xs text-ink-muted">{subtitle}</div>}
        </div>
        <ChevronDown className={clsx('h-4 w-4 shrink-0 text-ink-muted transition-transform', open && 'rotate-180')} />
      </button>
      {open && <div className="border-t border-line px-4 py-3.5 text-xs leading-relaxed text-ink-secondary">{children}</div>}
    </div>
  )
}

/* ------------------------------------------------------------------- Code -- */

export function SequenceBlock({
  sequence,
  width = 60,
  colorized = true,
  highlight,
  maxLines,
  className,
  baseColor,
}: {
  sequence: string
  width?: number
  colorized?: boolean
  highlight?: { start: number; end: number; tone?: string }
  maxLines?: number
  className?: string
  baseColor: (base: string) => string
}) {
  const lines: string[] = []
  for (let i = 0; i < sequence.length; i += width) lines.push(sequence.slice(i, i + width))
  const visible = maxLines ? lines.slice(0, maxLines) : lines
  return (
    <div className={clsx('overflow-x-auto rounded-lg border border-line bg-[#081220] p-3', className)}>
      <div className="min-w-max space-y-1 font-mono text-[0.75rem] leading-[1.65]">
        {visible.map((line, lineIndex) => {
          const lineStart = lineIndex * width
          return (
            <div key={lineIndex} className="flex gap-3">
              <span className="w-12 shrink-0 select-none text-right text-ink-muted/60">
                {lineStart + 1}
              </span>
              <span className="whitespace-pre">
                {line.split('').map((base, baseIndex) => {
                  const absolute = lineStart + baseIndex
                  const inHighlight =
                    highlight && absolute >= highlight.start && absolute < highlight.end
                  return (
                    <span
                      key={baseIndex}
                      style={{
                        color: colorized ? baseColor(base) : inHighlight ? '#F1F5F9' : '#94A3B8',
                        background: inHighlight ? 'rgba(56,189,248,0.16)' : undefined,
                        borderRadius: inHighlight ? 2 : undefined,
                      }}
                    >
                      {base}
                    </span>
                  )
                })}
              </span>
            </div>
          )
        })}
        {maxLines && lines.length > maxLines && (
          <div className="pl-[3.75rem] text-2xs text-ink-muted">
            … {lines.length - maxLines} more lines ({sequence.length.toLocaleString()} nt total)
          </div>
        )}
      </div>
    </div>
  )
}

/* ------------------------------------------------------------------ Modal -- */

export function Modal({
  open,
  onClose,
  title,
  children,
  wide,
}: {
  open: boolean
  onClose: () => void
  title: string
  children: ReactNode
  wide?: boolean
}) {
  if (!open) return null
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
      <div className="absolute inset-0 bg-[#03080F]/80 backdrop-blur-sm" onClick={onClose} />
      <div
        className={clsx(
          'relative w-full overflow-hidden rounded-xl border border-line-strong bg-surface shadow-2xl',
          wide ? 'max-w-3xl' : 'max-w-lg',
        )}
      >
        <header className="flex items-center justify-between border-b border-line px-5 py-3.5">
          <h3 className="text-sm font-semibold">{title}</h3>
          <button type="button" onClick={onClose} className="qorvex-btn-ghost !p-1.5" aria-label="Close">
            <X className="h-4 w-4" />
          </button>
        </header>
        <div className="max-h-[75vh] overflow-y-auto p-5">{children}</div>
      </div>
    </div>
  )
}

/* --------------------------------------------------------------- LinkBtn -- */

export function ArrowLink({ children, onClick }: { children: ReactNode; onClick: () => void }) {
  return (
    <button
      type="button"
      onClick={onClick}
      className="group inline-flex items-center gap-1.5 text-xs font-medium text-cyan transition-colors hover:text-white"
    >
      {children}
      <ArrowRight className="h-3.5 w-3.5 transition-transform group-hover:translate-x-0.5" />
    </button>
  )
}

/* ------------------------------------------------------------------ Chart -- */

export function ChartSkeleton() {
  return <div className="qorvex-skeleton h-64 w-full" />
}
