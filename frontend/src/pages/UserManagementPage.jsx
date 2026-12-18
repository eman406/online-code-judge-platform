import { useCallback, useEffect, useMemo, useState } from 'react'
import { Search, UserX } from 'lucide-react'
import Button from '../components/Button.jsx'
import Card from '../components/Card.jsx'
import ConfirmDialog from '../components/ConfirmDialog.jsx'
import EmptyState from '../components/EmptyState.jsx'
import ErrorMessage from '../components/ErrorMessage.jsx'
import Loading from '../components/Loading.jsx'
import Select from '../components/Select.jsx'
import Table from '../components/Table.jsx'
import { useAuth } from '../auth/AuthContext.jsx'
import { usersApi } from '../services/usersApi.js'

const roleOptions = [
  { value: 'student', label: 'Student' },
  { value: 'teacher', label: 'Teacher / Judge' },
  { value: 'admin', label: 'Admin' },
]

export default function UserManagementPage() {
  const { token, user: currentUser } = useAuth()
  const [users, setUsers] = useState([])
  const [total, setTotal] = useState(0)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [query, setQuery] = useState('')
  const [roleFilter, setRoleFilter] = useState('all')
  const [statusFilter, setStatusFilter] = useState('all')
  const [page, setPage] = useState(0)
  const [pending, setPending] = useState(null)
  const [busyId, setBusyId] = useState(null)

  const loadUsers = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      const result = await usersApi.list(token, {
        skip: String(page * 100),
        limit: '100',
        role: roleFilter === 'all' ? undefined : roleFilter,
        is_active: statusFilter === 'all' ? undefined : statusFilter,
      })
      setUsers(result?.items || [])
      setTotal(result?.total || 0)
    } catch (requestError) {
      setError(requestError.message)
    } finally {
      setLoading(false)
    }
  }, [token, page, roleFilter, statusFilter])

  useEffect(() => { loadUsers() }, [loadUsers])

  const filtered = useMemo(
    () => users.filter((item) => `${item.full_name} ${item.email}`.toLowerCase().includes(query.toLowerCase())),
    [users, query],
  )

  async function performAction(action) {
    const target = pending
    if (!target) return
    setBusyId(target.id)
    setError('')
    setNotice('')
    try {
      if (action === 'delete') {
        await usersApi.remove(token, target.id)
        setUsers((items) => items.filter((item) => item.id !== target.id))
        setTotal((count) => Math.max(0, count - 1))
        setNotice(`Deleted ${target.full_name}.`)
      }
      if (action === 'status') {
        const updated = await usersApi.updateStatus(token, target.id, !target.is_active)
        setUsers((items) => items.map((item) => (item.id === target.id ? updated : item)))
        setNotice(`${updated.is_active ? 'Activated' : 'Deactivated'} ${updated.full_name}.`)
      }
      if (action === 'role') {
        const updated = await usersApi.updateRole(token, target.id, target.nextRole)
        setUsers((items) => items.map((item) => (item.id === target.id ? updated : item)))
        setNotice(`Updated role for ${updated.full_name} to ${updated.role}.`)
      }
      setPending(null)
    } catch (requestError) {
      if (action === 'delete' && requestError.status === 409) {
        setPending({ ...target, action: 'status', conflictMessage: requestError.message })
      } else {
        setError(requestError.message)
        setPending(null)
      }
    } finally {
      setBusyId(null)
    }
  }

  const columns = [
    {
      key: 'user',
      label: 'User',
      render: (item) => (
        <div className="user-cell">
          <span className="user-cell__avatar">{item.full_name?.[0]?.toUpperCase()}</span>
          <span>
            <strong>{item.full_name}</strong>
            <small>{item.email}</small>
          </span>
        </div>
      ),
    },
    {
      key: 'role',
      label: 'Role',
      render: (item) => (
        <select
          className="table-select"
          aria-label={`Role for ${item.full_name}`}
          value={item.role}
          disabled={busyId === item.id || item.id === currentUser.id}
          onChange={(event) => setPending({ ...item, action: 'role', nextRole: event.target.value })}
        >
          {roleOptions.map((option) => (
            <option key={option.value} value={option.value}>{option.label}</option>
          ))}
        </select>
      ),
    },
    {
      key: 'is_active',
      label: 'Status',
      render: (item) => (
        <span className={`status-pill${item.is_active ? ' status-pill--active' : ' status-pill--inactive'}`}>
          <span />{item.is_active ? 'Active' : 'Inactive'}
        </span>
      ),
    },
    {
      key: 'actions',
      label: 'Actions',
      render: (item) => (
        <div className="table-actions">
          <Button
            size="small"
            variant="secondary"
            disabled={busyId === item.id || item.id === currentUser.id}
            onClick={() => setPending({ ...item, action: 'status' })}
          >
            {item.is_active ? 'Deactivate' : 'Activate'}
          </Button>
          <Button
            size="small"
            variant="ghost"
            aria-label={`Delete ${item.full_name}`}
            disabled={busyId === item.id || item.id === currentUser.id}
            onClick={() => setPending({ ...item, action: 'delete' })}
          >
            <UserX size={15} />
          </Button>
        </div>
      ),
    },
  ]

  return (
    <div className="dashboard-page">
      <div className="page-heading">
        <div>
          <p className="eyebrow">Administration</p>
          <h1>User management</h1>
          <p className="page-heading__sub">Review user access, filter by role or status, and manage platform accounts.</p>
        </div>
        <span className="live-badge"><span /> API enabled</span>
      </div>

      {notice && <p className="form-success" role="status">{notice}</p>}
      {error && <ErrorMessage title="Could not update user directory">{error}</ErrorMessage>}

      <Card className="directory-card">
        <div className="directory-toolbar" style={{ flexWrap: 'wrap', gap: '12px' }}>
          <div>
            <h2 className="card__title">User directory</h2>
            <p className="card__description">{total} matching account(s)</p>
          </div>
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: '10px', alignItems: 'center' }}>
            <Select
              id="user-role-filter"
              label="Role"
              value={roleFilter}
              onChange={(e) => { setRoleFilter(e.target.value); setPage(0) }}
              options={[
                { value: 'all', label: 'All roles' },
                { value: 'student', label: 'Student' },
                { value: 'teacher', label: 'Teacher' },
                { value: 'admin', label: 'Admin' },
              ]}
            />
            <Select
              id="user-status-filter"
              label="Status"
              value={statusFilter}
              onChange={(e) => { setStatusFilter(e.target.value); setPage(0) }}
              options={[
                { value: 'all', label: 'All statuses' },
                { value: 'true', label: 'Active' },
                { value: 'false', label: 'Inactive' },
              ]}
            />
            <label className="directory-search">
              <Search size={15} aria-hidden="true" />
              <span className="sr-only">Filter loaded page</span>
              <input
                aria-label="Filter users on this page by name or email"
                type="search"
                placeholder="Filter loaded page"
                value={query}
                onChange={(event) => setQuery(event.target.value)}
              />
            </label>
          </div>
        </div>

        {loading ? (
          <Loading label="Loading users…" />
        ) : filtered.length ? (
          <Table columns={columns} rows={filtered} getRowKey={(item) => item.id} />
        ) : (
          <EmptyState
            title={error ? 'User directory unavailable' : 'No users found'}
            description={error ? 'Check your connection and try again.' : 'Try adjusting your filters.'}
            action={error && <Button variant="secondary" onClick={loadUsers}>Retry</Button>}
          />
        )}

        <div className="pagination">
          <span>Page {page + 1} of {Math.max(1, Math.ceil(total / 100))} · Text filter applies to the loaded page (up to 100 rows)</span>
          <div>
            <Button size="small" variant="secondary" disabled={page === 0 || loading} onClick={() => setPage((value) => Math.max(0, value - 1))}>
              Previous
            </Button>
            <Button size="small" variant="secondary" disabled={(page + 1) * 100 >= total || loading} onClick={() => setPage((value) => value + 1)}>
              Next
            </Button>
          </div>
        </div>
      </Card>

      {pending && (
        <ConfirmDialog
          title={
            pending.action === 'delete'
              ? 'Delete this account?'
              : pending.action === 'role'
                ? 'Change account role?'
                : `${pending.is_active ? 'Deactivate' : 'Activate'} this account?`
          }
          confirmLabel={
            pending.action === 'delete'
              ? 'Delete account'
              : pending.action === 'role'
                ? 'Update role'
                : pending.is_active
                  ? 'Deactivate account'
                  : 'Activate account'
          }
          destructive={pending.action === 'delete' || (pending.action === 'status' && pending.is_active)}
          busy={busyId === pending.id}
          onCancel={() => setPending(null)}
          onConfirm={() => performAction(pending.action)}
        >
          {pending.conflictMessage && (
            <ErrorMessage title="Deletion blocked to preserve records">{pending.conflictMessage}</ErrorMessage>
          )}
          {pending.action === 'delete' ? (
            <p>
              This permanently deletes <strong>{pending.full_name}</strong> if they have no historical academic records.
            </p>
          ) : pending.action === 'role' ? (
            <p>Change <strong>{pending.full_name}</strong> from {pending.role} to {pending.nextRole}?</p>
          ) : (
            <p>
              {pending.is_active
                ? `Deactivate ${pending.full_name}? Their historical submissions and records will be preserved.`
                : `Activate ${pending.full_name} so they can access the platform again?`}
            </p>
          )}
        </ConfirmDialog>
      )}
    </div>
  )
}
