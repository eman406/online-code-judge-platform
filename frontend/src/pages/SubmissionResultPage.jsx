import { Link, useParams } from 'react-router-dom'
import { ArrowLeft, CheckCircle2, Clock3, Cpu, FileCode2 } from 'lucide-react'
import Button from '../components/Button.jsx'
import Card from '../components/Card.jsx'
import EmptyState from '../components/EmptyState.jsx'
import { mockSubmissionStore } from '../mocks/submissions.js'

export default function SubmissionResultPage() {
  const { id } = useParams()
  const submission = mockSubmissionStore.find((item) => item.id === id)
  if (!submission) return <div className="dashboard-page"><Card><EmptyState title="Submission not found" description="This sample result is no longer available in this session." action={<Button as={Link} to="/submissions" variant="secondary">Back to history</Button>} /></Card></div>
  const accepted = submission.verdict === 'Accepted'
  return <div className="dashboard-page"><div className="problem-breadcrumb"><Link to="/submissions"><ArrowLeft size={15} /> Submission history</Link><span>/</span><span>{submission.id}</span></div><Card className={`result-hero${accepted ? ' result-hero--accepted' : ''}`}><div className="result-hero__icon">{accepted ? <CheckCircle2 size={28} /> : <Clock3 size={28} />}</div><div><p className="eyebrow">Submission result · {submission.id}</p><h1>{submission.verdict}</h1><p>{submission.problem} <span>·</span> {submission.language}</p></div><span className={`verdict verdict--${accepted ? 'accepted' : submission.verdict === 'Pending' ? 'pending' : 'wrong'}`}>{submission.verdict}</span></Card><section className="metrics-grid result-metrics" aria-label="Submission metrics"><Card className="metric-card"><div className="metric-card__head">Score <FileCode2 size={16} /></div><strong>{submission.score}</strong><small>Maximum score</small></Card><Card className="metric-card"><div className="metric-card__head">Execution time <Clock3 size={16} /></div><strong>{submission.time}</strong><small>Sample result</small></Card><Card className="metric-card"><div className="metric-card__head">Memory used <Cpu size={16} /></div><strong>{submission.memory}</strong><small>Sample result</small></Card></section><Card title="Source code" description="Submitted source for this attempt"><pre className="source-preview">{submission.sourceCode || '// Source code is available for submissions created in this session.'}</pre></Card><p className="mock-note">Verdict and resource measurements are sample data; source code has not been executed by a judge.</p><div className="result-actions"><Button as={Link} to="/problems" variant="secondary">Try another problem</Button><Button as={Link} to="/submissions">View history</Button></div></div>
}
