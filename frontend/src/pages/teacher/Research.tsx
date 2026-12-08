import { useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../../api/client'
import { ErrorState, Loading } from '../../components/PageState'
import { useApi } from '../../lib/useApi'

type Metrics = { accuracy?: number; macro_precision?: number; macro_recall?: number; macro_f1?: number }

function pct(v: unknown) {
  return typeof v === 'number' ? `${(v * 100).toFixed(1)}%` : '—'
}

function fmt2(v: unknown) {
  return typeof v === 'number' ? v.toFixed(2) : '—'
}

export function ResearchPage() {
  const status = useApi(() => api.demoStatus(), [])
  const exp = useApi(() => api.experiment(), [])
  const students = useApi(() => api.students(), [])
  const model = useApi(() => api.modelStatus(), [])
  const [busy, setBusy] = useState('')
  const [msg, setMsg] = useState('')

  async function run(label: string, fn: () => Promise<unknown>) {
    setBusy(label)
    setMsg('')
    try {
      await fn()
      setMsg(`${label} complete.`)
      exp.reload()
    } catch (e) {
      setMsg(e instanceof Error ? e.message : `${label} failed`)
    } finally {
      setBusy('')
    }
  }

  if (status.loading || exp.loading) return <Loading />
  if (exp.error) return <ErrorState message={exp.error} onRetry={exp.reload} />

  const m = exp.data ?? {}
  const cur = (m.current_only_metrics ?? {}) as Metrics
  const hist = (m.history_aware_metrics ?? {}) as Metrics
  const synthetic = (students.data ?? []).filter((s) => s.is_synthetic)
  // The metrics are scored on labelled attempts only; with none the backend reports 0.0, not "no data".
  const labelled = Array.isArray(m.misconception_labels) ? m.misconception_labels.length : 0
  const rows: [string, unknown, unknown][] = [
    ['Accuracy', pct(cur.accuracy), pct(hist.accuracy)],
    ['Macro precision', pct(cur.macro_precision), pct(hist.macro_precision)],
    ['Macro recall', pct(cur.macro_recall), pct(hist.macro_recall)],
    ['Macro F1', pct(cur.macro_f1), pct(hist.macro_f1)],
    ['False persistent', m.false_persistent_current_only ?? '—', m.false_persistent_history_aware ?? '—'],
    ['Persistent cases detected', m.persistent_cases_detected_current_only ?? '—', m.persistent_cases_detected_history_aware ?? '—'],
  ]

  return (
    <div className="stack">
      <header className="page-header">
        <h1>Research</h1>
      </header>

      <section className="card" style={{ padding: 0, overflow: 'hidden' }}>
        <div style={{ padding: '1.1rem 1.25rem 0.4rem' }}>
          <div className="card-label">Experiment metrics</div>
          <p className="muted" style={{ margin: 0 }}>
            History changed {String(m.history_changed_predictions ?? 0)} predictions, {String(m.history_changed_correctly ?? 0)} of them correctly · learner-state accuracy{' '}
            {pct(m.learner_state_accuracy)}
          </p>
          <p className="muted" style={{ margin: '0.3rem 0 0' }}>
            {labelled
              ? `Scored on ${labelled} labelled attempt${labelled === 1 ? '' : 's'}. Macro scores average every label, including labels with no attempts here, so they can be far below accuracy.`
              : 'No labelled attempts yet. Run a demo sequence or the synthetic experiment to fill this table.'}
          </p>
        </div>
        {labelled ? (
        <table className="table">
          <thead>
            <tr>
              <th>Metric</th>
              <th>Current-only</th>
              <th>History-aware</th>
            </tr>
          </thead>
          <tbody>
            {rows.map(([name, a, b]) => (
              <tr key={name}>
                <td>{name}</td>
                <td>{String(a)}</td>
                <td>{String(b)}</td>
              </tr>
            ))}
          </tbody>
        </table>
        ) : null}
      </section>

      {model.data && (
        <section className="card" style={{ padding: 0, overflow: 'hidden' }}>
          <div style={{ padding: '1.1rem 1.25rem 0.4rem' }}>
            <div className="card-label">XGBoost classifier</div>
            <p className="muted" style={{ margin: 0 }}>
              Mode: <strong>{model.data.mode}</strong> · Variant: <strong>{model.data.variant}</strong>
              {model.data.n_classes ? ` · ${model.data.n_classes} classes` : ''}
              {model.data.n_train ? ` · ${model.data.n_train} training rows` : ''}
            </p>
            <p className="muted" style={{ margin: '0.35rem 0 0', fontSize: '0.85rem' }}>
              Training-time figures from metrics_v1.json, not held-out results: cross-validation on the training rows, grouped by
              problem{model.data.dev_gold_n != null ? `, and ${model.data.dev_gold_n} dev-gold rows used for calibration` : ''}.
              {model.data.model_sha256 ? ` Model ${model.data.model_sha256}.` : ''} The file does not record a date.
              Held-out results are in the evaluation report.
            </p>
          </div>
          <table className="table">
            <thead>
              <tr>
                <th>Metric</th>
                <th>Value</th>
              </tr>
            </thead>
            <tbody>
              {model.data.cv_macro_f1_mean != null && (
                <tr>
                  <td>CV macro F1 (mean ± std)</td>
                  <td>{pct(model.data.cv_macro_f1_mean)}{model.data.cv_macro_f1_std != null ? ` ± ${pct(model.data.cv_macro_f1_std)}` : ''}</td>
                </tr>
              )}
              {model.data.oof_macro_f1 != null && (
                <tr>
                  <td>OOF macro F1</td>
                  <td>{pct(model.data.oof_macro_f1)}</td>
                </tr>
              )}
              {model.data.dev_gold_coverage != null && (
                <tr>
                  <td>Dev-gold coverage (n={model.data.dev_gold_n})</td>
                  <td>{pct(model.data.dev_gold_coverage)}</td>
                </tr>
              )}
              {model.data.dev_gold_precision != null && (
                <tr>
                  <td>Dev-gold precision (answered only)</td>
                  <td>{pct(model.data.dev_gold_precision)}</td>
                </tr>
              )}
              {model.data.dev_gold_ece != null && (
                <tr>
                  <td>ECE (calibration error)</td>
                  <td>{fmt2(model.data.dev_gold_ece)}</td>
                </tr>
              )}
              {model.data.threshold != null && (
                <tr>
                  <td>Abstain threshold</td>
                  <td>{fmt2(model.data.threshold)}</td>
                </tr>
              )}
              {model.data.temperature != null && (
                <tr>
                  <td>Temperature</td>
                  <td>{fmt2(model.data.temperature)}</td>
                </tr>
              )}
            </tbody>
          </table>
        </section>
      )}

      <section className="card stack">
        <div>
          <div className="card-label">Synthetic demo sequences</div>
          <h2 style={{ margin: 0 }}>Replay the proposal demo</h2>
        </div>
        {status.data?.enabled ? (
          <>
            <p className="muted" style={{ margin: 0 }}>Affects synthetic SYN* students only. Real students are never touched.</p>
            <div className="btn-row" style={{ marginTop: 0 }}>
              <button type="button" className="btn btn-secondary" disabled={!!busy} onClick={() => void run('Reset', api.demoReset)}>
                Reset synthetic data
              </button>
              {status.data.sequences.map((s) => (
                <button key={s} type="button" className="btn btn-ghost" disabled={!!busy} onClick={() => void run(`Run ${s}`, () => api.demoRun(s))}>
                  Run {s}
                </button>
              ))}
            </div>
          </>
        ) : (
          <p className="muted" style={{ margin: 0 }}>
            Demo endpoints are disabled on this server. Set <code>ENABLE_DEMO_ENDPOINTS=true</code> (development only), or run{' '}
            <code>python scripts/run_synthetic_experiment.py</code>.
          </p>
        )}
        {busy ? <p className="muted">{busy}…</p> : null}
        <p className="toast-msg" role="status" aria-live="polite">
          {msg}
        </p>
        {synthetic.length > 0 && (
          <div className="student-checkboxes">
            {synthetic.map((s) => (
              <Link key={s.id} className="check-pill" to={`/teacher/students/${s.id}`}>
                {s.display_name}
              </Link>
            ))}
          </div>
        )}
      </section>

      {status.data ? (
        <section className="card">
          <div className="card-label">Code execution sandbox</div>
          <p style={{ margin: 0 }}>
            {status.data.sandbox.isolated
              ? 'Student code runs inside bubblewrap: no network, no access to server files, resource limits enforced.'
              : status.data.sandbox.required
                ? 'bubblewrap is not available on this server, so code execution is refused.'
                : 'Warning: bubblewrap is not available. Code runs with resource limits only — do not expose this server to untrusted students.'}
          </p>
        </section>
      ) : null}
    </div>
  )
}
