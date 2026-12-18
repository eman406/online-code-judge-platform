import { useCallback, useEffect, useState } from 'react'
import { Check, Eye, EyeOff, FlaskConical, Pencil, Plus, Search, Trash2, X } from 'lucide-react'
import Button from '../components/Button.jsx'
import Card from '../components/Card.jsx'
import ConfirmDialog from '../components/ConfirmDialog.jsx'
import EmptyState from '../components/EmptyState.jsx'
import ErrorMessage from '../components/ErrorMessage.jsx'
import Input from '../components/Input.jsx'
import Loading from '../components/Loading.jsx'
import Select from '../components/Select.jsx'
import Table from '../components/Table.jsx'
import { useAuth } from '../auth/AuthContext.jsx'
import { problemsApi } from '../services/problemsApi.js'
import { submissionsApi } from '../services/submissionsApi.js'
import { testCasesApi } from '../services/testCasesApi.js'

const ALL_LANGUAGES = ['python', 'cpp', 'java', 'javascript']
const PAGE_SIZE = 20

const blankProblem = () => ({
  title: '',
  slug: '',
  difficulty: 'easy',
  description: '',
  constraints: '',
  input_format: '',
  output_format: '',
  examples: [{ input: '', output: '', explanation: '' }],
  time_limit_ms: 2000,
  memory_limit_kb: 262144,
  output_limit_kb: 1024,
  max_score: 100,
  scoring_mode: 'partial',
  execution_weight: 0.8,
  ai_weight: 0.2,
  auto_release_results: true,
  supported_languages: ['python', 'cpp', 'java', 'javascript'],
  starter_code: {},
  reference_solutions: {},
  is_published: false,
})

function ProblemDialog({ initial, onCancel, onSave, busy }) {
  const [form, setForm] = useState(() => {
    if (!initial) return blankProblem()
    return {
      ...blankProblem(),
      ...initial,
      constraints: initial.constraints || '',
      input_format: initial.input_format || '',
      output_format: initial.output_format || '',
      examples: initial.examples?.length ? initial.examples : [{ input: '', output: '', explanation: '' }],
      starter_code: initial.starter_code || {},
      reference_solutions: initial.reference_solutions || {},
    }
  })
  const [errors, setErrors] = useState({})
  const [activeCodeLang, setActiveCodeLang] = useState(form.supported_languages?.[0] || 'python')

  function setField(field, value) {
    setForm((current) => ({ ...current, [field]: value }))
  }

  function toggleLanguage(lang) {
    const current = form.supported_languages || []
    const next = current.includes(lang)
      ? current.filter((item) => item !== lang)
      : [...current, lang]
    setField('supported_languages', next)
    if (next.length > 0 && !next.includes(activeCodeLang)) {
      setActiveCodeLang(next[0])
    }
  }

  function submit(event) {
    event.preventDefault()
    const next = {}
    if (form.title.trim().length < 3) next.title = 'Use at least 3 characters.'
    if (form.description.trim().length < 10) next.description = 'Description must be at least 10 characters.'
    if (!form.supported_languages?.length) next.supported_languages = 'Select at least one language.'
    const execW = Number(form.execution_weight)
    const aiW = Number(form.ai_weight)
    if (!Number.isFinite(execW) || execW < 0 || !Number.isFinite(aiW) || aiW < 0 || execW + aiW <= 0) {
      next.weights = 'execution_weight + ai_weight must be greater than 0.'
    }
    setErrors(next)
    if (Object.keys(next).length) return

    const cleanedExamples = (form.examples || [])
      .filter((item) => item.input.trim() || item.output.trim())
      .map((item) => ({
        input: item.input,
        output: item.output,
        explanation: item.explanation?.trim() ? item.explanation.trim() : null,
      }))

    const payload = {
      title: form.title.trim(),
      difficulty: form.difficulty,
      description: form.description,
      constraints: form.constraints.trim() || null,
      input_format: form.input_format.trim() || null,
      output_format: form.output_format.trim() || null,
      examples: cleanedExamples,
      time_limit_ms: Number(form.time_limit_ms),
      memory_limit_kb: Number(form.memory_limit_kb),
      output_limit_kb: Number(form.output_limit_kb),
      max_score: Number(form.max_score),
      scoring_mode: form.scoring_mode,
      execution_weight: execW,
      ai_weight: aiW,
      auto_release_results: Boolean(form.auto_release_results),
      supported_languages: form.supported_languages,
      starter_code: form.starter_code || {},
      reference_solutions: form.reference_solutions || {},
    }
    if (!initial) {
      if (form.slug.trim()) payload.slug = form.slug.trim().toLowerCase()
      payload.is_published = Boolean(form.is_published)
    }
    onSave(payload)
  }

  return (
    <div className="dialog-backdrop">
      <section className="problem-dialog" role="dialog" aria-modal="true" aria-labelledby="problem-dialog-title">
        <header className="problem-dialog__header">
          <div>
            <p className="eyebrow">Problem editor</p>
            <h2 id="problem-dialog-title">{initial ? `Edit #${initial.id}: ${initial.title}` : 'Create a problem'}</h2>
          </div>
          <Button variant="ghost" aria-label="Close problem editor" onClick={onCancel}>×</Button>
        </header>

        <form className="problem-editor-form" onSubmit={submit} noValidate>
          <div className="form-grid">
            <Input
              id="problem-title"
              label="Problem title"
              value={form.title}
              maxLength={200}
              error={errors.title}
              onChange={(e) => setField('title', e.target.value)}
            />
            {!initial && (
              <Input
                id="problem-slug"
                label="Slug (optional)"
                value={form.slug}
                placeholder="auto-generated-if-blank"
                maxLength={220}
                onChange={(e) => setField('slug', e.target.value)}
              />
            )}
            <Select
              id="problem-difficulty"
              label="Difficulty"
              value={form.difficulty}
              onChange={(e) => setField('difficulty', e.target.value)}
              options={[
                { value: 'easy', label: 'Easy' },
                { value: 'medium', label: 'Medium' },
                { value: 'hard', label: 'Hard' },
              ]}
            />
          </div>

          <label className="field">
            <span className="field__label">Problem description</span>
            <textarea
              className="field__control field__textarea"
              rows="4"
              value={form.description}
              onChange={(e) => setField('description', e.target.value)}
            />
            {errors.description && <span className="field__error">{errors.description}</span>}
          </label>

          <label className="field">
            <span className="field__label">Constraints</span>
            <textarea
              className="field__control field__textarea"
              rows="2"
              value={form.constraints}
              onChange={(e) => setField('constraints', e.target.value)}
            />
          </label>

          <div className="form-grid">
            <label className="field">
              <span className="field__label">Input format</span>
              <textarea
                className="field__control field__textarea"
                rows="2"
                value={form.input_format}
                onChange={(e) => setField('input_format', e.target.value)}
              />
            </label>
            <label className="field">
              <span className="field__label">Output format</span>
              <textarea
                className="field__control field__textarea"
                rows="2"
                value={form.output_format}
                onChange={(e) => setField('output_format', e.target.value)}
              />
            </label>
          </div>

          <div className="form-grid">
            <Input
              id="problem-time-limit"
              label="Time limit (ms)"
              type="number"
              min={100}
              max={30000}
              value={form.time_limit_ms}
              onChange={(e) => setField('time_limit_ms', e.target.value)}
            />
            <Input
              id="problem-mem-limit"
              label="Memory limit (KB)"
              type="number"
              min={16384}
              max={1048576}
              value={form.memory_limit_kb}
              onChange={(e) => setField('memory_limit_kb', e.target.value)}
            />
            <Input
              id="problem-out-limit"
              label="Output limit (KB)"
              type="number"
              min={16}
              max={16384}
              value={form.output_limit_kb}
              onChange={(e) => setField('output_limit_kb', e.target.value)}
            />
          </div>

          <div className="form-grid">
            <Input
              id="problem-max-score"
              label="Max score"
              type="number"
              min={1}
              max={1000}
              value={form.max_score}
              onChange={(e) => setField('max_score', e.target.value)}
            />
            <Select
              id="problem-scoring-mode"
              label="Scoring mode"
              value={form.scoring_mode}
              onChange={(e) => setField('scoring_mode', e.target.value)}
              options={[
                { value: 'partial', label: 'Partial' },
                { value: 'all_or_nothing', label: 'All or nothing' },
              ]}
            />
            <Input
              id="problem-exec-weight"
              label="Execution weight"
              type="number"
              step="0.1"
              min={0}
              max={10}
              value={form.execution_weight}
              onChange={(e) => setField('execution_weight', e.target.value)}
            />
            <Input
              id="problem-ai-weight"
              label="AI weight"
              type="number"
              step="0.1"
              min={0}
              max={10}
              value={form.ai_weight}
              onChange={(e) => setField('ai_weight', e.target.value)}
            />
          </div>
          {errors.weights && <span className="field__error">{errors.weights}</span>}

          <div>
            <span className="field__label">Supported languages</span>
            <div style={{ display: 'flex', gap: '16px', flexWrap: 'wrap', marginTop: '6px' }}>
              {ALL_LANGUAGES.map((lang) => (
                <label className="checkbox-field" key={lang}>
                  <input
                    type="checkbox"
                    checked={(form.supported_languages || []).includes(lang)}
                    onChange={() => toggleLanguage(lang)}
                  />
                  <span>{lang}</span>
                </label>
              ))}
            </div>
            {errors.supported_languages && <span className="field__error">{errors.supported_languages}</span>}
          </div>

          <div className="form-grid">
            <Select
              id="code-template-lang"
              label="Starter / Reference language"
              value={activeCodeLang}
              onChange={(e) => setActiveCodeLang(e.target.value)}
              options={ALL_LANGUAGES.map((lang) => ({ value: lang, label: lang }))}
            />
          </div>
          <div className="form-grid">
            <label className="field">
              <span className="field__label">Starter code ({activeCodeLang})</span>
              <textarea
                className="field__control field__textarea"
                rows="3"
                value={form.starter_code?.[activeCodeLang] || ''}
                onChange={(e) =>
                  setField('starter_code', { ...(form.starter_code || {}), [activeCodeLang]: e.target.value })
                }
              />
            </label>
            <label className="field">
              <span className="field__label">Reference solution ({activeCodeLang})</span>
              <textarea
                className="field__control field__textarea"
                rows="3"
                value={form.reference_solutions?.[activeCodeLang] || ''}
                onChange={(e) =>
                  setField('reference_solutions', { ...(form.reference_solutions || {}), [activeCodeLang]: e.target.value })
                }
              />
            </label>
          </div>

          <div className="test-case-editor">
            <div className="test-case-editor__header">
              <div>
                <h3>Statement examples</h3>
                <p>Visible examples shown on the problem description.</p>
              </div>
              <Button
                size="small"
                variant="secondary"
                type="button"
                onClick={() => setField('examples', [...(form.examples || []), { input: '', output: '', explanation: '' }])}
              >
                <Plus size={14} /> Add example
              </Button>
            </div>
            {(form.examples || []).map((ex, index) => (
              <div className="test-case-row" key={index}>
                <label className="field">
                  <span className="field__label">Input {index + 1}</span>
                  <textarea
                    className="field__control field__textarea"
                    rows="2"
                    value={ex.input}
                    onChange={(e) =>
                      setField(
                        'examples',
                        form.examples.map((item, i) => (i === index ? { ...item, input: e.target.value } : item)),
                      )
                    }
                  />
                </label>
                <label className="field">
                  <span className="field__label">Output {index + 1}</span>
                  <textarea
                    className="field__control field__textarea"
                    rows="2"
                    value={ex.output}
                    onChange={(e) =>
                      setField(
                        'examples',
                        form.examples.map((item, i) => (i === index ? { ...item, output: e.target.value } : item)),
                      )
                    }
                  />
                </label>
                {form.examples.length > 1 && (
                  <Button
                    variant="ghost"
                    size="small"
                    type="button"
                    aria-label={`Remove example ${index + 1}`}
                    onClick={() => setField('examples', form.examples.filter((_, i) => i !== index))}
                  >
                    <Trash2 size={15} />
                  </Button>
                )}
              </div>
            ))}
          </div>

          <label className="checkbox-field">
            <input
              type="checkbox"
              checked={Boolean(form.auto_release_results)}
              onChange={(e) => setField('auto_release_results', e.target.checked)}
            />
            <span>Automatically release submission results to students</span>
          </label>

          {!initial && (
            <label className="checkbox-field">
              <input
                type="checkbox"
                checked={Boolean(form.is_published)}
                onChange={(e) => setField('is_published', e.target.checked)}
              />
              <span>Publish problem immediately</span>
            </label>
          )}

          <div className="problem-dialog__actions">
            <Button type="button" variant="secondary" onClick={onCancel}>Cancel</Button>
            <Button type="submit" disabled={busy}>
              {busy ? 'Saving…' : initial ? 'Save changes' : 'Create problem'}
            </Button>
          </div>
        </form>
      </section>
    </div>
  )
}

function TestCaseManagerDialog({ problem, token, onClose }) {
  const [cases, setCases] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [editingCase, setEditingCase] = useState(null)
  const [form, setForm] = useState({
    input_data: '',
    expected_output: '',
    is_hidden: true,
    points: 10,
    order_index: 0,
    explanation: '',
  })
  const [busy, setBusy] = useState(false)

  const loadCases = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      const list = await testCasesApi.list(token, problem.id, { skip: 0, limit: 200 })
      setCases(Array.isArray(list) ? list : [])
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }, [token, problem.id])

  useEffect(() => { loadCases() }, [loadCases])

  function startEdit(tc) {
    setEditingCase(tc)
    setForm({
      input_data: tc.input_data,
      expected_output: tc.expected_output,
      is_hidden: tc.is_hidden,
      points: tc.points,
      order_index: tc.order_index,
      explanation: tc.explanation || '',
    })
  }

  function resetForm() {
    setEditingCase(null)
    setForm({
      input_data: '',
      expected_output: '',
      is_hidden: true,
      points: 10,
      order_index: cases.length,
      explanation: '',
    })
  }

  async function handleSaveCase(event) {
    event.preventDefault()
    setError('')
    setBusy(true)
    try {
      const payload = {
        input_data: form.input_data,
        expected_output: form.expected_output,
        is_hidden: Boolean(form.is_hidden),
        points: Number(form.points),
        order_index: Number(form.order_index),
        explanation: form.explanation.trim() || null,
      }
      if (editingCase) {
        await testCasesApi.update(token, editingCase.id, payload)
      } else {
        await testCasesApi.create(token, problem.id, payload)
      }
      resetForm()
      await loadCases()
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  async function handleReview(tcId, approval_status) {
    setError('')
    try {
      await testCasesApi.review(token, tcId, { approval_status })
      await loadCases()
    } catch (err) {
      setError(err.message)
    }
  }

  async function handleDelete(tcId) {
    setError('')
    try {
      await testCasesApi.remove(token, tcId)
      await loadCases()
    } catch (err) {
      setError(err.message)
    }
  }

  return (
    <div className="dialog-backdrop">
      <section className="problem-dialog" role="dialog" aria-modal="true" aria-labelledby="tc-dialog-title">
        <header className="problem-dialog__header">
          <div>
            <p className="eyebrow">Test cases · Problem #{problem.id}</p>
            <h2 id="tc-dialog-title">{problem.title}</h2>
          </div>
          <Button variant="ghost" aria-label="Close test cases" onClick={onClose}>×</Button>
        </header>

        {error && <ErrorMessage title="Test case error">{error}</ErrorMessage>}

        <form className="problem-editor-form" onSubmit={handleSaveCase}>
          <div className="form-grid">
            <label className="field">
              <span className="field__label">Input data</span>
              <textarea
                className="field__control field__textarea"
                rows="2"
                value={form.input_data}
                onChange={(e) => setForm({ ...form, input_data: e.target.value })}
              />
            </label>
            <label className="field">
              <span className="field__label">Expected output</span>
              <textarea
                className="field__control field__textarea"
                rows="2"
                value={form.expected_output}
                onChange={(e) => setForm({ ...form, expected_output: e.target.value })}
              />
            </label>
          </div>
          <div className="form-grid">
            <Input
              id="tc-points"
              label="Points"
              type="number"
              min={0}
              max={1000}
              value={form.points}
              onChange={(e) => setForm({ ...form, points: e.target.value })}
            />
            <Input
              id="tc-order"
              label="Order index"
              type="number"
              min={0}
              value={form.order_index}
              onChange={(e) => setForm({ ...form, order_index: e.target.value })}
            />
            <Input
              id="tc-explanation"
              label="Explanation (optional)"
              type="text"
              value={form.explanation}
              onChange={(e) => setForm({ ...form, explanation: e.target.value })}
            />
          </div>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '10px' }}>
            <label className="checkbox-field">
              <input
                type="checkbox"
                checked={Boolean(form.is_hidden)}
                onChange={(e) => setForm({ ...form, is_hidden: e.target.checked })}
              />
              <span>Hidden test case (never shown to students)</span>
            </label>
            <div style={{ display: 'flex', gap: '8px' }}>
              {editingCase && <Button type="button" variant="secondary" onClick={resetForm}>Cancel edit</Button>}
              <Button type="submit" disabled={busy}>
                {busy ? 'Saving…' : editingCase ? 'Update test case' : 'Add test case'}
              </Button>
            </div>
          </div>
        </form>

        <div style={{ marginTop: '18px' }}>
          {loading ? (
            <Loading label="Loading test cases…" />
          ) : cases.length ? (
            <div className="dashboard-list">
              {cases.map((tc) => (
                <div className="dashboard-list__item" key={tc.id}>
                  <span className="dashboard-list__main">
                    <strong>
                      #{tc.order_index} · {tc.is_hidden ? 'Hidden' : 'Public'} · {tc.points} pts · {tc.approval_status}
                    </strong>
                    <small>In: {tc.input_data.slice(0, 60)} | Out: {tc.expected_output.slice(0, 60)}</small>
                  </span>
                  <div className="table-actions">
                    {tc.approval_status !== 'approved' && (
                      <Button size="small" variant="secondary" aria-label={`Approve test case ${tc.id}`} onClick={() => handleReview(tc.id, 'approved')}>
                        <Check size={14} />
                      </Button>
                    )}
                    {tc.approval_status !== 'rejected' && (
                      <Button size="small" variant="ghost" aria-label={`Reject test case ${tc.id}`} onClick={() => handleReview(tc.id, 'rejected')}>
                        <X size={14} />
                      </Button>
                    )}
                    <Button size="small" variant="secondary" aria-label={`Edit test case ${tc.id}`} onClick={() => startEdit(tc)}>
                      <Pencil size={14} />
                    </Button>
                    <Button size="small" variant="ghost" aria-label={`Delete test case ${tc.id}`} onClick={() => handleDelete(tc.id)}>
                      <Trash2 size={14} />
                    </Button>
                  </div>
                </div>
              ))}
            </div>
          ) : (
            <EmptyState title="No test cases yet" description="Add public sample and hidden grading test cases above." />
          )}
        </div>
      </section>
    </div>
  )
}

export default function ProblemManagementPage() {
  const { token, user } = useAuth()
  const [problems, setProblems] = useState([])
  const [total, setTotal] = useState(0)
  const [page, setPage] = useState(0)
  const [query, setQuery] = useState('')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [editing, setEditing] = useState(null)
  const [savingProblem, setSavingProblem] = useState(false)
  const [confirming, setConfirming] = useState(null)
  const [managingCasesFor, setManagingCasesFor] = useState(null)

  const loadProblems = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      const res = await problemsApi.list(token, {
        skip: page * PAGE_SIZE,
        limit: PAGE_SIZE,
        search: query.trim() || undefined,
        mine: user?.role === 'teacher',
      })
      setProblems(res?.items || [])
      setTotal(res?.total || 0)
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }, [token, page, query, user?.role])

  useEffect(() => {
    const timer = setTimeout(() => { loadProblems() }, 200)
    return () => clearTimeout(timer)
  }, [loadProblems])

  async function openEditor(problemId) {
    setError('')
    if (!problemId) {
      setEditing({ ...blankProblem(), id: null })
      return
    }
    try {
      const detail = await problemsApi.get(token, problemId)
      setEditing(detail)
    } catch (err) {
      setError(err.message)
    }
  }

  async function saveProblem(payload) {
    setSavingProblem(true)
    setError('')
    setNotice('')
    try {
      if (editing?.id) {
        await problemsApi.update(token, editing.id, payload)
        setNotice(`Updated problem #${editing.id}.`)
      } else {
        const created = await problemsApi.create(token, payload)
        setNotice(`Created problem #${created.id}.`)
      }
      setEditing(null)
      await loadProblems()
    } catch (err) {
      setError(err.message)
    } finally {
      setSavingProblem(false)
    }
  }

  async function togglePublish(problem) {
    setError('')
    setNotice('')
    try {
      if (problem.is_published) {
        await problemsApi.unpublish(token, problem.id)
        setNotice(`Unpublished "${problem.title}".`)
      } else {
        await problemsApi.publish(token, problem.id)
        setNotice(`Published "${problem.title}".`)
      }
      await loadProblems()
    } catch (err) {
      setError(err.message)
    }
  }

  async function handleBulkRelease(problem, isReleased) {
    setError('')
    setNotice('')
    try {
      const res = await submissionsApi.bulkRelease(token, problem.id, isReleased)
      setNotice(`${isReleased ? 'Released' : 'Revoked'} results for ${res.updated_submissions} submission(s) of "${problem.title}".`)
    } catch (err) {
      setError(err.message)
    }
  }

  async function removeProblem() {
    if (!confirming) return
    setError('')
    setNotice('')
    try {
      const res = await problemsApi.remove(token, confirming.id)
      setConfirming(null)
      setNotice(res?.message || 'Problem removed.')
      await loadProblems()
    } catch (err) {
      setError(err.message)
      setConfirming(null)
    }
  }

  const columns = [
    {
      key: 'title',
      label: 'Problem',
      render: (item) => (
        <div className="problem-title-cell">
          <strong>{item.title}</strong>
          <small>#{item.id} · {item.slug}</small>
        </div>
      ),
    },
    { key: 'difficulty', label: 'Difficulty', render: (item) => <span className={`difficulty difficulty--${item.difficulty}`}>{item.difficulty}</span> },
    {
      key: 'is_published',
      label: 'Visibility',
      render: (item) => (
        <span className={`status-pill${item.is_published ? ' status-pill--active' : ' status-pill--inactive'}`}>
          <span />{item.is_published ? 'Published' : 'Draft'}
        </span>
      ),
    },
    {
      key: 'actions',
      label: 'Actions',
      render: (item) => (
        <div className="table-actions">
          <Button size="small" variant="secondary" aria-label={`Manage test cases for ${item.title}`} onClick={() => setManagingCasesFor(item)}>
            <FlaskConical size={14} />
          </Button>
          <Button size="small" variant="secondary" aria-label={item.is_published ? `Unpublish ${item.title}` : `Publish ${item.title}`} onClick={() => togglePublish(item)}>
            {item.is_published ? <EyeOff size={14} /> : <Eye size={14} />}
          </Button>
          <Button size="small" variant="secondary" onClick={() => handleBulkRelease(item, true)}>
            Release all
          </Button>
          <Button size="small" variant="secondary" aria-label={`Edit ${item.title}`} onClick={() => openEditor(item.id)}>
            <Pencil size={14} />
          </Button>
          <Button size="small" variant="ghost" aria-label={`Delete ${item.title}`} onClick={() => setConfirming(item)}>
            <Trash2 size={14} />
          </Button>
        </div>
      ),
    },
  ]

  const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE))

  return (
    <div className="dashboard-page">
      <div className="page-heading">
        <div>
          <p className="eyebrow">Teacher / Judge workspace</p>
          <h1>Problem management</h1>
          <p className="page-heading__sub">Create problems, configure scoring, manage test cases, and publish assessments.</p>
        </div>
        <Button onClick={() => openEditor(null)}><Plus size={15} /> Create problem</Button>
      </div>

      {notice && <p className="form-success" role="status">{notice}</p>}
      {error && <ErrorMessage title="Problem management error">{error}</ErrorMessage>}

      <Card className="directory-card">
        <div className="directory-toolbar">
          <div>
            <h2 className="card__title">Problem set</h2>
            <p className="card__description">{total} problem(s)</p>
          </div>
          <label className="directory-search">
            <Search size={15} aria-hidden="true" />
            <span className="sr-only">Search problems</span>
            <input
              aria-label="Search problems by title or slug"
              type="search"
              placeholder="Search title or slug"
              value={query}
              onChange={(e) => { setQuery(e.target.value); setPage(0) }}
            />
          </label>
        </div>

        {loading ? (
          <Loading label="Loading problems…" />
        ) : problems.length ? (
          <Table columns={columns} rows={problems} getRowKey={(item) => item.id} />
        ) : (
          <EmptyState title="No problems yet" description="Create a problem to begin assembling the problem set." />
        )}

        <div className="pagination">
          <span>Page {page + 1} of {totalPages}</span>
          <div>
            <Button size="small" variant="secondary" disabled={page === 0 || loading} onClick={() => setPage((p) => Math.max(0, p - 1))}>
              Previous
            </Button>
            <Button size="small" variant="secondary" disabled={(page + 1) >= totalPages || loading} onClick={() => setPage((p) => p + 1)}>
              Next
            </Button>
          </div>
        </div>
      </Card>

      {editing && (
        <ProblemDialog
          key={editing.id || 'new'}
          initial={editing.id ? editing : null}
          busy={savingProblem}
          onCancel={() => setEditing(null)}
          onSave={saveProblem}
        />
      )}

      {managingCasesFor && (
        <TestCaseManagerDialog
          problem={managingCasesFor}
          token={token}
          onClose={() => setManagingCasesFor(null)}
        />
      )}

      {confirming && (
        <ConfirmDialog
          title="Delete or archive this problem?"
          confirmLabel="Continue"
          destructive
          onCancel={() => setConfirming(null)}
          onConfirm={removeProblem}
        >
          <p>
            If <strong>{confirming.title}</strong> has existing submissions, it will be archived and unpublished to preserve historical records. Otherwise, it will be deleted.
          </p>
        </ConfirmDialog>
      )}
    </div>
  )
}
