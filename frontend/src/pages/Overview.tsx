/** Workspace overview: sequence context, live system telemetry, module launchpad. */
import { useQuery } from '@tanstack/react-query'
import {
  ArrowRight,
  Atom,
  BrainCircuit,
  CircleDot,
  Dna,
  FileText,
  GitCompareArrows,
  Grid3x3,
  Server,
  TestTubeDiagonal,
  TriangleAlert,
  Check,
} from 'lucide-react'
import { useNavigate } from 'react-router-dom'
import { api } from '../lib/api'
import { useWorkspace } from '../store/workspace'
import { Alert, Badge, Disclaimer, EmptyState, LoadingBlock, Panel, Stat, StatGrid } from '../components/ui'
import { SequenceInput } from '../components/SequenceInput'
import { COLORS, Plot } from '../components/Plot'
import { baseColor } from './SequencePage'

const MODULE_CARDS = [
  { to: '/workspace/sequence', icon: Dna, title: 'Sequence Intelligence', description: 'Composition, GC windows, skew, entropy, k-mer spectra.' },
  { to: '/workspace/transcription', icon: GitCompareArrows, title: 'Transcription & Translation', description: 'DNA↔mRNA conversion and six-frame translation, 27 codes.' },
  { to: '/workspace/orf', icon: CircleDot, title: 'ORF Explorer', description: 'Six-frame discovery, completeness, nesting, transparent scoring.' },
  { to: '/workspace/protein', icon: Atom, title: 'Protein Intelligence', description: 'Physicochemical properties and provenance-labelled 3D structures.' },
  { to: '/workspace/variants', icon: TestTubeDiagonal, title: 'Variant Analysis', description: 'Alignment-based calling with HGVS notation and consequences.' },
  { to: '/workspace/ml', icon: BrainCircuit, title: 'Machine Learning', description: 'Coding-potential prediction with SHAP attribution.' },
]

export default function Overview() {
  const navigate = useNavigate()
  const { sequence, sequenceName, molecule, validation } = useWorkspace()
  const length = sequence.replace(/[^A-Za-z]/g, '').length
  const hasSequence = length > 0

  const health = useQuery({ queryKey: ['health'], queryFn: api.system.health, refetchInterval: 30_000 })
  const mlStatus = useQuery({ queryKey: ['ml-status'], queryFn: api.ml.status })

  const composition = useQuery({
    queryKey: ['overview-composition', sequence, molecule],
    // Guard inside the fetcher as well as via `enabled`: React Query can observe
    // this query during the transition between clearing and setting the shared
    // sequence, which would otherwise fire a request with an empty payload and
    // surface a 422 in the console.
    queryFn: () => {
      if (!hasSequence) throw new Error('no sequence loaded')
      return api.analysis.sequence(sequence, 100, undefined, molecule)
    },
    enabled: hasSequence && molecule !== 'protein',
    retry: false,
  })

  const analysis = composition.data?.analysis
  const gcWindows = analysis?.gc_window ?? []

  return (
    <div className="space-y-4">
      <div className="qorvex-panel overflow-hidden">
        <div className="relative bg-hero-gradient px-5 py-5">
          <div className="pointer-events-none absolute inset-0 bg-grid-scientific [background-size:44px_44px] opacity-40" />
          <div className="relative flex flex-wrap items-start justify-between gap-4">
            <div>
              <div className="mb-1.5 flex flex-wrap items-center gap-1.5">
                <Badge tone="cyan">Workspace</Badge>
                <Badge tone="slate">v{health.data?.version ?? '1.0.0'}</Badge>
                {health.data && (
                  <Badge tone={health.data.status === 'ok' ? 'teal' : 'amber'}>
                    {health.data.status === 'ok' ? 'All systems nominal' : 'Degraded — no model'}
                  </Badge>
                )}
              </div>
              <h2 className="text-lg font-semibold tracking-tight text-ink-primary">Molecular analysis command centre</h2>
              <p className="mt-1 max-w-xl text-xs leading-relaxed text-ink-secondary">
                Load a nucleotide sequence to activate the full pipeline. Every module below is a
                working analysis instrument backed by the QORVEX computational engine.
              </p>
            </div>
            <div className="flex items-center gap-2">
              <button type="button" onClick={() => navigate('/workspace/reports')} className="qorvex-btn-secondary !py-2 text-2xs">
                <FileText className="h-3.5 w-3.5" />
                Reports
              </button>
              <button type="button" onClick={() => navigate('/workspace/ml')} className="qorvex-btn-primary !py-2 text-2xs">
                <BrainCircuit className="h-3.5 w-3.5" />
                Predict
              </button>
            </div>
          </div>
        </div>
      </div>

      <div className="grid gap-4 xl:grid-cols-[380px_minmax(0,1fr)]">
        <div className="space-y-4">
          <Panel title="Sequence context" subtitle="Shared input for every module" icon={<Dna className="h-3.5 w-3.5" />}>
            <SequenceInput onLoaded={() => composition.refetch()} />
            {validation && (
              <div className="mt-3">
                <Alert tone={validation.is_valid ? 'success' : 'warning'} title={validation.is_valid ? 'Validation passed' : 'Validation issues'}>
                  <p>
                    {validation.molecule_type} · {validation.length.toLocaleString()} positions · GC{' '}
                    {validation.gc_content.toFixed(2)}%
                    {validation.errors.length > 0 && ` · ${validation.errors.length} error(s)`}
                    {validation.warnings.length > 0 && ` · ${validation.warnings.length} warning(s)`}
                  </p>
                  {Object.keys(validation.ambiguous_counts).length > 0 && (
                    <p className="mt-1 font-mono text-2xs text-amber">
                      ambiguous: {Object.entries(validation.ambiguous_counts).map(([code, count]) => `${code}×${count}`).join(' ')}
                    </p>
                  )}
                </Alert>
              </div>
            )}
          </Panel>

          <Panel title="System status" subtitle="Live backend telemetry" icon={<Server className="h-3.5 w-3.5" />}>
            {health.isLoading ? (
              <div className="space-y-2">
                <div className="qorvex-skeleton h-3 w-full" />
                <div className="qorvex-skeleton h-3 w-2/3" />
              </div>
            ) : health.data ? (
              <div className="space-y-2.5">
                <StatGrid cols={2}>
                  <Stat label="API" value={health.data.status.toUpperCase()} tone={health.data.status === 'ok' ? 'teal' : 'amber'} mono={false} />
                  <Stat label="Uptime" value={`${Math.floor(health.data.uptime_seconds / 60)} min`} tone="cyan" />
                </StatGrid>
                <div className="space-y-1.5 border-t border-line pt-2.5">
                  {Object.entries(health.data.checks).map(([name, check]) => (
                    <div key={name} className="flex items-center justify-between gap-2 text-2xs">
                      <span className="capitalize text-ink-secondary">{name.replace(/_/g, ' ')}</span>
                      <div className="flex items-center gap-1.5">
                        <span className="text-ink-muted">{check.ok ? 'ok' : 'unavailable'}</span>
                        <span className={`h-1.5 w-1.5 rounded-full ${check.ok ? 'bg-teal' : 'bg-amber'}`} />
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            ) : (
              <Alert tone="error" title="Backend unreachable">
                {health.error instanceof Error ? health.error.message : 'The API did not respond.'}
              </Alert>
            )}
          </Panel>

          <Panel title="Model state" subtitle="Coding-potential classifier" icon={<BrainCircuit className="h-3.5 w-3.5" />}>
            {mlStatus.isLoading ? (
              <div className="qorvex-skeleton h-16 w-full" />
            ) : mlStatus.data?.available ? (
              <div className="space-y-2.5">
                <div className="flex items-center gap-2">
                  <Check className="h-3.5 w-3.5 text-teal" />
                  <span className="text-xs text-ink-primary">{mlStatus.data.selected_model}</span>
                </div>
                <StatGrid cols={2}>
                  <Stat label="Test PR-AUC" value={mlStatus.data.selected_model_metrics?.test?.pr_auc?.toFixed(4) ?? '—'} tone="violet" />
                  <Stat label="Features" value={mlStatus.data.n_features ?? '—'} tone="cyan" />
                </StatGrid>
                <button type="button" onClick={() => navigate('/workspace/ml')} className="qorvex-btn-secondary w-full !py-1.5 text-2xs">
                  Open prediction workspace
                </button>
              </div>
            ) : (
              <div className="space-y-2">
                <div className="flex items-center gap-2">
                  <TriangleAlert className="h-3.5 w-3.5 text-amber" />
                  <span className="text-xs text-ink-primary">No trained model loaded</span>
                </div>
                <p className="text-2xs leading-relaxed text-ink-muted">
                  {mlStatus.data?.message ?? 'Train the classifier to enable prediction endpoints. No unvalidated score is ever displayed.'}
                </p>
                <button type="button" onClick={() => navigate('/workspace/ml')} className="qorvex-btn-secondary w-full !py-1.5 text-2xs">
                  Training instructions
                </button>
              </div>
            )}
          </Panel>
        </div>

        <div className="space-y-4">
          {!hasSequence ? (
            <Panel title="Quick start">
              <EmptyState
                icon={<Dna className="h-5 w-5" />}
                title="No sequence loaded"
                description="Paste a nucleotide sequence, drop a FASTA file, or load the example construct from the panel on the left to activate the analysis modules."
              />
            </Panel>
          ) : composition.isLoading ? (
            <Panel title="Sequence characterisation"><LoadingBlock label="Computing composition…" /></Panel>
          ) : composition.isError ? (
            <Alert tone="error" title="Analysis failed">{(composition.error as Error).message}</Alert>
          ) : analysis ? (
            <>
              <Panel
                title={sequenceName}
                subtitle={`${analysis.length.toLocaleString()} positions · ${analysis.molecule_type}`}
                icon={<Grid3x3 className="h-3.5 w-3.5" />}
                actions={<Badge tone="cyan">{analysis.molecule_type}</Badge>}
              >
                <div className="space-y-3">
                  <StatGrid cols={4}>
                    <Stat label="Length" value={analysis.length.toLocaleString()} tone="cyan" hint="nucleotides" />
                    <Stat label="GC content" value={`${analysis.gc_content.toFixed(2)}%`} tone="teal" hint="canonical bases" />
                    <Stat label="Mono entropy" value={`${analysis.entropy.mononucleotide_bits.toFixed(3)}`} tone="violet" hint={`of ${analysis.entropy.mononucleotide_max_bits} bits`} />
                    <Stat label="Complexity" value={analysis.complexity.linguistic_complexity.toFixed(3)} tone="amber" hint="linguistic" />
                  </StatGrid>

                  <div className="rounded-lg border border-line bg-[#081220] p-3">
                    <div className="mb-2 flex items-center justify-between">
                      <span className="text-2xs font-semibold uppercase tracking-wider text-ink-muted">Sequence preview</span>
                      <span className="font-mono text-2xs text-ink-muted">first 300 positions</span>
                    </div>
                    <div className="max-h-32 overflow-y-auto break-all font-mono text-[0.7rem] leading-relaxed">
                      {sequence.slice(0, 300).split('').map((base, index) => (
                        <span key={index} style={{ color: baseColor(base) }}>{base}</span>
                      ))}
                      {sequence.length > 300 && <span className="text-ink-muted">…</span>}
                    </div>
                  </div>

                  {gcWindows.length > 0 && (
                    <div className="rounded-lg border border-line p-2">
                      <div className="mb-1 px-1 text-2xs font-semibold uppercase tracking-wider text-ink-muted">GC content across the sequence</div>
                      <Plot
                        height={168}
                        data={[
                          {
                            type: 'scatter',
                            mode: 'lines',
                            x: gcWindows.map((window) => window.center),
                            y: gcWindows.map((window) => (window.gc != null ? window.gc * 100 : null)),
                            line: { color: COLORS.teal, width: 1.6 },
                            fill: 'tozeroy',
                            fillcolor: 'rgba(45,212,191,0.1)',
                            hovertemplate: 'position %{x}<br>GC %{y:.1f}%<extra></extra>',
                          },
                        ]}
                        layout={{
                          margin: { l: 42, r: 12, t: 8, b: 30 },
                          xaxis: { title: { text: 'position (nt)', font: { size: 9 } }, tickfont: { size: 9 } },
                          yaxis: { title: { text: 'GC %', font: { size: 9 } }, tickfont: { size: 9 }, range: [0, 100] },
                          shapes: [
                            { type: 'line', x0: 0, x1: 1, xref: 'paper', y0: analysis.gc_content, y1: analysis.gc_content, line: { color: COLORS.amber, width: 1, dash: 'dot' } },
                          ],
                        }}
                      />
                    </div>
                  )}

                  <Disclaimer>{composition.data?.disclaimer}</Disclaimer>
                </div>
              </Panel>

              <Panel title="Analysis modules" subtitle="Launch an instrument">
                <div className="grid gap-2.5 sm:grid-cols-2 lg:grid-cols-3">
                  {MODULE_CARDS.map((card) => (
                    <button
                      key={card.to}
                      type="button"
                      onClick={() => navigate(card.to)}
                      className="group rounded-lg border border-line bg-surface/40 p-3.5 text-left transition-all hover:border-line-strong hover:bg-surface/70"
                    >
                      <div className="mb-2 flex items-center justify-between">
                        <card.icon className="h-4 w-4 text-cyan" />
                        <ArrowRight className="h-3.5 w-3.5 text-ink-muted transition-transform group-hover:translate-x-0.5 group-hover:text-cyan" />
                      </div>
                      <div className="text-xs font-semibold text-ink-primary">{card.title}</div>
                      <div className="mt-1 text-2xs leading-relaxed text-ink-muted">{card.description}</div>
                    </button>
                  ))}
                </div>
              </Panel>
            </>
          ) : null}
        </div>
      </div>
    </div>
  )
}
