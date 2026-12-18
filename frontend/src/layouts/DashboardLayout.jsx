import { useState } from 'react'
import { Outlet } from 'react-router-dom'
import Navbar from '../components/Navbar.jsx'
import Sidebar from '../components/Sidebar.jsx'
import { useAuth } from '../auth/AuthContext.jsx'
import { useNavigate } from 'react-router-dom'

export default function DashboardLayout() {
  const [sidebarOpen, setSidebarOpen] = useState(false)
  const { user, logout } = useAuth()
  const navigate = useNavigate()
  function handleLogout() { logout(); navigate('/login', { replace: true }) }
  return <div className="app-shell"><a className="skip-link" href="#main-content">Skip to content</a><Navbar user={user} onLogout={handleLogout} onMenuClick={() => setSidebarOpen(true)} /><div className="workspace"><Sidebar role={user?.role} open={sidebarOpen} onClose={() => setSidebarOpen(false)} /><main className="page-content" id="main-content"><Outlet /></main></div></div>
}
