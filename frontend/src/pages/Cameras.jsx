import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { Empty, Modal } from '../components/ui'
import { api, errMsg } from '../lib/api'
import { useAlerts } from '../lib/alerts'
import { useAuth } from '../lib/auth'
import { CAM_STATUS } from '../lib/format'

function AddCamera({ onClose, onAdded }) {
  const [type, setType] = useState('file')
  const [form, setForm] = useState({ name: '', location: '', source: '', simulate_time: '', process_fps: 5 })
  const [file, setFile] = useState(null)
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)
  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value })

  const submit = async (e) => {
    e.preventDefault()
    setBusy(true)
    setErr('')
    try {
      let r
      if (type === 'file') {
        const fd = new FormData()
        Object.entries(form).forEach(([k, v]) => k !== 'source' && fd.append(k, v))
        fd.append('file', file)
        r = await api.post('/cameras/upload', fd)
      } else {
        r = await api.post('/cameras', { ...form, source_type: type, simulate_time: null, process_fps: Number(form.process_fps) })
      }
      onAdded(r.data)
    } catch (ex) {
      setErr(errMsg(ex))
    } finally {
      setBusy(false)
    }
  }

  return (
    <Modal title="Add camera" onClose={onClose}>
      <form onSubmit={submit} className="space-y-3">
        <div className="grid grid-cols-3 gap-2">
          {[['file', 'Recorded video'], ['rtsp', 'IP / RTSP camera'], ['webcam', 'Webcam']].map(([k, l]) => (
            <button type="button" key={k} onClick={() => setType(k)} className={`btn ${type === k ? 'bg-red-600 text-white' : 'border border-slate-700 text-slate-300'}`}>{l}</button>
          ))}
        </div>
        <div className="grid grid-cols-2 gap-3">
          <div><label className="label">Name</label><input className="input" required value={form.name} onChange={set('name')} placeholder="Chemistry lab door" /></div>
          <div><label className="label">Location</label><input className="input" value={form.location} onChange={set('location')} placeholder="Block B, 2nd floor" /></div>
        </div>
        {type === 'file' && (
          <>
            <div><label className="label">Video file</label><input type="file" accept="video/*" required onChange={(e) => setFile(e.target.files[0])} className="input file:mr-3 file:rounded file:border-0 file:bg-slate-800 file:px-2 file:text-slate-200" /></div>
            <div>
              <label className="label">Clip recorded at (optional, HH:MM)</label>
              <input className="input" value={form.simulate_time} onChange={set('simulate_time')} placeholder="22:30" />
              <p className="mt-1 text-xs text-slate-500">Time-based rules (after-hours, night) use this instead of the current clock, so old footage is judged by when it was recorded.</p>
            </div>
          </>
        )}
        {type === 'rtsp' && <div><label className="label">Stream URL</label><input className="input" required value={form.source} onChange={set('source')} placeholder="rtsp://user:pass@192.168.1.20:554/stream1" /></div>}
        {type === 'webcam' && <div><label className="label">Device index</label><input className="input" required value={form.source} onChange={set('source')} placeholder="0" /></div>}
        <div>
          <label className="label">Analysis rate (frames per second)</label>
          <input type="number" min="0.5" max="30" step="0.5" className="input" value={form.process_fps} onChange={set('process_fps')} />
          <p className="mt-1 text-xs text-slate-500">5 fps is plenty for intrusion and loitering, and keeps CPU-only laptops responsive.</p>
        </div>
        {err && <div className="text-sm text-red-400">{err}</div>}
        <button className="btn-primary w-full" disabled={busy}>{busy ? 'Adding…' : 'Add camera'}</button>
      </form>
    </Modal>
  )
}

export default function Cameras() {
  const { can } = useAuth()
  const { camStatus } = useAlerts()
  const [cams, setCams] = useState([])
  const [adding, setAdding] = useState(false)
  const [err, setErr] = useState('')

  const load = () => api.get('/cameras').then((r) => setCams(r.data))
  useEffect(() => {
    load()
    const t = setInterval(load, 5000)
    return () => clearInterval(t)
  }, [])

  const act = async (id, action) => {
    setErr('')
    try {
      await api.post(`/cameras/${id}/${action}`)
      setTimeout(load, 600)
    } catch (e) {
      setErr(errMsg(e))
    }
  }

  return (
    <div className="space-y-4">
      <header className="flex items-end justify-between">
        <div>
          <h1 className="text-2xl font-semibold">Cameras & zones</h1>
          <p className="text-sm text-slate-400">Works with the cameras you already have: recorded footage, IP/RTSP streams or a webcam.</p>
        </div>
        {can('admin') && <button className="btn-primary" onClick={() => setAdding(true)}>+ Add camera</button>}
      </header>
      {err && <div className="text-sm text-red-400">{err}</div>}
      {cams.length === 0 ? (
        <Empty>No cameras yet. Upload a CCTV clip to try the system.</Empty>
      ) : (
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
          {cams.map((c) => {
            const st = camStatus[c.id]?.status || c.status
            const stats = camStatus[c.id]?.stats || c.stats
            return (
              <div key={c.id} className="card flex flex-col p-4">
                <div className="flex items-start justify-between gap-2">
                  <div className="min-w-0">
                    <Link to={`/cameras/${c.id}`} className="font-semibold hover:underline">{c.name}</Link>
                    <div className="truncate text-xs text-slate-500">{c.location || '—'} · {c.source_type}: {c.source}</div>
                  </div>
                  <span className="flex items-center gap-1.5 text-xs capitalize text-slate-300"><span className={`h-2 w-2 rounded-full ${CAM_STATUS[st]}`} />{st}</span>
                </div>
                <div className="mt-3 grid grid-cols-3 gap-2 text-center text-xs">
                  <div className="rounded-lg bg-slate-950 p-2"><div className="text-lg font-semibold">{c.zone_count}</div>zones</div>
                  <div className="rounded-lg bg-slate-950 p-2"><div className="text-lg font-semibold">{stats?.people ?? '—'}</div>people now</div>
                  <div className="rounded-lg bg-slate-950 p-2"><div className="text-lg font-semibold">{stats?.fps ?? '—'}</div>fps</div>
                </div>
                {c.simulate_time && <div className="mt-2 text-xs text-amber-300/80">Clock simulated from {c.simulate_time}</div>}
                {stats?.detector && <div className="mt-1 text-xs text-slate-500">Detector: {stats.detector}</div>}
                <div className="mt-4 flex gap-2">
                  <Link to={`/cameras/${c.id}`} className="btn-ghost flex-1">{can('admin') ? 'View & edit zones' : 'View'}</Link>
                  {can('admin', 'operator') && (st === 'running' || st === 'offline'
                    ? <button className="btn-ghost" onClick={() => act(c.id, 'stop')}>Stop</button>
                    : <button className="btn-ok" onClick={() => act(c.id, 'start')}>Start</button>)}
                </div>
              </div>
            )
          })}
        </div>
      )}
      {adding && <AddCamera onClose={() => setAdding(false)} onAdded={() => { setAdding(false); load() }} />}
    </div>
  )
}
