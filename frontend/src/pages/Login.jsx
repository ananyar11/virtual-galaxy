import { useState } from 'react'
import { Navigate, useNavigate } from 'react-router-dom'
import { errMsg } from '../lib/api'
import { useAuth } from '../lib/auth'

export default function Login() {
  const { user, login } = useAuth()
  const nav = useNavigate()
  const [u, setU] = useState('')
  const [p, setP] = useState('')
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)
  if (user) return <Navigate to="/" replace />

  const submit = async (e) => {
    e.preventDefault()
    setBusy(true)
    setErr('')
    try {
      await login(u, p)
      nav('/')
    } catch (ex) {
      setErr(errMsg(ex))
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="flex min-h-screen items-center justify-center bg-[radial-gradient(ellipse_at_top,_#1e293b,_#020617_60%)] p-4">
      <form onSubmit={submit} className="card w-full max-w-sm space-y-4 bg-slate-900/90 p-8">
        <div className="flex items-center gap-3">
          <svg viewBox="0 0 24 24" className="h-9 w-9 fill-red-500"><path d="M12 2 3 6v6c0 5 3.8 9.4 9 10 5.2-.6 9-5 9-10V6z" /></svg>
          <div>
            <h1 className="text-xl font-semibold">CampusGuard AI</h1>
            <p className="text-xs text-slate-400">Turn existing CCTV into verified, actionable alerts</p>
          </div>
        </div>
        <div>
          <label className="label" htmlFor="u">Username</label>
          <input id="u" className="input" value={u} onChange={(e) => setU(e.target.value)} autoFocus autoComplete="username" />
        </div>
        <div>
          <label className="label" htmlFor="p">Password</label>
          <input id="p" type="password" className="input" value={p} onChange={(e) => setP(e.target.value)} autoComplete="current-password" />
        </div>
        {err && <div className="text-sm text-red-400">{err}</div>}
        <button className="btn-primary w-full" disabled={busy || !u || !p}>{busy ? 'Signing in…' : 'Sign in'}</button>
        <p className="text-center text-xs text-slate-500">Demo accounts are listed in the README. Every sign-in is audited.</p>
      </form>
    </div>
  )
}
