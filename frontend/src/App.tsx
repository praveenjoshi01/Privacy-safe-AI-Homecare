import { Navigate, Outlet, Route, Routes } from 'react-router'
import { useAuth } from './auth'
import type { Role } from './api/client'
import Audit from './pages/Audit'
import Handover from './pages/Handover'
import Login from './pages/Login'
import Review from './pages/Review'
import Visit from './pages/Visit'
import Visits from './pages/Visits'
import './App.css'

function Shell() {
  const { user, ready, signOut } = useAuth()
  if (!ready) return <p role="status" className="narrow">Loading…</p>
  if (!user) return <Navigate to="/login" replace />
  return (
    <>
      <header className="bar">
        <span>
          {user.name} <span className="hint">({user.role})</span>
        </span>
        <button onClick={() => void signOut()}>Sign out</button>
      </header>
      <main>
        <Outlet />
      </main>
    </>
  )
}

function Only({ role, children }: { role: Role; children: React.ReactNode }) {
  const { user } = useAuth()
  return user?.role === role ? <>{children}</> : <p role="alert" className="error">This page is for the role {role}.</p>
}

function Home() {
  const { user } = useAuth()
  if (user?.role === 'nurse') return <Visits />
  if (user?.role === 'admin') return <Navigate to="/audit" replace />
  return (
    <>
      <h1>Reviewer</h1>
      <p>The reviewer role has no screen in this demo. Approved entries can be read through their link.</p>
    </>
  )
}

export default function App() {
  const { user, ready } = useAuth()
  return (
    <Routes>
      <Route path="/login" element={ready && user ? <Navigate to="/" replace /> : <Login />} />
      <Route element={<Shell />}>
        <Route path="/" element={<Home />} />
        <Route path="/visits/:visitId" element={<Only role="nurse"><Visit /></Only>} />
        <Route path="/entries/:entryId" element={<Review />} />
        <Route path="/clients/:clientId/handover" element={<Only role="nurse"><Handover /></Only>} />
        <Route path="/audit" element={<Only role="admin"><Audit /></Only>} />
        <Route path="*" element={<p>Page not found.</p>} />
      </Route>
    </Routes>
  )
}
