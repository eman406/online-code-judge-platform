import { useCallback, useEffect, useMemo, useState } from 'react'
import { Search, ShieldCheck, UserRound, UserX } from 'lucide-react'
import Button from '../components/Button.jsx'
import Card from '../components/Card.jsx'
import ConfirmDialog from '../components/ConfirmDialog.jsx'
import EmptyState from '../components/EmptyState.jsx'
import ErrorMessage from '../components/ErrorMessage.jsx'
import Loading from '../components/Loading.jsx'
import Table from '../components/Table.jsx'
import { useAuth } from '../auth/AuthContext.jsx'
import { usersApi } from '../services/usersApi.js'

const roleOptions = [{ value: 'student', label: 'Student' }, { value: 'teacher', label: 'Teacher / Judge' }, { value: 'admin', label: 'Admin' }]

export default function UserManagementPage() {
  const { token, user: currentUser } = useAuth()
  const [users, setUsers] = useState([])
  const [total, setTotal] = useState(0)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [query, setQuery] = useState('')
  const [page, setPage] = useState(0)
  const [pending, setPending] = useState(null)
  const [busyId, setBusyId] = useState(null)

  const loadUsers = useCallback(async () => {
    setLoading(true); setError('')
    try {
      const result = await usersApi.list(token, { skip: String(page * 100), limit: '100' })
      setUsers(result.items); setTotal(result.total)
    } catch (requestError) { setError(requestError.message) }
    finally { setLoading(false) }
  }, [token, page])
  useEffect(() => { loadUsers() }, [loadUsers])

  const filtered = useMemo(() => users.filter((item) => `${item.full_name} ${item.email}`.toLowerCase().includes(query.toLowerCase())), [users, query])

  async function performAction(action) {
    const target = pending
    if (!target) return
    setBusyId(target.id); setError('')
    try {
      if (action === 'delete') { await usersApi.remove(token, target.id); setUsers((items) => items.filter((item) => item.id !== target.id)); setTotal((count) => count - 1) }
      if (action === 'status') { const updated = await usersApi.updateStatus(token, target.id, !target.is_active); setUsers((items) => items.map((item) => item.id === target.id ? updated : item)) }
      if (action === 'role') { const updated = await usersApi.updateRole(token, target.id, target.nextRole); setUsers((items) => items.map((item) => item.id === target.id ? updated : item)) }
      setPending(null)
    } catch (requestError) { setError(requestError.message); setPending(null) }
    finally { setBusyId(null) }
  }

  const columns = [
    { key: 'user', label: 'User', render: (item) => <div className="user-cell"><span className="user-cell__avatar">{item.full_name?.[0]?.toUpperCase()}</span><span><strong>{item.full_name}</strong><small>{item.email}</small></span></div> },
    { key: 'role', label: 'Role', render: (item) => <select className="table-select" aria-label={`Role for ${item.full_name}`} value={item.role} disabled={busyId === item.id || item.id === currentUser.id} onChange={(event) => setPending({ ...item, action: 'role', nextRole: event.target.value })}>{roleOptions.map((option) => <option key={option.value} value={option.value}>{option.label}</option>)}</select> },
    { key: 'is_active', label: 'Status', render: (item) => <span className={`status-pill${item.is_active ? ' status-pill--active' : ' status-pill--inactive'}`}><span />{item.is_active ? 'Active' : 'Inactive'}</span> },
    { key: 'actions', label: 'Actions', render: (item) => <div className="table-actions"><Button size="small" variant="secondary" disabled={busyId === item.id || item.id === currentUser.id} onClick={() => setPending({ ...item, action: 'status' })}>{item.is_active ? 'Deactivate' : 'Activate'}</Button><Button size="small" variant="ghost" aria-label={`Delete ${item.full_name}`} disabled={busyId === item.id || item.id === currentUser.id} onClick={() => setPending({ ...item, action: 'delete' })}><UserX size={15} /></Button></div> },
  ]

  return <div className="dashboard-page"><div className="page-heading"><div><p className="eyebrow">Administration</p><h1>User management</h1><p className="page-heading__sub">Review user access and manage platform roles.</p></div><span className="live-badge"><span /> API enabled</span></div>{error && <ErrorMessage title="Could not update user directory">{error}</ErrorMessage>}<Card className="directory-card"><div className="directory-toolbar"><div><h2 className="card__title">User directory</h2><p className="card__description">{total} accounts in the platform</p></div><label className="directory-search"><Search size={15} aria-hidden="true" /><span className="sr-only">Search users</span><input aria-label="Search users by name or email" type="search" placeholder="Search users on this page" value={query} onChange={(event) => { setQuery(event.target.value); setPage(0) }} /></label></div>{loading ? <Loading label="Loading users…" /> : filtered.length ? <Table columns={columns} rows={filtered} getRowKey={(item) => item.id} /> : <EmptyState title={error ? 'User directory unavailable' : 'No users found'} description={error ? 'Check your connection and try again.' : 'Try a different search.'} action={error && <Button variant="secondary" onClick={loadUsers}>Retry</Button>} />}<div className="pagination"><span>Page {page + 1} of {Math.max(1, Math.ceil(total / 100))} · Search applies to the current page</span><div><Button size="small" variant="secondary" disabled={page === 0 || loading} onClick={() => setPage((value) => Math.max(0, value - 1))}>Previous</Button><Button size="small" variant="secondary" disabled={(page + 1) * 100 >= total || loading} onClick={() => setPage((value) => value + 1)}>Next</Button></div></div></Card><p className="mock-note">This page uses the verified admin-only user endpoints. The API requires a signed-in admin account.</p>{pending && <ConfirmDialog title={pending.action === 'delete' ? 'Delete this account?' : pending.action === 'role' ? 'Change account role?' : `${pending.is_active ? 'Deactivate' : 'Activate'} this account?`} confirmLabel={pending.action === 'delete' ? 'Delete account' : pending.action === 'role' ? 'Update role' : pending.is_active ? 'Deactivate account' : 'Activate account'} destructive={pending.action === 'delete' || (pending.action === 'status' && pending.is_active)} busy={busyId === pending.id} onCancel={() => setPending(null)} onConfirm={() => performAction(pending.action)}>{pending.action === 'delete' ? <p>This permanently deletes <strong>{pending.full_name}</strong> and their account record. This action cannot be undone.</p> : pending.action === 'role' ? <p>Change <strong>{pending.full_name}</strong> from {pending.role} to {pending.nextRole}?</p> : <p>{pending.is_active ? 'The user will no longer be able to access the platform.' : 'The user will be able to access the platform again.'}</p>}</ConfirmDialog>}</div>
}
