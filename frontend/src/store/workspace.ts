/** Global workspace state: the active sequence shared by every module. */
import { create } from 'zustand'
import { persist } from 'zustand/middleware'
import type { ValidateResponse, ValidationDetail } from '../lib/api'

export interface WorkspaceState {
  sequence: string
  sequenceName: string
  molecule: 'DNA' | 'RNA' | 'protein'
  validation: ValidationDetail | null
  activeProjectId: string
  activeProjectName: string
  sidebarCollapsed: boolean
  // Provenance: where the sequence came from, used in reports.
  source: string

  setSequenceContext: (payload: {
    sequence: string
    sequenceName: string
    molecule: 'DNA' | 'RNA' | 'protein'
    validation: ValidateResponse | null
    source?: string
  }) => void
  setId: (value: string) => void
  setProject: (id: string, name: string) => void
  toggleSidebar: () => void
  reset: () => void
}

const DEMO = {
  sequence: '',
  sequenceName: 'no_sequence_loaded',
  molecule: 'DNA' as const,
  validation: null,
  activeProjectId: '',
  activeProjectName: '',
  sidebarCollapsed: false,
  source: 'input',
}

export const useWorkspace = create<WorkspaceState>()(
  persist(
    (set) => ({
      ...DEMO,

      setSequenceContext: ({ sequence, sequenceName, molecule, validation, source }) =>
        set((state) => ({
          sequence: sequence.replace(/\s/g, '').toUpperCase(),
          sequenceName: sequenceName || 'unnamed_sequence',
          molecule,
          // The validate response wraps the detail object.
          validation: validation ? (validation.validation as ValidationDetail) : null,
          source: source ?? state.source,
        })),

      setId: () => undefined,

      setProject: (id, name) => set({ activeProjectId: id, activeProjectName: name }),

      toggleSidebar: () => set((state) => ({ sidebarCollapsed: !state.sidebarCollapsed })),

      reset: () => set({ ...DEMO }),
    }),
    {
      name: 'qorvex-workspace',
      partialize: (state) => ({
        sequence: state.sequence,
        sequenceName: state.sequenceName,
        molecule: state.molecule,
        validation: state.validation,
        activeProjectId: state.activeProjectId,
        activeProjectName: state.activeProjectName,
        sidebarCollapsed: state.sidebarCollapsed,
        source: state.source,
      }),
    },
  ),
)
