/** Machine Learning: coding-potential prediction, metrics, SHAP attribution. */
import { useMutation, useQuery } from '@tanstack/react-query'
import {
  BrainCircuit,
  Database,
  FlaskConical,
  Gauge,
  Layers,
  Loader2,
  Microscope,
  ShieldAlert,
  Sparkles,
  Target,
  TrendingUp,
} from 'lucide-react'
import { useState } from 'react'
import { api, type MLPrediction } from '../lib/api'
import { useWorkspace } from '../store/workspace'
import { COLORS, Plot } from '../components/Plot'
import { AuditBanner, EvaluationAuditPanel } from '../components/EvaluationAudit'
import {
  Alert,
  Badge,
  ChartSkeleton,
  Disclaimer,
  EmptyState,
  LoadingBlock,
  Panel,
  SectionHeading,
  Stat,
  StatGrid,
} from '../components/ui'

const fmt = (value: unknown, digits = 3) =>
  typeof value === 'number' && Number.isFinite(value) ? value.toFixed(digits) : '—'
const pct = (value: unknown, digits = 2) =>
  typeof value === 'number' && Number.isFinite(value) ? `${(value * 100).toFixed(digits)}%` : '—'

export default function MLPage() {
  const { sequence, sequenceName } = useWorkspace()
  const hasSequence = sequence.replace(/[^A-Za-z]/g, '').length > 0
  const [explain, setExplain] = useState(true)

  const status = useQuery({ queryKey: ['ml-status'], queryFn: api.ml.status })
  const shap = useQuery({ queryKey: ['ml-shap'], queryFn: api.ml.shap, enabled: status.data?.available === true })
  const dataset = useQuery({ queryKey: ['dataset'], queryFn: api.system.dataset })

  const predict = useMutation({
    mutationFn: () => api.ml.predict(sequence, explain),
  })

  const available = status.data?.available === true
  const metrics = status.data?.selected_model_metrics
  const test = metrics?.test ?? {}
  const validation = metrics?.validation ?? {}
  const cv = metrics?.cross_validation

  const topFeatures = shap.data?.global_importance?.slice(0, 18) ?? []
  const prediction: MLPrediction | undefined = predict.data?.predictions?.[0]

  return (
    <div className="space-y-4">
      <SectionHeading
        index="MODULE 06"
        title="Machine Learning"
        description="Coding-potential classification. Models are trained on Ensembl-annotated human sequences with homology-aware grouped splits. Predictions are statistical associations learned from annotation — they do not prove that a sequence is translated, expressed, or functional."
      />

      {/* Availability gate */}
      {status.isLoading ? (
        <Panel title="Model status"><LoadingBlock label="Reading model artifacts…" /></Panel>
      ) : !available ? (
        <div className="space-y-4">
          <Alert tone="warning" title="No trained model artifact is available">
            {status.data?.message ??
              'The classifier has not been trained in this environment. Prediction endpoints remain disabled so that no unvalidated score is ever shown.'}
          </Alert>

          <Panel title="Reproducing the training run" icon={<FlaskConical className="h-3.5 w-3.5" />}>
            <div className="space-y-2.5">
              <p className="text-xs leading-relaxed text-ink-secondary">
                Training is a two-step reproducible process. The dataset is acquired from the
                Ensembl REST API, cached to disk, and the models are fitted only after the
                feature matrix and homology groups are constructed.
              </p>
              <pre className="overflow-x-auto rounded-lg border border-line bg-[#081220] p-3 font-mono text-2xs leading-relaxed text-ink-secondary">
{`# 1. acquire annotated sequences (Ensembl GRCh38)
python scripts/acquire_dataset.py --per-class 70

# 2. extract features and train the model zoo
python scripts/train_models.py --quick

# 3. serve
uvicorn app.main:app --app-dir backend`}
              </pre>
              {dataset.data && !dataset.data.available && (
                <p className="text-2xs text-ink-muted">{dataset.data.message}</p>
              )}
              {dataset.data?.available && (
                <StatGrid cols={3}>
                  <Stat label="Acquired records" value={(dataset.data.coding_records ?? 0) + (dataset.data.non_coding_records ?? 0)} tone="cyan" />
                  <Stat label="Coding" value={dataset.data.coding_records ?? 0} tone="teal" />
                  <Stat label="Non-coding" value={dataset.data.non_coding_records ?? 0} tone="violet" />
                </StatGrid>
              )}
              <Disclaimer>
                No placeholder, synthetic or randomly generated metrics are ever displayed. The
                interface shows a model only when a genuine artifact containing evaluated results
                exists on disk.
              </Disclaimer>
            </div>
          </Panel>
        </div>
      ) : (
        <>
          {/* Prediction workspace */}
          <div className="grid gap-4 xl:grid-cols-[minmax(0,1fr)_380px]">
            <Panel
              title="Coding-potential prediction"
              subtitle={`${sequenceName} · ${sequence.replace(/[^A-Za-z]/g, '').length.toLocaleString()} nt`}
              icon={<BrainCircuit className="h-3.5 w-3.5" />}
              actions={
                <label className="flex cursor-pointer items-center gap-1.5 text-2xs text-ink-secondary">
                  <input type="checkbox" checked={explain} onChange={(event) => setExplain(event.target.checked)} className="accent-cyan" />
                  SHAP attribution
                </label>
              }
            >
              <div className="space-y-3">
                <button
                  type="button"
                  disabled={!hasSequence || predict.isPending}
                  onClick={() => predict.mutate()}
                  className="qorvex-btn-primary w-full"
                >
                  {predict.isPending ? <Loader2 className="h-4 w-4 animate-spin" /> : <Sparkles className="h-4 w-4" />}
                  {predict.isPending ? 'Scoring sequence…' : 'Predict coding potential'}
                </button>

                {predict.isError && (
                  <Alert tone="error" title="Prediction failed">{(predict.error as Error).message}</Alert>
                )}

                {prediction ? (
                  <div className="space-y-3">
                    <div className="rounded-xl border border-cyan/25 bg-gradient-to-br from-cyan/[0.08] to-transparent p-4">
                      <div className="flex flex-wrap items-end justify-between gap-3">
                        <div>
                          <div className="text-2xs uppercase tracking-wider text-ink-muted">Probability of being coding</div>
                          <div className="mt-1 font-mono text-4xl font-semibold tracking-tight text-ink-primary">
                            {(prediction.probability_coding * 100).toFixed(1)}
                            <span className="text-xl text-ink-muted">%</span>
                          </div>
                        </div>
                        <div className="text-right">
                          <Badge tone={prediction.prediction === 'coding' ? 'teal' : 'slate'}>
                            {prediction.prediction}
                          </Badge>
                          <div className="mt-1.5 text-2xs text-ink-muted">
                            threshold {((predict.data?.probability_threshold ?? 0.5) * 100).toFixed(1)}% · {(prediction.confidence * 100).toFixed(1)}% confidence
                          </div>
                        </div>
                      </div>
                      <div className="relative mt-4 h-2 overflow-hidden rounded-full bg-surface">
                        <div
                          className="h-full rounded-full bg-gradient-to-r from-cyan to-teal transition-all duration-700"
                          style={{ width: `${prediction.probability_coding * 100}%` }}
                        />
                        <div
                          className="absolute top-0 h-full w-px bg-amber"
                          style={{ left: `${(predict.data?.probability_threshold ?? 0.5) * 100}%` }}
                          title={`decision threshold ${((predict.data?.probability_threshold ?? 0.5) * 100).toFixed(1)}%`}
                        />
                      </div>
                    </div>

                    {prediction.out_of_domain && (
                      <Alert tone="warning" title="Outside the validated input domain">
                        {prediction.domain_note ??
                          'This sequence length was never represented in training. The probability is an extrapolation of the fitted model and should not be interpreted as a calibrated estimate.'}
                      </Alert>
                    )}

                    {prediction.top_features && prediction.top_features.length > 0 && (
                      <div>
                        <div className="mb-2 flex items-center justify-between">
                          <span className="text-2xs font-semibold uppercase tracking-wider text-ink-muted">
                            Instance attribution (SHAP)
                          </span>
                          <span className="text-2xs text-ink-muted">positive → coding</span>
                        </div>
                        <Plot
                          height={290}
                          data={[
                            {
                              type: 'bar',
                              orientation: 'h',
                              x: [...prediction.top_features].reverse().map((feature) => feature.shap),
                              y: [...prediction.top_features].reverse().map((feature) => feature.feature),
                              marker: {
                                color: [...prediction.top_features].reverse().map((feature) =>
                                  feature.shap >= 0 ? COLORS.teal : COLORS.amber,
                                ),
                              },
                              hovertemplate: '<b>%{y}</b><br>SHAP %{x:.4f}<extra></extra>',
                            },
                          ]}
                          layout={{
                            margin: { l: 170, r: 16, t: 10, b: 34 },
                            xaxis: { title: { text: 'SHAP value (log-odds contribution)', font: { size: 10 } }, zeroline: true },
                            yaxis: { tickfont: { size: 9 } },
                          }}
                        />
                      </div>
                    )}

                    <Disclaimer>{predict.data?.disclaimer}</Disclaimer>
                  </div>
                ) : (
                  <EmptyState
                    icon={<Sparkles className="h-5 w-5" />}
                    title="Ready to score"
                    description={
                      hasSequence
                        ? 'Run the classifier to obtain a calibrated coding-potential probability with per-feature attribution.'
                        : 'Load a nucleotide sequence in the workspace to score it.'
                    }
                  />
                )}
              </div>
            </Panel>

            <div className="space-y-4">
              <Panel title="Model" subtitle={status.data?.trained_at ? `trained ${new Date(status.data.trained_at).toLocaleString()}` : undefined} icon={<Target className="h-3.5 w-3.5" />}>
                <div className="space-y-2.5">
                  <div className="rounded-md border border-line bg-surface/40 px-2.5 py-2">
                    <div className="text-2xs text-ink-muted">Selected estimator</div>
                    <div className="font-mono text-xs text-ink-primary">{status.data?.selected_model}</div>
                  </div>
                  <StatGrid cols={2}>
                    <Stat label="Features" value={status.data?.n_features ?? '—'} tone="cyan" />
                    <Stat label="Dataset" value={status.data?.dataset_records?.toLocaleString() ?? '—'} tone="violet" hint="records" />
                  </StatGrid>
                  {status.data?.selection_criterion && (
                    <p className="text-2xs leading-relaxed text-ink-muted">{status.data.selection_criterion}</p>
                  )}
                  {status.data?.ranking && status.data.ranking.length > 0 && (
                    <div>
                      <div className="mb-1 text-2xs font-semibold uppercase tracking-wider text-ink-muted">Ranking</div>
                      <ol className="space-y-0.5">
                        {status.data.ranking.map((name, index) => (
                          <li key={name} className="flex items-center gap-2 text-2xs">
                            <span className="w-4 text-right font-mono text-ink-muted">{index + 1}</span>
                            <span className={index === 0 ? 'text-cyan' : 'text-ink-secondary'}>{name}</span>
                          </li>
                        ))}
                      </ol>
                    </div>
                  )}
                </div>
              </Panel>

              <Panel title="Test-set performance" subtitle="Held-out, evaluated once" icon={<Gauge className="h-3.5 w-3.5" />}>
                <StatGrid cols={2}>
                  <Stat label="PR-AUC" value={fmt(test.pr_auc)} tone="cyan" />
                  <Stat label="ROC-AUC" value={fmt(test.roc_auc)} tone="teal" />
                  <Stat label="F1" value={fmt(test.f1)} tone="violet" />
                  <Stat label="MCC" value={fmt(test.mcc)} tone="amber" />
                </StatGrid>
                <div className="mt-2.5 space-y-1 border-t border-line pt-2">
                  {[
                    ['Accuracy', test.accuracy],
                    ['Balanced accuracy', test.balanced_accuracy],
                    ['Precision', test.precision],
                    ['Recall', test.recall],
                    ['Specificity', test.specificity],
                    ['Brier score', test.brier_score],
                  ].map(([label, value]) => (
                    <div key={String(label)} className="flex items-center justify-between gap-2 text-2xs">
                      <span className="text-ink-secondary">{label}</span>
                      <span className="font-mono text-ink-primary">{fmt(value)}</span>
                    </div>
                  ))}
                </div>
                <div className="mt-2 flex flex-wrap gap-1.5">
                  <Badge tone="slate">n = {test.n ?? '—'}</Badge>
                  <Badge tone="slate">threshold {fmt(test.threshold, 2)}</Badge>
                </div>
              </Panel>

              <Panel title="Dataset composition" icon={<Database className="h-3.5 w-3.5" />}>
                <StatGrid cols={2}>
                  <Stat label="Records" value={status.data?.dataset_records?.toLocaleString() ?? '—'} tone="cyan" />
                  <Stat label="Classes" value={Object.keys(status.data?.dataset_class_counts ?? {}).length || '—'} tone="teal" />
                </StatGrid>
                <div className="mt-2 space-y-1">
                  {Object.entries(status.data?.dataset_class_counts ?? {}).map(([label, count]) => (
                    <div key={label} className="flex items-center justify-between gap-2 text-2xs">
                      <span className="text-ink-secondary">{status.data?.dataset_class_names?.[label] ?? (label === '1' ? 'coding' : 'non-coding')}</span>
                      <span className="font-mono text-ink-primary">{count}</span>
                    </div>
                  ))}
                </div>
              </Panel>
            </div>
          </div>

          {/* Metrics + CV + SHAP global */}
          <div className="grid gap-4 lg:grid-cols-2">
            <Panel title="Validation vs test" subtitle="Generalisation gap" icon={<TrendingUp className="h-3.5 w-3.5" />}>
              <Plot
                height={260}
                data={[
                  {
                    type: 'bar',
                    name: 'validation',
                    x: ['PR-AUC', 'ROC-AUC', 'F1', 'MCC', 'Accuracy'],
                    y: [validation.pr_auc, validation.roc_auc, validation.f1, validation.mcc, validation.accuracy].map((v) => (typeof v === 'number' ? v : null)),
                    marker: { color: COLORS.cyan, opacity: 0.85 },
                  },
                  {
                    type: 'bar',
                    name: 'test',
                    x: ['PR-AUC', 'ROC-AUC', 'F1', 'MCC', 'Accuracy'],
                    y: [test.pr_auc, test.roc_auc, test.f1, test.mcc, test.accuracy].map((v) => (typeof v === 'number' ? v : null)),
                    marker: { color: COLORS.teal, opacity: 0.85 },
                  },
                ]}
                layout={{ barmode: 'group', margin: { l: 44, r: 14, t: 16, b: 34 }, yaxis: { title: { text: 'score', font: { size: 10 } }, range: [0, 1] } }}
              />
            </Panel>

            <Panel title="Cross-validation" subtitle={cv?.strategy ? `${cv.folds}-fold · ${cv.strategy}` : 'grouped folds'} icon={<Layers className="h-3.5 w-3.5" />}>
              {cv?.mean ? (
                <div className="space-y-2">
                  {Object.entries(cv.mean).map(([metric, mean]) => {
                    const std = cv.std?.[metric]
                    return (
                      <div key={metric} className="flex items-center gap-2">
                        <span className="w-24 text-2xs uppercase text-ink-muted">{metric.replace(/_/g, '-')}</span>
                        <div className="h-1.5 flex-1 overflow-hidden rounded-full bg-surface">
                          <div className="h-full rounded-full bg-violet/70" style={{ width: `${Math.max(0, Math.min(1, Number(mean))) * 100}%` }} />
                        </div>
                        <span className="w-24 text-right font-mono text-2xs text-ink-secondary">
                          {fmt(mean)} ± {fmt(std)}
                        </span>
                      </div>
                    )
                  })}
                  <p className="pt-1 text-2xs text-ink-muted">
                    Mean ± standard deviation across grouped folds. Grouping prevents transcripts from the same gene appearing in both training and evaluation folds.
                  </p>
                </div>
              ) : (
                <p className="py-8 text-center text-2xs text-ink-muted">Cross-validation results unavailable for this artifact.</p>
              )}
            </Panel>
          </div>

          <Panel
            title="Global feature attribution"
            subtitle={shap.data?.explainer ? `${shap.data.explainer} · ${shap.data.samples_explained ?? '—'} samples` : 'SHAP'}
            icon={<Microscope className="h-3.5 w-3.5" />}
          >
            {shap.isLoading ? (
              <ChartSkeleton />
            ) : topFeatures.length > 0 ? (
              <>
                <Plot
                  height={Math.max(320, topFeatures.length * 22)}
                  data={[
                    {
                      type: 'bar',
                      orientation: 'h',
                      x: [...topFeatures].reverse().map((feature) => feature.mean_abs_shap),
                      y: [...topFeatures].reverse().map((feature) => feature.feature),
                      marker: { color: COLORS.violet, opacity: 0.85 },
                      hovertemplate: '<b>%{y}</b><br>mean |SHAP| %{x:.4f}<extra></extra>',
                    },
                  ]}
                  layout={{
                    margin: { l: 190, r: 16, t: 10, b: 34 },
                    xaxis: { title: { text: 'mean |SHAP value|', font: { size: 10 } } },
                    yaxis: { tickfont: { size: 9 } },
                  }}
                />
                {shap.data?.interaction_summary?.top_feature && (
                  <p className="mt-2 text-2xs text-ink-muted">
                    Dominant feature: <span className="font-mono text-ink-secondary">{shap.data.interaction_summary.top_feature}</span>{' '}
                    accounting for {pct(shap.data.interaction_summary.top_feature_share ?? 0, 1)} of total attribution mass.
                  </p>
                )}
                <Disclaimer>
                  {shap.data?.caveat ??
                    'SHAP values describe how features contribute to this model’s output relative to a background distribution. They are not causal, and they do not establish biological mechanism.'}
                </Disclaimer>
              </>
            ) : (
              <EmptyState
                icon={<Microscope className="h-5 w-5" />}
                title="Attribution not available"
                description={shap.data?.message ?? 'The SHAP explanation artifact was not produced for this model.'}
              />
            )}
          </Panel>

          {status.data?.evaluation_audit && (
            <EvaluationAuditPanel
              audit={status.data.evaluation_audit}
              holdout={status.data.fragment_holdout}
            />
          )}

          <Panel title="Reproducibility" icon={<ShieldAlert className="h-3.5 w-3.5" />}>
            <div className="grid gap-3 sm:grid-cols-2">
              <div>
                <div className="mb-1 text-2xs font-semibold uppercase tracking-wider text-ink-muted">Seeds</div>
                <div className="space-y-0.5 font-mono text-2xs">
                  {Object.entries(status.data?.seeds ?? {}).map(([key, value]) => (
                    <div key={key} className="flex justify-between gap-2">
                      <span className="text-ink-muted">{key}</span>
                      <span className="text-ink-secondary">{String(value)}</span>
                    </div>
                  ))}
                </div>
              </div>
              <div>
                <div className="mb-1 text-2xs font-semibold uppercase tracking-wider text-ink-muted">Environment</div>
                <div className="space-y-0.5 font-mono text-2xs">
                  {Object.entries(status.data?.environments ?? {}).map(([key, value]) => (
                    <div key={key} className="flex justify-between gap-2">
                      <span className="text-ink-muted">{key}</span>
                      <span className="truncate text-ink-secondary">{String(value)}</span>
                    </div>
                  ))}
                </div>
              </div>
            </div>
            {status.data?.training_domain && (
              <div className="mt-2.5 border-t border-line pt-2">
                <div className="mb-1 text-2xs font-semibold uppercase tracking-wider text-ink-muted">
                  Validated input domain
                </div>
                <p className="font-mono text-2xs text-ink-secondary">
                  length {status.data.training_domain.length_p05.toFixed(0)}–
                  {status.data.training_domain.length_p95.toFixed(0)} nt (5th–95th percentile) ·
                  observed {status.data.training_domain.length_min}–
                  {status.data.training_domain.length_max} nt
                </p>
                <p className="mt-1 text-2xs leading-relaxed text-ink-muted">
                  {status.data.training_domain.note}
                </p>
              </div>
            )}
          </Panel>
        </>
      )}
    </div>
  )
}
