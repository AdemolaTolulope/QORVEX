/**
 * Interactive 3D molecular viewer built on 3Dmol.js.
 *
 * Scientific integrity rules enforced here:
 *  - the viewer never renders a structure unless coordinates were explicitly
 *    supplied (uploaded or downloaded from a named PDB entry);
 *  - the provenance label (experimental / predicted / uploaded / illustrative)
 *    is always displayed together with the structure;
 *  - when no structure is available, the component explains why instead of
 *    showing an unrelated protein.
 */
import { useEffect, useRef, useState } from 'react'
import $3Dmol from '3dmol'
import { Box, Circle, Layers, RotateCw, Sparkles, Square } from 'lucide-react'
import { clsx } from 'clsx'
import type { PhysicalStructure, StructureLabel } from '../types/structure'

export type StructurePayload = PhysicalStructure

const LABEL_CONFIG: Record<StructureLabel, { text: string; tone: string; description: string }> = {
  experimental: {
    text: 'Experimental',
    tone: 'border-teal/40 bg-teal/10 text-teal',
    description: 'Experimentally determined coordinates retrieved from the RCSB Protein Data Bank.',
  },
  predicted: {
    text: 'Predicted',
    tone: 'border-violet/40 bg-violet/10 text-violet',
    description: 'Computationally predicted coordinates. Not experimentally validated.',
  },
  uploaded: {
    text: 'Uploaded',
    tone: 'border-cyan/40 bg-cyan/10 text-cyan',
    description: 'Coordinates supplied by the user for this session.',
  },
  illustrative: {
    text: 'Illustrative',
    tone: 'border-amber/40 bg-amber/10 text-amber',
    description: 'Illustrative geometry only. Does not represent the submitted sequence.',
  },
}

type Representation = 'cartoon' | 'stick' | 'surface' | 'line' | 'sphere'

const REPRESENTATIONS: { id: Representation; label: string; icon: typeof Box }[] = [
  { id: 'cartoon', label: 'Cartoon', icon: Layers },
  { id: 'stick', label: 'Stick', icon: Box },
  { id: 'surface', label: 'Surface', icon: Circle },
  { id: 'line', label: 'Line', icon: Square },
  { id: 'sphere', label: 'Sphere', icon: Sparkles },
]

const COLOR_SCHEMES = [
  { id: 'chain', label: 'Chain' },
  { id: 'secondary', label: 'Secondary structure' },
  { id: 'residue', label: 'Residue properties' },
  { id: 'spectrum', label: 'Spectrum' },
] as const

export function MolecularViewer({
  structure,
  height = 420,
  highlightResidues = [],
  showControls = true,
}: {
  structure: StructurePayload | null
  height?: number
  highlightResidues?: number[]
  showControls?: boolean
}) {
  const containerRef = useRef<HTMLDivElement>(null)
  const viewerRef = useRef<any>(null)
  const [representation, setRepresentation] = useState<Representation>('cartoon')
  const [colorScheme, setColorScheme] = useState<(typeof COLOR_SCHEMES)[number]['id']>('secondary')
  const [spinning, setSpinning] = useState(true)
  const [error, setError] = useState<string | null>(null)

  // Initialise the viewer once.
  useEffect(() => {
    if (!containerRef.current || viewerRef.current || !structure) return
    try {
      const viewer = $3Dmol.createViewer(containerRef.current, {
        backgroundColor: '#081220',
        antialias: true,
        cartoonQuality: 10,
      })
      viewerRef.current = viewer
      viewer.addModel(structure.data, structure.format === 'cif' ? 'cif' : 'pdb')
      viewer.setStyle({}, { cartoon: { color: 'spectrum' } })
      viewer.zoomTo()
      viewer.render()
      viewer.spin('y', 0.8)
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : 'The molecule could not be rendered.')
    }
    return () => {
      if (viewerRef.current) {
        try {
          viewerRef.current.spin(false)
          viewerRef.current.clear()
        } catch {
          /* viewer already disposed */
        }
        viewerRef.current = null
      }
    }
  }, [structure])

  // Re-apply styles when representation, colour scheme or highlights change.
  useEffect(() => {
    const viewer = viewerRef.current
    if (!viewer || !structure) return
    try {
      viewer.removeAllShapes()
      viewer.removeAllLabels()
      viewer.setStyle({}, {} as any)

      const colorSpec =
        colorScheme === 'chain'
          ? { colorscheme: 'chain' }
          : colorScheme === 'residue'
            ? { colorscheme: 'amino' }
            : colorScheme === 'spectrum'
              ? { color: 'spectrum' }
              : undefined

      const ssColors = { helix: '#38BDF8', sheet: '#A78BFA', coil: '#2DD4BF' }

      const applyStyle = (selection: any, style: any) => {
        viewer.setStyle(selection, style)
      }

      if (representation === 'cartoon') {
        applyStyle(
          {},
          {
            cartoon: colorSpec
              ? colorSpec
              : { colorscheme: ssColors as any },
          },
        )
        if (!colorSpec) {
          // Secondary-structure colouring via the built-in scheme.
          viewer.setStyle({}, { cartoon: { colorscheme: 'ssPyMOL' } })
        }
      } else if (representation === 'stick') {
        applyStyle({}, { stick: { radius: 0.16, ...(colorSpec ?? { colorscheme: 'greenCarbon' }) } })
      } else if (representation === 'line') {
        applyStyle({}, { line: { linewidth: 1.6, ...(colorSpec ?? {}) } })
      } else if (representation === 'sphere') {
        applyStyle({}, { sphere: { scale: 0.26, ...(colorSpec ?? {}) } })
      } else if (representation === 'surface') {
        applyStyle({}, { cartoon: { opacity: 0.35, color: '#1E4E68' } })
        viewer.addSurface($3Dmol.SurfaceType.VDW, {
          opacity: 0.82,
          color: '#38BDF8',
        })
      }

      // Highlight selected residues with halos and labels.
      if (highlightResidues.length) {
        for (const residue of highlightResidues.slice(0, 60)) {
          viewer.addStyle({ resi: residue }, { stick: { colorscheme: 'yellowCarbon', radius: 0.22 } })
          viewer.addLabel(String(residue), {
            position: { resi: residue },
            fontSize: 9,
            fontColor: '#FBBF24',
            backgroundColor: 'rgba(7,17,31,0.85)',
            backgroundOpacity: 0.85,
            borderThickness: 0,
          })
        }
      }
      viewer.render()
    } catch {
      /* style application is best-effort */
    }
  }, [representation, colorScheme, highlightResidues, structure])

  const toggleSpin = () => {
    const viewer = viewerRef.current
    if (!viewer) return
    if (spinning) viewer.spin(false)
    else viewer.spin('y', 0.8)
    setSpinning(!spinning)
  }

  if (!structure) {
    return (
      <div
        className="flex flex-col items-center justify-center rounded-lg border border-dashed border-line-strong bg-[#081220] px-6 text-center"
        style={{ height }}
      >
        <Box className="mb-3 h-7 w-7 text-ink-muted/60" />
        <p className="text-sm font-medium text-ink-secondary">No structure loaded</p>
        <p className="mt-1.5 max-w-sm text-xs leading-relaxed text-ink-muted">
          A protein sequence alone does not establish a validated three-dimensional structure. Search for a
          deposited experimental structure by identifier, or upload a PDB/mmCIF file you have permission to use.
        </p>
      </div>
    )
  }

  const label = LABEL_CONFIG[structure.label]

  return (
    <div className="overflow-hidden rounded-lg border border-line bg-[#081220]">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-line bg-[#0A1524]/80 px-3 py-2">
        <div className="flex min-w-0 flex-wrap items-center gap-2">
          <span className={clsx('qorvex-badge border', label.tone)} title={label.description}>
            {label.text}
          </span>
          {structure.pdbId && (
            <a
              href={`https://www.rcsb.org/structure/${structure.pdbId}`}
              target="_blank"
              rel="noreferrer"
              className="font-mono text-xs font-medium text-cyan hover:underline"
            >
              {structure.pdbId}
            </a>
          )}
          {structure.title && <span className="truncate text-2xs text-ink-muted">{structure.title}</span>}
        </div>
        <button
          type="button"
          onClick={toggleSpin}
          className={clsx('qorvex-btn-ghost !px-2 !py-1 text-2xs', spinning && 'text-cyan')}
          title={spinning ? 'Stop rotation' : 'Auto-rotate'}
        >
          <RotateCw className={clsx('h-3.5 w-3.5', spinning && 'animate-spin [animation-duration:4s]')} />
          {spinning ? 'Rotating' : 'Rotate'}
        </button>
      </div>

      <div className="relative" style={{ height }}>
        <div ref={containerRef} className="mol-container h-full w-full" />
        {error && (
          <div className="absolute inset-0 flex items-center justify-center bg-[#081220]/95 p-6 text-center">
            <p className="text-xs text-red-300">{error}</p>
          </div>
        )}
      </div>

      {showControls && (
        <div className="space-y-2 border-t border-line bg-[#0A1524]/60 px-3 py-2.5">
          <div className="flex flex-wrap items-center gap-1">
            <span className="mr-1 text-2xs uppercase tracking-wider text-ink-muted">Style</span>
            {REPRESENTATIONS.map(({ id, label: repLabel, icon: Icon }) => (
              <button
                key={id}
                type="button"
                onClick={() => setRepresentation(id)}
                className={clsx(
                  'inline-flex items-center gap-1 rounded px-2 py-1 text-2xs transition-colors',
                  representation === id
                    ? 'bg-cyan/15 text-cyan'
                    : 'text-ink-muted hover:bg-white/5 hover:text-ink-secondary',
                )}
              >
                <Icon className="h-3 w-3" />
                {repLabel}
              </button>
            ))}
          </div>
          <div className="flex flex-wrap items-center gap-1">
            <span className="mr-1 text-2xs uppercase tracking-wider text-ink-muted">Colour</span>
            {COLOR_SCHEMES.map(({ id, label: schemeLabel }) => (
              <button
                key={id}
                type="button"
                onClick={() => setColorScheme(id)}
                className={clsx(
                  'rounded px-2 py-1 text-2xs transition-colors',
                  colorScheme === id
                    ? 'bg-violet/15 text-violet'
                    : 'text-ink-muted hover:bg-white/5 hover:text-ink-secondary',
                )}
              >
                {schemeLabel}
              </button>
            ))}
          </div>
        </div>
      )}

      <div className="border-t border-line bg-[#0A1524]/40 px-3 py-2 text-2xs leading-relaxed text-ink-muted">
        <span className="text-ink-secondary">{label.description}</span>
        {structure.method && <span> Method: {structure.method}.</span>}
        {structure.resolution != null && <span> Resolution: {structure.resolution} Å.</span>}
        {structure.organism && <span> Organism: {structure.organism}.</span>}
        {structure.attribution && <span className="block mt-1">{structure.attribution}</span>}
      </div>
    </div>
  )
}
