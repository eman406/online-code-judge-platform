import { useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { Search, ArrowUpRight, Check } from 'lucide-react'
import Card from '../components/Card.jsx'
import EmptyState from '../components/EmptyState.jsx'
import Input from '../components/Input.jsx'
import Select from '../components/Select.jsx'
import { demoProblems } from '../mocks/problems.js'

export default function ProblemsPage() {
  const [query, setQuery] = useState('')
  const [difficulty, setDifficulty] = useState('all')
  const [topic, setTopic] = useState('all')
  const topics = [...new Set(demoProblems.map((problem) => problem.topic))]
  const filtered = useMemo(() => demoProblems.filter((problem) => `${problem.title} ${problem.topic}`.toLowerCase().includes(query.toLowerCase()) && (difficulty === 'all' || problem.difficulty === difficulty) && (topic === 'all' || problem.topic === topic)), [query, difficulty, topic])
  return <div className="dashboard-page"><div className="page-heading"><div><p className="eyebrow">Problem library · sample data</p><h1>Find your next challenge</h1><p className="page-heading__sub">Browse practice problems and explore new topics.</p></div></div><Card className="filter-card"><div className="problem-filters"><label className="search-field"><Search size={16} aria-hidden="true" /><Input id="problem-search" className="search-field__input" label="Search problems" placeholder="Search by title or topic" value={query} onChange={(event) => setQuery(event.target.value)} /></label><Select id="difficulty-filter" label="Difficulty" value={difficulty} onChange={(event) => setDifficulty(event.target.value)} options={[{ value: 'all', label: 'All difficulties' }, ...['easy', 'medium', 'hard'].map((value) => ({ value, label: value[0].toUpperCase() + value.slice(1) }))]} /><Select id="topic-filter" label="Topic" value={topic} onChange={(event) => setTopic(event.target.value)} options={[{ value: 'all', label: 'All topics' }, ...topics.map((value) => ({ value, label: value }))]} /></div></Card><div className="problem-list" aria-live="polite">{filtered.length ? filtered.map((problem) => <Card className="problem-card" key={problem.slug}><div className="problem-card__body"><div className="problem-card__title-row"><div><span className="problem-card__id">Problem {String(problem.id).padStart(3, '0')}</span><h2>{problem.title}</h2></div>{problem.solved && <span className="solved-tag"><Check size={13} /> Solved</span>}</div><p>{problem.description}</p><div className="problem-card__meta"><span className={`difficulty difficulty--${problem.difficulty}`}>{problem.difficulty}</span><span>{problem.topic}</span><span>{problem.languages.length} languages</span></div></div><Link className="problem-card__link" to={`/problems/${problem.slug}`} aria-label={`Open ${problem.title}`}><ArrowUpRight size={18} /></Link></Card>) : <Card><EmptyState title="No matching problems" description="Try adjusting your search or filters." /></Card>}</div><p className="mock-note">Sample problems are bundled with the frontend because no problem listing API is available yet.</p></div>
}
