import { lazy, Suspense, useCallback, useEffect, useMemo, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { ArrowLeft, Play, RotateCcw, Send } from 'lucide-react'
import Button from '../components/Button.jsx'
import Card from '../components/Card.jsx'
import ErrorMessage from '../components/ErrorMessage.jsx'
import Loading from '../components/Loading.jsx'
import Select from '../components/Select.jsx'
import { useAuth } from '../auth/AuthContext.jsx'
import { problemsApi } from '../services/problemsApi.js'
import { submissionsApi } from '../services/submissionsApi.js'
import { loadCodeDraft, saveCodeDraft } from '../services/draftStorage.js'

const CodeEditor = lazy(() => import('../components/CodeEditor.jsx'))

export default function ProblemDetailPage() {
  const { id } = useParams()
  const navigate = useNavigate()
  const { token, user } = useAuth()

  const [problem, setProblem] = useState(null)
  const [languages, setLanguages] = useState([])
  const [language, setLanguage] = useState('')
  const [code, setCode] = useState('')
  const [loading, setLoading] = useState(true)
  const [loadError, setLoadError] = useState('')
  const [actionError, setActionError] = useState('')
  const [runningSample, setRunningSample] = useState(false)
  const [sampleResult, setSampleResult] = useState(null)
  const [submitting, setSubmitting] = useState(false)
  const [draftSaved, setDraftSaved] = useState(false)

  const loadDetail = useCallback(async () => {
    setLoading(true)
    setLoadError('')
    try {
      const [probData, allLangs] = await Promise.all([
        problemsApi.get(token, id),
        submissionsApi.languages(),
      ])
      setProblem(probData)
      setLanguages(Array.isArray(allLangs) ? allLangs : [])
      const enabled = probData?.supported_languages || []
      const initialLang = enabled[0] || allLangs?.[0]?.id || 'python'
      setLanguage(initialLang)
      const langSpec = (allLangs || []).find((item) => item.id === initialLang)
      const starter = probData?.starter_code?.[initialLang] || langSpec?.default_starter_code || ''
      setCode(loadCodeDraft(user?.id, id, initialLang) ?? starter)
    } catch (err) {
      setLoadError(err.message)
    } finally {
      setLoading(false)
    }
  }, [token, id, user?.id])

  useEffect(() => { loadDetail() }, [loadDetail])

  useEffect(() => {
    if (!problem || !user?.id || !language) return undefined

    setDraftSaved(false)
    const timer = window.setTimeout(() => {
      setDraftSaved(saveCodeDraft(user.id, problem.id, language, code))
    }, 400)
    return () => window.clearTimeout(timer)
  }, [code, id, language, problem, user?.id])

  const enabledLanguageOptions = useMemo(() => {
    if (!problem) return []
    const allowed = new Set(problem.supported_languages || [])
    return languages
      .filter((spec) => allowed.size === 0 || allowed.has(spec.id))
      .map((spec) => ({ value: spec.id, label: spec.display_name }))
  }, [problem, languages])

  function getStarterFor(langId) {
    const langSpec = languages.find((item) => item.id === langId)
    return problem?.starter_code?.[langId] || langSpec?.default_starter_code || ''
  }

  function handleLanguageChange(nextLang) {
    setLanguage(nextLang)
    setCode(loadCodeDraft(user?.id, id, nextLang) ?? getStarterFor(nextLang))
    setDraftSaved(false)
    setSampleResult(null)
    setActionError('')
  }

  async function handleSampleRun() {
    setActionError('')
    setSampleResult(null)
    if (!code.trim()) {
      setActionError('Write some code before running sample tests.')
      return
    }
    setRunningSample(true)
    try {
      const res = await submissionsApi.sampleRun(token, problem.id, {
        language,
        source_code: code,
      })
      setSampleResult(res)
    } catch (err) {
      setActionError(err.message)
    } finally {
      setRunningSample(false)
    }
  }

  async function handleSubmit(event) {
    event.preventDefault()
    setActionError('')
    if (!code.trim()) {
      setActionError('Write a solution before submitting.')
      return
    }
    setSubmitting(true)
    try {
      const created = await submissionsApi.create(token, {
        problem_id: problem.id,
        language,
        source_code: code,
      })
      navigate(`/submissions/${created.id}`)
    } catch (err) {
      setActionError(err.message)
    } finally {
      setSubmitting(false)
    }
  }

  if (loading) return <div className="dashboard-page"><Loading label="Loading problem workspace…" /></div>
  if (loadError || !problem) {
    return (
      <div className="dashboard-page">
        <ErrorMessage title="Problem not available">{loadError || 'Problem not found.'}</ErrorMessage>
        <Link className="text-link" to="/problems">Return to problems</Link>
      </div>
    )
  }

  return (
    <div className="dashboard-page">
      <div className="problem-breadcrumb">
        <Link to="/problems"><ArrowLeft size={15} /> All problems</Link>
        <span>/</span>
        <span>{problem.title}</span>
      </div>

      <div className="problem-workspace">
        <article className="problem-description">
          <header className="problem-detail-heading">
            <p className="eyebrow">Problem #{problem.id}</p>
            <h1>{problem.title}</h1>
            <div className="problem-card__meta">
              <span className={`difficulty difficulty--${problem.difficulty}`}>{problem.difficulty}</span>
              <span>{problem.time_limit_ms} ms</span>
              <span>{Math.round(problem.memory_limit_kb / 1024)} MB</span>
              <span>Max {problem.max_score} pts ({problem.scoring_mode})</span>
            </div>
          </header>

          <Card title="Description">
            <p className="problem-copy">{problem.description}</p>
          </Card>

          {problem.input_format && (
            <Card title="Input format">
              <pre className="constraints">{problem.input_format}</pre>
            </Card>
          )}

          {problem.output_format && (
            <Card title="Output format">
              <pre className="constraints">{problem.output_format}</pre>
            </Card>
          )}

          {problem.constraints && (
            <Card title="Constraints">
              <pre className="constraints">{problem.constraints}</pre>
            </Card>
          )}

          {problem.examples?.length > 0 && (
            <Card title="Examples">
              {problem.examples.map((ex, idx) => (
                <div className="sample-grid" key={idx} style={{ marginBottom: idx < problem.examples.length - 1 ? '14px' : 0 }}>
                  <div><strong>Input {idx + 1}</strong><pre>{ex.input}</pre></div>
                  <div><strong>Expected output</strong><pre>{ex.output}</pre></div>
                  {ex.explanation && <p className="field__hint" style={{ gridColumn: '1 / -1' }}>{ex.explanation}</p>}
                </div>
              ))}
            </Card>
          )}

          {problem.public_test_cases?.length > 0 && (
            <Card title="Public sample test cases" description="Used by Run Samples">
              {problem.public_test_cases.map((tc, idx) => (
                <div className="sample-grid" key={tc.id} style={{ marginBottom: idx < problem.public_test_cases.length - 1 ? '14px' : 0 }}>
                  <div><strong>Sample #{idx + 1} Input</strong><pre>{tc.input_data}</pre></div>
                  <div><strong>Expected output</strong><pre>{tc.expected_output}</pre></div>
                </div>
              ))}
            </Card>
          )}
        </article>

        <section className="editor-panel" aria-label="Code submission editor">
          <Card className="editor-card">
            <div className="editor-toolbar">
              <Select
                id="language-select"
                label="Programming language"
                options={enabledLanguageOptions}
                value={language}
                onChange={(event) => handleLanguageChange(event.target.value)}
              />
              <span className="editor-toolbar__label">Judge0 Sandbox</span>
            </div>
            <form onSubmit={handleSubmit}>
              <Suspense fallback={<Loading label="Loading code editor…" />}>
                <CodeEditor
                  language={language}
                  code={code}
                  onChange={(nextCode) => { setCode(nextCode); setDraftSaved(false) }}
                />
              </Suspense>
              {draftSaved && <p className="field__hint" role="status">Draft saved on this device.</p>}
              {actionError && <ErrorMessage title="Execution error">{actionError}</ErrorMessage>}
              <div className="editor-actions">
                <Button variant="secondary" type="button" onClick={() => setCode(getStarterFor(language))}>
                  <RotateCcw size={14} /> Reset starter
                </Button>
                <Button
                  variant="secondary"
                  type="button"
                  disabled={runningSample || submitting || !enabledLanguageOptions.length}
                  onClick={handleSampleRun}
                >
                  <Play size={14} /> {runningSample ? 'Running samples…' : 'Run samples'}
                </Button>
                <Button type="submit" disabled={submitting || runningSample || !enabledLanguageOptions.length}>
                  {submitting ? 'Submitting…' : 'Submit solution'} <Send size={14} />
                </Button>
              </div>
            </form>
          </Card>

          {sampleResult && (
            <Card
              title={`Sample Run: ${sampleResult.verdict}`}
              description={`${sampleResult.passed_test_cases} / ${sampleResult.total_test_cases} public sample(s) passed`}
            >
              {sampleResult.compile_output && (
                <div style={{ marginBottom: '12px' }}>
                  <strong>Compiler output</strong>
                  <pre className="constraints">{sampleResult.compile_output}</pre>
                </div>
              )}
              {sampleResult.results?.map((item, idx) => (
                <div className="sample-grid" key={item.test_case_id} style={{ marginBottom: '12px' }}>
                  <div>
                    <strong>Sample #{idx + 1} · {item.verdict}</strong>
                    <pre>{item.input_data}</pre>
                  </div>
                  <div>
                    <strong>
                      Actual vs Expected
                      {item.execution_time_ms !== null && item.execution_time_ms !== undefined ? ` (${item.execution_time_ms} ms)` : ''}
                    </strong>
                    <pre>{item.actual_output ?? item.error_output ?? '(no output)'}</pre>
                  </div>
                </div>
              ))}
            </Card>
          )}
        </section>
      </div>
    </div>
  )
}
