import { useEffect, useRef, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { Empty } from '../components/ui'
import { api, errMsg, streamUrl } from '../lib/api'
import { useAlerts } from '../lib/alerts'
import { useAuth } from '../lib/auth'
import { CAM_STATUS, DAYS } from '../lib/format'
import { ZONE_TEMPLATES } from '../lib/zoneTemplates'

const BLANK = { name: '', restricted: true, schedule: [], loiter_seconds: '', crowd_limit: '', vehicles_prohibited: false, unattended_seconds: '', running_limit: '', sensitivity: 'medium', active: true }
const zoneColor = (z) => (z.restricted ? '#ef4444' : z.loiter_seconds ? '#f59e0b' : z.vehicles_prohibited || z.unattended_seconds || z.running_limit ? '#d946ef' : '#3b82f6')
const NUMERIC = ['loiter_seconds', 'crowd_limit', 'unattended_seconds', 'running_limit']
const describeZone = (z) => [
  z.restricted && (z.schedule.length ? `restricted outside ${z.schedule.map((w) => `${w.start}-${w.end}`).join(', ')}` : 'no entry'),
  z.loiter_seconds && `loiter > ${z.loiter_seconds}s`,
  z.crowd_limit && `> ${z.crowd_limit} people`,
  z.vehicles_prohibited && 'no vehicles',
  z.unattended_seconds && `bag unattended > ${z.unattended_seconds}s`,
  z.running_limit && `no running (> ${z.running_limit} body-heights/s)`,
  `${z.sensitivity} sensitivity`,
].filter(Boolean).join(' · ')

function ScheduleEditor({ value, onChange }) {
  const upd = (i, patch) => onChange(value.map((w, j) => (j === i ? { ...w, ...patch } : w)))
  return (
    <div className="space-y-2">
      {value.map((w, i) => (
        <div key={i} className="rounded-lg border border-slate-800 p-2">
          <div className="mb-2 flex flex-wrap gap-1">
            {DAYS.map((d, di) => (
              <button type="button" key={d} onClick={() => upd(i, { days: w.days.includes(di) ? w.days.filter((x) => x !== di) : [...w.days, di].sort() })}
                className={`rounded px-2 py-0.5 text-xs ${w.days.includes(di) ? 'bg-emerald-600 text-white' : 'bg-slate-800 text-slate-400'}`}>{d}</button>
            ))}
          </div>
          <div className="flex items-center gap-2 text-sm">
            <input type="time" className="input" value={w.start} onChange={(e) => upd(i, { start: e.target.value })} />
            <span className="text-slate-500">to</span>
            <input type="time" className="input" value={w.end} onChange={(e) => upd(i, { end: e.target.value })} />
            <button type="button" className="text-slate-500 hover:text-red-400" onClick={() => onChange(value.filter((_, j) => j !== i))} aria-label="Remove window">✕</button>
          </div>
        </div>
      ))}
      <button type="button" className="btn-ghost w-full text-xs" onClick={() => onChange([...value, { days: [0, 1, 2, 3, 4, 5], start: '08:00', end: '18:00' }])}>+ Add permitted-access window</button>
      <p className="text-xs text-slate-500">{value.length ? 'Entry inside these windows is normal; outside them it is flagged as after-hours.' : 'No windows: any entry is an intrusion (e.g. server room, terrace).'}</p>
    </div>
  )
}

export default function CameraDetail() {
  const { id } = useParams()
  const nav = useNavigate()
  const { can } = useAuth()
  const { camStatus } = useAlerts()
  const [cam, setCam] = useState(null)
  const [zones, setZones] = useState([])
  const [snap, setSnap] = useState(null)
  const [snapErr, setSnapErr] = useState('')
  const [draft, setDraft] = useState([])
  const [form, setForm] = useState(BLANK)
  const [editing, setEditing] = useState(null)
  const [err, setErr] = useState('')
  const [msg, setMsg] = useState('')
  const imgBox = useRef(null)
  const isAdmin = can('admin')

  const loadCam = () => api.get('/cameras').then((r) => setCam(r.data.find((c) => String(c.id) === id) || false))
  const loadZones = () => api.get(`/cameras/${id}/zones`).then((r) => setZones(r.data))
  const loadSnap = () => {
    setSnapErr('')
    api.get(`/cameras/${id}/snapshot`, { responseType: 'blob' })
      .then((r) => setSnap((old) => { if (old) URL.revokeObjectURL(old); return URL.createObjectURL(r.data) }))
      .catch(() => setSnapErr('Could not read a frame from this source.'))
  }
  useEffect(() => { loadCam(); loadZones(); loadSnap() }, [id]) // eslint-disable-line

  const status = camStatus[id]?.status || cam?.status
  const running = status === 'running'

  const click = (e) => {
    if (!isAdmin) return
    const r = imgBox.current.getBoundingClientRect()
    const p = [+((e.clientX - r.left) / r.width).toFixed(4), +((e.clientY - r.top) / r.height).toFixed(4)]
    setDraft((d) => [...d, p.map((v) => Math.min(1, Math.max(0, v)))])
  }

  const startEdit = (z) => {
    setEditing(z.id)
    setDraft(z.polygon)
    setForm({ ...BLANK, ...z, ...Object.fromEntries(NUMERIC.map((k) => [k, z[k] ?? ''])) })
  }
  const reset = () => { setEditing(null); setDraft([]); setForm(BLANK); setErr('') }

  const save = async (e) => {
    e.preventDefault()
    setErr('')
    const body = { ...form, polygon: draft, ...Object.fromEntries(NUMERIC.map((k) => [k, form[k] === '' || form[k] == null ? null : Number(form[k])])) }
    delete body.id
    delete body.camera_id
    try {
      if (editing && editing !== 'new') await api.put(`/cameras/${id}/zones/${editing}`, body)
      else await api.post(`/cameras/${id}/zones`, body)
      reset()
      loadZones()
      setMsg('Zone saved' + (running ? ' — applied to the live feed immediately.' : '.'))
    } catch (ex) {
      setErr(errMsg(ex))
    }
  }

  const remove = async (z) => {
    if (!confirm(`Delete zone "${z.name}"?`)) return
    await api.delete(`/cameras/${id}/zones/${z.id}`)
    loadZones()
    if (editing === z.id) reset()
  }

  const toggle = async () => {
    await api.post(`/cameras/${id}/${running ? 'stop' : 'start'}`)
    setTimeout(() => { loadCam(); if (!running) loadSnap() }, 800)
  }

  const updateCam = async (patch) => {
    try {
      await api.patch(`/cameras/${id}`, patch)
      loadCam()
      setMsg('Camera updated.')
    } catch (ex) {
      setErr(errMsg(ex))
    }
  }

  const delCam = async () => {
    if (!confirm(`Delete camera "${cam.name}" and all its zones and incidents? This cannot be undone.`)) return
    await api.delete(`/cameras/${id}`)
    nav('/cameras')
  }

  if (cam === false) return <Empty>Camera not found. <Link to="/cameras" className="text-red-400">Back</Link></Empty>
  if (!cam) return <div className="text-slate-400">Loading…</div>
  const set = (k) => (e) => setForm({ ...form, [k]: e.target.type === 'checkbox' ? e.target.checked : e.target.value })

  return (
    <div className="space-y-4">
      <header className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <Link to="/cameras" className="text-xs text-slate-500 hover:text-slate-300">← Cameras</Link>
          <h1 className="text-2xl font-semibold">{cam.name}</h1>
          <p className="flex items-center gap-2 text-sm text-slate-400">
            <span className={`h-2 w-2 rounded-full ${CAM_STATUS[status]}`} /> <span className="capitalize">{status}</span> · {cam.location || 'no location'} · {cam.source_type}
          </p>
        </div>
        {can('admin', 'operator') && <button className={running ? 'btn-ghost' : 'btn-ok'} onClick={toggle}>{running ? 'Stop analysis' : 'Start analysis'}</button>}
      </header>

      <div className="grid gap-4 xl:grid-cols-3">
        <div className="xl:col-span-2">
          <div className="card overflow-hidden">
            <div className="relative select-none" ref={imgBox}>
              {running && draft.length === 0 && !editing ? (
                <img src={streamUrl(id)} alt="Live annotated feed" className="block w-full" />
              ) : snap ? (
                <img src={snap} alt="Camera snapshot" className="block w-full" draggable={false} />
              ) : (
                <div className="flex aspect-video items-center justify-center text-sm text-slate-500">{snapErr || 'Loading frame…'}</div>
              )}
              {(!running || draft.length > 0 || editing) && (
                <svg viewBox="0 0 1 1" preserveAspectRatio="none" className={`absolute inset-0 h-full w-full ${isAdmin ? 'cursor-crosshair' : ''}`} onClick={click}>
                  {zones.filter((z) => z.id !== editing).map((z) => (
                    <polygon key={z.id} points={z.polygon.map((p) => p.join(',')).join(' ')} fill={zoneColor(z)} fillOpacity="0.18" stroke={zoneColor(z)} strokeWidth="0.004" />
                  ))}
                  {draft.length > 0 && <polygon points={draft.map((p) => p.join(',')).join(' ')} fill="#22c55e" fillOpacity="0.2" stroke="#22c55e" strokeWidth="0.004" strokeDasharray="0.01" />}
                  {draft.map((p, i) => <circle key={i} cx={p[0]} cy={p[1]} r="0.007" fill="#22c55e" />)}
                </svg>
              )}
            </div>
            <div className="flex flex-wrap items-center gap-2 border-t border-slate-800 p-3 text-xs text-slate-400">
              {isAdmin ? (
                <>
                  <span>{running && !draft.length && !editing ? 'Live view with detections. Click “Draw new zone” to pause on a frame.' : 'Click on the image to place polygon points. Zone membership uses each person’s feet, so trace the floor area.'}</span>
                  <span className="ml-auto flex gap-2">
                    {running && !draft.length && !editing && <button className="btn-ghost px-2 py-1 text-xs" onClick={() => { loadSnap(); setDraft([]); setForm(BLANK); setEditing('new') }}>Draw new zone</button>}
                    {draft.length > 0 && <button className="btn-ghost px-2 py-1 text-xs" onClick={() => setDraft((d) => d.slice(0, -1))}>Undo point</button>}
                    {(draft.length > 0 || editing) && <button className="btn-ghost px-2 py-1 text-xs" onClick={reset}>Cancel</button>}
                    {!running && <button className="btn-ghost px-2 py-1 text-xs" onClick={loadSnap}>Refresh frame</button>}
                  </span>
                </>
              ) : <span>Read-only view.</span>}
            </div>
          </div>
          <div className="mt-2 flex gap-4 text-xs text-slate-500">
            <span><i className="mr-1 inline-block h-2 w-3 bg-red-500" />Restricted</span>
            <span><i className="mr-1 inline-block h-2 w-3 bg-amber-500" />Loitering watch</span>
            <span><i className="mr-1 inline-block h-2 w-3 bg-blue-500" />Crowd limit</span>
            <span><i className="mr-1 inline-block h-2 w-3 bg-fuchsia-500" />Vehicles / bags / running</span>
          </div>
        </div>

        <div className="space-y-4">
          {isAdmin && (draft.length > 0 || editing) && (
            <form onSubmit={save} className="card space-y-3 p-4">
              <h2 className="font-semibold">{editing && editing !== 'new' ? 'Edit zone' : 'New zone'} <span className="text-xs font-normal text-slate-500">({draft.length} points)</span></h2>
              {(!editing || editing === 'new') && (
                <div>
                  <label className="label">Start from a campus template</label>
                  <select className="input" value="" onChange={(e) => { const tp = ZONE_TEMPLATES[e.target.value]; if (tp) setForm({ ...form, ...tp.rules, name: form.name || tp.name }) }}>
                    <option value="">Choose a template (optional)…</option>
                    {[...new Set(ZONE_TEMPLATES.map((tp) => tp.group))].map((g) => (
                      <optgroup key={g} label={g}>
                        {ZONE_TEMPLATES.map((tp, i) => tp.group === g && <option key={i} value={i}>{tp.name} — {tp.hint}</option>)}
                      </optgroup>
                    ))}
                  </select>
                </div>
              )}
              <div><label className="label">Zone name</label><input className="input" required value={form.name} onChange={set('name')} placeholder="Chemistry lab" /></div>
              <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={form.restricted} onChange={set('restricted')} /> Restricted area</label>
              {form.restricted && <ScheduleEditor value={form.schedule} onChange={(schedule) => setForm({ ...form, schedule })} />}
              <div className="grid grid-cols-2 gap-3">
                <div><label className="label">Loiter limit (s)</label><input type="number" min="5" className="input" value={form.loiter_seconds} onChange={set('loiter_seconds')} placeholder="off" /></div>
                <div><label className="label">Crowd limit</label><input type="number" min="1" className="input" value={form.crowd_limit} onChange={set('crowd_limit')} placeholder="off" /></div>
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div><label className="label">Unattended bag (s)</label><input type="number" min="10" className="input" value={form.unattended_seconds} onChange={set('unattended_seconds')} placeholder="off" /></div>
                <div><label className="label">Running limit</label><input type="number" min="0.5" max="10" step="0.1" className="input" value={form.running_limit} onChange={set('running_limit')} placeholder="off" /></div>
              </div>
              <p className="-mt-1 text-xs text-slate-500">Running limit is in body-heights per second: walking ≈ 0.8, jogging ≈ 1.5, running ≈ 2+. Works at any distance from the camera.</p>
              <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={form.vehicles_prohibited} onChange={set('vehicles_prohibited')} /> No vehicles (cars, bikes, buses, trucks, bicycles)</label>
              <div>
                <label className="label">Sensitivity</label>
                <select className="input" value={form.sensitivity} onChange={set('sensitivity')}>
                  <option value="low">Low — fewer alerts, needs longer confirmation</option>
                  <option value="medium">Medium</option>
                  <option value="high">High — faster alerts, higher severity</option>
                </select>
              </div>
              <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={form.active} onChange={set('active')} /> Active</label>
              {err && <div className="text-sm text-red-400">{err}</div>}
              <button className="btn-primary w-full" disabled={draft.length < 3}>{draft.length < 3 ? 'Place at least 3 points' : 'Save zone'}</button>
            </form>
          )}
          {msg && <div className="rounded-lg bg-emerald-500/10 p-2 text-sm text-emerald-300">{msg}</div>}

          <div className="card p-4">
            <h2 className="mb-2 font-semibold">Zones</h2>
            {zones.length === 0 ? <p className="text-sm text-slate-500">No zones yet. Without zones the camera only checks for tampering and signal loss.</p> : (
              <ul className="space-y-2">
                {zones.map((z) => (
                  <li key={z.id} className="rounded-lg border border-slate-800 p-2 text-sm">
                    <div className="flex items-center gap-2">
                      <span className="h-3 w-3 rounded-sm" style={{ background: zoneColor(z) }} />
                      <span className="font-medium">{z.name}</span>
                      {!z.active && <span className="text-xs text-slate-500">(paused)</span>}
                      {isAdmin && <span className="ml-auto flex gap-2 text-xs">
                        <button className="text-slate-400 hover:text-white" onClick={() => startEdit(z)}>Edit</button>
                        <button className="text-slate-400 hover:text-red-400" onClick={() => remove(z)}>Delete</button>
                      </span>}
                    </div>
                    <div className="mt-1 text-xs text-slate-500">{describeZone(z)}</div>
                  </li>
                ))}
              </ul>
            )}
          </div>

          {isAdmin && (
            <div className="card space-y-3 p-4">
              <h2 className="font-semibold">Camera settings</h2>
              <div className="grid grid-cols-2 gap-3">
                <div><label className="label">Analysis fps</label><input type="number" min="0.5" max="30" step="0.5" className="input" defaultValue={cam.process_fps} onBlur={(e) => Number(e.target.value) !== cam.process_fps && updateCam({ process_fps: Number(e.target.value) })} /></div>
                {cam.source_type === 'file' && <div><label className="label">Clip time (HH:MM)</label><input className="input" defaultValue={cam.simulate_time || ''} placeholder="live clock" onBlur={(e) => e.target.value !== (cam.simulate_time || '') && updateCam({ simulate_time: e.target.value })} /></div>}
              </div>
              <button className="btn-ghost w-full text-red-400" onClick={delCam}>Delete camera</button>
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
