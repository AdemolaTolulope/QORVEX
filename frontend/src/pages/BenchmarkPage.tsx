/** Model Benchmarking: comparative model evaluation with ROC/PR/calibration curves. */
import { useQuery } from '@tanstack/react-query'
import { Activity, BarChart3, Crosshair, Timer, Trophy } from 'lucide-react'
import { useState } from 'react'
import { clsx } from 'clsx'
import { api } from '../lib/api'
import { COLORS, PALETTE, Plot } from '../components/Plot'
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
} from '../components/ui'

const METRIC_KEYS = ['pr_auc', 'roc_auc', 'f1', 'mcc', 'balanced_accuracy'] as const
const METRIC_LABELS: Record<string, string> = {
  pr_auc: 'PR-AUC',
  roc_auc: 'ROC-AUC',
  f1: 'F1',
  mcc: 'MCC',
  balanced_accuracy: 'Balanced acc.',
  accuracy: 'Accuracy',
  precision: 'Precision',
  recall: 'Recall',
}

export default function BenchmarkPage() {
  const [split, setSplit] = useState<'validation' | 'test'>('validation')
  const [metric, setMetric] = useState<(typeof METRIC_KEYS)[number]>('pr_auc')

  const benchmark = useQuery({ queryKey: ['ml-benchmark'], queryFn: api.ml.benchmark })

  if (benchmark.isLoading) {
    return (
      <div className="space-y-4">
        <SectionHeading index="MODULE 07" title="Model Benchmarking" />
        <Panel><LoadingBlock label="Loading benchmark artifacts…" /></Panel>
      </div>
    )
  }

  if (benchmark.isError) {
    return (
      <div className="space-y-4">
        <SectionHeading index="MODULE 07" title="Model Benchmarking" />
        <Alert tone="error" title="Benchmark unavailable">{(benchmark.error as Error).message}</Alert>
      </div>
    )
  }

  const data = benchmark.data
  if (!data?.available || !data.models) {
    return (
      <div className="space-y-4">
        <SectionHeading index="MODULE 07" title="Model Benchmarking" />
        <Panel>
          <EmptyState
            icon={<Activity className="h-5 w-5" />}
            title="No benchmark results"
            description={data?.message ?? 'Train the model zoo with scripts/train_models.py to populate the benchmark.'}
          />
        </Panel>
      </div>
    )
  }

  const models = Object.entries(data.models)
  const selected = data.selected_model

  // Rank models by the chosen metric for the chosen split.
  const ranked = [...models].sort(
    (a, b) => (b[1][split]?.[metric] ?? -1) - (a[1][split]?.[metric] ?? -1),
  )

  return (
    <div className="space-y-4">
      <SectionHeading
        index="MODULE 07"
        title="Model Benchmarking"
        description="Comparative evaluation of the trained model zoo. Selection used validation PR-AUC; the test split was evaluated once and is reported without further tuning. Cross-validation uses grouped folds to prevent transcript-level leakage."
      />

      <Panel
        title="Model comparison"
        subtitle={`${models.length} estimators · selected: ${selected ?? '—'}`}
        icon={<Trophy className="h-3.5 w-3.5" />}
        actions={
          <div className="flex items-center gap-1.5">
            <select value={split} onChange={(event) => setSplit(event.target.value as 'validation' | 'test')} className="qorvex-input !w-auto !py-1 !text-2xs">
              <option value="validation">Validation split</option>
              <option value="test">Test split</option>
            </select>
            <select value={metric} onChange={(event) => setMetric(event.target.value as typeof metric)} className="qorvex-input !w-auto !py-1 !text-2xs">
              {METRIC_KEYS.map((key) => (
                <option key={key} value={key}>{METRIC_LABELS[key]}</option>
              ))}
            </select>
          </div>
        }
      >
        <Plot
          height={Math.max(240, models.length * 30)}
          data={[
            {
              type: 'bar',
              orientation: 'h',
              x: [...ranked].reverse().map(([, payload]) => payload[split]?.[metric] ?? 0),
              y: [...ranked].reverse().map(([name]) => name),
              marker: {
                color: [...ranked].reverse().map(([name]) => (name === selected ? COLORS.cyan : 'rgba(56,189,248,0.35)')),
              },
              text: [...ranked].reverse().map(([, payload]) => (payload[split]?.[metric] ?? 0).toFixed(4)),
              textposition: 'outside',
              textfont: { size: 9, color: COLORS.secondary },
              hovertemplate: `<b>%{y}</b><br>${METRIC_LABELS[metric]} %{x:.4f}<extra></extra>`,
            },
          ]}
          layout={{
            margin: { l: 150, r: 54, t: 10, b: 34 },
            xaxis: { title: { text: METRIC_LABELS[metric], font: { size: 10 } }, range: [0, 1] },
            yaxis: { tickfont: { size: 10, family: 'monospace' } },
          }}
        />
      </Panel>

      <Panel title="Full metric matrix" subtitle={`${split} split`} icon={<BarChart3 className="h-3.5 w-3.5" />} flush>
        <div className="overflow-auto">
          <table className="qorvex-table">
            <thead>
              <tr>
                <th>Model</th>
                {METRIC_KEYS.map((key) => <th key={key} className="text-right">{METRIC_LABELS[key]}</th>)}
                <th className="text-right">Accuracy</th>
                <th className="text-right">Brier</th>
                <th className="text-right">Train (s)</th>
              </tr>
            </thead>
            <tbody>
              {ranked.map(([name, payload]) => {
                const m = payload[split] ?? {}
                return (
                  <tr key={name} className={clsx(name === selected && 'bg-cyan/[0.045]')}>
                    <td className="whitespace-nowrap">
                      <span className={clsx('font-mono text-2xs', name === selected ? 'text-cyan' : 'text-ink-primary')}>{name}</span>
                      {name === selected && <Badge tone="cyan" className="ml-2">selected</Badge>}
                    </td>
                    {METRIC_KEYS.map((key) => (
                      <td key={key} className={clsx('text-right font-mono text-2xs', metric === key ? 'text-ink-primary' : 'text-ink-secondary')}>
                        {typeof m[key] === 'number' ? m[key].toFixed(4) : '—'}
                      </td>
                    ))}
                    <td className="text-right font-mono text-2xs text-ink-secondary">{typeof m.accuracy === 'number' ? m.accuracy.toFixed(4) : '—'}</td>
                    <td className="text-right font-mono text-2xs text-ink-secondary">{typeof m.brier_score === 'number' ? m.brier_score.toFixed(4) : '—'}</td>
                    <td className="text-right font-mono text-2xs text-ink-muted">{payload.train_seconds != null ? Number(payload.train_seconds).toFixed(1) : '—'}</td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      </Panel>

      <div className="grid gap-4 lg:grid-cols-2">
        <Panel title="Cross-validated performance" subtitle="Mean ± std across grouped folds" icon={<Crosshair className="h-3.5 w-3.5" />}>
          <Plot
            height={280}
            data={[
              {
                type: 'scatter',
                mode: 'text+markers' as const,
                x: models.map(([, payload]) => payload.cross_validation?.mean?.pr_auc ?? 0),
                y: models.map(([, payload]) => payload.cross_validation?.mean?.roc_auc ?? 0),
                text: models.map(([name]) => name),
                textposition: 'top center',
                textfont: { size: 8, color: COLORS.secondary },
                marker: {
                  size: 11,
                  color: models.map(([name]) => (name === selected ? COLORS.cyan : 'rgba(167,139,250,0.55)')),
                  line: { color: '#0B1728', width: 1.5 },
                },
                error_x: {
                  type: 'data',
                  array: models.map(([, payload]) => payload.cross_validation?.std?.pr_auc ?? 0),
                  color: 'rgba(148,163,184,0.4)',
                },
                hovertemplate: '<b>%{text}</b><br>PR-AUC %{x:.4f}<br>ROC-AUC %{y:.4f}<extra></extra>',
              },
            ]}
            layout={{
              margin: { l: 54, r: 18, t: 18, b: 40 },
              xaxis: { title: { text: 'CV PR-AUC', font: { size: 10 } } },
              yaxis: { title: { text: 'CV ROC-AUC', font: { size: 10 } } },
            }}
          />
        </Panel>

        <Panel title="Training cost" subtitle="Wall-clock fit time" icon={<Timer className="h-3.5 w-3.5" />}>
          <Plot
            height={280}
            data={[
              {
                type: 'bar',
                x: models.map(([name]) => name),
                y: models.map(([, payload]) => payload.train_seconds ?? 0),
                marker: { color: models.map(([name]) => (name === selected ? COLORS.teal : 'rgba(45,212,191,0.35)')) },
                hovertemplate: '<b>%{x}</b><br>%{y:.1f} s<extra></extra>',
              },
            ]}
            layout={{
              margin: { l: 44, r: 14, t: 12, b: 70 },
              xaxis: { tickangle: -35, tickfont: { size: 9 } },
              yaxis: { title: { text: 'seconds', font: { size: 10 } } },
            }}
          />
        </Panel>
      </div>

      {data.split_summary && (
        <Panel title="Split construction" subtitle="Homology-aware partitioning">
          <div className="grid gap-3 sm:grid-cols-3">
            {Object.entries(data.split_summary).map(([key, value]) => (
              <div key={key} className="rounded-md border border-line bg-surface/40 px-2.5 py-2">
                <div className="text-2xs text-ink-muted">{key.replace(/_/g, ' ')}</div>
                <div className="mt-0.5 truncate font-mono text-xs text-ink-primary">
                  {typeof value === 'object' ? JSON.stringify(value) : String(value)}
                </div>
              </div>
            ))}
          </div>
          <Disclaimer>
            Splitting groups by gene identifier and deduplicating 20-mer minimisers reduces but
            cannot eliminate sequence homology between partitions. Reported metrics therefore
            describe performance on this dataset and are not guaranteed to transfer to distant
            taxa or divergent gene families.
          </Disclaimer>
        </Panel>
      )}

      {data.reproducibility && (
        <Panel title="Reproducibility record">
          <div className="grid gap-3 sm:grid-cols-2">
            {Object.entries(data.reproducibility).map(([key, value]) => (
              <div key={key} className="flex items-start justify-between gap-3 border-b border-line/60 pb-1.5 text-2xs">
                <span className="text-ink-muted">{key.replace(/_/g, ' ')}</span>
                <span className="truncate font-mono text-ink-secondary">
                  {typeof value === 'object' ? JSON.stringify(value) : String(value)}
                </span>
              </div>
            ))}
          </div>
        </Panel>
      )}
    </div>
  )
}
