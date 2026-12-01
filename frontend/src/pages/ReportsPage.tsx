/** Research Reporting: deterministic IMRaD PDF, data exports, reference list. */
import { useMutation, useQuery } from '@tanstack/react-query'
import {
  BookOpen,
  CheckCircle2,
  Download,
  FileText,
  FolderArchive,
  Package,
  ShieldCheck,
  Table2,
  TriangleAlert,
} from 'lucide-react'
import { useState } from 'react'
import { api, type ReportResponse } from '../lib/api'
import { useWorkspace } from '../store/workspace'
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
  Toggle,
} from '../components/ui'
import { clsx } from 'clsx'

const formatBytes = (bytes: number) => {
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`
}

export default function ReportsPage() {
  const { sequence, sequenceName, molecule } = useWorkspace()
  const hasSequence = sequence.replace(/[^A-Za-z]/g, '').length > 0

  const [title, setTitle] = useState('')
  const [includeMl, setIncludeMl] = useState(true)
  const [report, setReport] = useState<ReportResponse | null>(null)
  const [tab, setTab] = useState<'document' | 'data' | 'references'>('document')

  const references = useQuery({ queryKey: ['references'], queryFn: api.reports.references })
  const mlStatus = useQuery({ queryKey: ['ml-status'], queryFn: api.ml.status })

  const generate = useMutation({
    mutationFn: () =>
      api.reports.generate({
        sequence,
        title: title.trim() || undefined,
        include_ml: includeMl && mlStatus.data?.available === true,
        molecule,
      }),
    onSuccess: (data) => setReport(data),
  })

  const exportData = useMutation({
    mutationFn: () => api.reports.export(sequence),
  })

  return (
    <div className="space-y-4">
      <SectionHeading
        index="MODULE 08"
        title="Research Reporting"
        description="Deterministic report generation. Every figure, table and number in the document is produced from the executed analysis payloads by the Python engine — no external language model is involved, so nothing can be invented."
      />

      <div className="grid gap-4 xl:grid-cols-[360px_minmax(0,1fr)]">
        <div className="space-y-4">
          <Panel title="Report configuration" icon={<FileText className="h-3.5 w-3.5" />}>
            <div className="space-y-2.5">
              <div>
                <label htmlFor="title" className="qorvex-label mb-1 block">Report title (optional)</label>
                <input
                  id="title"
                  value={title}
                  onChange={(event) => setTitle(event.target.value)}
                  placeholder="auto-generated from the analysis"
                  className="qorvex-input"
                />
              </div>

              <div className="rounded-md border border-line bg-surface/40 px-2.5 py-2">
                <div className="flex items-center justify-between gap-2 text-2xs">
                  <span className="text-ink-muted">Sequence</span>
                  <span className="truncate font-mono text-ink-primary">{sequenceName || 'none'}</span>
                </div>
                <div className="mt-1 flex items-center justify-between gap-2 text-2xs">
                  <span className="text-ink-muted">Length</span>
                  <span className="font-mono text-ink-primary">{sequence.replace(/[^A-Za-z]/g, '').length.toLocaleString()} nt</span>
                </div>
              </div>

              <Toggle
                checked={includeMl}
                onChange={setIncludeMl}
                label="Include ML prediction section"
                description={
                  mlStatus.data?.available
                    ? 'Adds calibrated coding-potential probability and attribution summary.'
                    : 'No model is loaded, so this section will be omitted regardless.'
                }
              />

              <button
                type="button"
                disabled={!hasSequence || generate.isPending}
                onClick={() => generate.mutate()}
                className="qorvex-btn-primary w-full"
              >
                <FileText className="h-4 w-4" />
                {generate.isPending ? 'Generating report…' : 'Generate research report'}
              </button>

              <button
                type="button"
                disabled={!hasSequence || exportData.isPending}
                onClick={() => exportData.mutate()}
                className="qorvex-btn-secondary w-full"
              >
                <Package className="h-4 w-4" />
                {exportData.isPending ? 'Building export bundle…' : 'Export data (CSV/FASTA/ZIP)'}
              </button>
            </div>
          </Panel>

          <Panel title="Report contents" icon={<BookOpen className="h-3.5 w-3.5" />}>
            <ol className="space-y-1.5 text-2xs text-ink-secondary">
              {[
                'Abstract with quantitative findings',
                'Introduction and biological context',
                'Materials and methods (algorithms, parameters, versions)',
                'Results with figures and tables',
                'Discussion including stated limitations',
                'Conclusion without functional overreach',
                'References with verification status',
                'Supplementary information index',
              ].map((item, index) => (
                <li key={item} className="flex gap-2">
                  <span className="w-4 shrink-0 text-right font-mono text-ink-muted">{index + 1}</span>
                  <span>{item}</span>
                </li>
              ))}
            </ol>
          </Panel>

          <Panel title="Integrity guarantees" icon={<ShieldCheck className="h-3.5 w-3.5" />}>
            <ul className="space-y-1.5 text-2xs leading-relaxed text-ink-secondary">
              <li>· Every figure is rendered by the backend from computed values.</li>
              <li>· References carry a verification status; unverified entries are flagged, not hidden.</li>
              <li>· No claim of diagnosis, pathogenicity, or proven function appears in any section.</li>
              <li>· Reports generate successfully with no external API dependency.</li>
            </ul>
          </Panel>
        </div>

        <div className="space-y-4">
          {generate.isPending ? (
            <Panel title="Generating report"><LoadingBlock label="Building figures, tables and the PDF document…" /></Panel>
          ) : generate.isError ? (
            <Alert tone="error" title="Report generation failed">{(generate.error as Error).message}</Alert>
          ) : report ? (
            <>
              <Panel
                title={report.title}
                subtitle={`${report.filename} · ${report.sections.length} sections · ${report.figures.length} figures`}
                icon={<FileText className="h-3.5 w-3.5" />}
                actions={
                  <a href={api.reports.downloadUrl(report.filename)} download={report.filename} className="qorvex-btn-primary !py-1.5 text-2xs">
                    <Download className="h-3.5 w-3.5" />
                    Download PDF
                  </a>
                }
              >
                <StatGrid cols={4}>
                  <Stat label="Size" value={formatBytes(report.size_bytes)} tone="cyan" />
                  <Stat label="Pages/sections" value={report.sections.length} tone="teal" />
                  <Stat label="Figures" value={report.figures.length} tone="violet" />
                  <Stat label="References" value={report.references.length} tone="amber" />
                </StatGrid>
                <div className="mt-2.5 flex flex-wrap gap-1.5">
                  {report.keywords.slice(0, 8).map((keyword) => (
                    <Badge key={keyword} tone="slate">{keyword}</Badge>
                  ))}
                </div>
                <div className="mt-2.5 font-mono text-2xs text-ink-muted">
                  generated {new Date(report.generated_at).toLocaleString()} · {report.duration_ms} ms
                </div>
                {report.warnings.length > 0 && (
                  <div className="mt-2.5">
                    <Alert tone="warning" title={`${report.warnings.length} report warning${report.warnings.length === 1 ? '' : 's'}`}>
                      <ul className="space-y-0.5">
                        {report.warnings.map((warning, index) => <li key={index}>· {warning}</li>)}
                      </ul>
                    </Alert>
                  </div>
                )}
              </Panel>

              <div className="flex gap-1 rounded-lg border border-line bg-surface/40 p-1">
                {[
                  { id: 'document' as const, label: 'Document', icon: FileText },
                  { id: 'data' as const, label: 'Data export', icon: Table2 },
                  { id: 'references' as const, label: 'References', icon: BookOpen },
                ].map((item) => (
                  <button
                    key={item.id}
                    type="button"
                    onClick={() => setTab(item.id)}
                    className={clsx(
                      'flex flex-1 items-center justify-center gap-1.5 rounded-md px-2.5 py-1.5 text-2xs transition-colors',
                      tab === item.id ? 'bg-cyan/10 text-cyan' : 'text-ink-secondary hover:text-ink-primary',
                    )}
                  >
                    <item.icon className="h-3.5 w-3.5" />
                    {item.label}
                  </button>
                ))}
              </div>

              {tab === 'document' && (
                <div className="grid gap-4 lg:grid-cols-2">
                  <Panel title="Structure" subtitle="IMRaD sections">
                    <ol className="space-y-1">
                      {report.sections.map((section, index) => (
                        <li key={section} className="flex items-center gap-2 rounded-md border border-line bg-surface/30 px-2.5 py-1.5 text-2xs">
                          <span className="w-4 text-right font-mono text-ink-muted">{index + 1}</span>
                          <span className="text-ink-primary">{section}</span>
                        </li>
                      ))}
                    </ol>
                  </Panel>
                  <Panel title="Figures" subtitle="Rendered server-side">
                    <ul className="space-y-1.5">
                      {report.figures.map((figure) => (
                        <li key={figure.number} className="rounded-md border border-line bg-surface/30 p-2 text-2xs">
                          <span className="font-mono text-cyan">Figure {figure.number}</span>
                          <p className="mt-0.5 leading-relaxed text-ink-secondary">{figure.caption}</p>
                        </li>
                      ))}
                    </ul>
                  </Panel>
                </div>
              )}

              {tab === 'data' && (
                <Panel title="Data export bundle" subtitle="CSV, FASTA and manifest inside a ZIP">
                  {exportData.isPending ? (
                    <LoadingBlock label="Writing export files…" />
                  ) : exportData.isError ? (
                    <Alert tone="error" title="Export failed">{(exportData.error as Error).message}</Alert>
                  ) : exportData.data ? (
                    <div className="space-y-3">
                      <div className="flex flex-wrap items-center gap-2">
                        <Badge tone="teal">{Object.keys(exportData.data.files).length} files</Badge>
                        {Object.entries(exportData.data.downloads)
                          .filter(([name]) => name.endsWith('.zip'))
                          .map(([name]) => (
                            <a key={name} href={api.reports.downloadUrl(name)} download={name} className="qorvex-btn-primary !py-1.5 text-2xs">
                              <FolderArchive className="h-3.5 w-3.5" />
                              Download bundle
                            </a>
                          ))}
                      </div>
                      <div className="space-y-1">
                        {Object.entries(exportData.data.files).map(([name, path]) => (
                          <div key={name} className="flex items-center justify-between gap-2 rounded-md border border-line bg-surface/30 px-2.5 py-1.5">
                            <div className="flex min-w-0 items-center gap-2">
                              <CheckCircle2 className="h-3.5 w-3.5 shrink-0 text-teal" />
                              <span className="truncate font-mono text-2xs text-ink-primary">{name}</span>
                            </div>
                            <a href={api.reports.downloadUrl(name)} download={name} className="qorvex-btn-ghost !px-1.5 !py-0.5 text-2xs">
                              <Download className="h-3 w-3" />
                            </a>
                          </div>
                        ))}
                      </div>
                      <Disclaimer>{exportData.data.disclaimer}</Disclaimer>
                    </div>
                  ) : (
                    <EmptyState
                      icon={<Package className="h-5 w-5" />}
                      title="No export generated"
                      description="Build a data bundle to obtain every analysable result as CSV and FASTA, together with a manifest recording the parameters."
                      action={
                        <button type="button" onClick={() => exportData.mutate()} className="qorvex-btn-primary">
                          Export data
                        </button>
                      }
                    />
                  )}
                </Panel>
              )}

              {tab === 'references' && (
                <Panel
                  title="Report references"
                  subtitle={`${report.references.length} cited sources`}
                  icon={<BookOpen className="h-3.5 w-3.5" />}
                >
                  <ol className="space-y-2">
                    {report.references.map((reference) => (
                      <li key={reference.index} className="flex gap-2.5 rounded-md border border-line bg-surface/30 p-2.5">
                        <span className="w-5 shrink-0 text-right font-mono text-2xs text-ink-muted">{reference.index}</span>
                        <div className="min-w-0">
                          <p className="text-2xs leading-relaxed text-ink-secondary">{reference.formatted}</p>
                          <Badge
                            tone={reference.verification === 'verified' ? 'teal' : 'amber'}
                            className="mt-1"
                          >
                            {reference.verification}
                          </Badge>
                        </div>
                      </li>
                    ))}
                  </ol>
                </Panel>
              )}
            </>
          ) : (
            <Panel>
              <EmptyState
                icon={<FileText className="h-5 w-5" />}
                title="No report generated"
                description={
                  hasSequence
                    ? `${sequenceName} is loaded. Generate a complete IMRaD research document with figures, tables and references.`
                    : 'Load a sequence in the workspace before generating a report.'
                }
                action={
                  hasSequence ? (
                    <button type="button" onClick={() => generate.mutate()} className="qorvex-btn-primary">
                      Generate report
                    </button>
                  ) : undefined
                }
              />
            </Panel>
          )}

          <Panel title="Reference library" subtitle="Verification is recorded per entry" icon={<BookOpen className="h-3.5 w-3.5" />}>
            {references.isLoading ? (
              <div className="qorvex-skeleton h-24 w-full" />
            ) : references.data ? (
              <div className="space-y-2.5">
                <StatGrid cols={3}>
                  <Stat label="Total" value={references.data.count} tone="cyan" />
                  <Stat label="Verified" value={references.data.verified} tone="teal" />
                  <Stat label="Flagged" value={references.data.flagged_for_review} tone="amber" />
                </StatGrid>
                <div className="max-h-72 space-y-1 overflow-auto">
                  {references.data.references.map((reference) => (
                    <div key={reference.index} className="flex items-start gap-2 rounded-md border border-line/70 px-2 py-1.5">
                      {reference.verification === 'verified' ? (
                        <CheckCircle2 className="mt-0.5 h-3 w-3 shrink-0 text-teal" />
                      ) : (
                        <TriangleAlert className="mt-0.5 h-3 w-3 shrink-0 text-amber" />
                      )}
                      <div className="min-w-0">
                        <p className="text-2xs leading-relaxed text-ink-secondary">{reference.formatted}</p>
                        {reference.note && <p className="mt-0.5 text-2xs italic text-ink-muted">{reference.note}</p>}
                      </div>
                    </div>
                  ))}
                </div>
                <Disclaimer>
                  Entries marked <span className="text-amber">flagged</span> could not be automatically
                  verified against a DOI or publisher record. They are retained for transparency and
                  must be checked manually before publication.
                </Disclaimer>
              </div>
            ) : (
              <p className="text-2xs text-ink-muted">Reference library unavailable.</p>
            )}
          </Panel>
        </div>
      </div>
    </div>
  )
}
