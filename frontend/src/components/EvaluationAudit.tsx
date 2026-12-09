/**
 * Evaluation audit panel.
 *
 * A perfect benchmark score is a warning sign, not a trophy. This component
 * reports the circularity audit that accompanies the trained model: whether the
 * label can be recovered from a single definitional statistic, and what the
 * model scores once that shortcut is degraded.
 */
import { AlertTriangle, Beaker, FlaskConical, Info, Scale, ShieldAlert } from 'lucide-react'
import type { AuditDistribution, EvaluationAudit, FragmentHoldout } from '../lib/api'
import { COLORS, Plot } from './Plot'
import { Alert, Badge, Disclaimer, Panel, Stat, StatGrid } from './ui'

function minimap(coding: AuditDistribution, nonCoding: AuditDistribution) {
  const scale = Math.max(coding.max, nonCoding.max, 1)
  const row = (values: AuditDistribution, color: string) => (
    <div className="relative h-6 flex-1 overflow-hidden rounded border border-line bg-[#081220]">
      <div
        className="absolute inset-y-0 rounded-sm"
        style={{
          left: `${(values.min / scale) * 100}%`,
          width: `${((values.max - values.min) / scale) * 100}%`,
          background: color,
          opacity: 0.75,
        }}
      />
    </div>
  )
  return { row, scale }
}

export function EvaluationAuditPanel({
  audit,
  holdout,
}: {
  audit: EvaluationAudit
  holdout?: FragmentHoldout | null
}) {
  const probe = audit.probe
  const stress = audit.fragment_stress_test
  const separable = probe.perfectly_separable
  const { row, scale } = minimap(probe.coding, probe.non_coding)

  return (
    <Panel
      title="Evaluation audit"
      subtitle="Is the benchmark measuring biology, or re-deriving how the data was built?"
      icon={<ShieldAlert className="h-3.5 w-3.5" />}
      actions={
        <Badge tone={separable ? 'amber' : 'teal'}>
          {separable ? 'definitional separation detected' : 'no trivial separation'}
        </Badge>
      }
    >
      <div className="space-y-3.5">
        {separable && (
          <Alert tone="warning" title="A perfect score here is not evidence of field performance">
            The two classes are separated with <span className="font-semibold">no overlap</span> by a
            single statistic — <span className="font-mono">{probe.definition}</span>, which the model
            can learn directly. Ensembl canonical CDS records are constructed as one uninterrupted
            open reading frame, so they span essentially the whole record by definition. The task
            therefore partly restates the annotation pipeline rather than estimating biological
            coding potential de novo.
          </Alert>
        )}

        <div>
          <div className="mb-2 text-2xs font-semibold uppercase tracking-wider text-ink-muted">
            Definitional probe · {probe.definition}
          </div>
          <div className="space-y-1.5">
            <div className="flex items-center gap-2">
              <span className="w-20 shrink-0 text-2xs text-teal">coding</span>
              {row(probe.coding, COLORS.teal)}
              <span className="w-32 shrink-0 text-right font-mono text-2xs text-ink-muted">
                {probe.coding.min.toFixed(3)} – {probe.coding.max.toFixed(3)}
              </span>
            </div>
            <div className="flex items-center gap-2">
              <span className="w-20 shrink-0 text-2xs text-violet">non-coding</span>
              {row(probe.non_coding, COLORS.violet)}
              <span className="w-32 shrink-0 text-right font-mono text-2xs text-ink-muted">
                {probe.non_coding.min.toFixed(3)} – {probe.non_coding.max.toFixed(3)}
              </span>
            </div>
            <div className="flex items-center gap-2 pt-0.5">
              <span className="w-20 shrink-0 text-2xs text-ink-muted">scale</span>
              <div className="h-1 flex-1 rounded bg-line" />
              <span className="w-32 shrink-0 text-right font-mono text-2xs text-ink-muted">0 – {scale.toFixed(2)}</span>
            </div>
          </div>
          <p className="mt-2 text-2xs leading-relaxed text-ink-secondary">
            Highest non-coding value:{' '}
            <span className="font-mono text-ink-primary">{probe.max_non_coding?.toFixed(4) ?? '—'}</span>
            {' · '}
            lowest coding value:{' '}
            <span className="font-mono text-ink-primary">{probe.min_coding?.toFixed(4) ?? '—'}</span>
            {probe.separation_gap != null && (
              <>
                {' · '}gap <span className="font-mono text-amber">{probe.separation_gap.toFixed(4)}</span>
              </>
            )}
          </p>
        </div>

        <div className="rounded-lg border border-amber/25 bg-amber/[0.05] p-3">
          <div className="flex items-start gap-2">
            <Scale className="mt-0.5 h-4 w-4 shrink-0 text-amber" />
            <div className="min-w-0">
              <div className="text-2xs font-semibold text-amber">Trivial-baseline check</div>
              <p className="mt-1 text-2xs leading-relaxed text-ink-secondary">
                {audit.trivial_baseline.rule}
              </p>
              <p className="mt-1 font-mono text-xs text-ink-primary">
                accuracy = {(audit.trivial_baseline.accuracy * 100).toFixed(2)}%
              </p>
              <p className="mt-1 text-2xs leading-relaxed text-ink-muted">
                {audit.trivial_baseline.note}
              </p>
            </div>
          </div>
        </div>

        {stress?.available && (
          <div>
            <div className="mb-1.5 flex items-center gap-2">
              <Beaker className="h-3.5 w-3.5 text-cyan" />
              <span className="text-2xs font-semibold uppercase tracking-wider text-ink-muted">
                Fragment stress test
              </span>
              <Badge tone="cyan">{holdout?.window_nt ?? stress.window_nt} nt windows</Badge>
              <Badge tone={holdout ? "teal" : "slate"}>n = {holdout?.n ?? stress.fragments}{holdout ? " · held-out" : ""}</Badge>
            </div>
            <p className="mb-2 text-2xs leading-relaxed text-ink-secondary">
              Scoring fixed-length windows destroys the whole-record boundary cue. What survives is a
              harder, more transferable measurement of the model's behaviour.
            </p>
            {holdout ? (
              <StatGrid cols={4}>
                <Stat label="ROC-AUC" value={holdout.metrics.roc_auc.toFixed(4)} tone="teal" />
                <Stat label="PR-AUC" value={holdout.metrics.pr_auc.toFixed(4)} tone="cyan" />
                <Stat label="F1" value={holdout.metrics.f1.toFixed(4)} tone="violet" />
                <Stat label="MCC" value={holdout.metrics.mcc.toFixed(4)} tone="amber" />
              </StatGrid>
            ) : (
              <StatGrid cols={4}>
                <Stat label="PR-AUC" value={stress.pr_auc?.toFixed(4) ?? '—'} tone="cyan" />
                <Stat label="ROC-AUC" value={stress.roc_auc?.toFixed(4) ?? '—'} tone="teal" />
                <Stat label="F1" value={stress.f1?.toFixed(4) ?? '—'} tone="violet" />
                <Stat label="MCC" value={stress.mcc?.toFixed(4) ?? '—'} tone="amber" />
              </StatGrid>
            )}

            {holdout && (
              <Alert tone="warning" title="These figures are held-out; the earlier ones were not">
                The values above use {holdout.n} fragments taken only from held-out records.
                An earlier version of this test fragmented all 120 records — including the 82
                the model trained on — and reported ROC-AUC{' '}
                <span className="font-mono">
                  {(holdout.comparison?.contaminated_all_120_records.roc_auc ?? 0.89).toFixed(4)}
                </span>{' '}
                and F1{' '}
                <span className="font-mono">
                  {(holdout.comparison?.contaminated_all_120_records.f1 ?? 0.808).toFixed(4)}
                </span>
                . Fragments of memorised records are not held-out data, so that figure was
                optimistic by{' '}
                <span className="font-mono">{Math.abs(holdout.delta_roc_auc ?? 0.0447).toFixed(4)}</span>{' '}
                ROC-AUC. The held-out values are the defensible ones.
              </Alert>
            )}
            <Plot
              height={170}
              data={[
                {
                  type: 'bar',
                  name: 'whole records',
                  x: ['PR-AUC', 'ROC-AUC', 'F1', 'MCC'],
                  y: [1, 1, 1, 1],
                  marker: { color: 'rgba(148,163,184,0.35)' },
                  width: 0.35,
                },
                {
                  type: 'bar',
                  name: `${stress.window_nt} nt fragments`,
                  x: ['PR-AUC', 'ROC-AUC', 'F1', 'MCC'],
                  y: [stress.pr_auc, stress.roc_auc, stress.f1, stress.mcc].map((v) => (typeof v === 'number' ? v : null)),
                  marker: { color: COLORS.cyan },
                  width: 0.35,
                },
              ]}
              layout={{
                barmode: 'group',
                margin: { l: 44, r: 12, t: 24, b: 30 },
                yaxis: { title: { text: 'score', font: { size: 10 } }, range: [0, 1] },
                showlegend: true,
              }}
            />
            <Disclaimer>{stress.caveat}</Disclaimer>
          </div>
        )}

        <div className="rounded-lg border border-line bg-surface/40 p-3">
          <div className="mb-1.5 flex items-center gap-2">
            <FlaskConical className="h-3.5 w-3.5 text-violet" />
            <span className="text-2xs font-semibold uppercase tracking-wider text-ink-muted">
              What would make a defensible benchmark
            </span>
          </div>
          <ul className="space-y-1 text-2xs leading-relaxed text-ink-secondary">
            {audit.interpretation.consequences.map((consequence, index) => (
              <li key={index} className="flex gap-1.5">
                <span className="text-ink-muted">{index + 1}.</span>
                <span>{consequence}</span>
              </li>
            ))}
          </ul>
        </div>

        <div className="flex items-start gap-2 rounded-md border border-line bg-[#081220] px-3 py-2 text-2xs leading-relaxed text-ink-muted">
          <Info className="mt-0.5 h-3.5 w-3.5 shrink-0 text-cyan" />
          <span>
            Audit generated {new Date(audit.generated_at).toLocaleString()} ·{' '}
            {audit.records} records · feature schema {audit.feature_schema_version}. Reproduce with{' '}
            <span className="font-mono text-ink-secondary">python scripts/audit_models.py</span>.
          </span>
        </div>
      </div>
    </Panel>
  )
}

/** Compact inline banner for surfaces that only need the headline finding. */
export function AuditBanner({ audit }: { audit: EvaluationAudit }) {
  if (!audit.probe.perfectly_separable) return null
  return (
    <div className="flex items-start gap-2.5 rounded-lg border border-amber/30 bg-amber/[0.06] px-3.5 py-2.5">
      <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber" />
      <div className="min-w-0 text-xs leading-relaxed text-ink-secondary">
        <span className="font-semibold text-amber">Benchmark circularity detected.</span>{' '}
        Held-out scores of 1.000 are explained by a single definitional statistic (
        <span className="font-mono text-2xs">{audit.probe.definition}</span>), which separates the
        classes with no overlap. Once that shortcut is degraded by scoring{' '}
        {audit.fragment_stress_test?.window_nt ?? 300}-nt fragments, performance falls to ROC-AUC{' '}
        <span className="font-mono text-ink-primary">
          {audit.fragment_stress_test?.roc_auc?.toFixed(3) ?? '—'}
        </span>
        . Treat that as the meaningful number.
      </div>
    </div>
  )
}
