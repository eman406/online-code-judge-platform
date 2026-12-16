import { useState } from 'react'
import { BookOpen, Pencil, Plus, Trash2 } from 'lucide-react'
import Button from '../components/Button.jsx'
import Card from '../components/Card.jsx'
import ConfirmDialog from '../components/ConfirmDialog.jsx'
import EmptyState from '../components/EmptyState.jsx'
import Input from '../components/Input.jsx'
import Select from '../components/Select.jsx'
import Table from '../components/Table.jsx'
import { demoProblems } from '../mocks/problems.js'

const blankProblem = () => ({ title: '', topic: '', difficulty: 'easy', description: '', constraints: '', inputFormat: '', outputFormat: '', samples: [{ input: '', output: '' }], languages: ['python', 'javascript', 'cpp', 'java'], isPublished: false })

function ProblemDialog({ initial, onCancel, onSave }) {
  const [form, setForm] = useState(initial || blankProblem())
  const [errors, setErrors] = useState({})
  const [testCases, setTestCases] = useState(form.samples || [])

  function setField(field, value) { setForm((current) => ({ ...current, [field]: value })) }
  function submit(event) {
    event.preventDefault()
    const next = {}
    if (form.title.trim().length < 3) next.title = 'Use at least 3 characters.'
    if (!form.topic.trim()) next.topic = 'Add a topic.'
    if (form.description.trim().length < 15) next.description = 'Add a fuller problem statement.'
    if (testCases.some((item) => !item.input.trim() || !item.output.trim())) next.samples = 'Complete both input and output for every test case.'
    setErrors(next)
    if (!Object.keys(next).length) onSave({ ...form, samples: testCases })
  }

  return <div className="dialog-backdrop"><section className="problem-dialog" role="dialog" aria-modal="true" aria-labelledby="problem-dialog-title"><header className="problem-dialog__header"><div><p className="eyebrow">Local problem editor</p><h2 id="problem-dialog-title">{initial ? 'Edit problem' : 'Create a problem'}</h2></div><Button variant="ghost" aria-label="Close problem editor" onClick={onCancel}>×</Button></header><form className="problem-editor-form" onSubmit={submit} noValidate><div className="form-grid"><Input id="problem-title" label="Problem title" value={form.title} maxLength={200} error={errors.title} onChange={(event) => setField('title', event.target.value)} /><Input id="problem-topic" label="Topic" value={form.topic} placeholder="e.g. Arrays" error={errors.topic} onChange={(event) => setField('topic', event.target.value)} /><Select id="problem-difficulty" label="Difficulty" value={form.difficulty} onChange={(event) => setField('difficulty', event.target.value)} options={[{ value: 'easy', label: 'Easy' }, { value: 'medium', label: 'Medium' }, { value: 'hard', label: 'Hard' }]} /></div><label className="field"><span className="field__label">Problem description</span><textarea className="field__control field__textarea" rows="5" value={form.description} onChange={(event) => setField('description', event.target.value)} />{errors.description && <span className="field__error">{errors.description}</span>}</label><label className="field"><span className="field__label">Constraints</span><textarea className="field__control field__textarea" rows="3" value={form.constraints} onChange={(event) => setField('constraints', event.target.value)} placeholder="One constraint per line" /></label><div className="form-grid"><label className="field"><span className="field__label">Input format</span><textarea className="field__control field__textarea" rows="3" value={form.inputFormat} onChange={(event) => setField('inputFormat', event.target.value)} /></label><label className="field"><span className="field__label">Output format</span><textarea className="field__control field__textarea" rows="3" value={form.outputFormat} onChange={(event) => setField('outputFormat', event.target.value)} /></label></div><div className="test-case-editor"><div className="test-case-editor__header"><div><h3>Sample test cases</h3><p>These are visible examples for the problem statement.</p></div><Button size="small" variant="secondary" type="button" onClick={() => setTestCases((items) => [...items, { input: '', output: '' }])}><Plus size={14} /> Add sample</Button></div>{testCases.map((testCase, index) => <div className="test-case-row" key={index}><label className="field"><span className="field__label">Input {index + 1}</span><textarea className="field__control field__textarea" rows="3" value={testCase.input} onChange={(event) => setTestCases((items) => items.map((item, itemIndex) => itemIndex === index ? { ...item, input: event.target.value } : item))} /></label><label className="field"><span className="field__label">Expected output</span><textarea className="field__control field__textarea" rows="3" value={testCase.output} onChange={(event) => setTestCases((items) => items.map((item, itemIndex) => itemIndex === index ? { ...item, output: event.target.value } : item))} /></label>{testCases.length > 1 && <Button variant="ghost" size="small" aria-label={`Remove sample ${index + 1}`} type="button" onClick={() => setTestCases((items) => items.filter((_, itemIndex) => index !== itemIndex))}><Trash2 size={15} /></Button>}</div>)}{errors.samples && <span className="field__error">{errors.samples}</span>}</div><label className="checkbox-field"><input type="checkbox" checked={form.isPublished} onChange={(event) => setField('isPublished', event.target.checked)} /><span>Publish problem and make it available to students</span></label><div className="problem-dialog__actions"><Button type="button" variant="secondary" onClick={onCancel}>Cancel</Button><Button type="submit">{initial ? 'Save changes' : 'Create problem'}</Button></div></form></section></div>
}

export default function ProblemManagementPage() {
  const [problems, setProblems] = useState(demoProblems.map((problem) => ({ ...problem, isPublished: problem.id === 1 })))
  const [editing, setEditing] = useState(null)
  const [confirming, setConfirming] = useState(null)
  const [notice, setNotice] = useState('')

  function saveProblem(problem) {
    const slug = problem.title.toLowerCase().trim().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '')
    if (editing?.id) setProblems((items) => items.map((item) => item.id === editing.id ? { ...item, ...problem, slug } : item))
    else setProblems((items) => [{ ...problem, id: Date.now(), slug, solved: false }, ...items])
    setEditing(null); setNotice('Changes saved in this session only.')
  }

  function removeProblem() {
    setProblems((items) => items.filter((item) => item.id !== confirming.id)); setConfirming(null); setNotice('Problem removed from this session.')
  }

  const columns = [
    { key: 'title', label: 'Problem', render: (item) => <div className="problem-title-cell"><strong>{item.title}</strong><small>{item.topic}</small></div> },
    { key: 'difficulty', label: 'Difficulty', render: (item) => <span className={`difficulty difficulty--${item.difficulty}`}>{item.difficulty}</span> },
    { key: 'samples', label: 'Samples', render: (item) => item.samples?.length || 0 },
    { key: 'isPublished', label: 'Visibility', render: (item) => <span className={`status-pill${item.isPublished ? ' status-pill--active' : ' status-pill--inactive'}`}><span />{item.isPublished ? 'Published' : 'Draft'}</span> },
    { key: 'actions', label: 'Actions', render: (item) => <div className="table-actions"><Button size="small" variant="secondary" aria-label={`Edit ${item.title}`} onClick={() => setEditing(item)}><Pencil size={14} /></Button><Button size="small" variant="ghost" aria-label={`Delete ${item.title}`} onClick={() => setConfirming(item)}><Trash2 size={14} /></Button></div> },
  ]

  return <div className="dashboard-page"><div className="page-heading"><div><p className="eyebrow">Teacher / Judge workspace</p><h1>Problem management</h1><p className="page-heading__sub">Prepare problem statements, sample cases, and visibility.</p></div><Button onClick={() => { setEditing({ ...blankProblem(), id: null }); setNotice('') }}><Plus size={15} /> Create problem</Button></div>{notice && <p className="form-success" role="status">{notice}</p>}<Card className="directory-card"><div className="directory-toolbar"><div><h2 className="card__title">Problem set</h2><p className="card__description">{problems.length} sample problem records</p></div><span className="local-badge"><BookOpen size={13} /> Local preview</span></div>{problems.length ? <Table columns={columns} rows={problems} getRowKey={(item) => item.id} /> : <EmptyState title="No problems yet" description="Create a problem to begin assembling the problem set." />}</Card><p className="mock-note">Problem creation and test case management are local mock interactions. The backend currently has problem/test case models but no problem management API routes.</p>{editing && <ProblemDialog key={editing.id || 'new'} initial={editing.id ? editing : null} onCancel={() => setEditing(null)} onSave={saveProblem} />}{confirming && <ConfirmDialog title="Delete this problem?" confirmLabel="Delete problem" destructive onCancel={() => setConfirming(null)} onConfirm={removeProblem}>This removes <strong>{confirming.title}</strong> from the current in-memory list.</ConfirmDialog>}</div>
}
