import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import {
  ArcElement, BarElement, CategoryScale, Chart as ChartJS, Filler, Legend, LinearScale, LineElement, PointElement, Tooltip,
} from 'chart.js'
import './index.css'
import Layout from './components/Layout'
import { AlertsProvider } from './lib/alerts'
import { AuthProvider, useAuth } from './lib/auth'
import Admin from './pages/Admin'
import Analytics from './pages/Analytics'
import CameraDetail from './pages/CameraDetail'
import Cameras from './pages/Cameras'
import Dashboard from './pages/Dashboard'
import Incidents from './pages/Incidents'
import Login from './pages/Login'

ChartJS.register(ArcElement, BarElement, CategoryScale, LinearScale, LineElement, PointElement, Filler, Legend, Tooltip)
ChartJS.defaults.color = '#94a3b8'
ChartJS.defaults.borderColor = '#1e293b'
ChartJS.defaults.font.family = 'Inter, Segoe UI, system-ui, sans-serif'

function Protected() {
  const { user } = useAuth()
  if (!user) return <Navigate to="/login" replace />
  return (
    <AlertsProvider>
      <Layout />
    </AlertsProvider>
  )
}

createRoot(document.getElementById('root')).render(
  <StrictMode>
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/login" element={<Login />} />
          <Route element={<Protected />}>
            <Route index element={<Dashboard />} />
            <Route path="incidents" element={<Incidents />} />
            <Route path="cameras" element={<Cameras />} />
            <Route path="cameras/:id" element={<CameraDetail />} />
            <Route path="analytics" element={<Analytics />} />
            <Route path="admin" element={<Admin />} />
          </Route>
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  </StrictMode>,
)
