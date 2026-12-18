import { useCallback, useEffect, useRef, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { ArrowLeft, CheckCircle2, Clock3, Cpu, FileCode2, RefreshCw, Sparkles } from 'lucide-react'
import Button from '../components/Button.jsx'
import Card from '../components/Card.jsx'
import EmptyState from '../components/EmptyState.jsx'
import ErrorMessage from '../components/ErrorMessage.jsx'
import Input from '../components/Input.jsx'
import Loading from '../components/Loading.jsx'
import { useAuth } from '../auth/AuthContext.jsx'
import { submissionsApi } from '../services/submissionsApi.js'

const MAX_POLL_ATTEMPTS = 45
const POLL_INTERVAL_MS = 2000

export default function SubmissionResultPage() {
  const { id } = useParams()
  const { token, user } = useAuth()
  const isStaff = user?.role === 'teacher' || user?.role === 'admin'

  const [submission, setSubmission] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [actionError, setActionError] = useState('')
  const [actionNotice, setActionNotice] = useState('')
  const [pollingTimedOut, setPollingTimedOut] = useState(false)
  const [overrideScore, setOverrideScore] = useState('')
  const [overrideReason, setOverrideReason] = useState('')
  const [busyAction, setBusyAction] = useState('')
  const pollCountRef = useRef(0)

  const fetchDetail = useCallback(async ({ silent = false } = {}) => {
    if (!silent) setLoading(true)
    setError('')
    try {
      const data = await submissionsApi.get(token, id)
      setSubmission(data)
      if (data.override_score !== null && data.override_score !== undefined) {
        setOverrideScore(String(data.override_score))
      }
      if (data.override_reason) {
        setOverrideReason(data.override_reason)
      }
      return data
    } catch (err) {
      setError(err.message)
      return null
    } finally {
      if (!silent) setLoading(false)
    }
  }, [token, id])

  useEffect(() => {
    pollCountRef.current = 0
    setPollingTimedOut(false)
    fetchDetail()
  }, [fetchDetail])

  useEffect(() => {
    if (!submission) return
    const isPending = submission.status === 'queued' || submission.status === 'running'
    if (!isPending) return
    if (pollCountRef.current >= MAX_POLL_ATTEMPTS) {
      setPollingTimedOut(true)
      return
    }
    const timer = setTimeout(() => {
      pollCountRef.current += 1
      fetchDetail({ silent: true })
    }, POLL_INTERVAL_MS)
    return () => clearTimeout(timer)
  }, [submission, fetchDetail])

  async function handleReleaseToggle() {
    if (!submission) return
    setActionError('')
    setActionNotice('')
    setBusyAction('release')
    try {
      await submissionsApi.setRelease(token, submission.id, !submission.is_released)
      await fetchDetail({ silent: true })
      setActionNotice(submission.is_released ? 'Results revoked from student view.' : 'Results released to student.')
    } catch (err) {
      setActionError(err.message)
    } finally {
      setBusyAction('')
    }
  }

  async function handleOverrideSubmit(event) {
    event.preventDefault()
    if (!submission) return
    setActionError('')
    setActionNotice('')
    const numeric = Number(overrideScore)
    if (!Number.isFinite(numeric) || numeric < 0 || numeric > submission.max_score) {
      setActionError(`Override score must be between 0 and ${submission.max_score}.`)
      return
    }
    if (overrideReason.trim().length < 3) {
      setActionError('Provide an override reason (at least 3 characters).')
      return
    }
    setBusyAction('override')
    try {
      await submissionsApi.overrideScore(token, submission.id, {
        override_score: numeric,
        override_reason: overrideReason.trim(),
      })
      await fetchDetail({ silent: true })
      setActionNotice('Score override saved.')
    } catch (err) {
      setActionError(err.message)
    } finally {
      setBusyAction('')
    }
  }

  async function handleAiEvaluate() {
    if (!submission) return
    setActionError('')
    setActionNotice('')
    setBusyAction('ai')
    try {
      await submissionsApi.triggerAiEvaluate(token, submission.id)
      await fetchDetail({ silent: true })
      setActionNotice('AI evaluation completed.')
    } catch (err) {
      setActionError(err.message)
    } finally {
      setBusyAction('')
    }
  }

  if (loading) return <div className="dashboard-page"><Loading label="Loading submission result…" /></div>
  if (error || !submission) {
    return (
      <div className="dashboard-page">
        <Card>
          <EmptyState
            title="Submission unavailable"
            description={error || 'This submission could not be loaded.'}
            action={<Button as={Link} to="/submissions" variant="secondary">Back to history</Button>}
          />
        </Card>
      </div>
    )
  }

  const isPending = submission.status === 'queued' || submission.status === 'running'
  const masked = Boolean(submission.results_pending_release)
  const accepted = !masked && submission.verdict === 'AC'
  const displayVerdict = masked ? 'Pending release' : isPending ? submission.status.toUpperCase() : submission.verdict

  return (
    <div className="dashboard-page">
      <div className="problem-breadcrumb">
        <Link to="/submissions"><ArrowLeft size={15} /> Submission history</Link>
        <span>/</span>
        <span>Submission #{submission.id}</span>
      </div>

      <Card className={`result-hero${accepted ? ' result-hero--accepted' : ''}`}>
        <div className="result-hero__icon">{accepted ? <CheckCircle2 size={28} /> : <Clock3 size={28} />}</div>
        <div>
          <p className="eyebrow">Submission #{submission.id} · Status: {submission.status}</p>
          <h1>{displayVerdict}</h1>
          <p>
            <Link className="text-link" to={`/problems/${submission.problem_id}`}>Problem #{submission.problem_id}</Link>
            <span> · </span>
            {submission.language}
          </p>
        </div>
        <div style={{ display: 'flex', gap: '10px', alignItems: 'center' }}>
          <span className={`verdict ${accepted ? 'verdict--accepted' : masked || isPending ? 'verdict--pending' : 'verdict--wrong'}`}>
            {displayVerdict}
          </span>
          <Button size="small" variant="secondary" onClick={() => { pollCountRef.current = 0; setPollingTimedOut(false); fetchDetail({ silent: true }) }}>
            <RefreshCw size={14} /> Refresh
          </Button>
        </div>
      </Card>

      {isPending && (
        <p className="form-success" role="status">
          {pollingTimedOut
            ? 'Still processing in background. Click Refresh to check for updates.'
            : 'Evaluating submission in Judge0 sandbox…'}
        </p>
      )}
      {actionNotice && <p className="form-success" role="status">{actionNotice}</p>}
      {actionError && <ErrorMessage title="Action failed">{actionError}</ErrorMessage>}

      <section className="metrics-grid result-metrics" aria-label="Submission metrics">
        <Card className="metric-card">
          <div className="metric-card__head">Score <FileCode2 size={16} /></div>
          <strong>{masked ? 'Pending' : `${submission.score ?? '—'} / ${submission.max_score}`}</strong>
          <small>
            {masked
              ? 'Results awaiting instructor release'
              : `${submission.passed_test_cases ?? 0} / ${submission.total_test_cases ?? 0} test cases passed`}
          </small>
        </Card>
        <Card className="metric-card">
          <div className="metric-card__head">Execution time <Clock3 size={16} /></div>
          <strong>{masked || submission.execution_time_ms === null || submission.execution_time_ms === undefined ? '—' : `${submission.execution_time_ms} ms`}</strong>
          <small>Peak test-case runtime</small>
        </Card>
        <Card className="metric-card">
          <div className="metric-card__head">Memory used <Cpu size={16} /></div>
          <strong>{masked || submission.memory_used_kb === null || submission.memory_used_kb === undefined ? '—' : `${submission.memory_used_kb} KB`}</strong>
          <small>Peak sandbox memory</small>
        </Card>
      </section>

      {isStaff && (
        <Card title="Instructor moderation" description={`Release status: ${submission.is_released ? 'Released' : 'Hidden from student'}`}>
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: '12px', marginBottom: '16px' }}>
            <Button variant="secondary" disabled={busyAction === 'release'} onClick={handleReleaseToggle}>
              {submission.is_released ? 'Revoke results' : 'Release results'}
            </Button>
            <Button variant="secondary" disabled={isPending || busyAction === 'ai'} onClick={handleAiEvaluate}>
              <Sparkles size={14} /> {busyAction === 'ai' ? 'Running AI review…' : 'Run AI evaluation'}
            </Button>
          </div>
          <form className="problem-filters" onSubmit={handleOverrideSubmit}>
            <Input
              id="override-score"
              label={`Override score (0–${submission.max_score})`}
              type="number"
              step="0.01"
              min="0"
              max={submission.max_score}
              value={overrideScore}
              onChange={(e) => setOverrideScore(e.target.value)}
            />
            <Input
              id="override-reason"
              label="Override reason"
              type="text"
              placeholder="Explain manual grade adjustment"
              value={overrideReason}
              onChange={(e) => setOverrideReason(e.target.value)}
            />
            <Button type="submit" disabled={busyAction === 'override'}>
              {busyAction === 'override' ? 'Saving…' : 'Save override'}
            </Button>
          </form>
        </Card>
      )}

      {!masked && submission.compile_output && (
        <Card title="Compiler output">
          <pre className="constraints">{submission.compile_output}</pre>
        </Card>
      )}

      {submission.error_message && (
        <Card title="Status note">
          <pre className="constraints">{submission.error_message}</pre>
        </Card>
      )}

      {!masked && submission.test_results?.length > 0 && (
        <Card title="Test case outcomes" description="Hidden test inputs and outputs are protected from student view">
          <div className="dashboard-list">
            {submission.test_results.map((tc, idx) => (
              <div className="dashboard-list__item" key={tc.id}>
                <span className="dashboard-list__main">
                  <strong>
                    Case #{idx + 1} {tc.is_hidden ? '(Hidden)' : '(Public)'} · {tc.verdict}
                  </strong>
                  <small>
                    {tc.execution_time_ms !== null && tc.execution_time_ms !== undefined ? `${tc.execution_time_ms} ms` : '—'}
                    {tc.memory_used_kb !== null && tc.memory_used_kb !== undefined ? ` · ${tc.memory_used_kb} KB` : ''}
                  </small>
                  {(!tc.is_hidden || isStaff) && (tc.actual_output || tc.error_output) && (
                    <pre className="constraints" style={{ marginTop: '6px' }}>
                      {tc.actual_output || tc.error_output}
                    </pre>
                  )}
                </span>
                <span className={`verdict ${tc.passed ? 'verdict--accepted' : 'verdict--wrong'}`}>
                  {tc.verdict}
                </span>
              </div>
            ))}
          </div>
        </Card>
      )}

      {!masked && submission.ai_evaluation && (
        <Card
          title={`AI Evaluation (${submission.ai_evaluation.provider_name} / ${submission.ai_evaluation.model_name})`}
          description={`Status: ${submission.ai_evaluation.status}${submission.ai_evaluation.overall_score !== null && submission.ai_evaluation.overall_score !== undefined ? ` · Score: ${submission.ai_evaluation.overall_score}/100` : ''}`}
        >
          {submission.ai_evaluation.feedback_summary && <p className="problem-copy">{submission.ai_evaluation.feedback_summary}</p>}
          {submission.ai_evaluation.strengths?.length > 0 && (
            <p className="field__hint"><strong>Strengths:</strong> {submission.ai_evaluation.strengths.join(' · ')}</p>
          )}
          {submission.ai_evaluation.improvements?.length > 0 && (
            <p className="field__hint"><strong>Improvements:</strong> {submission.ai_evaluation.improvements.join(' · ')}</p>
          )}
          {submission.ai_evaluation.suspicious_patterns?.length > 0 && (
            <p className="field__error"><strong>Flags:</strong> {submission.ai_evaluation.suspicious_patterns.join(' · ')}</p>
          )}
        </Card>
      )}

      <Card title="Source code" description="Submitted source">
        <pre className="source-preview">{submission.source_code}</pre>
      </Card>

      <div className="result-actions">
        <Button as={Link} to="/problems" variant="secondary">Browse problems</Button>
        <Button as={Link} to="/submissions">View history</Button>
      </div>
    </div>
  )
}
