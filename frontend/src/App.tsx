import { Navigate, Route, Routes } from 'react-router-dom'
import AppLayout from './layouts/AppLayout'
import HomePage from './pages/HomePage'
import WorkspacePage from './pages/WorkspacePage'
import LearnPage from './pages/LearnPage'
import AuthScreen from './components/AuthScreen'
import { AuthProvider, useAuth } from './auth'

function AppRoutes() {
  const { status } = useAuth()
  if (status === 'loading') {
    return <div className="auth-screen"><p className="auth-hint">Loading…</p></div>
  }
  if (status === 'anonymous') {
    return <AuthScreen />
  }
  return (
    <Routes>
      <Route element={<AppLayout />}>
        <Route path="/" element={<HomePage />} />
        <Route path="/workspace" element={<WorkspacePage />} />
        <Route path="/learn" element={<LearnPage />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Routes>
  )
}

export default function App() {
  return (
    <AuthProvider>
      <AppRoutes />
    </AuthProvider>
  )
}
