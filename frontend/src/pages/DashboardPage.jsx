import Button from '../components/Button.jsx'
import Card from '../components/Card.jsx'
import EmptyState from '../components/EmptyState.jsx'
import Table from '../components/Table.jsx'

const stats = [{ label: 'Problems solved', value: '—', note: 'Your progress will appear here', icon: '◫' }, { label: 'Submissions', value: '—', note: 'Your attempts will appear here', icon: '⌁' }, { label: 'Current streak', value: '—', note: 'Build a consistent habit', icon: '↗' }]
const columns = [{ key: 'problem', label: 'Problem' }, { key: 'difficulty', label: 'Difficulty' }, { key: 'topic', label: 'Topic' }, { key: 'status', label: 'Status' }]

export default function DashboardPage() {
  return <div className="dashboard-page"><div className="page-heading"><div><p className="eyebrow">Student workspace</p><h1>Good day, Hazim <span aria-hidden="true">✦</span></h1><p className="page-heading__sub">Your practice space is ready. Pick up a problem whenever you are.</p></div><Button type="button" disabled title="Problem browsing will be added in a later phase">Browse problems <span aria-hidden="true">→</span></Button></div>
    <section className="stats-grid" aria-label="Practice overview">{stats.map((stat) => <Card className="stat-card" key={stat.label}><div className="stat-card__top"><span>{stat.label}</span><span className="stat-card__icon" aria-hidden="true">{stat.icon}</span></div><strong className="stat-card__value">{stat.value}</strong><span className="stat-card__note">{stat.note}</span></Card>)}</section>
    <Card title="Continue practicing" description="A quick view of the problem set." action={<span className="subtle-label">Preview</span>}><Table columns={columns} rows={[]} /><EmptyState title="Your problem list is on its way" description="Problems and progress will appear here in a later phase." /></Card>
    <div className="dashboard-lower"><Card title="Practice tip" className="tip-card"><p className="body-copy">Consistency beats cramming. A short focused session can make a tricky concept click.</p><div className="tip-card__footer"><span className="tip-card__spark" aria-hidden="true">✦</span><span>Make today count</span></div></Card><Card title="Quick filters" description="Reusable form controls preview"><div className="filter-preview"><label className="field"><span className="field__label">Search problems</span><input className="field__control" type="search" placeholder="e.g. arrays, graphs" disabled /></label><label className="field"><span className="field__label">Difficulty</span><select className="field__control field__select" defaultValue="all" disabled><option value="all">All levels</option><option value="easy">Easy</option></select></label></div></Card></div>
  </div>
}
