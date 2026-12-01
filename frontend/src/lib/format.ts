/** Formatting helpers shared across the workspace. */

export function formatNumber(value: number | null | undefined, digits = 2): string {
  if (value === null || value === undefined || Number.isNaN(value)) return '—'
  if (!Number.isFinite(value)) return '—'
  const abs = Math.abs(value)
  if (abs !== 0 && (abs >= 1e6 || abs < 1e-3)) {
    return value.toExponential(2)
  }
  return value.toLocaleString('en-US', {
    minimumFractionDigits: 0,
    maximumFractionDigits: digits,
  })
}

export function formatInteger(value: number | null | undefined): string {
  if (value === null || value === undefined || Number.isNaN(value)) return '—'
  return Math.round(value).toLocaleString('en-US')
}

export function formatPercent(value: number | null | undefined, digits = 1): string {
  if (value === null || value === undefined || Number.isNaN(value)) return '—'
  return `${value.toFixed(digits)}%`
}

export function formatMass(daltons: number | null | undefined): string {
  if (daltons === null || daltons === undefined) return '—'
  if (daltons >= 1000) return `${(daltons / 1000).toFixed(3)} kDa`
  return `${daltons.toFixed(2)} Da`
}

export function formatDuration(ms: number | null | undefined): string {
  if (ms === null || ms === undefined) return '—'
  if (ms < 1000) return `${Math.round(ms)} ms`
  if (ms < 60_000) return `${(ms / 1000).toFixed(2)} s`
  return `${Math.floor(ms / 60_000)} m ${Math.round((ms % 60_000) / 1000)} s`
}

export function formatBytes(bytes: number | null | undefined): string {
  if (!bytes) return '—'
  const units = ['B', 'KB', 'MB', 'GB']
  let value = bytes
  let unit = 0
  while (value >= 1024 && unit < units.length - 1) {
    value /= 1024
    unit += 1
  }
  return `${value.toFixed(value >= 10 || unit === 0 ? 0 : 1)} ${units[unit]}`
}

export function formatRelativeTime(timestamp: number | null | undefined): string {
  if (!timestamp) return 'not run'
  const seconds = Math.round((Date.now() - timestamp) / 1000)
  if (seconds < 5) return 'just now'
  if (seconds < 60) return `${seconds}s ago`
  const minutes = Math.round(seconds / 60)
  if (minutes < 60) return `${minutes}m ago`
  const hours = Math.round(minutes / 60)
  if (hours < 24) return `${hours}h ago`
  return `${Math.round(hours / 24)}d ago`
}

/** Group a sequence into codon-sized chunks with an optional offset. */
export function chunkSequence(sequence: string, size = 3, offset = 0): string[] {
  const slice = offset > 0 ? sequence.slice(offset) : sequence
  const chunks: string[] = []
  for (let i = 0; i < slice.length; i += size) {
    chunks.push(slice.slice(i, i + size))
  }
  return chunks
}

/** Split a sequence into fixed-width display lines. */
export function wrapSequence(sequence: string, width = 60): string[] {
  const lines: string[] = []
  for (let i = 0; i < sequence.length; i += width) {
    lines.push(sequence.slice(i, i + width))
  }
  return lines
}

export const CONSEQUENCE_LABELS: Record<string, { label: string; tone: 'amber' | 'violet' | 'cyan' | 'teal' | 'slate' }> = {
  missense: { label: 'Missense', tone: 'cyan' },
  synonymous: { label: 'Synonymous', tone: 'teal' },
  nonsense: { label: 'Nonsense', tone: 'amber' },
  start_loss: { label: 'Start lost', tone: 'amber' },
  stop_loss: { label: 'Stop lost', tone: 'amber' },
  frameshift: { label: 'Frameshift', tone: 'violet' },
  in_frame_insertion: { label: 'In-frame insertion', tone: 'cyan' },
  in_frame_deletion: { label: 'In-frame deletion', tone: 'cyan' },
  in_frame_delins: { label: 'In-frame delins', tone: 'cyan' },
  ambiguous: { label: 'Ambiguous', tone: 'slate' },
  non_coding: { label: 'Non-coding', tone: 'slate' },
  '5_prime_UTR': { label: "5′ UTR", tone: 'slate' },
  '3_prime_UTR': { label: "3′ UTR", tone: 'slate' },
}

export function consequenceStyle(consequence: string) {
  return CONSEQUENCE_LABELS[consequence] ?? { label: consequence.replace(/_/g, ' '), tone: 'slate' as const }
}

/** Colour a nucleotide for sequence rendering. */
export const BASE_COLORS: Record<string, string> = {
  A: '#38BDF8',
  C: '#2DD4BF',
  G: '#A78BFA',
  T: '#FBBF24',
  U: '#FBBF24',
  N: '#64748B',
}

export function baseColor(base: string): string {
  return BASE_COLORS[base.toUpperCase()] ?? '#64748B'
}
