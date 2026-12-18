import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { FileCode2 } from 'lucide-react'
import Button from '../components/Button.jsx'
import Card from '../components/Card.jsx'
import EmptyState from '../components/EmptyState.jsx'
import ErrorMessage from '../components/ErrorMessage.jsx'
import Loading from '../components/Loading.jsx'
import Select from '../components/Select.jsx'
import Table from '../components/Table.jsx'
import { useAuth } from '../auth/AuthContext.jsx'
import { submissionsApi } from '../services/submissionsApi.js'

const PAGE_SIZE = 20

function formatVerdict(row) {
  if (row.results_pending_release) return 'Pending release'
  if (row.status === 'queued' || row.status === 'running') return row.status.toUpperCase()
  return row.verdict || row.status
}

function verdictClass(row) {
  if (row.results_pending_release) return 'verdict--pending'
  if (row.verdict === 'AC') return 'verdict--accepted'
  if (row.status === 'queued' || row.status === 'running' || row.verdict === 'pending') return 'verdict--pending'
  return 'verdict--wrong'
}

export default function SubmissionsPage() {
  const { token, user } = useAuth()
  const isStaff = user?.role === 'teacher' || user?.role === 'admin'
  const [items, setItems] = useState([])
  const [total, setTotal] = useState(0)
  const [page, setPage] = useState(0)
  const [statusFilter, setStatusFilter] = useState('all')
  const [verdictFilter, setVerdictFilter] = useState('all')
  const [languageFilter, setLanguageFilter] = useState('all')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const loadSubmissions = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      const res = await submissionsApi.list(token, {
        skip: page * PAGE_SIZE,
        limit: PAGE_SIZE,
        status: statusFilter === 'all' ? undefined : statusFilter,
        verdict: verdictFilter === 'all' ? undefined : verdictFilter,
        language: languageFilter === 'all' ? undefined : languageFilter,
      })
      setItems(res?.items || [])
      setTotal(res?.total || 0)
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }, [token, page, statusFilter, verdictFilter, languageFilter])

  useEffect(() => { loadSubmissions() }, [loadSubmissions])

  const columns = [
    { key: 'id', label: 'ID', render: (row) => <Link className="text-link" to={`/submissions/${row.id}`}>#{row.id}</Link> },
    ...(isStaff ? [{ key: 'user_id', label: 'User', render: (row) => `#${row.user_id}` }] : []),
    { key: 'problem_id', label: 'Problem', render: (row) => <Link className="text-link" to={`/problems/${row.problem_id}`}>Problem #{row.problem_id}</Link> },
    { key: 'language', label: 'Language' },
    { key: 'verdict', label: 'Verdict', render: (row) => <span className={`verdict ${verdictClass(row)}`}>{formatVerdict(row)}</span> },
    { key: 'score', label: 'Score', render: (row) => row.results_pending_release ? 'Pending' : `${row.score ?? '—'} / ${row.max_score}` },
    { key: 'created_at', label: 'Submitted', render: (row) => new Date(row.created_at).toLocaleString() },
  ]

  const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE))

  return (
    <div className="dashboard-page">
      <div className="page-heading">
        <div>
          <p className="eyebrow">{isStaff ? 'Moderation & grading' : 'Your activity'}</p>
          <h1>Submission history</h1>
          <p className="page-heading__sub">Review evaluation verdicts, scores, and execution metrics.</p>
        </div>
      </div>

      <Card className="filter-card">
        <div className="problem-filters">
          <Select
            id="sub-status-filter"
            label="Status"
            value={statusFilter}
            onChange={(e) => { setStatusFilter(e.target.value); setPage(0) }}
            options={[
              { value: 'all', label: 'All statuses' },
              { value: 'queued', label: 'Queued' },
              { value: 'running', label: 'Running' },
              { value: 'completed', label: 'Completed' },
              { value: 'failed', label: 'Failed' },
            ]}
          />
          <Select
            id="sub-verdict-filter"
            label="Verdict"
            value={verdictFilter}
            onChange={(e) => { setVerdictFilter(e.target.value); setPage(0) }}
            options={[
              { value: 'all', label: 'All verdicts' },
              { value: 'AC', label: 'AC' },
              { value: 'WA', label: 'WA' },
              { value: 'TLE', label: 'TLE' },
              { value: 'MLE', label: 'MLE' },
              { value: 'OLE', label: 'OLE' },
              { value: 'RE', label: 'RE' },
              { value: 'CE', label: 'CE' },
              { value: 'IE', label: 'IE' },
            ]}
          />
          <Select
            id="sub-lang-filter"
            label="Language"
            value={languageFilter}
            onChange={(e) => { setLanguageFilter(e.target.value); setPage(0) }}
            options={[
              { value: 'all', label: 'All languages' },
              { value: 'python', label: 'Python' },
              { value: 'cpp', label: 'C++' },
              { value: 'java', label: 'Java' },
              { value: 'javascript', label: 'JavaScript' },
            ]}
          />
        </div>
      </Card>

      {error && (
        <ErrorMessage title="Could not load submissions">
          {error} <Button size="small" variant="secondary" onClick={loadSubmissions}>Retry</Button>
        </ErrorMessage>
      )}

      <Card title="Submissions" description={`${total} submission record(s)`}>
        {loading ? (
          <Loading label="Loading submissions…" />
        ) : items.length ? (
          <Table columns={columns} rows={items} getRowKey={(row) => row.id} />
        ) : (
          <EmptyState title="No submissions found" description="Try adjusting your filters or submit a solution." action={<FileCode2 size={20} />} />
        )}
      </Card>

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
    </div>
  )
}
