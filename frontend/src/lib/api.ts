/**
 * Typed client for the QORVEX FastAPI backend.
 * Every interface here mirrors a response shape verified against the running API.
 */

const BASE = ''

export class QorvexApiError extends Error {
  status: number
  code: string
  details: Record<string, unknown>
  requestId?: string

  constructor(
    status: number,
    message: string,
    code = 'api_error',
    details: Record<string, unknown> = {},
    requestId?: string,
  ) {
    super(message)
    this.name = 'QorvexApiError'
    this.status = status
    this.code = code
    this.details = details
    this.requestId = requestId
  }
}

type Method = 'GET' | 'POST' | 'PATCH' | 'DELETE'

async function request<T>(method: Method, path: string, body?: unknown, timeoutMs = 180_000): Promise<T> {
  const controller = new AbortController()
  const timer = setTimeout(() => controller.abort(), timeoutMs)
  try {
    const response = await fetch(`${BASE}${path}`, {
      method,
      headers: body !== undefined ? { 'Content-Type': 'application/json' } : undefined,
      body: body !== undefined ? JSON.stringify(body) : undefined,
      signal: controller.signal,
    })
    const text = await response.text()
    const payload = text ? safeJson(text) : null
    if (!response.ok) {
      const envelope = payload?.error ?? {}
      throw new QorvexApiError(
        response.status,
        envelope.message ?? `Request failed with status ${response.status}`,
        envelope.code ?? 'http_error',
        envelope.details ?? {},
        response.headers.get('x-request-id') ?? undefined,
      )
    }
    return payload as T
  } catch (caught) {
    if (caught instanceof QorvexApiError) throw caught
    if (caught instanceof DOMException && caught.name === 'AbortError') {
      throw new QorvexApiError(408, 'The analysis exceeded the client timeout.', 'timeout')
    }
    throw new QorvexApiError(0, caught instanceof Error ? caught.message : 'Network error', 'network_error')
  } finally {
    clearTimeout(timer)
  }
}

function safeJson(text: string): any {
  try {
    return JSON.parse(text)
  } catch {
    return null
  }
}

/* ------------------------------------------------------------- validation */

export interface ValidationDetail {
  molecule_type: string
  is_valid: boolean
  length: number
  invalid_characters: Record<string, number>
  invalid_positions: number[]
  ambiguous_counts: Record<string, number>
  ambiguous_fraction: number
  lowercase_count: number
  n_run_count: number
  longest_n_run: number
  gc_content: number
  at_content: number
  warnings: string[]
  errors: string[]
}

export interface ValidatedRecord {
  id: string
  description: string
  length: number
  is_valid: boolean
  molecule_type: string
  gc_content: number
  warnings: string[]
  errors: string[]
  transformations: string[]
}

export interface ValidateResponse {
  records: ValidatedRecord[]
  validation: ValidationDetail
}

/* --------------------------------------------------------------- sequence */

export interface GCWindow {
  start: number
  end: number
  center: number
  gc: number | null
  gc_count: number
  at_count: number
  unambiguous: number
}

export interface SequenceAnalysis {
  length: number
  molecule_type: string
  counts: Record<string, number>
  composition: Record<string, number>
  gc_content: number
  at_content: number
  gc_skew: number
  at_skew: number
  entropy: {
    mononucleotide_bits: number
    dinucleotide_bits: number
    trinucleotide_bits: number
    mononucleotide_max_bits: number
    dinucleotide_max_bits: number
    trinucleotide_max_bits: number
  }
  complexity: {
    linguistic_complexity: number
    dust_mean: number
    dust_max: number
    low_complexity_fraction: number
  }
  dinucleotide_counts: Record<string, number>
  trinucleotide_counts: Record<string, number>
  gc_window: GCWindow[]
  reverse_complement: string
  transcript: string
}

export interface SequenceIntelligenceResponse {
  sequence_id: string
  length: number
  analysis: SequenceAnalysis
  parameters: { window: number; step: number | null }
  duration_ms: number
  disclaimer: string
}

/* ---------------------------------------------------------- transcription */

export interface RNAStructure {
  sequence: string
  structure: string
  dot_bracket: string
  pair_count: number
  paired_fraction: number
  mfe_proxy_kcal: number
  pairs: [number, number][]
  algorithm: string
  method_note: string
}

export interface TranscriptionResponse {
  sequence_id: string
  length: number
  dna: string
  mrna: string
  template_dna: string
  reverse_complement: string
  gc_content: number
  source_molecule: string
  mrna_composition: {
    length: number
    base_counts: Record<string, number>
    base_frequencies: Record<string, number>
    gc_content: number
    codons: number
    trailing_bases: number
  }
  rna_structure: RNAStructure | null
  parameters: { predict_structure: boolean }
  duration_ms: number
}

/* ------------------------------------------------------------ translation */

export interface TranslationFrame {
  frame: number
  strand: '+' | '-'
  frame_offset: number
  table_id: number
  dna_length: number
  protein: string
  raw_protein: string
  codons: number
  incomplete_codon: string
  has_start: boolean
  start_codon: string | null
  start_position: number | null
  has_terminal_stop: boolean
  stop_codon: string | null
  stop_position: number | null
  internal_stops: number[]
  ambiguous_codons: number
  status: string
  to_stop: boolean
  protein_length: number
  frame_label: string
}

export interface TranslationResponse {
  sequence_id: string
  length: number
  table_id: number
  frames: TranslationFrame[]
  mrna: string
  parameters: { table_id: number; frames: number[]; trim_stop: boolean; orf_mode: boolean }
  duration_ms: number
  disclaimer: string
}

/* ------------------------------------------------------------------- ORFs */

export interface ORF {
  strand: '+' | '-'
  frame: number
  start: number
  end: number
  five_prime: number
  three_prime: number
  length_nt: number
  coding_length_nt: number
  start_codon: string | null
  stop_codon: string | null
  orf_type: 'complete' | 'partial_5prime' | 'partial_3prime' | 'internal_no_start'
  is_complete: boolean
  has_start: boolean
  has_stop: boolean
  protein: string
  protein_length: number
  protein_incomplete: boolean
  nucleotide_sequence: string
  gc_content: number
  ambiguous_bases: number
  is_nested: boolean
  nested_in_frame: boolean
  codon_index_start: number
  codon_index_end: number
  upstream_extension_nt: number
  overlaps: string[]
  max_overlap_fraction: number
  contained_in: string[]
  score_components: Record<string, number>
  score: number
  orf_id: string
  rank: number
  parent_orf_id: string | null
  nested_count: number
  score_rationale: string
}

export interface ORFResponse {
  sequence_id: string
  sequence_length: number
  orfs: ORF[]
  summary: {
    total_orfs: number
    total_detected: number
    truncated: boolean
    by_type: Record<string, number>
    by_frame: Record<string, number>
    by_strand: Record<string, number>
    longest_nt: number
    complete_count: number
    parameters?: Record<string, unknown>
  }
  parameters: Record<string, unknown>
  duration_ms: number
  disclaimer: string
}

/* ---------------------------------------------------------------- protein */

export interface ProteinProperties {
  length: number
  sequence: string
  original_sequence: string
  non_standard_residues: Record<string, number>
  composition: Record<string, number>
  frequency: Record<string, number>
  molecular_weight_da: number
  monoisotopic_mass_da: number
  isoelectric_point: number
  instability_index: number
  instability_interpretation: string
  gravy: number
  aromaticity: number
  aliphatic_index: number
  extinction_coefficient: {
    reduced_m_per_cm: number
    oxidized_m_per_cm: number
    tryptophan: number
    tyrosine: number
    cysteine: number
    disulfide_pairs_max: number
  }
  charged_composition: {
    negative_residues: number
    positive_residues: number
    histidine_residues: number
    charged_fraction: number
    net_charge_ph7_4: number
    net_charge_ph7_0: number
  }
  residue_classes: Record<string, number>
  secondary_structure_propensity: { helix: number; turn: number; sheet: number }
  hydropathy_profile: number[]
  hydropathy_window: number
  notes: string[]
  biopython_validation: {
    reference: string
    absolute_difference: Record<string, number>
    max_relative_difference: Record<string, number>
  }
}

export interface ProteinResponse {
  protein: ProteinProperties
  parameters: { validate_with_biopython: boolean }
  duration_ms: number
  disclaimer: string
}

/* --------------------------------------------------------------- variants */

export interface VariantRecord {
  variant_id: string
  variant_type: 'snv' | 'insertion' | 'deletion' | 'mnv' | 'delins'
  position: number
  ref: string
  alt: string
  length: number
  display_position: string
  hgvs_genomic: string
  ref_protein: string | null
  alt_protein: string | null
  consequence: string
  location: string
  notes: string[]
}

export interface VariantResponse {
  reference_length: number
  alternate_length: number
  alignment: {
    columns: number
    ref_length: number
    alt_length: number
    method: string
    anchors: number
    block_replacements: number
    warnings: string[]
    ref_aligned: string
    alt_aligned: string
  }
  identity: number
  variants: VariantRecord[]
  summary: {
    total_variants: number
    by_type: Record<string, number>
    by_consequence: Record<string, number>
    snv_count: number
    insertion_count: number
    deletion_count: number
    mnv_count: number
    delins_count: number
  }
  coding_context: Record<string, any> | null
  protein: {
    reference: string | null
    alternate: string | null
    reference_length: number
    alternate_length: number
  }
  notes: string[]
  disclaimer: string
  display_columns: number
  parameters: Record<string, any>
  duration_ms: number
}

/* ------------------------------------------------------------- structures */

export interface StructureCandidate {
  pdb_id: string
  title: string
  method: string
  resolution: number | null
  organism: string | null
  deposited: string | null
  url: string
  matched_on: string
  chain: string | null
  ligand: string | null
}

export interface StructureLookupResponse {
  status: 'found' | 'not_found' | 'error'
  candidates: StructureCandidate[]
  message: string
  searched_identifiers: string[]
  limitations: string[]
  duration_ms: number
  disclaimer: string
}

export interface StructureFileResponse {
  pdb_id: string
  format: string
  content: string
  size_bytes: number
  source: string
  license: string
  label: string
  title?: string
  method?: string
  resolution?: number | null
  organism?: string
  chain?: string | null
}

export interface StructureUploadResponse {
  valid: boolean
  format: string | null
  errors: string[]
  content?: string
  atom_records: number
  size_bytes: number
  label: string
  disclaimer: string
}

/* ----------------------------------------------------------- genetic code */

export interface GeneticCode {
  table_id: number
  names: string[]
  description: string
  stop_codons: string[]
  start_codons: string[]
  is_standard: boolean
}

/* --------------------------------------------------------- machine learn. */

export interface MLPrediction {
  index: number
  length: number
  probability_coding: number
  prediction: string
  confidence: number
  model?: string
  /** True when the sequence length falls outside the training range. */
  out_of_domain?: boolean
  domain_note?: string | null
  base_value?: number
  explainer?: string
  explanation_caveat?: string
  top_features?: { feature: string; shap: number; value: number }[]
}

export interface AuditDistribution {
  min: number
  q1: number
  median: number
  q3: number
  max: number
}

export interface EvaluationAudit {
  generated_at: string
  records: number
  feature_schema_version: string
  question: string
  probe: {
    name: string
    definition: string
    coding: AuditDistribution
    non_coding: AuditDistribution
    max_non_coding: number | null
    min_coding: number | null
    separation_gap: number | null
    perfectly_separable: boolean
  }
  trivial_baseline: { rule: string; accuracy: number; note: string }
  length_balance: {
    coding: AuditDistribution
    non_coding: AuditDistribution
    relative_median_difference: number
    note: string
  }
  interpretation: { verdict: string; explanation: string; consequences: string[] }
  fragment_stress_test: {
    available: boolean
    message?: string
    window_nt?: number
    fragments?: number
    pr_auc?: number
    roc_auc?: number
    f1?: number
    mcc?: number
    accuracy?: number
    caveat?: string
  }
}

/** Contamination-free re-evaluation of the fragment stress test. */
export interface FragmentHoldout {
  n: number
  positives: number
  window_nt: number
  metrics: {
    accuracy: number
    balanced_accuracy: number
    precision: number
    recall: number
    specificity: number
    f1: number
    mcc: number
    roc_auc: number
    pr_auc: number
    brier_score: number
  }
  comparison?: {
    contaminated_all_120_records: { n: number; roc_auc: number; pr_auc: number; f1: number; mcc: number }
    heldout_24_records: { n: number; roc_auc: number; pr_auc: number; f1: number; mcc: number }
  }
  delta_roc_auc?: number
  interpretation?: string
}

export interface MLPredictResponse {
  predictions: MLPrediction[]
  model: string
  feature_schema_version: string
  probability_threshold: number
  disclaimer: string
}

export interface ModelMetrics {
  accuracy?: number
  precision?: number
  recall?: number
  f1?: number
  roc_auc?: number
  pr_auc?: number
  mcc?: number
  brier?: number
  log_loss?: number
  specificity?: number
  confusion_matrix?: { tn: number; fp: number; fn: number; tp: number }
  n?: number
  threshold?: number
  [key: string]: any
}

export interface MLStatusResponse {
  available: boolean
  message?: string
  artifacts_dir?: string
  expected_feature_schema_version?: string
  selected_model?: string
  ranking?: string[]
  selection_criterion?: string
  n_features?: number
  feature_schema_version?: string
  trained_at?: string
  dataset_records?: number
  dataset_class_counts?: Record<string, number>
  dataset_class_names?: Record<string, number>
  environments?: Record<string, string>
  seeds?: Record<string, number>
  balancing?: Record<string, any>
  split_summary?: Record<string, any>
  training_domain?: {
    length_min: number
    length_max: number
    length_median: number
    length_p05: number
    length_p95: number
    note: string
  }
  evaluation_audit?: EvaluationAudit
  fragment_holdout?: FragmentHoldout | null
  selected_model_metrics?: {
    train?: ModelMetrics
    validation?: ModelMetrics
    test?: ModelMetrics
    cross_validation?: { folds: number; strategy: string; per_fold: ModelMetrics[]; mean: Record<string, number>; std: Record<string, number> }
  }
  all_models?: Record<string, { validation: ModelMetrics; test: ModelMetrics; train_seconds: number; hyperparameters: Record<string, any> }>
  benchmark_available?: boolean
}

export interface BenchmarkResponse extends MLStatusResponse {
  models?: Record<
    string,
    {
      train: ModelMetrics
      validation: ModelMetrics
      test: ModelMetrics
      cross_validation?: { folds: number; strategy: string; per_fold: ModelMetrics[]; mean: Record<string, number>; std: Record<string, number> }
      train_seconds: number
      predict_seconds_per_call?: number
      milliseconds_per_1000_rows?: number
      hyperparameters: Record<string, any>
    }
  >
  shap_global?: ShapResponse
  reproducibility?: Record<string, any>
}

export interface ShapResponse {
  available: boolean
  message?: string
  explainer?: string
  samples_explained?: number
  n_features?: number
  global_importance?: { feature: string; mean_abs_shap: number; mean_shap: number }[]
  summary?: { feature: string; shap: number[]; value: number[] }[]
  per_sample?: { index: number; base_value: number; contributions: { feature: string; shap: number; value: number }[] }[]
  interaction_summary?: { top_feature: string | null; top_feature_share: number | null }
  caveat?: string
}

/* ---------------------------------------------------------------- reports */

export interface ReportReference {
  index: number
  formatted: string
  verification: string
}

export interface ReportResponse {
  path: string
  title: string
  size_bytes: number
  figures: { number: number; caption: string }[]
  keywords: string[]
  generated_at: string
  sections: string[]
  references: ReportReference[]
  filename: string
  duration_ms: number
  download_url: string
  warnings: string[]
}

export interface ExportResponse {
  files: Record<string, string>
  downloads: Record<string, string>
  export_directory: string
  duration_ms: number
  disclaimer: string
}

export interface ReferenceListResponse {
  count: number
  verified: number
  flagged_for_review: number
  references: {
    index: number
    key: string
    formatted: string
    authors: string
    title: string
    journal: string
    year: number | string
    volume?: string
    pages?: string
    doi?: string
    url?: string
    verification: string
    note?: string
  }[]
}

/* --------------------------------------------------------------- projects */

export interface Project {
  id: string
  name: string
  description: string
  created_at: string
  updated_at: string
  metadata: Record<string, unknown>
  sequence_count: number
  analysis_count: number
}

export interface StoredSequence {
  id: string
  project_id: string
  name: string
  sequence: string
  molecule: string
  length: number
  gc_content: number | null
  created_at: string
}

export interface AnalysisSummary {
  id: string
  project_id: string
  sequence_id: string | null
  analysis_type: string
  created_at: string
  summary: Record<string, unknown>
}

/* ----------------------------------------------------------------- system */

export interface HealthResponse {
  status: 'ok' | 'degraded'
  version: string
  uptime_seconds: number
  checks: Record<string, { ok: boolean; [key: string]: any }>
}

export interface SystemStatus {
  version: string
  uptime_seconds: number
  storage: {
    projects: number
    sequences: number
    analyses: number
    artifacts: number
    uploads: number
    analyses_by_type: Record<string, number>
    schema_version: number
    database_path?: string
  }
  model: { available: boolean }
  system: { cpu_count: number; memory_total_mb: number; memory_used_mb: number; memory_percent: number }
  features: { n_features: number; schema_version: string }
}

export interface DatasetMetadata {
  available: boolean
  message?: string
  organism?: string
  assembly?: string
  coding_records?: number
  non_coding_records?: number
  per_class_counts?: Record<string, number>
  rejection_reasons?: Record<string, number>
  limitations?: string[]
  label_definition?: string
  started_at?: string
  finished_at?: string
  duration_seconds?: number
  quality?: Record<string, any>
}

export interface BuildInfo {
  name: string
  version: string
  python: string
  platform: string
  feature_schema_version: string
  n_features: number
}

/* -------------------------------------------------------------- endpoints */

export const api = {
  system: {
    health: () => request<HealthResponse>('GET', '/api/system/health'),
    status: () => request<SystemStatus>('GET', '/api/system/status'),
    version: () => request<BuildInfo>('GET', '/api/system/version'),
    dataset: () => request<DatasetMetadata>('GET', '/api/system/dataset'),
  },

  analysis: {
    validate: (sequence: string, molecule = 'auto') =>
      request<ValidateResponse>('POST', '/api/analysis/validate', { sequence, molecule }),

    sequence: (sequence: string, window = 100, step?: number, molecule = 'auto') =>
      request<SequenceIntelligenceResponse>('POST', '/api/analysis/sequence', {
        sequence,
        window,
        step: step ?? null,
        molecule,
      }),

    transcription: (sequence: string, predictStructure = true) =>
      request<TranscriptionResponse>('POST', '/api/analysis/transcription', {
        sequence,
        predict_structure: predictStructure,
      }),

    translation: (sequence: string, tableId = 1, frames?: number[], orfMode = false, trimStop = true) =>
      request<TranslationResponse>('POST', '/api/analysis/translation', {
        sequence,
        table_id: tableId,
        frames: frames ?? null,
        orf_mode: orfMode,
        trim_stop: trimStop,
      }),

    orfs: (payload: {
      sequence: string
      min_length_nt?: number
      table_id?: number
      start_codons?: 'atg' | 'table'
      include_partial?: boolean
      include_nested?: boolean
      max_orfs?: number
      strands?: ('+' | '-')[]
    }) => request<ORFResponse>('POST', '/api/analysis/orfs', payload),

    protein: (sequence: string) => request<ProteinResponse>('POST', '/api/analysis/protein', { sequence }),

    variants: (payload: {
      reference: string
      alternate: string
      cds_start?: number | null
      cds_end?: number | null
      strand?: '+' | '-'
      table_id?: number
      auto_detect_cds?: boolean
    }) => request<VariantResponse>('POST', '/api/analysis/variants', payload),

    geneticCodes: () => request<{ count: number; codes: GeneticCode[] }>('GET', '/api/analysis/genetic-codes'),

    lookupStructures: (sequence: string, header = '', pdbId = '') =>
      request<StructureLookupResponse>('POST', '/api/analysis/structures/lookup', {
        sequence,
        header,
        pdb_id: pdbId,
      }),

    downloadStructure: (pdbId: string) =>
      request<StructureFileResponse>('GET', `/api/analysis/structures/download/${encodeURIComponent(pdbId)}`),

    uploadStructure: async (file: File) => {
      const form = new FormData()
      form.append('file', file)
      const response = await fetch(`${BASE}/api/analysis/structures/upload`, { method: 'POST', body: form })
      const payload = await response.json()
      if (!response.ok) {
        throw new QorvexApiError(
          response.status,
          payload?.error?.message ?? 'Upload failed',
          payload?.error?.code,
        )
      }
      return payload as StructureUploadResponse
    },
  },

  ml: {
    status: () => request<MLStatusResponse>('GET', '/api/ml/status'),
    benchmark: () => request<BenchmarkResponse>('GET', '/api/ml/benchmark'),
    shap: () => request<ShapResponse>('GET', '/api/ml/shap'),
    predict: (sequence: string, explain = true) =>
      request<MLPredictResponse>('POST', '/api/ml/predict', { sequence, explain }),
    features: (sequence: string) =>
      request<{ features: Record<string, number>; n_features: number; feature_schema_version: string }>(
        'POST',
        '/api/ml/features',
        { sequence, explain: false },
      ),
  },

  reports: {
    generate: (payload: { sequence: string; title?: string; include_ml?: boolean; molecule?: string }) =>
      request<ReportResponse>('POST', '/api/reports/generate', payload, 300_000),
    export: (sequence: string) => request<ExportResponse>('POST', '/api/reports/export', { sequence }, 300_000),
    references: () => request<ReferenceListResponse>('GET', '/api/reports/references'),
    downloadUrl: (filename: string) => `${BASE}/api/reports/download/${encodeURIComponent(filename)}`,
  },

  projects: {
    list: () => request<{ projects: Project[] }>('GET', '/api/projects'),
    create: (name: string, description = '') => request<Project>('POST', '/api/projects', { name, description }),
    get: (id: string) => request<Project>('GET', `/api/projects/${id}`),
    update: (id: string, payload: { name?: string; description?: string }) =>
      request<Project>('PATCH', `/api/projects/${id}`, payload),
    remove: (id: string) => request<void>('DELETE', `/api/projects/${id}`),
    sequences: (id: string) => request<{ sequences: StoredSequence[] }>('GET', `/api/projects/${id}/sequences`),
    addSequences: (id: string, sequence: string) =>
      request<{ added: number; sequences: StoredSequence[] }>('POST', `/api/projects/${id}/sequences`, { sequence }),
    deleteSequence: (projectId: string, sequenceId: string) =>
      request<void>('DELETE', `/api/projects/${projectId}/sequences/${sequenceId}`),
    analyses: (id: string) => request<{ analyses: AnalysisSummary[] }>('GET', `/api/projects/${id}/analyses`),
  },
}
