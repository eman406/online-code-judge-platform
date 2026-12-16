import { lazy, Suspense, useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { ArrowLeft, RotateCcw, Send } from 'lucide-react'
import Button from '../components/Button.jsx'
import Card from '../components/Card.jsx'
import ErrorMessage from '../components/ErrorMessage.jsx'
import Select from '../components/Select.jsx'
import { useAuth } from '../auth/AuthContext.jsx'
import { demoProblems, demoStarterCode } from '../mocks/problems.js'
import { addMockSubmission } from '../mocks/submissions.js'
import Loading from '../components/Loading.jsx'

const languages = [{ value: 'python', label: 'Python 3' }, { value: 'javascript', label: 'JavaScript' }, { value: 'cpp', label: 'C++17' }, { value: 'java', label: 'Java' }]
const CodeEditor = lazy(() => import('../components/CodeEditor.jsx'))

export default function ProblemDetailPage() {
  const { slug } = useParams()
  const navigate = useNavigate()
  const { user } = useAuth()
  const problem = demoProblems.find((item) => item.slug === slug)
  const [language, setLanguage] = useState('python')
  const [code, setCode] = useState(demoStarterCode.python)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [submitted, setSubmitted] = useState(false)

  useEffect(() => { setCode(demoStarterCode[language]) }, [language])
  if (!problem) return <div className="dashboard-page"><ErrorMessage title="Problem not found">This sample problem is not available.</ErrorMessage><Link className="text-link" to="/problems">Return to problems</Link></div>

  async function handleSubmit(event) {
    event.preventDefault()
    setError('')
    if (!code.trim()) { setError('Write a solution before submitting.'); return }
    setBusy(true)
    await new Promise((resolve) => setTimeout(resolve, 500))
    const id = `S-${Math.floor(2050 + Math.random() * 900)}`
    addMockSubmission({ id, problem: problem.title, language, verdict: 'Pending', score: '—', submitted: 'Just now', time: '—', memory: '—', sourceCode: code, user: user?.full_name })
    setBusy(false); setSubmitted(true)
    navigate(`/submissions/${id}`)
  }

  return <div className="dashboard-page"><div className="problem-breadcrumb"><Link to="/problems"><ArrowLeft size={15} /> All problems</Link><span>/</span><span>{problem.title}</span></div><div className="problem-workspace"><article className="problem-description"><header className="problem-detail-heading"><p className="eyebrow">Problem {String(problem.id).padStart(3, '0')}</p><h1>{problem.title}</h1><div className="problem-card__meta"><span className={`difficulty difficulty--${problem.difficulty}`}>{problem.difficulty}</span><span>{problem.topic}</span></div></header><Card title="Description"><p className="problem-copy">{problem.description}</p></Card><Card title="Constraints"><pre className="constraints">{problem.constraints}</pre></Card><Card title="Sample test case"><div className="sample-grid"><div><strong>Input</strong><pre>{problem.samples[0].input}</pre></div><div><strong>Expected output</strong><pre>{problem.samples[0].output}</pre></div></div></Card><p className="mock-note">Sample problem content only; problem details are not yet available from the backend.</p></article><section className="editor-panel" aria-label="Code submission editor"><Card className="editor-card"><div className="editor-toolbar"><Select id="language-select" label="Programming language" options={languages} value={language} onChange={(event) => setLanguage(event.target.value)} /><span className="editor-toolbar__label">Editor</span></div><form onSubmit={handleSubmit}><Suspense fallback={<Loading label="Loading code editor…" />}><CodeEditor language={language} code={code} onChange={setCode} /></Suspense>{error && <ErrorMessage title="Submission not sent">{error}</ErrorMessage>}{submitted && <p className="form-success" role="status">Submission added to sample history.</p>}<div className="editor-actions"><Button variant="secondary" type="button" onClick={() => setCode(demoStarterCode[language])}><RotateCcw size={14} /> Reset starter</Button><Button type="submit" disabled={busy}>{busy ? 'Submitting…' : 'Submit solution'} <Send size={14} /></Button></div></form></Card><p className="mock-note">Code execution and submission are simulated locally. No code is sent to a judge.</p></section></div></div>
}
