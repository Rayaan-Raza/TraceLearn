import { useEffect, useState } from 'react'
import { Link, useLocation, useParams } from 'react-router-dom'
import { api } from '../../api/client'
import type { Diagnosis, Hint, RunResult, Submission, TestResult } from '../../api/types'
import { HintHistory } from '../../components/HintHistory'
import { CodeBlock } from '../../components/CodeBlock'
import { ErrorState, Loading } from '../../components/PageState'
import { StatusBadge } from '../../components/StatusBadge'
import { display, formatDate, isRealMisconception, misconceptionLabel } from '../../lib/labels'
import { useApi } from '../../lib/useApi'

interface Loaded {
  submission: Submission
  problemTitle: string
  tests: TestResult[]
  history: Diagnosis | null
  hints: Hint[]
  stderr: string
  status: string
  pending: boolean
  timedOut?: boolean
}

const POLL_MS = 3000
const POLL_LIMIT = 100 // about five minutes, the longest a run record takes

export function ResultPage() {
  const { submissionId = '' } = useParams()
  const id = Number(submissionId)
  const location = useLocation()
  const fresh = (location.state as { result?: RunResult } | null)?.result

  const { data, error, loading, reload, setData } = useApi<Loaded>(async () => {
    const submission = await api.submission(id)
    const [problem, tests, diags, hints] = await Promise.all([
      api.problem(submission.problem_id).catch(() => null),
      fresh ? Promise.resolve(fresh.test_results) : api.testResults(id),
      fresh && !fresh.diagnosis_pending ? Promise.resolve([fresh.history_aware].filter(Boolean) as Diagnosis[]) : api.diagnoses(id),
      api.hints(id),
    ])
    const history = [...diags].reverse().find((d) => d.mode === 'history_aware') ?? null
    return {
      submission,
      problemTitle: problem?.title ?? submission.problem_id,
      tests,
      history,
      hints,
      stderr: fresh?.stderr ?? '',
      status: fresh?.execution_status ?? submission.execution_status ?? 'unknown',
      pending: Boolean(fresh?.diagnosis_pending) && !history,
    }
  }, [id])
  const [hintBusy, setHintBusy] = useState(false)
  const [hintError, setHintError] = useState('')
  const pending = data?.pending ?? false

  // The diagnosis of a failing C++ attempt is worked out in the background; fetch it when it lands.
  useEffect(() => {
    if (!pending) return
    let tries = 0
    let stopped = false
    const timer = window.setInterval(async () => {
      tries += 1
      try {
        const diags = await api.diagnoses(id)
        const history = [...diags].reverse().find((d) => d.mode === 'history_aware') ?? null
        if (history || tries >= POLL_LIMIT) {
          window.clearInterval(timer)
          const hints = history ? await api.hints(id).catch(() => null) : null
          if (!stopped)
            setData((prev) => (prev ? { ...prev, history, hints: hints ?? prev.hints, pending: false, timedOut: !history } : prev))
        }
      } catch {
        /* keep polling; a later try may succeed */
      }
    }, POLL_MS)
    return () => {
      stopped = true
      window.clearInterval(timer)
    }
  }, [pending, id, setData])

  if (!Number.isInteger(id) || id < 1) return <ErrorState message="Invalid submission." back={{ to: '/student/submissions', label: 'Submissions' }} />
  if (loading) return <Loading />
  if (error || !data) return <ErrorState message={error ?? 'Not found'} onRetry={reload} back={{ to: '/student/submissions', label: 'Submissions' }} />

  const { submission, tests, history, hints } = data
  const total = tests.length
  const passedCount = tests.filter((t) => t.passed).length
  const allPassed = total > 0 && passedCount === total
  const firstVisibleFail = tests.find((t) => !t.passed && t.test_type === 'visible')
  const hiddenFails = tests.filter((t) => !t.passed && t.test_type !== 'visible').length
  // The highest level revealed so far; it decides whether there is a next one.
  const current = [...hints].sort((a, b) => a.level - b.level)[hints.length - 1]
  const maxLevel = current?.max_level ?? 1
  const area = history && isRealMisconception(history.primary_misconception) ? misconceptionLabel(history.primary_misconception) : null

  async function nextHint() {
    setHintBusy(true)
    setHintError('')
    try {
      const h = await api.nextHint(id)
      setData((prev) => (prev ? { ...prev, hints: [...prev.hints.filter((x) => x.level !== h.level), h] } : prev))
    } catch (e) {
      setHintError(e instanceof Error ? e.message : 'Could not load hint')
    } finally {
      setHintBusy(false)
    }
  }

  const headline =
    data.status === 'syntax_error'
      ? 'Your code did not compile'
      : data.status === 'timeout'
        ? 'Your code took too long'
        : data.status === 'runtime_error'
          ? 'Your code crashed'
          : data.status === 'system_error'
            ? 'We could not run your code'
            : allPassed
              ? 'All tests passed'
              : 'Not quite yet'
  // Visible examples first, then the rest; the server hides the names of hidden and diagnostic tests.
  const examples = tests.filter((t) => t.test_type === 'visible')
  const others = tests.filter((t) => t.test_type !== 'visible')
  const ordered = [
    ...examples.map((t, i) => ({ t, label: `Example ${i + 1}` })),
    ...others.map((t, i) => ({ t, label: `Test ${i + 1}` })),
  ]
  const stoppedOutput = (errorType: string | null | undefined) =>
    errorType === 'RuntimeError'
      ? 'Crashed before printing an answer'
      : errorType === 'Timeout'
        ? 'Stopped: took too long'
        : errorType === 'MemoryLimitExceeded'
          ? 'Stopped: used too much memory'
          : errorType

  return (
    <div className="stack">
      <header className="page-header">
        <div className="split-header">
          <div>
            <h1>{headline}</h1>
            <p>
              <strong>{data.problemTitle}</strong>
              {total ? ` — ${passedCount} of ${total} tests passed.` : ''}
            </p>
          </div>
          <div className="muted" style={{ fontSize: '0.88rem' }}>
            Attempt {submission.attempt_number} · {formatDate(submission.submitted_at)}
          </div>
        </div>
      </header>

      {data.status === 'runtime_error' && !data.stderr ? (
        <section className="card">
          <p style={{ margin: 0 }}>
            Your program stopped with an error while it ran, for example a division by zero, an index outside an array, or a
            pointer that does not point to anything. Check the lines that run before the first output.
          </p>
        </section>
      ) : null}

      {data.stderr && !allPassed ? (
        <section className="card">
          <div className="card-label">{data.status === 'syntax_error' ? 'Compiler output' : 'Error output'}</div>
          <pre className="stderr-box">{data.stderr}</pre>
        </section>
      ) : null}

      {firstVisibleFail ? (
        <div className="output-compare">
          <div className="output-box">
            <div className="label">Expected</div>
            <code>{display(firstVisibleFail.expected_output_json)}</code>
          </div>
          <div className="output-box">
            <div className="label">Your output</div>
            <code>{firstVisibleFail.error_type && firstVisibleFail.actual_output_json == null ? stoppedOutput(firstVisibleFail.error_type) : display(firstVisibleFail.actual_output_json)}</code>
          </div>
        </div>
      ) : !allPassed && hiddenFails > 0 ? (
        <section className="card">
          <p style={{ margin: 0 }}>
            Your code passed the visible examples but failed {hiddenFails} hidden test{hiddenFails === 1 ? '' : 's'}. Think about edge cases.
          </p>
        </section>
      ) : null}

      {total > 0 && (
        <section className="card" style={{ padding: 0, overflow: 'hidden' }}>
          <table className="table">
            <thead>
              <tr>
                <th>Test</th>
                <th>Type</th>
                <th>Result</th>
              </tr>
            </thead>
            <tbody>
              {ordered.map(({ t, label }) => (
                <tr key={t.test_case_id}>
                  <td>{label}</td>
                  <td>{t.test_type === 'visible' ? 'Visible' : 'Hidden'}</td>
                  <td>
                    <StatusBadge status={t.passed ? 'correct' : 'incorrect'} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>
      )}

      {!allPassed && (
        <section className="card">
          <div className="card-label">What TraceLearn noticed</div>
          {data.pending ? (
            <p className="muted" role="status" style={{ marginTop: '0.55rem' }}>
              Analysing your code… this can take up to a minute.
            </p>
          ) : null}
          {data.timedOut ? (
            <p className="muted" role="status" style={{ marginTop: '0.55rem' }}>
              The analysis is taking longer than expected. You can still use the hints below. Open this attempt again from
              Submissions later to see the result.
            </p>
          ) : null}
          {area ?<h2>{`Possible ${area.toLowerCase()} misunderstanding`}</h2> : null}
          {history?.requires_teacher_review ? (
            <p style={{ marginTop: '0.55rem' }}>Your teacher will review this attempt.</p>
          ) : null}
          <div style={{ marginTop: '1rem' }}>
            <CodeBlock code={submission.source_code} />
          </div>
        </section>
      )}

      {!allPassed && (
        <section className="hint-panel">
          <div className="split-header">
            <div>
              <div className="card-label">{current ? `Hint · Level ${current.level} of ${maxLevel}` : 'Hints'}</div>
              <h2 style={{ margin: 0 }}>{current ? 'Your hints' : 'Need a nudge?'}</h2>
            </div>
          </div>
          {current ? (
            <>
              <div className="hint-levels" aria-hidden>
                {Array.from({ length: maxLevel }, (_, i) => i + 1).map((lvl) => (
                  <div key={lvl} className={`hint-dot${lvl < current.level ? ' done' : lvl === current.level ? ' active' : ''}`} />
                ))}
              </div>
              <HintHistory hints={hints} />
            </>
          ) : null}
          {hintError ? (
            <p className="form-error" role="alert">
              {hintError}
            </p>
          ) : null}
          <div className="btn-row">
            {!current || current.level < maxLevel ? (
              <button type="button" className="btn btn-primary" onClick={() => void nextHint()} disabled={hintBusy}>
                {hintBusy ? 'Loading hint…' : current ? 'Next Hint' : 'Show a hint'}
              </button>
            ) : (
              <span className="badge completed">All hint levels shown</span>
            )}
            <Link className="btn btn-secondary" to={`/student/problem/${encodeURIComponent(submission.problem_id)}`}>
              Try Again
            </Link>
            <Link className="btn btn-ghost" to="/student/progress">
              View Progress
            </Link>
          </div>
        </section>
      )}

      {allPassed && (
        <div className="btn-row">
          <Link className="btn btn-primary" to="/student/practice">
            Choose another problem
          </Link>
          <Link className="btn btn-secondary" to="/student/progress">
            View Progress
          </Link>
        </div>
      )}

    </div>
  )
}
