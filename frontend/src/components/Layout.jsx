import { NavLink, Outlet, useNavigate } from 'react-router-dom'
import { useAlerts } from '../lib/alerts'
import { useAuth } from '../lib/auth'
import { Toasts } from './ui'

const NAV = [
  { to: '/', label: 'Overview', icon: 'M3 12l9-9 9 9M5 10v10h14V10' },
  { to: '/incidents', label: 'Incidents', icon: 'M12 9v4m0 4h.01M10.3 3.9 1.8 18a2 2 0 0 0 1.7 3h17a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0z' },
  { to: '/cameras', label: 'Cameras & zones', icon: 'M15 10l5-3v10l-5-3M3 7h12v10H3z' },
  { to: '/analytics', label: 'Analytics', icon: 'M4 20V10m6 10V4m6 16v-7m4 7H2' },
  { to: '/admin', label: 'Administration', icon: 'M12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6zM19.4 15a1.7 1.7 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-1.8-.3 1.7 1.7 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1a1.7 1.7 0 0 0-1.1-1.5 1.7 1.7 0 0 0-1.8.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.8 1.7 1.7 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1a1.7 1.7 0 0 0 1.5-1.1 1.7 1.7 0 0 0-.3-1.8l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.8.3H9a1.7 1.7 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.1a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.8-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.8V9a1.7 1.7 0 0 0 1.5 1H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1z', admin: true },
]

export default function Layout() {
  const { user, logout } = useAuth()
  const { connected, feed } = useAlerts()
  const nav = useNavigate()
  const fresh = feed.filter((f) => f.status === 'new').length

  return (
    <div className="flex min-h-screen">
      <aside className="sticky top-0 flex h-screen w-60 shrink-0 flex-col border-r border-slate-800 bg-slate-950 p-4">
        <div className="mb-8 flex items-center gap-2 px-2">
          <svg viewBox="0 0 24 24" className="h-7 w-7 fill-red-500"><path d="M12 2 3 6v6c0 5 3.8 9.4 9 10 5.2-.6 9-5 9-10V6z" /></svg>
          <div>
            <div className="font-semibold leading-tight">CampusGuard AI</div>
            <div className="text-[11px] text-slate-500">Campus safety console</div>
          </div>
        </div>
        <nav className="flex flex-col gap-1">
          {NAV.filter((n) => !n.admin || user.role === 'admin').map((n) => (
            <NavLink key={n.to} to={n.to} end={n.to === '/'}
              className={({ isActive }) => `flex items-center gap-3 rounded-lg px-3 py-2 text-sm ${isActive ? 'bg-slate-800 text-white' : 'text-slate-400 hover:bg-slate-900 hover:text-slate-200'}`}>
              <svg viewBox="0 0 24 24" className="h-4 w-4 fill-none stroke-current" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d={n.icon} /></svg>
              {n.label}
              {n.to === '/incidents' && fresh > 0 && <span className="ml-auto rounded-full bg-red-600 px-1.5 text-xs text-white">{fresh}</span>}
            </NavLink>
          ))}
        </nav>
        <div className="mt-auto space-y-3 border-t border-slate-800 pt-4 text-xs">
          <div className="flex items-center gap-2 text-slate-400">
            <span className={`h-2 w-2 rounded-full ${connected ? 'bg-emerald-500' : 'animate-pulse bg-red-500'}`} />
            {connected ? 'Live alerts connected' : 'Reconnecting…'}
          </div>
          <div>
            <div className="font-medium text-slate-200">{user.full_name || user.username}</div>
            <div className="capitalize text-slate-500">{user.role}</div>
          </div>
          <button className="btn-ghost w-full" onClick={() => { logout(); nav('/login') }}>Sign out</button>
        </div>
      </aside>
      <main className="min-w-0 flex-1 p-6 lg:p-8">
        <Outlet />
      </main>
      <Toasts />
    </div>
  )
}
