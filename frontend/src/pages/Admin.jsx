import { useEffect, useState } from 'react'
import { Navigate } from 'react-router-dom'
import { api, errMsg } from '../lib/api'
import { useAuth } from '../lib/auth'
import { fmtTime } from '../lib/format'

function Users() {
  const { user: me } = useAuth()
  const [users, setUsers] = useState([])
  const [form, setForm] = useState({ username: '', full_name: '', password: '', role: 'operator' })
  const [err, setErr] = useState('')
  const load = () => api.get('/users').then((r) => setUsers(r.data))
  useEffect(() => { load() }, [])

  const create = async (e) => {
    e.preventDefault()
    setErr('')
    try {
      await api.post('/users', form)
      setForm({ username: '', full_name: '', password: '', role: 'operator' })
      load()
    } catch (ex) { setErr(errMsg(ex)) }
  }
  const patch = async (u, body) => {
    setErr('')
    try { await api.patch(`/users/${u.id}`, body); load() } catch (ex) { setErr(errMsg(ex)) }
  }
  const resetPw = (u) => {
    const pw = prompt(`New password for ${u.username} (min 8 characters)`)
    if (pw) patch(u, { password: pw })
  }

  return (
    <div className="grid gap-4 lg:grid-cols-3">
      <div className="card overflow-x-auto lg:col-span-2">
        <table className="w-full">
          <thead className="border-b border-slate-800"><tr><th className="th">User</th><th className="th">Role</th><th className="th">Status</th><th className="th" /></tr></thead>
          <tbody className="divide-y divide-slate-800">
            {users.map((u) => (
              <tr key={u.id}>
                <td className="td"><div className="font-medium">{u.username}</div><div className="text-xs text-slate-500">{u.full_name}</div></td>
                <td className="td">
                  <select className="input w-auto py-1" value={u.role} disabled={u.id === me.id} onChange={(e) => patch(u, { role: e.target.value })}>
                    <option value="admin">Admin</option><option value="operator">Operator</option><option value="viewer">Viewer</option>
                  </select>
                </td>
                <td className="td">{u.active ? <span className="text-emerald-400">Active</span> : <span className="text-slate-500">Disabled</span>}</td>
                <td className="td space-x-3 text-right text-xs">
                  <button className="text-slate-400 hover:text-white" onClick={() => resetPw(u)}>Reset password</button>
                  {u.id !== me.id && <button className="text-slate-400 hover:text-white" onClick={() => patch(u, { active: !u.active })}>{u.active ? 'Disable' : 'Enable'}</button>}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <form onSubmit={create} className="card space-y-3 p-4">
        <h2 className="font-semibold">Add user</h2>
        <input className="input" placeholder="Username" required value={form.username} onChange={(e) => setForm({ ...form, username: e.target.value })} />
        <input className="input" placeholder="Full name" value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} />
        <input className="input" type="password" placeholder="Password (min 8)" required value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} />
        <select className="input" value={form.role} onChange={(e) => setForm({ ...form, role: e.target.value })}>
          <option value="operator">Operator — watches feeds, reviews alerts</option>
          <option value="viewer">Viewer — sees alerts &amp; stats, never footage</option>
          <option value="admin">Admin — cameras, zones, users, settings</option>
        </select>
        {err && <div className="text-sm text-red-400">{err}</div>}
        <button className="btn-primary w-full">Create user</button>
      </form>
    </div>
  )
}

function Settings() {
  const [s, setS] = useState(null)
  const [msg, setMsg] = useState('')
  useEffect(() => { api.get('/settings').then((r) => setS(r.data)) }, [])
  if (!s) return null
  const save = async (e) => {
    e.preventDefault()
    try {
      const { data } = await api.put('/settings', { ...s, retention_days: Number(s.retention_days), confirm_frames: Number(s.confirm_frames), min_confidence: Number(s.min_confidence) })
      setS(data)
      setMsg('Saved. Running cameras picked up the change.')
    } catch (ex) { setMsg(errMsg(ex)) }
  }
  return (
    <form onSubmit={save} className="card max-w-2xl space-y-4 p-4">
      <h2 className="font-semibold">Privacy & detection</h2>
      <label className="flex items-start gap-3 text-sm">
        <input type="checkbox" className="mt-1" checked={s.blur_people_in_evidence} onChange={(e) => setS({ ...s, blur_people_in_evidence: e.target.checked })} />
        <span>Blur faces in stored evidence<span className="block text-xs text-slate-500">Evidence shows what happened, not who. Reviewers can request original footage from the NVR through the normal process.</span></span>
      </label>
      <div className="grid gap-4 sm:grid-cols-3">
        <div><label className="label">Keep incidents (days)</label><input type="number" min="1" max="365" className="input" value={s.retention_days} onChange={(e) => setS({ ...s, retention_days: e.target.value })} /></div>
        <div><label className="label">Confirm frames</label><input type="number" min="1" max="30" className="input" value={s.confirm_frames} onChange={(e) => setS({ ...s, confirm_frames: e.target.value })} /></div>
        <div><label className="label">Min confidence</label><input type="number" min="0.1" max="0.95" step="0.05" className="input" value={s.min_confidence} onChange={(e) => setS({ ...s, min_confidence: e.target.value })} /></div>
      </div>
      <p className="text-xs text-slate-500">Raise confirm frames or min confidence if you see flicker alerts; lower them if real entries are missed. Incidents and evidence older than the retention period are deleted automatically.</p>
      <div className="flex items-center gap-3"><button className="btn-primary">Save settings</button>{msg && <span className="text-sm text-slate-400">{msg}</span>}</div>
    </form>
  )
}

function Audit() {
  const [rows, setRows] = useState([])
  useEffect(() => { api.get('/audit?limit=300').then((r) => setRows(r.data)) }, [])
  return (
    <div className="card overflow-x-auto">
      <table className="w-full">
        <thead className="border-b border-slate-800"><tr><th className="th">When</th><th className="th">Who</th><th className="th">Action</th><th className="th">Target</th><th className="th">Detail</th></tr></thead>
        <tbody className="divide-y divide-slate-800">
          {rows.map((r) => (
            <tr key={r.id}>
              <td className="td whitespace-nowrap text-slate-400">{fmtTime(r.created_at)}</td>
              <td className="td">{r.username}</td>
              <td className="td"><code className="text-xs text-red-300">{r.action}</code></td>
              <td className="td">{r.target}</td>
              <td className="td max-w-sm truncate text-xs text-slate-500" title={r.detail}>{r.detail}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

const TABS = { users: ['Users & roles', Users], settings: ['Privacy & detection', Settings], audit: ['Audit log', Audit] }

export default function Admin() {
  const { can } = useAuth()
  const [tab, setTab] = useState('users')
  if (!can('admin')) return <Navigate to="/" replace />
  const Comp = TABS[tab][1]
  return (
    <div className="space-y-4">
      <header>
        <h1 className="text-2xl font-semibold">Administration</h1>
        <p className="text-sm text-slate-400">Who can see what, how long footage is kept, and a record of every access.</p>
      </header>
      <div className="flex gap-1 border-b border-slate-800">
        {Object.entries(TABS).map(([k, [l]]) => (
          <button key={k} onClick={() => setTab(k)} className={`-mb-px border-b-2 px-4 py-2 text-sm ${tab === k ? 'border-red-500 text-white' : 'border-transparent text-slate-400 hover:text-slate-200'}`}>{l}</button>
        ))}
      </div>
      <Comp />
    </div>
  )
}
