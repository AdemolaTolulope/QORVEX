/** FASTA / raw sequence ingestion panel with live client-side validation. */
import { useMutation } from '@tanstack/react-query'
import { AlertTriangle, Check, Dna, FileUp, Loader2, Sparkles, Trash2, Upload, X } from 'lucide-react'
import { type ChangeEvent, type DragEvent, useRef, useState } from 'react'
import { api } from '../lib/api'
import { useWorkspace } from '../store/workspace'
import { Badge } from './ui'

const IUPAC_DNA = new Set('ACGTRYSWKMBDHVN-'.split(''))
const IUPAC_RNA = new Set('ACGURYSWKMBDHVN-'.split(''))

export const DEMO_SEQUENCE = {
  name: 'demo_construct_HBB_fragment',
  description: 'Human β-globin (HBB) coding region fragment with short UTR flanks.',
  sequence:
    'ATGGTGCATCTGACTCCTGAGGAGAAGTCTGCCGTTACTGCCCTGTGGGGCAAGGTGAACGTGGATGAAGTTGGTGGTGAGGCCCTGGGCAGGCTGCTGGTGGTCTACCCTTGGACCCAGAGGTTCTTTGAGTCCTTTGGGGATCTGTCCACTCCTGATGCTGTTATGGGCAACCCTAAGGTGAAGGCTCATGGCAAGAAAGTGCTCGGTGCCTTTAGTGATGGCCTGGCTCACCTGGACAACCTCAAGGGCACCTTTGCCACACTGAGTGAGCTGCACTGTGACAAGCTGCACGTGGATCCTGAGAACTTCAGGTGAGTCTATGGGACCCTTGATGTTTTCTTTCCCCTTCTTTTCTATGGTTAAGTTCATGTCATAGGAAGGGGAGAAGTAACAGGGTACAGTTTAGAATGGGAAACAGACGAATGATTGCATCAGTGTGGAAGTCTCAGGATCGTTTTAGTTTCTTTTATTTGCTGTTCATAACAATTGTTTTCTTTTGTTTAAT',
}
const DEMO_PROTEIN = 'MALWMRLLPLLALLALWGPDPAAAFVNQHLCGSHLVEALYLVCGERGFFYTPKTRREAEDLQVGQVELGGGPGAGSLQPLALEGSLQKRGIVEQCCTSICSLYQLENYCN'

export function SequenceInput({
  compact = false,
  onLoaded,
  allowProtein = false,
}: {
  compact?: boolean
  onLoaded?: () => void
  allowProtein?: boolean
}) {
  const { sequence, sequenceName, molecule, setSequenceContext, setId, reset } = useWorkspace()
  const [draft, setDraft] = useState('')
  const [name, setName] = useState('')
  const [dragging, setDragging] = useState(false)
  const [localError, setLocalError] = useState<string | null>(null)
  const inputRef = useRef<HTMLInputElement>(null)

  const validate = useMutation({
    mutationFn: () => api.analysis.validate(draft, allowProtein ? 'auto' : molecule),
    onSuccess: (result) => {
      const detail = result.validation
      const detected = detail.molecule_type
      setSequenceContext({
        sequence: draft,
        sequenceName: name.trim() || 'unnamed_sequence',
        molecule: detected === 'protein' ? 'protein' : detected === 'RNA' ? 'RNA' : 'DNA',
        validation: result,
      })
      setId('')
      onLoaded?.()
      setDraft('')
      setName('')
    },
  })

  const loadDemo = () => {
    setSequenceContext({
      sequence: DEMO_SEQUENCE.sequence,
      sequenceName: DEMO_SEQUENCE.name,
      molecule: 'DNA',
      validation: null,
    })
    setId('')
    onLoaded?.()
    setLocalError(null)
  }

  const handleFile = async (file: File) => {
    setLocalError(null)
    if (file.size > 5_000_000) {
      setLocalError('File exceeds the 5 MB limit.')
      return
    }
    const text = await file.text()
    const trimmed = text.trim()
    if (!trimmed) {
      setLocalError('The selected file is empty.')
      return
    }
    // Take the first FASTA record; strip headers, whitespace and digits.
    const lines = trimmed.split(/\r?\n/)
    const header = lines.find((line) => line.startsWith('>'))
    const body = lines
      .filter((line) => !line.startsWith('>') && !line.startsWith(';'))
      .join('')
      .replace(/[\s\d]/g, '')
      .toUpperCase()
    if (!body) {
      setLocalError('No sequence characters found in the file.')
      return
    }
    const alphabet = /U/.test(body) && !/T/.test(body) ? IUPAC_RNA : IUPAC_DNA
    const invalid = new Set([...body].filter((char) => !alphabet.has(char) && !(allowProtein && /[EFILPQZ]/.test(char))))
    if (invalid.size) {
      setLocalError(`Unrecognised characters: ${[...invalid].slice(0, 8).join(', ')}`)
      return
    }
    setDraft(body)
    setName(header ? header.replace(/^>\s*/, '').split(/\s+/)[0] : file.name.replace(/\.[^.]+$/, ''))
  }

  const onDrop = (event: DragEvent<HTMLDivElement>) => {
    event.preventDefault()
    setDragging(false)
    const file = event.dataTransfer.files?.[0]
    if (file) void handleFile(file)
  }

  const onPick = (event: ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0]
    if (file) void handleFile(file)
    event.target.value = ''
  }

  const draftLength = draft.replace(/[^A-Za-z]/g, '').length
  const currentLength = sequence.replace(/[^A-Za-z]/g, '').length

  return (
    <div className="space-y-3">
      {!compact && (
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <Dna className="h-4 w-4 text-cyan" />
            <h3 className="text-xs font-semibold uppercase tracking-wider text-ink-secondary">
              Sequence Input
            </h3>
          </div>
          <div className="flex items-center gap-1.5">
            <button type="button" onClick={loadDemo} className="qorvex-btn-ghost !px-2.5 !py-1.5 text-2xs">
              <Sparkles className="h-3.5 w-3.5 text-amber" />
              Load example
            </button>
            <button
              type="button"
              onClick={() => {
                reset()
                setDraft('')
                setName('')
                setLocalError(null)
              }}
              className="qorvex-btn-ghost !px-2.5 !py-1.5 text-2xs"
            >
              <Trash2 className="h-3.5 w-3.5" />
              Clear
            </button>
          </div>
        </div>
      )}

      <div
        onDragOver={(event) => {
          event.preventDefault()
          setDragging(true)
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={onDrop}
        className={`relative rounded-lg border border-dashed transition-colors ${
          dragging ? 'border-cyan/60 bg-cyan/[0.06]' : 'border-line-strong bg-[#081220]/60'
        }`}
      >
        <textarea
          value={draft}
          onChange={(event) => {
            setDraft(event.target.value)
            setLocalError(null)
          }}
          spellCheck={false}
          placeholder={
            allowProtein
              ? 'Paste a nucleotide or protein sequence, or drop a FASTA / PDB file…'
              : 'Paste a nucleotide sequence (A/C/G/T/U/N and IUPAC ambiguity codes) or drop a FASTA file…'
          }
          className="h-32 w-full resize-y bg-transparent p-3 font-mono text-[0.72rem] leading-relaxed text-ink-primary placeholder:text-ink-muted/60 focus:outline-none"
        />
        <div className="flex flex-wrap items-center justify-between gap-2 border-t border-line/70 px-3 py-2">
          <div className="flex items-center gap-2">
            <button type="button" onClick={() => inputRef.current?.click()} className="qorvex-btn-ghost !px-2 !py-1 text-2xs">
              <FileUp className="h-3.5 w-3.5" />
              Upload file
            </button>
            <input
              ref={inputRef}
              type="file"
              accept=".fa,.fasta,.fna,.fas,.seq,.txt,.pdb,.cif"
              onChange={onPick}
              className="hidden"
            />
            <span className="font-mono text-2xs text-ink-muted">
              {draftLength.toLocaleString()} {allowProtein ? 'residues' : 'nt'} pasted
            </span>
          </div>
          <div className="flex items-center gap-2">
            <input
              value={name}
              onChange={(event) => setName(event.target.value)}
              placeholder="sequence name"
              className="qorvex-input !w-36 !py-1 !text-2xs"
            />
            <button
              type="button"
              disabled={!draft.trim() || validate.isPending}
              onClick={() => validate.mutate()}
              className="qorvex-btn-primary !px-3 !py-1.5 text-2xs"
            >
              {validate.isPending ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Upload className="h-3.5 w-3.5" />}
              Validate
            </button>
          </div>
        </div>
      </div>

      {localError && (
        <div className="flex items-start gap-2 rounded-md border border-red-400/25 bg-red-400/[0.06] px-3 py-2 text-2xs text-red-300">
          <X className="mt-0.5 h-3.5 w-3.5 shrink-0" />
          {localError}
        </div>
      )}

      {validate.isError && (
        <div className="flex items-start gap-2 rounded-md border border-red-400/25 bg-red-400/[0.06] px-3 py-2 text-2xs text-red-300">
          <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0" />
          {(validate.error as Error).message}
        </div>
      )}

      {/* Currently loaded sequence */}
      <div className="rounded-lg border border-line bg-surface/40 px-3 py-2.5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex min-w-0 items-center gap-2">
            <Check className="h-3.5 w-3.5 shrink-0 text-teal" />
            <span className="truncate font-mono text-2xs text-ink-primary">{sequenceName}</span>
          </div>
          <div className="flex items-center gap-1.5">
            <Badge tone="cyan">{molecule}</Badge>
            <Badge tone="slate">{currentLength.toLocaleString()} {molecule === 'protein' ? 'aa' : 'nt'}</Badge>
          </div>
        </div>
        {sequenceName === DEMO_SEQUENCE.name && !compact && (
          <p className="mt-1.5 text-2xs leading-relaxed text-ink-muted">{DEMO_SEQUENCE.description}</p>
        )}
      </div>
    </div>
  )
}

export { DEMO_PROTEIN }
