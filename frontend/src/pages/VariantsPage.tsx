/** Variant Analysis: alignment, HGVS-normalised calling, consequence classification. */
import { useMutation } from '@tanstack/react-query'
import { ClipboardPaste, GitCompareArrows, ScanLine, TestTubeDiagonal } from 'lucide-react'
import { useState } from 'react'
import { clsx } from 'clsx'
import { api } from '../lib/api'
import { useWorkspace } from '../store/workspace'
import {
  Alert,
  Badge,
  Disclaimer,
  EmptyState,
  LoadingBlock,
  Panel,
  SectionHeading,
  Stat,
  StatGrid,
  Toggle,
} from '../components/ui'

const CONSEQUENCE_TONE: Record<string, 'teal' | 'cyan' | 'amber' | 'violet' | 'slate'> = {
  synonymous: 'teal',
  missense: 'cyan',
  nonsense: 'amber',
  stop_lost: 'amber',
  start_lost: 'amber',
  frameshift: 'violet',
  inframe_insertion: 'cyan',
  inframe_deletion: 'cyan',
  non_coding: 'slate',
  unknown: 'slate',
}

export default function VariantsPage() {
  const { sequence, sequenceName } = useWorkspace()
  const [reference, setReference] = useState('')
  const [alternate, setAlternate] = useState('')
  const [autoDetect, setAutoDetect] = useState(true)
  const [cdsStart, setCdsStart] = useState('')
  const [cdsEnd, setCdsEnd] = useState('')

  const run = useMutation({
    mutationFn: () =>
      api.analysis.variants({
        reference: reference.trim() || sequence,
        alternate: alternate.trim(),
        auto_detect_cds: autoDetect,
        cds_start: autoDetect || !cdsStart ? null : Number(cdsStart),
        cds_end: autoDetect || !cdsEnd ? null : Number(cdsEnd),
        strand: '+',
        table_id: 1,
      }),
  })

  const useLoaded = () => {
    setReference(sequence)
    setAlternate('')
  }

  return (
    <div className="space-y-4">
      <SectionHeading
        index="MODULE 05"
        title="Variant Analysis"
        description="Global alignment and variant calling between a reference and an alternate sequence, with HGVS-style notation and protein-level consequence classification. Consequences describe the molecular effect on a translated product — they are not pathogenicity assessments."
      />

      <div className="grid gap-4 xl:grid-cols-[400px_minmax(0,1fr)]">
        <div className="space-y-4">
          <Panel title="Sequences" icon={<GitCompareArrows className="h-3.5 w-3.5" />}>
            <div className="space-y-2.5">
              <div>
                <div className="mb-1 flex items-center justify-between">
                  <label htmlFor="ref" className="qorvex-label">Reference</label>
                  <button type="button" onClick={useLoaded} className="inline-flex items-center gap-1 text-2xs text-cyan hover:underline">
                    <ClipboardPaste className="h-3 w-3" />
                    use workspace sequence
                  </button>
                </div>
                <textarea
                  id="ref"
                  value={reference}
                  onChange={(event) => setReference(event.target.value)}
                  spellCheck={false}
                  placeholder="Reference nucleotide sequence…"
                  className="h-28 w-full resize-y rounded-md border border-line bg-[#081220] p-2.5 font-mono text-[0.7rem] leading-relaxed focus:border-cyan/40 focus:outline-none"
                />
                <div className="mt-0.5 text-right font-mono text-2xs text-ink-muted">
                  {reference.replace(/[^A-Za-z]/g, '').length.toLocaleString()} nt
                </div>
              </div>

              <div>
                <label htmlFor="alt" className="qorvex-label mb-1 block">Alternate</label>
                <textarea
                  id="alt"
                  value={alternate}
                  onChange={(event) => setAlternate(event.target.value)}
                  spellCheck={false}
                  placeholder="Alternate nucleotide sequence…"
                  className="h-28 w-full resize-y rounded-md border border-line bg-[#081220] p-2.5 font-mono text-[0.7rem] leading-relaxed focus:border-cyan/40 focus:outline-none"
                />
                <div className="mt-0.5 flex items-center justify-between font-mono text-2xs text-ink-muted">
                  <span>{alternate.replace(/[^A-Za-z]/g, '').length.toLocaleString()} nt</span>
                  {alternate && reference && (
                    <span>
                      Δ {alternate.replace(/[^A-Za-z]/g, '').length - reference.replace(/[^A-Za-z]/g, '').length} nt
                    </span>
                  )}
                </div>
              </div>
            </div>
          </Panel>

          <Panel title="Coding context" icon={<ScanLine className="h-3.5 w-3.5" />}>
            <div className="space-y-2.5">
              <Toggle
                checked={autoDetect}
                onChange={setAutoDetect}
                label="Auto-detect the coding region"
                description="Uses the longest complete ORF in the reference. Disable to specify coordinates explicitly."
              />
              {!autoDetect && (
                <div className="grid grid-cols-2 gap-2">
                  <div>
                    <label htmlFor="cds-start" className="qorvex-label mb-1 block">CDS start (1-based)</label>
                    <input id="cds-start" value={cdsStart} onChange={(event) => setCdsStart(event.target.value)} placeholder="1" className="qorvex-input font-mono" />
                  </div>
                  <div>
                    <label htmlFor="cds-end" className="qorvex-label mb-1 block">CDS end (inclusive)</label>
                    <input id="cds-end" value={cdsEnd} onChange={(event) => setCdsEnd(event.target.value)} placeholder="auto" className="qorvex-input font-mono" />
                  </div>
                </div>
              )}
              <button
                type="button"
                disabled={!alternate.trim() || !(reference.trim() || sequence) || run.isPending}
                onClick={() => run.mutate()}
                className="qorvex-btn-primary w-full"
              >
                <TestTubeDiagonal className="h-4 w-4" />
                {run.isPending ? 'Aligning…' : 'Call variants'}
              </button>
            </div>
          </Panel>

          <Panel title="Interpretation policy">
            <ul className="space-y-1.5 text-2xs leading-relaxed text-ink-secondary">
              <li>· Consequences require a defined coding region; otherwise variants are reported as non-coding.</li>
              <li>· Frameshift and nonsense calls assume the affected codon is translated.</li>
              <li>· QORVEX never assigns a clinical significance or pathogenicity class.</li>
              <li>· Multi-nucleotide and indel events are normalised against the alignment, not called base-by-base.</li>
            </ul>
          </Panel>
        </div>

        <div className="space-y-4">
          {run.isPending ? (
            <Panel title="Aligning"><LoadingBlock label="Computing global alignment and calling variants…" /></Panel>
          ) : run.isError ? (
            <Alert tone="error" title="Variant calling failed">{(run.error as Error).message}</Alert>
          ) : run.data ? (
            <>
              <Panel
                title="Alignment summary"
                subtitle={`${run.data.reference_length} nt reference · ${run.data.alternate_length} nt alternate`}
                icon={<GitCompareArrows className="h-3.5 w-3.5" />}
                actions={<Badge tone="cyan">{(run.data.identity * 100).toFixed(3)}% identity</Badge>}
              >
                <StatGrid cols={4}>
                  <Stat label="Identity" value={`${(run.data.identity * 100).toFixed(3)}%`} tone="cyan" />
                  <Stat label="Variants" value={run.data.summary.total_variants} tone="violet" />
                  <Stat label="SNVs" value={run.data.summary.snv_count} tone="teal" />
                  <Stat label="Indels" value={run.data.summary.insertion_count + run.data.summary.deletion_count} tone="amber" />
                </StatGrid>
                <div className="mt-2.5 font-mono text-2xs text-ink-muted">
                  algorithm: {run.data.alignment.method} · {run.data.alignment.columns} columns · {run.data.duration_ms} ms
                </div>
              </Panel>

              <Panel title="Called variants" subtitle="Click a row for HGVS and protein detail" flush>
                {run.data.variants.length === 0 ? (
                  <EmptyState icon={<GitCompareArrows className="h-5 w-5" />} title="No variants detected" description="The reference and alternate sequences are identical over the aligned region." />
                ) : (
                  <div className="max-h-[26rem] overflow-auto">
                    <table className="qorvex-table">
                      <thead className="sticky top-0">
                        <tr>
                          <th>Position</th>
                          <th>Type</th>
                          <th>Change</th>
                          <th>HGVS</th>
                          <th>Consequence</th>
                          <th>Protein</th>
                        </tr>
                      </thead>
                      <tbody>
                        {run.data.variants.map((variant) => (
                          <tr key={variant.variant_id}>
                            <td className="font-mono text-2xs text-ink-primary">{variant.display_position}</td>
                            <td><Badge tone="slate">{variant.variant_type}</Badge></td>
                            <td className="font-mono text-2xs">
                              <span className="text-ink-muted">{variant.ref}</span>
                              <span className="mx-0.5 text-ink-muted">→</span>
                              <span className="text-cyan">{variant.alt}</span>
                            </td>
                            <td className="font-mono text-2xs text-ink-secondary">{variant.hgvs_genomic}</td>
                            <td><Badge tone={CONSEQUENCE_TONE[variant.consequence] ?? 'slate'}>{variant.consequence.replace(/_/g, ' ')}</Badge></td>
                            <td className="font-mono text-2xs text-ink-secondary">
                              {variant.ref_protein || variant.alt_protein ? `${variant.ref_protein ?? '—'} → ${variant.alt_protein ?? '—'}` : '—'}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </Panel>

              <div className="grid gap-4 md:grid-cols-2">
                <Panel title="Consequence classes">
                  <div className="space-y-1.5">
                    {Object.entries(run.data.summary.by_consequence).map(([consequence, count]) => (
                      <div key={consequence} className="flex items-center justify-between gap-2 text-2xs">
                        <span className="capitalize text-ink-secondary">{consequence.replace(/_/g, ' ')}</span>
                        <span className="font-mono text-ink-primary">{count}</span>
                      </div>
                    ))}
                  </div>
                </Panel>
                <Panel title="Coding context">
                  {run.data.coding_context ? (
                    <div className="space-y-1 font-mono text-2xs">
                      {Object.entries(run.data.coding_context).map(([key, value]) => (
                        <div key={key} className="flex justify-between gap-2">
                          <span className="text-ink-muted">{key}</span>
                          <span className="text-ink-secondary">{String(value)}</span>
                        </div>
                      ))}
                    </div>
                  ) : (
                    <p className="text-2xs leading-relaxed text-ink-secondary">
                      No coding region was established for the reference. Variants are reported
                      against the nucleotide sequence only; protein consequences are not assigned.
                    </p>
                  )}
                </Panel>
              </div>

              <Panel title="Aligned region" subtitle={`first ${Math.min(160, run.data.alignment.columns)} columns`}>
                <div className="space-y-1 rounded-lg border border-line bg-[#081220] p-3 font-mono text-[0.7rem] leading-[1.7]">
                  <div className="flex gap-3">
                    <span className="w-8 shrink-0 text-ink-muted">ref</span>
                    <span className="break-all">
                      {run.data.alignment.ref_aligned.slice(0, 160).split('').map((base, index) => {
                        const alt = run.data!.alignment.alt_aligned[index]
                        const differs = base !== alt
                        return (
                          <span key={index} className={clsx(differs && 'rounded bg-amber/20 text-amber')}>
                            {base}
                          </span>
                        )
                      })}
                    </span>
                  </div>
                  <div className="flex gap-3">
                    <span className="w-8 shrink-0 text-ink-muted">alt</span>
                    <span className="break-all">
                      {run.data.alignment.alt_aligned.slice(0, 160).split('').map((base, index) => {
                        const ref = run.data!.alignment.ref_aligned[index]
                        const differs = base !== ref
                        return (
                          <span key={index} className={clsx(differs && 'rounded bg-cyan/20 text-cyan')}>
                            {base}
                          </span>
                        )
                      })}
                    </span>
                  </div>
                </div>
              </Panel>

              {run.data.notes.length > 0 && (
                <Panel title="Notes">
                  <ul className="space-y-1 text-2xs leading-relaxed text-ink-secondary">
                    {run.data.notes.map((note, index) => <li key={index}>· {note}</li>)}
                  </ul>
                </Panel>
              )}

              <Disclaimer>{run.data.disclaimer}</Disclaimer>
            </>
          ) : (
            <Panel>
              <EmptyState
                icon={<TestTubeDiagonal className="h-5 w-5" />}
                title="No comparison yet"
                description={`Set a reference and alternate sequence to call variants. The workspace sequence (${sequenceName || 'none'}) can be used as the reference.`}
              />
            </Panel>
          )}
        </div>
      </div>
    </div>
  )
}
