import { Link } from 'react-router-dom'
import { LogOut } from 'lucide-react'
import Button from './Button.jsx'

export default function Navbar({ onMenuClick, onLogout, user }) {
  const initial = user?.full_name?.trim()?.[0]?.toUpperCase() || 'U'
  return <header className="navbar"><Button className="navbar__menu" variant="ghost" size="small" aria-label="Open navigation menu" aria-controls="primary-sidebar" onClick={onMenuClick}><span aria-hidden="true">☰</span></Button><Link className="brand" to="/dashboard" aria-label="CodeJudge dashboard"><span className="brand__mark" aria-hidden="true">&lt;/&gt;</span><span>Code<span className="brand__accent">Judge</span></span></Link><div className="navbar__right"><span className="navbar__context">Online Code Judge Platform</span><span className="navbar__user">{user?.full_name}</span><div className="avatar" aria-label={`${user?.full_name || 'User'} profile`}>{initial}</div><Button variant="ghost" size="small" onClick={onLogout} aria-label="Sign out"><LogOut size={16} /><span className="logout-label">Sign out</span></Button></div></header>
}
