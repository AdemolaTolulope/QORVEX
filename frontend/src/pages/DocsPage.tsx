/** Documentation: methods, algorithms, API reference, limitations, citation. */
import { useQuery } from '@tanstack/react-query'
import { BookOpen, Code2, Database, ExternalLink, Quote, ShieldAlert, Terminal, Workflow } from 'lucide-react'
import { useState } from 'react'
import { clsx } from 'clsx'
import { api } from '../lib/api'
import { Badge, Panel, SectionHeading } from '../components/ui'
import { BRAND } from '../lib/brand'

const SECTIONS = [
  { id: 'overview', label: 'Overview', icon: BookOpen },
  { id: 'methods', label: 'Methods', icon: Workflow },
  { id: 'ml', label: 'Machine learning', icon: Database },
  { id: 'api', label: 'API reference', icon: Code2 },
  { id: 'limitations', label: 'Limitations', icon: ShieldAlert },
  { id: 'citation', label: 'Citation', icon: Quote },
]

const API_ENDPOINTS = [
  ['GET', '/api/system/health', 'Service health with component-level status'],
  ['GET', '/api/system/status', 'Storage, model and host statistics'],
  ['GET', '/api/system/dataset', 'Acquisition report and dataset limitations'],
  ['POST', '/api/analysis/validate', 'IUPAC validation, molecule detection, ambiguity accounting'],
  ['POST', '/api/analysis/sequence', 'Composition, skew, GC windows, entropy, complexity'],
  ['POST', '/api/analysis/transcription', 'DNA→mRNA conversion and RNA structure heuristic'],
  ['POST', '/api/analysis/translation', 'Six-frame translation with genetic-code selection'],
  ['POST', '/api/analysis/orfs', 'Six-frame ORF detection with classification and scoring'],
  ['POST', '/api/analysis/protein', 'Physicochemical properties with Biopython cross-check'],
  ['POST', '/api/analysis/variants', 'Alignment-based variant calling and consequence classes'],
  ['GET', '/api/analysis/genetic-codes', 'NCBI translation tables'],
  ['POST', '/api/analysis/structures/lookup', 'Structure candidate discovery by identifier'],
  ['GET', '/api/analysis/structures/download/{pdb_id}', 'Experimental coordinates from RCSB'],
  ['POST', '/api/analysis/structures/upload', 'Validated coordinate upload'],
  ['POST', '/api/ml/predict', 'Coding-potential probability with attribution'],
  ['POST', '/api/ml/features', '131-dimension feature vector'],
  ['GET', '/api/ml/status', 'Model metadata, metrics, provenance'],
  ['GET', '/api/ml/benchmark', 'Full model comparison and curves'],
  ['GET', '/api/ml/shap', 'Global and per-instance SHAP values'],
  ['POST', '/api/reports/generate', 'Deterministic IMRaD PDF report'],
  ['POST', '/api/reports/export', 'CSV/FASTA/ZIP export bundle'],
  ['GET', '/api/reports/references', 'Reference library with verification status'],
  ['GET', '/api/reports/download/{filename}', 'Artifact download'],
] as const

export default function DocsPage() {
  const [section, setSection] = useState('overview')
  const version = useQuery({ queryKey: ['build-info'], queryFn: api.system.version })
  const status = useQuery({ queryKey: ['system-status'], queryFn: api.system.status })

  return (
    <div className="space-y-4">
      <SectionHeading
        index="MODULE 09"
        title="Documentation"
        description="Methods, algorithms, API surface, reproducibility instructions and the limitations this software states explicitly."
      />

      <div className="grid gap-4 lg:grid-cols-[220px_minmax(0,1fr)]">
        <nav className="space-y-0.5 self-start rounded-lg border border-line bg-surface/40 p-2 lg:sticky lg:top-20">
          {SECTIONS.map(({ id, label, icon: Icon }) => (
            <button
              key={id}
              type="button"
              onClick={() => setSection(id)}
              className={clsx(
                'flex w-full items-center gap-2 rounded-md px-2.5 py-2 text-left text-xs transition-colors',
                section === id ? 'bg-cyan/10 font-medium text-cyan' : 'text-ink-secondary hover:bg-white/[0.035] hover:text-ink-primary',
              )}
            >
              <Icon className="h-3.5 w-3.5" />
              {label}
            </button>
          ))}
        </nav>

        <div className="min-w-0 space-y-4">
          {section === 'overview' && (
            <>
              <Panel title="What QORVEX is">
                <div className="space-y-2.5 text-xs leading-relaxed text-ink-secondary">
                  <p>
                    <span className="font-medium text-ink-primary">QORVEX</span> — the Quality-aware Open
                    Reading Frame and Variant Exploration Engine — is a computational-biology platform for
                    nucleotide sequence analysis. It combines a deterministic sequence engine (implemented
                    directly and cross-validated against Biopython) with trained machine-learning models that
                    estimate coding potential from sequence features alone.
                  </p>
                  <p>
                    The platform is organised as ten working modules behind a single typed API. Every result
                    shown in the interface is computed by the backend for the specific input supplied; there
                    are no canned demonstrations or placeholder panels.
                  </p>
                  <div className="grid gap-2 pt-1 sm:grid-cols-2">
                    {version.data && (
                      <>
                        <KV label="Version" value={version.data.version} />
                        <KV label="Python" value={version.data.python} />
                        <KV label="Feature schema" value={version.data.feature_schema_version} />
                        <KV label="Feature count" value={String(version.data.n_features)} />
                      </>
                    )}
                    {status.data && (
                      <>
                        <KV label="Projects" value={String(status.data.storage.projects)} />
                        <KV label="Model loaded" value={status.data.model.available ? 'yes' : 'no'} />
                      </>
                    )}
                  </div>
                </div>
              </Panel>

              <Panel title="Architecture" icon={<Terminal className="h-3.5 w-3.5" />}>
                <pre className="overflow-x-auto rounded-lg border border-line bg-[#081220] p-3.5 font-mono text-[0.7rem] leading-relaxed text-ink-secondary">
{`QORVEX/
├── backend/app/
│   ├── bioinformatics/      sequence engine (numpy-vectorised)
│   │   ├── sequence/        iupac, validation, composition, complexity
│   │   ├── translation/     genetic codes (27 tables), frame translation
│   │   ├── transcription/   DNA→mRNA + RNA secondary structure
│   │   ├── orf/             six-frame detection, nesting, scoring
│   │   ├── protein/         properties, hydropathy, cross-validation
│   │   ├── variants/        alignment, normalisation, consequences
│   │   └── structures/      identifier resolution, PDB retrieval
│   ├── machine_learning/    131-feature extraction, training, SHAP
│   ├── reporting/           IMRaD generator, exports, references
│   ├── api/                 FastAPI routers
│   └── services/            orchestration layer
├── frontend/src/            React + TypeScript workspace
├── scripts/                 dataset acquisition, training
└── docker/                  container build`}
                </pre>
              </Panel>

              <Panel title="Quick start">
                <pre className="overflow-x-auto rounded-lg border border-line bg-[#081220] p-3.5 font-mono text-[0.7rem] leading-relaxed text-ink-secondary">
{`# backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --app-dir backend --reload   # http://localhost:8000/api/docs

# frontend (development)
cd frontend && npm install && npm run dev         # http://localhost:5173

# production build (served by FastAPI at /)
cd frontend && npm run build`}
                </pre>
              </Panel>
            </>
          )}

          {section === 'methods' && (
            <>
              <Panel title="Sequence validation">
                <ul className="space-y-1.5 text-xs leading-relaxed text-ink-secondary">
                  <li>· Molecule type is inferred from the alphabet: <Code>T</Code> implies DNA, <Code>U</Code> implies RNA, amino-acid letters imply protein.</li>
                  <li>· IUPAC ambiguity codes (<Code>R Y S W K M B D H V N</Code>) are accepted and counted; they are excluded from canonical-base denominators.</li>
                  <li>· Invalid characters and their positions are reported rather than silently dropped.</li>
                  <li>· FASTA headers are parsed; multiple records are validated individually.</li>
                </ul>
              </Panel>

              <Panel title="Composition & complexity">
                <ul className="space-y-1.5 text-xs leading-relaxed text-ink-secondary">
                  <li>· GC content = (G+C)/(A+T+G+C); GC skew = (G−C)/(G+C); AT skew = (A−T)/(A+T).</li>
                  <li>· Sliding-window GC uses a window centred on each position, stepping by window/2.</li>
                  <li>· Shannon entropy is computed for mono-, di- and trinucleotide distributions in bits, with the theoretical maximum reported alongside.</li>
                  <li>· Linguistic complexity is the mean ratio of observed to maximum k-mer entropy over k = 1…6.</li>
                  <li>· Low-complexity content uses a DUST-style windowed self-alignment score.</li>
                </ul>
              </Panel>

              <Panel title="Translation & ORF detection">
                <ul className="space-y-1.5 text-xs leading-relaxed text-ink-secondary">
                  <li>· All 27 NCBI translation tables are available, including the standard code and mitochondrial variants.</li>
                  <li>· Two semantics are distinguished: <Code>orf_mode=true</Code> translates from the first start codon to the first in-frame stop; the default mode translates the raw frame from position 1.</li>
                  <li>· ORFs are classified as complete, partial 5′, partial 3′ or internal-without-start.</li>
                  <li>· Nested and overlapping ORFs are annotated, not discarded.</li>
                  <li>· Ranking uses an explicit weighted score (length 0.45, start codon 0.20, completeness 0.20, unambiguous bases 0.15); the breakdown is shown per ORF.</li>
                </ul>
              </Panel>

              <Panel title="Protein properties">
                <ul className="space-y-1.5 text-xs leading-relaxed text-ink-secondary">
                  <li>· Molecular weight, monoisotopic mass, pI, instability index, GRAVY, aromaticity and aliphatic index are computed with published parameter sets.</li>
                  <li>· Every value is cross-checked against Biopython, and the absolute difference is displayed.</li>
                  <li>· Hydropathy uses Kyte–Doolittle with a 19-residue window.</li>
                </ul>
              </Panel>

              <Panel title="Variant analysis">
                <ul className="space-y-1.5 text-xs leading-relaxed text-ink-secondary">
                  <li>· Global alignment uses an affine-gap Needleman–Wunsch implementation.</li>
                  <li>· Variants are normalised into SNV, MNV, insertion, deletion and delins events.</li>
                  <li>· Consequences (synonymous, missense, nonsense, stop-loss, start-loss, frameshift, in-frame indel) require an established coding region.</li>
                  <li>· No pathogenic or clinical significance is ever assigned.</li>
                </ul>
              </Panel>
            </>
          )}

          {section === 'ml' && (
            <>
              <Panel title="Dataset construction" icon={<Database className="h-3.5 w-3.5" />}>
                <div className="space-y-2.5 text-xs leading-relaxed text-ink-secondary">
                  <p>
                    Sequences are retrieved from the Ensembl REST API for <Code>Homo sapiens</Code> (GRCh38).
                    Positives are the canonical CDS of protein-coding genes. Negatives are
                    Ensembl-annotated <span className="text-ink-primary">lncRNA (lincRNA)</span> and
                    <span className="text-ink-primary"> processed-pseudogene</span> transcripts — biotypes whose
                    annotation asserts that no functional protein is produced.
                  </p>
                  <div className="rounded-md border border-amber/25 bg-amber/[0.06] px-3 py-2 text-2xs leading-relaxed text-amber">
                    Intergenic or randomly generated sequences are deliberately not used as negatives.
                    Unannotated regions cannot be assumed non-coding, and random sequence would make the
                    task artificially easy while teaching the model nothing about real genomes.
                  </div>
                </div>
              </Panel>

              <Panel title="Features">
                <div className="grid gap-2 sm:grid-cols-2">
                  {[
                    ['Length & composition', 'Base and k-mer frequencies, GC/AT, purine content'],
                    ['Codons', '61 codon frequencies, 20 amino-acid frequencies'],
                    ['ORF structure', 'Longest ORF lengths, counts, completeness ratios'],
                    ['Frame statistics', 'Per-frame stop density, start density, frame bias'],
                    ['Hexamer features', 'Hexamer coverage proxy, repeat structure'],
                    ['Complexity', 'Entropy, linguistic complexity, DUST statistics'],
                  ].map(([title, detail]) => (
                    <div key={title} className="rounded-md border border-line bg-surface/40 p-2.5">
                      <div className="text-2xs font-semibold text-ink-primary">{title}</div>
                      <div className="mt-0.5 text-2xs leading-relaxed text-ink-muted">{detail}</div>
                    </div>
                  ))}
                </div>
                <p className="mt-2.5 font-mono text-2xs text-ink-muted">
                  131 total features · schema version {version.data?.feature_schema_version ?? '1.0.0'}
                </p>
              </Panel>

              <Panel title="Evaluation protocol">
                <ul className="space-y-1.5 text-xs leading-relaxed text-ink-secondary">
                  <li>· Records are grouped by Ensembl gene identifier, and near-duplicates are merged with a 20-mer minimiser signature.</li>
                  <li>· Splits are 60/20/20 train/validation/test at the group level.</li>
                  <li>· Hyperparameter selection uses grouped cross-validation on the training partition only.</li>
                  <li>· The model is selected by validation PR-AUC (tie-break ROC-AUC, then F1).</li>
                  <li>· The test split is evaluated exactly once, after selection.</li>
                  <li>· Seeds, library versions and platform details are written into <Code>reproducibility.json</Code>.</li>
                </ul>
              </Panel>

              <Panel title="Attribution">
                <p className="text-xs leading-relaxed text-ink-secondary">
                  SHAP values are computed with the appropriate explainer for the selected estimator.
                  Global importance is the mean absolute SHAP value across a background sample. These
                  values describe the model's internal decision surface — they are not causal claims
                  about biology, and a high-attribution feature is not necessarily a mechanism.
                </p>
              </Panel>
            </>
          )}

          {section === 'api' && (
            <Panel title="HTTP API" subtitle="Interactive OpenAPI documentation at /api/docs" flush>
              <div className="max-h-[36rem] overflow-auto">
                <table className="qorvex-table">
                  <thead className="sticky top-0">
                    <tr>
                      <th>Method</th>
                      <th>Path</th>
                      <th>Purpose</th>
                    </tr>
                  </thead>
                  <tbody>
                    {API_ENDPOINTS.map(([method, path, purpose]) => (
                      <tr key={path}>
                        <td>
                          <Badge tone={method === 'GET' ? 'teal' : 'cyan'}>{method}</Badge>
                        </td>
                        <td className="font-mono text-2xs text-ink-primary">{path}</td>
                        <td className="text-2xs text-ink-secondary">{purpose}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <div className="border-t border-line px-4 py-2.5">
                <a
                  href="/api/docs"
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center gap-1.5 text-2xs text-cyan hover:underline"
                >
                  Open interactive API documentation
                  <ExternalLink className="h-3 w-3" />
                </a>
              </div>
            </Panel>
          )}

          {section === 'limitations' && (
            <>
              <Panel title="What this software does not establish">
                <div className="space-y-2">
                  {[
                    ['No clinical interpretation', 'Variant consequences are molecular descriptions. QORVEX never classifies a variant as pathogenic, benign, or clinically actionable, and it is not a diagnostic device.'],
                    ['No proven function from prediction', 'A high coding-potential probability is a statistical statement about annotation patterns in the training data. It is not evidence that a sequence is translated, expressed, or functional.'],
                    ['No experimental structure validation', 'Displayed structures are experimental coordinates deposited by third parties or files you uploaded. QORVEX does not refine, validate or re-determine them, and never renders an unrelated protein as if it belonged to your sequence.'],
                    ['No gene expression inference', 'Coding potential does not measure transcription rate, RNA stability, or protein abundance.'],
                    ['Longest ORF is not a gene', 'ORF detection is a sequence-level scan. Open reading frames occur by chance in any sufficiently long nucleotide sequence.'],
                    ['Homology is reduced, not eliminated', 'Grouped splitting lowers leakage but cannot guarantee that evaluation partitions are evolutionarily independent.'],
                    ['Heuristic RNA folding', 'The secondary-structure predictor maximises weighted base pairs. It is not a thermodynamic minimum-free-energy calculation and should not be compared with tools such as RNAfold.'],
                    ['Identifier-based structure association', 'Structure lookup relies on explicit database identifiers. QORVEX does not perform remote structural homology search from your sequence.'],
                  ].map(([title, body]) => (
                    <div key={title} className="rounded-md border border-line bg-surface/40 p-2.5">
                      <div className="text-2xs font-semibold text-amber">{title}</div>
                      <p className="mt-1 text-2xs leading-relaxed text-ink-secondary">{body}</p>
                    </div>
                  ))}
                </div>
              </Panel>

              <Panel title="Data provenance">
                <ul className="space-y-1.5 text-xs leading-relaxed text-ink-secondary">
                  <li>· Sequences: Ensembl REST API, Homo sapiens GRCh38. Ensembl data are subject to the Ensembl terms of use.</li>
                  <li>· Structures: RCSB Protein Data Bank. PDB entries are published under their depositors' terms.</li>
                  <li>· Genetic codes: NCBI translation tables.</li>
                  <li>· No third-party dataset is redistributed with this software.</li>
                </ul>
              </Panel>
            </>
          )}

          {section === 'citation' && (
            <>
              <Panel title="Citing QORVEX" icon={<Quote className="h-3.5 w-3.5" />}>
                <div className="rounded-md border border-line bg-[#081220] p-3.5 font-mono text-2xs leading-relaxed text-ink-secondary">
                  QORVEX: Quality-aware Open Reading Frame and Variant Exploration Engine.
                  Computational Biology Research Software, version {version.data?.version ?? '1.0.0'}.
                  {version.data ? ` Python ${version.data.python}.` : ''} {BRAND.github}
                </div>
                <p className="mt-2.5 text-2xs leading-relaxed text-ink-muted">
                  QORVEX does not claim a journal publication or a DOI unless one has actually been
                  assigned. Cite the software record above, or the repository, until peer-reviewed
                  publication exists.
                </p>
              </Panel>

              <Panel title="Methodological references">
                <ul className="space-y-1.5 text-xs leading-relaxed text-ink-secondary">
                  <li>· Cock P.J.A. et al. Biopython: freely available Python tools for computational molecular biology and bioinformatics. <em>Bioinformatics</em> 25(11):1422–1423 (2009).</li>
                  <li>· Kyte J., Doolittle R.F. A simple method for displaying the hydropathic character of a protein. <em>J. Mol. Biol.</em> 157(1):105–132 (1982).</li>
                  <li>· Grantham R. Amino acid difference formula to help explain protein evolution. <em>Science</em> 185(4154):862–864 (1974).</li>
                  <li>· Needleman S.B., Wunsch C.D. A general method applicable to the search for similarities in the amino acid sequence of two proteins. <em>J. Mol. Biol.</em> 48(3):443–453 (1970).</li>
                  <li>· Lundberg S.M., Lee S.-I. A unified approach to interpreting model predictions. <em>NeurIPS</em> (2017).</li>
                  <li>· Harrison P.W. et al. Ensembl 2024. <em>Nucleic Acids Research</em> 52(D1):D891–D899 (2024).</li>
                  <li>· Burley S.K. et al. RCSB Protein Data Bank: serving the structural biology community. <em>Nucleic Acids Research</em> 51(D1):D488–D508 (2023).</li>
                </ul>
                <p className="mt-2.5 text-2xs text-ink-muted">
                  The full reference library with per-entry verification status is available in the
                  Reporting module.
                </p>
              </Panel>
            </>
          )}
        </div>
      </div>
    </div>
  )
}

function Code({ children }: { children: React.ReactNode }) {
  return <code className="rounded bg-surface px-1 py-0.5 font-mono text-[0.7rem] text-cyan">{children}</code>
}

function KV({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex items-center justify-between gap-2 rounded-md border border-line bg-surface/30 px-2.5 py-1.5 text-2xs">
      <span className="text-ink-muted">{label}</span>
      <span className="font-mono text-ink-primary">{value}</span>
    </div>
  )
}
