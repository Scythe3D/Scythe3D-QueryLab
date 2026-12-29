import { NavLink, Outlet } from 'react-router-dom'
import { useEffect, useState } from 'react'
import { api } from '../services/api'
import { useAuth } from '../auth'

export default function AppLayout() {
  const { user, signOut } = useAuth()
  const [online, setOnline] = useState(true)

  useEffect(() => {
    let mounted = true
    api.health()
      .then(() => mounted && setOnline(true))
      .catch(() => mounted && setOnline(false))
    return () => { mounted = false }
  }, [])

  return (
    <div className="app-shell">
      <header className="topbar">
        <div className="brand">
          <span className="brand-mark">Q3</span>
          <span>QueryLab<small>Local SQLite workspace</small></span>
        </div>
        <nav className="nav" aria-label="Primary">
          <NavLink to="/workspace" className={({ isActive }) => `nav-link${isActive ? ' active' : ''}`}>Workspace</NavLink>
          <NavLink to="/learn" className={({ isActive }) => `nav-link${isActive ? ' active' : ''}`}>Learn SQL</NavLink>
          <NavLink to="/" end className={({ isActive }) => `nav-link${isActive ? ' active' : ''}`}>Overview</NavLink>
        </nav>
        <div className="top-status" role="status">
          <span className={`status-dot${online ? '' : ' offline'}`} />
          {online ? 'Backend connected' : 'Backend offline'}
        </div>
        <div className="top-user">
          <span className="top-username" title={user?.is_guest ? 'Demo workspace' : undefined}>
            {user?.username}{user?.is_guest ? ' · demo' : ''}
          </span>
          <button type="button" className="button ghost small" onClick={() => void signOut()}>
            Sign out
          </button>
        </div>
      </header>
      <main className="page">
        <Outlet />
      </main>
    </div>
  )
}
