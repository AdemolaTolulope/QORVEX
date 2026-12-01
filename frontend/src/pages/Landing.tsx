/** QORVEX product landing page. */
import { motion } from 'framer-motion'
import {
  Activity,
  ArrowRight,
  Atom,
  BrainCircuit,
  CheckCircle2,
  CircleDot,
  Dna,
  FileText,
  GitCompareArrows,
  Github,
  Layers,
  LineChart,
  Lock,
  Microscope,
  Repeat,
  ShieldCheck,
  Sparkles,
  TestTubeDiagonal,
  Zap,
} from 'lucide-react'
import { Link } from 'react-router-dom'
import { BRAND, DnaHelixAnimation, MoleculeMotif, QorvexMark } from '../lib/brand'
import { Badge } from '../components/ui'

const CAPABILITIES = [
  {
    icon: Dna,
    title: 'Sequence Intelligence',
    description:
      'IUPAC-aware ingestion of FASTA and raw DNA/RNA, composition and skew analysis, sliding-window GC, k-mer spectra, entropy and low-complexity scoring.',
    accent: 'cyan',
  },
  {
    icon: GitCompareArrows,
    title: 'Transcription & Translation',
    description:
      'DNA↔mRNA conversion, six-frame translation across 27 NCBI genetic codes, start/stop codon mapping and explicit handling of ambiguous and incomplete codons.',
    accent: 'teal',
  },
  {
    icon: CircleDot,
    title: 'ORF Explorer',
    description:
      'Vectorised six-frame ORF discovery with complete versus partial classification, nested and overlapping annotation, and transparent ranked scoring.',
    accent: 'violet',
  },
  {
    icon: Atom,
    title: 'Protein Intelligence',
    description:
      'Molecular weight, isoelectric point, instability, GRAVY, aromaticity, extinction coefficients, hydropathy profiles and an interactive 3D structure viewer.',
    accent: 'cyan',
  },
  {
    icon: TestTubeDiagonal,
    title: 'Variant Analysis',
    description:
      'Global alignment, HGVS-normalised variant calling and consequence classification: synonymous, missense, nonsense, start/stop loss, frameshift and in-frame indels.',
    accent: 'amber',
  },
  {
    icon: BrainCircuit,
    title: 'Machine Learning',
    description:
      'Six trained classifiers on real Ensembl-annotated data with homology-aware grouped splitting, full metrics, calibration and SHAP feature attribution.',
    accent: 'violet',
  },
]

const PIPELINE = [
  { icon: Layers, label: 'Validate', detail: 'IUPAC parsing, molecule detection, ambiguity accounting' },
  { icon: Dna, label: 'Characterise', detail: 'Composition, skew, GC windows, entropy, complexity' },
  { icon: Repeat, label: 'Translate', detail: 'Six frames, configurable genetic codes, stop handling' },
  { icon: CircleDot, label: 'Discover', detail: 'ORF detection, completeness, nesting, overlap, ranking' },
  { icon: Atom, label: 'Interpret', detail: 'Physicochemical properties and 3D structure context' },
  { icon: BrainCircuit, label: 'Predict', detail: 'Calibrated coding-potential models with SHAP attribution' },
]

const INTEGRITY = [
  {
    title: 'No unearned conclusions',
    body: 'The longest ORF is never described as a gene. A variant consequence is never called pathogenic. A model prediction is never described as proof of translation.',
  },
  {
    title: 'Deterministic by default',
    body: 'Reports are generated from executed analysis payloads with no external language model. Every number is traceable to the code path that produced it.',
  },
  {
    title: 'Structures are labelled',
    body: 'Experimental, predicted, uploaded and illustrative structures are visually distinguished. An unrelated structure is never shown as if it represented your sequence.',
  },
  {
    title: 'Reproducible evaluation',
    body: 'Homology-aware grouped splits, seeds, library versions and platform details are recorded with every trained model.',
  },
]

const TECH = [
  'Python 3.13',
  'FastAPI',
  'Biopython',
  'scikit-learn',
  'XGBoost',
  'LightGBM',
  'SHAP',
  'React 18',
  'TypeScript',
  'Tailwind CSS',
  'Plotly',
  '3Dmol.js',
  'SQLite',
  'ReportLab',
]

export default function Landing() {
  return (
    <div className="min-h-screen bg-bg-primary">
      {/* ---------------------------------------------------------- nav -- */}
      <header className="sticky top-0 z-30 border-b border-line/70 bg-bg-primary/80 backdrop-blur-xl">
        <div className="mx-auto flex h-16 max-w-7xl items-center justify-between px-5 sm:px-8">
          <Link to="/" className="flex items-center gap-2.5">
            <QorvexMark size={34} animated />
            <div>
              <div className="font-mono text-sm font-semibold tracking-[0.18em] text-ink-primary">QORVEX</div>
              <div className="text-[0.5625rem] uppercase tracking-[0.16em] text-ink-muted">
                Molecular Intelligence Platform
              </div>
            </div>
          </Link>
          <nav className="hidden items-center gap-7 md:flex">
            <a href="#capabilities" className="text-xs text-ink-secondary transition-colors hover:text-ink-primary">
              Capabilities
            </a>
            <a href="#methodology" className="text-xs text-ink-secondary transition-colors hover:text-ink-primary">
              Methodology
            </a>
            <a href="#integrity" className="text-xs text-ink-secondary transition-colors hover:text-ink-primary">
              Integrity
            </a>
            <a href="#technology" className="text-xs text-ink-secondary transition-colors hover:text-ink-primary">
              Technology
            </a>
          </nav>
          <Link to="/workspace/overview" className="qorvex-btn-primary !px-4 !py-2 text-xs">
            Launch Workspace
            <ArrowRight className="h-3.5 w-3.5" />
          </Link>
        </div>
      </header>

      {/* --------------------------------------------------------- hero -- */}
      <section className="relative overflow-hidden bg-hero-gradient">
        <div className="pointer-events-none absolute inset-0 bg-grid-scientific [background-size:56px_56px] mask-fade-b opacity-60" />
        <DnaHelixAnimation className="pointer-events-none absolute -right-8 top-0 hidden h-full w-[340px] lg:block" opacity={0.85} />
        <MoleculeMotif className="pointer-events-none absolute bottom-16 left-4 hidden h-28 w-44 animate-float xl:block" />

        <div className="relative mx-auto max-w-7xl px-5 pb-24 pt-20 sm:px-8 sm:pt-28">
          <motion.div
            initial={{ opacity: 0, y: 16 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.6 }}
            className="max-w-3xl"
          >
            <div className="mb-6 flex flex-wrap items-center gap-2">
              <Badge tone="cyan">
                <span className="mr-1 inline-block h-1.5 w-1.5 rounded-full bg-cyan" />
                Computational Biology · AI
              </Badge>
              <Badge tone="slate">v1.0.0</Badge>
              <Badge tone="teal">Open methodology</Badge>
            </div>

            <h1 className="text-balance text-4xl font-semibold leading-[1.08] tracking-tight text-ink-primary sm:text-5xl lg:text-6xl">
              Beyond Sequence Translation.
              <span className="mt-2 block bg-gradient-to-r from-cyan via-teal to-violet bg-clip-text text-transparent">
                Toward Intelligent Molecular Interpretation.
              </span>
            </h1>

            <p className="mt-7 max-w-2xl text-balance text-base leading-relaxed text-ink-secondary">
              <span className="font-medium text-ink-primary">QORVEX</span> is an integrated
              computational-biology environment for nucleotide sequence analysis, six-frame ORF
              discovery, protein characterisation, variant interpretation and
              machine-learning-assisted coding-potential assessment — engineered so that every
              result states precisely what it does and does not establish.
            </p>

            <div className="mt-9 flex flex-wrap items-center gap-3">
              <Link to="/workspace/overview" className="qorvex-btn-primary group">
                Launch Workspace
                <ArrowRight className="h-4 w-4 transition-transform group-hover:translate-x-0.5" />
              </Link>
              <a href="#methodology" className="qorvex-btn-secondary">
                <Microscope className="h-4 w-4" />
                Scientific methodology
              </a>
              <a
                href={BRAND.github}
                target="_blank"
                rel="noreferrer"
                className="qorvex-btn-ghost"
                title="Source repository"
              >
                <Github className="h-4 w-4" />
                Source
              </a>
            </div>

            <div className="mt-14 grid max-w-2xl grid-cols-2 gap-3 sm:grid-cols-4">
              {[
                { value: '27', label: 'Genetic codes' },
                { value: '6', label: 'Reading frames' },
                { value: '131', label: 'ML features' },
                { value: '10', label: 'Analysis modules' },
              ].map((stat) => (
                <div key={stat.label} className="rounded-lg border border-line bg-surface/40 px-3.5 py-3 backdrop-blur-sm">
                  <div className="font-mono text-xl font-semibold text-ink-primary">{stat.value}</div>
                  <div className="mt-0.5 text-2xs uppercase tracking-wider text-ink-muted">{stat.label}</div>
                </div>
              ))}
            </div>
          </motion.div>
        </div>
      </section>

      {/* --------------------------------------------------- capabilities -- */}
      <section id="capabilities" className="border-t border-line/60 py-20">
        <div className="mx-auto max-w-7xl px-5 sm:px-8">
          <div className="max-w-2xl">
            <div className="mb-3 flex items-center gap-2 text-2xs font-semibold uppercase tracking-[0.18em] text-cyan">
              <span className="h-px w-8 bg-cyan/40" />
              Scientific Capabilities
            </div>
            <h2 className="text-balance text-3xl font-semibold tracking-tight text-ink-primary">
              One environment, from raw nucleotides to interpretable molecular description
            </h2>
            <p className="mt-4 text-sm leading-relaxed text-ink-secondary">
              Each module is a working scientific instrument, not a placeholder. Results are
              computed by the Python engine, returned through a typed API and rendered with
              scientific visualisations.
            </p>
          </div>

          <div className="mt-12 grid gap-4 md:grid-cols-2 lg:grid-cols-3">
            {CAPABILITIES.map((capability, index) => {
              const accents = {
                cyan: 'from-cyan/12 text-cyan border-cyan/25',
                teal: 'from-teal/12 text-teal border-teal/25',
                violet: 'from-violet/12 text-violet border-violet/25',
                amber: 'from-amber/12 text-amber border-amber/25',
              }[capability.accent as 'cyan' | 'teal' | 'violet' | 'amber']

              return (
                <motion.div
                  key={capability.title}
                  initial={{ opacity: 0, y: 12 }}
                  whileInView={{ opacity: 1, y: 0 }}
                  viewport={{ once: true, margin: '-60px' }}
                  transition={{ duration: 0.45, delay: index * 0.05 }}
                  className="group relative overflow-hidden rounded-xl border border-line bg-surface/50 p-5 transition-colors hover:border-line-strong"
                >
                  <div className={`mb-4 flex h-10 w-10 items-center justify-center rounded-lg border bg-gradient-to-br to-transparent ${accents}`}>
                    <capability.icon className="h-5 w-5" />
                  </div>
                  <h3 className="text-sm font-semibold text-ink-primary">{capability.title}</h3>
                  <p className="mt-2 text-xs leading-relaxed text-ink-secondary">{capability.description}</p>
                  <div className="pointer-events-none absolute inset-x-0 -bottom-px h-px bg-gradient-to-r from-transparent via-cyan/40 to-transparent opacity-0 transition-opacity group-hover:opacity-100" />
                </motion.div>
              )
            })}
          </div>
        </div>
      </section>

      {/* ---------------------------------------------------- methodology -- */}
      <section id="methodology" className="border-t border-line/60 bg-bg-secondary/40 py-20">
        <div className="mx-auto max-w-7xl px-5 sm:px-8">
          <div className="grid gap-12 lg:grid-cols-[0.85fr_1.15fr]">
            <div>
              <div className="mb-3 flex items-center gap-2 text-2xs font-semibold uppercase tracking-[0.18em] text-teal">
                <span className="h-px w-8 bg-teal/40" />
                Scientific Methodology
              </div>
              <h2 className="text-balance text-3xl font-semibold tracking-tight text-ink-primary">
                A deterministic engine, evaluated with independent controls
              </h2>
              <p className="mt-4 text-sm leading-relaxed text-ink-secondary">
                The sequence engine is implemented explicitly and cross-validated against
                Biopython. Translation, reverse complement and protein properties are checked
                against independent reference implementations, and the absolute differences are
                surfaced in the interface rather than hidden.
              </p>
              <div className="mt-6 space-y-3">
                {[
                  {
                    icon: ShieldCheck,
                    title: 'Cross-validated computation',
                    body: 'Every physicochemical property is compared with Biopython’s implementation and the deviation is reported.',
                  },
                  {
                    icon: LineChart,
                    title: 'Honest evaluation',
                    body: 'Models are compared on a homology-aware grouped split, with PR-AUC, ROC-AUC, MCC, calibration and per-fold variance.',
                  },
                  {
                    icon: Sparkles,
                    title: 'Explainability as a requirement',
                    body: 'SHAP attribution is part of the ML workspace, not an optional extra — accompanied by an explicit non-causality statement.',
                  },
                ].map((item) => (
                  <div key={item.title} className="flex gap-3 rounded-lg border border-line bg-surface/40 p-3.5">
                    <item.icon className="mt-0.5 h-4 w-4 shrink-0 text-teal" />
                    <div>
                      <div className="text-xs font-semibold text-ink-primary">{item.title}</div>
                      <div className="mt-1 text-xs leading-relaxed text-ink-secondary">{item.body}</div>
                    </div>
                  </div>
                ))}
              </div>
            </div>

            <div>
              <div className="rounded-xl border border-line bg-surface/40 p-5">
                <div className="mb-4 text-2xs font-semibold uppercase tracking-[0.16em] text-ink-muted">
                  Processing pipeline
                </div>
                <div className="space-y-2.5">
                  {PIPELINE.map((step, index) => (
                    <div key={step.label} className="flex items-start gap-3">
                      <div className="relative">
                        <div className="flex h-9 w-9 items-center justify-center rounded-lg border border-line-strong bg-bg-secondary">
                          <step.icon className="h-4 w-4 text-cyan" />
                        </div>
                        {index < PIPELINE.length - 1 && (
                          <div className="absolute left-1/2 top-9 h-[calc(100%+2px)] w-px -translate-x-1/2 bg-gradient-to-b from-cyan/30 to-transparent" />
                        )}
                      </div>
                      <div className="min-w-0 pb-1.5">
                        <div className="flex items-center gap-2">
                          <span className="font-mono text-2xs text-ink-muted">{String(index + 1).padStart(2, '0')}</span>
                          <span className="text-xs font-semibold text-ink-primary">{step.label}</span>
                        </div>
                        <div className="mt-0.5 text-2xs leading-relaxed text-ink-muted">{step.detail}</div>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* ------------------------------------------------------ integrity -- */}
      <section id="integrity" className="border-t border-line/60 py-20">
        <div className="mx-auto max-w-7xl px-5 sm:px-8">
          <div className="mx-auto max-w-2xl text-center">
            <div className="mb-3 flex items-center justify-center gap-2 text-2xs font-semibold uppercase tracking-[0.18em] text-amber">
              <Lock className="h-3.5 w-3.5" />
              Scientific Integrity
            </div>
            <h2 className="text-balance text-3xl font-semibold tracking-tight text-ink-primary">
              What QORVEX deliberately refuses to claim
            </h2>
            <p className="mt-4 text-sm leading-relaxed text-ink-secondary">
              Computational biology is most useful when its limits are visible. These constraints
              are enforced in the code and stated in the interface, not buried in a footnote.
            </p>
          </div>
          <div className="mt-12 grid gap-4 md:grid-cols-2">
            {INTEGRITY.map((item) => (
              <div key={item.title} className="rounded-xl border border-line bg-surface/40 p-5">
                <div className="flex items-start gap-3">
                  <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-teal" />
                  <div>
                    <h3 className="text-sm font-semibold text-ink-primary">{item.title}</h3>
                    <p className="mt-1.5 text-xs leading-relaxed text-ink-secondary">{item.body}</p>
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* ----------------------------------------------------- technology -- */}
      <section id="technology" className="border-t border-line/60 bg-bg-secondary/40 py-20">
        <div className="mx-auto max-w-7xl px-5 sm:px-8">
          <div className="grid gap-12 lg:grid-cols-2">
            <div>
              <div className="mb-3 flex items-center gap-2 text-2xs font-semibold uppercase tracking-[0.18em] text-violet">
                <span className="h-px w-8 bg-violet/40" />
                Technology & Methodology Credits
              </div>
              <h2 className="text-balance text-3xl font-semibold tracking-tight text-ink-primary">
                Built on established scientific software
              </h2>
              <p className="mt-4 text-sm leading-relaxed text-ink-secondary">
                QORVEX implements its core sequence algorithms explicitly and uses Biopython as
                the reference implementation for cross-validation. Machine learning uses
                scikit-learn, XGBoost and LightGBM, with SHAP for attribution. Sequence data are
                retrieved from Ensembl REST; experimental structures come from the RCSB Protein
                Data Bank.
              </p>
              <div className="mt-6 flex flex-wrap gap-1.5">
                {TECH.map((name) => (
                  <span
                    key={name}
                    className="rounded-md border border-line bg-bg-primary/60 px-2.5 py-1 font-mono text-2xs text-ink-secondary"
                  >
                    {name}
                  </span>
                ))}
              </div>
              <div className="mt-6 rounded-lg border border-line bg-surface/40 p-4">
                <div className="text-2xs font-semibold uppercase tracking-wider text-ink-muted">
                  Data attribution
                </div>
                <p className="mt-1.5 text-xs leading-relaxed text-ink-secondary">
                  Training sequences: Ensembl REST (Homo sapiens, GRCh38) — canonical
                  protein-coding CDS versus annotated lncRNA and processed-pseudogene
                  transcripts. Structures: RCSB PDB. Full citations are included in every
                  generated report.
                </p>
              </div>
            </div>

            <div className="grid gap-3 sm:grid-cols-2">
              {[
                { icon: Zap, label: 'Vectorised engine', value: 'Six-frame scans in numpy' },
                { icon: Activity, label: 'Typed API', value: '33 documented endpoints' },
                { icon: Layers, label: 'Reproducible', value: 'Recorded seeds & versions' },
                { icon: FileText, label: 'IMRaD reporting', value: 'Deterministic PDF generation' },
              ].map((item) => (
                <div key={item.label} className="rounded-xl border border-line bg-surface/40 p-4">
                  <item.icon className="mb-3 h-4 w-4 text-cyan" />
                  <div className="text-xs font-semibold text-ink-primary">{item.label}</div>
                  <div className="mt-1 font-mono text-2xs text-ink-muted">{item.value}</div>
                </div>
              ))}
            </div>
          </div>
        </div>
      </section>

      {/* ------------------------------------------------------------ cta -- */}
      <section className="relative overflow-hidden border-t border-line/60 py-20">
        <div className="pointer-events-none absolute inset-0 bg-radial-glow" />
        <div className="relative mx-auto max-w-3xl px-5 text-center sm:px-8">
          <QorvexMark size={48} animated />
          <h2 className="mt-6 text-balance text-3xl font-semibold tracking-tight text-ink-primary">
            Enter the scientific workspace
          </h2>
          <p className="mx-auto mt-4 max-w-xl text-sm leading-relaxed text-ink-secondary">
            Load a sequence and run the full pipeline: composition, translation, ORF discovery,
            protein characterisation, coding-potential prediction and a generated IMRaD research
            report.
          </p>
          <div className="mt-8 flex flex-wrap items-center justify-center gap-3">
            <Link to="/workspace/overview" className="qorvex-btn-primary group">
              Launch Workspace
              <ArrowRight className="h-4 w-4 transition-transform group-hover:translate-x-0.5" />
            </Link>
            <Link to="/workspace/docs" className="qorvex-btn-secondary">
              <FileText className="h-4 w-4" />
              Documentation
            </Link>
          </div>
        </div>
      </section>

      {/* --------------------------------------------------------- footer -- */}
      <footer className="border-t border-line/60 bg-bg-secondary/60">
        <div className="mx-auto max-w-7xl px-5 py-10 sm:px-8">
          <div className="flex flex-col gap-8 md:flex-row md:items-start md:justify-between">
            <div className="max-w-sm">
              <div className="flex items-center gap-2.5">
                <QorvexMark size={30} />
                <div>
                  <div className="font-mono text-sm font-semibold tracking-[0.16em] text-ink-primary">QORVEX</div>
                  <div className="text-2xs text-ink-muted">{BRAND.fullName}</div>
                </div>
              </div>
              <p className="mt-3 text-xs leading-relaxed text-ink-muted">{BRAND.tagline}</p>
            </div>
            <div className="grid grid-cols-2 gap-8 sm:grid-cols-3">
              <div>
                <div className="mb-2.5 text-2xs font-semibold uppercase tracking-wider text-ink-secondary">Platform</div>
                <ul className="space-y-1.5 text-xs text-ink-muted">
                  <li><Link to="/workspace/sequence" className="hover:text-ink-secondary">Sequence Intelligence</Link></li>
                  <li><Link to="/workspace/orf" className="hover:text-ink-secondary">ORF Explorer</Link></li>
                  <li><Link to="/workspace/protein" className="hover:text-ink-secondary">Protein Intelligence</Link></li>
                  <li><Link to="/workspace/variants" className="hover:text-ink-secondary">Variant Analysis</Link></li>
                </ul>
              </div>
              <div>
                <div className="mb-2.5 text-2xs font-semibold uppercase tracking-wider text-ink-secondary">Science</div>
                <ul className="space-y-1.5 text-xs text-ink-muted">
                  <li><Link to="/workspace/ml" className="hover:text-ink-secondary">Machine Learning</Link></li>
                  <li><Link to="/workspace/benchmark" className="hover:text-ink-secondary">Model Benchmarking</Link></li>
                  <li><Link to="/workspace/reports" className="hover:text-ink-secondary">Research Reporting</Link></li>
                  <li><Link to="/workspace/docs" className="hover:text-ink-secondary">Documentation</Link></li>
                </ul>
              </div>
              <div>
                <div className="mb-2.5 text-2xs font-semibold uppercase tracking-wider text-ink-secondary">Project</div>
                <ul className="space-y-1.5 text-xs text-ink-muted">
                  <li>
                    <a href={BRAND.github} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1.5 hover:text-ink-secondary">
                      <Github className="h-3 w-3" /> GitHub
                    </a>
                  </li>
                  <li><Link to="/workspace/docs#citation" className="hover:text-ink-secondary">Citation</Link></li>
                  <li><Link to="/workspace/docs#limitations" className="hover:text-ink-secondary">Limitations</Link></li>
                </ul>
              </div>
            </div>
          </div>
          <div className="mt-10 flex flex-col gap-3 border-t border-line/60 pt-6 text-2xs text-ink-muted sm:flex-row sm:items-center sm:justify-between">
            <p>
              © {new Date().getFullYear()} QORVEX · Independent computational-biology research
              software. Not a medical device. Not for clinical decision-making.
            </p>
            <p className="font-mono">Quality-aware Open Reading Frame and Variant Exploration Engine</p>
          </div>
        </div>
      </footer>
    </div>
  )
}
