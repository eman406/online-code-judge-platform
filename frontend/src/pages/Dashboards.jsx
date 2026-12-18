import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  Activity,
  ArrowRight,
  BookOpen,
  CircleCheck,
  Clock3,
  Code2,
  Cpu,
  FileCode2,
  ShieldCheck,
  Users,
} from 'lucide-react'
import Button from '../components/Button.jsx'
import Card from '../components/Card.jsx'
import EmptyState from '../components/EmptyState.jsx'
import ErrorMessage from '../components/ErrorMessage.jsx'
import Loading from '../components/Loading.jsx'
import { useAuth } from '../auth/AuthContext.jsx'
import { dashboardApi } from '../services/dashboardApi.js'
import { problemsApi } from '../services/problemsApi.js'

function Metric({ icon: Icon, label, value, detail }) {
  return (
    <Card className="metric-card">
      <div className="metric-card__head">
        <span>{label}</span>
        <span className="metric-card__icon"><Icon size={17} /></span>
      </div>
      <strong>{value}</strong>
      <small>{detail}</small>
    </Card>
  )
}

function verdictClass(submission) {
  if (submission.results_pending_release) return 'verdict--pending'
  if (submission.verdict === 'AC') return 'verdict--accepted'
  if (submission.status === 'queued' || submission.status === 'running' || submission.verdict === 'pending') {
    return 'verdict--pending'
  }
  return 'verdict--wrong'
}

function verdictLabel(submission) {
  if (submission.results_pending_release) return 'Pending release'
  if (submission.status === 'queued' || submission.status === 'running') return submission.status.toUpperCase()
  return submission.verdict || submission.status
}

function formatDate(isoString) {
  if (!isoString) return '—'
  try {
    return new Date(isoString).toLocaleString()
  } catch {
    return isoString
  }
}

export function StudentDashboard() {
  const { token, user } = useAuth()
  const [data, setData] = useState(null)
  const [problems, setProblems] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const loadDashboard = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      const [dash, probList] = await Promise.all([
        dashboardApi.student(token),
        problemsApi.list(token, { skip: 0, limit: 5 }),
      ])
      setData(dash)
      setProblems(probList?.items || [])
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }, [token])

  useEffect(() => { loadDashboard() }, [loadDashboard])

  return (
    <div className="dashboard-page">
      <div className="page-heading">
        <div>
          <p className="eyebrow">Student workspace</p>
          <h1>Welcome back{user?.full_name ? `, ${user.full_name}` : ''}</h1>
          <p className="page-heading__sub">Pick up a challenge and track your real-time judge progress.</p>
        </div>
        <Button as={Link} to="/problems">Explore problems <ArrowRight size={15} /></Button>
      </div>

      {error && (
        <ErrorMessage title="Dashboard unavailable">
          {error} <Button size="small" variant="secondary" onClick={loadDashboard}>Retry</Button>
        </ErrorMessage>
      )}

      {loading ? (
        <Loading label="Loading student dashboard…" />
      ) : data ? (
        <>
          <section className="metrics-grid" aria-label="Your practice overview">
            <Metric icon={CircleCheck} label="Problems solved" value={data.solved_problems} detail={`${data.attempted_problems} attempted`} />
            <Metric icon={FileCode2} label="Submissions" value={data.total_submissions} detail={`${data.accepted_submissions} accepted · ${data.pending_submissions} pending`} />
            <Metric icon={Code2} label="Published problems" value={data.total_published_problems} detail={`Average score: ${data.average_score}`} />
          </section>

          <div className="dashboard-columns">
            <Card
              title="Start a challenge"
              description="Published problems from the library"
              action={<Link className="text-link" to="/problems">View all <ArrowRight size={13} /></Link>}
            >
              {problems.length ? (
                <div className="dashboard-list">
                  {problems.map((problem) => (
                    <Link to={`/problems/${problem.id}`} className="dashboard-list__item" key={problem.id}>
                      <span className="list-icon"><Code2 size={16} /></span>
                      <span className="dashboard-list__main">
                        <strong>{problem.title}</strong>
                        <small>{problem.supported_languages?.length || 0} languages · {problem.max_score} pts</small>
                      </span>
                      <span className={`difficulty difficulty--${problem.difficulty}`}>{problem.difficulty}</span>
                    </Link>
                  ))}
                </div>
              ) : (
                <EmptyState title="No published problems yet" description="Problems published by your instructors will appear here." />
              )}
            </Card>

            <Card
              title="Recent submissions"
              description="Latest evaluation outcomes"
              action={<Link className="text-link" to="/submissions">History <ArrowRight size={13} /></Link>}
            >
              {data.recent_submissions?.length ? (
                <div className="dashboard-list">
                  {data.recent_submissions.slice(0, 5).map((submission) => (
                    <Link to={`/submissions/${submission.id}`} className="dashboard-list__item" key={submission.id}>
                      <span className="list-icon"><FileCode2 size={16} /></span>
                      <span className="dashboard-list__main">
                        <strong>Submission #{submission.id} · Problem #{submission.problem_id}</strong>
                        <small>{submission.language} · {formatDate(submission.created_at)}</small>
                      </span>
                      <span className={`verdict ${verdictClass(submission)}`}>{verdictLabel(submission)}</span>
                    </Link>
                  ))}
                </div>
              ) : (
                <EmptyState title="No submissions yet" description="Submit a solution to see it here." />
              )}
            </Card>
          </div>
        </>
      ) : null}
    </div>
  )
}

export function TeacherDashboard() {
  const { token } = useAuth()
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const loadDashboard = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      const dash = await dashboardApi.teacher(token)
      setData(dash)
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }, [token])

  useEffect(() => { loadDashboard() }, [loadDashboard])

  return (
    <div className="dashboard-page">
      <div className="page-heading">
        <div>
          <p className="eyebrow">Teacher / Judge workspace</p>
          <h1>Assessment overview</h1>
          <p className="page-heading__sub">Manage problem sets, test cases, and submission grading.</p>
        </div>
        <Button as={Link} to="/teacher/problems">Manage problems <ArrowRight size={15} /></Button>
      </div>

      {error && (
        <ErrorMessage title="Dashboard unavailable">
          {error} <Button size="small" variant="secondary" onClick={loadDashboard}>Retry</Button>
        </ErrorMessage>
      )}

      {loading ? (
        <Loading label="Loading teacher dashboard…" />
      ) : data ? (
        <>
          <section className="metrics-grid" aria-label="Assessment overview">
            <Metric icon={BookOpen} label="Problems" value={data.total_problems} detail={`${data.published_problems} published · ${data.draft_problems} draft`} />
            <Metric icon={FileCode2} label="Submissions" value={data.total_submissions} detail={`${data.accepted_submissions} accepted · ${data.pending_submissions} pending`} />
            <Metric icon={Clock3} label="Moderation queue" value={data.unreleased_submissions} detail={`Unreleased results · ${data.pending_test_case_approvals} pending test cases`} />
          </section>

          <div className="dashboard-columns">
            <Card title="Problem workspace" description="Create, edit, publish, and configure test cases.">
              <div className="feature-callout">
                <div className="feature-callout__icon"><BookOpen size={20} /></div>
                <div>
                  <strong>Keep assessments organized</strong>
                  <p>Manage descriptions, constraints, scoring weights, and hidden or public test cases.</p>
                </div>
                <Button as={Link} to="/teacher/problems" variant="secondary">Open problem manager <ArrowRight size={14} /></Button>
              </div>
            </Card>

            <Card
              title="Recent submissions"
              description="Latest attempts on your problems"
              action={<Link className="text-link" to="/submissions">Moderate all <ArrowRight size={13} /></Link>}
            >
              {data.recent_submissions?.length ? (
                <div className="dashboard-list">
                  {data.recent_submissions.slice(0, 5).map((submission) => (
                    <Link to={`/submissions/${submission.id}`} className="dashboard-list__item" key={submission.id}>
                      <span className="list-icon"><FileCode2 size={16} /></span>
                      <span className="dashboard-list__main">
                        <strong>Submission #{submission.id} · User #{submission.user_id}</strong>
                        <small>Problem #{submission.problem_id} · {submission.language}</small>
                      </span>
                      <span className={`verdict ${verdictClass({ ...submission, results_pending_release: false })}`}>
                        {submission.verdict || submission.status}
                      </span>
                    </Link>
                  ))}
                </div>
              ) : (
                <EmptyState title="No submissions yet" description="Student submissions for your problems will appear here." />
              )}
            </Card>
          </div>
        </>
      ) : null}
    </div>
  )
}

export function AdminDashboard() {
  const { token } = useAuth()
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const loadDashboard = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      const dash = await dashboardApi.admin(token)
      setData(dash)
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }, [token])

  useEffect(() => { loadDashboard() }, [loadDashboard])

  return (
    <div className="dashboard-page">
      <div className="page-heading">
        <div>
          <p className="eyebrow">Administration</p>
          <h1>Platform overview</h1>
          <p className="page-heading__sub">Live platform metrics, user accounts, and execution infrastructure health.</p>
        </div>
        <Button as={Link} to="/admin/users">Manage users <ArrowRight size={15} /></Button>
      </div>

      {error && (
        <ErrorMessage title="Dashboard unavailable">
          {error} <Button size="small" variant="secondary" onClick={loadDashboard}>Retry</Button>
        </ErrorMessage>
      )}

      {loading ? (
        <Loading label="Loading platform overview…" />
      ) : data ? (
        <>
          <section className="metrics-grid" aria-label="Administration overview">
            <Metric icon={Users} label="Users" value={data.total_users} detail={`${data.active_users} active · ${data.verified_users} verified`} />
            <Metric icon={BookOpen} label="Problems" value={data.total_problems} detail={`${data.published_problems} published`} />
            <Metric icon={Activity} label="Submissions" value={data.total_submissions} detail={`${data.accepted_submissions} AC · ${data.pending_submissions} pending · ${data.failed_submissions} failed`} />
          </section>

          <div className="dashboard-columns">
            <Card title="Execution & queue health" description={`Queue: ${data.execution_queue?.queue_name || '—'}`}>
              <div className="role-list">
                <span>
                  <Cpu size={15} /> Redis queue:{' '}
                  <strong>{data.execution_queue?.connected ? 'Connected' : 'Disconnected'}</strong>
                  {data.execution_queue?.queue_length !== null && data.execution_queue?.queue_length !== undefined
                    ? ` (${data.execution_queue.queue_length} queued)`
                    : ''}
                </span>
                <span>
                  <ShieldCheck size={15} /> Provider ({data.execution_queue?.execution_provider}):{' '}
                  <strong>{data.execution_queue?.execution_provider_healthy ? 'Healthy' : 'Unavailable'}</strong>
                </span>
                <span>
                  <Users size={15} /> Roles: {data.admin_count} admin · {data.teacher_count} teacher · {data.student_count} student
                </span>
              </div>
            </Card>

            <Card title="User management" description="Review accounts, roles, and access status.">
              <div className="feature-callout">
                <div className="feature-callout__icon"><Users size={20} /></div>
                <div>
                  <strong>Manage platform users</strong>
                  <p>Update user roles, activate or deactivate accounts, and preserve academic records.</p>
                </div>
                <Button as={Link} to="/admin/users" variant="secondary">Open user directory <ArrowRight size={14} /></Button>
              </div>
            </Card>
          </div>
        </>
      ) : null}
    </div>
  )
}
