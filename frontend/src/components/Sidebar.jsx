import { NavLink } from 'react-router-dom'
import { Activity, BookOpen, LayoutDashboard, ShieldCheck, Users, ClipboardList } from 'lucide-react'
import Button from './Button.jsx'

const navigationByRole = {
  student: [
    { label: 'Overview', path: '/dashboard', Icon: LayoutDashboard },
    { label: 'Problems', path: '/problems', Icon: BookOpen },
    { label: 'Submissions', path: '/submissions', Icon: Activity },
  ],
  teacher: [
    { label: 'Overview', path: '/dashboard', Icon: LayoutDashboard },
    { label: 'Problem management', path: '/teacher/problems', Icon: BookOpen },
    { label: 'Submissions', path: '/submissions', Icon: Activity },
  ],
  admin: [
    { label: 'Overview', path: '/dashboard', Icon: LayoutDashboard },
    { label: 'User management', path: '/admin/users', Icon: Users },
    { label: 'Problem management', path: '/teacher/problems', Icon: ClipboardList },
    { label: 'Submissions', path: '/submissions', Icon: Activity },
  ],
}

export default function Sidebar({ open, onClose, role = 'student' }) {
  const nav = navigationByRole[role] || navigationByRole.student
  const roleLabel = role === 'admin' ? 'Administrator' : role === 'teacher' ? 'Teacher / Judge' : 'Student'
  const RoleIcon = role === 'admin' ? ShieldCheck : role === 'teacher' ? ClipboardList : Activity
  return (
    <>
      {open && <button className="sidebar-backdrop" aria-label="Close navigation menu" onClick={onClose} />}
      <aside id="primary-sidebar" className={`sidebar${open ? ' sidebar--open' : ''}`} aria-label="Primary navigation">
        <div className="sidebar__heading">
          <span className="sidebar__section-label">Workspace</span>
          <Button className="sidebar__close" variant="ghost" size="small" aria-label="Close navigation menu" onClick={onClose}>×</Button>
        </div>
        <nav className="sidebar__nav">
          {nav.map(({ label, path, Icon }) => (
            <NavLink
              end={path === '/dashboard'}
              className={({ isActive }) => `nav-link${isActive ? ' nav-link--active' : ''}`}
              key={path}
              to={path}
              onClick={onClose}
            >
              <Icon size={17} aria-hidden="true" />
              <span>{label}</span>
            </NavLink>
          ))}
        </nav>
        <div className="sidebar__bottom">
          <span className="sidebar__section-label">Current role</span>
          <div className="role-chip"><RoleIcon size={14} aria-hidden="true" /> {roleLabel}</div>
          <p className="sidebar__note">A focused space to practice, submit, and improve.</p>
        </div>
      </aside>
    </>
  )
}
