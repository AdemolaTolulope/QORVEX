/** Sequence Intelligence: composition, skew, GC windows, complexity, k-mers. */
import { useMutation } from '@tanstack/react-query'
import { BarChart3, Dna, GitBranch, Grid2x2, Layers, Ruler, Waves } from 'lucide-react'
import { type ReactNode, useMemo, useState } from 'react'
import { api, type SequenceAnalysis } from '../lib/api'
import { useWorkspace } from '../store/workspace'
import { SequenceInput } from '../components/SequenceInput'
import { COLORS, Plot } from '../components/Plot'
import {
  Alert,
  Badge,
  Disclaimer,
  EmptyState,
  LoadingBlock,
  Panel,
  SectionHeading,
  SequenceBlock,
  Stat,
  StatGrid,
} from '../components/ui'

export const BASE_COLORS: Record<string, string> = {
  A: '#2DD4BF',
  T: '#F472B6',
  U: '#F472B6',
  G: '#FBBF24',
  C: '#38BDF8',
  N: '#64748B',
}
export const baseColor = (base: string) => BASE_COLORS[base.toUpperCase()] ?? '#94A3B8'

function AccordionChart({ title, subtitle, children }: { title: string; subtitle?: string; children: ReactNode }) {
  const [open, setOpen] = useState(false)
  return (
    <div className="rounded-lg border border-line bg-[#0A1524]/40">
      <button
        type="button"
        onClick={() => setOpen(!open)}
        className="flex w-full items-center justify-between px-3.5 py-2.5 text-left"
      >
        <div>
          <span className="text-xs font-semibold text-ink-primary">{title}</span>
          {subtitle && <span className="ml-2 text-2xs text-ink-muted">{subtitle}</span>}
        </div>
        <span className="text-2xs text-cyan">{open ? 'Hide' : 'Show'}</span>
      </button>
      {open && <div className="border-t border-line px-2 pb-2">{children}</div>}
    </div>
  )
}

export default function SequencePage() {
  const { sequence, sequenceName, molecule, validation } = useWorkspace()
  const hasSequence = sequence.replace(/[^A-Za-z]/g, '').length > 0
  const [window, setWindow] = useState(100)

  const run = useMutation({
    mutationFn: () => api.analysis.sequence(sequence, window, undefined, molecule),
  })

  const analysis: SequenceAnalysis | undefined = run.data?.analysis

  const compositionPlot = useMemo(() => {
    if (!analysis?.composition) return null
    const entries = Object.entries(analysis.composition).sort((a, b) => a[0].localeCompare(b[0]))
    return {
      data: [
        {
          type: 'bar' as const,
          x: entries.map(([base]) => base),
          y: entries.map(([, value]) => value * 100),
          marker: { color: entries.map(([base]) => baseColor(base)), line: { width: 0 } },
          text: entries.map(([, value]) => `${(value * 100).toFixed(1)}%`),
          textposition: 'outside' as const,
          textfont: { size: 9, color: COLORS.secondary },
          hovertemplate: '%{x}: %{y:.2f}%<extra></extra>',
        },
      ],
    }
  }, [analysis])

  const dinucleotidePlot = useMemo(() => {
    if (!analysis?.dinucleotide_counts) return null
    const entries = Object.entries(analysis.dinucleotide_counts).sort((a, b) => b[1] - a[1]).slice(0, 16)
    return {
      data: [
        {
          type: 'bar' as const,
          x: entries.map(([kmer]) => kmer),
          y: entries.map(([, count]) => count),
          marker: { color: COLORS.cyan, opacity: 0.8 },
          hovertemplate: '%{x}: %{y} occurrences<extra></extra>',
        },
      ],
    }
  }, [analysis])

  return (
    <div className="space-y-4">
      <SectionHeading
        index="MODULE 01"
        title="Sequence Intelligence"
        description="Composition statistics, GC skew, sliding-window GC, k-mer entropy and low-complexity detection computed by the QORVEX engine. Ambiguity codes are counted separately and excluded from composition denominators."
      />

      <div className="grid gap-4 xl:grid-cols-[360px_minmax(0,1fr)]">
        <div className="space-y-4">
          <Panel title="Input" icon={<Dna className="h-3.5 w-3.5" />}>
            <SequenceInput />
          </Panel>

          <Panel title="Parameters" icon={<Layers className="h-3.5 w-3.5" />}>
            <div className="space-y-3">
              <div>
                <div className="mb-1.5 flex items-center justify-between">
                  <label htmlFor="window" className="qorvex-label">GC window (nt)</label>
                  <span className="font-mono text-2xs text-cyan">{window}</span>
                </div>
                <input
                  id="window"
                  type="range"
                  min={20}
                  max={500}
                  step={10}
                  value={window}
                  onChange={(event) => setWindow(Number(event.target.value))}
                  className="w-full accent-cyan"
                />
                <div className="mt-1 flex justify-between text-2xs text-ink-muted">
                  <span>20</span>
                  <span>500</span>
                </div>
              </div>
              <button
                type="button"
                disabled={!hasSequence || run.isPending}
                onClick={() => run.mutate()}
                className="qorvex-btn-primary w-full"
              >
                {run.isPending ? 'Analysing…' : 'Run sequence analysis'}
              </button>
              {validation && (
                <div className="flex items-center justify-between rounded-md border border-line bg-surface/40 px-2.5 py-1.5 text-2xs">
                  <span className="text-ink-muted">Validation</span>
                  <Badge tone={validation.is_valid ? 'teal' : 'amber'}>
                    {validation.is_valid ? 'valid' : 'warnings'}
                  </Badge>
                </div>
              )}
            </div>
          </Panel>

          <Panel title="Legend" icon={<Grid2x2 className="h-3.5 w-3.5" />}>
            <div className="space-y-1.5">
              {[
                ['A', 'Adenine'],
                ['T', 'Thymine (DNA)'],
                ['U', 'Uracil (RNA)'],
                ['G', 'Guanine'],
                ['C', 'Cytosine'],
                ['N', 'Any base'],
              ].map(([base, label]) => (
                <div key={base} className="flex items-center gap-2 text-2xs">
                  <span
                    className="flex h-4 w-4 items-center justify-center rounded font-mono text-[0.625rem] font-bold"
                    style={{ background: `${baseColor(base)}22`, color: baseColor(base), border: `1px solid ${baseColor(base)}55` }}
                  >
                    {base}
                  </span>
                  <span className="text-ink-secondary">{label}</span>
                </div>
              ))}
            </div>
          </Panel>
        </div>

        <div className="space-y-4">
          {!hasSequence ? (
            <Panel>
              <EmptyState
                icon={<Dna className="h-5 w-5" />}
                title="No sequence loaded"
                description="Load a nucleotide sequence to enable composition and complexity analysis."
              />
            </Panel>
          ) : run.isPending ? (
            <Panel title="Analysing sequence">
              <LoadingBlock label="Computing composition, skew, GC windows and complexity…" />
            </Panel>
          ) : run.isError ? (
            <Alert tone="error" title="Analysis failed">
              {(run.error as Error).message}
            </Alert>
          ) : analysis ? (
            <>
              <Panel
                title={sequenceName}
                subtitle={`${analysis.length.toLocaleString()} positions · ${analysis.molecule_type}`}
                icon={<Ruler className="h-3.5 w-3.5" />}
                actions={<Badge tone="cyan">{analysis.molecule_type}</Badge>}
              >
                <StatGrid cols={4}>
                  <Stat label="Length" value={analysis.length.toLocaleString()} tone="cyan" />
                  <Stat label="GC content" value={`${analysis.gc_content.toFixed(2)}%`} tone="teal" />
                  <Stat label="GC skew" value={analysis.gc_skew.toFixed(4)} tone="violet" hint="(G−C)/(G+C)" />
                  <Stat label="AT skew" value={analysis.at_skew.toFixed(4)} tone="amber" hint="(A−T)/(A+T)" />
                </StatGrid>
                <div className="mt-2.5">
                  <StatGrid cols={4}>
                    <Stat label="Mono entropy" value={`${analysis.entropy.mononucleotide_bits.toFixed(2)} bits`} hint={`max ${analysis.entropy.mononucleotide_max_bits}`} />
                    <Stat label="Di entropy" value={`${analysis.entropy.dinucleotide_bits.toFixed(2)} bits`} hint={`max ${analysis.entropy.dinucleotide_max_bits}`} />
                    <Stat label="Linguistic complexity" value={analysis.complexity.linguistic_complexity.toFixed(4)} tone="teal" />
                    <Stat label="Low-complexity frac." value={`${(analysis.complexity.low_complexity_fraction * 100).toFixed(2)}%`} tone="amber" />
                  </StatGrid>
                </div>
              </Panel>

              <div className="grid gap-4 md:grid-cols-2">
                <Panel title="Base composition" icon={<BarChart3 className="h-3.5 w-3.5" />}>
                  {compositionPlot && (
                    <Plot
                      height={220}
                      data={compositionPlot.data}
                      layout={{ yaxis: { title: { text: 'frequency (%)', font: { size: 10 } }, range: [0, 100] }, margin: { l: 46, r: 12, t: 22, b: 34 } }}
                    />
                  )}
                </Panel>

                <Panel title="GC content window" icon={<Waves className="h-3.5 w-3.5" />}>
                  {analysis.gc_window.length > 0 ? (
                    <Plot
                      height={220}
                      data={[
                        {
                          type: 'scatter',
                          mode: 'lines',
                          x: analysis.gc_window.map((w) => w.center),
                          y: analysis.gc_window.map((w) => (w.gc != null ? w.gc * 100 : null)),
                          line: { color: COLORS.teal, width: 1.7 },
                          fill: 'tozeroy',
                          fillcolor: 'rgba(45,212,191,0.08)',
                          hovertemplate: 'centre %{x}<br>GC %{y:.1f}%<extra></extra>',
                          connectgaps: false,
                        },
                        {
                          type: 'scatter',
                          mode: 'lines',
                          x: [0, analysis.length],
                          y: [analysis.gc_content, analysis.gc_content],
                          line: { color: COLORS.amber, width: 1, dash: 'dot' },
                          name: 'global mean',
                          hoverinfo: 'skip',
                        },
                      ]}
                      layout={{ margin: { l: 46, r: 12, t: 14, b: 34 }, yaxis: { title: { text: 'GC (%)', font: { size: 10 } }, range: [0, 100] }, xaxis: { title: { text: 'position (nt)', font: { size: 10 } } }, showlegend: false }}
                    />
                  ) : (
                    <p className="py-10 text-center text-2xs text-ink-muted">
                      Sequence is shorter than the selected window.
                    </p>
                  )}
                </Panel>
              </div>

              <Panel title="Sequence representations" icon={<GitBranch className="h-3.5 w-3.5" />}>
                <div className="space-y-3">
                  <div>
                    <div className="mb-1.5 flex items-center gap-2">
                      <span className="text-2xs font-semibold uppercase tracking-wider text-ink-muted">Forward ({molecule})</span>
                      <Badge tone="slate">{analysis.length} nt</Badge>
                    </div>
                    <SequenceBlock sequence={sequence} width={72} maxLines={6} baseColor={baseColor} />
                  </div>
                  <div>
                    <div className="mb-1.5 flex items-center gap-2">
                      <span className="text-2xs font-semibold uppercase tracking-wider text-ink-muted">Reverse complement</span>
                      <Badge tone="violet">Watson–Crick</Badge>
                    </div>
                    <SequenceBlock sequence={analysis.reverse_complement} width={72} maxLines={4} baseColor={baseColor} />
                  </div>
                  <div>
                    <div className="mb-1.5 flex items-center gap-2">
                      <span className="text-2xs font-semibold uppercase tracking-wider text-ink-muted">Transcript (RNA)</span>
                      <Badge tone="teal">T → U</Badge>
                    </div>
                    <SequenceBlock sequence={analysis.transcript} width={72} maxLines={4} baseColor={baseColor} />
                  </div>
                </div>
              </Panel>

              <div className="grid gap-4 md:grid-cols-2">
                <AccordionChart title="Dinucleotide frequencies" subtitle="16 possible pairs">
                  {dinucleotidePlot && (
                    <Plot
                      height={230}
                      data={dinucleotidePlot.data}
                      layout={{ margin: { l: 42, r: 12, t: 14, b: 36 }, yaxis: { title: { text: 'count', font: { size: 10 } } } }}
                    />
                  )}
                </AccordionChart>

                <AccordionChart title="Low-complexity profile" subtitle="DUST scores">
                  <div className="space-y-2 py-2">
                    <div className="flex justify-between text-2xs">
                      <span className="text-ink-secondary">DUST mean</span>
                      <span className="font-mono text-ink-primary">{analysis.complexity.dust_mean.toFixed(4)}</span>
                    </div>
                    <div className="flex justify-between text-2xs">
                      <span className="text-ink-secondary">DUST max</span>
                      <span className="font-mono text-ink-primary">{analysis.complexity.dust_max.toFixed(4)}</span>
                    </div>
                    <div className="flex justify-between text-2xs">
                      <span className="text-ink-secondary">Low-complexity fraction</span>
                      <span className="font-mono text-ink-primary">{(analysis.complexity.low_complexity_fraction * 100).toFixed(2)}%</span>
                    </div>
                    <div className="flex justify-between text-2xs">
                      <span className="text-ink-secondary">Linguistic complexity</span>
                      <span className="font-mono text-ink-primary">{analysis.complexity.linguistic_complexity.toFixed(4)}</span>
                    </div>
                    <Disclaimer>
                      Low-complexity regions are reported for interpretation only. They are a common
                      source of spurious BLAST-style hits and do not by themselves imply non-coding
                      status.
                    </Disclaimer>
                  </div>
                </AccordionChart>
              </div>

              {run.data && (
                <Panel title="Methodology notes">
                  <div className="space-y-2 text-2xs leading-relaxed text-ink-secondary">
                    <p>{run.data.disclaimer}</p>
                    <div className="flex flex-wrap gap-x-4 gap-y-1 font-mono text-ink-muted">
                      <span>window: {run.data.parameters.window}</span>
                      <span>step: {run.data.parameters.step ?? 'window/2'}</span>
                      <span>compute: {run.data.duration_ms} ms</span>
                      <span>sequence_id: {run.data.sequence_id}</span>
                    </div>
                  </div>
                </Panel>
              )}
            </>
          ) : (
            <Panel>
              <EmptyState
                icon={<BarChart3 className="h-5 w-5" />}
                title="Ready to analyse"
                description={`${sequenceName} is loaded (${sequence.length.toLocaleString()} positions). Run the analysis to compute composition statistics.`}
                action={
                  <button type="button" onClick={() => run.mutate()} className="qorvex-btn-primary">
                    Run sequence analysis
                  </button>
                }
              />
            </Panel>
          )}
        </div>
      </div>
    </div>
  )
}
