/** ORF Explorer: six-frame ORF discovery, classification, ranking, nesting. */
import { useMutation } from '@tanstack/react-query'
import { ChevronDown, CircleDot, Copy, Layers3, Radar, Sliders, Sparkles } from 'lucide-react'
import { useMemo, useState } from 'react'
import { clsx } from 'clsx'
import { api, type ORF } from '../lib/api'
import { useWorkspace } from '../store/workspace'
import { SequenceInput } from '../components/SequenceInput'
import {
  Alert,
  Badge,
  Disclaimer,
  EmptyState,
  LoadingBlock,
  Modal,
  Panel,
  SectionHeading,
  SequenceBlock,
  Stat,
  StatGrid,
  Toggle,
} from '../components/ui'
import { COLORS, Plot } from '../components/Plot'
import { baseColor } from './SequencePage'

const TYPE_TONE: Record<string, 'teal' | 'cyan' | 'violet' | 'amber' | 'slate'> = {
  complete: 'teal',
  partial_5prime: 'cyan',
  partial_3prime: 'violet',
  internal_no_start: 'amber',
}

const TYPE_COLOR: Record<string, string> = {
  complete: COLORS.teal,
  partial_5prime: COLORS.cyan,
  partial_3prime: COLORS.violet,
  internal_no_start: COLORS.amber,
}

const LABELS = {
  complete: 'Complete',
  partial_5prime: 'Partial (5′)',
  partial_3prime: 'Partial (3′)',
  internal_no_start: 'Internal, no start',
}

export default function ORFPage() {
  const { sequence, sequenceName } = useWorkspace()
  const hasSequence = sequence.replace(/[^A-Za-z]/g, '').length > 0

  const [minLength, setMinLength] = useState(60)
  const [startMode, setStartMode] = useState<'atg' | 'table'>('atg')
  const [includePartial, setIncludePartial] = useState(true)
  const [includeNested, setIncludeNested] = useState(true)
  const [strands, setStrands] = useState<('+' | '-')[]>(['+', '-'])
  const [selected, setSelected] = useState<ORF | null>(null)
  const [sortBy, setSortBy] = useState<'score' | 'length' | 'position'>('score')

  const run = useMutation({
    mutationFn: () =>
      api.analysis.orfs({
        sequence,
        min_length_nt: minLength,
        start_codons: startMode,
        include_partial: includePartial,
        include_nested: includeNested,
        strands,
        max_orfs: 500,
      }),
  })

  const orfs = run.data?.orfs ?? []

  const sorted = useMemo(() => {
    const list = [...orfs]
    if (sortBy === 'length') list.sort((a, b) => b.length_nt - a.length_nt)
    else if (sortBy === 'position') list.sort((a, b) => a.five_prime - b.five_prime)
    else list.sort((a, b) => b.score - a.score)
    return list
  }, [orfs, sortBy])

  const trackData = useMemo(() => {
    if (!run.data) return []
    const frames = ['+3', '+2', '+1', '-1', '-2', '-3']
    const traces: any[] = []
    for (const frameLabel of frames) {
      const inFrame = run.data.orfs.filter((orf) => `${orf.strand}${orf.frame}` === frameLabel)
      if (!inFrame.length) continue
      traces.push({
        type: 'bar',
        orientation: 'h',
        y: inFrame.map(() => frameLabel),
        x: inFrame.map((orf) => orf.length_nt),
        base: inFrame.map((orf) => orf.five_prime),
        marker: { color: inFrame.map((orf) => TYPE_COLOR[orf.orf_type] ?? COLORS.muted) },
        hovertemplate: inFrame.map(
          (orf) =>
            `<b>${orf.orf_id}</b> ${orf.orf_type}<br>${orf.five_prime + 1}–${orf.five_prime + orf.length_nt} (${orf.length_nt} nt)<br>${orf.protein_length} aa · score ${orf.score.toFixed(3)}<extra></extra>`,
        ),
        name: frameLabel,
        showlegend: false,
      })
    }
    return traces
  }, [run.data])

  const lengthHistogram = useMemo(() => {
    if (!orfs.length) return null
    return [
      {
        type: 'histogram' as const,
        x: orfs.map((orf) => orf.length_nt),
        marker: { color: COLORS.cyan, opacity: 0.75, line: { width: 0 } },
        nbinsx: 20,
        hovertemplate: '%{y} ORFs of %{x} nt<extra></extra>',
      },
    ]
  }, [orfs])

  const toggleStrand = (strand: '+' | '-') => {
    setStrands((current) => {
      const next = current.includes(strand) ? current.filter((s) => s !== strand) : [...current, strand]
      return next.length ? next : current
    })
  }

  return (
    <div className="space-y-4">
      <SectionHeading
        index="MODULE 03"
        title="ORF Explorer"
        description="Vectorised six-frame open-reading-frame discovery with completeness classification. An ORF is a candidate translational unit delimited by codons — it is not by itself evidence of a functional gene, a transcript, or expression."
      />

      <div className="grid gap-4 xl:grid-cols-[340px_minmax(0,1fr)]">
        <div className="space-y-4">
          <Panel title="Input" icon={<CircleDot className="h-3.5 w-3.5" />}>
            <SequenceInput />
          </Panel>

          <Panel title="Detection parameters" icon={<Sliders className="h-3.5 w-3.5" />}>
            <div className="space-y-3">
              <div>
                <div className="mb-1.5 flex items-center justify-between">
                  <label htmlFor="minlen" className="qorvex-label">Minimum ORF length (nt)</label>
                  <span className="font-mono text-2xs text-cyan">{minLength}</span>
                </div>
                <input
                  id="minlen"
                  type="range"
                  min={30}
                  max={450}
                  step={30}
                  value={minLength}
                  onChange={(event) => setMinLength(Number(event.target.value))}
                  className="w-full accent-cyan"
                />
                <div className="mt-1 flex justify-between text-2xs text-ink-muted"><span>30</span><span>450</span></div>
              </div>

              <div>
                <span className="qorvex-label mb-1.5 block">Start codon criterion</span>
                <div className="grid grid-cols-2 gap-1.5">
                  {[
                    { value: 'atg' as const, label: 'ATG only' },
                    { value: 'table' as const, label: 'Table starts' },
                  ].map((option) => (
                    <button
                      key={option.value}
                      type="button"
                      onClick={() => setStartMode(option.value)}
                      className={clsx(
                        'rounded-md border px-2 py-1.5 text-2xs transition-colors',
                        startMode === option.value
                          ? 'border-cyan/45 bg-cyan/10 text-cyan'
                          : 'border-line bg-surface/40 text-ink-secondary hover:border-line-strong',
                      )}
                    >
                      {option.label}
                    </button>
                  ))}
                </div>
              </div>

              <div>
                <span className="qorvex-label mb-1.5 block">Strands</span>
                <div className="grid grid-cols-2 gap-1.5">
                  {(['+' as const, '-' as const]).map((strand) => (
                    <button
                      key={strand}
                      type="button"
                      onClick={() => toggleStrand(strand)}
                      className={clsx(
                        'rounded-md border px-2 py-1.5 font-mono text-2xs transition-colors',
                        strands.includes(strand)
                          ? 'border-teal/45 bg-teal/10 text-teal'
                          : 'border-line bg-surface/40 text-ink-muted',
                      )}
                    >
                      {strand} strand
                    </button>
                  ))}
                </div>
              </div>

              <div className="space-y-1 border-t border-line pt-2">
                <Toggle checked={includePartial} onChange={setIncludePartial} label="Include partial ORFs" description="ORFs lacking a start and/or stop codon at sequence boundaries." />
                <Toggle checked={includeNested} onChange={setIncludeNested} label="Include nested ORFs" description="ORFs contained within longer ORFs in the same frame." />
              </div>

              <button
                type="button"
                disabled={!hasSequence || run.isPending}
                onClick={() => { setSelected(null); run.mutate() }}
                className="qorvex-btn-primary w-full"
              >
                <Radar className="h-4 w-4" />
                {run.isPending ? 'Scanning six frames…' : 'Detect open reading frames'}
              </button>
            </div>
          </Panel>
        </div>

        <div className="space-y-4">
          {!hasSequence ? (
            <Panel>
              <EmptyState icon={<CircleDot className="h-5 w-5" />} title="No sequence loaded" description="Load a nucleotide sequence to scan for open reading frames." />
            </Panel>
          ) : run.isPending ? (
            <Panel title="Scanning"><LoadingBlock label="Scanning all six reading frames…" /></Panel>
          ) : run.isError ? (
            <Alert tone="error" title="ORF detection failed">{(run.error as Error).message}</Alert>
          ) : run.data ? (
            <>
              <Panel
                title={`${run.data.summary.total_orfs} ORF${run.data.summary.total_orfs === 1 ? '' : 's'} detected`}
                subtitle={`${sequenceName} · ${run.data.sequence_length.toLocaleString()} nt · longest ${run.data.summary.longest_nt} nt`}
                icon={<Layers3 className="h-3.5 w-3.5" />}
                actions={run.data.summary.truncated ? <Badge tone="amber">truncated to 500</Badge> : undefined}
              >
                <StatGrid cols={5}>
                  <Stat label="Total" value={run.data.summary.total_orfs} tone="cyan" />
                  <Stat label="Complete" value={run.data.summary.by_type.complete ?? 0} tone="teal" />
                  <Stat label="Partial 5′" value={run.data.summary.by_type.partial_5prime ?? 0} tone="violet" />
                  <Stat label="Partial 3′" value={run.data.summary.by_type.partial_3prime ?? 0} tone="violet" />
                  <Stat label="No start" value={run.data.summary.by_type.internal_no_start ?? 0} tone="amber" />
                </StatGrid>
              </Panel>

              <Panel title="Genomic frames" subtitle="ORF positions across all six reading frames" icon={<Radar className="h-3.5 w-3.5" />}>
                {trackData.length > 0 ? (
                  <Plot
                    height={230}
                    data={trackData}
                    layout={{
                      barmode: 'overlay',
                      bargap: 0.32,
                      xaxis: { title: { text: 'position along sequence (nt)', font: { size: 10 } }, range: [0, run.data.sequence_length] },
                      yaxis: { type: 'category', categoryorder: 'array', categoryarray: ['-3', '-2', '-1', '+1', '+2', '+3'], tickfont: { family: 'monospace', size: 10 } },
                      margin: { l: 44, r: 14, t: 10, b: 38 },
                      shapes: [
                        { type: 'line', x0: 0, x1: run.data.sequence_length, y0: 2.5, y1: 2.5, line: { color: 'rgba(148,163,184,0.28)', width: 1, dash: 'dot' } },
                      ],
                    }}
                  />
                ) : (
                  <p className="py-8 text-center text-2xs text-ink-muted">No ORFs at the current threshold.</p>
                )}
                <div className="mt-2 flex flex-wrap items-center gap-3">
                  {Object.entries(LABELS).map(([type, label]) => (
                    <span key={type} className="flex items-center gap-1.5 text-2xs text-ink-muted">
                      <span className="h-2 w-2 rounded-sm" style={{ background: TYPE_COLOR[type] }} />
                      {label}
                    </span>
                  ))}
                </div>
              </Panel>

              <Panel
                title="Candidate ORFs"
                subtitle="Click a row to inspect the translated region"
                icon={<CircleDot className="h-3.5 w-3.5" />}
                actions={
                  <select value={sortBy} onChange={(event) => setSortBy(event.target.value as typeof sortBy)} className="qorvex-input !w-auto !py-1 !text-2xs">
                    <option value="score">Sort: score</option>
                    <option value="length">Sort: length</option>
                    <option value="position">Sort: position</option>
                  </select>
                }
                flush
              >
                <div className="max-h-[30rem] overflow-auto">
                  <table className="qorvex-table">
                    <thead className="sticky top-0 z-10">
                      <tr>
                        <th>ID</th>
                        <th>Frame</th>
                        <th className="text-right">Span</th>
                        <th className="text-right">Length</th>
                        <th className="text-right">aa</th>
                        <th>Type</th>
                        <th>Start/Stop</th>
                        <th className="text-right">Score</th>
                        <th />
                      </tr>
                    </thead>
                    <tbody>
                      {sorted.map((orf) => (
                        <tr key={orf.orf_id} onClick={() => setSelected(orf)} className="cursor-pointer">
                          <td className="font-mono text-2xs text-cyan">{orf.orf_id}</td>
                          <td className="font-mono text-2xs">{orf.strand}{orf.frame}</td>
                          <td className="text-right font-mono text-2xs">{orf.five_prime + 1}–{orf.five_prime + orf.length_nt}</td>
                          <td className="text-right font-mono text-2xs">{orf.length_nt}</td>
                          <td className="text-right font-mono text-2xs">{orf.protein_length}</td>
                          <td><Badge tone={TYPE_TONE[orf.orf_type] ?? 'slate'}>{LABELS[orf.orf_type] ?? orf.orf_type}</Badge></td>
                          <td className="font-mono text-2xs text-ink-muted">
                            {orf.start_codon ?? '—'} / {orf.stop_codon ?? '—'}
                          </td>
                          <td className="text-right font-mono text-2xs text-ink-primary">{orf.score.toFixed(3)}</td>
                          <td><ChevronDown className="h-3 w-3 -rotate-90 text-ink-muted" /></td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </Panel>

              {lengthHistogram && (
                <Panel title="Length distribution" subtitle="ORF length in nucleotides">
                  <Plot
                    height={190}
                    data={lengthHistogram}
                    layout={{ margin: { l: 42, r: 14, t: 10, b: 34 }, xaxis: { title: { text: 'ORF length (nt)', font: { size: 10 } } }, yaxis: { title: { text: 'count', font: { size: 10 } } }, bargap: 0.05 }}
                  />
                </Panel>
              )}

              <Panel title="Interpretation">
                <Disclaimer>{run.data.disclaimer}</Disclaimer>
                <div className="mt-2.5 space-y-1.5 text-2xs leading-relaxed text-ink-secondary">
                  <p><span className="font-medium text-ink-primary">Scoring.</span> Each ORF receives a transparent composite score from length (0.45), start-codon presence (0.20), completeness (0.20) and unambiguous bases (0.15). The per-ORF breakdown is shown in the detail view.</p>
                  <p><span className="font-medium text-ink-primary">Nested ORFs.</span> An ORF contained in a longer same-frame ORF is retained and flagged rather than discarded, because genuine alternate start usage can produce nested products.</p>
                  <p><span className="font-medium text-ink-primary">Longest-ORF caveat.</span> The longest ORF is a descriptive statistic. It is not a gene prediction.</p>
                </div>
              </Panel>
            </>
          ) : (
            <Panel>
              <EmptyState
                icon={<Radar className="h-5 w-5" />}
                title="Ready to scan"
                description={`${sequenceName} is loaded (${sequence.length.toLocaleString()} nt). Configure thresholds and run detection.`}
                action={<button type="button" onClick={() => run.mutate()} className="qorvex-btn-primary">Detect ORFs</button>}
              />
            </Panel>
          )}
        </div>
      </div>

      {/* ORF detail modal */}
      <Modal open={!!selected} onClose={() => setSelected(null)} title={selected ? `ORF ${selected.orf_id}` : ''} wide>
        {selected && (
          <div className="space-y-3.5">
            <div className="flex flex-wrap items-center gap-1.5">
              <Badge tone={TYPE_TONE[selected.orf_type] ?? 'slate'}>{LABELS[selected.orf_type]}</Badge>
              <Badge tone="cyan">frame {selected.strand}{selected.frame}</Badge>
              <Badge tone="slate">{selected.five_prime + 1}–{selected.five_prime + selected.length_nt}</Badge>
              <Badge tone="slate">{selected.length_nt} nt</Badge>
              <Badge tone="violet">{selected.protein_length} aa</Badge>
              {selected.is_nested && <Badge tone="amber">nested</Badge>}
            </div>

            <StatGrid cols={4}>
              <Stat label="Score" value={selected.score.toFixed(4)} tone="cyan" />
              <Stat label="GC content" value={`${selected.gc_content.toFixed(2)}%`} tone="teal" />
              <Stat label="Coding length" value={`${selected.coding_length_nt} nt`} tone="violet" />
              <Stat label="Ambiguous bases" value={selected.ambiguous_bases} tone={selected.ambiguous_bases ? 'amber' : 'default'} />
            </StatGrid>

            <div>
              <div className="mb-1.5 text-2xs font-semibold uppercase tracking-wider text-ink-muted">
                Nucleotide sequence (start codon {selected.start_codon ?? 'absent'})
              </div>
              <SequenceBlock
                sequence={selected.nucleotide_sequence}
                width={60}
                baseColor={baseColor}
                highlight={{ start: 0, end: selected.has_start ? 3 : 0 }}
              />
            </div>

            <div>
              <div className="mb-1.5 flex items-center justify-between">
                <span className="text-2xs font-semibold uppercase tracking-wider text-ink-muted">Translated product</span>
                <button
                  type="button"
                  onClick={() => navigator.clipboard?.writeText(selected.protein)}
                  className="qorvex-btn-ghost !px-1.5 !py-0.5 text-2xs"
                >
                  <Copy className="h-3 w-3" /> Copy
                </button>
              </div>
              <div className="rounded-lg border border-line bg-[#081220] p-3 font-mono text-[0.72rem] leading-[1.75] break-all">
                {selected.protein.split('').map((residue, index) => (
                  <span key={index} style={{ color: residue === '*' ? '#F87171' : residue === 'M' ? '#FBBF24' : residue === 'X' ? '#64748B' : '#CBD5E1' }}>
                    {residue}
                  </span>
                ))}
              </div>
              {selected.protein_incomplete && (
                <p className="mt-1 text-2xs text-amber">The final codon is incomplete and was excluded from the protein.</p>
              )}
            </div>

            <div>
              <div className="mb-1.5 text-2xs font-semibold uppercase tracking-wider text-ink-muted">Score decomposition</div>
              <div className="space-y-1">
                {Object.entries(selected.score_components)
                  .filter(([key]) => key !== 'total')
                  .map(([key, value]) => (
                    <div key={key} className="flex items-center gap-2">
                      <span className="w-28 text-2xs capitalize text-ink-secondary">{key.replace(/_/g, ' ')}</span>
                      <div className="h-1.5 flex-1 overflow-hidden rounded-full bg-surface">
                        <div className="h-full rounded-full bg-cyan/70" style={{ width: `${Math.min(100, Number(value) * 100)}%` }} />
                      </div>
                      <span className="w-14 text-right font-mono text-2xs text-ink-primary">{Number(value).toFixed(3)}</span>
                    </div>
                  ))}
              </div>
              <p className="mt-1.5 font-mono text-2xs text-ink-muted">{selected.score_rationale}</p>
            </div>

            {(selected.contained_in.length > 0 || selected.overlaps.length > 0) && (
              <div className="grid gap-2 sm:grid-cols-2">
                {selected.contained_in.length > 0 && (
                  <div className="rounded-md border border-line bg-surface/40 p-2.5">
                    <div className="text-2xs font-semibold text-ink-secondary">Contained in</div>
                    <div className="mt-1 flex flex-wrap gap-1">
                      {selected.contained_in.map((id) => <Badge key={id} tone="slate">{id}</Badge>)}
                    </div>
                  </div>
                )}
                {selected.overlaps.length > 0 && (
                  <div className="rounded-md border border-line bg-surface/40 p-2.5">
                    <div className="text-2xs font-semibold text-ink-secondary">Overlapping ORFs</div>
                    <div className="mt-1 flex flex-wrap gap-1">
                      {selected.overlaps.slice(0, 8).map((id) => <Badge key={id} tone="violet">{id}</Badge>)}
                    </div>
                  </div>
                )}
              </div>
            )}

            <div className="flex items-center gap-2 rounded-md border border-cyan/20 bg-cyan/[0.04] px-3 py-2 text-2xs text-ink-secondary">
              <Sparkles className="h-3.5 w-3.5 shrink-0 text-cyan" />
              A high-scoring ORF indicates a plausible translational unit. Confirming that it is
              translated requires experimental evidence such as ribosome profiling or proteomics.
            </div>
          </div>
        )}
      </Modal>
    </div>
  )
}
