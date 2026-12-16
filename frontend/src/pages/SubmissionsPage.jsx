import { Link } from 'react-router-dom'
import { FileCode2 } from 'lucide-react'
import Card from '../components/Card.jsx'
import EmptyState from '../components/EmptyState.jsx'
import Table from '../components/Table.jsx'
import { useAuth } from '../auth/AuthContext.jsx'
import { mockSubmissionStore } from '../mocks/submissions.js'

export default function SubmissionsPage() {
  const { user } = useAuth()
  const columns = [{ key: 'id', label: 'ID', render: (row) => <Link className="text-link" to={`/submissions/${row.id}`}>{row.id}</Link> }, { key: 'problem', label: 'Problem' }, { key: 'language', label: 'Language' }, { key: 'verdict', label: 'Verdict', render: (row) => <span className={`verdict verdict--${row.verdict === 'Accepted' ? 'accepted' : row.verdict === 'Pending' ? 'pending' : 'wrong'}`}>{row.verdict}</span> }, { key: 'score', label: 'Score' }, { key: 'submitted', label: 'Submitted' }]
  const submissions = mockSubmissionStore.filter((submission) => !submission.user || submission.user === user?.full_name)
  return <div className="dashboard-page"><div className="page-heading"><div><p className="eyebrow">Your activity</p><h1>Submission history</h1><p className="page-heading__sub">Review previous attempts and verdicts.</p></div></div><Card title="Recent submissions" description={`${submissions.length} sample records`}><Table columns={columns} rows={submissions} getRowKey={(row) => row.id} />{!submissions.length && <EmptyState title="No submissions yet" description="Submit a solution to see it in your history." action={<FileCode2 size={20} />} />}</Card><p className="mock-note">This history uses frontend sample data; submission list and verdict APIs are not available yet.</p></div>
}
