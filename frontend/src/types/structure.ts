/** Structure payload accepted by the molecular viewer. */
export type StructureLabel = 'experimental' | 'predicted' | 'uploaded' | 'illustrative'

export interface PhysicalStructure {
  data: string
  format: 'pdb' | 'cif'
  pdbId?: string
  title?: string
  label: StructureLabel
  source?: string
  attribution?: string
  method?: string
  resolution?: number | null
  organism?: string
  deposited?: string
  evidence?: string
}
