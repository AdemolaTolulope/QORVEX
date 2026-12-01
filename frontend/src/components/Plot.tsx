/**
 * Plotly wrapper with the QORVEX scientific theme applied consistently.
 * Plotly is imported once here and reused; data always comes from the API.
 */
import Plotly from 'plotly.js-basic-dist-min'
import { useEffect, useRef } from 'react'

export const COLORS = {
  cyan: '#38BDF8',
  teal: '#2DD4BF',
  violet: '#A78BFA',
  amber: '#FBBF24',
  ink: '#F1F5F9',
  secondary: '#94A3B8',
  muted: '#64748B',
  grid: 'rgba(148,163,184,0.12)',
  bg: 'rgba(0,0,0,0)',
}

const PALETTE = [COLORS.cyan, COLORS.teal, COLORS.violet, COLORS.amber, '#F472B6', '#60A5FA']

export const baseLayout: Partial<Plotly.Layout> = {
  paper_bgcolor: COLORS.bg,
  plot_bgcolor: COLORS.bg,
  font: { family: 'Inter, system-ui, sans-serif', size: 11, color: COLORS.secondary },
  margin: { l: 52, r: 18, t: 28, b: 42 },
  hoverlabel: {
    bgcolor: '#0B1728',
    bordercolor: 'rgba(56,189,248,0.4)',
    font: { family: 'Inter, sans-serif', size: 11, color: COLORS.ink },
  },
  xaxis: {
    gridcolor: COLORS.grid,
    zerolinecolor: COLORS.grid,
    linecolor: 'rgba(148,163,184,0.2)',
    tickfont: { color: COLORS.muted, size: 10 },
    title: { font: { color: COLORS.secondary, size: 11 } },
  },
  yaxis: {
    gridcolor: COLORS.grid,
    zerolinecolor: COLORS.grid,
    linecolor: 'rgba(148,163,184,0.2)',
    tickfont: { color: COLORS.muted, size: 10 },
    title: { font: { color: COLORS.secondary, size: 11 } },
  },
  legend: {
    font: { color: COLORS.secondary, size: 10 },
    bgcolor: 'rgba(0,0,0,0)',
    orientation: 'h',
    y: -0.22,
  },
  colorway: PALETTE,
}

export const plotConfig: Partial<Plotly.Config> = {
  displayModeBar: 'hover',
  displaylogo: false,
  responsive: true,
  modeBarButtonsToRemove: ['lasso2d', 'select2d', 'autoScale2d'],
}

export function Plot({
  data,
  layout,
  height = 280,
  className,
  config,
}: {
  data: Plotly.Data[]
  layout?: Partial<Plotly.Layout>
  height?: number
  className?: string
  config?: Partial<Plotly.Config>
}) {
  const ref = useRef<HTMLDivElement>(null)

  useEffect(() => {
    if (!ref.current) return
    const element = ref.current
    Plotly.react(element, data, { ...baseLayout, ...layout, height }, { ...plotConfig, ...config })
    return () => {
      Plotly.purge(element)
    }
  }, [data, layout, height, config])

  return <div ref={ref} className={className} style={{ width: '100%', height }} />
}

export { Plotly, PALETTE }
