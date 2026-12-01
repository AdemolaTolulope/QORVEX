/** Transcription & Translation: DNA↔mRNA, six-frame translation, genetic codes. */
import { useMutation, useQuery } from '@tanstack/react-query'
import { ArrowLeftRight, Dna, Languages, Repeat2, Waves } from 'lucide-react'
import { useState } from 'react'
import { api } from '../lib/api'
import { useWorkspace } from '../store/workspace'
import { SequenceInput } from '../components/SequenceInput'
import { baseColor } from './SequencePage'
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
  Toggle,
} from '../components/ui'
import { clsx } from 'clsx'

export default function TranscriptionPage() {
  const { sequence, sequenceName, molecule } = useWorkspace()
  const hasSequence = sequence.replace(/[^A-Za-z]/g, '').length > 0
  const [predictStructure, setPredictStructure] = useState(true)
  const [tableId, setTableId] = useState(1)
  const [orfMode, setOrfMode] = useState(false)
  const [selectedFrame, setSelectedFrame] = useState<number | null>(null)

  const codes = useQuery({ queryKey: ['genetic-codes'], queryFn: api.analysis.geneticCodes })
  const transcription = useMutation({
    mutationFn: () => api.analysis.transcription(sequence, predictStructure),
  })
  const translation = useMutation({
    mutationFn: () => api.analysis.translation(sequence, tableId, undefined, orfMode),
  })

  const frame = translation.data?.frames.find((f) => f.frame === selectedFrame) ?? translation.data?.frames[selectedFrame ?? 0]

  return (
    <div className="space-y-4">
      <SectionHeading
        index="MODULE 02"
        title="Transcription & Translation"
        description="Convert DNA to mRNA and translate all six reading frames with a selectable NCBI genetic code. ORF mode interprets the sequence as a single coding region (start codon to stop); the default mode translates the raw frame from position 1."
      />

      <div className="grid gap-4 xl:grid-cols-[360px_minmax(0,1fr)]">
        <div className="space-y-4">
          <Panel title="Input" icon={<Dna className="h-3.5 w-3.5" />}>
            <SequenceInput />
          </Panel>

          <Panel title="Transcription" icon={<Repeat2 className="h-3.5 w-3.5" />}>
            <div className="space-y-2.5">
              <Toggle
                checked={predictStructure}
                onChange={setPredictStructure}
                label="Predict RNA secondary structure"
                description="Nussinov-style folding heuristic. Not a thermodynamic minimum-free-energy prediction."
              />
              <button
                type="button"
                disabled={!hasSequence || molecule === 'protein' || transcription.isPending}
                onClick={() => transcription.mutate()}
                className="qorvex-btn-primary w-full"
              >
                {transcription.isPending ? 'Transcribing…' : 'Transcribe sequence'}
              </button>
              {molecule === 'protein' && (
                <p className="text-2xs text-amber">Transcription requires a nucleotide sequence.</p>
              )}
            </div>
          </Panel>

          <Panel title="Translation" icon={<Languages className="h-3.5 w-3.5" />}>
            <div className="space-y-2.5">
              <div>
                <label htmlFor="code" className="qorvex-label mb-1 block">Genetic code</label>
                <select
                  id="code"
                  value={tableId}
                  onChange={(event) => setTableId(Number(event.target.value))}
                  className="qorvex-input"
                >
                  {codes.data?.codes.map((code) => (
                    <option key={code.table_id} value={code.table_id}>
                      {code.table_id} — {code.names[0]}
                      {code.is_standard ? ' (standard)' : ''}
                    </option>
                  ))}
                </select>
              </div>
              <Toggle
                checked={orfMode}
                onChange={setOrfMode}
                label="ORF interpretation mode"
                description="Translate from the first start codon to the first in-frame stop codon. Disable to translate the raw frame from position 1."
              />
              <button
                type="button"
                disabled={!hasSequence || molecule === 'protein' || translation.isPending}
                onClick={() => {
                  setSelectedFrame(null)
                  translation.mutate()
                }}
                className="qorvex-btn-primary w-full"
              >
                {translation.isPending ? 'Translating…' : 'Translate six frames'}
              </button>
            </div>
          </Panel>
        </div>

        <div className="space-y-4">
          {!hasSequence ? (
            <Panel>
              <EmptyState
                icon={<Languages className="h-5 w-5" />}
                title="No sequence loaded"
                description="Load a nucleotide sequence to transcribe and translate it."
              />
            </Panel>
          ) : (
            <>
              {transcription.isPending ? (
                <Panel title="Transcribing"><LoadingBlock label="Converting DNA to mRNA…" /></Panel>
              ) : transcription.isError ? (
                <Alert tone="error" title="Transcription failed">{(transcription.error as Error).message}</Alert>
              ) : transcription.data ? (
                <Panel
                  title="Transcription"
                  subtitle={`${transcription.data.length.toLocaleString()} nt · source ${transcription.data.source_molecule}`}
                  icon={<ArrowLeftRight className="h-3.5 w-3.5" />}
                  actions={<Badge tone="teal">T → U</Badge>}
                >
                  <div className="space-y-3">
                    <StatGrid cols={4}>
                      <Stat label="Length" value={transcription.data.length.toLocaleString()} tone="cyan" />
                      <Stat label="GC content" value={`${transcription.data.gc_content.toFixed(2)}%`} tone="teal" />
                      <Stat label="Codons" value={transcription.data.mrna_composition.codons} tone="violet" hint="complete triplets" />
                      <Stat label="Trailing bases" value={transcription.data.mrna_composition.trailing_bases} tone="amber" hint="incomplete codon" />
                    </StatGrid>

                    <div className="grid gap-3 md:grid-cols-2">
                      <div>
                        <div className="mb-1.5 text-2xs font-semibold uppercase tracking-wider text-ink-muted">Coding strand (DNA)</div>
                        <SequenceBlock sequence={transcription.data.dna} width={54} maxLines={4} baseColor={baseColor} />
                      </div>
                      <div>
                        <div className="mb-1.5 text-2xs font-semibold uppercase tracking-wider text-ink-muted">Messenger RNA</div>
                        <SequenceBlock sequence={transcription.data.mrna} width={54} maxLines={4} baseColor={baseColor} />
                      </div>
                    </div>
                    <div>
                      <div className="mb-1.5 flex items-center gap-2">
                        <span className="text-2xs font-semibold uppercase tracking-wider text-ink-muted">Template strand (reverse complement)</span>
                        <Badge tone="violet">3′→5′ template</Badge>
                      </div>
                      <SequenceBlock sequence={transcription.data.template_dna} width={72} maxLines={3} baseColor={baseColor} />
                    </div>

                    {transcription.data.rna_structure && (
                      <div className="rounded-lg border border-line bg-surface/40 p-3">
                        <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
                          <div className="flex items-center gap-2">
                            <Waves className="h-3.5 w-3.5 text-teal" />
                            <span className="text-xs font-semibold text-ink-primary">Predicted secondary structure</span>
                          </div>
                          <span className="font-mono text-2xs text-ink-muted">
                            {transcription.data.rna_structure.pair_count} pairs · MFE proxy {transcription.data.rna_structure.mfe_proxy_kcal.toFixed(1)} kcal/mol
                          </span>
                        </div>
                        <div className="max-h-32 overflow-auto rounded border border-line bg-[#081220] p-2.5 font-mono text-[0.7rem] leading-relaxed">
                          <div className="min-w-max break-all text-teal">{transcription.data.rna_structure.dot_bracket}</div>
                        </div>
                        <p className="mt-2 text-2xs leading-relaxed text-ink-muted">
                          {transcription.data.rna_structure.method_note} Paired fraction:{' '}
                          {(transcription.data.rna_structure.paired_fraction * 100).toFixed(1)}%.
                        </p>
                      </div>
                    )}
                  </div>
                </Panel>
              ) : null}

              {translation.isPending ? (
                <Panel title="Translating"><LoadingBlock label="Translating all six reading frames…" /></Panel>
              ) : translation.isError ? (
                <Alert tone="error" title="Translation failed">{(translation.error as Error).message}</Alert>
              ) : translation.data ? (
                <Panel
                  title="Six-frame translation"
                  subtitle={`Table ${translation.data.table_id} · ${translation.data.parameters.orf_mode ? 'ORF interpretation' : 'raw frame'} · ${translation.data.frames.length} frame${translation.data.frames.length === 1 ? '' : 's'}`}
                  icon={<Languages className="h-3.5 w-3.5" />}
                >
                  <div className="space-y-3">
                    {/* frame selector */}
                    <div className="flex flex-wrap gap-1.5">
                      {translation.data.frames.map((f) => (
                        <button
                          key={`${f.strand}${f.frame}`}
                          type="button"
                          onClick={() => setSelectedFrame(f.frame)}
                          className={clsx(
                            'flex items-center gap-2 rounded-md border px-2.5 py-1.5 font-mono text-2xs transition-colors',
                            (selectedFrame ?? translation.data.frames[0].frame) === f.frame
                              ? 'border-cyan/45 bg-cyan/10 text-cyan'
                              : 'border-line bg-surface/40 text-ink-secondary hover:border-line-strong',
                          )}
                        >
                          {f.frame_label}
                          <span className="text-ink-muted">{f.protein_length} aa</span>
                          {f.has_start && <span className="h-1.5 w-1.5 rounded-full bg-teal" title="start codon" />}
                          {f.has_terminal_stop && <span className="h-1.5 w-1.5 rounded-full bg-amber" title="terminal stop" />}
                        </button>
                      ))}
                    </div>

                    {frame && (
                      <div className="space-y-3">
                        <StatGrid cols={4}>
                          <Stat label="Frame" value={frame.frame_label} tone="cyan" />
                          <Stat label="Protein length" value={`${frame.protein_length} aa`} tone="teal" />
                          <Stat label="Status" value={frame.status.replace(/_/g, ' ')} mono={false} tone={frame.status === 'complete' ? 'teal' : 'amber'} />
                          <Stat label="Internal stops" value={frame.internal_stops.length} tone={frame.internal_stops.length ? 'amber' : 'violet'} />
                        </StatGrid>

                        <div className="flex flex-wrap items-center gap-2 text-2xs">
                          <Badge tone={frame.has_start ? 'teal' : 'slate'}>
                            {frame.has_start ? `start ${frame.start_codon} @ ${(frame.start_position ?? 0) + 1}` : 'no start codon'}
                          </Badge>
                          <Badge tone={frame.has_terminal_stop ? 'amber' : 'slate'}>
                            {frame.has_terminal_stop ? `stop ${frame.stop_codon} @ ${(frame.stop_position ?? 0) + 1}` : 'no terminal stop'}
                          </Badge>
                          {frame.incomplete_codon && <Badge tone="slate">trailing {frame.incomplete_codon}</Badge>}
                          {frame.ambiguous_codons > 0 && <Badge tone="amber">{frame.ambiguous_codons} ambiguous codons</Badge>}
                          <Badge tone="slate">{frame.codons} codons</Badge>
                        </div>

                        <div>
                          <div className="mb-1.5 flex items-center justify-between">
                            <span className="text-2xs font-semibold uppercase tracking-wider text-ink-muted">Translated protein</span>
                            <span className="font-mono text-2xs text-ink-muted">{frame.protein_length} residues</span>
                          </div>
                          <div className="max-h-64 overflow-auto rounded-lg border border-line bg-[#081220] p-3 font-mono text-[0.72rem] leading-[1.75]">
                            {frame.protein.split('').map((residue, index) => (
                              <span
                                key={index}
                                title={`position ${index + 1}`}
                                style={{
                                  color:
                                    residue === '*'
                                      ? '#F87171'
                                      : residue === 'M'
                                        ? '#FBBF24'
                                        : residue === 'X'
                                          ? '#64748B'
                                          : '#CBD5E1',
                                }}
                              >
                                {residue}
                              </span>
                            ))}
                          </div>
                        </div>

                        {frame.internal_stops.length > 0 && (
                          <Alert tone="warning" title="Internal stop codons present">
                            This frame contains {frame.internal_stops.length} in-frame stop codon
                            {frame.internal_stops.length === 1 ? '' : 's'} before its end, which is
                            inconsistent with a single continuous protein-coding region in this frame.
                          </Alert>
                        )}
                      </div>
                    )}

                    <Disclaimer>{translation.data.disclaimer}</Disclaimer>
                  </div>
                </Panel>
              ) : (
                <Panel>
                  <EmptyState
                    icon={<Languages className="h-5 w-5" />}
                    title="Ready to translate"
                    description={`${sequenceName} is loaded. Select a genetic code and run the six-frame translation.`}
                  />
                </Panel>
              )}

              {codes.data && tableId !== 1 && (
                <Panel title={`Genetic code ${tableId}`} subtitle={codes.data.codes.find((c) => c.table_id === tableId)?.description}>
                  <div className="flex flex-wrap gap-1.5">
                    {codes.data.codes
                      .find((c) => c.table_id === tableId)
                      ?.stop_codons.map((codon) => (
                        <span key={codon} className="rounded border border-amber/30 bg-amber/10 px-2 py-1 font-mono text-2xs text-amber">
                          {codon}
                        </span>
                      ))}
                  </div>
                </Panel>
              )}
            </>
          )}
        </div>
      </div>
    </div>
  )
}
