import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { ArrowUpRight, Search } from 'lucide-react'
import Button from '../components/Button.jsx'
import Card from '../components/Card.jsx'
import EmptyState from '../components/EmptyState.jsx'
import ErrorMessage from '../components/ErrorMessage.jsx'
import Input from '../components/Input.jsx'
import Loading from '../components/Loading.jsx'
import Select from '../components/Select.jsx'
import { useAuth } from '../auth/AuthContext.jsx'
import { problemsApi } from '../services/problemsApi.js'

const PAGE_SIZE = 20

export default function ProblemsPage() {
  const { token } = useAuth()
  const [problems, setProblems] = useState([])
  const [total, setTotal] = useState(0)
  const [query, setQuery] = useState('')
  const [difficulty, setDifficulty] = useState('all')
  const [page, setPage] = useState(0)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const loadProblems = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      const result = await problemsApi.list(token, {
        skip: page * PAGE_SIZE,
        limit: PAGE_SIZE,
        search: query.trim() || undefined,
        difficulty: difficulty === 'all' ? undefined : difficulty,
      })
      setProblems(result?.items || [])
      setTotal(result?.total || 0)
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }, [token, page, query, difficulty])

  useEffect(() => {
    const timer = setTimeout(() => {
      loadProblems()
    }, 200)
    return () => clearTimeout(timer)
  }, [loadProblems])

  const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE))

  return (
    <div className="dashboard-page">
      <div className="page-heading">
        <div>
          <p className="eyebrow">Problem library</p>
          <h1>Find your next challenge</h1>
          <p className="page-heading__sub">Browse published coding problems and launch the judge editor.</p>
        </div>
      </div>

      <Card className="filter-card">
        <div className="problem-filters">
          <label className="search-field">
            <Search size={16} aria-hidden="true" />
            <Input
              id="problem-search"
              className="search-field__input"
              label="Search problems"
              placeholder="Search by title or slug"
              value={query}
              onChange={(event) => {
                setQuery(event.target.value)
                setPage(0)
              }}
            />
          </label>
          <Select
            id="difficulty-filter"
            label="Difficulty"
            value={difficulty}
            onChange={(event) => {
              setDifficulty(event.target.value)
              setPage(0)
            }}
            options={[
              { value: 'all', label: 'All difficulties' },
              { value: 'easy', label: 'Easy' },
              { value: 'medium', label: 'Medium' },
              { value: 'hard', label: 'Hard' },
            ]}
          />
        </div>
      </Card>

      {error && (
        <ErrorMessage title="Could not load problems">
          {error} <Button size="small" variant="secondary" onClick={loadProblems}>Retry</Button>
        </ErrorMessage>
      )}

      {loading ? (
        <Loading label="Loading problems…" />
      ) : (
        <div className="problem-list" aria-live="polite">
          {problems.length ? (
            problems.map((problem) => (
              <Card className="problem-card" key={problem.id}>
                <div className="problem-card__body">
                  <div className="problem-card__title-row">
                    <div>
                      <span className="problem-card__id">Problem #{problem.id}</span>
                      <h2>{problem.title}</h2>
                    </div>
                  </div>
                  <div className="problem-card__meta">
                    <span className={`difficulty difficulty--${problem.difficulty}`}>{problem.difficulty}</span>
                    <span>{problem.max_score} pts · {problem.scoring_mode}</span>
                    <span>{problem.time_limit_ms} ms · {Math.round(problem.memory_limit_kb / 1024)} MB</span>
                    <span>{problem.supported_languages?.length || 0} languages</span>
                  </div>
                </div>
                <Link className="problem-card__link" to={`/problems/${problem.id}`} aria-label={`Open ${problem.title}`}>
                  <ArrowUpRight size={18} />
                </Link>
              </Card>
            ))
          ) : (
            <Card>
              <EmptyState title="No matching problems" description="Try adjusting your search or difficulty filter." />
            </Card>
          )}
        </div>
      )}

      <div className="pagination">
        <span>Page {page + 1} of {totalPages} · {total} problems</span>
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
