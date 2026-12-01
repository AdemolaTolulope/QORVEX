/** Protein Intelligence: physicochemical properties, hydropathy, 3D structure. */
import { useMutation } from '@tanstack/react-query'
import {
  Atom,
  Box,
  ClipboardPaste,
  FlaskConical,
  Search,
  Sigma,
  Upload,
  Waves,
} from 'lucide-react'
import { type ChangeEvent, useRef, useState } from 'react'
import { api, type ProteinProperties, type StructureCandidate } from '../lib/api'
import { useWorkspace } from '../store/workspace'
import { PhysicalStructure } from '../types/structure'
import { MolecularViewer } from '../components/MolecularViewer'
import { COLORS, Plot } from '../components/Plot'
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
} from '../components/ui'
import { clsx } from 'clsx'

const AA_COLORS: Record<string, string> = {
  hydrophobic: '#FBBF24',
  polar: '#2DD4BF',
  acidic: '#F472B6',
  basic: '#38BDF8',
  special: '#A78BFA',
}

const AA_CLASS: Record<string, keyof typeof AA_COLORS> = {
  A: 'hydrophobic', V: 'hydrophobic', I: 'hydrophobic', L: 'hydrophobic', M: 'hydrophobic', F: 'hydrophobic', W: 'hydrophobic', Y: 'hydrophobic',
  S: 'polar', T: 'polar', N: 'polar', Q: 'polar', C: 'polar', G: 'polar', P: 'special',
  D: 'acidic', E: 'acidic',
  K: 'basic', R: 'basic', H: 'basic',
}

export default function ProteinPage() {
  const { sequence, sequenceName, molecule } = useWorkspace()
  const [proteinInput, setProteinInput] = useState('')
  const [pdbQuery, setPdbQuery] = useState('')
  const [structure, setStructure] = useState<PhysicalStructure | null>(null)
  const [structureMessage, setStructureMessage] = useState<string | null>(null)
  const fileRef = useRef<HTMLInputElement>(null)

  // Prefer an explicit protein input; otherwise translate the DNA sequence's longest ORF.
  const analyse = useMutation({
    mutationFn: async () => {
      if (proteinInput.trim()) {
        return { protein: await api.analysis.protein(proteinInput.replace(/\s/g, '')), origin: 'direct input' }
      }
      const orfs = await api.analysis.orfs({ sequence, min_length_nt: 90, start_codons: 'atg', strands: ['+'] })
      const best = [...orfs.orfs].filter((orf) => orf.has_start).sort((a, b) => b.length_nt - a.length_nt)[0]
      if (!best) throw new Error('No ORF with a start codon was found. Provide a protein sequence directly.')
      return { protein: await api.analysis.protein(best.protein), origin: `ORF ${best.orf_id} (${best.length_nt} nt)` }
    },
  })

  const lookup = useMutation({
    mutationFn: () => api.analysis.lookupStructures(analyse.data?.protein.protein.sequence ?? '', '', pdbQuery.trim()),
    onSuccess: (response) => {
      setStructureMessage(response.message)
      if (response.candidates.length === 0) setStructure(null)
      else void loadCandidate(response.candidates[0])
    },
  })

  const loadCandidate = async (candidate: StructureCandidate) => {
    setStructureMessage(`Retrieving ${candidate.pdb_id} from the RCSB PDB…`)
    try {
      const file = await api.analysis.downloadStructure(candidate.pdb_id)
      setStructure({
        data: file.content,
        format: file.format === 'cif' || file.format === 'mmcif' ? 'cif' : 'pdb',
        pdbId: candidate.pdb_id,
        title: candidate.title,
        label: 'experimental',
        method: candidate.method,
        resolution: candidate.resolution,
        organism: candidate.organism ?? undefined,
        deposited: candidate.deposited ?? undefined,
        attribution: 'Experimental coordinates from the RCSB Protein Data Bank (PDB). Retrieved for structural context only; coordinate accuracy is assayed by the depositors.',
      })
      setStructureMessage(null)
    } catch (error) {
      setStructureMessage(error instanceof Error ? error.message : 'Could not retrieve the structure file.')
    }
  }

  const uploadStructure = async (event: ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0]
    if (!file) return
    try {
      const result = await api.analysis.uploadStructure(file)
      if (!result.valid || !result.content) {
        setStructureMessage(result.errors.join(' ') || 'The uploaded file could not be parsed.')
        return
      }
      setStructure({
        data: result.content,
        format: result.format === 'cif' || result.format === 'mmcif' ? 'cif' : 'pdb',
        title: file.name,
        label: 'uploaded',
        attribution: 'Coordinates uploaded by the user. QORVEX does not verify their provenance or quality.',
      })
      setStructureMessage(null)
    } catch (error) {
      setStructureMessage(error instanceof Error ? error.message : 'Upload failed.')
    }
    event.target.value = ''
  }

  const properties: ProteinProperties | undefined = analyse.data?.protein.protein
  const hydropathy = properties?.hydropathy_profile ?? []
  const window = properties?.hydropathy_window ?? 19

  return (
    <div className="space-y-4">
      <SectionHeading
        index="MODULE 04"
        title="Protein Intelligence"
        description="Physicochemical characterisation with cross-validation against Biopython, plus a labelled 3D structure viewer. Properties are theoretical calculations from primary sequence — they are not experimental measurements."
      />

      <div className="grid gap-4 xl:grid-cols-[360px_minmax(0,1fr)]">
        <div className="space-y-4">
          <Panel title="Protein input" icon={<Atom className="h-3.5 w-3.5" />}>
            <div className="space-y-2.5">
              <div>
                <label htmlFor="protein" className="qorvex-label mb-1 block">Protein sequence (optional)</label>
                <textarea
                  id="protein"
                  value={proteinInput}
                  onChange={(event) => setProteinInput(event.target.value)}
                  spellCheck={false}
                  placeholder="Paste a one-letter amino-acid sequence…"
                  className="h-24 w-full resize-y rounded-md border border-line bg-[#081220] p-2.5 font-mono text-[0.7rem] leading-relaxed focus:border-cyan/40 focus:outline-none"
                />
              </div>
              <p className="text-2xs leading-relaxed text-ink-muted">
                Leave blank to characterise the longest ATG-initiated ORF of the loaded DNA
                sequence ({sequenceName}, {molecule}).
              </p>
              <button
                type="button"
                disabled={(!sequence && !proteinInput) || analyse.isPending}
                onClick={() => { setStructure(null); setStructureMessage(null); analyse.mutate() }}
                className="qorvex-btn-primary w-full"
              >
                <FlaskConical className="h-4 w-4" />
                {analyse.isPending ? 'Characterising…' : 'Characterise protein'}
              </button>
            </div>
          </Panel>

          <Panel title="3D structure" icon={<Box className="h-3.5 w-3.5" />}>
            <div className="space-y-2.5">
              <div>
                <label htmlFor="pdb" className="qorvex-label mb-1 block">PDB identifier</label>
                <div className="flex gap-1.5">
                  <input
                    id="pdb"
                    value={pdbQuery}
                    onChange={(event) => setPdbQuery(event.target.value.toUpperCase())}
                    placeholder="e.g. 4HHB"
                    maxLength={8}
                    className="qorvex-input flex-1 font-mono uppercase"
                  />
                  <button
                    type="button"
                    disabled={!pdbQuery.trim() || lookup.isPending}
                    onClick={() => lookup.mutate()}
                    className="qorvex-btn-secondary !px-2.5"
                    title="Retrieve structure"
                  >
                    <Search className="h-4 w-4" />
                  </button>
                </div>
              </div>

              <div className="relative">
                <div className="absolute inset-0 flex items-center" aria-hidden="true">
                  <div className="w-full border-t border-line" />
                </div>
                <div className="relative flex justify-center">
                  <span className="bg-bg-primary px-2 text-2xs uppercase tracking-wider text-ink-muted">or</span>
                </div>
              </div>

              <button type="button" onClick={() => fileRef.current?.click()} className="qorvex-btn-ghost w-full !justify-center border border-dashed border-line-strong !py-2 text-2xs">
                <Upload className="h-3.5 w-3.5" />
                Upload PDB / mmCIF coordinates
              </button>
              <input ref={fileRef} type="file" accept=".pdb,.cif,.mmcif,.ent" onChange={uploadStructure} className="hidden" />

              <Disclaimer>
                A sequence does not determine a unique experimental structure. QORVEX only renders
                coordinates you explicitly retrieve or upload, always with a provenance label.
              </Disclaimer>
            </div>
          </Panel>

          {properties && (
            <Panel title="Composition legend">
              <div className="space-y-1.5">
                {Object.entries(AA_COLORS).map(([cls, color]) => (
                  <div key={cls} className="flex items-center gap-2 text-2xs">
                    <span className="h-2 w-2 rounded-sm" style={{ background: color }} />
                    <span className="capitalize text-ink-secondary">{cls}</span>
                  </div>
                ))}
              </div>
            </Panel>
          )}
        </div>

        <div className="space-y-4">
          {analyse.isPending ? (
            <Panel title="Characterising"><LoadingBlock label="Computing physicochemical properties…" /></Panel>
          ) : analyse.isError ? (
            <Alert tone="error" title="Protein analysis failed">{(analyse.error as Error).message}</Alert>
          ) : properties ? (
            <>
              <Panel
                title="Physicochemical properties"
                subtitle={`${properties.length} residues · from ${analyse.data?.origin}`}
                icon={<Sigma className="h-3.5 w-3.5" />}
                actions={<Badge tone="teal">Biopython cross-checked</Badge>}
              >
                <StatGrid cols={4}>
                  <Stat label="Molecular weight" value={`${(properties.molecular_weight_da / 1000).toFixed(2)} kDa`} tone="cyan" hint={`${properties.molecular_weight_da.toFixed(1)} Da`} />
                  <Stat label="Isoelectric point" value={properties.isoelectric_point.toFixed(2)} tone="violet" hint="theoretical pI" />
                  <Stat label="GRAVY" value={properties.gravy.toFixed(3)} tone={properties.gravy > 0 ? 'amber' : 'teal'} hint={properties.gravy > 0 ? 'hydrophobic' : 'hydrophilic'} />
                  <Stat label="Instability index" value={properties.instability_index.toFixed(2)} tone={properties.instability_index > 40 ? 'amber' : 'teal'} hint={properties.instability_index > 40 ? 'predicted unstable' : 'predicted stable'} />
                </StatGrid>
                <div className="mt-2.5">
                  <StatGrid cols={4}>
                    <Stat label="Aromaticity" value={properties.aromaticity.toFixed(4)} />
                    <Stat label="Aliphatic index" value={properties.aliphatic_index.toFixed(2)} />
                    <Stat label="Net charge (pH 7.4)" value={properties.charged_composition.net_charge_ph7_4.toFixed(2)} tone={properties.charged_composition.net_charge_ph7_4 >= 0 ? 'cyan' : 'amber'} />
                    <Stat label="Monoisotopic mass" value={`${properties.monoisotopic_mass_da.toFixed(1)} Da`} />
                  </StatGrid>
                </div>
                {properties.non_standard_residues && Object.keys(properties.non_standard_residues).length > 0 && (
                  <div className="mt-2.5">
                    <Alert tone="warning" title="Non-standard residues excluded">
                      {Object.entries(properties.non_standard_residues).map(([residue, count]) => `${residue}×${count}`).join(', ')}
                    </Alert>
                  </div>
                )}
              </Panel>

              <div className="grid gap-4 lg:grid-cols-2">
                <Panel title="Hydropathy profile" subtitle={`Kyte–Doolittle, window ${window}`} icon={<Waves className="h-3.5 w-3.5" />}>
                  {hydropathy.length > 0 ? (
                    <Plot
                      height={220}
                      data={[
                        {
                          type: 'scatter',
                          mode: 'lines',
                          x: hydropathy.map((_, index) => index + 1),
                          y: hydropathy,
                          line: { color: COLORS.teal, width: 1.6 },
                          fill: 'tonexty',
                          fillcolor: 'rgba(45,212,191,0.08)',
                          hovertemplate: 'residue %{x}<br>hydropathy %{y:.3f}<extra></extra>',
                        },
                      ]}
                      layout={{
                        margin: { l: 46, r: 14, t: 12, b: 36 },
                        shapes: [
                          { type: 'line', x0: 0, x1: 1, xref: 'paper', y0: 0, y1: 0, line: { color: 'rgba(148,163,184,0.35)', width: 1 } },
                          { type: 'rect', x0: 0, x1: 1, xref: 'paper', y0: 1.6, y1: 2.4, fillcolor: 'rgba(251,191,36,0.07)', line: { width: 0 } },
                        ],
                        xaxis: { title: { text: 'residue position', font: { size: 10 } } },
                        yaxis: { title: { text: 'hydropathy', font: { size: 10 } } },
                      }}
                    />
                  ) : (
                    <p className="py-8 text-center text-2xs text-ink-muted">Protein too short for a wet-window profile.</p>
                  )}
                  <p className="mt-1 text-2xs text-ink-muted">Shaded band indicates the conventional membrane-spanning threshold (Kyte–Doolittle &gt; 1.6).</p>
                </Panel>

                <Panel title="Amino-acid composition" subtitle="Frequency by residue class">
                  <Plot
                    height={220}
                    data={[
                      {
                        type: 'bar',
                        x: Object.keys(properties.composition).sort(),
                        y: Object.keys(properties.composition).sort().map((aa) => properties.frequency[aa] * 100),
                        marker: {
                          color: Object.keys(properties.composition).sort().map((aa) => AA_COLORS[AA_CLASS[aa] ?? 'special']),
                          line: { width: 0 },
                        },
                        hovertemplate: '%{x}: %{y:.2f}%<extra></extra>',
                      },
                    ]}
                    layout={{ margin: { l: 44, r: 14, t: 12, b: 34 }, yaxis: { title: { text: 'frequency (%)', font: { size: 10 } } } }}
                  />
                </Panel>
              </div>

              <Panel title="Residue classes & secondary-structure propensity" icon={<Atom className="h-3.5 w-3.5" />}>
                <div className="grid gap-3 sm:grid-cols-2">
                  <div className="space-y-1.5">
                    {Object.entries(properties.residue_classes).map(([cls, fraction]) => (
                      <div key={cls} className="flex items-center gap-2">
                        <span className="w-24 text-2xs capitalize text-ink-secondary">{cls}</span>
                        <div className="h-1.5 flex-1 overflow-hidden rounded-full bg-surface">
                          <div className="h-full rounded-full bg-cyan/70" style={{ width: `${Number(fraction) * 100}%` }} />
                        </div>
                        <span className="w-12 text-right font-mono text-2xs text-ink-primary">{(Number(fraction) * 100).toFixed(1)}%</span>
                      </div>
                    ))}
                  </div>
                  <div className="space-y-1.5">
                    {Object.entries(properties.secondary_structure_propensity).map(([ss, value]) => (
                      <div key={ss} className="flex items-center gap-2">
                        <span className="w-24 text-2xs capitalize text-ink-secondary">{ss}</span>
                        <div className="h-1.5 flex-1 overflow-hidden rounded-full bg-surface">
                          <div className="h-full rounded-full bg-violet/70" style={{ width: `${Math.min(100, Number(value) * 100)}%` }} />
                        </div>
                        <span className="w-12 text-right font-mono text-2xs text-ink-primary">{Number(value).toFixed(3)}</span>
                      </div>
                    ))}
                    <p className="pt-1 text-2xs text-ink-muted">Normalised propensity scores, not a structure prediction.</p>
                  </div>
                </div>
              </Panel>

              <Panel title="3D structure" subtitle="Provenance-labelled viewer" icon={<Box className="h-3.5 w-3.5" />}>
                {structureMessage && (
                  <div className="mb-2.5">
                    <Alert tone="info">{structureMessage}</Alert>
                  </div>
                )}
                <MolecularViewer structure={structure} />
                {lookup.data && lookup.data.candidates.length > 1 && (
                  <div className="mt-2.5">
                    <div className="mb-1.5 text-2xs font-semibold uppercase tracking-wider text-ink-muted">
                      {lookup.data.candidates.length} candidate structures
                    </div>
                    <div className="space-y-1">
                      {lookup.data.candidates.slice(0, 6).map((candidate) => (
                        <button
                          key={candidate.pdb_id}
                          type="button"
                          onClick={() => void loadCandidate(candidate)}
                          className={clsx(
                            'flex w-full items-center justify-between gap-2 rounded-md border px-2.5 py-2 text-left text-2xs transition-colors',
                            structure?.pdbId === candidate.pdb_id ? 'border-cyan/40 bg-cyan/[0.07]' : 'border-line bg-surface/40 hover:border-line-strong',
                          )}
                        >
                          <span className="min-w-0">
                            <span className="font-mono text-cyan">{candidate.pdb_id}</span>
                            <span className="ml-2 truncate text-ink-secondary">{candidate.title}</span>
                          </span>
                          <span className="shrink-0 text-ink-muted">
                            {candidate.resolution != null ? `${candidate.resolution} Å` : candidate.method}
                          </span>
                        </button>
                      ))}
                    </div>
                  </div>
                )}
              </Panel>

              <Panel title="Cross-validation & limitations">
                <div className="space-y-2">
                  <div className="rounded-md border border-line bg-surface/40 p-2.5">
                    <div className="mb-1.5 text-2xs font-semibold text-ink-primary">Biopython comparison</div>
                    <div className="grid gap-x-4 gap-y-1 font-mono text-2xs sm:grid-cols-2">
                      {Object.entries(properties.biopython_validation.absolute_difference).map(([key, value]) => (
                        <div key={key} className="flex justify-between gap-2">
                          <span className="text-ink-muted">{key}</span>
                          <span className="text-ink-secondary">Δ {Number(value).toExponential(2)}</span>
                        </div>
                      ))}
                    </div>
                  </div>
                  <div className="space-y-1 text-2xs leading-relaxed text-ink-secondary">
                    {properties.notes.map((note, index) => (
                      <p key={index}>· {note}</p>
                    ))}
                  </div>
                  <Disclaimer>{analyse.data?.protein.disclaimer}</Disclaimer>
                </div>
              </Panel>
            </>
          ) : (
            <Panel>
              <EmptyState
                icon={<Atom className="h-5 w-5" />}
                title="No protein characterised"
                description="Paste a protein sequence, or characterise the longest ORF of the loaded nucleotide sequence."
              />
            </Panel>
          )}
        </div>
      </div>
    </div>
  )
}
